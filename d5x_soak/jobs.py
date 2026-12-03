# SPDX-License-Identifier: AGPL-3.0-or-later
"""Job generator: every job is a pure function of (seed, round)."""
from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np

KINDS = [("box", 3), ("cylinder", 2), ("mushroom", 3), ("cone", 2), ("bridge", 2), ("multitool", 4), ("knee", 3), ("cmyk", 1)]
MATERIALS = ["PLA", "PETG", "ABS"]


def default_kinds() -> list[str]:
    """Job kinds the machine can print. 'knee' needs tilting, which I1 1.2 (fixed bed, level head) does not have."""
    from d5x_twin import load_machine

    m = load_machine()
    tilts = not m.bed_fixed or m.head_tilt_enabled
    return [k for k, _ in KINDS if tilts or k != "knee"]


def spec(seed: int, rnd: int, kinds=None) -> dict:
    r = random.Random(f"d5x-soak/{seed}/{rnd}")
    if kinds is None:
        kinds = default_kinds()
    pool = [(k, w) for k, w in KINDS if kinds is None or k in kinds]
    kind = r.choices([k for k, _ in pool], [w for _, w in pool])[0]
    rad, ang = 130 * r.random() ** 0.5, 360 * r.random()
    j = {"id": f"s{seed}-r{rnd:05d}", "seed": seed, "round": rnd, "kind": kind,
         "size": [round(r.uniform(10, 45), 1) for _ in range(2)] + [round(r.uniform(4, 25), 1)],
         "pos": [round(rad * np.cos(np.radians(ang)), 1), round(rad * np.sin(np.radians(ang)), 1)],
         "rot": round(r.uniform(0, 360), 1), "material": r.choice(MATERIALS),
         "layer": r.choice([0.12, 0.16, 0.2, 0.24]), "infill": r.choice([5, 10, 15, 25]), "walls": r.choice([2, 3]),
         "speed": r.choice([60, 120, 200]), "tools": 1}
    if kind == "multitool":
        j["tools"] = r.choice([2, 4, 8])
        j["material"] = "PLA"
    if kind == "knee":
        j["knee"] = [round(r.uniform(12, 18), 1), round(r.uniform(10, 16), 1), round(r.uniform(12, 22), 1),
                     r.choice([20, 30, 40, 45]), r.choice([0, 45, 90, 135, 180, 225, 270, 315])]
        j["material"] = "PLA"
    if kind == "cmyk":
        j["tools"] = 4
        j["material"] = "PLA"
    return j


def meshes(j: dict):
    """Solid meshes of the job (trimesh), z = 0 on the bed; one per tool."""
    import trimesh

    w, d, h = j["size"]
    c = trimesh.creation
    k = j["kind"]
    if k == "cylinder":
        parts = [c.cylinder(radius=w / 2, height=h, sections=48)]
    elif k == "cone":                                     # standing on the small end: overhang about 30 deg
        n = 48
        a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        r0, r1 = w / 3, w / 3 + 0.55 * h
        v = [[r * np.cos(t), r * np.sin(t), z] for r, z in ((r0, 0), (r1, h)) for t in a]
        parts = [trimesh.convex.convex_hull(np.array(v))]
    elif k == "mushroom":
        s = c.box((w / 2, d / 2, h))
        t = c.box((w, d, 3.0))
        t.apply_translation((0, 0, h / 2 + 1.5))
        parts = [trimesh.util.concatenate([s, t])]
    elif k == "bridge":
        t = c.box((w + 8, d, 3.0))
        t.apply_translation((0, 0, h + 1.5))
        legs = []
        for sx in (-1, 1):
            q = c.box((4, d, h))
            q.apply_translation((sx * (w + 4) / 2, 0, h / 2))
            legs.append(q)
        parts = [trimesh.util.concatenate([t, *legs])]
    elif k == "multitool":
        parts, hh = [], min(h, 6.0)
        n = j["tools"]
        for i in range(n):                                # stripes side by side: one tool each, change in every layer
            q = c.box((8.0, 14.0, hh))
            q.apply_translation(((i - (n - 1) / 2) * 8.0, 0, hh / 2))
            parts.append(q)
    else:
        parts = [c.box((w, d, h))]
    z0 = min(p.bounds[0][2] for p in parts)
    R = trimesh.transformations.rotation_matrix(np.radians(j["rot"]), (0, 0, 1))
    for p in parts:
        p.apply_translation((0, 0, -z0))
        p.apply_transform(R)
    return parts


def write_models(j: dict, out: Path) -> tuple[Path, float]:
    """STL files plus Orca assemble list; returns (assemble list, solid volume mm3)."""
    objs, vol = [], 0.0
    for i, m in enumerate(meshes(j)):
        c = (m.bounds[0] + m.bounds[1]) / 2
        q = m.copy()
        q.apply_translation((-c[0], -c[1], 0))
        f = out / f"part{i}.stl"
        q.export(f)
        vol += float(abs(m.volume))
        objs.append({"path": str(f), "count": 1, "filaments": [i % j["tools"] + 1], "pos_x": [round(float(c[0]) + j["pos"][0], 3)],
                     "pos_y": [round(float(c[1]) + j["pos"][1], 3)], "pos_z": [0.0], "assemble_index": [1]})
    lst = out / "assemble_list.json"
    lst.write_text(json.dumps({"plates": [{"plate_name": j["id"], "need_arrange": False, "objects": objs}]}, indent=1), encoding="utf-8")
    return lst, vol
