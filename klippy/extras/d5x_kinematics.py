# DTC: G-code dialect I3 (tilting), dry run, chamber limit, status object
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# New file of the DTC fork of Kalico (AGPL-3.0-or-later).
"""[d5x_kinematics] module (the same section also holds the geometry that
kinematics/d5x.py reads).

G-code (interface I3 v0.1):
  G0/G1 X Y Z [A B P Q] [E] [F]  pose move, all values reach the target at
                                 the same time (A B P Q are extra axes)
  D5X_TILT ON|OFF [LIFT=<mm>]    tilt mode; OFF moves bed and head to 0 deg
                                 and ignores angle words afterwards
  D5X_PARK_BED [Z=<mm>]          bed and head to 0 deg, TCP at a safe height
  D5X_POSE_CHECK X Y Z A B P Q   check a pose, answer "ok" or the error codes
  D5X_DRY_RUN ENABLE=0|1         dry run: no heating, no extrusion
  D5X_SET_TOOL T=<n>             tool offset of the active tool (head frame)
  M141 S / M191 S                chamber target (hard limit 55 deg C)
Status object `d5x_kinematics`: carriage_z[6], slider[3], bed_angles[2],
head_tilt[2], tool_axis[3] (bed frame), tool_axis_world[3], tool, ...

Klipper does not allow extended command names whose second character is a
digit ("D5X_TILT" could be the traditional command "D5"). The line
"D5X_TILT ON" is therefore parsed as command "D5"; this module registers the
traditional command "D5" and dispatches on the full command name. Arguments
may be written as KEY=VALUE, as G-code words (X10.5) or as plain words (ON).
"""

import json
import logging
import math

from klippy import chelper
from klippy.kinematics import d5x_geometry as d5xg

CHAMBER_LIMIT = 55.0  # R1-F7: hard limit of the chamber target (deg C)
PEN_TOOL = 8  # the pen has no T number: no heater, no filament
NUMBERING = (
    2  # saved tool numbers: nozzles T0-T7, pen 8 (save_variables d5x_nummern)
)
HEAT_COMMANDS = ["M104", "M109", "M140", "M190", "SET_HEATER_TEMPERATURE"]
WAIT_COMMANDS = ["TEMPERATURE_WAIT"]


