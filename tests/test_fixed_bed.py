# SPDX-License-Identifier: AGPL-3.0-or-later
"""I1 1.2.0 (Tom, 2026-12-03): fixed bed, head held level, 6 carriages, travel 1000 mm/s."""
import json

import numpy as np
import pytest

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.bom import analyse
from d5x_twin.dynamics import Dynamics
from d5x_twin.machine import Machine, default_machine_path


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


def test_default_is_i1_1_2(kin):
    m = kin.m
    assert m.raw["schema_version"] == "1.2.0"
    assert m.bed_fixed and not m.head_tilt_enabled
    assert "bed" not in m.drives and len(m.arm_names) == 6
    assert m.dynamics["planner"]["max_velocity"] == 800.0      # same limit as the slicer profile since 19.12. (hand-over point 6)
    assert m.raw["printing"]["material_volumetric_speed"]["PLA"] > 0


def test_level_head_reaches_the_whole_volume(kin):
    R = Reachability(kin)
    for p in [(0, 0, 0.2), (200, 0, 1), (-140, 140, 250), (0, -205, 480)]:
        r = R.check_state(kin.state(p), p)
        assert r.ok, (p, r.reasons)
        assert np.allclose(r.state.bed.R, np.eye(3)) and np.allclose(r.state.bed.p, 0)


def test_tilts_are_refused(kin):
    R = Reachability(kin)
    r = R.check_state(kin.state((50, 0, 10), (0.3, 0, 0.95)), (50, 0, 10))
    assert [x["code"] for x in r.reasons] == ["head_tilt"]
    r = R.check_state(kin.state((0, 0, 10), (0, 0, 1), (10, 0)), (0, 0, 10))
    assert {"bed_tilt", "head_tilt"} <= {x["code"] for x in r.reasons}
    assert kin.m.head_tilt_allowed(0.0) == 0.0 and kin.m.target_head_tilt(0.0) > 0   # design tilt stays for the cones


def test_switching_head_tilt_back_on():
    d = json.loads(default_machine_path().read_text(encoding="utf-8"))
    d["hexapod"]["head_tilt_enabled"] = True
    k = Kinematics(Machine(d))
    r = Reachability(k).check_state(k.state((50, 0, 10), (0.3, 0, 0.95)), (50, 0, 10))
    assert "head_tilt" not in [x["code"] for x in r.reasons]


def test_no_bed_drive_in_dynamics_and_bom(kin):
    dyn = Dynamics(kin)
    assert dyn.bed is None
    r = dyn.static((0, 0, 10))
    assert "bed" not in r and "head" in r and dyn.violations(r) == []
    assert "fest" in analyse(kin)["results"]["bed"]
