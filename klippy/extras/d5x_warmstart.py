# DTC (5X): wait before a warm print until chamber and nozzle height are steady
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
# SPDX-License-Identifier: AGPL-3.0-or-later
"""A warm chamber stretches the towers: the nozzle rises by about 0.3 to 0.4 mm
within one to two hours (calculated, werkzeuge/toleranz-v24 on main). A first
layer printed meanwhile comes loose or is scratched. PRINT_START therefore calls

  DX_WARM_KAMMER S=50    wait for the chamber, at most kammer_hoechstens_min
  DX_WARM_HOEHE          touch the bed centre every abstand_min until all
                         heights of the last fenster_min lie within grenze_mm,
                         at most hoechstens_min

Two touches in a row are not enough: they agree within 0.02 mm from the very
start, because the height changes slowly, and again after some minutes, when
the arms (which lower the nozzle) and the towers (which lift it) cancel out.

Both commands wait only before a print (_DX_NUR_AM_START) and end at once on
stop and on "skip everything". Settings: config/d5x/d5x_warmstart.cfg.
Status: printer.d5x_warmstart.
"""


def komma(value, digits=3):
    return ("%.*f" % (digits, value)).replace(".", ",")


def movement(heights, window):
    """Largest difference of the heights [(s, mm), ...] of the last `window`
    seconds, None as long as they do not cover the window. A touch takes a few
    seconds, the first one (with wiping) longer: half a minute does not count."""
    begin = heights[-1][0] - window
    if heights[0][0] > begin + 30.0:
        return None
    recent = [z for t, z in heights if t >= begin - 30.0]
    return max(recent) - min(recent)


