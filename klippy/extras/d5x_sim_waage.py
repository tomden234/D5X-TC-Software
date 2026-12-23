# DTC simulation only: load cell of the INDX head for the seat check of a tool change (config/d5x/d5x_sitz.cfg)
#
# Never load this on the real printer (it belongs in printer_sim.cfg only).
#
# It keeps its own truth of what hangs on the head: the latch macro reports every opening and locking
# (DX_SIM_RIEGEL), and only what happens inside the dock changes the truth. So a macro that opens the latch in the
# wrong place loses the tool here too. DX_SIM_WAAGE FEHLER=leer|halb|klebt [ANZAHL=n] makes the next n go wrong.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later

SITZT = 1400.0  # g; Bondtech: seated tools show 1100 to 1900 g
HALB = 450.0  # our guess, between the limits
NULLPUNKT = 120.0  # a load cell is never exactly at zero
FEHLER = ("leer", "halb", "klebt")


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
