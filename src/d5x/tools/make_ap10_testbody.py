#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - test body for dynamic tilting (work package AP10).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Test body PK-AP10 for the first real print with dynamic tilting (TESTDRUCK_ANLEITUNG.md of AP10).

Round pillar (radius R) standing on a flange, bent at height H about a mitre into an arm tilted by ANGLE
(45 deg overhang underneath) towards AZIMUTH, arm length L, closed by a hemispherical dome (Kuppel) on the
arm axis. Printed with tilting, the dome is convex in the tilted frame (no overhang); without tilting its
underside and the arm need support (fallback). The flange (thin disc) gives bed adhesion and a reference
surface. The mesh is closed and consistently oriented (shared rings), no boolean operations needed.

Writes <out>.stl and an I5 stub plan <out>.i5.json (AP8 stub format: region 1 starts at the layer plane
just below the lowest point of the mitre, fan transition).

    python src/d5x/tools/make_ap10_testbody.py <out_prefix> [--radius 8] [--height 20] [--length 25] [--angle 45]
"""
import argparse
import json
import math
import struct

import numpy as np


def rot_tilt(az_deg, tilt_deg):
    """Lean +z by tilt towards the horizontal direction az (like the twin rot_tilt)."""
    az, t = math.radians(az_deg), math.radians(tilt_deg)
    k = np.array([-math.sin(az), math.cos(az), 0.0])  # rotation axis (horizontal, perpendicular to az)
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(t) * K + (1 - math.cos(t)) * K @ K


def build(R=8.0, H=20.0, L=25.0, angle=45.0, az=0.0, flange_r=14.0, flange_h=1.2, n=96, n_dome=16):
    d = rot_tilt(az, angle) @ np.array([0.0, 0.0, 1.0])            # arm axis
    m = (np.array([0.0, 0.0, 1.0]) + d)
    m /= np.linalg.norm(m)                                          # mitre plane normal (bisector)
    knee = np.array([0.0, 0.0, H])
    Rd = rot_tilt(az, angle)
    verts, faces = [], []

    def ring(points):
        base = len(verts)
        verts.extend(points)
        return list(range(base, base + len(points)))

    phis = [2 * math.pi * k / n for k in range(n)]
    circ = [np.array([math.cos(p), math.sin(p), 0.0]) for p in phis]
    # flange (disc) bottom and top rings, then pillar rings
    c_bot = ring([np.array([0.0, 0.0, 0.0])])
    r_fb = ring([flange_r * c for c in circ])
    r_ft = ring([flange_r * c + np.array([0, 0, flange_h]) for c in circ])
    r_fi = ring([R * c + np.array([0, 0, flange_h]) for c in circ])
    # mitre ring: pillar line (R c, z) meets the plane m.(x - knee) = 0
    mit = []
    for c in circ:
        p0 = R * c
        z = H - (m[0] * p0[0] + m[1] * p0[1]) / m[2]
        mit.append(np.array([p0[0], p0[1], z]))
    r_m = ring(mit)
    # arm end ring (perpendicular to d at distance L from the knee point) and dome rings
    end_c = knee + L * d
    r_e = ring([end_c + R * (Rd @ c) for c in circ])
    dome_rings = [r_e]
    for k in range(1, n_dome):
        th = 0.5 * math.pi * k / n_dome
        rr, hh = R * math.cos(th), R * math.sin(th)
        dome_rings.append(ring([end_c + hh * d + rr * (Rd @ c) for c in circ]))
    top = ring([end_c + R * d])

    def band(a, b):
        # surface of revolution, profile from ring a to ring b: (d phi) x (d s) points outwards
        for i in range(n):
            j = (i + 1) % n
            faces.extend([(a[i], a[j], b[j]), (a[i], b[j], b[i])])

    # bottom disc (normal -z)
    for i in range(n):
        faces.append((c_bot[0], r_fb[(i + 1) % n], r_fb[i]))
    band(r_fb, r_ft)                 # flange side
    # flange top annulus (normal +z): from outer ring r_ft to inner ring r_fi
    band(r_ft, r_fi)
    band(r_fi, r_m)                  # pillar
    band(r_m, r_e)                   # arm
    for a, b in zip(dome_rings[:-1], dome_rings[1:]):
        band(a, b)
    last = dome_rings[-1]
    for i in range(n):
        faces.append((last[i], last[(i + 1) % n], top[0]))
    V = np.array(verts)
    F = np.array(faces, int)
    # orientation check: closed (every edge twice, opposite directions) and positive volume
    edges = {}
    for t in F:
        for e in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            edges[e] = edges.get(e, 0) + 1
    assert all(v == 1 and edges.get((e[1], e[0]), 0) == 1 for e, v in edges.items()), "mesh not closed/oriented"
    vol = np.sum(np.einsum("ij,ij->i", V[F[:, 0]], np.cross(V[F[:, 1]], V[F[:, 2]]))) / 6.0
    assert vol > 0, "inverted mesh"
    mitre_min_z = min(p[2] for p in mit)
    return V, F, vol, d, mitre_min_z


def write_stl(path, V, F, name="PK-AP10"):
    with open(path, "wb") as f:
        f.write(name.encode().ljust(80, b" "))
        f.write(struct.pack("<I", len(F)))
        for a, b, c in F:
            n = np.cross(V[b] - V[a], V[c] - V[a])
            n = n / (np.linalg.norm(n) or 1.0)
            f.write(struct.pack("<12fH", *n, *V[a], *V[b], *V[c], 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--radius", type=float, default=8.0)
    ap.add_argument("--height", type=float, default=20.0)
    ap.add_argument("--length", type=float, default=25.0)
    ap.add_argument("--angle", type=float, default=45.0)
    ap.add_argument("--azimuth", type=float, default=0.0)
    ap.add_argument("--quality", type=float, default=0.5)
    a = ap.parse_args()
    V, F, vol, d, zmin = build(a.radius, a.height, a.length, a.angle, a.azimuth)
    write_stl(a.out + ".stl", V, F)
    plan = {
        "schema": "d5x-i5-analysis",
        "version": "0.1-stub",
        "generator": {"name": "AP10 test body PK-AP10 (make_ap10_testbody.py)", "version": "0.1", "date": "2026-12-03"},
        "model": {"file": a.out.replace("\\", "/").split("/")[-1] + ".stl", "units": "mm", "frame": "bed"},
        "settings": {"tilt_enabled": True, "overhang_limit_deg": 45, "quality_vs_time": a.quality, "bed_tilt_max_deg": 30,
                     "head_tilt_source": "I1 target_head_tilt"},
        "objects": [{
            "id": 0,
            "name": "PK-AP10: pillar R%g H%g, arm %g mm bent %g deg towards az %g, dome" % (a.radius, a.height, a.length, a.angle, a.azimuth),
            "verdict": "tilt",
            "regions": [
                {"id": 0, "build_direction": [0, 0, 1], "verdict": "upright"},
                {"id": 1, "tilt_deg": a.angle, "azimuth_deg": a.azimuth, "start": {"offset_mm": round(zmin - 0.05, 3)},
                 "transition": {"type": "fan"}, "verdict": "tilt"},
            ],
        }],
    }
    with open(a.out + ".i5.json", "w", encoding="utf-8") as f:
        json.dump(plan, f, indent=1)
    print("PK-AP10: %d triangles, volume %.0f mm3 (%.1f g PLA), arm axis %s, mitre from z %.2f mm"
          % (len(F), vol, vol * 1.24e-3, np.round(d, 4).tolist(), zmin))


if __name__ == "__main__":
    main()
