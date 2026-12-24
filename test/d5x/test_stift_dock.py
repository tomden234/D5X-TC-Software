"""DX_SWAP_DOCKS with the pen: the pen keeps its tool number 5, only the dock positions change."""

import ast
import configparser
from pathlib import Path

import jinja2
import pytest

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def swap(a, b):
    c = configparser.RawConfigParser()
    c.read([str(BASE / "d5x_macros.cfg")], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    change = {
        k[9:]: ast.literal_eval(v.split("#")[0].strip())
        for k, v in c.items("gcode_macro _TOOLCHANGE")
        if k.startswith("variable_")
    }

    def fail(msg):
        raise ValueError(msg)

    return env.from_string(c.get("gcode_macro DX_SWAP_DOCKS", "gcode")).render(
        params={"A": str(a), "B": str(b), "CONFIRM": "1"},
        printer={
            "save_variables": {"variables": {}},
            "print_stats": {"state": "standby"},
            "d5x_kinematics": {"tool_known": True},
            "toolhead": {"homed_axes": "xyz"},
            "gcode_macro _TOOLCHANGE": change,
        },
        action_raise_error=fail,
    )


def test_pen_can_move_to_the_dock_of_t9():
    out = swap(5, 9)
    # T9 sits at x0 + 9 * pitch, the pen at x0 + 5 * pitch: they trade places
    assert "VARIABLE=d5x_dock_t5_x VALUE=189.000" in out
    assert "VARIABLE=d5x_dock_t9_x VALUE=21.000" in out
    assert "DX_CAL_TOOLS TOOLS=9\n" in out + "\n"


def test_empty_dock_is_still_refused():
    with pytest.raises(ValueError):
        swap(4, 9)
