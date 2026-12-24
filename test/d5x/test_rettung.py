"""Rettungs-Knopf: Rest-Datei zum Ankleben, Schicht-Marken und die Makros. Offline, ohne Klipper. Die Abläufe in der
Klipper-Simulation stehen in messung_rettung_2312/."""

import importlib
import pathlib
import re
import sys
import types

import jinja2
import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "klippy"))
REST = importlib.import_module("extras.d5x_rest")

GCODE = """; start
EXCLUDE_OBJECT_DEFINE NAME=A
SET_PRINT_STATS_INFO TOTAL_LAYER=4
PRINT_START BED=60 EXTRUDER=215 TOOL=1
G90
M83
;LAYER_CHANGE
;Z:0.2
;HEIGHT:0.2
SET_PRINT_STATS_INFO CURRENT_LAYER=1
G1 Z0.2 F600
G1 X10 Y10 E1
;LAYER_CHANGE
;Z:0.4
;HEIGHT:0.2
SET_PRINT_STATS_INFO CURRENT_LAYER=2
G1 Z0.4
G1 X20 Y10 E1
;LAYER_CHANGE
;Z:0.6
;HEIGHT:0.2
SET_PRINT_STATS_INFO CURRENT_LAYER=3
G1 E-.8 F1800
G1 Z0.9 F6000 ; Z hop, z=1
G1 X30 Y12 F9000
G1 Z.6
G1 X40 Y12 E1
T3
G91
G1 Z2
G90
;LAYER_CHANGE
;Z:0.8
;HEIGHT:0.2
SET_PRINT_STATS_INFO CURRENT_LAYER=4
G1 Z0.8
G1 X50 Y12 E1
PRINT_END
"""


def mark(layer=3, **kw):
    off = GCODE.index("CURRENT_LAYER=%d\n" % layer) + len("CURRENT_LAYER=3\n")
    out = {
        "off": off,
        "zmax": 0.2 * (layer - 1),
        "tool": 1,
        "temps": {"extruder": 215.0, "heater_bed": 60.0},
        "fan": 0.5,
        "r": 0.8,
        "pos": [20.0, 10.0, 0.4, 2.0],
        "m": {
            "lay": [layer, 4],
            "base": [0.0, 0.0, 0.0, 0.0],
            "abs": True,
            "abse": False,
            "sf": 1.0 / 60.0,
            "ef": 1.0,
            "vel": [800.0, 12000.0, 5.0],
            "pa": [0.04, 0.04],
        },
    }
    out.update(kw)
    return out


def rest(tmp_path, **kw):
    src = tmp_path / "a.gcode"
    src.write_bytes(GCODE.encode())
    dst = tmp_path / "b.gcode"
    info = REST.write_rest(str(src), str(dst), mark(**kw), ["A"])
    return info, dst.read_text().splitlines()


def test_rest_starts_at_the_chosen_layer(tmp_path):
    info, lines = rest(tmp_path)
    assert info == {"schicht": 3, "schichten": 4, "tiefer": 0.4}
    text = "\n".join(lines)
    # the start block stays, nothing of layers 1 and 2
    assert "PRINT_START BED=60" in text
    assert "G1 X10 Y10 E1" not in text and "G1 X20 Y10 E1" not in text
    assert "SET_PRINT_STATS_INFO TOTAL_LAYER=2" in text
    assert "EXCLUDE_OBJECT NAME=A" in text
    assert lines.index("T1") < lines.index("G1 X30 Y12 F9000")


def test_rest_lies_on_the_bed(tmp_path):
    _, lines = rest(tmp_path)
    body = lines[lines.index("G1 E-.8 F1800") :]
    # layer 3 (0.6) is now the first one (0.2), the hop keeps its height above
    assert "G1 Z0.500 F6000 ; Z hop, z=1" in body
    assert "G1 Z0.200" in body and "G1 Z0.400" in body
    # relative moves are not moved down
    assert body[body.index("G91") + 1] == "G1 Z2"
    # never below the first layer
    zs = [
        float(m.group(1))
        for line in body
        if line != "G1 Z2" and (m := re.match(r"G1 Z([\d.]+)", line))
    ]
    assert min(zs) >= 0.2


