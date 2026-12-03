# SPDX-License-Identifier: AGPL-3.0-or-later
import numpy as np
import pytest

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.transforms import EZ, normal_to_ab, rot_tilt
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)


@pytest.fixture(scope="module")
def R():
    return Reachability(Kinematics(load_machine(TILT)))


def codes(r):
    return {x["code"] for x in r.reasons}


def test_centre_and_edges_reachable(R):
    for p in ((0, 0, 0.2), (0, 0, 500), (210, 0, 0), (-105, 181.8, 250), (0, -210, 500)):
        r = R.reachable(p)
        assert r.ok, (p, r.reasons)


def test_build_volume(R):
    assert "build_volume" in codes(R.reachable((215, 0, 10)))
    assert "build_volume" in codes(R.reachable((0, 0, 501)))
    assert "build_volume" in codes(R.reachable((0, 0, -1)))


def test_bed_limits(R):
    a, b = normal_to_ab(rot_tilt(0, 35.0) @ EZ)
    assert "bed_tilt" in codes(R.reachable((0, 0, 50), bed_angles=(a, b)))
    a, b = normal_to_ab(rot_tilt(0, 30.0) @ EZ)
    assert R.reachable((0, 0, 50), bed_angles=(a, b)).ok


def test_head_tilt_limits(R):
    # target tilt 35 deg in the centre is reachable, 60 deg is not (joint cone / arm angle)
    assert R.reachable((0, 0, 100), rot_tilt(90, 35) @ EZ).ok
    r = R.reachable((0, 0, 100), rot_tilt(90, 60) @ EZ)
    assert not r.ok and codes(r) & {"joint_effector", "joint_carriage", "arm_angle", "head_singularity"}


def test_edge_tilt_reduced(R):
    # at the edge (r 210) the design allows only ~2.5 ... 10 deg head tilt
    assert not R.reachable((210, 0, 250), rot_tilt(0, 30) @ EZ).ok


def test_gimbal_representation_flagged(R):
    assert "angle_representation" in codes(R.reachable((0, 0, 10), bed_angles=(89.9, 0.0)))


def test_path(R):
    res = R.reachable_path([(0, 0, 10), (100, 0, 10), (230, 0, 10)], step=5.0)
    assert not res["ok"]
    assert res["failures"][0]["reasons"][0]["code"] == "build_volume"
    assert R.reachable_path([(0, 0, 10), (100, 50, 10)], step=5.0)["ok"]


def test_max_head_tilt_centre(R):
    t = R.max_head_tilt((0, 0, 100), 0.0)
    assert 35.0 <= t < 60.0
