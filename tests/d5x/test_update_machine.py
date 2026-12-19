# D5XSlicer (DTC) - tests of src/d5x/tools/update_machine.py (one command updates everything derived from I1).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
import copy
import importlib.util
import json
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
TOOL = REPO / "src" / "d5x" / "tools" / "update_machine.py"
V12_TILT = REPO / "src" / "d5x" / "tests" / "data" / "d5x_machine_v12_tilt.json"


@pytest.fixture(scope="module")
def um():
    spec = importlib.util.spec_from_file_location("update_machine", TOOL)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture()
def i1(um):
    return um.load_json(um.I1_PATH)


def test_committed_files_are_up_to_date(um):
    assert um.main(["--check"]) == 0


def test_i1_is_valid(um, i1):
    notes, errors = um.validate(i1)
    assert not errors


def test_features_fixed_bed_level_head(um, i1):
    assert um.features(i1) == {"bed_tilt": False, "head_tilt": False}


def test_features_of_archived_tilt_machine(um):
    assert um.features(um.load_json(V12_TILT)) == {"bed_tilt": True, "head_tilt": True}


def test_head_tilt_can_be_switched_back_on(um, i1):
    i1["hexapod"]["head_tilt_enabled"] = True
    assert um.features(i1) == {"bed_tilt": False, "head_tilt": True}


def test_flow_speed(um):
    # 40 mm^3/s through 0.2 x 0.44 mm lines -> 454 mm/s, rounded down to 450
    assert um.flow_speed(40, 0.2, 0.44, 1000) == 450
    assert um.flow_speed(400, 0.2, 0.44, 1000) == 1000  # capped by the planner
    assert um.percent_width("110%", 0.4) == pytest.approx(0.44)
    assert um.percent_width("0.45", 0.4) == pytest.approx(0.45)


def values(targets, name):
    return next(v for p, v in targets.items() if p.name == name)


def test_new_parts_change_the_profile(um, i1):
    """What happens when Tom enters the final parts: every derived value follows I1."""
    new = copy.deepcopy(i1)
    new["dynamics"]["planner"].update(max_velocity=800.0, max_accel=15000.0, square_corner_velocity=10.0)
    new["printing"]["max_volumetric_speed"] = 30.0
    new["printing"]["material_volumetric_speed"]["PLA"] = 35.0  # above the hotend: capped
    t = um.profile_targets(new)
    machine = values(t, "fdm_machine_d5x_common.json")
    assert set(machine["machine_max_speed_x"]) == {"800"}
    assert set(machine["machine_max_acceleration_travel"]) == {"15000"}
    assert set(machine["machine_max_jerk_y"]) == {"10"}
    process = values(t, "fdm_process_d5x_common.json")
    assert process["travel_speed"] == "800" and process["travel_acceleration"] == "15000"
    assert process["default_acceleration"] == "7500"
    assert process["inner_wall_speed"] == "340"  # 30 / (0.2 * 0.44) = 340.9
    assert values(t, "Generic PLA @DTC (5X).json")["filament_max_volumetric_speed"] == ["30"] * 6


def test_without_printing_block_only_planner_limits(um, i1):
    del i1["printing"]
    t = um.profile_targets(i1)
    assert "inner_wall_speed" not in values(t, "fdm_process_d5x_common.json")
    assert not any(p.parent.name == "filament" for p in t)


def test_profile_speeds_reach_the_targets(i1):
    """Tom 2026-12-19: machine limit 800 mm/s (measurement); printing limited by flow, not by a fixed low speed."""
    process = json.loads((REPO / "resources/profiles/D5X/process/fdm_process_d5x_common.json").read_text(encoding="utf-8"))
    assert float(process["travel_speed"]) == i1["dynamics"]["planner"]["max_velocity"] == 800
    for key in ("inner_wall_speed", "sparse_infill_speed"):
        assert float(process[key]) >= 300


def test_travel_acceleration_from_printing(um, i1):
    """Travel acceleration follows the printing block (15000), but never exceeds the planner (12000)."""
    assert values(um.profile_targets(i1), "fdm_process_d5x_common.json")["travel_acceleration"] == num_max(i1)
    i1["printing"]["travel_acceleration"] = 50000.0
    assert values(um.profile_targets(i1), "fdm_process_d5x_common.json")["travel_acceleration"] == num_max(i1)
    del i1["printing"]["travel_acceleration"]
    assert values(um.profile_targets(i1), "fdm_process_d5x_common.json")["travel_acceleration"] == num_max(i1)


def num_max(i1):
    return str(int(i1["dynamics"]["planner"]["max_accel"]))