class D5XWarmstart:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        getfloat = config.getfloat
        self.chamber_from = getfloat("kammer_ab", 40.0, above=0.0)
        self.chamber_gap = getfloat("kammer_toleranz", 2.0, minval=0.0)
        self.chamber_gap_max = getfloat(
            "kammer_fehlt_hoechstens", 5.0, minval=self.chamber_gap
        )
        self.chamber_limit = 60.0 * getfloat(
            "kammer_hoechstens_min", 90.0, above=0.0
        )
        self.standby = getfloat("duese_c", 150.0, minval=0.0)
        self.step = 60.0 * getfloat("abstand_min", 3.0, above=0.0)
        self.window = 60.0 * getfloat("fenster_min", 15.0, above=0.0)
        self.tolerance = getfloat("grenze_mm", 0.02, above=0.0)
        self.limit = 60.0 * getfloat("hoechstens_min", 120.0, above=0.0)
        if self.window < 2.0 * self.step:
            raise config.error("fenster_min must be at least 2 x abstand_min")
        if self.limit < self.window:
            raise config.error("hoechstens_min must be at least fenster_min")
        self._reset("")
        self.gcode.register_command(
            "DX_WARM_KAMMER",
            self.cmd_KAMMER,
            desc="Vor dem Druck auf die Kammer warten: DX_WARM_KAMMER S=50",
        )
        self.gcode.register_command(
            "DX_WARM_HOEHE",
            self.cmd_HOEHE,
            desc="Vor dem Druck antippen, bis die Höhe ruhig ist",
        )

    def _reset(self, phase):
        self.phase = phase  # "", "kammer" or "hoehe"
        self.started = self.reactor.monotonic()
        self.heights = []
        self.change = None
        self.result = ""

    def get_status(self, eventtime):
        return {
            "phase": self.phase,
            "minuten": round((eventtime - self.started) / 60.0, 1)
            if self.phase
            else 0.0,
            "hoechstens_min": (
                self.chamber_limit if self.phase == "kammer" else self.limit
            )
            / 60.0,
            "hoehen": [
                [round(t / 60.0, 1), round(z, 3)] for t, z in self.heights
            ],
            "aenderung": self.change,
            "grenze": self.tolerance,
            "ergebnis": self.result,  # "ruhig" or "zeitgrenze"
            "kammer_ab": self.chamber_from,
        }

    # ------------------------------------------------------------------ helpers
    def _run(self, script):
        self.gcode.run_script_from_command(script)

    def _skipped(self):
        """ "Skip everything" of the simulation (d5x_instant.py) was pressed."""
        instant = self.printer.lookup_object("d5x_instant", None)
        return getattr(instant, "_skip_pos", None) is not None

    def _warn(self, gcmd, text):
        gcmd.respond_raw("!! " + text)

    # ------------------------------------------------------------------ chamber
    def cmd_KAMMER(self, gcmd):
        self._run("_DX_NUR_AM_START NAME=DX_WARM_KAMMER")
        module = self.printer.lookup_object("d5x_kinematics")
        target = min(gcmd.get_float("S", minval=0.0), module.chamber_max)
        heater = module.chamber_heater
        if target <= 0.0:
            return
        if module.dry_run or heater is None:
            gcmd.respond_info(
                "D5X Start: wartet nicht auf die Kammer (%s)"
                % ("Trockenlauf" if module.dry_run else "keine Kammerheizung")
            )
            return
        self._run("M141 S%.1f" % target)
        self._reset("kammer")
        end = self.started + self.chamber_limit
        report = [self.started]

        def cold(eventtime):
            temp, _ = heater.get_temp(eventtime)
            if temp >= target - self.chamber_gap or self._skipped():
                return False
            if eventtime >= report[0]:
                report[0] = eventtime + 300.0
                gcmd.respond_info(
                    "D5X Start: wartet auf die Kammer (%.0f von %.0f °C)"
                    % (temp, target)
                )
            return eventtime < end

        try:
            gcmd.wait_while(cold)
        finally:
            self.phase = ""
        temp, _ = heater.get_temp(self.reactor.monotonic())
        if temp >= target - self.chamber_gap or self._skipped():
            return
        text = "Kammer ist nach %.0f min erst %.0f statt %.0f °C warm" % (
            self.chamber_limit / 60.0,
            temp,
            target,
        )
        if temp >= target - self.chamber_gap_max:
            self._warn(gcmd, "D5X Start: %s. Der Druck geht weiter." % text)
            return
        self._run("TURN_OFF_HEATERS")
        raise gcmd.error(
            "Druck abgebrochen: %s. Kammerheizung und Türen prüfen." % text
        )

    # ------------------------------------------------------------------ height
    def cmd_HOEHE(self, gcmd):
        self._run("_DX_NUR_AM_START NAME=DX_WARM_HOEHE")
        module = self.printer.lookup_object("d5x_kinematics")
        probe = self.printer.lookup_object("probe", None)
        if module.dry_run or probe is None:
            gcmd.respond_info(
                "D5X Start: Höhe wird nicht geprüft (%s)"
                % ("Trockenlauf" if module.dry_run else "kein Betttaster")
            )
            return
        # not hot: the nozzle would ooze and cook the filament for an hour
        self._run("M109 S%.1f" % self.standby)
        self._reset("hoehe")
        gcmd.respond_info(
            "D5X Start: tippt alle %.0f min an, bis sich die Höhe in %.0f min"
            " weniger als %s mm ändert (höchstens %.0f min)"
            % (
                self.step / 60.0,
                self.window / 60.0,
                komma(self.tolerance, 2),
                self.limit / 60.0,
            )
        )
        try:
            self._watch_height(gcmd, probe)
        finally:
            self.phase = ""

    def _touch(self, gcmd):
        try:
            self._run("_DX_WARM_ANTIPPEN ERSTES=%d" % (not self.heights,))
        except self.printer.command_error as e:
            if "No trigger on probe" not in str(e):
                raise
            raise gcmd.error(
                "Bett nicht gefunden: Es liegt tiefer als Maschinen-Z 0, eine"
                " warme Kammer hebt die Düse. position_endstop aller drei"
                " Türme um 0,5 mm erhöhen. (%s)" % e
            )

    def _watch_height(self, gcmd, probe):
        due = self.started
        while not self._skipped():
            self._touch(gcmd)
            now = self.reactor.monotonic() - self.started
            height = probe.get_status(self.reactor.monotonic())["last_z_result"]
            self.heights.append((now, height))
            change = movement(self.heights, self.window)
            self.change = None if change is None else round(change, 3)
            text = "D5X Start: Höhe nach %.0f min %s mm" % (
                now / 60.0,
                komma(height),
            )
            if change is not None:
                text += ", in %.0f min %s mm bewegt" % (
                    self.window / 60.0,
                    komma(change),
                )
            gcmd.respond_info(text)
            if change is not None and change < self.tolerance:
                self.result = "ruhig"
                gcmd.respond_info("D5X Start: Höhe ist ruhig, es geht weiter")
                return
            due = max(due + self.step, self.reactor.monotonic())
            if due - self.started > self.limit + 1.0:
                self.result = "zeitgrenze"
                self._warn(
                    gcmd,
                    "D5X Start: Höhe ist nach %.0f min noch nicht ruhig (%s mm"
                    " in %.0f min, Grenze %s mm). Der Druck beginnt trotzdem,"
                    " bitte die erste Schicht ansehen."
                    % (
                        now / 60.0,
                        komma(change if change is not None else 0.0),
                        self.window / 60.0,
                        komma(self.tolerance, 2),
                    ),
                )
                return
            gcmd.wait_while(
                lambda eventtime: eventtime < due and not self._skipped()
            )


def load_config(config):
    return D5XWarmstart(config)
