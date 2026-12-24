# DTC simulation only: load cell of the INDX head for the seat check of a tool change (config/d5x/d5x_sitz.cfg)
#
# Never load this on the real printer (it belongs in printer_sim.cfg only).
#
# It keeps its own truth of what hangs on the head: the latch macro reports every opening and locking
# (DX_SIM_RIEGEL), and only what happens inside the dock changes the truth. So a macro that opens the latch in the
# wrong place loses the tool here too. DX_SIM_WAAGE FEHLER=leer|halb|klebt [ANZAHL=n] makes the next n go wrong.
#
# The samples that the real load cell sends 500 times a second come from Kraftmodell below: weight, noise, slow drift,
# the up and down of the head, and the pressure of the filament in the nozzle. DX_SIM_STOSS GRAMM=900 [MS=40] [NACH=0]
# is a knock against the head. DX_SIM_DUESE T=3 FAKTOR=50 [FREI_NACH=8] clogs a nozzle: it lets FAKTOR times less through,
# FREI_NACH mm of pushed filament clear it again, after STUMM_NACH mm the load cell sends nothing any more.
# DX_SIM_DUESE T=3 PA=0.05 TEMPO=20 sets the right pressure advance and the highest flow of a nozzle, that is what
# DX_DRUCKAUSGLEICH has to find. All numbers are assumed; the pressure curve is the one that INDX_auto_PA
# (github.com/oliv2776/INDX_auto_PA) shows for an INDX head.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later

import bisect
import collections
import math
import random

SITZT = 1400.0  # g; Bondtech: seated tools show 1100 to 1900 g
HALB = 450.0  # our guess, between the limits
NULLPUNKT = 120.0  # a load cell is never exactly at zero
FEHLER = ("leer", "halb", "klebt")


FILAMENT_MM2 = math.pi * 1.75**2 / 4.0
NACHLAUF = 0.06  # s: samples are sent so long after their moment (smoothing needs the moves around it)
FEIN = 0.004  # s, step of the pressure calculation


# tool -> (right pressure advance in s, highest flow in mm3/s, force compared with a 0.5 nozzle)
DUESEN = {
    0: (0.060, 9.0, 1.7),
    1: (0.040, 24.0, 1.0),
    2: (0.036, 27.0, 1.0),
    3: (0.044, 22.0, 1.0),
    6: (0.048, 30.0, 1.0),
    7: (0.031, 25.0, 1.0),
    8: (0.053, 20.0, 1.0),
    9: (0.024, 45.0, 0.6),
}


