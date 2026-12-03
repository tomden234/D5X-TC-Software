#!/usr/bin/env python3
# D5X-TC: plan an I3 G-code file with Kalico's own look-ahead and the D5X
# kinematics, streaming like the toolhead (AP10)
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs without MCU and without Linux (Windows: MinGW gcc for kin_d5x.c):
the Kalico classes Move and LookAheadQueue (klippy/toolhead.py, incl. the
lazy flush of ToolHead.move), the D5X move checks and limits
(kinematics/d5x.py: check_move, calc_junction, calc_move_length,
calc_trapq_pose), the extruder rules of Kalico (kinematics/extruder.py:
check_move, calc_junction with instantaneous_corner_velocity) and
SET_VELOCITY_LIMIT. The output is the planned motion queue (what the toolhead
appends to its trapq) for the twin evaluation of AP10 (slicer repository,
src/d5x/tools/ap10_twin_eval.py).

    python scripts/d5x/plan_i3.py <file.gcode> <out.json> [--ap9]

--ap9 plans with the AP9 semantics (move length = world TCP distance, F
converted with _world_speed) for comparison; default is AP10 (move length =
TCP distance relative to the bed, kinematics hook calc_move_length).
"""

import argparse
import json
import math
import os
import re
import sys
import time
import types

if sys.platform.startswith("win"):
    for _name in ("fcntl", "termios", "pty", "tty", "grp", "resource", "pwd"):
        sys.modules.setdefault(_name, types.ModuleType(_name))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "test", "d5x"))

from d5x_testlib import make_geometry  # noqa: E402
from klippy import toolhead as th_mod  # noqa: E402
from klippy.extras import d5x_kinematics as d5x_mod  # noqa: E402
from klippy.kinematics import d5x as d5x_kin  # noqa: E402
from klippy.kinematics import extruder as ext_mod  # noqa: E402

# I1 dynamics.planner (DT2, assumed) + printer.cfg of AP9
LIMITS = dict(max_velocity=300.0, max_accel=3000.0, scv=5.0, mcr=0.5,
              max_z_velocity=200.0, max_z_accel=3000.0, bed_rate=8.0,
              bed_accel=80.0, head_rate=20.0, head_accel=200.0,
              corner_rate=1.0, carriage_vmax=1000.0, slider_vmax=50.0,
              check_len=20.0, check_angle=2.0, check_samples_max=16,
              nozzle=0.4, filament=1.75, instant_corner_v=1.0)


class PlanError(Exception):
    pass


def make_planner(geo, ap9=False, limits=None):
    L = dict(LIMITS)
    L.update(limits or {})
    printer = types.SimpleNamespace(command_error=PlanError,
                                    send_event=lambda *a: None)
    kin = types.SimpleNamespace(
        geo=geo, axis_index=4, head_homed=True, bed_homed=True, homing=False,
        home_pos=[0.0, -60.0, 586.9], printer=printer,
        ffi_main=geo.ffi, volume_check_always=False, last_check={},
        max_velocity=L["max_velocity"], max_accel=L["max_accel"],
        max_z_velocity=L["max_z_velocity"], max_z_accel=L["max_z_accel"],
        bed_rate=L["bed_rate"], bed_accel=L["bed_accel"],
        head_rate=L["head_rate"], head_accel=L["head_accel"],
        corner_rate=L["corner_rate"], carriage_vmax=L["carriage_vmax"],
        slider_vmax=L["slider_vmax"], check_len=L["check_len"],
        check_angle=L["check_angle"],
        check_samples_max=L["check_samples_max"])
    names = ["pose_from_position", "_angle_deltas", "calc_sync_move_d",
             "_pose_flags", "check_move", "calc_junction", "calc_trapq_pose",
             "position_angles"]
    if not ap9:
        names.append("calc_move_length")
    for name in names:
        setattr(kin, name, types.MethodType(
            getattr(d5x_kin.D5XKinematics, name), kin))
    # extruder: Kalico's rules (kinematics/extruder.py) on a stand-in object
    fil_area = math.pi * (L["filament"] * 0.5) ** 2
    def_ratio = 4.0 * L["nozzle"] ** 2 / fil_area
    ext = types.SimpleNamespace(
        heater=types.SimpleNamespace(can_extrude=True), printer=printer,
        nozzle_diameter=L["nozzle"], filament_area=fil_area,
        max_extrude_ratio=def_ratio,
        max_e_velocity=L["max_velocity"] * def_ratio,
        max_e_accel=L["max_accel"] * def_ratio, max_e_dist=50.0,
        instant_corner_v=L["instant_corner_v"])
    extruder = types.SimpleNamespace(
        check_move=types.MethodType(ext_mod.PrinterExtruder.check_move, ext),
        calc_junction=types.MethodType(
            ext_mod.PrinterExtruder.calc_junction, ext))
    th = types.SimpleNamespace(
        printer=printer, max_velocity=L["max_velocity"],
        max_accel=L["max_accel"], scv=L["scv"], mcr=L["mcr"],
        kin_sync_move_d=kin.calc_sync_move_d,
        kin_move_length=None if ap9 else kin.calc_move_length)

    def recalc():
        th.junction_deviation = (th.scv ** 2 * (math.sqrt(2.0) - 1.0)
                                 / th.max_accel)
        th.max_accel_to_decel = th.max_accel * (1.0 - th.mcr)

    th.recalc = recalc
    recalc()
    th.extra_axes = [extruder] + [d5x_kin.D5XSyncAxis(kin, c) for c in "ABPQ"]
    mod = types.SimpleNamespace(kin=kin)
    for name in ("_pose_of", "_bed_point", "_world_speed"):
        setattr(mod, name, types.MethodType(
            getattr(d5x_mod.D5XKinematicsModule, name), mod))
    return kin, th, mod, L


WORD = re.compile(r"([XYZEABPQF])([-+]?[0-9.]+)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gcode")
    ap.add_argument("out")
    ap.add_argument("--ap9", action="store_true",
                    help="AP9 semantics (world move length) for comparison")
    ap.add_argument("--max-moves", type=int, default=0)
    a = ap.parse_args()
    t0 = time.time()
    # head hull of printer.cfg (AP9-F15: CAD point cloud, head_hull_file)
    with open(os.path.join(ROOT, "config", "d5x", "head_hull_v12.json")) as f:
        hull = json.load(f)["points"]
    mod_g, geo = make_geometry({"head_hull_points": hull})
    kin, th, mod, L = make_planner(geo, ap9=a.ap9)
    queue = th_mod.LookAheadQueue()
    queue.set_flush_time(th_mod.BUFFER_TIME_HIGH)
    keys = {"X": 0, "Y": 1, "Z": 2, "E": 3, "A": 4, "B": 5, "P": 6, "Q": 7}
    pos = None
    speed = 25.0
    tilt = False
    out_moves = []
    print_time = 0.0
    stats = {"moves": 0, "kinematic": 0, "extrude_only": 0, "errors": [],
             "set_velocity_limit": 0}
    g1_index = -1  # index of the G1 with X/Y/Z (= row of the slicer path CSV)

    def emit(moves):
        nonlocal print_time
        for mv in moves:
            dur = mv.accel_t + mv.cruise_t + mv.decel_t
            if mv.is_kinematic_move:
                s7, r7 = kin.calc_trapq_pose(mv)
                s7, r7 = list(s7), list(r7)
            else:
                s7 = list(mv.start_pos[:3]) + [0.0] * 4
                r7 = [0.0] * 7
            out_moves.append([
                round(print_time, 7), mv.accel_t, mv.cruise_t, mv.decel_t,
                mv.start_v, mv.cruise_v, mv.end_v, mv.accel, mv.move_d,
                s7, r7, mv.start_pos[3], mv.axes_r[3],
                int(mv.is_kinematic_move), mv.d5x_line, mv.d5x_row])
            print_time += dur

    def submit(newpos, spd, line_no, row):
        nonlocal pos
        if not a.ap9:
            s = spd
        else:
            s = mod._world_speed(pos, newpos, spd)
        mv = th_mod.Move(th, pos, newpos, s)
        if not mv.move_d:
            pos = list(newpos)
            return
        mv.d5x_line = line_no
        mv.d5x_row = row
        try:
            if mv.is_kinematic_move:
                kin.check_move(mv)
            for e_index, ea in enumerate(th.extra_axes):
                if mv.axes_d[e_index + 3]:
                    ea.check_move(mv, e_index + 3)
        except PlanError as e:
            stats["errors"].append({"line": line_no, "error": str(e)})
            pos = list(newpos)
            return
        stats["moves"] += 1
        stats["kinematic" if mv.is_kinematic_move else "extrude_only"] += 1
        pos = list(mv.end_pos)
        if queue.add_move(mv):
            emit(queue.flush(lazy=True))

    for line_no, raw in enumerate(open(a.gcode, encoding="utf-8"), 1):
        line = raw.split(";")[0].strip()
        up = line.upper()
        if not up:
            continue
        if up.startswith("D5X_TILT"):
            tilt = up.split()[-1] in ("ON", "1")
            if not tilt:
                break  # end of the tilted program (PRINT_END follows)
            continue
        if up.startswith("SET_VELOCITY_LIMIT"):
            for k, v in re.findall(r"(\w+)=([-+0-9.]+)", up):
                if k == "ACCEL":
                    th.max_accel = float(v)
                elif k == "VELOCITY":
                    th.max_velocity = float(v)
                elif k == "MINIMUM_CRUISE_RATIO":
                    th.mcr = float(v)
                elif k == "SQUARE_CORNER_VELOCITY":
                    th.scv = float(v)
            th.recalc()
            stats["set_velocity_limit"] += 1
            continue
        if up.startswith("D5X_PARK_BED"):
            emit(queue.flush())
            break  # tool change: not part of this evaluation
        if not up.startswith("G1") and not up.startswith("G0"):
            continue
        words = dict(WORD.findall(up))
        has_xyz = any(k in words for k in "XYZ")
        if has_xyz:
            g1_index += 1
        if "F" in words:
            speed = float(words["F"]) / 60.0
        if pos is None:
            if not has_xyz:
                continue
            # start at the first pose of the program (approach from park is
            # not part of the evaluation)
            pos = [0.0] * 8
            for k, v in words.items():
                if k in keys and k != "E":
                    pos[keys[k]] = float(v)
            continue
        new = list(pos)
        for k, v in words.items():
            if k == "E":
                new[3] = pos[3] + float(v)  # M83
            elif k in keys:
                new[keys[k]] = float(v) if tilt or keys[k] < 4 else 0.0
        submit(new, speed, line_no, g1_index if has_xyz else -1)
        if a.max_moves and stats["moves"] >= a.max_moves:
            break
    emit(queue.flush())
    stats["duration_s"] = print_time
    stats["seconds"] = round(time.time() - t0, 1)
    res = {"semantics": "ap9" if a.ap9 else "ap10", "gcode": a.gcode,
           "limits": L, "stats": stats,
           "fields": ["t", "accel_t", "cruise_t", "decel_t", "start_v",
                      "cruise_v", "end_v", "accel", "move_d", "start7",
                      "axes_r7", "e0", "e_r", "kinematic", "line", "row"],
           "moves": out_moves}
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, separators=(",", ":"))
    print("%s: %d moves (%d kinematic), %.1f s planned, %d errors, %.1f s"
          % (res["semantics"], stats["moves"], stats["kinematic"],
             print_time, len(stats["errors"]), stats["seconds"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
