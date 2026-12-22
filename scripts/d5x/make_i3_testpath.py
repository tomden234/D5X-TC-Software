#!/usr/bin/env python3
# DTC: generate I3 (v0.1) test G-code with the digital twin (RTCP)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes I3 G-code test files. Paths are defined in BED coordinates (like a
slicer does), the twin (d5x_twin.Kinematics.state) turns them into machine
poses (TCP in world coordinates incl. the parasitic bed shift, A/B, P/Q),
exactly as I3 v0.1 / R1-F10 require (the slicer computes the kinematics).

    python scripts/d5x/make_i3_testpath.py <out_dir>

Outputs: i3_testpath.gcode (valid, all poses checked by the twin incl. CAD
collision if the converted geometry is available), i3_unreachable.gcode
(valid start, then poses the firmware must reject), i3_testpath.json
(waypoints with twin joint values for the comparison)."""

import json
import math
import os
import sys

import numpy as np
from d5x_twin import Kinematics, load_machine, reach
from d5x_twin.transforms import EZ, rot_tilt


def head_pq(axis_world):
    n = np.asarray(axis_world, float)
    n = n / np.linalg.norm(n)
    p = math.degrees(math.acos(max(-1.0, min(1.0, n[2]))))
    q = math.degrees(math.atan2(n[1], n[0])) % 360.0 if p > 1e-9 else 0.0
    return p, q


class PathBuilder:
    def __init__(self, kin, rch):
        self.kin = kin
        self.rch = rch
        self.lines = []
        self.points = []

    def add(
        self,
        point_bed,
        bed_ab=(0.0, 0.0),
        rel_tilt=(0.0, 0.0),
        f=None,
        e=None,
        check=True,
        comment=None,
        tool=3,
    ):
        """point_bed: TCP in bed coordinates; rel_tilt: (tilt, azimuth) of
        the tool axis relative to the bed normal (bed frame)."""
        nb = rot_tilt(rel_tilt[1], rel_tilt[0]) @ EZ
        st = self.kin.state(point_bed, nb, bed_ab, tool)
        p, q = head_pq(st.axis_world)
        x, y, z = st.tcp_world
        if check:
            r = self.rch.check_state(st, point_bed)
            if not r.ok:
                raise ValueError(
                    "pose not reachable: %s %s"
                    % (point_bed, [c["code"] for c in r.reasons])
                )
        words = "G1 X%.4f Y%.4f Z%.4f A%.4f B%.4f P%.4f Q%.4f" % (
            x,
            y,
            z,
            bed_ab[0],
            bed_ab[1],
            p,
            q,
        )
        if e is not None:
            words += " E%.5f" % e
        if f is not None:
            words += " F%d" % f
        if comment:
            words += " ; " + comment
        self.lines.append(words)
        self.points.append(
            {
                "bed_point": [float(v) for v in point_bed],
                "pose": [
                    float(x),
                    float(y),
                    float(z),
                    bed_ab[0],
                    bed_ab[1],
                    p,
                    q,
                ],
                "carriage_z": st.head.zc.round(6).tolist(),
                "slider": st.bed.slider.round(6).tolist(),
            }
        )

    def raw(self, line):
        self.lines.append(line)


def build_valid(kin, rch):
    pb = PathBuilder(kin, rch)
    pb.raw("; DTC I3 v0.1 test path (generated with the digital twin)")
    pb.raw("G28")
    pb.raw("G90")
    pb.raw("M83")
    pb.raw("D5X_TILT ON")
    # 1) flat first layer square 120 x 120 at 0.3 mm
    pb.add((-60, -60, 5.0), f=9000, comment="approach")
    pb.add((-60, -60, 0.3), f=1200)
    for corner in ((60, -60), (60, 60), (-60, 60), (-60, -60)):
        pb.add((corner[0], corner[1], 0.3), e=4.0, f=3000)
    pb.add((-60, -60, 20.0), f=3000, comment="lift")
    pb.raw("D5X_DUMP_TRAPQ ; test only: trapq history for the comparison")
    # 2) circle R 60 at h 20 with a rotating bed tilt of 15 deg (dynamic)
    n_seg = 72
    for k in range(n_seg + 1):
        phi = 2.0 * math.pi * k / n_seg
        tilt_dir = phi
        a = -15.0 * math.sin(tilt_dir)
        b = 15.0 * math.cos(tilt_dir)
        pt = (60.0 * math.cos(phi), 60.0 * math.sin(phi), 20.0)
        pb.add(
            pt,
            bed_ab=(a, b),
            e=None if k == 0 else 0.15,
            f=1200 if k else 600,
            comment="dynamic tilt" if k in (0, n_seg) else None,
        )
    pb.raw("D5X_DUMP_TRAPQ")
    # 3) bed fixed (A 10), head tilted 12 deg relative to the bed normal
    for k in range(25):
        phi = 2.0 * math.pi * k / 24
        pt = (40.0 * math.cos(phi), 40.0 * math.sin(phi), 40.0)
        pb.add(
            pt,
            bed_ab=(10.0, 0.0),
            rel_tilt=(12.0, math.degrees(phi)),
            e=None if k == 0 else 0.1,
            f=1800,
        )
    pb.raw("D5X_DUMP_TRAPQ")
    # 4) pure tilt move: the TCP stays in place, the bed returns to 0 deg
    last = pb.points[-1]["pose"]
    pb.raw("G1 A0 B0 P0 F600 ; pure angle move (TCP fixed in the world)")
    # 5) tilt off and park
    pb.raw("D5X_TILT OFF LIFT=%.1f" % (last[2] + 10.0))
    pb.raw("D5X_PARK_BED")
    pb.raw("M400")
    pb.raw("GET_POSITION")
    pb.raw("D5X_DUMP_TRAPQ")
    return pb


def build_unreachable(kin, rch):
    pb = PathBuilder(kin, rch)
    pb.raw(
        "; DTC I3 v0.1 test: valid start, then poses the firmware"
        " must reject (no partial motion)"
    )
    pb.raw("G28")
    pb.raw("G90")
    pb.raw("D5X_TILT ON")
    pb.add((0, 0, 50.0), f=6000, comment="valid")
    pb.add((20, 0, 50.0), bed_ab=(10.0, 0.0), f=3000, comment="valid")
    pb.raw("M400")
    pb.raw("GET_POSITION")
    pb.raw("G1 X20 Y0 Z50 A35 B0 F3000 ; bed tilt 35 deg > 30: bed_tilt")
    pb.raw("G1 X20 Y0 Z50 A0 B0 P50 Q0 ; head tilt 50 deg: joint cones")
    pb.raw("G1 X300 Y0 Z50 A0 B0 P0 Q0 ; outside the arm reach")
    pb.raw("G1 X0 Y0 Z-5 A0 B0 P0 Q0 E1 ; nozzle below the bed surface")
    pb.raw("G1 X0 Y0 Z0.3 A0 B0 P25 Q0 ; INDX body hits the plate (hull)")
    pb.raw("D5X_POSE_CHECK X20 Y0 Z50 A35 B0 P0 Q0")
    pb.raw("M400")
    pb.raw("GET_POSITION")
    return pb


def main():
    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    m = load_machine()
    kin = Kinematics(m)
    scene = None
    try:
        from d5x_twin.geometry import Scene

        scene = Scene(kin)
    except Exception as e:  # geometry cache missing: kinematic checks only
        print("no CAD collision check:", e)
    rch = reach.Reachability(kin, scene)
    for name, builder in (
        ("i3_testpath", build_valid),
        ("i3_unreachable", build_unreachable),
    ):
        pb = builder(kin, rch)
        with open(os.path.join(out, name + ".gcode"), "w", newline="\n") as f:
            f.write("\n".join(pb.lines) + "\n")
        with open(os.path.join(out, name + ".json"), "w") as f:
            json.dump(
                {"points": pb.points, "collision_checked": scene is not None},
                f,
                indent=1,
            )
        print(name, len(pb.lines), "lines", len(pb.points), "poses")


if __name__ == "__main__":
    main()
