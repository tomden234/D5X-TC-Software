# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - prime/wipe station (AP13): reachability, collision and time of one change cycle.
"""Study of the fixed prime station. All station data is a placeholder (data/station_v12_assumed.json);
I1 has no prime_station section yet. Bed parked at 0 deg and heave 0, so bed = world coordinates."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from .kinematics import Kinematics
from .machine import load_machine
from .reach import Reachability
from .simulate import simulate

DATA = Path(__file__).with_name("data") / "station_v12_assumed.json"


def load_station(path=None) -> dict:
    s = json.loads(Path(path or DATA).read_text(encoding="utf-8"))
    if s.get("assumed") is not True and "taught" not in s:
        raise ValueError("station data must be marked 'assumed': true or 'taught'")
    return s


def points(st: dict, variant: str | None = None) -> dict:
    """prime_in (approach), eject, wipe_start, wipe_end, bin_check for one variant; wiper tangential."""
    e = np.array(st["variants"][variant or st["variant"]]["eject"], float)
    r = math.hypot(e[0], e[1])
    u = np.array([e[0] / r, e[1] / r, 0.0])
    t = np.array([-u[1], u[0], 0.0])
    L = float(st["wipe_length"])
    inn = e + np.array([0.0, 0.0, float(st["lift"])])      # straight above: the part stays below the current z
    return {"prime_in": inn, "eject": e, "wipe_start": e - t * 8.0, "wipe_end": e - t * (8.0 + L), "bin_check": e.copy()}


def cycle_path(st: dict, start, variant: str | None = None, dry_run: bool = False) -> list[dict]:
    """Waypoints of one station visit: lift, travel, eject, wipe, back above the print position."""
    p = points(st, variant)
    s = np.array(start, float)
    z = max(s[2] + 5.0, p["prime_in"][2])
    v, w = float(st["travel_speed"]), float(st["wipe_speed"])
    way = [(s, v), ([s[0], s[1], z], v), ([*p["eject"][:2], z], v), (p["eject"], v)]
    for _ in range(int(st["wipe_strokes"])):
        way += [(p["wipe_start"], w), (p["wipe_end"], w)]
    way += [(p["wipe_start"], w), (p["eject"], w), ([*p["eject"][:2], z], v), ([s[0], s[1], z], v), (s, v)]
    return [{"p": [float(c) for c in q], "bed": [0.0, 0.0], "f": f, "tool": 3} for q, f in way]


def cycle(reach: Reachability, st: dict, start=(0.0, 0.0, 20.0), variant=None, collision=True, printed_part=None, dt=0.1) -> dict:
    """One simulated visit. The build volume code is expected at the station (it lies outside the bed)."""
    sim = simulate(reach, cycle_path(st, start, variant), collision, printed_part, {"dt": dt})
    codes: dict = {}
    for s in sim["samples"]:
        for c in s["reasons"]:
            if c != "build_volume":
                codes[c] = codes.get(c, 0) + 1
    prime = float(st["prime_e"]) / float(st["prime_speed"])
    return {"ok": not codes, "codes": codes, "move_s": round(sim["duration_s"], 2), "prime_s": round(prime, 2),
            "total_s": round(sim["duration_s"] + prime, 2), "samples": len(sim["samples"])}


def station_box(st: dict, variant=None):
    import trimesh

    b, e = st["box"], points(st, variant)["eject"]
    a = math.atan2(e[1], e[0]) + math.pi / 2          # long side tangential
    M = trimesh.transformations.rotation_matrix(a, [0, 0, 1])
    M[:3, 3] = [e[0], e[1], e[2] - b["top_gap"] - b["size"][2] / 2]
    return trimesh.creation.box(extents=b["size"], transform=M)


def box_collisions(reach: Reachability, st: dict, variant=None) -> dict:
    """Station block against every body over the working range: bed tilted 30 deg in 24 directions, head at the
    rim of the build volume at 5 heights. Only static-body overlap is tested (no 2 mm clearance)."""
    from .geometry import _bvh

    sc, fcl, kin = reach.scene, reach.scene.fcl, reach.kin
    m = station_box(st, variant)
    box = fcl.CollisionObject(_bvh(m.vertices, m.faces), fcl.Transform())
    hits: dict = {}

    def test(state, tag):
        for name, (R, t) in sc.transforms(state).items():
            if name not in sc.objs:
                continue
            sc.objs[name].setTransform(fcl.Transform(R, t))
            if fcl.collide(box, sc.objs[name], fcl.CollisionRequest(), fcl.CollisionResult()):
                hits.setdefault(name, set()).add(tag)

    for k in range(24):
        az = math.radians(15 * k)
        test(kin.state((0, 0, 150), (0, 0, 1), (29.9 * math.cos(az), 29.9 * math.sin(az)), 3, 0.0, 0.0), "bed_tilt")
        for h in (0.3, 125, 250, 375, 500):
            test(kin.state((209 * math.cos(az), 209 * math.sin(az), h), (0, 0, 1), (0.0, 0.0), 3, 0.0, 0.0), "print_rim")
    for nm, o in sc.objs.items():                     # bodies that do not move
        if nm not in hits and fcl.collide(box, o, fcl.CollisionRequest(), fcl.CollisionResult()):
            hits.setdefault(nm, set()).add("static")
    return {k: sorted(v) for k, v in hits.items()}


def study(st: dict | None = None, out: str | Path | None = None) -> dict:
    import trimesh

    from .geometry import Scene

    st = st or load_station()
    kin = Kinematics(load_machine())
    reach = Reachability(kin, Scene(kin))

    def part(h):
        c = trimesh.creation.cylinder(radius=200, height=h, sections=48)
        c.apply_translation([0, 0, h / 2])
        return c
    res = {"assumed": True, "variants": {}}
    for v in st["variants"]:
        r = {"label": st["variants"][v]["label"], "points": {k: p.round(2).tolist() for k, p in points(st, v).items()}}
        r["cycle_low"] = cycle(reach, st, (0, 0, 20), v)
        r["cycle_mid"] = cycle(reach, st, (0, 0, 250), v)
        r["max_part_height_d400"] = 0        # full-bed cylinder D 400 that may already stand on the bed
        for h in (495, 400, 300, 200, 100, 50):
            if cycle(reach, st, (0, 0, h + 1), v, printed_part=part(h), dt=0.3)["ok"]:
                r["max_part_height_d400"] = h
                break
        r["block_hits"] = box_collisions(reach, st, v)
        r["verdict"] = r["cycle_low"]["ok"] and r["cycle_mid"]["ok"] and r["max_part_height_d400"] >= 495 and not r["block_hits"]
        res["variants"][v] = r
    if out:
        Path(out).write_text(json.dumps(res, indent=1, ensure_ascii=False), encoding="utf-8")
    return res


if __name__ == "__main__":
    import sys

    print(json.dumps(study(out=sys.argv[1] if len(sys.argv) > 1 else None), indent=1, ensure_ascii=False))
