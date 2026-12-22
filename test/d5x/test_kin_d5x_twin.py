# DTC: C kinematics (kin_d5x.c) against the Python digital twin (DT1/DT2)
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Run (Windows or Linux, needs gcc, cffi, numpy and the twin d5x_twin):

    python -m pytest test/d5x -p no:cacheprovider --noconftest

--noconftest skips Kalico's test/conftest.py (it builds the full chelper,
which needs Linux). Tolerance of the joint positions: 0.01 mm (AP9)."""

import math
import random

import pytest

np = pytest.importorskip("numpy")
d5x_twin = pytest.importorskip("d5x_twin")

from d5x_testlib import make_geometry  # noqa: E402
from d5x_twin import Kinematics, load_machine, reach  # noqa: E402
from d5x_twin.transforms import EZ, rot_tilt  # noqa: E402

TOL = 0.01  # mm, requirement AP9


def load_tilt_machine():
    """The 3-PRS tilt machine the C kinematics models. Since I1 1.2 (2026-12-03) the twin's
    default machine has a fixed bed; it keeps the tilt machine as d5x_machine_v12_tilt.json."""
    from pathlib import Path

    tilt = Path(d5x_twin.__file__).parent / "data" / "d5x_machine_v12_tilt.json"
    return load_machine(tilt) if tilt.exists() else load_machine()


@pytest.fixture(scope="module")
def env():
    mod, geo = make_geometry()
    m = load_tilt_machine()
    kin = Kinematics(m)
    return dict(mod=mod, geo=geo, kin=kin, reach=reach.Reachability(kin))


def twin_state(env, x, y, z, a, b, p, q, tool=3):
    """I3 world pose -> twin MachineState (via bed coordinates)."""
    kin = env["kin"]
    bp = kin.bed.pose(a, b, 0.0)
    pb = bp.R.T @ (np.array([x, y, z]) - bp.p)
    nb = bp.R.T @ (rot_tilt(q, p) @ EZ)
    return kin.state(pb, nb, (a, b), tool), pb


def random_pose(rng, wide=True):
    if wide:
        return (
            rng.uniform(-260, 260),
            rng.uniform(-260, 260),
            rng.uniform(-30, 560),
            rng.uniform(-32, 32),
            rng.uniform(-32, 32),
            rng.uniform(0, 45),
            rng.uniform(0, 360),
        )
    r = 180 * math.sqrt(rng.random())
    phi = rng.uniform(0, 2 * math.pi)
    return (
        r * math.cos(phi),
        r * math.sin(phi),
        rng.uniform(5, 450),
        rng.uniform(-20, 20),
        rng.uniform(-20, 20),
        rng.uniform(0, 20),
        rng.uniform(0, 360),
    )


def joint_dev(env, pose):
    st, _ = twin_state(env, *pose)
    j = env["geo"].joints(env["geo"].pose7(*pose))
    return max(
        np.max(np.abs(np.array(j[:6]) - st.head.zc)),
        np.max(np.abs(np.array(j[6:]) - st.bed.slider)),
    )


def test_joints_match_twin_random(env):
    rng = random.Random(20261202)
    worst = max(joint_dev(env, random_pose(rng)) for _ in range(5000))
    assert worst < TOL
    assert worst < 1e-6  # in fact identical up to rounding


def test_joints_match_twin_reachable(env):
    rng = random.Random(7)
    worst = 0.0
    n_ok = 0
    for _ in range(3000):
        pose = random_pose(rng, wide=False)
        bits, _ = env["geo"].check_pose(
            env["geo"].pose7(*pose), env["mod"].CF_VOLUME
        )
        n_ok += bits == 0
        worst = max(worst, joint_dev(env, pose))
    assert n_ok > 1000
    assert worst < 1e-6


def test_limit_codes_match_twin(env):
    mod, geo = env["mod"], env["geo"]
    rng = random.Random(3)
    flags = mod.CF_VOLUME | mod.CF_AMPLIFICATION | mod.CF_BED_COND
    mismatch = []
    reachable = 0
    for _ in range(2000):
        pose = (
            random_pose(rng)
            if rng.random() < 0.5
            else random_pose(rng, wide=False)
        )
        st, pb = twin_state(env, *pose)
        r = env["reach"].check_state(st, pb, collision=False)
        twin_codes = sorted({c["code"] for c in r.reasons})
        bits, _ = geo.check_pose(geo.pose7(*pose), flags)
        c_codes = sorted(mod.violation_codes(bits))
        reachable += not c_codes
        if twin_codes != c_codes:
            mismatch.append((pose, twin_codes, c_codes))
    assert not mismatch, mismatch[:5]
    assert reachable > 300


EDGE_POSES = [
    # reference pose of the CAD (STEP export) and plate level
    (0, 0, 150, 0, 0, 0, 0),
    (0, 0, 0.2, 0, 0, 0, 0),
    (210, 0, 0.2, 0, 0, 0, 0),
    (0, -210, 500, 0, 0, 0, 0),
    # bed at the tilt limit in several directions
    (0, 0, 60, 30, 0, 0, 0),
    (0, 0, 60, -30, 0, 0, 0),
    (0, 0, 60, 0, 30, 0, 0),
    (0, 0, 60, 0, -30, 0, 0),
    (0, 0, 60, 21.2, 21.2, 0, 0),
    (0, 0, 60, 30.01, 0, 0, 0),  # just over the limit
    (0, 0, 60, 30, 30, 0, 0),  # 41.4 deg: over the limit
    # head tilt targets of the CAD (kin12)
    (0, 0, 100, 0, 0, 35, 0),
    (90, 0, 100, 0, 0, 30, 180),
    (175, 0, 100, 0, 0, 20, 180),
    (0, 0, 100, 0, 0, 36, 270),
    (0, 0, 100, 0, 0, 45, 90),  # beyond the joint cones
    # azimuth wrap and P = 0
    (20, 30, 80, 5, -5, 10, 359.999),
    (20, 30, 80, 5, -5, 10, -0.001),
    (20, 30, 80, 5, -5, 0, 123.0),
    # combined bed + head (R1-F9: bed main angle, head the rest)
    (50, -40, 40, 15, -10, 15, 210),
    # docks (I1 tools[*].dock), nozzle 2 mm below the dock tip height
    (-175, -311.5, 518, 0, 0, 0, 0),
    (175, -311.5, 518, 0, 0, 0, 0),
    # out of reach
    (300, 0, 50, 0, 0, 0, 0),
    (0, 0, 700, 0, 0, 0, 0),
    (0, 0, -150, 0, 0, 0, 0),
]


@pytest.mark.parametrize("pose", EDGE_POSES)
def test_edge_cases(env, pose):
    mod, geo = env["mod"], env["geo"]
    assert joint_dev(env, pose) < 1e-6
    st, pb = twin_state(env, *pose)
    r = env["reach"].check_state(st, pb, collision=False)
    bits, _ = geo.check_pose(
        geo.pose7(*pose), mod.CF_VOLUME | mod.CF_AMPLIFICATION | mod.CF_BED_COND
    )
    assert sorted({c["code"] for c in r.reasons}) == sorted(
        mod.violation_codes(bits)
    )


def test_azimuth_wrap_and_zero_tilt(env):
    geo = env["geo"]
    a = geo.joints(geo.pose7(20, 30, 80, 5, -5, 10, 359.999))
    b = geo.joints(geo.pose7(20, 30, 80, 5, -5, 10, -0.001))
    assert max(abs(u - v) for u, v in zip(a, b)) < 1e-9
    c = geo.joints(geo.pose7(20, 30, 80, 5, -5, 0, 0))
    d = geo.joints(geo.pose7(20, 30, 80, 5, -5, 0, 123))
    assert max(abs(u - v) for u, v in zip(c, d)) < 1e-12


def test_bed_limits_at_30_degrees(env):
    """CAD study BETT_30GRAD: slider stroke -119.9 ... +150.1 at 30 deg."""
    geo = env["geo"]
    lo, hi = 1e9, -1e9
    for az in range(0, 360, 5):
        a = -30 * math.sin(math.radians(az))
        b = 30 * math.cos(math.radians(az))
        st = geo.bed_ik(a, b)
        lo = min(lo, min(st["slider"]))
        hi = max(hi, max(st["slider"]))
        assert st["ok"]
    assert -120.0 < lo < -119.5
    assert 149.5 < hi < 150.2


def test_bed_parasitic_motion(env):
    geo, kin = env["geo"], env["kin"]
    rng = random.Random(11)
    worst_p = worst_yaw = 0.0
    shift_max = 0.0
    for _ in range(500):
        a, b = rng.uniform(-21, 21), rng.uniform(-21, 21)
        tw = kin.bed.pose(a, b, 0.0)
        c = geo.bed_ik(a, b)
        worst_p = max(worst_p, float(np.max(np.abs(np.array(c["p"]) - tw.p))))
        worst_yaw = max(worst_yaw, abs(c["yaw"] - tw.yaw))
        worst_R = float(np.max(np.abs(np.array(c["R"]) - tw.R)))
        assert worst_R < 1e-9
        shift_max = max(shift_max, math.hypot(c["p"][0], c["p"][1]))
    assert worst_p < 1e-9 and worst_yaw < 1e-9
    # 30 deg: centre shift up to 28 mm (DT1)
    c = geo.bed_ik(30, 0)
    assert 20 < math.hypot(c["p"][0], c["p"][1]) < 30


def test_forward_kinematics_roundtrip(env):
    mod, geo = env["mod"], env["geo"]
    rng = random.Random(5)
    n = 0
    while n < 300:
        pose = random_pose(rng, wide=False)
        p7 = geo.pose7(*pose)
        if geo.check_pose(p7, mod.CF_VOLUME)[0]:
            continue
        n += 1
        zc = geo.head_ik(p7)
        res, it = geo.head_fk(zc, [0, 0, 200, 0, 0, 0])
        assert res is not None
        assert max(abs(res[k] - p7[k]) for k in range(3)) < 1e-6
        assert abs(res[3] - p7[5]) < 1e-9 and abs(res[4] - p7[6]) < 1e-9
        assert abs(res[5]) < 1e-6
        sl = geo.bed_ik(pose[3], pose[4])["slider"]
        bres, it = geo.bed_fk(sl, [0, 0, 0])
        assert abs(bres[0] - pose[3]) < 1e-6 and abs(bres[1] - pose[4]) < 1e-6
        assert abs(bres[2]) < 1e-6


def test_stepper_callbacks(env):
    """The itersolve callbacks give the same values as d5x_joints()."""
    mod, geo = env["mod"], env["geo"]
    ffi, lib = geo.ffi, geo.lib
    sks = [lib.d5x_carriage_stepper_alloc(geo.geom, k) for k in range(6)]
    sks += [lib.d5x_slider_stepper_alloc(geo.geom, k) for k in range(3)]
    rng = random.Random(9)
    for _ in range(200):
        p7 = geo.pose7(*random_pose(rng, wide=False))
        j = geo.joints(p7)
        arr = ffi.new("double[7]", p7)
        vals = [lib.d5x_stepper_calc_pose(sk, arr) for sk in sks]
        assert max(abs(u - v) for u, v in zip(vals, j)) < 1e-12


def test_segment_joint_ratios(env):
    """Joint travel per unit move distance (used for the speed limits)."""
    mod, geo = env["mod"], env["geo"]
    a = geo.pose7(0, 0, 100, 0, 0, 0, 0)
    b = geo.pose7(0, 0, 200, 0, 0, 0, 0)
    bits, out = geo.check_segment(a, b, 100.0, 8, mod.CF_AMPLIFICATION)
    assert bits == 0 and abs(out[0] - 1.0) < 1e-9 and out[1] == 0.0
    assert out[2] == -1 and out[3] == 9
    # pure bed tilt 0 -> 10 deg (virtual length 10 deg): slider mm per deg
    c = geo.pose7(0, 0, 100, 10, 0, 0, 0)
    bits, out = geo.check_segment(a, c, 10.0, 10, 0)
    assert bits == 0 and out[0] == 0.0
    # 3-PRS: about r * pi / 180 = 4.7 mm per deg at the star radius
    assert 3.0 < out[1] < 6.0


def test_segment_unreachable_middle(env):
    mod, geo = env["mod"], env["geo"]
    # bed tilt passes over 30 deg in the middle (A -25 -> B... no: linear in
    # A/B: (25, -25) -> (25, 25) passes (25, 0) = 25 deg, ends at 35.4 deg)
    a = geo.pose7(0, 0, 80, 25, 0, 0, 0)
    b = geo.pose7(0, 0, 80, 25, 25, 0, 0)
    bits, out = geo.check_segment(a, b, 25.0, 10, mod.CF_BED_COND)
    assert "bed_tilt" in mod.violation_codes(bits)
    assert out[2] > 0  # first failing sample is not the start


def test_head_hull_collision(env):
    """Default hull (discs from the CAD band profile) vs the bed plane."""
    mod, geo = env["mod"], env["geo"]
    flags = mod.CF_COLLISION | mod.CF_VOLUME
    assert geo.check_pose(geo.pose7(0, 0, 0.3, 0, 0, 0, 0), flags)[0] == 0
    assert geo.check_pose(geo.pose7(0, 0, 0.3, 0, 0, 3, 0), flags)[0] == 0
    bits, m = geo.check_pose(geo.pose7(0, 0, 0.3, 0, 0, 6, 0), flags)
    assert "collision" in mod.violation_codes(bits)
    assert geo.check_pose(geo.pose7(0, 0, 30, 0, 0, 20, 0), flags)[0] == 0
    # nozzle below the tilted bed surface
    bits, m = geo.check_pose(geo.pose7(0, 100, 20, 20, 0, 0, 0), flags)
    assert "build_volume" in mod.violation_codes(bits)


def _max_tilt(geo, flags, x, y, h, az):
    lo, hi = 0.0, 60.0
    for _ in range(25):
        mid = 0.5 * (lo + hi)
        if geo.check_pose(geo.pose7(x, y, h, 0, 0, mid, az), flags)[0]:
            hi = mid
        else:
            lo = mid
    return lo


def test_head_hull_matches_twin_collision(env):
    """CAD point hull (config/d5x/head_hull_v12.json) against the twin's
    mesh collision (head vs bed): largest head tilt near the plate."""
    import json

    from d5x_testlib import ROOT

    try:
        from d5x_twin.geometry import Scene

        scene = Scene(env["kin"])
    except Exception as e:
        pytest.skip("twin CAD geometry not available: %s" % (e,))
    mod, geo_d = env["mod"], env["geo"]
    pts = json.loads(
        (ROOT / "config" / "d5x" / "head_hull_v12.json").read_text(
            encoding="utf-8"
        )
    )["points"]
    geo_p = mod.D5XGeometry({"head_hull_points": pts}, geo_d.ffi, geo_d.lib)
    rch = reach.Reachability(env["kin"], scene)
    flags = mod.CF_COLLISION | mod.CF_VOLUME
    for x, y, h in [(0, 0, 0.3), (0, 0, 3.0), (100, 0, 0.3)]:
        for az in (0, 90, 225, 270):
            twin = rch.max_head_tilt((x, y, h), az, collision=True)
            fw_pts = _max_tilt(geo_p, flags, x, y, h, az)
            fw_disc = _max_tilt(geo_d, flags, x, y, h, az)
            # twin bisection tolerance 0.25 deg (returns the lower bound)
            assert abs(fw_pts - twin) < 0.35, (x, y, h, az, twin, fw_pts)
            assert fw_disc <= twin + 0.3, (x, y, h, az, twin, fw_disc)


def test_tool_offset_matches_twin(env):
    geo = env["geo"]
    m = load_tilt_machine()
    raw = m.to_dict()
    raw["tools"][5]["offset"] = [1.5, -2.0, 3.0]
    from d5x_twin.machine import Machine

    kin = Kinematics(Machine(raw))
    pose = (30, -20, 60, 10, 5, 15, 60)
    bp = kin.bed.pose(pose[3], pose[4], 0.0)
    pb = bp.R.T @ (np.array(pose[:3]) - bp.p)
    nb = bp.R.T @ (rot_tilt(pose[6], pose[5]) @ EZ)
    st = kin.state(pb, nb, (pose[3], pose[4]), 5)
    geo.set_tool_offset([1.5, -2.0, 3.0])
    try:
        j = geo.joints(geo.pose7(*pose))
    finally:
        geo.set_tool_offset([0.0, 0.0, 0.0])
    assert float(np.max(np.abs(np.array(j[:6]) - st.head.zc))) < 1e-6
