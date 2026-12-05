# SPDX-License-Identifier: AGPL-3.0-or-later
"""What the simulated faults look like: threads, curls, a lifting corner, a part coming loose. Only geometry, no printer.

The engine hands out a list of shapes that the 3D scene of the device page (and with it the simulated cameras) draws.
World mm. Kinds ("k"):
  tube   thin filament: "pts"; "follow": relative to the nozzle; "to_nozzle": the last point is joined to the nozzle
  warp   the printed lines near "corner" bend up by "lift"
  loose  the lines printed up to "seg" move as one rigid part (tilt about "pivot", turn "yaw", shift "d")
  cut    lines after segment "seg" are not drawn: that filament does not stick
  lump   irregular clot of filament       tool   a tool that is no longer on the head       shake  the head vibrates
  ball   small glowing spot (overheating)
Colours: "tool" takes the filament colour of that tool, "c" is a fixed colour.
Seeds depend only on case and number, so that a shape does not flicker from one poll to the next.
"""
from __future__ import annotations

import math
import random

BED_R = 180.0
FROZEN_ON_PAUSE = {"strings", "spaghetti", "detach", "loose", "warp", "lump"}     # these only grow while printing


def _rg(inst: dict, j: int) -> random.Random:
    return random.Random(inst["iid"] * 100003 + j)


def _r(p) -> list[float]:
    return [round(float(v), 2) for v in p]


def _clamp(v: float) -> float:
    return min(1.0, max(0.0, v))


def footprint(anchor: dict) -> dict:
    """Centre, radius, outermost corner and sample points of what was printed when the fault began."""
    g = anchor.get("print")
    if g:
        return g
    x, y = anchor["part"][0], anchor["part"][1]                    # no job: a small stand-in part around the last point
    top = max(anchor["top"], 1.0)
    pts = [[x + 15 * math.cos(a * 0.7854), y + 15 * math.sin(a * 0.7854), top] for a in range(8)]
    return {"center": [x, y], "radius": 15.0, "corner": pts[1][:2], "top": top, "pts": pts}


def strings(inst: dict, pr: float) -> list[dict]:
    """Hairs left behind by travel moves: first the ones the head really made, filled up between points of the part."""
    a, g = inst["anchor"], footprint(inst["anchor"])
    tool = a["tool"]
    spans = [(p, q) for p, q in inst.get("threads", [])]
    pts, top = g["pts"], max(g["top"], 1.0)
    for j in range(int(46 * pr)):
        rg = _rg(inst, j)
        p, q = rg.choice(pts), rg.choice(pts)
        for _ in range(6):
            if math.dist(p[:2], q[:2]) > 0.8 * g["radius"]:
                break
            q = rg.choice(pts)
        z = top * rg.uniform(0.15, 1.0)
        spans.append(([p[0], p[1], z], [q[0], q[1], max(0.3, z + rg.uniform(-0.6, 0.6))]))
    out = []
    for j, (p, q) in enumerate(spans[-70:]):
        rg = _rg(inst, 500 + j)
        sag, side = math.dist(p, q) * rg.uniform(0.02, 0.12), rg.uniform(-1.5, 1.5)
        line = []
        for i in range(9):
            t = i / 8
            b = 4 * t * (1 - t)
            line.append(_r((p[0] + (q[0] - p[0]) * t + side * b * rg.uniform(0.7, 1.0), p[1] + (q[1] - p[1]) * t + side * b * 0.6,
                            max(0.2, p[2] + (q[2] - p[2]) * t - sag * b))))
        out.append({"k": "tube", "pts": line, "r": round(rg.uniform(0.25, 0.42), 2), "tool": tool, "pale": 0.4})
    if pr > 0.12:                                                    # the hair the nozzle is pulling right now
        out.append({"k": "tube", "pts": [_r(a["part"])], "r": 0.28, "tool": tool, "pale": 0.4, "to_nozzle": True, "max": 90.0})
    return out


