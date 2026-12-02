# SPDX-License-Identifier: AGPL-3.0-or-later
"""Klipper-like planner: trapezoids, square corner velocity, minimum cruise ratio, look-ahead, axis limits."""
import math

import numpy as np
import pytest

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.planner import plan
from d5x_twin.simulate import parse_gcode, simulate


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def test_single_move_trapezoid():
    pl = plan([{"p": [0, 0, 10]}, {"p": [100, 0, 10], "f": 100}], opts={"max_accel": 3000})
    mv = pl.moves[0]
    assert mv.start_v == 0 and mv.end_v == 0 and mv.cruise_v == pytest.approx(100)
    assert pl.duration == pytest.approx(100 / 100 + 100 / 3000)


def test_short_move_triangle_and_minimum_cruise_ratio():
    p = [{"p": [0, 0, 10]}, {"p": [1, 0, 10], "f": 300}]
    tri = plan(p, opts={"max_accel": 3000, "minimum_cruise_ratio": 0.0})
    assert tri.moves[0].cruise_v == pytest.approx(math.sqrt(3000))          # peak sqrt(d a)
    assert tri.duration == pytest.approx(2 * math.sqrt(1 / 3000))
    mcr = plan(p, opts={"max_accel": 3000, "minimum_cruise_ratio": 0.5})   # Klipper default: cruise at least half the move
    assert mcr.moves[0].cruise_v == pytest.approx(math.sqrt(1500))
    assert mcr.moves[0].cruise_t > 0


def test_square_corner_velocity_at_90_degrees():
    pl = plan([{"p": [0, 0, 10]}, {"p": [100, 0, 10], "f": 200}, {"p": [100, 100, 10], "f": 200}],
              opts={"square_corner_velocity": 5.0})
    assert pl.moves[0].end_v == pytest.approx(5.0, rel=1e-6)
    assert pl.moves[1].start_v == pytest.approx(5.0, rel=1e-6)
    pl8 = plan([{"p": [0, 0, 10]}, {"p": [100, 0, 10], "f": 200}, {"p": [100, 100, 10], "f": 200}],
               opts={"square_corner_velocity": 8.0})
    assert pl8.moves[0].end_v == pytest.approx(8.0, rel=1e-6)


def test_straight_junction_and_reversal():
    straight = plan([{"p": [0, 0, 10]}, {"p": [50, 0, 10], "f": 100}, {"p": [100, 0, 10], "f": 100}])
    assert straight.moves[0].end_v == pytest.approx(100)
    rev = plan([{"p": [0, 0, 10]}, {"p": [50, 0, 10], "f": 100}, {"p": [0, 0, 10], "f": 100}])
    assert rev.moves[0].end_v == pytest.approx(0.0, abs=1e-9)


def test_lookahead_many_small_moves_reaches_cruise():
    path = [{"p": [0, 0, 10]}] + [{"p": [float(i), 0, 10], "f": 200} for i in range(1, 101)]
    pl = plan(path, opts={"max_accel": 3000})
    assert max(m.cruise_v for m in pl.moves) == pytest.approx(200)
    assert pl.moves[-1].end_v == 0.0
    assert pl.duration == pytest.approx(100 / 200 + 200 / 3000, rel=1e-6)
    s = pl.at(pl.duration / 2)
    assert s.sd == pytest.approx(200)


def test_degenerate_paths():
    pl = plan([{"p": [0, 0, 10]}, {"p": [0, 0, 10], "tool": 2}])       # tool change only: no motion
    assert pl.moves == [] and pl.duration == 0
    assert len(pl.samples(0.05)) == 1


def test_bed_tilt_limits(kin):
    ang = plan([{"p": [0, 0, 10]}, {"p": [0, 0, 10], "bed": [10, 0]}], kin)
    assert ang.moves[0].kind == "angular"
    assert ang.duration == pytest.approx(10 / 8 + 8 / 80)                # tilt rate 8 deg/s, 80 deg/s^2 (I1 planner)
    mix = plan([{"p": [0, 0, 10]}, {"p": [100, 0, 10], "bed": [0, 5], "f": 300}], kin)
    mv = mix.moves[0]
    assert mv.accel == pytest.approx(80 * 100 / 5) and mv.cruise_v <= 8 * 100 / 5 + 1e-9
    assert "bed_tilt_rate" in mv.limits
    # linear -> angular junction stops
    seq = plan([{"p": [0, 0, 10]}, {"p": [50, 0, 10], "f": 100}, {"p": [50, 0, 10], "bed": [5, 0]}], kin)
    assert seq.moves[0].end_v == 0.0


def test_joint_speed_limit(kin):
    R = Reachability(kin)
    res = simulate(R, [{"p": [0, 0, 10]}, {"p": [0, 0, 300], "f": 300}], opts={"carriage_speed_max": 80.0, "dt": 0.02})
    assert res["ok"], res["violations"]
    assert max(s["carriage_speed"] for s in res["samples"][1:]) <= 80.0 * 1.02
    assert "carriage_speed" in res["plan"]["moves"][0]["limits"]


def test_samples_continuous_and_complete(kin):
    pl = plan(parse_gcode("G1 X0 Y0 Z5 F6000\nG1 X60 Y0 F3000\nG1 X60 Y60\nG1 X0 Y60 A10"), kin)
    S = pl.samples(0.01)
    t = np.array([s.t for s in S])
    assert np.all(np.diff(t) >= -1e-12) and t[-1] == pytest.approx(pl.duration)
    pts = np.array([pl.config(s.move, s.s)[0] for s in S])
    assert np.max(np.linalg.norm(np.diff(pts, axis=0), axis=1)) < 300 * 0.011     # no jumps
    both = pl.samples(0.01, both_sides=True)
    assert len(both) > len(S)


def test_simulate_trapezoid_still_available(kin):
    R = Reachability(kin)
    p = [{"p": [0, 0, 10]}, {"p": [50, 0, 10], "f": 100}, {"p": [50, 50, 10], "f": 100}]
    old = simulate(R, p, opts={"planner": "trapezoid"})
    new = simulate(R, p)
    assert old["ok"] and new["ok"]
    assert old["duration_s"] == pytest.approx(2 * (50 / 100 + 100 / 3000), rel=1e-3)
    assert new["duration_s"] < old["duration_s"]                          # look-ahead: no full stop at the corner
    s = new["samples"][len(new["samples"]) // 3]
    assert len(s["carriage_v"]) == 6 and len(s["slider_v"]) == 3 and "phase" in s
