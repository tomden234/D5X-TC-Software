# SPDX-License-Identifier: AGPL-3.0-or-later
"""Umrechnen der gespeicherten Werkzeugnummern auf T0-T7 (deploy/d5x/nummern_t07.py)."""

import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location(
    "nummern_t07", ROOT / "deploy/d5x/nummern_t07.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def make(tmp_path):
    config = tmp_path / "config"
    config.mkdir()
    (config / "d5x_variables.cfg").write_text(
        "[Variables]\nd5x_cal_day = 2461000\nd5x_cal_tools_pending = '5,6,9'\n"
        "d5x_dock_t6_x = 21.0\nd5x_pen_slot = 9\nd5x_prime_x = -198.5\n"
        "dx_parked_t9 = 1\ndx_tool = 7\ndx_tool_docked = 0\n"
    )
    heads = [{"material": "M%d" % t} for t in range(10)]
    (config / "d5x_heads.json").write_text(
        json.dumps({"version": 4, "heads": heads})
    )
    counters = {str(t): t for t in (0, 1, 2, 3, 5, 6, 7, 8, 9)}
    (tmp_path / "d5x_wartung.json").write_text(
        json.dumps({"format": 1, "werkzeuge": counters, "docks": counters})
    )
    (config / "printer.cfg").write_text(
        "[d5x_kinematics]\ninitial_tool: 9\ntool_offset_t4: 0, 0, 0\n"
        "tool_offset_t6: 1, 2, 3\n#*# tool_offset_t9 = 4, 5, 6\n"
    )
    (config / "d5x_macros.cfg").write_text("alte Nummern\n")
    return config


def test_saved_numbers_move_once_with_a_backup(tmp_path):
    config = make(tmp_path)
    backup = mod.run(tmp_path)
    values = (config / "d5x_variables.cfg").read_text()
    assert values == (
        "[Variables]\nd5x_nummern = 2\nd5x_cal_tools_pending = '4,7'\n"
        "d5x_pen_slot = 7\nd5x_prime_x = -198.5\ndx_parked_t7 = 1\n"
        "dx_tool = 5\ndx_tool_docked = 0\n"
    )
    heads = json.loads((config / "d5x_heads.json").read_text())
    assert heads["version"] == 5
    assert [h["material"] for h in heads["heads"]] == [
        "M0", "M1", "M2", "M3", "M6", "M7", "M8", "M9",
    ]  # fmt: skip
    wartung = json.loads((tmp_path / "d5x_wartung.json").read_text())
    assert wartung["werkzeuge"] == {
        "0": 0, "1": 1, "2": 2, "3": 3, "8": 5, "4": 6, "5": 7, "6": 8, "7": 9,
    }  # fmt: skip
    assert (config / "printer.cfg").read_text() == (
        "[d5x_kinematics]\ninitial_tool: 7\n"
        "tool_offset_t4: 1, 2, 3\n#*# tool_offset_t7 = 4, 5, 6\n"
    )
    assert not (config / "d5x_macros.cfg").exists()
    assert "dx_tool = 7" in (backup / "config/d5x_variables.cfg").read_text()
    assert mod.run(tmp_path) is None  # a second install changes nothing
    assert (config / "d5x_variables.cfg").read_text() == values


def test_a_new_installation_is_only_marked(tmp_path):
    assert mod.run(tmp_path) is None
    assert (tmp_path / "config/.dtc-t07").exists()
