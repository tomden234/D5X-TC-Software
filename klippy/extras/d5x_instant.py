# Instant switches: a webhook that sets an output pin at once, without waiting in the G-code queue
# (Klipper runs one macro at a time; a light switch must not wait for a calibration).
#
# Copyright (C) 2026 DTC (5X)
# This file may be distributed under the terms of the GNU GPLv3 license.


import json
import logging
import math
import os

import chelper

PROBE_FILE = "/dev/shm/d5x_probe"
XY_PROBE_FILE = "/dev/shm/d5x_xy_probe"


class D5XInstant:
    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self._ref = {}
        self._trusted = False          # tower positions known (homed, or last known position restored)
        self._probe_timer = None
        self._probe_state = None
        self._probe_file = PROBE_FILE
        self._last = None              # last pose sample (towers, monotonic time) for the idle save
        self._saved = None
        cfg_dir = os.path.dirname(self.printer.get_start_args().get("config_file", "") or ".")
        self._lastpos_file = config.get("lastpos_file", os.path.join(os.path.dirname(cfg_dir), "d5x_lastpos.json"))
        self.printer.register_event_handler("klippy:ready", self._ready)
        self.printer.register_event_handler("homing:home_rails_end", self._take_ref)
        if config.getboolean("sim_probe", False):
            self.printer.register_event_handler("homing:homing_move_begin", self._probe_begin)
            self.printer.register_event_handler("homing:homing_move_end", self._probe_end)
            self._crash_check_from = 0.0
            self.printer.register_event_handler("klippy:ready", self._crash_guard_start)
            self.printer.register_event_handler("homing:home_rails_end", self._crash_guard_after_homing)
        webhooks = self.printer.lookup_object("webhooks")
        webhooks.register_endpoint("d5x/pin", self._handle_pin)
        webhooks.register_endpoint("d5x/pose", self._handle_pose)
        webhooks.register_endpoint("d5x/abort", self._handle_abort)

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

    def _handle_abort(self, web_request):
        """Stop in any phase. A running macro (heating, homing, calibration) holds the G-code lock, so a normal
        CANCEL_PRINT waits behind it. This does not: heaters off at once, then a host restart that drops the
        running job and every wait. The head stays where it is; the next homing starts from the saved position."""
        printer = self.printer
        off = []
        try:
            heaters = printer.lookup_object("heaters")
            for name, heater in heaters.heaters.items():
                heater.set_temp(0.)
                off.append(name)
        except Exception:
            logging.exception("d5x abort: heaters")
        web_request.send({"heaters_off": off, "restart": True})
        reactor = printer.get_reactor()
        reactor.register_callback(lambda e: printer.request_exit("restart"), reactor.monotonic() + 0.3)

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
        zc, tcp = self._motor_pose(toolhead, print_time)
        self._remember(zc, now, kin)
        kt = self.printer.lookup_object("d5x_kinematics")
        saved = self.printer.lookup_object("save_variables", None)
        variables = saved.allVariables if saved is not None else {}
        carried = kt.active_tool if kt.tool_known and not variables.get("dx_tool_docked", 0) else -1
        web_request.send({"t": now, "print_time": print_time, "tcp": tcp, "known": self._trusted,
                          "tool": carried, "towers": [round(v, 4) for v in zc]})

    def _motor_pose(self, toolhead, print_time):
        kin = toolhead.get_kinematics()
        if not self._ref:
            self._take_ref()
        zc = []
        for rail in kin.head_rails:
            stepper = rail.get_steppers()[0]
            name = stepper.get_name()
            zc.append(stepper.get_past_mcu_position(print_time) * stepper.get_step_dist()
                      - self._ref.get(name, stepper._mcu_position_offset))
        tcp = None
        try:
            seed = kin.pose_from_position(toolhead.get_position())
            result, _ = kin.geo.head_fk(kin._arm_heights(zc), seed[:3] + seed[5:7] + [0.0])
            if result is not None:
                tcp = [float(v) for v in result[:3]]
        except Exception:
            pass
        return zc, tcp

    def _take_ref(self, *args):
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        for rail in getattr(kin, "head_rails", []):
            for s in rail.get_steppers():
                self._ref[s.get_name()] = s._mcu_position_offset
        if args:                       # called by homing: positions are now known
            self._trusted = True

    # ------------------------------------------------------------------ last known position
    # Klipper does not know where the carriages are before homing. The twin then shows the last known
    # position (saved when the machine stood still) and homing starts from there instead of jumping.
    # The virtual board starts its carriages at the same place (sim/make_rig.py reads "sim_steps").
    def _ready(self, *args):
        self._take_ref()
        try:
            with open(self._lastpos_file) as f:
                saved = json.load(f)
            towers = [float(v) for v in saved["towers"]]
        except (OSError, ValueError, KeyError, TypeError):
            return
        kin = self.printer.lookup_object("toolhead").get_kinematics()
        rails = getattr(kin, "head_rails", [])
        if len(towers) != len(rails):
            return
        for rail, z in zip(rails, towers):
            s = rail.get_steppers()[0]
            self._ref[s.get_name()] = s.get_mcu_position() * s.get_step_dist() - z
        self._saved, self._trusted = towers, True

    def _remember(self, zc, now, kin):
        """Saves the tower positions once the machine has stood still for a second (not while it moves:
        the real host runs from an SD card)."""
        if not self._trusted:
            return
        last, self._last = self._last, (zc, now if self._last is None or
                                        max(abs(a - b) for a, b in zip(zc, self._last[0])) > 0.01 else self._last[1])
        if last is None or now - self._last[1] < 1.0:
            return
        if self._saved is not None and max(abs(a - b) for a, b in zip(zc, self._saved)) < 0.2:
            return
        steps = []
        for rail, z in zip(kin.head_rails, zc):
            s = rail.get_steppers()[0]
            pe = rail.get_homing_info().position_endstop
            steps.append(int(round((pe - z) / s.get_step_dist())))
        try:
            tmp = self._lastpos_file + ".tmp"
            with open(tmp, "w") as f:
                json.dump({"towers": [round(v, 3) for v in zc], "sim_steps": steps}, f)
            os.replace(tmp, self._lastpos_file)
            self._saved = list(zc)
        except OSError:
            pass

    # ------------------------------------------------------------------ simulated bed probe
    # Simulation only (sim_probe: True): while a probing move runs, compare the nozzle height
    # with a slightly uneven simulated bed and tell the virtual board (file /dev/shm/d5x_probe).
    def _probe_begin(self, hmove):
        if self._probe_timer is not None or not any(name == "probe" for _, name in hmove.endstops):
            return
        endstop = next(endstop for endstop, name in hmove.endstops if name == "probe")
        self._probe_file = XY_PROBE_FILE if getattr(endstop, "axis", None) in ("x", "y", "z") else PROBE_FILE
        self._probe_state = None
        self._probe_write(0)
        # Previous moves (including wiping and homing) cannot trigger a new touch.
        self._probe_after = hmove.toolhead.get_last_move_time()
        self._probe_timer = self.reactor.register_timer(self._probe_tick, self.reactor.NOW)

    def _probe_end(self, *args):
        if self._probe_timer is not None:
            self.reactor.unregister_timer(self._probe_timer)
            self._probe_timer = None
        self._probe_write(0)

    def _probe_write(self, v):
        if v != self._probe_state:
            self._probe_state = v
            with open(self._probe_file, "w") as f:
                f.write("1" if v else "0")

    @staticmethod
    def bed_surface(x, y):
        """Simulated bed, 0.30 mm above machine Z 0 (Klipper does not probe below Z 0): 0.20 mm bowl,
        0.12 mm tilt along x, 0.06 mm against y (assumed, large enough for the coarse virtual motors)."""
        r = min(1.0, math.hypot(x, y) / 180.0)
        return 0.30 + 0.20 * r * r + 0.12 * x / 180.0 - 0.06 * y / 180.0

    # Simulation only: the bed plate is a solid obstacle. A real printer's nozzle stops against the plate (and the INDX
    # probe reports it); the virtual machine would drive through it. A move that takes the nozzle clearly below the
    # simulated bed, outside a probing move, stops the machine at once with a clear message.
    CRASH_DEPTH = 0.3          # mm below the simulated bed surface (Tom 2026-12-14: stop after 0.3 mm of pressing in)

    def _crash_guard_start(self, *args):
        if getattr(self, "_crash_timer", None) is None:
            self._crash_timer = self.reactor.register_timer(self._crash_tick, self.reactor.NOW + 2.0)

    def _crash_guard_after_homing(self, *args):
        # The homing move can start at an artificial coordinate. Its history
        # must not be evaluated again once the axes have a physical reference.
        self._crash_check_from = self.printer.lookup_object("toolhead").print_time

    def _crash_tick(self, eventtime):
        if self._probe_timer is not None or not self._trusted:       # probing moves touch the bed on purpose
            return eventtime + 0.1
        ps = self.printer.lookup_object("print_stats", None)
        if ps is None or ps.get_status(eventtime).get("state") != "printing":    # only while a job (start macro included) runs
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
            if ffi_lib.trapq_extract_old(toolhead.get_trapq(), data, 1, self._crash_check_from, print_time):
                m = data[0]
                t = max(0.0, min(m.move_t, print_time - m.print_time))
                d = (m.start_v + 0.5 * m.accel * t) * t
                x, y, z = m.start_x + m.x_r * d, m.start_y + m.y_r * d, m.start_z + m.z_r * d
                if z < self.bed_surface(x, y) - self.CRASH_DEPTH:
                    msg = "D5X crash: the nozzle drove into the bed plate at X%.1f Y%.1f (Z %.2f). Stopped at once." % (x, y, z)
                    logging.error(msg)
                    self.printer.invoke_shutdown(msg)
                    return self.reactor.NEVER
        except Exception:
            logging.exception("d5x crash guard")
        return eventtime + 0.05

    def _probe_tick(self, eventtime):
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
                    if z <= 33.0 and math.hypot(x + 97.5, y + 226.1) <= 2.0:
                        self._probe_write(1)
                        logging.info("DTC virtual pin contact at %.3f,%.3f,%.3f", x, y, z)
            return eventtime + 0.003
        ffi_main, ffi_lib = chelper.get_ffi()
        data = ffi_main.new("struct pull_move[1]")
        count = ffi_lib.trapq_extract_old(toolhead.get_trapq(), data, 1, self._probe_after, print_time)
        if count:
            m = data[0]
            t = max(0.0, min(m.move_t, print_time - m.print_time))
            d = (m.start_v + 0.5 * m.accel * t) * t
            x, y, z = m.start_x + m.x_r * d, m.start_y + m.y_r * d, m.start_z + m.z_r * d
            self._probe_write(int(z <= self.bed_surface(x, y)))
        return eventtime + 0.002


def load_config(config):
    return D5XInstant(config)
