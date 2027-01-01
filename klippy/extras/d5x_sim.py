# DTC simulation only: homing that survives short stalls of the PC around the virtual board
#
# Never load this on the real printer (it belongs in printer_sim.cfg only).
#
# 1. Time lapse: the homing watchdog runs on the simulated clock. At 100x its 20 s are only 0.2 s of the PC, so one
#    short stall ended the homing with "Communication timeout during homing". It cannot be made longer (the board
#    counts in 32 bits, about 42 s), so homing and probing moves run at most at max_factor.
# 2. Late steps: after a stall the virtual board runs its steps late. Klipper then assigns the end stop trigger to a
#    place where the carriage never was and the reference is off by millimetres, differently per tower. The virtual
#    board knows where its carriages really are (~/.dtc-sim/tower_steps), so the reference is taken from there.
#    (The board itself stops a carriage at its switch, see set_line in deploy/d5x/sim/gpio.c.)
# 3. Temperatures (ideal_heating): the heat model of the virtual board runs on the clock of the PC while the readings
#    are stamped with the planned time. A loaded PC samples late, the controller then swings, and Klipper switches a
#    heater off when its main loop is 5 s of simulated time behind (50 ms of the PC at 100x): "Extrude below minimum
#    temp", "ADC out of range". So the temperatures are calculated here: each one moves towards its target at a fixed
#    rate. The reading of the board is not used; printer_sim.cfg switches off its range check (temp_ignore_limits).
# 4. Faults for the safety test: DX_SIM_FEHLER does what somebody does by hand at the real printer (press the emergency
#    stop, pull a sensor plug, switch the mains off). A restart of Klipper repairs everything.
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: GPL-3.0-or-later
import logging
import math
import mmap
import os
import struct
import time

logger = logging.getLogger(__name__)

ZEIT_FILE = os.environ.get("D5X_ZEIT", "/dev/shm/d5x_zeit")
ZEIT_MAGIC = 0x5A524431
TOWER_FILE = os.path.expanduser("~/.dtc-sim/tower_steps")
# written by the twin ("skip heating"): the heaters warm up and cool down that much faster
HEAT_FILE = "/tmp/d5x_heat_x"
# "<brake_ms> <motor_power> <supply> <open_sensor> <alarm>", read by the virtual board (deploy/d5x/sim/gpio.c)
FAULT_FILE = os.path.expanduser("~/.dtc-sim/sicherheit")
SENSOR_CHANNELS = {"extruder": 0, "heater_bed": 1, "chamber": 2}
AMBIENT = 22.0
NO_SENSOR = -91.0  # what the thermistor table makes of an open input
# heating and cooling in K per simulated second (close to the heat model of the virtual board)
HEAT_RATES = {"extruder": (7.0, 4.0), "heater_bed": (1.5, 0.4)}
OTHER_RATES = (0.3, 0.1)
# Nozzle height over chamber temperature: (mm per K, time constant in s). Fitted to the curve "CFK" in
# werkzeuge/toleranz-v24/ergebnis/tabellen.md on main (calculated, not measured): the plastic shells of the arms push
# the nozzle down within minutes, the aluminium towers lift it within an hour.
FRAME_PARTS = ((-0.0067, 180.0), (0.0190, 1620.0))


def heat_factor(path=None):
    try:
        with open(path or HEAT_FILE) as f:
            x = float(f.read().strip())
    except (OSError, ValueError):
        return 1.0
    return x if 1.0 <= x <= 1000.0 else 1.0


class IdealHeating:
    """Replaces the temperature readings of one heater by a value that depends only on target and time."""

    def __init__(self, heater, name, max_temp=None, on_temp=None):
        self.heater = heater
        self.max_temp = max_temp
        self.on_temp = on_temp
        self.temp = AMBIENT
        self.last = None
        self.bad = 0  # readings out of range in a row
        self.no_sensor = False  # plug pulled (DX_SIM_FEHLER)
        heater.d5x_grenze = None  # set by the safety test
        self.rates = HEAT_RATES.get(name, OTHER_RATES)
        self.report = heater.temperature_callback
        heater.sensor.setup_callback(self.callback)
        # a late report must not read as "no temperature" (0 C after 7 s of simulated time)
        heater.get_temp = self.get_temp

    def get_temp(self, eventtime):
        with self.heater.lock:
            return self.heater.smoothed_temp, self.heater.target_temp

    def _protection(self, read_time):
        """The range check of the board, which is off here because the temperatures are calculated: a pulled sensor
        plug, or the limit lowered by the safety test (d5x_sicherheit.py). True: the reading is out of range."""
        limit = self.heater.d5x_grenze
        if not self.no_sensor and (limit is None or self.temp <= limit):
            self.bad = 0
            return False
        self.bad += 1
        if self.no_sensor:
            self.report(read_time, NO_SENSOR)
        if self.bad >= 4:
            self.heater.printer.invoke_async_shutdown(
                "MCU 'mcu' shutdown: ADC out of range (Simulation)"
            )
        return self.no_sensor

    def callback(self, read_time, measured):
        if self._protection(read_time):
            return
        dt = 0.0 if self.last is None else max(0.0, read_time - self.last)
        self.last = (
            read_time if self.last is None else max(read_time, self.last)
        )
        goal = self.heater.target_temp or AMBIENT
        if self.max_temp is not None:
            goal = min(goal, self.max_temp)
        up, down = self.rates
        x = heat_factor()
        self.temp += max(-down * x * dt, min(up * x * dt, goal - self.temp))
        if self.on_temp is not None:
            self.on_temp(self.temp, x * dt)
        self.report(self.last, self.temp)
        with self.heater.lock:
            self.heater.smoothed_temp = self.temp
            self.heater.can_extrude = (
                self.temp >= self.heater.min_extrude_temp
                or self.heater.cold_extrude
            )