class Kraftmodell:
    """Force at the head from the moves that Klipper queues.

    Filament: the motor pushes v (with pressure advance, smoothed like Klipper does it), the nozzle lets q through, the
    rest compresses the filament: ds/dt = v - q, q = s / traegheit. The force is DRUCK_G * (q in mm3/s)^DRUCK_EXP,
    and it lowers the reading of an INDX head. A clogged nozzle lets less through at the same pressure. Above the highest
    flow the filament does not melt fast enough: the force grows faster and gets unsteady."""

    DRUCK_G = 59.0
    DRUCK_EXP = 0.6
    ZU_KALT = 2.0  # more force above the highest flow
    FLATTERN = 0.8  # and its swing
    VERZUG_S = 0.003  # the load cell shows the force so late
    MASSE_G = 250.0  # hangs on the load cell and is moved with the head
    RAUSCHEN_G = 15.0
    DRIFT_G, DRIFT_S = 60.0, 300.0
    RUTSCHT_G = (
        3000.0  # here the motor grinds the filament instead of pushing it
    )

    def __init__(self, printer):
        self.printer = printer
        self.duesen = dict(DUESEN)
        self.weg = (
            collections.deque()
        )  # (time, duration, speed, acceleration, z part)
        self.vorschub = (
            collections.deque()
        )  # (time, duration, speed, acceleration, with pressure advance)
        self.gestaucht = 0.0  # mm of filament
        self.zu = {}  # tool -> [how many times less gets through, mm until it is free, mm until the load cell is silent]
        self.stoesse = []
        self.zufall = random.Random(1)
        toolhead = printer.lookup_object("toolhead")
        extruder = printer.lookup_object("extruder")
        self.stepper = extruder.extruder_stepper
        kopf_dazu, e_dazu = toolhead._trapq_append_axes, extruder.process_move

        def kopf(print_time, move):
            self._merken(self.weg, print_time, move, 1.0, move.axes_r[2])
            kopf_dazu(print_time, move)

        def schieben(print_time, move, ea_index):
            mit_pa = move.axes_r[ea_index] > 0.0 and any(move.axes_d[:2])
            self._merken(
                self.vorschub, print_time, move, move.axes_r[ea_index], mit_pa
            )
            e_dazu(print_time, move, ea_index)

        toolhead._trapq_append_axes, extruder.process_move = kopf, schieben

    @staticmethod
    def _merken(liste, t, move, anteil, zusatz):
        a = move.accel * anteil
        for dauer, v, a in (
            (move.accel_t, move.start_v * anteil, a),
            (move.cruise_t, move.cruise_v * anteil, 0.0),
            (move.decel_t, move.cruise_v * anteil, -a),
        ):
            if dauer > 0.0:
                liste.append((t, dauer, v, a, zusatz))
                t += dauer

    @staticmethod
    def _bei(liste, zeiten, t):
        i = bisect.bisect_right(zeiten, t) - 1
        if i < 0:
            return None
        m = liste[i]
        return m if t < m[0] + m[1] else None

    def _motor(self, zeiten, t, pa):
        """Speed of the filament that the motor pushes at t, without smoothing."""
        m = self._bei(self.vorschub, zeiten, t)
        if m is None:
            return 0.0, 0.0
        v = m[2] + m[3] * (t - m[0])
        return v, pa * v if m[4] else 0.0

    def rechnen(self, von, bis, abstand, gewicht, werkzeug=-1):
        """[(time, grams)] for von <= time < bis"""
        for liste in (self.weg, self.vorschub):
            while len(liste) > 1 and liste[1][0] < von - 1.0:
                liste.popleft()
        e_zeiten = [m[0] for m in self.vorschub]
        w_zeiten = [m[0] for m in self.weg]
        pa = self.stepper.pressure_advance
        halb = max(FEIN, self.stepper.pressure_advance_smooth_time / 2.0)
        self.stoesse = [s for s in self.stoesse if s[0] + s[1] > von - 1.0]
        traegheit, tempo, schwer = self.duesen.get(werkzeug, (0.04, 24.0, 1.0))
        proben, t, naechste = [], von, von
        while t < bis:
            # the pressure advance part is a position (pa * v): smoothed over 2 * halb, its speed is a difference
            mitte = t + FEIN / 2.0
            v = self._motor(e_zeiten, mitte, pa)[0]
            if self._bei(self.vorschub, e_zeiten, t) is not self._bei(
                self.vorschub, e_zeiten, t + FEIN
            ):  # the speed changes within this step: its mean
                v = (
                    sum(
                        self._motor(e_zeiten, t + (i + 0.5) * FEIN / 16, pa)[0]
                        for i in range(16)
                    )
                    / 16.0
                )
            v += (
                self._motor(e_zeiten, mitte + halb, pa)[1]
                - self._motor(e_zeiten, mitte - halb, pa)[1]
            ) / (2.0 * halb)
            zu = self.zu.get(werkzeug)
            druck = max(0.0, self.gestaucht) / traegheit
            if zu:
                zu[1] -= max(0.0, v) * FEIN
                zu[2] -= max(0.0, v) * FEIN
                if zu[1] <= 0.0:
                    del self.zu[werkzeug]
            # exactly for a constant v in this step
            leer = traegheit * (zu[0] if zu else 1.0)
            self.gestaucht = max(
                -1.0,
                v * leer + (self.gestaucht - v * leer) * math.exp(-FEIN / leer),
            )
            if t >= naechste:
                naechste += abstand
                fluss = druck * FILAMENT_MM2
                kraft = schwer * self.DRUCK_G * fluss**self.DRUCK_EXP
                kommt = fluss / (zu[0] if zu else 1.0)
                drueber = max(0.0, kommt / tempo - 1.0)
                kraft *= 1.0 + drueber * (
                    self.ZU_KALT + self.zufall.gauss(0.0, self.FLATTERN)
                )
                g = NULLPUNKT + gewicht - min(kraft, self.RUTSCHT_G)
                m = self._bei(self.weg, w_zeiten, t)
                if m is not None:
                    g += self.MASSE_G * m[3] * m[4] / 9810.0
                g += self.DRIFT_G * math.sin(2.0 * math.pi * t / self.DRIFT_S)
                g += self.zufall.gauss(0.0, self.RAUSCHEN_G)
                g += sum(
                    gramm * math.sin(math.pi * (t - a) / dauer)
                    for a, dauer, gramm in self.stoesse
                    if a <= t < a + dauer
                )
                proben.append((t + self.VERZUG_S, g))
            t += FEIN
        return proben


