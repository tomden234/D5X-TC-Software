# DTC kinematics: linear delta head (6 arms; 3 carriages in CAD v15, 6 in v12) + bed
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# New file of the DTC fork of Kalico (AGPL-3.0-or-later). The step
# generation runs in C (klippy/chelper/kin_d5x.c); this module only reads the
# configuration, checks every move against the machine limits and handles
# homing. G-code commands of interface I3 live in extras/d5x_kinematics.py.
"""Kinematics `d5x` (config: [printer] kinematics: d5x + [d5x_kinematics]).

Toolhead position: [X, Y, Z, E, A, B, P, Q] (I3 v0.1)
  X Y Z  TCP in machine world coordinates; A B bed angles; P Q head tilt and
  azimuth. A, B, P, Q are registered as extra toolhead axes and are moved
  synchronously with X/Y/Z in the toolhead trapq (trapq_append_axes).
Steppers: carriage_count 3 (CAD v15, default): [stepper_a] [stepper_b]
          [stepper_c], one carriage per tower with a parallel arm pair (both
          arms of a pair have the same joint height while the head is level);
          carriage_count 6 (CAD v12): [stepper_a1] .. [stepper_c2].
          Carriage coordinate = carriage joint height, world z, mm.
          [stepper_bed_a] .. [stepper_bed_c] (bed slider: pivot height
          relative to the flat bed, mm)
"""

import json
import logging
import math
import os

from klippy import chelper, stepper
from klippy.extras import force_move
from klippy.extras import homing as homing_mod

from . import d5x_geometry as d5xg

SYNC_AXES = "ABPQ"


def _floatlist(cfg, name, default, count=None):
    raw = cfg.get(name, None)
    if raw is None:
        return list(default)
    try:
        vals = [
            float(v) for v in raw.replace("\n", ",").split(",") if v.strip()
        ]
    except ValueError:
        raise cfg.error(
            "Unable to parse option '%s' in section '%s'"
            % (name, cfg.get_name())
        )
    if count is not None and len(vals) != count:
        raise cfg.error(
            "Option '%s' in section '%s' needs %d values"
            % (name, cfg.get_name(), count)
        )
    return vals


def _hull(cfg, default):
    raw = cfg.get("head_hull", None)
    if raw is None:
        return list(default)
    out = []
    for item in raw.replace("\n", ",").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            h, r = [float(v) for v in item.split(":")]
        except ValueError:
            raise cfg.error("head_hull needs 'height:radius' pairs")
        out.append((h, r))
    return out


def read_geometry_params(cfg):
    """[d5x_kinematics] options -> geometry parameters (d5x_geometry)."""
    D = d5xg.DEFAULTS
    p = {}
    p["tower_angles"] = _floatlist(cfg, "tower_angles", D["tower_angles"], 3)
    if cfg.get("joint_angles", None) is not None:
        p["joint_angles"] = _floatlist(cfg, "joint_angles", None, 3)
    p["towers_center"] = _floatlist(cfg, "towers_center", D["towers_center"], 2)
    p["tower_radius_extra"] = _floatlist(
        cfg, "tower_radius_extra", D["tower_radius_extra"], 3
    )
    for name in ("effector_joints",):
        p[name] = _floatlist(cfg, name, D[name], 12)
    for name in ("effector_cone_axes", "carriage_cone_axes"):
        p[name] = _floatlist(cfg, name, D[name], 18)
    scalars = [
        "carriage_joint_radius",
        "arm_length",
        "joint_plane_height",
        "arm_angle_max",
        "effector_cone_limit",
        "carriage_cone_limit",
        "error_amplification_max",
        "carriage_z_min",
        "carriage_z_max",
        "bed_star_joint_radius",
        "bed_star_joint_z",
        "bed_slider_pivot_radius",
        "bed_strut_length",
        "bed_heave",
        "bed_tilt_max",
        "bed_slider_min",
        "bed_slider_max",
        "bed_strut_lean_min",
        "bed_strut_lean_max",
        "bed_condition_max",
        "print_radius",
        "print_height",
        "plate_radius",
        "clearance",
    ]
    for name in scalars:
        p[name] = cfg.getfloat(name, D[name])
    name = "carriage_joint_tangential_offset"
    if cfg.get(name, None) is None:
        p[name] = D[name]
    else:
        v = cfg.getfloatlist(name)
        if len(v) not in (1, 3):
            raise cfg.error(
                "d5x: %s needs 1 value or one per tower (A, B, C)" % name
            )
        p[name] = v[0] if len(v) == 1 else list(v)
    p["head_hull"] = _hull(cfg, D["head_hull"])
    hull_file = cfg.get("head_hull_file", None)
    if hull_file is not None:
        path = os.path.expanduser(hull_file)
        if not os.path.isabs(path):
            base = cfg.get_printer().get_start_args().get("config_file", "")
            path = os.path.join(os.path.dirname(os.path.abspath(base)), path)
        try:
            with open(path, "r") as f:
                p["head_hull_points"] = json.load(f)["points"]
        except (OSError, ValueError, KeyError) as e:
            raise cfg.error(
                "d5x: cannot read head_hull_file '%s': %s" % (path, e)
            )
    return p


