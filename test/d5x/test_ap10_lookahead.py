# D5X-TC: look-ahead over the coupled axes and extrusion while tilting (AP10)
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests Kalico's Move/LookAheadQueue with the D5X kinematics hooks of AP10:
moves are planned along the TCP path relative to the bed (I3: F relative to
the bed), so E per mm, the extruder junction rule and the max-extrusion check
refer to the path on the part while the bed rotates; the look-ahead slows
down in time before moves that are limited by the tilt axes; smooth angle
profiles (slicer AP10) run through the junctions without stopping, the
per-layer angle steps of AP8 do not. Runs on Windows (MinGW gcc) and Linux."""

import math
import os
import sys
import types

import pytest

pytest.importorskip("jinja2")
pytest.importorskip("greenlet")

if sys.platform.startswith("win"):
    for _name in ("fcntl", "termios", "pty", "tty", "grp", "resource", "pwd"):
        sys.modules.setdefault(_name, types.ModuleType(_name))

from d5x_testlib import ROOT  # noqa: E402

sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts" / "d5x"))
th_mod = pytest.importorskip("klippy.toolhead")
plan_i3 = pytest.importorskip("plan_i3")


@pytest.fixture(scope="module")
def env():
    import json

    from d5x_testlib import make_geometry

    with open(os.path.join(str(ROOT), "config", "d5x", "head_hull_v12.json")) as f:
        hull = json.load(f)["points"]
    mod, geo = make_geometry({"head_hull_points": hull})
    return geo


def planner(geo, ap9=False):
    kin, th, mod, L = plan_i3.make_planner(geo, ap9=ap9)
    return kin, th, mod


def world(geo, a, b, p_bed):
    st = geo.bed_ik(a, b)
    R, p = st["R"], st["p"]
    return [sum(R[r][c] * p_bed[c] for c in range(3)) + p[r] for r in range(3)]


def pose(geo, p_bed, a, b, e=0.0):
    """Toolhead position [X Y Z E A B P Q] for a bed point (head vertical)."""
    return world(geo, a, b, p_bed) + [e, a, b, 0.0, 0.0]


def plan(kin, th, mod, positions, speed, ap9=False):
    q = th_mod.LookAheadQueue()
    moves = []
    for cur, new in zip(positions[:-1], positions[1:]):
        s = mod._world_speed(cur, new, speed) if ap9 else speed
        mv = th_mod.Move(th, cur, new, s)
        if not mv.move_d:
            continue
        if mv.is_kinematic_move:
            kin.check_move(mv)
        for e_index, ea in enumerate(th.extra_axes):
            if mv.axes_d[e_index + 3]:
                ea.check_move(mv, e_index + 3)
        q.add_move(mv)
        moves.append(mv)
    q.flush()
    return moves


def tilting_line(geo, n=24, length=48.0, b0=0.0, b1=-3.0, e_per_mm=0.033):
    """Straight line in the bed frame (y = 20, z = 10) while B changes with a
    growing rate (dynamic tilting), extrusion with constant E per bed-mm."""
    pts, e = [], 0.0
    for k in range(n + 1):
        u = k / n
        p = [-length / 2 + length * u, 20.0, 10.0]
        if k:
            e += e_per_mm * length / n
        pts.append(pose(geo, p, 0.0, b0 + (b1 - b0) * u * u, e))
    return pts


def test_move_length_relative_to_the_bed(env):
    geo = env
    kin, th, mod = planner(geo)
    # flat bed: world distance
    mv = th_mod.Move(th, [0, 0, 10, 0, 0, 0, 0, 0], [10, 0, 10, 0, 0, 0, 0, 0], 50)
    assert abs(mv.move_d - 10.0) < 1e-12 and mv.junction_r is None
    # tilted bed at rest: rigid transform, same length, direction in the bed frame
    a, b = 5.0, -12.0
    p0, p1 = [0.0, 0.0, 10.0], [6.0, 8.0, 10.0]
    mv = th_mod.Move(th, pose(geo, p0, a, b), pose(geo, p1, a, b), 50)
    assert abs(mv.move_d - 10.0) < 1e-9
    assert all(abs(x - y) < 1e-9 for x, y in zip(mv.junction_r, [0.6, 0.8, 0.0]))
    # bed rotates: L_rel
    s, e = pose(geo, p0, 0.0, 0.0), pose(geo, p1, 0.0, -4.0)
    mv = th_mod.Move(th, s, e, 50)
    l_rel = math.dist(geo.bed_world_to_bed(0.0, 0.0, s[:3]), geo.bed_world_to_bed(0.0, -4.0, e[:3]))
    assert abs(mv.move_d - l_rel) < 1e-9
    assert abs(mv.move_d - math.dist(s[:3], e[:3])) > 0.1  # differs from the world distance
    # nozzle fixed on the part, bed tilts about it: virtual length in degrees
    s, e = pose(geo, p0, 0.0, 0.0), pose(geo, p0, 0.0, -4.0)
    mv = th_mod.Move(th, s, e, 50)
    assert abs(mv.move_d - 4.0) < 1e-9 and mv.is_kinematic_move


def test_extrusion_per_bed_mm_constant_while_tilting(env):
    geo = env
    pts = tilting_line(geo)
    kin, th, mod = planner(geo)
    moves = plan(kin, th, mod, pts, 50.0)
    ratios = [mv.axes_r[3] for mv in moves]
    assert max(ratios) - min(ratios) < 1e-6 * max(ratios)
    assert abs(ratios[0] - 0.033) < 1e-6
    # constant speed through the junctions (no extruder corner limit)
    mid = moves[2:-2]
    assert min(mv.start_v for mv in mid) > 49.9
    # AP9 semantics: E per world-mm changes with the bed rotation
    kin9, th9, mod9 = planner(geo, ap9=True)
    moves9 = plan(kin9, th9, mod9, pts, 50.0, ap9=True)
    r9 = [mv.axes_r[3] for mv in moves9]
    assert (max(r9) - min(r9)) / max(r9) > 0.01
    # ... and the extrusion rate (E per s) jumps at the junctions, because AP9
    # keeps the world speed continuous; AP10 keeps the speed on the part and
    # the E rate continuous
    def e_rate_jumps(moves):
        return max(abs(m1.start_v * m1.axes_r[3] - m0.end_v * m0.axes_r[3])
                   for m0, m1 in zip(moves[:-1], moves[1:]))

    assert e_rate_jumps(moves) < 1e-9
    assert e_rate_jumps(moves9) > 1e-4


def test_max_extrusion_check_uses_the_bed_path(env):
    """TCP almost fixed in the world while the bed turns under it: the
    nozzle lays a bead on the part. AP9 divided E by the tiny world distance
    ("Move exceeds maximum extrusion"); AP10 divides by the bed path."""
    geo = env
    w = pose(geo, [150.0, 0.0, 10.0], 0.0, 0.0)
    s = w[:3] + [0.0, 0.0, 0.0, 0.0, 0.0]
    e = [w[0] + 0.001, w[1], w[2], 0.25, 0.0, -2.0, 0.0, 0.0]
    kin, th, mod = planner(geo)
    mv = th_mod.Move(th, s, e, 20.0)
    kin.check_move(mv)
    th.extra_axes[0].check_move(mv, 3)  # passes
    l_rel = math.dist(geo.bed_world_to_bed(0, 0, s[:3]), geo.bed_world_to_bed(0, -2.0, e[:3]))
    assert l_rel > 4.0 and abs(mv.axes_r[3] - 0.25 / l_rel) < 1e-9
    kin9, th9, mod9 = planner(geo, ap9=True)
    mv9 = th_mod.Move(th9, s, e, 20.0)
    with pytest.raises(plan_i3.PlanError, match="maximum extrusion"):
        th9.extra_axes[0].check_move(mv9, 3)


def square_layer(geo, z, a, b, e0, side=12.0, n_side=4):
    pts, e = [], e0
    c = side / 2
    corners = [(-c, -c), (c, -c), (c, c), (-c, c), (-c, -c)]
    for (x0, y0), (x1, y1) in zip(corners[:-1], corners[1:]):
        for k in range(1, n_side + 1):
            u = k / n_side
            e += 0.033 * side / n_side
            ak = a(len(pts)) if callable(a) else a
            bk = b(len(pts)) if callable(b) else b
            pts.append(pose(geo, [x0 + (x1 - x0) * u, y0 + (y1 - y0) * u, z], ak, bk, e))
    return pts, e


def test_staircase_stops_smooth_profile_does_not(env):
    """AP8: the build direction steps by 0.76 deg in the layer-change move ->
    the angular rate jumps -> junction speed ~0 (stop). AP10: the same change
    spread over the layer -> no stop."""
    geo = env
    kin, th, mod = planner(geo)
    step = 0.76
    # staircase: layer 1 at B = 0, a short move to layer 2 with B = -0.76
    l1, e = square_layer(geo, 10.0, 0.0, 0.0, 0.0)
    l2, e = square_layer(geo, 10.2, 0.0, -step, e)
    stair = l1 + l2
    m_stair = plan(kin, th, mod, stair, 50.0)
    # smooth: B ramps through layer 2 (same end pose)
    n = 16
    l2s, e2 = square_layer(geo, 10.2, 0.0, lambda k: -step * (k + 1) / n, l1[-1][3])
    smooth = l1 + l2s
    m_smooth = plan(kin, th, mod, smooth, 50.0)

    def junctions(moves):
        out = []
        for m0, m1 in zip(moves[:-1], moves[1:]):
            d0 = m0.junction_r or m0.axes_r[:3]
            d1 = m1.junction_r or m1.axes_r[:3]
            corner = sum(x * y for x, y in zip(d0, d1)) < 0.99
            out.append((m1.start_v, corner))
        return out

    js, jm = junctions(m_stair), junctions(m_smooth)
    k_step = len(l1) - 1  # first move of layer 2
    assert js[k_step - 1][0] < 2.0  # stop at the angle step
    # smooth: only the square corners (scv) slow down, never below ~5 mm/s
    straight = [v for v, corner in jm if not corner]
    assert min(straight) > 40.0
    assert min(v for v, corner in jm) > 4.0
    # angular rate within the limits everywhere
    for mv in m_smooth + m_stair:
        dur = mv.accel_t + mv.cruise_t + mv.decel_t
        db = abs(mv.end_pos[5] - mv.start_pos[5])
        assert db / dur <= kin.bed_rate * 1.0001


def test_lookahead_slows_down_before_a_tilt_limited_move(env):
    geo = env
    kin, th, mod = planner(geo)
    pts = []
    for k in range(6):  # 6 x 20 mm at 150 mm/s, flat orientation
        pts.append(pose(geo, [-100.0 + 20.0 * k, 0.0, 10.0], 0.0, 0.0))
    # then 10 mm with a 5 deg bed change: at 150 mm/s that would be 75 deg/s
    pts.append(pose(geo, [10.0, 0.0, 10.0], 0.0, -5.0))
    pts.append(pose(geo, [30.0, 0.0, 10.0], 0.0, -5.0))
    moves = plan(kin, th, mod, pts, 150.0)
    lim = moves[5]
    dur = lim.accel_t + lim.cruise_t + lim.decel_t
    assert 5.0 / dur <= kin.bed_rate * 1.0001          # angular rate
    assert lim.accel * 5.0 / lim.move_d <= kin.bed_accel * 1.0001  # angular accel
    # the previous moves decelerate in time (look-ahead), no jump
    assert abs(moves[4].end_v - lim.start_v) < 1e-9
    assert lim.start_v <= lim.cruise_v + 1e-9
    assert moves[4].decel_t > 0.0 and moves[4].cruise_v > lim.cruise_v
    # the junction into the tilt move is limited by the angular corner rate
    rate_jump = lim.start_v * 5.0 / lim.move_d
    assert rate_jump <= kin.corner_rate * 1.0001


def test_world_speed_cap_while_the_bed_rotates(env):
    """Bed rotation adds world speed: the world TCP speed stays below
    max_velocity although the path relative to the bed is slower."""
    geo = env
    kin, th, mod = planner(geo)
    s = pose(geo, [150.0, 0.0, 10.0], 0.0, 0.0)
    e = pose(geo, [150.0, 2.0, 10.0], 0.0, -20.0)
    mv = th_mod.Move(th, s, e, 300.0)
    kin.check_move(mv)
    xyz = math.dist(s[:3], e[:3])
    assert xyz > mv.move_d
    assert math.sqrt(mv.max_cruise_v2) * xyz / mv.move_d <= kin.max_velocity * 1.0001