def _curl(inst: dict, j: int, start, reach: float, height: float, n: int = 24) -> list:
    """One piece of filament that fell without hold: loops that wander, never straight, lying on whatever is below."""
    rg = _rg(inst, 1000 + j)
    x, y, z = start
    head, bend = rg.uniform(0, 6.283), rg.choice((-1, 1)) * rg.uniform(0.25, 0.75)
    vz, line = rg.uniform(-0.6, 0.6), []
    for _ in range(n):
        line.append(_r((x, y, max(0.35, z))))
        head += bend + rg.uniform(-0.45, 0.45)
        if rg.random() < 0.08:
            bend = -bend
        step = rg.uniform(1.8, 3.8)
        x += math.cos(head) * step + (start[0] - x) * 0.07 * (math.dist((x, y), start[:2]) > reach)
        y += math.sin(head) * step + (start[1] - y) * 0.07 * (math.dist((x, y), start[:2]) > reach)
        vz = max(-1.6, min(1.6, vz * 0.7 + rg.uniform(-1.1, 1.1)))
        z = max(0.35, min(height, z + vz))
    return line


def spaghetti(inst: dict, pr: float) -> list[dict]:
    a, g = inst["anchor"], footprint(inst["anchor"])
    base, tool = a["part"], a["tool"]
    drops = inst.get("drops") or [base]
    out, last = [], None
    n = int(3 + 62 * pr)
    for j in range(n):
        rg = _rg(inst, j)
        d = rg.choice(drops[: max(1, int(len(drops) * (j + 1) / 65) + 1)])
        high = max(g["top"], 2.0) + 3.0 + 34.0 * j / 65
        start = (d[0] + rg.uniform(-12, 12), d[1] + rg.uniform(-12, 12), rg.uniform(0.4, high))
        last = _curl(inst, j, start, 14 + 20 * rg.random(), high, 32)
        out.append({"k": "tube", "pts": last, "r": 0.7, "tool": tool})
    if last and not inst.get("frozen_end"):
        out.append({"k": "tube", "pts": [last[-1]], "r": 0.7, "tool": tool, "to_nozzle": True, "max": 250.0})
    if a.get("seg") is not None:
        out.append({"k": "cut", "seg": a["seg"]})
    return out


def first_layer(inst: dict, pr: float) -> list[dict]:
    """Lines that did not stick: lying wavy and loose, pushed around by the nozzle."""
    a, g = inst["anchor"], footprint(inst["anchor"])
    out = []
    for j in range(int(2 + 20 * pr)):
        rg = _rg(inst, j)
        p = rg.choice(g["pts"])
        start = (p[0] + rg.uniform(-6, 6), p[1] + rg.uniform(-6, 6), 0.4)
        out.append({"k": "tube", "pts": _curl(inst, j, start, 14, 0.6 + 4.0 * rg.random() ** 3, 16), "r": 0.4, "tool": a["tool"]})
    if a.get("seg") is not None:
        out.append({"k": "cut", "seg": a["seg"]})
    return out


def warp(inst: dict, pr: float) -> list[dict]:
    g = footprint(inst["anchor"])
    return [{"k": "warp", "corner": _r(g["corner"]), "radius": round(min(40.0, max(14.0, 0.9 * g["radius"])), 1),
             "lift": round(9.0 * pr ** 1.3, 2), "top": round(max(g["top"], 1.0), 2)}]


