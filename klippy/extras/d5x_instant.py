# Instant switches: a webhook that sets an output pin at once, without waiting in the G-code queue
# (Klipper runs one macro at a time; a light switch must not wait for a calibration).
#
# Copyright (C) 2026 DTC (5X)
# This file may be distributed under the terms of the GNU GPLv3 license.


import collections
import json
import logging
import math
import os
import struct

import chelper

from klippy import mathutil
from klippy.gcode import InterruptToken, WaitInterruption

SIM_PATH = os.path.expanduser("~/.dtc-sim")
PROBE_FILE = os.path.join(SIM_PATH, "bed_probe")
XY_PROBE_FILE = os.path.join(SIM_PATH, "xy_probe")
SIM_TOWERS = os.path.join(SIM_PATH, "tower_steps")


class _StopHandlers(dict):
    """The table of G-code commands. While a stop is asked for, every command of the running macro raises an error
    instead of running, so the macro ends at its next line whatever that line is (move, FORCE_MOVE, probe, dwell)."""

    owner = None

    def get(self, key, default=None):
        owner = self.owner
        if (
            owner is not None
            and owner._stop
            and key not in ("M112", "HEATER_INTERRUPT")
        ):
            return owner._refuse
        handler = dict.get(self, key, default)
        if owner is not None and owner._skip_pos is not None:
            return owner._skipping(key, handler)
        if (
            owner is not None
            and owner._after_skip
            and key in owner.AFTER_SKIP_KEYS
        ):
            return owner._after_skip_run(key, handler)
        if (
            owner is not None
            and owner._fast_wait_until
            and key in ("M109", "M190")
        ):
            return owner._fast_wait(key, handler)
        return handler