class D5XSyncAxis:
    """Extra toolhead axis (A, B, P or Q) moved by the D5X kinematics.

    The motion itself is part of the toolhead trapq (kinematics), so
    process_move() does nothing; checks are done by D5XKinematics.check_move.
    """

    def __init__(self, kin, gcode_id):
        self.kin = kin
        self.gcode_id = gcode_id

    def get_name(self):
        return "d5x_axis_" + self.gcode_id.lower()

    def get_axis_gcode_id(self):
        return self.gcode_id

    def get_trapq(self):
        return None

    def check_move(self, move, ea_index):
        pass

    def process_move(self, print_time, move, ea_index):
        pass

    def calc_junction(self, prev_move, move, ea_index):
        if self.gcode_id != "A":
            return move.max_cruise_v2
        return self.kin.calc_junction(prev_move, move)


class D5XBedHoming:
    """Toolhead stand-in for homing the three bed sliders.

    During bed homing each slider stepper temporarily gets a cartesian
    stepper kinematics on a private trapq (slider A = x, B = y, C = z), so
    the sliders move together, stop at their own endstops and can then be
    moved individually to the flat bed (pattern of manual_stepper)."""

    def __init__(self, kin, config):
        self.kin = kin
        self.printer = kin.printer
        self.motion_queuing = self.printer.load_object(config, "motion_queuing")
        self.trapq = self.motion_queuing.allocate_trapq()
        self.trapq_append = self.motion_queuing.lookup_trapq_append()
        self.pos = [0.0, 0.0, 0.0]
        self.next_cmd_time = 0.0
        self.accel = 0.0

    def _toolhead(self):
        return self.printer.lookup_object("toolhead")

    def _sync_print_time(self):
        toolhead = self._toolhead()
        print_time = toolhead.get_last_move_time()
        if self.next_cmd_time > print_time:
            toolhead.dwell(self.next_cmd_time - print_time)
        else:
            self.next_cmd_time = print_time

    def _attach(self):
        for k, rail in enumerate(self.kin.bed_rails):
            rail.setup_itersolve("cartesian_stepper_alloc", b"xyz"[k : k + 1])
            rail.set_trapq(self.trapq)

    def _detach(self):
        toolhead = self._toolhead()
        for k, rail in enumerate(self.kin.bed_rails):
            rail.setup_itersolve(
                "d5x_slider_stepper_alloc", self.kin.geo.geom, k
            )
            rail.set_trapq(toolhead.get_trapq())

    # Toolhead interface used by homing.HomingMove
    def flush_step_generation(self):
        self._toolhead().flush_step_generation()

    def get_position(self):
        return list(self.pos) + [0.0]

    def set_position(self, newpos, homing_axes=""):
        self.flush_step_generation()
        self.pos = [float(v) for v in newpos[:3]]
        for rail in self.kin.bed_rails:
            rail.set_position(self.pos)

    def get_last_move_time(self):
        self._sync_print_time()
        return self.next_cmd_time

    def dwell(self, delay):
        self.next_cmd_time += max(0.0, delay)

    def _submit_move(self, movetime, newpos, speed, accel):
        d = [float(n) - p for n, p in zip(newpos[:3], self.pos)]
        dist = math.sqrt(sum(v * v for v in d))
        if dist < 1e-9:
            return movetime
        axis_r, accel_t, cruise_t, cruise_v = force_move.calc_move_time(
            dist, speed, accel
        )
        r = [v / dist for v in d]
        self.trapq_append(
            self.trapq,
            movetime,
            accel_t,
            cruise_t,
            accel_t,
            self.pos[0],
            self.pos[1],
            self.pos[2],
            r[0],
            r[1],
            r[2],
            0.0,
            cruise_v,
            accel,
        )
        self.pos = [float(v) for v in newpos[:3]]
        return movetime + accel_t + cruise_t + accel_t

    def drip_move(self, newpos, speed, drip_completion):
        self._sync_print_time()
        start_time = self.next_cmd_time
        end_time = self._submit_move(start_time, newpos, speed, self.accel)
        self.motion_queuing.drip_update_time(
            start_time, end_time, drip_completion
        )
        self.motion_queuing.wipe_trapq(self.trapq)
        for rail in self.kin.bed_rails:
            rail.set_position(self.pos)
        self._sync_print_time()

    def move(self, newpos, speed):
        self._sync_print_time()
        self.next_cmd_time = self._submit_move(
            self.next_cmd_time, newpos, speed, self.accel
        )
        self.motion_queuing.note_mcu_movequeue_activity(self.next_cmd_time)
        self._sync_print_time()

    def get_kinematics(self):
        return self

    def get_steppers(self):
        return [s for rail in self.kin.bed_rails for s in rail.get_steppers()]

    def calc_position(self, stepper_positions):
        return [
            stepper_positions[rail.get_name()] for rail in self.kin.bed_rails
        ]

    # Homing sequence
    def home(self, gcmd):
        kin = self.kin
        rails = kin.bed_rails
        infos = [rail.get_homing_info() for rail in rails]
        hi = infos[0]
        ends = [h.position_endstop for h in infos]
        sign = 1.0 if hi.positive_dir else -1.0
        travel = 1.5 * (
            kin.geo.params["bed_slider_max"] - kin.geo.params["bed_slider_min"]
        )
        endstops = [es for rail in rails for es in rail.get_endstops()]
        self.accel = hi.accel or kin.bed_homing_accel
        self._toolhead().flush_step_generation()
        self._attach()
        try:
            self.set_position([e - sign * travel for e in ends])
            hmove = homing_mod.HomingMove(self.printer, endstops, self, gcmd)
            hmove.homing_move(ends + [0.0], hi.speed)
            if hi.retract_dist:
                retract = [e - sign * hi.retract_dist for e in ends]
                self.move(retract, hi.retract_speed)
                self.set_position(
                    [e - sign * 2.0 * hi.retract_dist for e in ends]
                )
                hmove = homing_mod.HomingMove(
                    self.printer, endstops, self, gcmd
                )
                hmove.homing_move(ends + [0.0], hi.second_homing_speed)
            # True slider positions: endstop + overtravel after the trigger
            self.flush_step_generation()
            true_pos = list(ends)
            for k, rail in enumerate(rails):
                names = [s.get_name() for s in rail.get_steppers()]
                for sp in hmove.stepper_positions:
                    if sp.stepper_name == names[0] and sp.trig_pos is not None:
                        true_pos[k] = (
                            ends[k]
                            + (sp.halt_pos - sp.trig_pos)
                            * sp.stepper.get_step_dist()
                        )
            self.set_position(true_pos)
            # Move to the flat bed at the configured heave
            target = kin.geo.bed_ik(0.0, 0.0)["slider"]
            self.move(target, hi.speed)
            self.flush_step_generation()
        finally:
            self._detach()


