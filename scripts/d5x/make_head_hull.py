#!/usr/bin/env python3
# D5X-TC: head hull points for the firmware collision check (from the CAD)
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads the converted CAD head body of the digital twin
(%LOCALAPPDATA%/d5x_twin/geometry/v12/bodies/head.npz, made by
`d5x-twin convert-cad`) and writes the vertices of its convex hull in the head
frame relative to the reference nozzle tip (I1 geometry.reference_pose) to a
JSON file for [d5x_kinematics] head_hull_file. The nozzle zone (h < 3 mm,
r < 6 mm) is left out like in the twin (the nozzle touches the part).

The minimum of a linear function over a body is reached at a vertex of its
convex hull, so "all hull points above the bed plane + clearance" is exactly
"the head body above the bed plane + clearance" (stricter near the plate rim).

    python scripts/d5x/make_head_hull.py config/d5x/head_hull_v12.json
"""

import datetime
import json
import sys

import numpy as np
from scipy.spatial import ConvexHull


def main():
    from d5x_twin import load_machine
    from d5x_twin.geometry import default_cache_dir

    out = sys.argv[1] if len(sys.argv) > 1 else "head_hull_v12.json"
    m = load_machine()
    g = m.geometry
    ref = g.get("reference_pose", {"tcp": [0.0, 0.0, 150.0]})
    nz_h = float(g.get("nozzle_zone_height", 3.0))
    nz_r = float(g.get("nozzle_zone_radius", 6.0))
    cache = default_cache_dir()
    z = np.load(cache / "bodies" / "head.npz")
    v = z["full_v"].astype(float) - np.asarray(ref["tcp"], float)
    h = v[:, 2]
    r = np.hypot(v[:, 0], v[:, 1])
    pts = v[~((h < nz_h) & (r < nz_r))]
    hull = ConvexHull(pts)
    hv = pts[hull.vertices]
    # round outwards (away from the tip axis / downwards) to stay strict
    hv = np.round(hv, 3)
    data = {
        "description": "D5X-TC head hull points (convex hull vertices of the"
                       " CAD head body), head frame, relative to the reference"
                       " nozzle tip T%d, mm" % int(ref.get("tool", 3)),
        "source": "d5x_twin geometry cache (bodies/head.npz), CAD %s,"
                  " made %s" % (m.raw.get("cad_revision", ""),
                                datetime.date.today().isoformat()),
        "nozzle_zone": [nz_h, nz_r],
    }
    head = json.dumps(data, indent=1)[:-2]
    pts = ",\n".join("  [%.3f, %.3f, %.3f]" % tuple(p) for p in hv)
    with open(out, "w", newline="\n") as f:
        f.write(head + ',\n "points": [\n' + pts + "\n ]\n}\n")
    print(out, len(hv), "points, z", hv[:, 2].min(), "...", hv[:, 2].max())


if __name__ == "__main__":
    main()
