"""Offline template check of the tower brakes (d5x_bremse.cfg): release before homing, close before the drivers go
off, brakes fall in on a Klipper shutdown, and a lost 24 V supply saves the print state and stops."""

import ast
import configparser
from collections import namedtuple
from pathlib import Path

import jinja2
import pytest

Coord = namedtuple("Coord", "x y z e")
BASE = Path(__file__).resolve().parents[2] / "config/d5x"


TOWERS = ("stepper_a", "stepper_b", "stepper_c")
MOTORS = {"stepper_enable": {"steppers": dict.fromkeys(TOWERS, False)}}


def refuse(msg):
    raise RuntimeError(msg)


def cfg():
    c = configparser.RawConfigParser()
    c.read([str(BASE / "d5x_bremse.cfg")], encoding="utf-8")
    return c


def render(name, params=None, printer=None):
    c = cfg()
    sec = "gcode_macro " + name
    var = {
        k[9:]: ast.literal_eval(v.split("#")[0].strip())
        for k, v in c.items(sec)
        if k.startswith("variable_")
    }
    gcode = "\n".join(l.split("#")[0] for l in c.get(sec, "gcode").splitlines())
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    text = env.from_string(gcode).render(
        params=params or {},
        rawparams=" ".join(f"{k}={v}" for k, v in (params or {}).items()),
        printer=printer or {},
        action_raise_error=refuse,
        **var,
    )
    return [l.strip() for l in text.splitlines() if l.strip()]


def test_brakes_fall_in_without_power_and_on_shutdown():
    c = cfg()
    assert c.get("output_pin dx_bremse", "value").split("#")[0].strip() == "0"
    assert (
        c.get("output_pin dx_bremse", "shutdown_value").split("#")[0].strip()
        == "0"
    )


def test_release_before_homing_and_close_before_motors_off():
    assert render("G28") == ["_DX_BREMSE AUF=1", "G9028"]
    assert render("M84") == ["_DX_BREMSE AUF=0", "M9084"]
    assert render("M18") == ["M84"]
    # motors hold first, else the head sags when the brakes open
    assert render("_DX_BREMSE", {"AUF": "1"}, MOTORS) == [
        "SET_STEPPER_ENABLE STEPPER=stepper_a ENABLE=1",
        "SET_STEPPER_ENABLE STEPPER=stepper_b ENABLE=1",
        "SET_STEPPER_ENABLE STEPPER=stepper_c ENABLE=1",
        "G4 P200",
        "SET_PIN PIN=dx_bremse VALUE=1",
        "G4 P150",
    ]
    assert render("_DX_BREMSE", {"AUF": "0"}) == [
        "M400",
        "SET_PIN PIN=dx_bremse VALUE=0",
        "G4 P150",
    ]


def test_brakes_stay_closed_when_a_motor_is_missing():
    """SET_STEPPER_ENABLE only prints a note for an unknown name."""
    two = {"stepper_enable": {"steppers": {"stepper_a": 0, "stepper_b": 0}}}
    with pytest.raises(RuntimeError, match="stepper_c"):
        render("_DX_BREMSE", {"AUF": "1"}, two)


def test_power_loss_saves_state_and_stops():
    printer = {
        "print_stats": {"state": "printing", "filename": "teil 1.gcode"},
        "virtual_sdcard": {"file_position": 12345},
        "gcode_move": {"gcode_position": Coord(0, 0, 12.4, 0)},
        "d5x_kinematics": {"tool": 6},
    }
    out = render("_DX_STROMAUSFALL", printer=printer)
    assert out[-1] == "M112" and "TURN_OFF_HEATERS" in out
    assert (
        "SAVE_VARIABLE VARIABLE=dx_ausfall_datei VALUE='\"teil 1.gcode\"'"
        in out
    )
    assert "SAVE_VARIABLE VARIABLE=dx_ausfall_position VALUE=12345" in out
    assert "SAVE_VARIABLE VARIABLE=dx_ausfall_z VALUE=12.400" in out
    idle = render(
        "_DX_STROMAUSFALL",
        printer=dict(printer, print_stats={"state": "standby", "filename": ""}),
    )
    assert (
        not any(l.startswith("SAVE_VARIABLE") for l in idle)
        and idle[-1] == "M112"
    )


def test_printer_v15_includes_the_brakes():
    assert "[include d5x_bremse.cfg]" in (BASE / "printer_v15.cfg").read_text(
        encoding="utf-8"
    )


def test_red_button_stops_like_a_power_loss():
    """The brakes must not open again on their own after the green button."""
    c = cfg()
    assert c.get("gcode_button dx_notaus", "release_gcode").strip() == (
        '_DX_STROMAUSFALL GRUND="Roter Knopf gedrueckt"'
    )
    # normally open contact to 0 V: the pin only reads 0 while the knob is in
    assert c.get("gcode_button dx_notaus", "pin").split()[0] == "^DX_NOTAUS_PIN"
    out = render(
        "_DX_STROMAUSFALL",
        {"GRUND": "Roter Knopf gedrueckt"},
        {"print_stats": {"state": "standby"}},
    )
    assert out[-1] == "M112"
    assert any("Roter Knopf gedrueckt" in line for line in out)
