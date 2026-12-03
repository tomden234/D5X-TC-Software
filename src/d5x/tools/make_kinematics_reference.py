#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - reference data for the C++ RTCP module (src/d5x/kinematics) from the digital twin.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Writes src/d5x/tests/data/kinematics_reference.json with poses computed by the Python digital
twin (package d5x_twin, DT1/DT2, class d5x_twin.kinematics.Kinematics). The C++ test
d5x_kinematics_test compares its own 3-PRS bed solution and RTCP transform against these values
(requirement AP8: deviation < 0.01 mm).

Usage (venv with d5x_twin, see C:\\dev\\build_logs\\KI_BUILD_HINWEISE.md):
    python src/d5x/tools/make_kinematics_reference.py [--out <file>] [--n 400] [--seed 8]
"""
import argparse
import json
import math
import os
import sys

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    here = os.path.dirname(os.path.abspath(__file__))
    ap.add_argument("--out", default=os.path.join(here, "..", "tests", "data", "kinematics_reference.json"))
    ap.add_argument("--machine", default=None, help="I1 file (default: the twin's own d5x_machine.json)")
    ap.add_argument("--n", type=int, default=400)
    ap.add_argument("--seed", type=int, default=8)
    a = ap.parse_args()

    import d5x_twin
    from d5x_twin.kinematics import Kinematics
    from d5x_twin.machine import load_machine
    from d5x_twin.transforms import bed_normal, normal_to_ab, rot_tilt, EZ

    m = load_machine(a.machine)
    kin = Kinematics(m)
    rng = np.random.default_rng(a.seed)

    cases = []
    # fixed edge cases first: flat bed, 30 deg in 12 directions, single-axis angles, beyond the limit
    fixed = [(0.0, 0.0)]
    for az in range(0, 360, 30):
        fixed.append(tuple(normal_to_ab(rot_tilt(az, 30.0) @ EZ)))
    fixed += [(30.0, 0.0), (-30.0, 0.0), (0.0, 30.0), (0.0, -30.0), (12.0, -3.5), (25.0, 25.0), (-31.0, 4.0)]
    angles = fixed + [tuple(rng.uniform(-32.0, 32.0, 2)) for _ in range(a.n - len(fixed))]
    for i, (ba, bb) in enumerate(angles):
        p_bed = [float(v) for v in rng.uniform([-210, -210, 0], [210, 210, 300])] if i else [0.0, 0.0, 0.0]
        tilt = float(rng.uniform(0.0, 50.0))
        az = float(rng.uniform(0.0, 360.0))
        d_bed = rot_tilt(az, tilt) @ EZ
        bp = kin.bed.pose(float(ba), float(bb), 0.0)
        st = kin.state(p_bed, d_bed, (float(ba), float(bb)), tool=3)
        n_w = st.axis_world
        P = math.degrees(math.acos(max(-1.0, min(1.0, float(n_w[2])))))
        Q = math.degrees(math.atan2(float(n_w[1]), float(n_w[0]))) % 360.0 if P > 1e-9 else 0.0
        cases.append({
            "a": float(ba), "b": float(bb),
            "bed_normal": bed_normal(float(ba), float(bb)).tolist(),
            "bed_ok": bool(bp.ok), "bed_tilt": float(bp.tilt), "bed_yaw": float(bp.yaw),
            "bed_R": bp.R.tolist(), "bed_p": bp.p.tolist(),
            "slider": bp.slider.tolist(), "lean": bp.lean.tolist(),
            "point_bed": p_bed, "axis_bed": d_bed.tolist(),
            "tcp_world": st.tcp_world.tolist(), "axis_world": n_w.tolist(), "P": P, "Q": Q,
        })
    out = {
        "generator": "src/d5x/tools/make_kinematics_reference.py",
        "twin_version": getattr(d5x_twin, "__version__", "?"),
        "machine": m.raw.get("machine"), "cad_revision": m.raw.get("cad_revision"),
        "schema_version": m.raw.get("schema_version"),
        "conventions": "bed normal n = Ry(b) Rx(a) ez; bed rotation R = Rmin(n) Rz(yaw); tcp_world = p + R point_bed; "
                       "axis_world = R axis_bed; P = angle(axis_world, ez), Q = atan2(y, x) in [0, 360)",
        "cases": cases,
    }
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "w", encoding="utf-8") as fh:
        json.dump(out, fh, indent=1)
    print(f"wrote {len(cases)} cases to {a.out}")


if __name__ == "__main__":
    sys.exit(main())
