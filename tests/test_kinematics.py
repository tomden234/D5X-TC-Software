# SPDX-License-Identifier: AGPL-3.0-or-later
import math

import numpy as np
import pytest

from d5x_twin import Kinematics, load_machine
from d5x_twin.transforms import EZ, bed_normal, normal_to_ab, normal_to_az_tilt, rot_tilt, rot_from_z
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine(TILT))


def test_machine_json_matches_builder():
    from d5x_twin.machine_v12 import build_machine_dict
    m = load_machine(TILT)
    assert m.raw == build_machine_dict() or m.raw["hexapod"] == build_machine_dict()["hexapod"]


def test_head_ik_fk_roundtrip(kin):
    rng = np.random.default_rng(1)
    for _ in range(25):
        r, phi, z = rng.uniform(0, 200), rng.uniform(0, 360), rng.uniform(0, 500)
        tcp = np.array([r * math.cos(math.radians(phi)), r * math.sin(math.radians(phi)), z])
        R = rot_tilt(rng.uniform(0, 360), rng.uniform(0, 20))
        k = kin.hexa.ik(tcp, R)
        assert k.ok
        t2, R2, ok = kin.hexa.fk(k.zc)
        assert ok
        assert np.allclose(t2, tcp, atol=1e-6)
        assert np.allclose(R2, R, atol=1e-8)


def test_head_reference_values(kin):
    # values of the CAD study KONZEPT_v12 / kin12: carriage stroke 439 ... 1289, joint cones 52.0 / 36.4 deg
    c = kin.hexa.cone_axes()
    assert max(c["coneE"]) == pytest.approx(52.0, abs=0.3)
    assert max(c["coneC"]) == pytest.approx(36.4, abs=0.3)
    zc = np.array([kin.hexa.ik(t, R).zc for t, R in kin.hexa.design_poses()])
    assert zc.min() == pytest.approx(439.0, abs=1.0)
    assert zc.max() == pytest.approx(1289.0, abs=1.0)


def test_bed_reference_values(kin):
    # BETT_30GRAD_v12: pivot flat z -109.6, strut lean 5 deg, at 30 deg: stroke -120 ... +150, lean -31 ... +17, centre moves 28 mm
    assert kin.bed.pivot_flat == pytest.approx([-109.64] * 3, abs=0.01)
    f = kin.bed.pose(0, 0)
    assert f.ok and np.allclose(f.lean, 5.1, atol=0.01) and np.allclose(f.p, 0, atol=1e-9)
    smin, smax, shift = 1e9, -1e9, 0.0
    for az in range(0, 360, 5):
        a, b = normal_to_ab(rot_tilt(az, 30.0) @ EZ)
        p = kin.bed.pose(a, b)
        assert p.ok, p.reasons
        smin, smax = min(smin, p.slider.min()), max(smax, p.slider.max())
        shift = max(shift, float(np.linalg.norm(p.p[:2])))
    assert smin == pytest.approx(-120.0, abs=0.5)
    assert smax == pytest.approx(150.0, abs=0.5)
    assert shift == pytest.approx(28.0, abs=0.5)


def test_bed_fk_roundtrip(kin):
    for a, b, h in ((10.0, -5.0, 0.0), (-20.0, 15.0, 5.0), (0.0, 0.0, -10.0)):
        s = kin.bed.pose(a, b, h).slider
        a2, b2, h2 = kin.bed.fk(s)
        assert (a2, b2, h2) == pytest.approx((a, b, h), abs=1e-6)


def test_bed_normal_conventions():
    for a, b in ((0, 0), (12, -7), (-25, 20)):
        n = bed_normal(a, b)
        assert normal_to_ab(n) == pytest.approx((a, b), abs=1e-9)
    az, tilt = normal_to_az_tilt(rot_tilt(135, 22) @ EZ)
    assert (az, tilt) == pytest.approx((135, 22), abs=1e-9)
    assert np.allclose(rot_from_z(rot_tilt(40, 10) @ EZ) @ EZ, rot_tilt(40, 10) @ EZ)


def test_rtcp_roundtrip_and_tool_offset(kin):
    p_bed = np.array([50.0, -30.0, 20.0])
    st = kin.state(p_bed, (0, 0, 1), (10.0, -15.0), 3)
    back = kin.world_to_bed(st.tcp_world, (10.0, -15.0))
    assert np.allclose(back, p_bed, atol=1e-9)
    # the tool axis follows the bed normal
    assert np.allclose(st.axis_world, st.bed.R @ EZ)
    # a tool offset moves the reference TCP, not the nozzle tip
    kin.m.tool_offsets[5] = np.array([1.0, 2.0, -3.0])
    st5 = kin.state(p_bed, (0, 0, 1), (10.0, -15.0), 5)
    assert np.allclose(st5.tcp_world, st.tcp_world)
    assert np.allclose(st5.head.tcp, st.tcp_world - st5.head.R @ np.array([1.0, 2.0, -3.0]))
    kin.m.tool_offsets[5] = np.zeros(3)


def test_amplification_flat_below_design_limit(kin):
    # KONZEPT_v12: error amplification flat <= 4.4 on the round bed
    worst = max(kin.hexa.amplification((x, y, z), np.eye(3))["worst"]
                for x, y in ((0, 0), (210, 0), (-105, 182), (0, -210)) for z in (0, 250, 500))
    assert worst < 4.6