class D5XKinematicsModule:
    # highest z that was printed since PRINT_START; -1 = unknown (after a restart, power loss)
    print_top = -1.0

    def __init__(self, config):
        self.printer = config.get_printer()
        self.reactor = self.printer.get_reactor()
        self.gcode = self.printer.lookup_object("gcode")
        self.tilt_enabled = config.getboolean("tilt_on_start", False)
        self.dry_run = config.getboolean("dry_run", False)
        self.park_z = config.getfloat("park_z", 100.0)
        self.park_speed = config.getfloat("park_speed", 50.0, above=0.0)
        self.chamber_heater_name = config.get("chamber_heater", None)
        self.chamber_max = config.getfloat(
            "chamber_temp_max", CHAMBER_LIMIT, above=0.0, maxval=CHAMBER_LIMIT
        )
        self.tool_offsets = {}
        for t in range(PEN_TOOL + 1):
            raw = config.get("tool_offset_t%d" % (t,), "0, 0, 0")
            try:
                off = [float(v) for v in raw.split(",")]
            except ValueError:
                raise config.error("tool_offset_t%d needs x, y, z" % (t,))
            if len(off) != 3:
                raise config.error("tool_offset_t%d needs x, y, z" % (t,))
            self.tool_offsets[t] = off
        self.active_tool = config.getint(
            "initial_tool", 3, minval=0, maxval=PEN_TOOL
        )
        self.tool_known = False
        self.pen_heater = None
        # test/debug only: file for D5X_DUMP_TRAPQ (simulator comparison)
        self.dump_path = config.get("debug_trapq_dump", None)
        self.last_pose_check = None
        self.kin = None
        self.toolhead = None
        self.next_transform = None
        self.wrapped = {}
        self.last_pose_error = None
        self.printer.register_event_handler(
            "klippy:connect", self._handle_connect
        )
        self.printer.register_event_handler("klippy:ready", self._handle_ready)
        self.printer.register_event_handler(
            "d5x:pose_error", self._handle_pose_error
        )
        gc = self.gcode
        self.subcommands = {
            "D5X_TILT": self.cmd_D5X_TILT,
            "D5X_PARK_BED": self.cmd_D5X_PARK_BED,
            "D5X_POSE_CHECK": self.cmd_D5X_POSE_CHECK,
            "D5X_DRY_RUN": self.cmd_D5X_DRY_RUN,
            "D5X_SET_TOOL": self.cmd_D5X_SET_TOOL,
            "D5X_TOOL_UNKNOWN": self.cmd_D5X_TOOL_UNKNOWN,
            "D5X_PRINT_TOP": self.cmd_D5X_PRINT_TOP,
            "D5X_STATUS": self.cmd_D5X_STATUS,
            "D5X_DUMP_TRAPQ": self.cmd_D5X_DUMP_TRAPQ,
        }
        gc.register_command("D5", self.cmd_D5, desc=self.cmd_D5_help)
        gc.register_command("M141", self.cmd_M141)
        gc.register_command("M191", self.cmd_M191)

    # ------------------------------------------------------------------ setup
    def _handle_connect(self):
        self.toolhead = self.printer.lookup_object("toolhead")
        kin = self.toolhead.get_kinematics()
        if not hasattr(kin, "geo") or not hasattr(kin, "sync_axes"):
            raise self.printer.config_error(
                "[d5x_kinematics] needs '[printer] kinematics: d5x'"
            )
        self.kin = kin
        # G-code move transform: F semantics, tilt mode, dry run
        gcode_move = self.printer.lookup_object("gcode_move")
        self.next_transform = gcode_move.set_move_transform(self, force=True)
        # Dry run: wrap heating commands (registered by other modules)
        for cmd in HEAT_COMMANDS + WAIT_COMMANDS:
            old = self.gcode.register_command(cmd, None)
            if old is None:
                continue
            self.wrapped[cmd] = old
            self.gcode.register_command(
                cmd, (lambda gcmd, c=cmd: self._wrapped_heat(c, gcmd))
            )
        # Hard chamber limit on the heater object itself
        if self.chamber_heater_name is not None:
            pheaters = self.printer.lookup_object("heaters")
            try:
                heater = pheaters.lookup_heater(self.chamber_heater_name)
            except self.printer.config_error as e:
                raise self.printer.config_error(str(e))
            orig_set_temp = heater.set_temp

            def clamped_set_temp(degrees, _orig=orig_set_temp):
                if degrees > self.chamber_max:
                    logging.warning(
                        "d5x: chamber target %.1f clamped to %.1f",
                        degrees,
                        self.chamber_max,
                    )
                    degrees = self.chamber_max
                if self.dry_run:
                    degrees = 0.0
                return _orig(degrees)

            heater.set_temp = clamped_set_temp
            self.chamber_heater = heater
        else:
            self.chamber_heater = None
        self._guard_pen(self.printer.lookup_object("heaters", None))
        self._apply_tool_offset(self.active_tool)

    def _handle_ready(self):
        if self.dry_run:
            self._heaters_off()
        # The carried tool survives a restart only in save_variables (dx_tool). Without it the
        # tool on the head is unknown: tool changes are refused until D5X_SET_TOOL says which one
        # (a wrong guess would drive a carried tool into an occupied dock).
        sv = self.printer.lookup_object("save_variables", None)
        variables = sv.allVariables if sv is not None else {}
        saved = variables.get("dx_tool")
        self.tool_known = False
        try:
            tool = int(saved)
        except (TypeError, ValueError):
            return
        if str(variables.get("d5x_nummern")) != str(NUMBERING):
            # saved before T0-T7: the same number means another dock now
            logging.warning("d5x: dx_tool=%s has the old numbering", saved)
            return
        if 0 <= tool <= PEN_TOOL:
            self._apply_tool_offset(tool)
            self.tool_known = True

    def _handle_pose_error(self, codes, pos):
        self.last_pose_error = {
            "codes": list(codes),
            "pose": [round(v, 4) for v in pos],
        }
        logging.warning("d5x: pose check failed %s at %s", codes, pos)

    # ------------------------------------------------------------------ helpers
    def _axis_index(self):
        return self.kin.axis_index

    def _guard_pen(self, pheaters):
        """The pen is never heated: the head has one heater for whatever it carries, so every way of heating it
        (slicer, web page, phone, macros) is refused while the pen is on the head."""
        self.pen_heater = None
        if pheaters is None:
            return
        try:
            heater = pheaters.lookup_heater("extruder")
        except self.printer.config_error:
            return
        orig_set_temp = heater.set_temp

        def set_temp(degrees, _orig=orig_set_temp):
            if degrees > 0.0 and self._pen_on_head():
                raise self.printer.command_error(
                    "DTC: der Stift wird nie geheizt. Erst ein Werkzeug mit Düse holen."
                )
            return _orig(degrees)

        heater.set_temp = set_temp
        self.pen_heater = heater

    def _pen_on_head(self):
        if not self.tool_known or self.active_tool != PEN_TOOL:
            return False
        sv = self.printer.lookup_object("save_variables", None)
        saved = sv.allVariables if sv is not None else {}
        return str(saved.get("dx_tool_docked", 0)) != "1"

    def _ignore_for_pen(self, gcmd):
        """The slicer writes M104 before PRINT_START, also when the pen is still on the head from the last plot: in a
        print file it is skipped (nothing is heated), PRINT_START then fetches a nozzle and heats it with M109."""
        if gcmd.get_float("S", 0.0) <= 0.0 or not self._pen_on_head():
            return False
        sd = self.printer.lookup_object("virtual_sdcard", None)
        if sd is None or not sd.is_cmd_from_sd():
            return False  # by hand, web page, phone: refused by the heater
        gcmd.respond_info("DTC: Stift am Kopf, M104 aus der Datei ignoriert")
        return True

    def _not_carried(self, cmd, gcmd):
        """M104/M109 with T<n>: the head has one heater ([extruder]) for whatever it carries, a tool in its dock cannot be
        heated. For the carried tool the T is dropped (there is no [extruder<n>]). For any other tool the command is left
        out (returns True): the slicer preheats the next tool like this, D5X_PRIME_STATION TEMP= heats it after the
        change. Without this Klipper stops with "Extruder not configured", and T0 heats the wrong tool."""
        tool = gcmd.get_int("T", None, minval=0)
        if tool is None:
            return False
        sv = self.printer.lookup_object("save_variables", None)
        saved = sv.allVariables if sv is not None else {}
        docked = str(saved.get("dx_tool_docked", 0)) == "1"
        if tool != self.active_tool or not self.tool_known or docked:
            gcmd.respond_info(
                "DTC: T%d ist nicht am Kopf, %s ausgelassen" % (tool, cmd)
            )
            return True
        del gcmd.get_command_parameters()["T"]
        return False

    def _heaters_off(self):
        pheaters = self.printer.lookup_object("heaters", None)
        if pheaters is not None:
            pheaters.turn_off_all_heaters()

    def _wrapped_heat(self, cmd, gcmd):
        if self.dry_run:
            gcmd.respond_info(
                "D5X dry run: '%s' ignored (no heating)"
                % (gcmd.get_commandline(),)
            )
            return
        if cmd in ("M104", "M109") and self._not_carried(cmd, gcmd):
            return
        if cmd == "M104" and self._ignore_for_pen(gcmd):
            return
        if cmd == "SET_HEATER_TEMPERATURE" and self.chamber_heater_name:
            if gcmd.get("HEATER", "") == self.chamber_heater_name:
                target = gcmd.get_float("TARGET", 0.0)
                if target > self.chamber_max:
                    gcmd.respond_info(
                        "D5X: chamber target %.1f limited to %.1f deg C"
                        % (target, self.chamber_max)
                    )
                    self._set_chamber(self.chamber_max, wait=False)
                    return
        self.wrapped[cmd](gcmd)

    def _set_chamber(self, target, wait):
        if self.chamber_heater is None:
            raise self.gcode.error("D5X: no chamber_heater configured")
        target = min(max(0.0, target), self.chamber_max)
        if self.dry_run:
            return target
        pheaters = self.printer.lookup_object("heaters")
        pheaters.set_temperature(self.chamber_heater, target, wait)
        return target

    def _apply_tool_offset(self, tool):
        self.active_tool = tool
        self.kin.geo.set_tool_offset(self.tool_offsets.get(tool, [0.0] * 3))

    def _pose_of(self, pos):
        return self.kin.pose_from_position(pos)

    def _bed_point(self, pose):
        return self.kin.geo.bed_world_to_bed(pose[3], pose[4], pose[:3])

    def _world_speed(self, cur, new, speed):
        """I3: F is the TCP speed relative to the bed. Convert it to the
        speed of the toolhead move (world TCP speed, or deg/s for moves
        without TCP travel) so that the move takes L_rel / F seconds."""
        p0 = self._pose_of(cur)
        p1 = self._pose_of(new)
        if p0[3:5] == p1[3:5]:
            return speed  # bed not moving: relative = world
        b0 = self._bed_point(p0)
        b1 = self._bed_point(p1)
        l_rel = math.sqrt(sum((v1 - v0) ** 2 for v0, v1 in zip(b0, b1)))
        l_w = math.sqrt(sum((new[k] - cur[k]) ** 2 for k in range(3)))
        if l_rel < 1e-9:
            return speed
        duration = l_rel / speed
        if l_w > 1e-9:
            return l_w / duration
        return self.kin.calc_sync_move_d(cur, new) / duration

    # ------------------------------------------------------------------ move transform
    def get_position(self):
        return self.next_transform.get_position()

    def move(self, newpos, speed):
        k = self._axis_index()
        if k is not None and not self.tilt_enabled:
            # tilt mode off: angle words are ignored (bed and head at 0 deg)
            for idx in range(k, min(k + 4, len(newpos))):
                newpos[idx] = 0.0
        pos = list(newpos)
        cur = self.next_transform.get_position()
        if self.print_top >= 0.0 and len(pos) > 3 and pos[3] > cur[3]:
            self.print_top = max(self.print_top, pos[2])
        if self.dry_run and len(pos) > 3:
            pos[3] = cur[3]  # no extrusion
        if k is not None and len(pos) >= k + 4:
            speed = self._world_speed(cur, pos, speed)
        self.next_transform.move(pos, speed)

    # ------------------------------------------------------------------ commands
    cmd_D5_help = (
        "D5X commands (I3): D5X_TILT, D5X_PARK_BED, D5X_POSE_CHECK,"
        " D5X_DRY_RUN, D5X_SET_TOOL, D5X_STATUS"
    )

    @staticmethod
    def parse_d5x_line(line):
        """'D5X_POSE_CHECK X10 Y=2 ON' -> ('D5X_POSE_CHECK', params, words)"""
        line = line.split(";", 1)[0].strip()
        toks = line.split()
        if toks and toks[0].upper().startswith("N") and toks[0][1:].isdigit():
            toks = toks[1:]
        if not toks:
            return "", {}, []
        name = toks[0].upper()
        params, words = {}, []
        if "=" in name:
            # I3 spelling "D5X_DRY_RUN=1"
            name, val = name.split("=", 1)
            params["VALUE"] = val
        for tok in toks[1:]:
            if "=" in tok:
                key, val = tok.split("=", 1)
                params[key.upper()] = val
                continue
            head, tail = tok[0], tok[1:]
            try:
                float(tail)
                is_word = head.isalpha()
            except ValueError:
                is_word = False
            if is_word:
                params[head.upper()] = tail
            else:
                words.append(tok.upper())
        return name, params, words

    def cmd_D5(self, gcmd):
        name, params, words = self.parse_d5x_line(gcmd.get_commandline())
        handler = self.subcommands.get(name)
        if handler is None and name.startswith("D5X_"):
            # D5X (AP13): "D5X_<NAME> args" -> macro "DX_<NAME> args" (Klipper
            # cannot register extended names with a digit in second place)
            macro = "DX_" + name[4:]
            if macro in self.gcode.ready_gcode_handlers:
                line = gcmd.get_commandline().split(";", 1)[0].strip()
                rest = line.split(None, 1)[1] if " " in line else ""
                self.gcode.run_script_from_command(
                    ("%s %s" % (macro, rest)).strip()
                )
                return
        if handler is None:
            raise gcmd.error('Unknown command:"%s"' % (name,))
        # same mechanism as GCodeDispatch._get_extended_params
        gcmd._params.clear()
        gcmd._params.update(params)
        handler(gcmd, words)

    cmd_D5X_TILT_help = "Tilt mode ON/OFF (I3); OFF moves bed and head to 0 deg"

    def cmd_D5X_TILT(self, gcmd, words=()):
        mode = gcmd.get("MODE", None)
        if mode is None:
            mode = words[0] if words else None
        if mode is None:
            gcmd.respond_info(
                "D5X_TILT: %s" % ("ON" if self.tilt_enabled else "OFF")
            )
            return
        mode = mode.upper()
        if mode not in ("ON", "OFF", "1", "0"):
            raise gcmd.error("D5X_TILT needs ON or OFF")
        enable = mode in ("ON", "1")
        if enable and self.kin.bed_fixed and not self.kin.head_tilt_enabled:
            raise gcmd.error(
                "D5X_TILT ON: bed fixed and head tilt off"
                " (bed_kinematics / head_tilt_enabled)"
            )
        if enable:
            self.tilt_enabled = True
            # C7/C8: keep the bed (tilt) motors energized
            names = [
                s.get_name()
                for rail in self.kin.bed_rails
                for s in rail.get_steppers()
            ]
            self.printer.lookup_object("stepper_enable").set_motors_enable(
                names, True
            )
            gcmd.respond_info("D5X tilt mode ON")
            return
        lift = gcmd.get_float("LIFT", 0.0, minval=0.0)
        self._go_flat(lift, gcmd.get_float("SPEED", self.park_speed, above=0.0))
        self.tilt_enabled = False
        gcmd.respond_info("D5X tilt mode OFF (bed and head at 0 deg)")

    def _go_flat(self, z_target, speed):
        toolhead = self.toolhead
        k = self._axis_index()
        pos = toolhead.get_position()
        tilted = k is not None and any(abs(v) > 1e-12 for v in pos[k : k + 3])
        if tilted:
            # 1) lift inside the build volume (tilted moves are checked
            #    against it), 2) bed and head to 0 deg with the TCP fixed
            z_safe = min(
                z_target or 0.0, self.kin.geo.params["print_height"] - 50.0
            )
            if pos[2] < z_safe:
                pos[2] = z_safe
                toolhead.move(list(pos), speed)
            for idx in range(k, k + 4):
                pos[idx] = 0.0
            toolhead.move(list(pos), speed)
        elif k is not None:
            # angles already 0 (Q may be any value): no motion needed
            for idx in range(k, k + 4):
                pos[idx] = 0.0
            self._set_position_keep_grid(pos)
        # 3) final height (flat bed: no build volume limit for travel moves)
        if z_target and pos[2] < z_target:
            pos[2] = z_target
            toolhead.move(list(pos), speed)
        gcode_move = self.printer.lookup_object("gcode_move")
        gcode_move.reset_last_position()

    def _set_position_keep_grid(self, pos):
        """toolhead.set_position() for bookkeeping only (the joints do not
        move): the kinematics keeps the step grid of the steppers (no shift
        of up to half a step per call, see D5XKinematics.set_position)."""
        self.kin.keep_step_grid = True
        try:
            self.toolhead.set_position(pos)
        finally:
            self.kin.keep_step_grid = False

    cmd_D5X_PARK_BED_help = "Bed and head to 0 deg, TCP at a safe height"

    def cmd_D5X_PARK_BED(self, gcmd, words=()):
        z = gcmd.get_float("Z", self.park_z)
        speed = gcmd.get_float("SPEED", self.park_speed, above=0.0)
        self._go_flat(z, speed)
        toolhead = self.toolhead
        toolhead.wait_moves()

    cmd_D5X_POSE_CHECK_help = "Check a pose (I3) without moving"

    def cmd_D5X_POSE_CHECK(self, gcmd, words=()):
        pos = self.toolhead.get_position()
        k = self._axis_index()
        ang = self.kin.position_angles(pos)
        x = gcmd.get_float("X", pos[0])
        y = gcmd.get_float("Y", pos[1])
        z = gcmd.get_float("Z", pos[2])
        a = gcmd.get_float("A", ang[0])
        b = gcmd.get_float("B", ang[1])
        p = gcmd.get_float("P", ang[2])
        q = gcmd.get_float("Q", ang[3])
        flags = d5xg.CF_AMPLIFICATION | d5xg.CF_BED_COND | d5xg.CF_COLLISION
        if gcmd.get_int("VOLUME", 1):
            flags |= d5xg.CF_VOLUME
        pose = self.kin.geo.pose7(x, y, z, a, b, p, q)
        bits, metrics = self.kin.geo.check_pose(pose, flags)
        joints = self.kin.geo.joints(pose)
        codes = d5xg.violation_codes(bits)
        info = {
            "pose": [x, y, z, a, b, p, q],
            "codes": codes,
            "carriage_z": [round(v, 4) for v in joints[:6]],
            "slider": [round(v, 4) for v in joints[6:]],
            "metrics": {
                n: (round(v, 4) if math.isfinite(v) else None)
                for n, v in metrics.items()
            },
        }
        result = "ok" if not codes else "error " + ",".join(codes)
        # D5X (AP13): readable from macros (station targets)
        self.last_pose_check = {"ok": not codes, "codes": codes}
        if codes or not gcmd.get_int(
            "QUIET", 0
        ):  # QUIET=1: only report a problem (station macros)
            gcmd.respond_info(
                "D5X_POSE_CHECK: %s %s" % (result, json.dumps(info))
            )

    cmd_D5X_DRY_RUN_help = "Dry run: no heating, no extrusion (ENABLE=0|1)"

    def cmd_D5X_DRY_RUN(self, gcmd, words=()):
        enable = gcmd.get_int("ENABLE", None, minval=0, maxval=1)
        if enable is None:
            enable = gcmd.get_int("VALUE", None, minval=0, maxval=1)
        if enable is None and words and words[0] in ("ON", "OFF", "1", "0"):
            enable = 1 if words[0] in ("ON", "1") else 0
        if enable is None:
            gcmd.respond_info("D5X_DRY_RUN=%d" % (int(self.dry_run),))
            return
        self.dry_run = bool(enable)
        if self.dry_run:
            self._heaters_off()
        gcode_move = self.printer.lookup_object("gcode_move")
        gcode_move.reset_last_position()
        gcmd.respond_info("D5X_DRY_RUN=%d" % (int(self.dry_run),))

    cmd_D5X_SET_TOOL_help = "Activate the tool offset of tool T (kinematics)"

    def cmd_D5X_SET_TOOL(self, gcmd, words=()):
        tool = gcmd.get_int("T", minval=0, maxval=PEN_TOOL)
        toolhead = self.toolhead
        toolhead.flush_step_generation()
        # keep the motors where they are: recompute the TCP from the joints
        kin = self.kin
        spos = {
            s.get_name(): s.get_commanded_position() for s in kin.get_steppers()
        }
        self._apply_tool_offset(tool)
        newpos = kin.calc_position(spos)
        pos = toolhead.get_position()
        pos[:3] = newpos[:3]
        self._set_position_keep_grid(pos)
        self.printer.lookup_object("gcode_move").reset_last_position()
        self.tool_known = True
        if self.printer.lookup_object("save_variables", None) is not None:
            self.gcode.run_script_from_command(
                "SAVE_VARIABLE VARIABLE=dx_tool VALUE=%d" % (tool,)
            )
            self.gcode.run_script_from_command(
                "SAVE_VARIABLE VARIABLE=d5x_nummern VALUE=%d" % (NUMBERING,)
            )
        self.printer.send_event("d5x:tool_changed")
        if tool == PEN_TOOL and self.pen_heater is not None:
            self.pen_heater.set_temp(
                0.0
            )  # the head stays off while it is the pen
        gcmd.respond_info(
            "D5X tool T%d active, offset %s"
            % (tool, self.tool_offsets.get(tool))
        )

    def cmd_D5X_TOOL_UNKNOWN(self, gcmd, words=()):
        """After a failed tool change: nobody knows what the head carries, also not after a restart (dx_tool -1).
        Changes and calibrations refuse until D5X_SET_TOOL."""
        self.tool_known = False
        if self.printer.lookup_object("save_variables", None) is not None:
            self.gcode.run_script_from_command(
                "SAVE_VARIABLE VARIABLE=dx_tool VALUE=-1"
            )

    def cmd_D5X_PRINT_TOP(self, gcmd, words=()):
        """PRINT_START sends RESET=1: the bed is empty, remember the highest printed z from now on."""
        if gcmd.get_int("RESET", 0):
            self.print_top = 0.0
        gcmd.respond_info("D5X_PRINT_TOP: %.3f" % (self.print_top,))

    cmd_D5X_STATUS_help = "Report the D5X kinematic state"

    def cmd_D5X_STATUS(self, gcmd, words=()):
        st = self.get_status(self.reactor.monotonic())
        gcmd.respond_info("D5X_STATUS: %s" % (json.dumps(st),))

    def cmd_D5X_DUMP_TRAPQ(self, gcmd, words=()):
        """Append the toolhead trapq history (all 7 axes) to the file given
        by the option debug_trapq_dump (tests against the twin only)."""
        if not self.dump_path:
            raise gcmd.error(
                "D5X_DUMP_TRAPQ needs 'debug_trapq_dump' in [d5x_kinematics]"
            )
        self.toolhead.wait_moves()
        ffi_main, ffi_lib = chelper.get_ffi()
        moves = []
        end_time = 9999999999999999.9
        while True:
            data = ffi_main.new("struct pull_move[128]")
            count = ffi_lib.trapq_extract_old(
                self.toolhead.get_trapq(), data, len(data), 0.0, end_time
            )
            for k in range(count):
                m = data[k]
                moves.append(
                    [
                        m.print_time,
                        m.move_t,
                        m.start_v,
                        m.accel,
                        [m.start_x, m.start_y, m.start_z] + list(m.start_ex),
                        [m.x_r, m.y_r, m.z_r] + list(m.ex_r),
                    ]
                )
            if count < len(data):
                break
            end_time = data[count - 1].print_time
        moves.sort(key=lambda mv: mv[0])
        with open(self.dump_path, "a") as f:
            for mv in moves:
                f.write(json.dumps(mv) + "\n")
        gcmd.respond_info("D5X_DUMP_TRAPQ: %d moves" % (len(moves),))

    def cmd_M141(self, gcmd):
        target = gcmd.get_float("S", 0.0)
        if target > self.chamber_max:
            gcmd.respond_info(
                "D5X: chamber target %.1f limited to %.1f deg C"
                % (target, self.chamber_max)
            )
        self._set_chamber(target, wait=False)

    def cmd_M191(self, gcmd):
        target = gcmd.get_float("S", 0.0)
        if target > self.chamber_max:
            gcmd.respond_info(
                "D5X: chamber target %.1f limited to %.1f deg C"
                % (target, self.chamber_max)
            )
        self._set_chamber(target, wait=True)

    # ------------------------------------------------------------------ status
    def _live_pose(self, eventtime):
        """Pose at the current print time from the toolhead trapq history
        (like motion_report), else the commanded pose."""
        toolhead = self.toolhead
        ffi_main, ffi_lib = chelper.get_ffi()
        mcu = self.printer.lookup_object("mcu")
        print_time = mcu.estimated_print_time(eventtime)
        data = ffi_main.new("struct pull_move[1]")
        count = ffi_lib.trapq_extract_old(
            toolhead.get_trapq(), data, 1, 0.0, print_time
        )
        if not count:
            return self._pose_of(toolhead.get_position())
        m = data[0]
        t = max(0.0, min(m.move_t, print_time - m.print_time))
        dist = (m.start_v + 0.5 * m.accel * t) * t
        return [
            m.start_x + m.x_r * dist,
            m.start_y + m.y_r * dist,
            m.start_z + m.z_r * dist,
        ] + [m.start_ex[k] + m.ex_r[k] * dist for k in range(4)]

    def get_status(self, eventtime):
        if self.kin is None:
            return {}
        pose = self._live_pose(eventtime)
        geo = self.kin.geo
        joints = geo.joints(pose)
        p, q = d5xg.head_angles(pose[5], pose[6])
        k_ax = math.sqrt(max(0.0, 1.0 - pose[5] ** 2 - pose[6] ** 2))
        axis_w = [pose[5], pose[6], k_ax]
        bed = geo.bed_ik(pose[3], pose[4])
        R = bed["R"]
        axis_b = [sum(R[r][c] * axis_w[r] for r in range(3)) for c in range(3)]
        return {
            "carriage_z": [round(v, 4) for v in joints[:6]],
            "slider": [round(v, 4) for v in joints[6:]],
            "bed_angles": [round(pose[3], 4), round(pose[4], 4)],
            "head_tilt": [round(p, 4), round(q, 4)],
            "tool_axis": [round(v, 6) for v in axis_b],
            "tool_axis_world": [round(v, 6) for v in axis_w],
            "tcp_world": [round(v, 4) for v in pose[:3]],
            "bed_yaw_parasitic": round(bed["yaw"], 5),
            "bed_centre_world": [round(v, 4) for v in bed["p"]],
            "tool": self.active_tool,
            "print_top": round(self.print_top, 4),
            "tool_known": self.tool_known,
            "tilt_mode": self.tilt_enabled,
            "dry_run": self.dry_run,
            "homed": bool(self.kin.head_homed and self.kin.bed_homed),
            "last_check": self.kin.last_check,
            "last_pose_error": self.last_pose_error,
            "last_pose_check": self.last_pose_check,
            "chamber_temp_max": self.chamber_max,
            "interface": "I3 v0.1",
            "joint_names": ["A1", "A2", "B1", "B2", "C1", "C2"],
        }


def load_config(config):
    return D5XKinematicsModule(config)