class D5XSimWaage:
    def __init__(self, config):
        self.printer = config.get_printer()
        if config.has_section("load_cell_probe"):
            raise config.error("[d5x_sim_waage] and a real [load_cell_probe]")
        self.printer.add_object("load_cell_probe", self)
        self.kopf = None  # (tool, grams), None = empty head
        self.bekannt = False
        self.fehler = {}
        self.verloren = 0
        self.gcode = self.printer.lookup_object("gcode")
        self.gcode.register_command("DX_SIM_RIEGEL", self.cmd_riegel)
        self.gcode.register_command("DX_SIM_WAAGE", self.cmd_waage)
        self.gcode.register_command("DX_SIM_STOSS", self.cmd_stoss)
        self.gcode.register_command("DX_SIM_DUESE", self.cmd_duese)
        self.abstand = 1.0 / config.getfloat("sample_rate", 250.0, above=0.0)
        self._load_cell = self  # same place as in the real probe
        self.kunden = []
        self.modell = None
        self.bis = 0.0  # print time of the last sample
        self.printer.register_event_handler("klippy:ready", self._ready)

    def _ready(self):
        self.modell = Kraftmodell(self.printer)
        reactor = self.printer.get_reactor()
        reactor.register_timer(self._senden, reactor.NOW)

    def add_client(self, callback):
        self.kunden.append(callback)

    def _senden(self, eventtime):
        jetzt = self.printer.lookup_object("mcu").estimated_print_time(
            eventtime
        )
        bis = jetzt - NACHLAUF
        von = max(self.bis, bis - 2.0)
        if bis > von:
            kopf = self._kopf()
            proben = self.modell.rechnen(
                von,
                bis,
                self.abstand,
                kopf[1] if kopf else 0.0,
                kopf[0] if kopf else -1,
            )
            self.bis = bis
            msg = {"data": [(t, g, 0, 0) for t, g in proben]}
            if all(zu[2] > 0.0 for zu in self.modell.zu.values()):
                self.kunden = [k for k in self.kunden if k(msg)]
        return eventtime + 0.1

    def cmd_stoss(self, gcmd):
        dauer = gcmd.get_float("MS", 40.0, above=0.0, maxval=60000.0) / 1000.0
        nach = gcmd.get_float("NACH", 0.0, minval=0.0)
        start = self.bis + NACHLAUF + nach
        self.modell.stoesse.append(
            (start, dauer, gcmd.get_float("GRAMM", 900.0))
        )
        gcmd.respond_info("d5x_sim_waage: Stoss bei Druckzeit %.2f" % start)

    def cmd_duese(self, gcmd):
        tool = gcmd.get_int("T", minval=0, maxval=9)
        pa, tempo, schwer = self.modell.duesen.get(tool, (0.04, 24.0, 1.0))
        neu = (
            gcmd.get_float("PA", pa, above=0.0),
            gcmd.get_float("TEMPO", tempo, above=0.0),
            schwer,
        )
        if neu != (pa, tempo, schwer):
            self.modell.duesen[tool] = neu
            gcmd.respond_info(
                "d5x_sim_waage: T%d PA %.3f TEMPO %.0f" % ((tool,) + neu[:2])
            )
            return
        faktor = gcmd.get_float("FAKTOR", 50.0, minval=1.0)
        frei = gcmd.get_float("FREI_NACH", 1e9, above=0.0)
        stumm = gcmd.get_float("STUMM_NACH", 1e9, above=0.0)
        self.modell.zu.pop(tool, None)
        if faktor > 1.0:
            self.modell.zu[tool] = [faktor, frei, stumm]
        gcmd.respond_info("d5x_sim_waage: Duese %s" % self.modell.zu)

    def _kopf(self):
        if not self.bekannt:  # after a start: believe the saved state
            self.bekannt = True
            kin = self.printer.lookup_object("d5x_kinematics", None)
            if kin is None or kin.toolhead is None:
                self.bekannt = False  # Klipper is still starting
                return None
            sv = self.printer.lookup_object("save_variables").allVariables
            if kin.tool_known and str(sv.get("dx_tool_docked", 0)) != "1":
                self.kopf = (kin.active_tool, SITZT)
        return self.kopf

    def _im_dock(self):
        y = self.printer.lookup_object("toolhead").get_position()[1]
        macro = self.printer.lookup_object("gcode_macro _TOOLCHANGE")
        return y < float(macro.variables["dock_y"]) + 3.0

    def _geht_schief(self, name):
        n = self.fehler.get(name, 0)
        self.fehler[name] = max(0, n - 1)
        return n > 0

    def cmd_riegel(self, gcmd):
        auf, dock = gcmd.get_int("AUF"), gcmd.get_int("DOCK", -1)
        kopf = self._kopf()
        if auf:
            if kopf is None:
                return
            if not self._im_dock():
                self.verloren += 1
                self.kopf = None
                gcmd.respond_info("d5x_sim_waage: Werkzeug faellt herunter")
            elif not self._geht_schief("klebt"):
                self.kopf = None
        elif kopf is None and self._im_dock() and dock >= 0:
            if self._geht_schief("leer"):
                return
            self.kopf = (dock, HALB if self._geht_schief("halb") else SITZT)

    def cmd_waage(self, gcmd):
        name = gcmd.get("FEHLER", None)
        if name is not None:
            if name not in FEHLER:
                raise gcmd.error("FEHLER=%s" % "|".join(FEHLER))
            self.fehler[name] = gcmd.get_int("ANZAHL", 1, minval=0)
        tool = gcmd.get_int("KOPF", None, minval=-1, maxval=9)
        if tool is not None:  # what somebody did by hand
            self.bekannt = True
            self.kopf = None if tool < 0 else (tool, SITZT)
        gcmd.respond_info("d5x_sim_waage: %s" % (self.get_status(0.0),))

    def get_status(self, eventtime):
        kopf = self._kopf()
        return {
            "is_calibrated": True,
            "force_g": NULLPUNKT + (kopf[1] if kopf else 0.0),
            "kopf": kopf[0] if kopf else -1,
            "verloren": self.verloren,
        }


def load_config(config):
    return D5XSimWaage(config)
