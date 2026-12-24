# DTC: CAD v15 geometry (3 carriages, towers_center) of the C kinematics
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Defaults of d5x_geometry.py = CAD v15 = default machine of the twin."""

import json
import math
import random
from pathlib import Path

import pytest
from d5x_testlib import ROOT, make_geometry_v15


@pytest.fixture(scope="module")
def env():
    mod, geo = make_geometry_v15()
    return dict(mod=mod, geo=geo)


def test_defaults_are_v15(env):
    P = env["mod"].DEFAULTS
    assert P["towers_center"] == [0.0, -20.0]
    assert P["arm_length"] == 540.0 and P["joint_plane_height"] == 191.0
    assert P["carriage_joint_radius"] == 280.0
    assert P["effector_cone_limit"] == 57.0
    assert (P["carriage_z_min"], P["carriage_z_max"]) == (455.0, 1266.0)


def test_carriage_xy_towers_center(env):
    """carriage joint xy = towers_center + tower circle (parallel pair +-40)"""
    mod = env["mod"]
    xy = mod.carriage_xy(mod.DEFAULTS)
    # tower C (90 deg): radius 280 towards +y from (0, -20), pair +-40 in x
    cx = [xy[8], xy[10]]
    assert sorted(cx) == pytest.approx([-40.0, 40.0], abs=1e-9)
    assert xy[9] == pytest.approx(260.0, abs=1e-9)
    assert xy[11] == pytest.approx(260.0, abs=1e-9)
    assert mod.carriage_xy(dict(mod.DEFAULTS, towers_center=[0.0, 0.0]))[
        9
    ] == pytest.approx(280.0, abs=1e-9)


def test_pairs_share_carriage_height(env):
    """level head: both arms of a tower have the same carriage height, so one
    carriage per tower is exact (carriage_count 3)"""
    geo = env["geo"]
    rng = random.Random(15)
    n = 0
    for _ in range(2000):
        r = 180 * math.sqrt(rng.random())
        phi = rng.uniform(0, 2 * math.pi)
        pose = geo.pose7(
            r * math.cos(phi), r * math.sin(phi), rng.uniform(5, 450)
        )
        zc = geo.head_ik(pose)
        for k in (0, 2, 4):
            assert abs(zc[k] - zc[k + 1]) < 1e-6
        n += 1
    assert n == 2000


def test_fk_roundtrip_three_carriages(env):
    geo = env["geo"]
    rng = random.Random(16)
    for _ in range(300):
        r = 150 * math.sqrt(rng.random())
        phi = rng.uniform(0, 2 * math.pi)
        x, y, z = r * math.cos(phi), r * math.sin(phi), rng.uniform(20, 400)
        zc = geo.head_ik(geo.pose7(x, y, z))
        zc6 = [zc[0], zc[0], zc[2], zc[2], zc[4], zc[4]]
        res, it = geo.head_fk(zc6, (0.0, 0.0, 150.0, 0.0, 0.0, 0.0))
        assert res is not None
        assert max(abs(res[0] - x), abs(res[1] - y), abs(res[2] - z)) < 1e-6


def test_home_pose_untilted(env):
    """endstops of printer_v15.cfg (all 1262) give a level head pose"""
    geo, mod = env["geo"], env["mod"]
    res, it = geo.head_fk([1262.0] * 6, (0.0, 0.0, 362.0, 0.0, 0.0, 0.0))
    assert res is not None
    p, q = mod.head_angles(res[3], res[4])
    assert p < 0.05 and abs(res[5]) < 0.05
    assert abs(res[0]) < 1e-6  # symmetric in x


def test_check_pose_centre_and_limits(env):
    geo, mod = env["geo"], env["mod"]
    bits, _ = geo.check_pose(geo.pose7(0, 0, 150), mod.CF_VOLUME)
    assert bits == 0
    bits, _ = geo.check_pose(geo.pose7(0, 0, 900), mod.CF_VOLUME)
    assert bits != 0  # above the build volume / carriage stroke


def test_head_hull_v15():
    data = json.loads(
        (ROOT / "config" / "d5x" / "head_hull_v15.json").read_text(
            encoding="utf-8"
        )
    )
    pts = data["points"]
    assert 100 < len(pts) <= 1024
    assert min(p[2] for p in pts) >= 3.0


def test_joints_match_twin_v15(env):
    """carriage heights against the default (v15) machine of the twin"""
    np = pytest.importorskip("numpy")
    d5x_twin = pytest.importorskip("d5x_twin")
    from d5x_twin import Kinematics, load_machine
    from d5x_twin.transforms import EZ

    # since CAD v23 the twin's default machine is v23; the v15/v21 joints
    # these defaults belong to are kept in d5x_machine_v21.json
    old = Path(d5x_twin.__file__).parent / "data" / "d5x_machine_v21.json"
    kin = Kinematics(load_machine(old if old.exists() else None))
    geo = env["geo"]
    rng = random.Random(1)
    worst = 0.0
    for _ in range(500):
        r = 180 * math.sqrt(rng.random())
        phi = rng.uniform(0, 2 * math.pi)
        x, y, z = r * math.cos(phi), r * math.sin(phi), rng.uniform(5, 450)
        st = kin.state(np.array([x, y, z]), EZ, (0, 0), 3)
        j = geo.head_ik(geo.pose7(x, y, z))
        worst = max(
            worst, float(np.max(np.abs(np.array(st.head.zc) - np.array(j))))
        )
    assert worst < 1e-6