class D5XInstant:
    _paused_by_hold = False  # the hold came from "pause_resume/pause": the job reads "paused" meanwhile

    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self._ref = {}
        self._deposition = collections.deque()
        self._deposited_offset = 0
        self._job = 0
        self._history_check = 0.0
        self.printer.register_event_handler(
            "virtual_sdcard:load_file", self._reset_toolpath
        )
        self._stopped = False
        self._pose_cache = None
        self._last_towers = None
        self._trusted = False  # tower positions known (homed, or last known position restored)
        self._probe_timer = None
        self._probe_state = None
        self._probe_file = PROBE_FILE
        self._last = (
            None  # last pose sample (towers, monotonic time) for the idle save
        )
        self._saved = None
        cfg_dir = os.path.dirname(
            self.printer.get_start_args().get("config_file", "") or "."
        )
        self._lastpos_file = config.get(
            "lastpos_file",
            os.path.join(os.path.dirname(cfg_dir), "d5x_lastpos.json"),
        )
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler(
            "homing:home_rails_end", self._take_ref
        )
        self.sim_probe = config.getboolean("sim_probe", False)
        self.printer.register_event_handler(
            "klippy:shutdown", self._freeze_pose
        )
        if self.sim_probe:
            self.printer.register_event_handler(
                "gcode:command_error", self._probe_end
            )
            self.printer.register_event_handler(
                "klippy:disconnect", self._probe_end
            )
            self.printer.register_event_handler(
                "homing:homing_move_begin", self._probe_begin
            )
            self.printer.register_event_handler(
                "homing:homing_move_end", self._probe_move_end
            )
            self._crash_check_from = 0.0
            self.printer.register_event_handler(
                "klippy:connect", self._ideal_probe
            )
            self.printer.register_event_handler(
                "klippy:ready", self._crash_guard_start
            )
            self.printer.register_event_handler(
                "homing:home_rails_end", self._crash_guard_after_homing
            )
        webhooks = self.printer.lookup_object("webhooks")
        webhooks.register_endpoint("d5x/pin", self._handle_pin)
        webhooks.register_endpoint("d5x/pose", self._handle_pose)
        webhooks.register_endpoint("d5x/abort", self._handle_abort)
        # Pause and speed that act at once, also while the print-start macro holds the G-code lock
        self.hold = False  # motion frozen where it is (pause while a long command of the job runs)
        self._speed_x = 1.0
        self._speed_base = None
        webhooks.register_endpoint("d5x/hold", self._handle_hold)
        # Stop that does not wait in the G-code queue and does not restart the host
        self._stop = False
        webhooks.register_endpoint("d5x/stop", self._handle_stop)
        # "Skip everything" (simulation, Tom 2026-12-20): the start macro that runs is cut short, the print begins
        self._skip_pos = None
        self._after_skip = None  # after "Alles ueberspringen": wait for the nozzle before the first extrusion
        self._fast_wait_until = 0.0
        webhooks.register_endpoint("d5x/skip_start", self._handle_skip_start)
        gcode = self.printer.lookup_object("gcode")
        for attr in ("ready_gcode_handlers", "base_gcode_handlers"):
            table = _StopHandlers(getattr(gcode, attr))
            table.owner = self
            if gcode.gcode_handlers is getattr(gcode, attr):
                gcode.gcode_handlers = table
            setattr(gcode, attr, table)
        # Nozzle while held (Tom 2026-12-20): down to standby at once, off after 10 minutes
        self.hold_standby_c = config.getfloat(
            "hold_standby_c", 150.0, minval=0.0
        )
        self.hold_off_s = config.getfloat("hold_off_s", 600.0, minval=1.0)
        self._hold_hot = {}  # heater name -> target before the hold
        self._reheat = {}  # targets given back; the next move waits for them
        self._hold_timer = None
        # Held = parked (Tom 2026-12-21, "seit 5.12."): up first, then to the back, like PAUSE (_PARK_HEAD);
        # going on: over the old spot at park height, down, then the job's next move.
        self._park_from = (
            None  # toolhead position before parking, None = not parked
        )
        self._plain_move = None
        self._waiting = (
            0  # waits without motion under way (temperature, macro waits)
        )
        webhooks.register_endpoint("d5x/speed", self._handle_speed)
        self.printer.register_event_handler("klippy:connect", self._wrap_moves)
        self.printer.register_event_handler(
            "klippy:connect", self._route_cancel
        )
        self.printer.register_event_handler("klippy:connect", self._route_pause)
        self.printer.register_event_handler(
            "gcode:command_error", self._hold_end
        )
        self.printer.register_event_handler("klippy:shutdown", self._hold_end)

    def _route_cancel(self):
        """Stop from the slicer, Mainsail or Moonraker ("pause_resume/cancel") while a macro holds the G-code lock
        (Tom 2026-12-21, "Haenger nach Druckabbruch"): that request runs CANCEL_PRINT, which waited behind the running
        macro. In the simulation an M109 whose nozzle never settled within 1 degree kept the job and the cancel
        waiting for minutes. Now such a cancel takes the instant stop (d5x/stop): heaters off, the wait is interrupted,
        then CANCEL_PRINT. With the lock free (plain printing) the request runs as before."""
        webhooks = self.printer.lookup_object("webhooks")
        endpoints = getattr(webhooks, "_endpoints", None)
        plain = (
            endpoints.get("pause_resume/cancel")
            if endpoints is not None
            else None
        )
        if plain is None or getattr(plain, "_d5x_cancel", False):
            return
        gcode = self.printer.lookup_object("gcode")

        def cancel(web_request):
            if gcode.get_mutex().test():
                logging.info("d5x: cancel while a macro runs: instant stop")
                return self._handle_stop(web_request)
            return plain(web_request)

        cancel._d5x_cancel = True
        endpoints["pause_resume/cancel"] = cancel

    def _route_pause(self):
        """Pause and resume from the slicer, Mainsail or Moonraker ("pause_resume/pause"): PAUSE waits behind a macro
        that runs, so a pause during the start of a print (or of a drawing) parked only after the whole macro, minutes
        later (Tom: pause = park position). While a long command of the job runs, such a pause takes the instant hold
        (d5x/hold) and the job reads "paused"; "resume" releases it. Otherwise both requests run as before."""
        webhooks = self.printer.lookup_object("webhooks")
        endpoints = getattr(webhooks, "_endpoints", None)
        if endpoints is None:
            return
        plain_pause = endpoints.get("pause_resume/pause")
        plain_resume = endpoints.get("pause_resume/resume")
        if (
            plain_pause is None
            or plain_resume is None
            or getattr(plain_pause, "_d5x_pause", False)
        ):
            return

        def pause(web_request):
            stats = self.printer.lookup_object("print_stats", None)
            if (
                stats is None
                or stats.state != "printing"
                or not self._set_hold(True)
            ):
                return plain_pause(web_request)
            logging.info("d5x: pause while a macro runs: instant hold")
            self._paused_by_hold = True
            stats.note_pause()
            web_request.send({})

        def resume(web_request):
            if not (self._paused_by_hold and self.hold):
                return plain_resume(web_request)
            self._set_hold(False)
            web_request.send({})

        pause._d5x_pause = True
        endpoints["pause_resume/pause"] = pause
        endpoints["pause_resume/resume"] = resume

    def _end_hold_pause(self):
        """The hold that stood for "paused" is over: the job reads "printing" again."""
        if not self._paused_by_hold:
            return
        self._paused_by_hold = False
        stats = self.printer.lookup_object("print_stats", None)
        if stats is not None and stats.state == "paused":
            stats.note_start()

    def _handle_pin(self, web_request):
        name = web_request.get_str("name")
        value = web_request.get_float("value")
        obj = self.printer.lookup_object("output_pin " + name, None)
        if obj is None:
            raise web_request.error("unknown output_pin %s" % (name,))
        value = max(0.0, min(1.0, value / obj.scale))
        if not obj.is_pwm:
            value = 1.0 if value >= 0.5 else 0.0
        obj.gcrq.send_async_request(value)
        obj.last_value = value
        web_request.send({"name": name, "value": value})

    def _wrap_moves(self):
        """Every move of the head asks first whether the printer is held. Wrapped once all parts are loaded and
        before anything keeps a reference to toolhead.move (gcode_move takes it at klippy:ready)."""
        toolhead = self.printer.lookup_object("toolhead")
        plain_move = toolhead.move

        self._plain_move = plain_move
        self._watch_waits()

        def move(newpos, speed):
            if self._stop:
                raise self.printer.command_error("Stopp: Ablauf abgebrochen")
            self._hold_wait()
            if self._reheat:
                self._reheat_wait()
            if self._stop:
                raise self.printer.command_error("Stopp: Ablauf abgebrochen")
            if self._park_from is not None:
                self._unpark()
            if self._speed_base is not None:
                speed = self._speed_keep(speed)
            return plain_move(newpos, speed)

        toolhead.move = move

    def _hold_wait(self):
        if not self.hold:
            return
        if not self._long_command():
            # The long command ended before the head was held and the job is back at plain moves: the normal
            # pause (lift, park, nozzle to standby) is right here; it runs after the line that is under way.
            self.hold = False
            self._paused_by_hold = False  # PAUSE itself keeps the job "paused"
            self._nozzle_back(wait=False)
            gcode = self.printer.lookup_object("gcode")
            self.reactor.register_callback(lambda e: gcode.run_script("PAUSE"))
            return
        self._park()
        while self.hold and not self._stopped and not self._stop:
            self.reactor.pause(self.reactor.monotonic() + 0.1)

    # ------------------------------------------------------------------ parking while held
    PARK_Z_MAX = (
        480.0  # same cap as _PARK_HEAD; above it the head is in the dock area
    )

    def _park_target(self, pos):
        """Like _PARK_HEAD: lift by `lift`, at least `park_z`, at most 480 mm, then X0 Y`park_y`. None: stay where it is
        (not homed, or in the dock area above 480 mm where lifting and driving off could hit a docked tool)."""
        toolhead = self.printer.lookup_object("toolhead")
        homed = toolhead.get_status(self.reactor.monotonic()).get(
            "homed_axes", ""
        )
        if (
            "x" not in homed
            or "y" not in homed
            or "z" not in homed
            or pos[2] > self.PARK_Z_MAX
        ):
            return None
        macro = self.printer.lookup_object("gcode_macro _PARK_HEAD", None)
        var = getattr(macro, "variables", {}) if macro is not None else {}
        lift, park_y, park_z = (
            float(var.get("lift", 20.0)),
            float(var.get("park_y", 150.0)),
            float(var.get("park_z", 150.0)),
        )
        z = min(max(pos[2] + lift, park_z), self.PARK_Z_MAX)
        return z, park_y

    def _park(self):
        """Held: drive the head off the part (up, then to the back). Runs in the job's own flow (at its next move) or,
        while the job only waits for a temperature, right away. Never twice."""
        if self._park_from is not None or self._plain_move is None:
            return
        toolhead = self.printer.lookup_object("toolhead")
        pos = list(toolhead.get_position())
        target = self._park_target(pos)
        if target is None:
            return
        z, park_y = target
        self._park_from = pos
        self._plain_move(
            [pos[0], pos[1], z] + pos[3:], 50.0
        )  # up first (F3000 like _PARK_HEAD)
        self._plain_move(
            [0.0, park_y, z] + pos[3:], 150.0
        )  # then to the back (F9000)

    def _unpark(self):
        """Back over the old spot at park height, then down to it; the job's move follows from exactly there."""
        start, self._park_from = self._park_from, None
        toolhead = self.printer.lookup_object("toolhead")
        z = toolhead.get_position()[2]
        self._plain_move([start[0], start[1], z] + start[3:], 150.0)
        self._plain_move(list(start), 50.0)

    def _watch_waits(self):
        """Count the waits without motion (M109/M190, TEMPERATURE_WAIT, macro waits: all go through
        InterruptToken.wait_while). Such a wait can last minutes inside the start macro; a hold during it parks at
        once, because nothing of the job moves meanwhile."""
        # once per process: a restart of Klipper builds a new D5XInstant, the wrapper then counts for the new one
        plain_wait = getattr(
            InterruptToken, "_d5x_plain_wait", InterruptToken.wait_while
        )
        InterruptToken._d5x_plain_wait = plain_wait
        owner = self

        def wait_while(token, *args, **kwargs):
            owner._waiting += 1
            try:
                if owner.hold:
                    owner._park()
                return plain_wait(token, *args, **kwargs)
            finally:
                owner._waiting -= 1

        InterruptToken.wait_while = wait_while

    # ------------------------------------------------------------------ nozzle temperature while held
    def _nozzles(self):
        heaters = self.printer.lookup_object("heaters")
        return {
            name: h
            for name, h in heaters.heaters.items()
            if name.startswith("extruder")
        }

    def _nozzle_standby(self):
        """Held: every hot nozzle goes down to standby at once so nothing oozes; after hold_off_s it is switched off."""
        for name, heater in self._nozzles().items():
            target = heater.target_temp
            if target > self.hold_standby_c and name not in self._hold_hot:
                self._hold_hot[name] = target
                heater.set_temp(self.hold_standby_c)
        if self._hold_timer is None:
            self._hold_timer = self.reactor.register_timer(
                self._nozzle_off, self.reactor.monotonic() + self.hold_off_s
            )

    def _nozzle_off(self, eventtime):
        if self.hold:
            for name, heater in self._nozzles().items():
                if name in self._hold_hot:
                    heater.set_temp(0.0)
        self._hold_timer = None
        return self.reactor.NEVER

    def _nozzle_back(self, wait):
        """Going on: the nozzles get their targets back at once; the next move waits until they are hot again."""
        if self._hold_timer is not None:
            self.reactor.unregister_timer(self._hold_timer)
            self._hold_timer = None
        hot, self._hold_hot = self._hold_hot, {}
        nozzles = self._nozzles()
        for name, target in hot.items():
            if name in nozzles:
                nozzles[name].set_temp(target)
        self._reheat.update(hot)
        if wait:
            self._reheat_wait()

    def _reheat_wait(self):
        hot, self._reheat = self._reheat, {}
        nozzles = self._nozzles()
        for name, target in hot.items():
            heater = nozzles.get(name)
            while (
                heater is not None
                and not self._stop
                and not self._stopped
                and heater.target_temp >= target - 0.5
                and heater.smoothed_temp < target - 3.0
            ):
                self.reactor.pause(self.reactor.monotonic() + 0.25)

    def _long_command(self):
        """True while the job runs a line that is not a plain move: the start macro, a tool change, priming and wiping,
        waiting for a temperature. Such a line holds the G-code lock for seconds to minutes and PAUSE waits behind it.
        (virtual_sdcard.file_position is the start of the line that runs.)"""
        word = self._line_word()
        return word not in (
            "",
            "G0",
            "G1",
            "G2",
            "G3",
            "G92",
            "M82",
            "M83",
            "G90",
            "G91",
            "M104",
            "M140",
            "M106",
            "M107",
            "SET_PRINT_STATS_INFO",
            "EXCLUDE_OBJECT_START",
            "EXCLUDE_OBJECT_END",
            "PAUSE",
            "RESUME",
        )

    def _line_word(self):
        """The command word of the job's line that runs now ("" when no job runs)."""
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if sd is None or not sd.is_active() or not sd.file_path():
            return ""
        try:
            with open(sd.file_path(), "rb") as f:
                f.seek(sd.file_position)
                line = f.readline(200).decode("utf-8", "replace")
        except OSError:
            return ""
        return line.split(";")[0].strip().upper().split(" ")[0]

    def _hold_end(self, *args):
        self.hold = False
        self._end_hold_pause()
        self._park_from = (
            None  # error or stop: CANCEL_PRINT parks from where the head is
        )
        if self._hold_timer is not None:
            self.reactor.unregister_timer(self._hold_timer)
            self._hold_timer = None
        self._hold_hot = {}
        self._reheat = {}

    # Steps of the start macro that are left out while it is skipped (calibration, circle, wiping, filament, mesh, soak).
    # The one touch in the middle (DX_CAL_CENTER) stays: without Z 0 the first layer runs into the bed at the rim.
    # Waits for a temperature become "set only" (the twin lets the virtual heaters warm up fast). Everything else runs as
    # usual, above all the tool pick-up with all its inner steps; homing (DX_CAL_TOP) only if the head is not homed.
    SKIP_OUT = {
        "DX_WARM_KAMMER",
        "DX_WARM_HOEHE",
        "DX_TURM_CHECK",
        "DX_CAL_RIM",
        "DX_SELFTEST",
        "DX_CAL_TOOLS",
        "DX_FILAMENT_IN",
        "_PRIME_STATION",
        "DX_PRIME_STATION",
        "_BED_MESH_PRINT_AREA",
        "BED_MESH_CALIBRATE",
        "G4",
        "TEMPERATURE_WAIT",
    }
    SKIP_AS = {"M109": "M104", "M190": "M140", "M191": "M141"}

    def _skipping(self, key, handler):
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if (
            sd is None
            or not sd.is_active()
            or sd.file_position != self._skip_pos
        ):
            self._skip_pos = (
                None  # the start macro is through: plain printing again
            )
            self._fast_wait_until = self.reactor.monotonic() + 300.0
            if self._after_skip is not None:
                self._after_skip["active"] = True
            if key in self.AFTER_SKIP_KEYS and self._after_skip is not None:
                return self._after_skip_run(key, handler)
            return handler
        gcode = self.printer.lookup_object("gcode")
        if key in self.SKIP_AS:
            return lambda gcmd: gcode.run_script_from_command(
                "%s S%s" % (self.SKIP_AS[key], gcmd.get("S", "0"))
            )
        if key == "DX_CAL_TOP":
            toolhead = self.printer.lookup_object("toolhead")
            if (
                toolhead.get_kinematics()
                .get_status(self.reactor.monotonic())
                .get("homed_axes")
                == "xyz"
            ):
                return self._skip_one
        if key in self.SKIP_OUT:
            return self._skip_one
        return handler

    def _skip_one(self, gcmd):
        pass

    # Tom 21.12. (Issue 43): "Alles ueberspringen" while printing jumps to the next tool change and prints on there at once;
    # the wipe of that change is left out. During the start macro nothing of the file is left out (23.12.: jumping there
    # lost G90/M83 and the heating behind PRINT_START). Before the first E move (a retract too) the nozzle must be warm.
    AFTER_SKIP_KEYS = {
        "G0",
        "G1",
        "G2",
        "G3",
        "_PRIME_STATION",
        "DX_PRIME_STATION",
        "D5X_PRIME_STATION",
    }

    def _after_skip_run(self, key, handler):
        st = self._after_skip
        if not st or not st.get("active"):
            return handler
        gcode = self.printer.lookup_object("gcode")
        if key not in ("G0", "G1", "G2", "G3"):
            if not st.get("jumped"):
                return handler

            def heat(gcmd):  # no wipe, but the temperature of this tool
                # the table hands over the raw line: NAME=VALUE is only split by the handler that is replaced here
                temp = gcode._get_extended_params(gcmd).get_float("TEMP", 0.0)
                if temp > 0.0:
                    gcode.run_script_from_command("M109 S%.1f" % temp)

            return heat

        def run(gcmd):
            if gcmd.get_float("E", 0.0) != 0.0:
                self._after_skip = None
                ext = self.printer.lookup_object("extruder", None)
                if ext is not None:
                    heater = ext.get_heater()
                    target = heater.target_temp or st.get("ext", 0.0)
                    if target > 0.0 and not heater.target_temp:
                        gcode.run_script_from_command("M104 S%.1f" % target)
                    temp, _ = heater.get_temp(self.reactor.monotonic())
                    if target > 0.0 and temp < target - 2.0:
                        gcode.run_script_from_command(
                            "TEMPERATURE_WAIT SENSOR=extruder MINIMUM=%.1f"
                            % (target - 2.0)
                        )
            return handler(gcmd)

        return run

    def _next_tool_change(self, sd, start):
        """File offset of the next tool change line (T<n>) after `start`, or None."""
        import re

        pat = re.compile(rb"^T\d+\s*(;|$)")
        try:
            with open(sd.file_path(), "rb") as f:
                f.seek(start)
                pos = start
                first = True
                for line in f:
                    if not first and pat.match(line.rstrip(b"\r\n")):
                        return pos
                    first = False
                    pos += len(line)
        except OSError:
            pass
        return None

    def _fast_wait(self, key, handler):
        """For a few minutes after "Alles ueberspringen" (simulation only): M109/M190 wait only until the heater has
        reached its target, not until Klipper's controller has settled (an overshoot of 3 degrees kept the station
        wipe waiting 80 s). Commands with T= (another tool) or R= run unchanged."""
        if self.reactor.monotonic() > self._fast_wait_until:
            self._fast_wait_until = 0.0
            return handler
        gcode = self.printer.lookup_object("gcode")

        def run(gcmd):
            if (
                gcmd.get("T", None) is not None
                or gcmd.get("R", None) is not None
            ):
                return handler(gcmd)
            target = gcmd.get_float("S", 0.0)
            sensor = "extruder" if key == "M109" else "heater_bed"
            gcode.run_script_from_command(
                "%s S%.1f" % ("M104" if key == "M109" else "M140", target)
            )
            if target > 0:
                gcode.run_script_from_command(
                    "TEMPERATURE_WAIT SENSOR=%s MINIMUM=%.1f"
                    % (sensor, target - 2.0)
                )

        return run

    def _handle_skip_start(self, web_request):
        """Simulation only: while the start macro (PRINT_START) runs, its remaining steps are left out and the print begins
        from where the head is. Heaters still reach their targets (fast in the simulation); homing and the tool pick-up stay
        when they are missing. Refused outside the start macro and on a real printer."""
        if not self.sim_probe:
            raise web_request.error("nur am simulierten Drucker")
        sd = self.printer.lookup_object("virtual_sdcard", None)
        word = line_text = ""
        if sd is not None and sd.is_active() and sd.file_path():
            try:
                with open(sd.file_path(), "rb") as f:
                    f.seek(sd.file_position)
                    line_text = (
                        f.readline(400)
                        .decode("utf-8", "replace")
                        .split(";")[0]
                        .strip()
                        .upper()
                    )
                    word = line_text.split(" ")[0]
            except OSError:
                pass
        if word != "PRINT_START":
            # while printing: straight to the next tool change (Tom 21.12.: "Alles ueberspringen" springt sofort zum
            # naechsten Werkzeugwechsel); its wipe is left out, the nozzle stays as it is
            stats = self.printer.lookup_object("print_stats", None)
            jump = None
            if (
                sd is not None
                and sd.is_active()
                and stats is not None
                and stats.state == "printing"
            ):
                jump = self._next_tool_change(sd, sd.file_position)
            if jump is None:
                web_request.send(
                    {
                        "skip": False,
                        "why": "kein Start-Makro und kein weiterer Werkzeugwechsel",
                    }
                )
                return
            self._after_skip = {"ext": 0.0, "jumped": True, "active": True}
            sd.next_file_position = jump
            self.hold = False
            web_request.send({"skip": True, "sprung": jump})
            return
        self._skip_pos = sd.file_position
        import re

        m = re.search(r"\bEXTRUDER=([0-9.]+)", line_text)
        self._after_skip = {
            "ext": float(m.group(1)) if m else 0.0,
            "jumped": False,
            "active": False,
        }
        self.hold = False
        # A temperature wait or a homing move that is under way finishes (the twin lets the virtual heaters warm up fast);
        # interrupting it would end the whole job with an error.
        web_request.send({"skip": True, "sprung": None})

    def _refuse(self, gcmd):
        raise gcmd.error("Stopp: Ablauf abgebrochen")

    def _handle_stop(self, web_request):
        """Stop in any phase, without a host restart. A running macro (start macro, tool change, heating, wiping) holds
        the G-code lock and CANCEL_PRINT waits behind it. This ends that macro: heaters off at once, a wait for a
        temperature is interrupted, and the next line of the macro raises an error (the command that is under way,
        for example one homing or probing move, finishes first). Then CANCEL_PRINT runs as usual (lift, park at the back, end the job)."""
        gcode = self.printer.lookup_object("gcode")
        off = []
        for name, heater in self.printer.lookup_object(
            "heaters"
        ).heaters.items():
            heater.set_temp(0.0)
            off.append(name)
        busy = gcode.get_mutex().test()
        self._fast_wait_until = 0.0
        stats = self.printer.lookup_object("print_stats", None)
        printing = stats is not None and stats.state == "printing"
        self.hold = False
        self._hold_end()
        if busy or printing:
            # also between plain moves: the next line of the job is refused, so the job ends at once and does not
            # print on until CANCEL_PRINT has waited for the queue and parked the head (about 11 s in the twin)
            self._stop = True
            try:
                gcode.interrupt(WaitInterruption("Stopp"))
            except Exception:
                logging.exception("d5x stop: interrupt")

        def finish(eventtime):
            try:
                with (
                    gcode.get_mutex()
                ):  # free once the running macro has ended with its error
                    self._stop = False
                # the SD print notes that error right after; cancel afterwards so the job ends as "cancelled"
                self.reactor.pause(self.reactor.monotonic() + 0.3)
                if stats is not None and stats.state == "error":
                    # shown as stopped right away, while CANCEL_PRINT still lifts and parks the head
                    stats.state, stats.error_message = "cancelled", ""
                gcode.run_script("CANCEL_PRINT")
                if stats is not None and stats.state == "error":
                    # the macro ended with the error this stop raised: for the person the job was stopped, not broken
                    stats.state, stats.error_message = "cancelled", ""
            except Exception:
                logging.exception("d5x stop: CANCEL_PRINT")
            finally:
                self._stop = False

        self.reactor.register_callback(finish)
        web_request.send({"stop": True, "busy": bool(busy), "heaters_off": off})

    def _handle_hold(self, web_request):
        """Pause that does not wait in the G-code queue. While the job runs a long command (start macro: homing, heating,
        tool pick-up, wiping, mesh; a tool change; priming) the normal PAUSE waits until that command is through. This
        holds the head at the next move instead (a homing or probing move that is under way is finished first); the
        nozzle goes to standby (150 degrees) at once and off after 10 minutes, the bed keeps its target. on=0 lets it go on. While plain moves are printed nothing is held ("hold": false)
        and the caller uses the normal PAUSE, which is quick there."""
        web_request.send(
            {"hold": self._set_hold(bool(web_request.get_int("on", 1)))}
        )

    def _set_hold(self, on):
        self.hold = on and self._long_command()
        if self.hold:
            self._nozzle_standby()
            if (
                self._waiting
            ):  # a wait without motion runs: park now, not after the wait
                self.reactor.register_callback(lambda e: self._park())
        elif self._hold_hot:
            self._nozzle_back(wait=False)
        if not self.hold:
            self._end_hold_pause()
        return self.hold

    def _handle_speed(self, web_request):
        """Simulation only: speed factor and limits at once, like M220 plus SET_VELOCITY_LIMIT but without waiting
        behind a running macro. x=1 restores the limits that were there before."""
        if not self.sim_probe:
            raise web_request.error(
                "speed factor only on the simulated printer"
            )
        x = max(1.0, min(200.0, web_request.get_float("x")))
        toolhead = self.printer.lookup_object("toolhead")
        gcode_move = self.printer.lookup_object("gcode_move")
        if self._speed_base is None:
            self._speed_base = (toolhead.max_velocity, toolhead.max_accel)
        velocity, accel = self._speed_base
        toolhead.set_max_velocities(velocity * x, accel * x, None, None)
        gcode_move.speed = gcode_move._get_gcode_speed() * (x / 60.0)
        gcode_move.speed_factor = x / 60.0
        if x <= 1.0:
            self._speed_base = None
        self._speed_x = x
        web_request.send(
            {
                "x": x,
                "max_velocity": toolhead.max_velocity,
                "max_accel": toolhead.max_accel,
            }
        )

    def _speed_keep(self, speed):
        """A macro that restores a saved G-code state (calibration, pause) also restores the speed factor saved with it.
        The simulation speed chosen on the page stays: put back, and the move under way is scaled as well."""
        gcode_move = self.printer.lookup_object("gcode_move")
        want = self._speed_x / 60.0
        have = gcode_move.speed_factor
        if abs(have - want) > 1e-9 and have > 0.0:
            gcode_move.speed = gcode_move._get_gcode_speed() * want
            gcode_move.speed_factor = want
            return speed * want / have
        return speed

    def get_status(self, eventtime):
        return {"hold": self.hold, "speed": self._speed_x}

    def _handle_abort(self, web_request):
        """Stop in any phase. A running macro (heating, homing, calibration) holds the G-code lock, so a normal
        CANCEL_PRINT waits behind it. This does not: heaters off at once, then a host restart that drops the
        running job and every wait. The head stays where it is; the next homing starts from the saved position."""
        printer = self.printer
        off = []
        try:
            heaters = printer.lookup_object("heaters")
            for name, heater in heaters.heaters.items():
                heater.set_temp(0.0)
                off.append(name)
        except Exception:
            logging.exception("d5x abort: heaters")
        web_request.send({"heaters_off": off, "restart": True})
        reactor = printer.get_reactor()
        reactor.register_callback(
            lambda e: printer.request_exit("restart"), reactor.monotonic() + 0.3
        )

    def _reset_toolpath(self):
        self._deposition.clear()
        self._deposited_offset = 0
        self._job += 1

    def _record_deposition(self, move):
        if move.axes_d[3] <= 0 or not any(move.axes_d[:2]):
            return
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if sd is None or sd.d5x_deposition_line is None:
            return
        line = sd.d5x_deposition_line
        line["unscheduled"] = line.get("unscheduled", 0) + 1
        offset, job = sd.get_file_position(), self._job

        def scheduled(end):
            if self._job == job:
                # The bed mesh can split one G-code line into several moves.
                if "start" not in line:
                    line["start"] = (
                        end - move.accel_t - move.cruise_t - move.decel_t
                    )
                    line["offset"] = offset
                    self._deposition.append(line)
                line["end"] = end
                line["unscheduled"] -= 1
                now = self.reactor.monotonic()
                if now >= self._history_check:
                    self._history_check = now + 0.25
                    mcu = self.printer.lookup_object("mcu")
                    self._toolpath_at(mcu.estimated_print_time(now))

        move.timing_callbacks.append(scheduled)

    def _toolpath_at(self, print_time):
        while self._deposition:
            line = self._deposition[0]
            if line["start"] > print_time:
                break
            if (
                line["end"] > print_time
                or line["unscheduled"]
                or not line.get("dispatched")
            ):
                return (self._job, self._deposited_offset, line["offset"])
            self._deposited_offset = self._deposition.popleft()["offset"]
        return (self._job, self._deposited_offset, 0)

    def _handle_pose(self, web_request):
        """Head position from where the motors really are right now (step history), so single tower
        moves (calibration with FORCE_MOVE) are seen too. For the twin, polled about 30 times a second.
        FORCE_MOVE redefines a motor's position while it runs, so the motor positions are counted from
        the reference of the last homing (where the motors really are), not from the current one."""
        toolhead = self.printer.lookup_object("toolhead")
        kin = toolhead.get_kinematics()
        mcu = self.printer.lookup_object("mcu")
        now = self.printer.get_reactor().monotonic()
        print_time = mcu.estimated_print_time(now)
        if self._stopped:
            web_request.send(
                dict(self._pose_cache or {}, known=False, held=True)
            )
            return
        zc, tcp = self._motor_pose(toolhead, print_time)
        known = (
            self._trusted
            and tcp is not None
            and all(math.isfinite(v) for v in tcp)
            and tcp[2] >= -1
        )
        kt = self.printer.lookup_object("d5x_kinematics")
        saved = self.printer.lookup_object("save_variables", None)
        variables = saved.allVariables if saved is not None else {}
        carried = (
            (kt.active_tool if not variables.get("dx_tool_docked", 0) else -1)
            if kt.tool_known
            else None
        )
        payload = {
            "t": now,
            "print_time": print_time,
            "tcp": tcp if known else None,
            "known": known,
            "tool": carried,
            "homing": kin.homing,
            "toolpath": self._toolpath_at(print_time),
            "towers": [round(v, 4) for v in zc],
        }
        if known:
            self._pose_cache, self._last_towers = payload, zc
            self._remember(zc, now, kin)
        web_request.send(payload)

    def _freeze_pose(self, *args):
        self._stopped = True
        if not self.sim_probe:
            return
        self._clear_probes()
        if self._last_towers is not None:
            kin = self.printer.lookup_object("toolhead").get_kinematics()
            self._save_towers(self._last_towers, kin)

    def _motor_pose(self, toolhead, print_time):
        kin = toolhead.get_kinematics()
        if not self._ref:
            self._take_ref()
        zc = self._sim_towers(kin) if self.sim_probe else None
        if zc is None:
            if getattr(self, "_uses_virtual_towers", False):
                return [], None
            zc = []
            for rail in kin.head_rails:
                stepper = rail.get_steppers()[0]
                name = stepper.get_name()
                zc.append(
                    stepper.get_past_mcu_position(print_time)
                    * stepper.get_step_dist()
                    - self._ref.get(name, stepper._mcu_position_offset)
                )
        tcp = None
        try:
            if kin.carriage_count == 3:
                tcp = self._level_head_pose(kin.geo, zc)
            else:
                seed = kin.pose_from_position(toolhead.get_position())
                result, _ = kin.geo.head_fk(
                    kin._arm_heights(zc), seed[:3] + seed[5:7] + [0.0]
                )
                if result is not None:
                    tcp = [float(v) for v in result[:3]]
        except (ValueError, ZeroDivisionError):
            pass
        return zc, tcp

    @staticmethod
    def _level_head_pose(geo, zc):
        # The three-carriage head remains level. The lower intersection of
        # its three arm spheres is unique; the six-axis Newton solver could
        # otherwise pick a different pose when G28 changes its position seed.
        params = geo.params
        ox, oy, oz = getattr(geo, "tool_offset", (0.0, 0.0, 0.0))
        centers = []
        for arm, height in zip((0, 2, 4), zc):
            i = 2 * arm
            centers.append(
                [
                    geo.carriage_xy[i] - params["effector_joints"][i] + ox,
                    geo.carriage_xy[i + 1]
                    - params["effector_joints"][i + 1]
                    + oy,
                    height - params["joint_plane_height"] + oz,
                ]
            )
        # trilateration selects the intersection along the negative normal.
        baseline = mathutil.matrix_sub(centers[1], centers[0])
        third = mathutil.matrix_sub(centers[2], centers[0])
        if mathutil.matrix_cross(baseline, third)[2] < 0:
            centers[1], centers[2] = centers[2], centers[1]
        return mathutil.trilateration(centers, [params["arm_length"] ** 2] * 3)

    @staticmethod
    def _sim_towers(kin):
        if len(kin.head_rails) != 3:
            return None
        try:
            with open(SIM_TOWERS, "rb") as f:
                dist = struct.unpack("<3q", f.read(24))
        except (OSError, struct.error):
            return None
        if any(d < -97 or d > 100000 for d in dist):
            return None
        return [
            r.get_homing_info().position_endstop
            - d * r.get_steppers()[0].get_step_dist()
            for r, d in zip(kin.head_rails, dist)
        ]

    def _take_ref(self, *args):
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        for rail in getattr(kin, "head_rails", []):
            for s in rail.get_steppers():
                self._ref[s.get_name()] = s._mcu_position_offset
        if args:  # called by homing: positions are now known
            self._trusted = True

    # ------------------------------------------------------------------ last known position
    # Klipper does not know where the carriages are before homing. The twin then shows the last known
    # position (saved when the machine stood still) and homing starts from there instead of jumping.
    # The virtual board starts its carriages at the same place (sim/make_rig.py reads "sim_steps").
    def _ready(self, *args):
        self.printer.lookup_object(
            "toolhead"
        ).deposition_observer = self._record_deposition
        self._take_ref()
        if not self.sim_probe:
            return
        os.makedirs(SIM_PATH, mode=0o700, exist_ok=True)
        self._clear_probes()
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        towers = self._sim_towers(kin)
        self._uses_virtual_towers = towers is not None
        if self._uses_virtual_towers:
            self._saved, self._trusted = towers, True
            return
        try:
            with open(self._lastpos_file) as f:
                saved = json.load(f)
            towers = [float(v) for v in saved["towers"]]
        except (OSError, ValueError, KeyError, TypeError):
            return
        rails = getattr(kin, "head_rails", [])
        if len(towers) != len(rails):
            return
        for rail, z in zip(rails, towers):
            s = rail.get_steppers()[0]
            self._ref[s.get_name()] = (
                s.get_mcu_position() * s.get_step_dist() - z
            )
        self._saved, self._trusted = towers, True

    def _remember(self, zc, now, kin):
        """Saves the tower positions once the machine has stood still for a second (not while it moves:
        the real host runs from an SD card)."""
        if not self._trusted:
            return
        last, self._last = (
            self._last,
            (
                zc,
                now
                if self._last is None
                or max(abs(a - b) for a, b in zip(zc, self._last[0])) > 0.01
                else self._last[1],
            ),
        )
        if last is None or now - self._last[1] < 1.0:
            return
        if (
            self._saved is not None
            and max(abs(a - b) for a, b in zip(zc, self._saved)) < 0.2
        ):
            return
        self._save_towers(zc, kin)

    def _save_towers(self, zc, kin):
        steps = []
        for rail, z in zip(kin.head_rails, zc):
            s = rail.get_steppers()[0]
            pe = rail.get_homing_info().position_endstop
            steps.append(int(round((pe - z) / s.get_step_dist())))
        try:
            tmp = self._lastpos_file + ".tmp"
            with open(tmp, "w") as f:
                json.dump(
                    {"towers": [round(v, 3) for v in zc], "sim_steps": steps}, f
                )
            os.replace(tmp, self._lastpos_file)
            self._saved = list(zc)
        except OSError:
            pass

    # ------------------------------------------------------------------ simulated bed probe
    # Simulation only (sim_probe: True): while a probing move runs, compare the nozzle height
    # with the simulated bed and signal the virtual board in its state directory.
    def _ideal_probe(self):
        """Bed touches drive to the simulated bed instead of waiting for the virtual probe pin: the pin came late
        (nozzle in the bed, crash guard) or early ("Probe triggered prior to movement") when the VM stalled."""
        probe = self.printer.lookup_object("probe", None)
        if probe is None:
            return

        def probing_move(speed, gcmd):
            toolhead = self.printer.lookup_object("toolhead")
            x, y = toolhead.get_position()[:2]
            toolhead.manual_move([None, None, self._bed_now(x, y)], speed)
            toolhead.wait_moves()
            return toolhead.get_position(), True

        probe.probing_move = probing_move

    def _probe_begin(self, hmove):
        if self._probe_timer is not None or not any(
            name == "probe" for _, name in hmove.endstops
        ):
            return
        endstop = next(
            endstop for endstop, name in hmove.endstops if name == "probe"
        )
        axis = getattr(endstop, "axis", None)
        self._probe_file = (
            XY_PROBE_FILE if axis in ("x", "y", "z") else PROBE_FILE
        )
        if self._probe_file == XY_PROBE_FILE:
            self._probe_axis = "xyz".index(axis)
            self._probe_start = hmove.toolhead.get_position()[self._probe_axis]
            self._probe_armed = False
        self._probe_state = None
        self._probe_write(0)
        # Previous moves (including wiping and homing) cannot trigger a new touch.
        self._probe_after = hmove.toolhead.get_last_move_time()
        self._probe_deadline = self.reactor.monotonic() + 12.0
        self._probe_timer = self.reactor.register_timer(
            self._probe_tick, self.reactor.NOW
        )

    def _probe_move_end(self, hmove):
        if self._probe_timer is not None:
            # The trapq still contains the commanded probe descent, including
            # its unexecuted tail beyond the trigger. Resume collision checks
            # with the first move queued after the probe.
            self._crash_check_from = hmove.toolhead.get_last_move_time()
        self._probe_end()

    def _probe_end(self, *args):
        if self._probe_timer is not None:
            self.reactor.unregister_timer(self._probe_timer)
            self._probe_timer = None
            self._probe_write(0)

    def _clear_probes(self):
        self._probe_end()
        for path in (PROBE_FILE, XY_PROBE_FILE):
            try:
                with open(path, "w") as f:
                    f.write("0")
            except OSError:
                logging.exception("Failed to clear virtual probe %s", path)

    def _probe_write(self, v):
        if v != self._probe_state:
            self._probe_state = v
            with open(self._probe_file, "w") as f:
                f.write("1" if v else "0")

    def _bed_now(self, x, y):
        """The simulated bed as the nozzle finds it: a warm printer and a slipped tower end stop
        move the nozzle (d5x_sim.py)."""
        sim = self.printer.lookup_object("d5x_sim", None)
        shift = sim.bed_shift(x, y) if hasattr(sim, "bed_shift") else 0.0
        return self.bed_surface(x, y) + shift

    @staticmethod
    def bed_surface(x, y):
        """Simulated bed, 0.30 mm above machine Z 0 (Klipper does not probe below Z 0): 0.20 mm bowl,
        0.12 mm tilt along x, 0.06 mm against y (assumed, large enough for the coarse virtual motors)."""
        r = min(1.0, math.hypot(x, y) / 180.0)
        return 0.30 + 0.20 * r * r + 0.12 * x / 180.0 - 0.06 * y / 180.0

    # Simulation only: the bed plate is a solid obstacle. A real printer's nozzle stops against the plate (and the INDX
    # probe reports it); the virtual machine would drive through it. A move that takes the nozzle clearly below the
    # simulated bed, outside a probing move, stops the machine at once with a clear message.
    CRASH_DEPTH = 0.3  # mm below the simulated bed surface (Tom 2026-12-14: stop after 0.3 mm of pressing in)

    def _crash_guard_start(self, *args):
        if getattr(self, "_crash_timer", None) is None:
            self._crash_timer = self.reactor.register_timer(
                self._crash_tick, self.reactor.NOW + 2.0
            )

    def _crash_guard_after_homing(self, *args):
        # The homing move can start at an artificial coordinate. Its history
        # must not be evaluated again once the axes have a physical reference.
        self._crash_check_from = self.printer.lookup_object(
            "toolhead"
        ).print_time

    def _crash_tick(self, eventtime):
        if (
            self._probe_timer is not None or not self._trusted
        ):  # probing moves touch the bed on purpose
            return eventtime + 0.1
        ps = self.printer.lookup_object("print_stats", None)
        if (
            ps is None or ps.get_status(eventtime).get("state") != "printing"
        ):  # only while a job (start macro included) runs
            return eventtime + 0.25
        try:
            toolhead = self.printer.lookup_object("toolhead")
            kin = toolhead.get_kinematics()
            if kin.homing or kin.get_status(eventtime)["homed_axes"] != "xyz":
                return eventtime + 0.05
            mcu = self.printer.lookup_object("mcu")
            print_time = mcu.estimated_print_time(eventtime)
            ffi_main, ffi_lib = chelper.get_ffi()
            data = ffi_main.new("struct pull_move[1]")
            if ffi_lib.trapq_extract_old(
                toolhead.get_trapq(),
                data,
                1,
                self._crash_check_from,
                print_time,
            ):
                m = data[0]
                t = max(0.0, min(m.move_t, print_time - m.print_time))
                d = (m.start_v + 0.5 * m.accel * t) * t
                x, y, z = (
                    m.start_x + m.x_r * d,
                    m.start_y + m.y_r * d,
                    m.start_z + m.z_r * d,
                )
                if z < self._bed_now(x, y) - self.CRASH_DEPTH:
                    msg = (
                        "D5X crash: the nozzle drove into the bed plate at X%.1f Y%.1f (Z %.2f). Stopped at once."
                        % (x, y, z)
                    )
                    logging.error(msg)
                    self.printer.invoke_shutdown(msg)
                    return self.reactor.NEVER
        except Exception:
            logging.exception("d5x crash guard")
        return eventtime + 0.05

    def _probe_tick(self, eventtime):
        if (
            self._probe_file == XY_PROBE_FILE
            and eventtime >= self._probe_deadline
        ):
            self._probe_end()
            self.printer.invoke_shutdown(
                "DTC-Simulation: Kontaktpin-Tastschritt nach 12 Sekunden abgebrochen"
            )
            return self.reactor.NEVER
        toolhead = self.printer.lookup_object("toolhead")
        mcu = self.printer.lookup_object("mcu")
        print_time = mcu.estimated_print_time(eventtime)
        if self._probe_file == XY_PROBE_FILE:
            # Short lateral strokes may still be in the active move queue.
            # Read executed motor steps instead of waiting for trapq history.
            if print_time > self._probe_after and not self._probe_state:
                _, tcp = self._motor_pose(toolhead, print_time)
                if tcp is not None:
                    x, y, z = tcp
                    contact = (
                        z <= 33.0 and math.hypot(x + 97.5, y + 226.1) <= 2.0
                    )
                    if not self._probe_armed:
                        # Under VM scheduling load the previous move may
                        # still be at the pin despite the host print clock.
                        self._probe_armed = (
                            not contact
                            and abs(tcp[self._probe_axis] - self._probe_start)
                            < 0.8
                        )
                    elif contact:
                        self._probe_write(1)
                        logging.info(
                            "DTC virtual pin contact at %.3f,%.3f,%.3f", x, y, z
                        )
            return eventtime + 0.003
        ffi_main, ffi_lib = chelper.get_ffi()
        data = ffi_main.new("struct pull_move[1]")
        count = ffi_lib.trapq_extract_old(
            toolhead.get_trapq(), data, 1, self._probe_after, print_time
        )
        if count:
            m = data[0]
            t = max(0.0, min(m.move_t, print_time - m.print_time))
            d = (m.start_v + 0.5 * m.accel * t) * t
            x, y, z = (
                m.start_x + m.x_r * d,
                m.start_y + m.y_r * d,
                m.start_z + m.z_r * d,
            )
            self._probe_write(int(z <= self._bed_now(x, y)))
        return eventtime + 0.002


def load_config(config):
    return D5XInstant(config)