def test_rest_goes_sideways_before_it_goes_down(tmp_path):
    _, lines = rest(tmp_path)
    xy = lines.index("G1 X30.000 Y12.000 F12000")
    assert lines[xy + 1] == "G1 Z5.200 F1200"
    assert lines.index("G1 E-0.8000 F1800") > xy


def test_rest_first_layer_slow_then_normal(tmp_path):
    _, lines = rest(tmp_path)
    slow, normal = lines.index("M220 S50.0"), lines.index("M220 S100.0")
    second = lines.index("SET_PRINT_STATS_INFO CURRENT_LAYER=2")
    assert slow < lines.index("G1 X40 Y12 E1") < normal < second


@pytest.mark.parametrize("bad", [1, None])
def test_rest_needs_something_below(tmp_path, bad):
    src = tmp_path / "a.gcode"
    src.write_bytes(GCODE.encode())
    m = mark(layer=2)
    m["m"]["lay"] = [bad, 4]
    with pytest.raises(ValueError):
        REST.write_rest(str(src), str(tmp_path / "b.gcode"), m)


def macro(name, file="d5x_resume.cfg"):
    text = (ROOT / "config/d5x" / file).read_text(encoding="utf-8")
    body = text.split("[%s]" % name, 1)[1].split("gcode:\n", 1)[1]
    return jinja2.Environment("{%", "%}", "{", "}").from_string(
        body.split("\n[", 1)[0]
    )


def error_gcode(bed, known=True):
    printer = {"heater_bed": {"target": bed}}
    if known:
        printer["gcode_macro DX_BETT_WARMHALTEN"] = {}
    return macro("gcode_macro _PRINT_ERROR", "d5x_macros.cfg").render(
        printer=printer
    )


def test_bed_stays_warm_after_a_print_error():
    out = error_gcode(60.0)
    # heaters off first, then only the bed again
    assert out.index("TURN_OFF_HEATERS") < out.index(
        "DX_BETT_WARMHALTEN BED=60.0"
    )
    assert "DX_BETT_WARMHALTEN" not in error_gcode(0.0)
    assert "DX_BETT_WARMHALTEN" not in error_gcode(60.0, known=False)


@pytest.mark.parametrize(
    "state, target, off",
    [
        ("error", 60.0, True),
        ("standby", 60.0, True),
        ("printing", 60.0, False),
        ("paused", 60.0, False),
        ("error", 75.0, False),  # the person has set another one meanwhile
    ],
)
def test_bed_goes_off_after_the_time(state, target, off):
    printer = {
        "gcode_macro DX_BETT_WARMHALTEN": {"bett": 60.0},
        "print_stats": {"state": state},
        "heater_bed": {"target": target},
    }
    out = macro("delayed_gcode _DX_BETT_AUS").render(printer=printer)
    assert ("M140 S0" in out) is off


@pytest.mark.parametrize(
    "found, known, asked",
    [(None, False, True), (3, False, True), (3, True, False)],
)
def test_empty_head_is_known_afterwards(found, known, asked):
    """Head answered as empty (WERKZEUG=-1) while the kinematics do not know the tool: after an aborted tool change
    and DX_RETTEN there was no restart, the saved place still names the old tool. Else the next change refuses."""
    ran = []
    resume = object.__new__(
        importlib.import_module("extras.d5x_resume").D5XResume
    )
    resume.found = {"tool": found}
    resume.tools = types.SimpleNamespace(tool_known=known)
    resume.cmd_DX_RESUME_TOOL(
        types.SimpleNamespace(get_int=lambda *a, **k: -1, run_script=ran.append)
    )
    assert ("D5X_SET_TOOL T=0" in ran) is asked
    assert ran[-1] == "SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