class WarmFrame:
    """How far the nozzle has moved up because the printer is warm (waermeweg): a warm chamber stretches towers and arms,
    the nozzle rises by some 0.1 mm within an hour. The simulated bed (d5x_instant.py) sinks by that much."""

    def __init__(self, factor):
        self.factor = factor
        self.warm = [0.0] * len(FRAME_PARTS)  # K above ambient, per part

    def update(self, chamber, dt):
        for i, (_, tau) in enumerate(FRAME_PARTS):
            self.warm[i] += (chamber - AMBIENT - self.warm[i]) * (
                1.0 - math.exp(-dt / tau)
            )

    def rise(self):
        return self.factor * sum(
            k * w for (k, _), w in zip(FRAME_PARTS, self.warm)
        )


def swap_factor(new, path=ZEIT_FILE):
    """Set the time lapse factor without a jump of the clock (same rule as zr_set in deploy/d5x/sim/zeitraffer.c).
    new(x) returns the new factor or None for no change. Returns the factor before, None without time lapse."""
    try:
        with open(path, "r+b") as f, mmap.mmap(f.fileno(), 32) as m:
            seq, magic, real0, virt0, x = struct.unpack_from("<IIddd", m, 0)
            if magic != ZEIT_MAGIC or seq & 1 or not x > 0.0:
                return None
            target = new(x)
            if target is None or target == x:
                return x
            # time.monotonic() of this process already is the virtual clock (LD_PRELOAD): real = real0 + (v - virt0) / x
            virt = time.monotonic()
            real = real0 + (virt - virt0) / x
            struct.pack_into("<I", m, 0, seq + 1)
            struct.pack_into("<ddd", m, 8, real, virt, float(target))
            struct.pack_into("<I", m, 0, seq + 2)
            return x
    except (OSError, ValueError, struct.error):
        return None


