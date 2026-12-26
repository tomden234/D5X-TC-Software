"""Offline Klipper template checks for the layout T0-T7 plus pen."""

import configparser
from pathlib import Path

import jinja2
import pytest


def test_dock_macros():
    cfg = configparser.RawConfigParser()
    base = Path(__file__).resolve().parents[2] / "config/d5x"
    cfg.read(
        [str(base / "d5x_macros.cfg"), str(base / "d5x_pen.cfg")],
        encoding="utf-8",
    )
    env = jinja2.Environment(variable_start_string="{", variable_end_string="}")
    for name in cfg.sections():
        if cfg.has_option(name, "gcode"):
            env.from_string(cfg.get(name, "gcode"))
    for t in range(8):
        assert (
            cfg.get("gcode_macro T%d" % t, "gcode").strip()
            == "_TOOLCHANGE T=%d" % t
        )
    for t in (8, 9):  # old files must stop with a message
        assert "action_raise_error" in cfg.get("gcode_macro T%d" % t, "gcode")
    assert "_TOOLCHANGE T=8" in cfg.get("gcode_macro DX_PEN_HOLEN", "gcode")
    assert "TARGET=0" in cfg.get("gcode_macro DX_PEN_HOLEN", "gcode")
    start = env.from_string(
        cfg.get("gcode_macro PRINT_START", "gcode").split("CLEAR_PAUSE")[0]
    )

    def fail(msg):
        raise ValueError(msg)

    def render(tool, tools):
        return start.render(
            params={"TOOL": tool, "TOOLS": tools},
            printer={"d5x_kinematics": {"chamber_temp_max": 55}},
            action_raise_error=fail,
        )

    render("7", "7,4,6")
    for t in ("8", "9", "10", "-1"):
        with pytest.raises(ValueError):
            render(t, "0")
        with pytest.raises(ValueError):
            render("0", "0," + t)
