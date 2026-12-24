"""Offline template check of PAUSE (choice 18.12., question 3 A): park up then back, nozzle to standby 150 C, the bed
stays warm. Tom 20.12.: after 10 minutes of pause the nozzle is switched off (the bed still stays warm).
exclude_object in every printer file."""

import ast
import configparser
from pathlib import Path

import jinja2
import pytest

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def run(name, printer, cfg="d5x_macros.cfg"):
    c = configparser.RawConfigParser()
    c.read([str(BASE / cfg)], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    var = {
        k[9:]: ast.literal_eval(v.split("#")[0].strip())
        for k, v in c.items(name)
        if k.startswith("variable_")
    }
    tpl = env.from_string(
        "\n".join(l.split("#")[0] for l in c.get(name, "gcode").splitlines())
    )
    return [
        l.strip()
        for l in tpl.render(params={}, printer=printer, **var).splitlines()
        if l.strip()
    ]


def test_pause_parks_nozzle_standby_bed_stays():
    out = run(
        "gcode_macro PAUSE",
        {
            "pause_resume": {"is_paused": False},
            "extruder": {"target": 215.0},
            "heater_bed": {"target": 60.0},
            "gcode_move": {"gcode_position": {"x": 10.0, "y": 20.0}},
        },
    )
    assert "SET_GCODE_VARIABLE MACRO=PAUSE VARIABLE=x VALUE=10.0" in out
    assert out.index("_PARK_HEAD") < out.index("M104 S150.0")
    assert not any(l.startswith(("M140", "TURN_OFF_HEATERS")) for l in out)
    assert "UPDATE_DELAYED_GCODE ID=_PAUSE_NOZZLE_OFF DURATION=600" in out


def test_nozzle_off_after_ten_minutes_only_while_paused():
    off = run(
        "delayed_gcode _PAUSE_NOZZLE_OFF", {"pause_resume": {"is_paused": True}}
    )
    assert "M104 S0" in off and not any(l.startswith("M140") for l in off)
    assert (
        run(
            "delayed_gcode _PAUSE_NOZZLE_OFF",
            {"pause_resume": {"is_paused": False}},
        )
        == []
    )


def test_resume_and_stop_clear_the_timer():
    resume = run(
        "gcode_macro RESUME",
        {
            "pause_resume": {"is_paused": True},
            "gcode_macro PAUSE": {"hot_c": 215.0, "bed_c": 60.0},
            "heater_bed": {"target": 0.0},
        },
    )
    assert resume.index("M190 S60.0") < resume.index("M109 S215.0")
    assert (
        resume[0] == "UPDATE_DELAYED_GCODE ID=_PAUSE_NOZZLE_OFF DURATION=0"
        and "M109 S215.0" in resume
    )
    stop = run(
        "gcode_macro CANCEL_PRINT", {"pause_resume": {"is_paused": True}}
    )
    assert "UPDATE_DELAYED_GCODE ID=_PAUSE_NOZZLE_OFF DURATION=0" in stop


@pytest.mark.parametrize(
    "cfg", ["printer.cfg", "printer_v15.cfg", "printer_delta_fest.cfg"]
)
def test_idle_timeout_keeps_the_bed_warm_in_a_pause(cfg):
    paused = run("idle_timeout", {"pause_resume": {"is_paused": True}}, cfg)
    assert paused == ["M104 S0"]
    idle = run("idle_timeout", {"pause_resume": {"is_paused": False}}, cfg)
    assert idle == ["TURN_OFF_HEATERS"]


def test_bed_goes_off_after_30_minutes_of_pause():
    macros = (BASE / "d5x_macros.cfg").read_text(encoding="utf-8")
    assert "variable_bed_off_after_s: 1800" in macros
    off = run(
        "delayed_gcode _PAUSE_BED_OFF", {"pause_resume": {"is_paused": True}}
    )
    assert off[0] == "M140 S0"
    assert not run(
        "delayed_gcode _PAUSE_BED_OFF", {"pause_resume": {"is_paused": False}}
    )


def test_exclude_object_everywhere():
    for f in ("printer.cfg", "printer_v15.cfg", "printer_delta_fest.cfg"):
        assert "\n[exclude_object]" in (BASE / f).read_text(encoding="utf-8"), f
