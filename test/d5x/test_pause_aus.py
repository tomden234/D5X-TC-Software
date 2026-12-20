"""Offline template check of PAUSE (choice 18.12., question 3 A): park up then back, nozzle to standby 150 C, the bed
stays warm and nothing is switched off later; exclude_object in every printer file."""
import ast
import configparser
from pathlib import Path

import jinja2

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def run(name, printer):
    c = configparser.RawConfigParser()
    c.read([str(BASE / "d5x_macros.cfg")], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    var = {k[9:]: ast.literal_eval(v.split("#")[0].strip()) for k, v in c.items(name) if k.startswith("variable_")}
    tpl = env.from_string("\n".join(l.split("#")[0] for l in c.get(name, "gcode").splitlines()))
    return [l.strip() for l in tpl.render(params={}, printer=printer, **var).splitlines() if l.strip()]


def test_pause_parks_nozzle_standby_bed_stays():
    out = run("gcode_macro PAUSE", {"pause_resume": {"is_paused": False}, "extruder": {"target": 215.0}})
    assert out.index("_PARK_HEAD") < out.index("M104 S150.0")
    assert not any(l.startswith(("M140", "UPDATE_DELAYED_GCODE", "TURN_OFF_HEATERS")) for l in out)


def test_exclude_object_everywhere():
    for f in ("printer.cfg", "printer_v15.cfg", "printer_delta_fest.cfg"):
        assert "\n[exclude_object]" in (BASE / f).read_text(encoding="utf-8"), f
