#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - round trip test of the I3 output of the tilt slicer against the digital twin (AP8).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Round trip "G-code -> twin -> deviation of the nozzle tip" (AP8 prompt, requirement < 0.1 mm).

1. Parses the I3 G-code (X Y Z = TCP in WORLD coordinates, A B bed angles, P Q head tilt, I3 v0.1).
2. Interpolates every G1 like the firmware does (I3: all quantities reach the target together;
   X Y Z linear in world, A B linear, head axis linear in i = sin P cos Q, j = sin P sin Q as in
   AP9-F3), sampling every <= 0.25 mm / 0.25 deg.
3. Converts every sample to BED coordinates with the twin's own kinematics (d5x_twin, 3-PRS bed
   incl. parasitic shift) and measures the distance to the path the slicer intended
   (--path-csv of d5x_tilt_slice: bed-frame end point of every G1).
4. Optionally (--simulate) feeds the bed-frame path to the twin simulation (Klipper-like planner,
   joint limits, reachability) and reports duration and violations.

Usage (venv with d5x_twin):
    python src/d5x/tests/i3_roundtrip.py <file.gcode> <path.csv> [--simulate] [--json out.json]
Exit code 0 when the max deviation < --limit (default 0.1 mm) and every end point matches.
"""
import argparse
import csv
import json
import math
import re
import sys
import time

import numpy as np

WORD = re.compile(r"([A-Z])([-+]?[0-9]*\.?[0-9]+)")


def parse_i3(path):
    """Returns the list of G1 targets with the modal state: dict(X, Y, Z, A, B, P, Q, E, F, tilt, line)."""
    st = dict(X=None, Y=None, Z=None, A=0.0, B=0.0, P=0.0, Q=0.0, F=0.0)
    tilt = False
    out = []
    with open(path, encoding="utf-8") as fh:
        for ln, raw in enumerate(fh, 1):
            code = raw.split(";")[0].strip()
            if not code:
                continue
            if code.startswith("D5X_TILT"):
                tilt = code.split()[1].upper() == "ON"
                if not tilt:
                    st.update(A=0.0, B=0.0, P=0.0)
                continue
            if code.startswith("D5X_PARK_BED"):
                st.update(A=0.0, B=0.0, P=0.0, X=None)  # position unknown after the macro
                continue
            if not code.startswith(("G1 ", "G0 ")):
                continue
            w = dict(WORD.findall(code[3:]))
            if not any(k in w for k in "XYZ"):
                continue
            for k in "XYZABPQF":
                if k in w:
                    st[k] = float(w[k])
            out.append(dict(st, E=float(w.get("E", 0.0)), tilt=tilt, line=ln))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gcode")
    ap.add_argument("path_csv")
    ap.add_argument("--machine", default=None)
    ap.add_argument("--limit", type=float, default=0.1)
    ap.add_argument("--sample", type=float, default=0.25, help="sampling of the interpolation (mm and deg)")
    ap.add_argument("--simulate", action="store_true")
    ap.add_argument("--sim-max-points", type=int, default=1500)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    from d5x_twin.kinematics import Kinematics
    from d5x_twin.machine import load_machine

    kin = Kinematics(load_machine(a.machine))
    bed_cache = {}

    def bed(aa, bb):
        k = (round(aa, 9), round(bb, 9))
        if k not in bed_cache:
            if len(bed_cache) > 20000:
                bed_cache.clear()
            bp = kin.bed.pose(aa, bb, 0.0)
            bed_cache[k] = (bp.R, bp.p)
        return bed_cache[k]

    moves = parse_i3(a.gcode)
    rows = list(csv.DictReader(open(a.path_csv, encoding="utf-8")))
    if len(rows) != len(moves):
        print(f"FAIL: {len(moves)} G1 moves in the G-code but {len(rows)} rows in the path dump")
        return 1
    intended = np.array([[float(r["x_bed"]), float(r["y_bed"]), float(r["z_bed"])] for r in rows])
    normals = np.array([[float(r["nx_bed"]), float(r["ny_bed"]), float(r["nz_bed"])] for r in rows])

    t0 = time.time()
    end_dev = 0.0
    max_dev = 0.0
    worst = None
    n_samples = 0
    axis_dev = 0.0
    seg_dev = []
    for i, m in enumerate(moves):
        R, p = bed(m["A"], m["B"])
        pb = R.T @ (np.array([m["X"], m["Y"], m["Z"]]) - p)
        end_dev = max(end_dev, float(np.linalg.norm(pb - intended[i])))
        # tool axis: world axis from P/Q -> bed frame must equal the intended normal
        if m["tilt"]:
            P, Q = math.radians(m["P"]), math.radians(m["Q"])
            aw = np.array([math.sin(P) * math.cos(Q), math.sin(P) * math.sin(Q), math.cos(P)])
            ab = R.T @ aw
            axis_dev = max(axis_dev, math.degrees(math.acos(max(-1.0, min(1.0, float(ab @ normals[i] / np.linalg.norm(normals[i])))))))
        if i == 0 or moves[i - 1]["X"] is None:
            continue
        m0 = moves[i - 1]
        w0, w1 = np.array([m0["X"], m0["Y"], m0["Z"]]), np.array([m["X"], m["Y"], m["Z"]])
        dang = max(abs(m["A"] - m0["A"]), abs(m["B"] - m0["B"]), abs(m["P"] - m0["P"]))
        if dang < 1e-9:
            # constant pose: the firmware path is a straight line in the bed frame as well
            seg_dev.append(0.0)
            continue
        n = max(2, int(math.ceil(max(np.linalg.norm(w1 - w0) / a.sample, dang / a.sample))))
        q0, q1 = intended[i - 1], intended[i]
        dmax = 0.0
        for s in np.linspace(0.0, 1.0, n + 1)[1:-1]:
            w = w0 + s * (w1 - w0)
            Rs, ps = bed(m0["A"] + s * (m["A"] - m0["A"]), m0["B"] + s * (m["B"] - m0["B"]))
            x = Rs.T @ (w - ps)
            # distance to the intended segment (bed frame)
            d = q1 - q0
            u = 0.0 if d @ d < 1e-18 else float(np.clip((x - q0) @ d / (d @ d), 0.0, 1.0))
            dist = float(np.linalg.norm(x - (q0 + u * d)))
            dmax = max(dmax, dist)
            n_samples += 1
        seg_dev.append(dmax)
        if dmax > max_dev:
            max_dev = dmax
            worst = dict(line=m["line"], dev=dmax, A0=m0["A"], A1=m["A"], B0=m0["B"], B1=m["B"])
    res = dict(gcode=a.gcode, moves=len(moves), tilted_moves=sum(1 for m in moves if m["tilt"]),
               angle_moves=sum(1 for i in range(1, len(moves)) if max(abs(moves[i]["A"] - moves[i - 1]["A"]), abs(moves[i]["B"] - moves[i - 1]["B"]),
                                                                  abs(moves[i]["P"] - moves[i - 1]["P"])) > 1e-9),
               samples=n_samples, endpoint_dev_mm=end_dev, max_interpolation_dev_mm=max_dev, axis_dev_deg=axis_dev,
               worst=worst, limit_mm=a.limit, seconds=round(time.time() - t0, 2))

    if a.simulate:
        from d5x_twin.reach import Reachability
        from d5x_twin.simulate import simulate

        idx = list(range(len(moves)))
        if len(idx) > a.sim_max_points:
            step = len(idx) / a.sim_max_points
            idx = sorted(set(int(k * step) for k in range(a.sim_max_points)) | {len(moves) - 1})
        path = []
        for k in idx:
            m = moves[k]
            path.append({"p": intended[k].tolist(), "n": (normals[k] / np.linalg.norm(normals[k])).tolist(), "bed": [m["A"], m["B"]],
                         "f": max(m["F"] / 60.0, 1.0), "tool": 0})
        t1 = time.time()
        sim = simulate(Reachability(kin), path, collision=False)
        res["simulation"] = dict(points=len(path), duration_s=sim.get("duration_s"), ok=sim.get("ok"),
                                 violations=sim.get("violations"), seconds=round(time.time() - t1, 1))

    ok = res["max_interpolation_dev_mm"] < a.limit and res["endpoint_dev_mm"] < 0.01 and res["axis_dev_deg"] < 0.05
    res["ok"] = ok
    print(json.dumps(res, indent=1, default=str))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1, default=str)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
