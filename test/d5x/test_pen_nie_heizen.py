"""Der Stift T5 wird nie geheizt (Issue 66, C): Sperre in klippy/extras/d5x_kinematics.py und Makros."""

import configparser
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest

from klippy.extras import d5x_kinematics as mod

CFG = Path(__file__).resolve().parents[2] / "config/d5x"


class Heater:
    def __init__(self):
        self.targets = []

    def set_temp(self, degrees):
        self.targets.append(degrees)


def module(tool, docked=0, known=True):
    heater = Heater()
    saved = {"dx_tool_docked": docked}
    m = mod.D5XKinematicsModule.__new__(mod.D5XKinematicsModule)
    m.active_tool, m.tool_known = tool, known
    m.printer = SimpleNamespace(
        config_error=ValueError,
        command_error=RuntimeError,
        lookup_object=lambda name, default=None: SimpleNamespace(
            allVariables=saved
        ),
    )
    m._guard_pen(SimpleNamespace(lookup_heater=lambda name: heater))
    return m, heater


def test_no_heating_while_the_pen_is_on_the_head():
    _, heater = module(5)
    with pytest.raises(RuntimeError, match="Stift"):
        heater.set_temp(220.0)
    heater.set_temp(0.0)
    assert heater.targets == [0.0]


@pytest.mark.parametrize(
    "tool,docked,known", [(0, 0, True), (5, 1, True), (5, 0, False)]
)
def test_heating_with_a_nozzle_is_unchanged(tool, docked, known):
    _, heater = module(tool, docked, known)
    heater.set_temp(220.0)
    assert heater.targets == [220.0]


def template(file, section):
    cfg = configparser.RawConfigParser(strict=False)
    cfg.read(CFG / file, encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    text = "\n".join(
        line.split("#")[0]
        for line in cfg.get("gcode_macro " + section, "gcode").splitlines()
    )
    return env.from_string(text)


@pytest.mark.parametrize("macro", ["DX_FILAMENT_OUT", "DX_FILAMENT_IN"])
def test_filament_macros_skip_the_pen(macro):
    printer = {
        "save_variables": {"variables": {}},
        "d5x_kinematics": {"tool": 5},
        "gcode_macro DX_FILAMENT_OUT": {"length": 10.0, "speed": 5.0},
    }
    for params in ({}, {"TOOLS": "5"}, {"TOOLS": "4, 5"}):
        out = template("d5x_filament.cfg", macro).render(
            params=params, printer=printer, length=10.0, speed=5.0
        )
        assert "M109" not in out and "T5" not in out
    printer["save_variables"]["variables"] = {"dx_parked_t0": 0}
    if macro == "DX_FILAMENT_OUT":
        out = template("d5x_filament.cfg", macro).render(
            params={"TOOLS": "0,5"}, printer=printer, length=10.0, speed=5.0
        )
        assert "T0" in out and "M109" in out and "T5" not in out


@pytest.mark.parametrize("tool,primes", [(5, False), (0, True)])
def test_resume_does_not_wipe_the_pen(tool, primes):
    printer = {
        "pause_resume": {"is_paused": True},
        "gcode_macro PAUSE": {"hot_c": 0.0, "x": 12.5, "y": -40.0},
        "d5x_kinematics": {"tool": tool},
    }
    out = template("d5x_macros.cfg", "RESUME").render(
        printer=printer, params={}
    )
    assert ("_PRIME_STATION FORCE=1" in out) == primes
    assert "BASE_RESUME" in out
    # the pen goes over the spot before it goes down, so it draws no slanted stroke
    assert ("G1 X12.5 Y-40.0" in out) == (tool == 5)
    if tool == 5:
        assert out.index("G1 X12.5 Y-40.0") < out.index("RESTORE_GCODE_STATE")