def detach(inst: dict, pr: float) -> list[dict]:
    """The part breaks free: first one side lifts and rocks, then the nozzle pushes it away and turns it."""
    a, g = inst["anchor"], footprint(inst["anchor"])
    if a.get("seg") is None:
        return []
    rg = _rg(inst, 0)
    cx, cy = g["center"]
    ux, uy = cx - g["corner"][0], cy - g["corner"][1]
    n = math.hypot(ux, uy) or 1.0
    d = math.hypot(cx, cy)
    way = math.atan2(-cy, -cx) if d > 40 else rg.uniform(0, 6.283)    # pushed towards free bed, never over the edge
    way += rg.uniform(-0.6, 0.6)
    tip, slide = _clamp((pr - 0.12) / 0.3), _clamp((pr - 0.35) / 0.6) ** 1.4
    rock = math.sin(pr * 55.0) * 0.025 * tip * (1 - slide)
    dist = slide * min(55.0, max(15.0, BED_R - g["radius"]))
    out = [{"k": "loose", "seg": a["seg"], "pivot": _r((g["corner"][0], g["corner"][1], 0.0)), "axis": _r((-uy / n, ux / n, 0.0)),
            "tilt": round(0.17 * tip * (1 - 0.7 * slide) + rock, 4), "yaw": round(rg.choice((-1, 1)) * 0.85 * slide, 4),
            "center": _r((cx, cy)), "radius": round(g["radius"] + 1.5, 1), "d": _r((math.cos(way) * dist, math.sin(way) * dist))}]
    for j in range(int(14 * _clamp((pr - 0.55) / 0.45))):            # printed on into the empty spot
        p = _rg(inst, j + 1).choice(g["pts"])
        out.append({"k": "tube", "pts": _curl(inst, j, (p[0], p[1], 0.5), 12, 6.0, 18), "r": 0.45, "tool": a["tool"]})
    return out


def _hanging(inst: dict, j: int, top, length: float) -> list:
    rg = _rg(inst, 2000 + j)
    x, y, z = top
    ph = rg.uniform(0, 6.283)
    line = []
    for i in range(18):
        t = i / 17
        line.append(_r((x + math.sin(ph + t * 11) * 2.8 * t, y + math.cos(ph + t * 8) * 2.2 * t, z - length * t)))
    return line


def visual(kind: str, inst: dict, running: bool) -> list[dict]:
    """Shapes of one case. running: the fault is not yet handled (the head still shakes)."""
    pr, a = inst.get("vp", inst["progress"]), inst["anchor"]
    tool = a["tool"]
    inst["frozen_end"] = not running
    if kind == "strings":
        return strings(inst, pr)
    if kind == "spaghetti":
        return spaghetti(inst, pr)
    if kind == "loose":
        return first_layer(inst, pr)
    if kind == "warp":
        return warp(inst, pr)
    if kind == "detach":
        return detach(inst, pr)
    if kind == "strand":
        return [{"k": "tube", "follow": True, "pts": _hanging(inst, j, (0.0, -1.0 - j, 0.0), (8 + 40 * pr) * (1 - 0.35 * j)), "r": 0.6, "tool": tool}
                for j in range(2)]
    if kind == "lump":
        return [{"k": "lump", "follow": True, "p": [0.0, -1.5, 0.8], "r": round(1.5 + 4.0 * pr, 2), "tool": tool},
                {"k": "tube", "follow": True, "pts": _hanging(inst, 3, (1.0, -3.0, 0.0), 3 + 9 * pr), "r": 0.5, "tool": tool}]
    if kind == "drip":
        x, y, z = a["tcp"]
        return [{"k": "tube", "pts": _hanging(inst, 0, (x, y, z - 1.0), 5 + 25 * pr), "r": 0.5, "tool": tool},
                {"k": "lump", "p": _r((x, y, z - 6 - 25 * pr)), "r": round(0.8 + 1.8 * pr, 2), "tool": tool}]
    if kind == "tool_drop":
        t = _clamp(pr * 2.2 - 0.4)
        x, y, z = a["tcp"]
        if a["tool"] < 0:
            return []
        return [{"k": "tool", "tool": tool, "p": _r((x + 18 * t, y - 12 * t, max(32.0, z * (1 - t * t)))), "tilt": round(1.45 * t, 3)}]
    if kind == "hot":
        return [{"k": "ball", "p": [0.0, 0.0, 2.0], "follow": True, "r": round(1.2 + 1.8 * pr, 2), "c": [1.0, 0.3, 0.05], "pulse": 0.8, "glow": 1.0}]
    if kind == "impact":
        return [{"k": "shake", "amp": round(2.2 * _clamp(pr * 2), 2)}] if running and pr > 0.15 else []
    return []