class D5XKinematics:
    def __init__(self, toolhead, config):
        self.printer = config.get_printer()
        self.toolhead = toolhead
        if not config.has_section("d5x_kinematics"):
            raise config.error(
                "kinematics 'd5x' needs a [d5x_kinematics] section"
            )
        dcfg = config.getsection("d5x_kinematics")
        # D5X 2026-12-03 (Tom): fixed bed and level head. "fixed" needs no
        # [stepper_bed_*] sections; A/B stay 0. head_tilt_enabled: False
        # keeps P/Q at 0 until the head tilt is wanted again (I1 1.2).
        self.bed_fixed = dcfg.getchoice(
            "bed_kinematics", {"3-PRS": False, "fixed": True}, "3-PRS"
        )
        self.head_tilt_enabled = dcfg.getboolean("head_tilt_enabled", True)
        # D5X CAD v15: one carriage (= one motor) per tower. The two arms of
        # a tower share the carriage joint height, which only works for a
        # level head. carriage_count: 6 keeps the v12 layout (one stepper per
        # arm, head tilt possible).
        self.carriage_count = dcfg.getchoice(
            "carriage_count", {"3": 3, "6": 6}, "3"
        )
        if self.carriage_count == 3 and self.head_tilt_enabled:
            raise config.error(
                "d5x: carriage_count 3 (one carriage per tower) needs"
                " head_tilt_enabled: False"
            )
        if self.carriage_count == 3:
            names = d5xg.CARRIAGE_NAMES
            self.arm_of_rail = [0, 2, 4]  # first arm of each tower
        else:
            names = d5xg.ARM_NAMES
            self.arm_of_rail = list(range(6))
        # Rails: carriages (joint height, world z), 3 bed sliders (pivot
        # height relative to the flat bed; position_min/max = slider stroke)
        self.head_rails = [
            stepper.LookupMultiRail(
                config.getsection("stepper_" + name), need_position_minmax=False
            )
            for name in names
        ]
        self.bed_rails = (
            []
            if self.bed_fixed
            else [
                stepper.LookupMultiRail(
                    config.getsection("stepper_bed_" + name)
                )
                for name in d5xg.LEG_NAMES
            ]
        )
        params = read_geometry_params(dcfg)
        ranges = [r.get_range() for r in self.bed_rails]
        params["bed_slider_min"] = max(
            [params["bed_slider_min"]] + [lo for lo, hi in ranges]
        )
        params["bed_slider_max"] = min(
            [params["bed_slider_max"]] + [hi for lo, hi in ranges]
        )
        ffi_main, ffi_lib = chelper.get_ffi()
        self.ffi_main, self.ffi_lib = ffi_main, ffi_lib
        self.geo = d5xg.D5XGeometry(params, ffi_main, ffi_lib)
        for idx, rail in enumerate(self.head_rails):
            rail.setup_itersolve(
                "d5x_carriage_stepper_alloc",
                self.geo.geom,
                self.arm_of_rail[idx],
            )
        for idx, rail in enumerate(self.bed_rails):
            rail.setup_itersolve("d5x_slider_stepper_alloc", self.geo.geom, idx)
        self.rails = self.head_rails + self.bed_rails
        for s in self.get_steppers():
            s.set_trapq(toolhead.get_trapq())
        # Velocity limits (I1 dynamics.planner, assumed start values)
        self.max_velocity, self.max_accel = toolhead.get_max_velocity()
        self.max_z_velocity = dcfg.getfloat(
            "max_z_velocity",
            self.max_velocity,
            above=0.0,
            maxval=self.max_velocity,
        )
        self.max_z_accel = dcfg.getfloat(
            "max_z_accel", self.max_accel, above=0.0, maxval=self.max_accel
        )
        self.bed_rate = dcfg.getfloat("max_bed_tilt_velocity", 8.0, above=0.0)
        self.bed_accel = dcfg.getfloat("max_bed_tilt_accel", 80.0, above=0.0)
        self.head_rate = dcfg.getfloat(
            "max_head_tilt_velocity", 20.0, above=0.0
        )
        self.head_accel = dcfg.getfloat("max_head_tilt_accel", 200.0, above=0.0)
        self.corner_rate = dcfg.getfloat(
            "angular_corner_velocity", 1.0, above=0.0
        )
        self.carriage_vmax = dcfg.getfloat(
            "max_carriage_velocity", 1000.0, above=0.0
        )
        self.slider_vmax = dcfg.getfloat("max_slider_velocity", 50.0, above=0.0)
        self.bed_homing_accel = dcfg.getfloat(
            "bed_homing_accel", 100.0, above=0.0
        )
        self.check_len = dcfg.getfloat("check_segment_length", 20.0, above=0.0)
        self.check_angle = dcfg.getfloat("check_segment_angle", 2.0, above=0.0)
        self.check_samples_max = dcfg.getint(
            "check_max_samples", 16, minval=1, maxval=256
        )
        self.volume_check_always = dcfg.getboolean(
            "build_volume_check_always", False
        )
        # (x, y, reach) while d5x_druckausgleich measures: only there a head move may extrude outside the build volume
        self.purge_spot = None
        # Head home pose: forward kinematics of the carriage endstops
        ends = [r.get_homing_info().position_endstop for r in self.head_rails]
        guess = [0.0, 0.0, max(ends) - 900.0, 0.0, 0.0, 0.0]
        home, it = self.geo.head_fk(self._arm_heights(ends), guess)
        if home is None:
            raise config.error(
                "d5x: carriage position_endstop values have"
                " no head pose (forward kinematics failed)"
            )
        p_home, q_home = d5xg.head_angles(home[3], home[4])
        if p_home > 0.05 or abs(home[5]) > 0.05:
            hint = self.geo.head_ik(self.geo.pose7(0.0, 0.0, home[2]))
            hint = [hint[k] for k in self.arm_of_rail]
            raise config.error(
                "d5x: the carriage position_endstop values describe a tilted"
                " head (tilt %.3f deg, yaw %.3f deg). For an untilted home"
                " pose at z=%.2f use: %s"
                % (
                    p_home,
                    home[5],
                    home[2],
                    ", ".join("%.3f" % v for v in hint),
                )
            )
        self.home_pos = [home[0], home[1], home[2]]
        self.carriage_travel = (
            self.geo.params["carriage_z_max"]
            - self.geo.params["carriage_z_min"]
        )
        logging.info("d5x: head home pose %s", self.home_pos)
        # State
        self.head_homed = self.bed_homed = False
        self.homing = False
        self.keep_step_grid = False  # see set_position()
        self.axis_index = None  # index of A in the toolhead position
        self.sync_axes = [D5XSyncAxis(self, c) for c in SYNC_AXES]
        self.bed_homing = D5XBedHoming(self, config)
        self.last_check = {"ok": True, "codes": []}
        self.printer.register_event_handler(
            "klippy:connect", self._handle_connect
        )
        self.set_position([0.0, 0.0, 0.0], "")

    def _arm_heights(self, zc):
        """Carriage heights -> joint heights of the six arms (the arms of one
        tower share their carriage)."""
        if self.carriage_count == 3:
            return [zc[k // 2] for k in range(6)]
        return list(zc)

    def _handle_connect(self):
        # Register A, B, P, Q as extra toolhead axes (G-code letters)
        toolhead = self.printer.lookup_object("toolhead")
        self.axis_index = len(toolhead.get_position())
        for ax in self.sync_axes:
            toolhead.add_extra_axis(ax, 0.0)

    # ------------------------------------------------------------------ poses
    def pose_from_position(self, pos):
        k = self.axis_index
        if k is not None and len(pos) >= k + 4:
            a, b, p, q = pos[k : k + 4]
        else:
            a = b = p = q = 0.0
        i, j = d5xg.head_axis(p, q)
        return [pos[0], pos[1], pos[2], a, b, i, j]

    def position_angles(self, pos):
        k = self.axis_index
        if k is not None and len(pos) >= k + 4:
            return list(pos[k : k + 4])
        return [0.0, 0.0, 0.0, 0.0]

    def calc_trapq_position(self, pos):
        return self.ffi_main.new("double[7]", self.pose_from_position(pos))

    def calc_trapq_pose(self, move):
        start = self.pose_from_position(move.start_pos)
        end = self.pose_from_position(move.end_pos)
        inv_d = 1.0 / move.move_d
        axes_r = list(move.axes_r[:3]) + [
            (e - s) * inv_d for s, e in zip(start[3:], end[3:])
        ]
        return (
            self.ffi_main.new("double[7]", start),
            self.ffi_main.new("double[7]", axes_r),
        )

    def _angle_deltas(self, start, end):
        d_bed = math.hypot(end[3] - start[3], end[4] - start[4])
        d_head = d5xg.axis_angle_deg(start[5], start[6], end[5], end[6])
        return d_bed, d_head

    def calc_sync_move_d(self, start_pos, end_pos):
        """Virtual length (deg) of a move that only changes angles."""
        start = self.pose_from_position(start_pos)
        end = self.pose_from_position(end_pos)
        d_bed, d_head = self._angle_deltas(start, end)
        return math.sqrt(d_bed * d_bed + d_head * d_head)

    # ------------------------------------------------------------------ Klipper API
    def get_steppers(self):
        return [s for rail in self.rails for s in rail.get_steppers()]

    def calc_position(self, stepper_positions):
        zc = [stepper_positions[rail.get_name()] for rail in self.head_rails]
        cur = self.pose_from_position(self.toolhead.get_position())
        res, it = self.geo.head_fk(
            self._arm_heights(zc), cur[:3] + cur[5:7] + [0.0]
        )
        if res is None:
            # not a set of positions (eg homing distance check): mean height
            return [0.0, 0.0, sum(zc) / len(zc)]
        return res[:3]

    def calc_bed_angles(self, stepper_positions):
        sl = [stepper_positions[rail.get_name()] for rail in self.bed_rails]
        res, it = self.geo.bed_fk(sl, [0.0, 0.0, self.geo.params["bed_heave"]])
        return res

    def set_position(self, newpos, homing_axes):
        pos = list(self.toolhead.get_position())
        pos[:3] = newpos[:3]
        arr = self.calc_trapq_position(pos)
        keep = self.keep_step_grid and not homing_axes
        for s in self.get_steppers():
            # Bookkeeping set_position of the D5X commands (angles reset at
            # P = 0 by D5X_TILT OFF / D5X_PARK_BED, tool offset by
            # D5X_SET_TOOL): a joint within half a step of its step grid
            # keeps the grid. Re-anchoring it at the exact joint value would
            # shift it by up to half a step on every call, and the shifts
            # add up over many tool changes. Homing is not affected.
            if keep:
                q = s.calc_position_from_axes(arr)
                if (
                    abs(q - s.get_commanded_position())
                    <= 0.5 * s.get_step_dist() + 1e-9
                ):
                    continue
            s.set_position_axes(arr)
        if homing_axes == "xyz":
            self.head_homed = True

    def note_z_not_homed(self):
        self.clear_homing_state("z")

    def clear_homing_state(self, clear_axes):
        if clear_axes:
            self.head_homed = self.bed_homed = False

    def home(self, homing_state):
        # All axes are homed together: first the head (carriages up to their
        # endstops), then the bed sliders (to their endstops, then flat).
        homing_state.set_axes([0, 1, 2])
        toolhead = self.toolhead
        pos = toolhead.get_position()
        k = self.axis_index
        if k is not None:
            # angles are unknown until homed: reset them without motion
            for idx in range(k, k + 4):
                pos[idx] = 0.0
            toolhead.set_position(pos)
        forcepos = list(self.home_pos)
        forcepos[2] = self.home_pos[2] - 1.5 * self.carriage_travel
        self.homing = True
        try:
            homing_state.home_rails(self.head_rails, forcepos, self.home_pos)
            if not self.bed_fixed:
                self.bed_homing.home(getattr(homing_state, "gcmd", None))
        finally:
            self.homing = False
        self.bed_homed = True
        pos = toolhead.get_position()
        if k is not None:
            for idx in range(k, k + 4):
                pos[idx] = 0.0
        toolhead.set_position(pos, homing_axes="xyz")

    def _pose_flags(self, move, start, end):
        flags = d5xg.CF_AMPLIFICATION | d5xg.CF_BED_COND | d5xg.CF_COLLISION
        extruding = len(move.axes_d) > 3 and move.axes_d[3] > 0.0
        tilted = any(abs(v) > 1e-9 for v in start[3:] + end[3:])
        if extruding and not tilted and self._at_purge_spot(start, end):
            extruding = False
        if extruding or tilted or self.volume_check_always:
            flags |= d5xg.CF_VOLUME
        return flags

    def _at_purge_spot(self, start, end):
        if self.purge_spot is None:
            return False
        x, y, reach = self.purge_spot
        return all(
            abs(p[0] - x) <= reach and abs(p[1] - y) <= reach
            for p in (start, end)
        )

    def check_move(self, move):
        if not self.head_homed or not (self.bed_homed or self.homing):
            raise move.move_error("Must home first")
        if self.homing and list(move.end_pos[:3]) == list(self.home_pos):
            # homing move: starts at a virtual position far below the
            # endstops (like delta homing), only the end pose is real
            return
        start = self.pose_from_position(move.start_pos)
        end = self.pose_from_position(move.end_pos)
        angles = self.position_angles(move.end_pos)
        if self.bed_fixed and any(abs(v) > 1e-9 for v in angles[:2]):
            raise move.move_error("D5X: the bed is fixed, A and B must be 0")
        if not self.head_tilt_enabled and any(
            abs(v) > 1e-9 for v in angles[2:]
        ):
            raise move.move_error(
                "D5X: head tilt is off, P and Q must be 0 (head_tilt_enabled)"
            )
        d_bed, d_head = self._angle_deltas(start, end)
        xyz_d = math.sqrt(sum(d * d for d in move.axes_d[:3]))
        samples = max(
            1,
            int(math.ceil(xyz_d / self.check_len)),
            int(math.ceil(max(d_bed, d_head) / self.check_angle)),
        )
        samples = min(samples, self.check_samples_max)
        flags = self._pose_flags(move, start, end)
        bits, out = self.geo.check_segment(
            start, end, move.move_d, samples, flags
        )
        if bits:
            codes = d5xg.violation_codes(bits)
            self.last_check = {
                "ok": False,
                "codes": codes,
                "pose": [round(v, 4) for v in move.end_pos],
            }
            self.printer.send_event("d5x:pose_error", codes, move.end_pos)
            raise move.move_error(
                "D5X pose check failed (%s)" % (",".join(codes),)
            )
        self.last_check = {"ok": True, "codes": []}
        move_d = move.move_d
        # TCP z (like delta)
        if move.axes_d[2]:
            z_ratio = move_d / abs(move.axes_d[2])
            move.limit_speed(
                self.max_z_velocity * z_ratio, self.max_z_accel * z_ratio
            )
        # joint speeds (sampled ratio joint travel / move distance)
        if out[0] > 1e-12:
            move.limit_speed(self.carriage_vmax / out[0], move.accel)
        if out[1] > 1e-12:
            move.limit_speed(self.slider_vmax / out[1], move.accel)
        # angular rates and accelerations
        if d_bed > 1e-9:
            r = move_d / d_bed
            move.limit_speed(self.bed_rate * r, self.bed_accel * r)
        if d_head > 1e-9:
            r = move_d / d_head
            move.limit_speed(self.head_rate * r, self.head_accel * r)

    def calc_junction(self, prev_move, move):
        # The TCP speed must stay continuous: no junction speed between a
        # pure angle move and a move with TCP travel
        prev_xyz = any(prev_move.axes_d[:3])
        cur_xyz = any(move.axes_d[:3])
        if prev_xyz != cur_xyz:
            return 0.0
        # Limit jumps of the angular rates (deg per unit distance)
        s0 = self.pose_from_position(prev_move.start_pos)
        e0 = self.pose_from_position(prev_move.end_pos)
        s1 = self.pose_from_position(move.start_pos)
        e1 = self.pose_from_position(move.end_pos)
        rad = 180.0 / math.pi
        diff = 0.0
        for idx, scale in ((3, 1.0), (4, 1.0), (5, rad), (6, rad)):
            r0 = (e0[idx] - s0[idx]) / prev_move.move_d
            r1 = (e1[idx] - s1[idx]) / move.move_d
            diff = max(diff, abs(r1 - r0) * scale)
        if diff > 1e-12:
            return (self.corner_rate / diff) ** 2
        return move.max_cruise_v2

    def get_status(self, eventtime):
        r = self.geo.params["print_radius"]
        homed = "xyz" if (self.head_homed and self.bed_homed) else ""
        return {
            "homed_axes": homed,
            "axis_minimum": self.toolhead.Coord(-r, -r, 0.0, 0.0),
            "axis_maximum": self.toolhead.Coord(
                r, r, self.geo.params["print_height"], 0.0
            ),
            "cone_start_z": self.home_pos[2],
        }


def load_kinematics(toolhead, config):
    return D5XKinematics(toolhead, config)
