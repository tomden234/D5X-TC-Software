"""Der Stift (Werkzeug 8) wird nie geheizt (Issue 66, C): Sperre in klippy/extras/d5x_kinematics.py und Makros."""

import ast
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
    _, heater = module(8)
    with pytest.raises(RuntimeError, match="Stift"):
        heater.set_temp(220.0)
    heater.set_temp(0.0)
    assert heater.targets == [0.0]


@pytest.mark.parametrize(
    "tool,docked,known", [(0, 0, True), (8, 1, True), (8, 0, False)]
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
        "d5x_kinematics": {"tool": 8},
        "gcode_macro DX_FILAMENT_OUT": {"length": 10.0, "speed": 5.0},
    }
    for params in ({}, {"TOOLS": "8"}, {"TOOLS": "8, 8"}):
        out = template("d5x_filament.cfg", macro).render(
            params=params, printer=printer, length=10.0, speed=5.0
        )
        assert "M109" not in out and "T8" not in out
    printer["save_variables"]["variables"] = {"dx_parked_t0": 0}
    if macro == "DX_FILAMENT_OUT":
        out = template("d5x_filament.cfg", macro).render(
            params={"TOOLS": "0,8"}, printer=printer, length=10.0, speed=5.0
        )
        assert "T0" in out and "M109" in out and "T8" not in out


@pytest.mark.parametrize("tool,primes", [(8, False), (0, True)])
def test_resume_does_not_wipe_the_pen(tool, primes):
    printer = {
        "pause_resume": {"is_paused": True},
        "gcode_macro PAUSE": {
            "hot_c": 0.0,
            "bed_c": 0.0,
            "x": 12.5,
            "y": -40.0,
        },
        "d5x_kinematics": {"tool": tool},
        "heater_bed": {"target": 0.0},
    }
    out = template("d5x_macros.cfg", "RESUME").render(
        printer=printer, params={}
    )
    assert ("_PRIME_STATION FORCE=1" in out) == primes
    assert "BASE_RESUME" in out
    # the pen goes over the spot before it goes down, so it draws no slanted stroke
    assert ("G1 X12.5 Y-40.0" in out) == (tool == 8)
    if tool == 8:
        assert out.index("G1 X12.5 Y-40.0") < out.index("RESTORE_GCODE_STATE")


class Gcmd:
    def __init__(self, s):
        self.s, self.messages = s, []

    def get_int(self, name, default=None, minval=None):
        return default  # no T in the line

    def get_float(self, name, default=None):
        return self.s

    def respond_info(self, text):
        self.messages.append(text)

    def get_commandline(self):
        return "M104 S%g" % self.s


def heat(cmd, tool, from_file, docked=0, s=215.0):
    """One heating command through the module's wrapper; returns the heater targets."""
    m, heater = module(tool, docked)
    sv = SimpleNamespace(allVariables={"dx_tool_docked": docked})
    sd = SimpleNamespace(is_cmd_from_sd=lambda: from_file)
    m.printer.lookup_object = lambda name, default=None: (
        sd if name == "virtual_sdcard" else sv
    )
    m.dry_run, m.chamber_heater_name = False, None
    m.wrapped = {cmd: lambda gcmd: m.pen_heater.set_temp(gcmd.s)}
    m._wrapped_heat(cmd, Gcmd(s))
    return heater.targets


def test_m104_of_a_print_file_is_skipped_while_the_pen_is_on_the_head():
    # the slicer writes M104 before PRINT_START; after a plot the pen is still on the head
    assert heat("M104", 8, from_file=True) == []


@pytest.mark.parametrize("cmd,from_file", [("M104", False), ("M109", True)])
def test_other_heating_of_the_pen_is_still_refused(cmd, from_file):
    with pytest.raises(RuntimeError, match="Stift"):
        heat(cmd, 8, from_file=from_file)


def test_m104_with_a_nozzle_or_off_is_passed_on():
    assert heat("M104", 0, from_file=True) == [215.0]
    assert heat("M104", 8, from_file=True, docked=1) == [215.0]
    assert heat("M104", 8, from_file=True, s=0.0) == [0.0]


@pytest.mark.parametrize(
    "file,macro,params",
    [
        ("d5x_macros.cfg", "_TOOLCHANGE", {"T": "0"}),  # PRINT_START: T0
        ("d5x_macros.cfg", "_TOOLCHANGE", {"T": "8", "PUT_ONLY": "1"}),
        ("d5x_pen.cfg", "DX_PEN_ABGABE", {}),
    ],
)
def test_putting_the_pen_away_heats_nothing(file, macro, params):
    cfg = configparser.RawConfigParser(strict=False)
    cfg.read(CFG / file, encoding="utf-8")
    variables = {
        k[9:]: ast.literal_eval(v.split("#")[0].strip())
        for k, v in cfg.items("gcode_macro " + macro)
        if k.startswith("variable_")
    }
    position = SimpleNamespace(x=0.0, y=0.0, z=50.0)
    printer = {
        "d5x_kinematics": {"tool": 8, "tool_known": True},
        "save_variables": {"variables": {}},
        "print_stats": {"state": "printing"},
        "toolhead": {"position": position},
        "gcode_move": {"gcode_position": position},
    }
    out = template(file, macro).render(
        printer=printer, params=params, **variables
    )
    assert out.strip()
    for word in ("M104", "M109", "SET_HEATER", "DX_FILAMENT", " E"):
        assert word not in out