class D5XSim:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.max_factor = config.getfloat("max_factor", 10.0, minval=1.0)
        self.before = None  # factor to go back to after the homing move
        self.ideal_heating = config.getboolean("ideal_heating", True)
        self.heating = []
        self.frame = WarmFrame(config.getfloat("waermeweg", 0.0, minval=0.0))
        self.bed_higher = config.getfloat("bett_hoeher", 0.0)
        # a chamber heater that is too weak (test of the time limit in d5x_warmstart.py)
        self.chamber_max = config.getfloat("kammer_max", None)
        self.switches = [0.0] * 3  # mm each tower switch sits too high
        self.homed_at = [0.0] * 3  # ... at the last homing
        self.printer.lookup_object("gcode").register_command(
            "DX_SIM_ENDSCHALTER",
            self.cmd_SWITCHES,
            desc="Nur Simulation: Endschalter verrutschen lassen, A=0.2 B=0 C=0 (mm, zählt ab der nächsten Referenzfahrt)",
        )
        reg = self.printer.register_event_handler
        reg("klippy:connect", self._connect)
        reg("homing:home_rails_end", self._switches_homed)
        reg("homing:homing_move_begin", self._slow)
        reg("homing:homing_move_end", self._fast)
        reg("gcode:command_error", self._fast)
        reg("klippy:disconnect", self._fast)
        reg("homing:home_rails_end", self._true_reference)
        self.faults = [150.0, 1, 1, -1, 0]
        self.printer.lookup_object("gcode").register_command(
            "DX_SIM_FEHLER",
            self.cmd_DX_SIM_FEHLER,
            when_not_ready=True,  # the green button is pressed after the stop
            desc="Simulation: Handgriff aus dem Sicherheitstest nachmachen",
        )

    def _require_virtual_boards(self):
        # this module invents temperatures and positions: on a real board the heaters would run without any check
        for name, mcu in self.printer.lookup_objects(module="mcu"):
            kind = mcu.get_constants().get("MCU")
            if kind != "linux":
                raise self.printer.config_error(
                    "[d5x_sim] is for the simulation only, [%s] is a real board (%s)."
                    " Remove the section: on a real printer it would heat blind."
                    % (name, kind)
                )

    def _connect(self):
        self._require_virtual_boards()
        # repaired by the restart; without the file the head has no weight
        try:
            os.unlink(FAULT_FILE)
        except OSError:
            pass
        if not self.ideal_heating or self.heating:
            return
        heaters = self.printer.lookup_object("heaters").heaters
        self.heating = [
            IdealHeating(h, n, self.chamber_max, self.frame.update)
            if n == "chamber"
            else IdealHeating(h, n)
            for n, h in heaters.items()
        ]

    def cmd_SWITCHES(self, gcmd):
        """Slipped tower end stops: as on the printer this counts from the next homing on. Klipper does not know about
        it, the nozzle is just not where it should be."""
        self.switches = [
            gcmd.get_float(k, 0.0, minval=-3.0, maxval=3.0) for k in "ABC"
        ]
        gcmd.respond_info(
            "Simulation: Endschalter A %.2f, B %.2f, C %.2f mm zu hoch, ab der"
            " nächsten Referenzfahrt" % tuple(self.switches)
        )

    def _switches_homed(self, homing_state, rails):
        if homing_state.homing_successful and len(rails) == 3:
            self.homed_at = list(self.switches)

    def bed_shift(self, x=0.0, y=0.0):
        """How far the simulated bed stands higher than in d5x_instant.py at (x, y), seen from the nozzle."""
        shift = self.bed_higher - self.frame.rise()
        if any(self.homed_at):
            geo = self.printer.lookup_object("toolhead").get_kinematics().geo
            arms = geo.head_ik(geo.pose7(x, y, 0.0))
            arms = [h + self.homed_at[k // 2] for k, h in enumerate(arms)]
            pose, _ = geo.head_fk(arms, (x, y, 0.0, 0.0, 0.0, 0.0))
            shift -= pose[2]
        return shift

    def cmd_DX_SIM_FEHLER(self, gcmd):
        kinds = ("bremse", "notaus", "start", "netz", "fuehler", "alarm")
        kind = gcmd.get("ART")
        if kind not in kinds:
            raise gcmd.error("ART=%s" % ("|".join(kinds),))
        self.faults[0] = gcmd.get_float(
            "BREMSE_MS", self.faults[0], minval=0.0, maxval=300.0
        )
        if kind == "notaus":
            self.faults[1] = 0
        elif kind == "start":  # green button: the contactor pulls in again
            self.faults[1] = 1
        elif kind == "netz":
            self.faults[2] = 0
        elif kind == "fuehler":
            heater = gcmd.get("HEATER")
            if heater not in SENSOR_CHANNELS:
                raise gcmd.error("HEATER=%s" % ("|".join(SENSOR_CHANNELS),))
            self.faults[3] = SENSOR_CHANNELS[heater]
            for h in self.heating:
                h.no_sensor = h.heater.short_name == heater
        elif kind == "alarm":  # a tower driver pulls its ALM output
            tower = gcmd.get("TURM").lower()
            if tower not in ("a", "b", "c"):
                raise gcmd.error("TURM=a|b|c")
            self.faults[4] = 1 << "abc".index(tower)
        os.makedirs(os.path.dirname(FAULT_FILE), exist_ok=True)
        with open(FAULT_FILE + ".neu", "w") as f:
            f.write("%.1f %d %d %d %d\n" % tuple(self.faults))
        os.replace(FAULT_FILE + ".neu", FAULT_FILE)

    def _slow(self, *args):
        cap = self.max_factor
        x = swap_factor(lambda x: cap if x > cap else None)
        if x is not None and x > cap:
            self.before = x

    def _fast(self, *args):
        before, self.before = self.before, None
        if before is not None:
            # a factor chosen by the user during the move wins
            swap_factor(lambda x: before if x == self.max_factor else None)

    def _true_reference(self, homing_state, rails):
        if not homing_state.homing_successful or len(rails) != 3:
            return
        try:
            with open(TOWER_FILE, "rb") as f:
                below = struct.unpack("<3q", f.read(24))
        except (OSError, struct.error):
            return
        for rail, steps in zip(rails, below):
            s = rail.get_steppers()[0]
            z = (
                rail.get_homing_info().position_endstop
                - steps * s.get_step_dist()
            )
            off = z - s.get_commanded_position()
            if abs(off) > s.get_step_dist():
                logger.info(
                    "d5x_sim: %s corrected by %.3f mm (late steps),"
                    " carriage is %d steps below its switch",
                    s.get_name(),
                    off,
                    steps,
                )
                homing_state.set_stepper_adjustment(s.get_name(), off)


def load_config(config):
    return D5XSim(config)
