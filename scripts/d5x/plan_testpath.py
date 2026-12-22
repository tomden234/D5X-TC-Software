#!/usr/bin/env python3
# DTC: plan an I3 G-code file with Klipper's own look-ahead (toolhead.py)
# and the D5X kinematics, then plot joint positions/speeds over time
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Runs without MCU and without Linux: the Klipper classes Move and
LookAheadQueue (klippy/toolhead.py), the D5X move checks and limits
(kinematics/d5x.py: check_move, calc_junction, calc_trapq_pose) and the F
conversion of the I3 module are used directly; the joints are evaluated with
kin_d5x.c and compared with the twin. Step generation (itersolve,
stepcompress) is NOT part of this; that is covered by the Kalico simulator
(run_sim.py / compare_sim.py).

    python scripts/d5x/plan_testpath.py test/d5x/i3_testpath.gcode out.png
"""

import json
import math
import os
import re
import sys
import types

if sys.platform.startswith("win"):
    for _name in ("fcntl", "termios", "pty", "tty", "grp", "resource", "pwd"):
        sys.modules.setdefault(_name, types.ModuleType(_name))

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "test", "d5x"))

import numpy as np  # noqa: E402
from d5x_testlib import make_geometry  # noqa: E402

from klippy import toolhead as th_mod  # noqa: E402
from klippy.extras import d5x_kinematics as d5x_mod  # noqa: E402
from klippy.kinematics import d5x as d5x_kin  # noqa: E402

LIMITS = dict(
    max_velocity=300.0,
    max_accel=3000.0,
    scv=5.0,
    mcr=0.5,
    max_z_velocity=200.0,
    max_z_accel=3000.0,
    bed_rate=8.0,
    bed_accel=80.0,
    head_rate=20.0,
    head_accel=200.0,
    corner_rate=1.0,
    carriage_vmax=1000.0,
    slider_vmax=50.0,
    check_len=20.0,
    check_angle=2.0,
    check_samples_max=16,
)


class Err(Exception):
    pass


def make_planner(geo):
    L = LIMITS
    printer = types.SimpleNamespace(
        command_error=Err, send_event=lambda *a: None
    )
    kin = types.SimpleNamespace(
        geo=geo,
        axis_index=4,
        head_homed=True,
        bed_homed=True,
        homing=False,
        home_pos=[0.0, -60.0, 586.9],
        printer=printer,
        ffi_main=geo.ffi,
        volume_check_always=False,
        last_check={},
        max_z_velocity=L["max_z_velocity"],
        max_z_accel=L["max_z_accel"],
        bed_rate=L["bed_rate"],
        bed_accel=L["bed_accel"],
        head_rate=L["head_rate"],
        head_accel=L["head_accel"],
        corner_rate=L["corner_rate"],
        carriage_vmax=L["carriage_vmax"],
        slider_vmax=L["slider_vmax"],
        check_len=L["check_len"],
        check_angle=L["check_angle"],
        check_samples_max=L["check_samples_max"],
    )
    for name in (
        "pose_from_position",
        "_angle_deltas",
        "calc_sync_move_d",
        "_pose_flags",
        "check_move",
        "calc_junction",
        "calc_trapq_pose",
        "position_angles",
    ):
        setattr(
            kin,
            name,
            types.MethodType(getattr(d5x_kin.D5XKinematics, name), kin),
        )
    extruder = types.SimpleNamespace(
        calc_junction=lambda prev, move, idx: move.max_cruise_v2,
        check_move=lambda move, idx: None,
    )
    th = types.SimpleNamespace(
        printer=printer,
        max_velocity=L["max_velocity"],
        max_accel=L["max_accel"],
        junction_deviation=L["scv"] ** 2
        * (math.sqrt(2.0) - 1.0)
        / L["max_accel"],
        max_accel_to_decel=L["max_accel"] * (1.0 - L["mcr"]),
        kin_sync_move_d=kin.calc_sync_move_d,
    )
    th.extra_axes = [extruder] + [d5x_kin.D5XSyncAxis(kin, c) for c in "ABPQ"]
    mod = types.SimpleNamespace(kin=kin)
    for name in ("_pose_of", "_bed_point", "_world_speed"):
        setattr(
            mod,
            name,
            types.MethodType(getattr(d5x_mod.D5XKinematicsModule, name), mod),
        )
    return kin, th, mod


def read_moves(path, start):
    pos = list(start)
    keys = {"X": 0, "Y": 1, "Z": 2, "E": 3, "A": 4, "B": 5, "P": 6, "Q": 7}
    speed = 25.0
    out = []
    for line in open(path):
        line = line.split(";")[0].strip().upper()
        if not line.startswith("G1"):
            continue
        new = list(pos)
        new[3] = pos[3]
        for k, v in re.findall(r"([XYZEABPQF])([-+]?[0-9.]+)", line):
            if k == "F":
                speed = float(v) / 60.0
            elif k == "E":
                new[3] = pos[3] + float(v)  # M83 (relative E)
            else:
                new[keys[k]] = float(v)
        out.append((pos, new, speed))
        pos = new
    return out


def main():
    src = sys.argv[1]
    dst = sys.argv[2]
    mod_g, geo = make_geometry()
    kin, th, mod = make_planner(geo)
    start = [0.0, -60.0, 586.884, 0.0, 0.0, 0.0, 0.0, 0.0]
    queue = th_mod.LookAheadQueue()
    planned = []
    for cur, new, speed in read_moves(src, start):
        if kin.axis_index is not None:
            speed = mod._world_speed(cur, new, speed)
        move = th_mod.Move(th, cur, new, speed)
        if not move.move_d:
            continue
        if move.is_kinematic_move:
            kin.check_move(move)
        queue.add_move(move)
        planned.append(move)
    queue.flush()
    # time series
    t0 = 0.0
    ts, joints, poses, tcp_v = [], [], [], []
    for mv in planned:
        dur = mv.accel_t + mv.cruise_t + mv.decel_t
        if not mv.is_kinematic_move:
            t0 += dur
            continue
        s7, r7 = kin.calc_trapq_pose(mv)
        s7, r7 = list(s7), list(r7)
        n = max(2, int(dur / 0.005))
        for k in range(n):
            t = dur * k / n
            if t < mv.accel_t:
                d = (mv.start_v + 0.5 * mv.accel * t) * t
                v = mv.start_v + mv.accel * t
            elif t < mv.accel_t + mv.cruise_t:
                ta = t - mv.accel_t
                d = (
                    mv.start_v + 0.5 * mv.accel * mv.accel_t
                ) * mv.accel_t + mv.cruise_v * ta
                v = mv.cruise_v
            else:
                td = t - mv.accel_t - mv.cruise_t
                d = (
                    (mv.start_v + 0.5 * mv.accel * mv.accel_t) * mv.accel_t
                    + mv.cruise_v * mv.cruise_t
                    + (mv.cruise_v - 0.5 * mv.accel * td) * td
                )
                v = mv.cruise_v - mv.accel * td
            p7 = [a + b * d for a, b in zip(s7, r7)]
            ts.append(t0 + t)
            poses.append(p7)
            joints.append(geo.joints(p7))
            xyz_r = math.sqrt(sum(c * c for c in r7[:3]))
            tcp_v.append(v * xyz_r)
        t0 += dur
    ts, joints, poses = np.array(ts), np.array(joints), np.array(poses)
    jv = np.gradient(joints, ts, axis=0)
    bed_rate = np.hypot(*np.gradient(poses[:, 3:5], ts, axis=0).T)
    summary = {
        "moves": len(planned),
        "duration_s": float(t0),
        "max_carriage_speed": float(np.abs(jv[:, :6]).max()),
        "max_slider_speed": float(np.abs(jv[:, 6:]).max()),
        "max_bed_tilt_rate_deg_s": float(bed_rate.max()),
        "max_tcp_speed": float(max(tcp_v)),
    }
    print(json.dumps(summary, indent=1))
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig, axs = plt.subplots(4, 1, figsize=(11, 12), sharex=True)
    for c, nm in enumerate(["A1", "A2", "B1", "B2", "C1", "C2"]):
        axs[0].plot(ts, joints[:, c], lw=1, label=nm)
    axs[0].set_ylabel("Wagen-Gelenkhoehe [mm]")
    axs[0].legend(ncol=6, fontsize=8)
    for c in range(3):
        axs[1].plot(ts, joints[:, 6 + c], lw=1, label="Bett " + "ABC"[c])
    axs[1].set_ylabel("Bettschlitten [mm]")
    axs[1].legend(ncol=3, fontsize=8)
    for c in range(3):
        axs[2].plot(ts, jv[:, 6 + c], lw=0.8)
    axs[2].axhline(LIMITS["slider_vmax"], color="r", ls="--", lw=1)
    axs[2].axhline(
        -LIMITS["slider_vmax"],
        color="r",
        ls="--",
        lw=1,
        label="Grenze 50 mm/s (I1)",
    )
    axs[2].set_ylabel("Schlittengeschw. [mm/s]")
    axs[2].legend(fontsize=8)
    axs[3].plot(ts, bed_rate, lw=0.8, label="Bett-Kipprate [Grad/s]")
    axs[3].plot(
        ts, np.array(tcp_v) / 10.0, lw=0.8, label="TCP-Geschw. Welt [mm/s / 10]"
    )
    axs[3].axhline(
        LIMITS["bed_rate"], color="r", ls="--", lw=1, label="Grenze 8 Grad/s"
    )
    axs[3].set_ylabel("Rate")
    axs[3].set_xlabel("Zeit [s] (Klipper-Look-ahead, Grenzen aus I1)")
    axs[3].legend(fontsize=8)
    fig.suptitle(
        "D5X AP9: I3-Testbahn mit Klipper-Planung (toolhead.py) und"
        " D5X-Grenzen: Gelenkverlaeufe\nDauer %.1f s, Schlitten max."
        " %.1f mm/s, Kipprate max. %.2f Grad/s"
        % (
            summary["duration_s"],
            summary["max_slider_speed"],
            summary["max_bed_tilt_rate_deg_s"],
        )
    )
    fig.tight_layout()
    fig.savefig(dst, dpi=130)
    with open(os.path.splitext(dst)[0] + ".json", "w") as f:
        json.dump(summary, f, indent=1)


if __name__ == "__main__":
    main()
