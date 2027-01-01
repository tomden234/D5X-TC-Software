"""Offline template check of the paper height for the pen T5 (choice 18.12., question 2 B): before every plot the
nozzle touches the paper at 3 points of the drawing area; the mean becomes the pen's Z 0, bad paper stops the plot."""

import ast
import configparser
import re
from collections import namedtuple
from pathlib import Path

import d5x_testlib
import jinja2
import pytest

Coord = namedtuple("Coord", "x y z e")
BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def macros():
    cfg = configparser.RawConfigParser()
    cfg.read([str(BASE / "d5x_pen.cfg")], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    out = {}
    for sec in cfg.sections():
        if not sec.startswith("gcode_macro ") or not cfg.has_option(
            sec, "gcode"
        ):
            continue
        var = {
            k[9:]: ast.literal_eval(v.split("#")[0].strip())
            for k, v in cfg.items(sec)
            if k.startswith("variable_")
        }
        gcode = "\n".join(
            l.split("#")[0] for l in cfg.get(sec, "gcode").splitlines()
        )  # Klipper drops "#..."
        out[sec[12:]] = (env.from_string(gcode), var)
    return out


def fail(msg):
    raise ValueError(msg)


def lines(text):
    return [l.strip() for l in text.splitlines() if l.strip()]


def test_three_touches_inside_the_drawing_area():
    tpl, var = macros()["DX_PAPIER_MESSEN"]
    out = lines(
        tpl.render(
            params={"PRINT_MIN": "-50,-40", "PRINT_MAX": "50,40"},
            printer={},
            action_raise_error=fail,
            **var,
        )
    )
    assert out.count("PROBE SAMPLES=1") == 3
    pts = [
        tuple(map(float, re.findall(r"[XY](-?[\d.]+)", l)))
        for l in out
        if l.startswith("G1 X")
    ]
    assert len(pts) == 3 and all(-50 < x < 50 and -40 < y < 40 for x, y in pts)
    assert len(set(pts)) == 3  # three different places
    assert out.index("_DX_PROBE_READY") < out.index(
        "PROBE SAMPLES=1"
    )  # nozzle tool in the head before touching
    small = lines(
        tpl.render(
            params={"PRINT_MIN": "0,0", "PRINT_MAX": "8,8"},
            printer={},
            action_raise_error=fail,
            **var,
        )
    )
    assert (
        small.count("PROBE SAMPLES=1") == 3
    )  # tiny drawing: points around its middle
    empty = lines(
        tpl.render(
            params={"PRINT_MIN": "", "PRINT_MAX": ""},
            printer={},
            action_raise_error=fail,
            **var,
        )
    )
    assert (
        empty.count("PROBE SAMPLES=1") == 3
    )  # no area given: around the bed centre


def evaluate(z, origin=2.0):
    tpl, _ = macros()["_DX_PAPIER_AUSWERTEN"]
    _, var = macros()["DX_PAPIER_MESSEN"]
    m = dict(var, z0=z[0], z1=z[1], z2=z[2])
    printer = {
        "gcode_macro DX_PAPIER_MESSEN": m,
        "gcode_move": {"homing_origin": Coord(0, 0, origin, 0)},
    }
    return lines(
        tpl.render(params={}, printer=printer, action_raise_error=fail)
    )


def test_mean_becomes_the_paper_height():
    out = evaluate([2.10, 2.12, 2.08])
    assert (
        "SET_GCODE_VARIABLE MACRO=_D5X_PEN_VARS VARIABLE=paper_offset VALUE=0.100"
        in out
    )


def test_bad_paper_stops_the_plot():
    with pytest.raises(ValueError, match="nicht flach"):
        evaluate([2.1, 3.4, 2.1])  # 1.3 mm difference
    with pytest.raises(ValueError, match="unplausibel"):
        evaluate([6.0, 6.1, 6.0])  # 4 mm "paper"


def test_plot_start_measures_only_with_a_probe():
    tpl, _ = macros()["DX_PLOT_START"]
    printer = {
        "configfile": {"settings": {"bed_mesh": {}}},
        "toolhead": {"homed_axes": "xyz"},
        "save_variables": {"variables": {}},
        "gcode_macro _TOOLCHANGE": {"pen_default": -1},
        "d5x_kinematics": {"tool": 8},
        "gcode_macro _D5X_PEN_VARS": {"plot_accel": 1500, "paper_offset": 0.0},
    }
    with_probe = tpl.render(
        params={"PRINT_MIN": "-10,-10", "PRINT_MAX": "10,10"},
        printer=dict(printer, probe={}),
        action_raise_error=fail,
    )
    assert "DX_PAPIER_MESSEN PRINT_MIN=-10,-10 PRINT_MAX=10,10" in with_probe
    assert "DX_PAPIER_MESSEN" not in tpl.render(
        params={}, printer=printer, action_raise_error=fail
    )
    assert "DX_PAPIER_MESSEN" not in tpl.render(
        params={"QUICK": "1"},
        printer=dict(printer, probe={}),
        action_raise_error=fail,
    )


def test_touch_by_hand_takes_the_tip_into_account():
    # the tip stands below the nozzle plane: touching at Z 1.6 means the paper is at 0.1
    tpl, _ = macros()["PEN_TOUCH"]
    _, var = macros()["_D5X_PEN_VARS"]
    printer = {
        "gcode_move": {"gcode_position": Coord(0, 0, 1.6, 0)},
        "gcode_macro _D5X_PEN_VARS": var,
        "d5x_kinematics": {"tool": 8},
        "save_variables": {"variables": {}},
    }
    out = lines(tpl.render(params={}, printer=printer))
    assert "VARIABLE=paper_offset VALUE=0.100" in out[0]
    out = lines(tpl.render(params={"SPITZE": "2"}, printer=printer))
    assert "VARIABLE=paper_offset VALUE=-0.400" in out[0]


def test_plot_start_fetches_the_pen_after_the_calibrations():
    # a macro is rendered as a whole before it runs: with the pen still on the head from the last drawing, a check inside
    # DX_PLOT_START would skip the pen although the calibrations switch to T0 first
    tpl, _ = macros()["DX_PLOT_START"]
    printer = {
        "configfile": {"settings": {"bed_mesh": {}}},
        "toolhead": {"homed_axes": "xyz"},
        "save_variables": {"variables": {}},
        "gcode_macro _TOOLCHANGE": {"pen_default": -1},
        "d5x_kinematics": {"tool": 8},
        "probe": {},
        "gcode_macro _D5X_PEN_VARS": {"plot_accel": 1500, "paper_offset": 0.0},
    }
    out = lines(tpl.render(params={}, printer=printer, action_raise_error=fail))
    assert out.index("_DX_PEN_HOLEN") > max(
        i for i, l in enumerate(out) if l.startswith("DX_PAPIER_MESSEN")
    )
    assert out.index("_DX_PEN_HOLEN") < out.index("PEN_UP")
    fetch, _ = macros()["_DX_PEN_HOLEN"]
    assert "DX_PEN_HOLEN" in lines(
        fetch.render(
            params={}, printer=dict(printer, d5x_kinematics={"tool": 0})
        )
    )
    assert "DX_PEN_HOLEN" not in lines(fetch.render(params={}, printer=printer))


@pytest.mark.parametrize("tool,docked", [(0, 0), (8, 1)])
def test_touch_by_hand_only_with_the_pen_on_the_head(tool, docked):
    # with a nozzle the paper would be stored 1.5 mm too low and the pen would then be pressed into the bed
    tpl, _ = macros()["PEN_TOUCH"]
    printer = {
        "d5x_kinematics": {"tool": tool},
        "save_variables": {"variables": {"dx_tool_docked": docked}},
        "gcode_move": {"gcode_position": Coord(0, 0, 0.1, 0)},
        "gcode_macro _D5X_PEN_VARS": macros()["_D5X_PEN_VARS"][1],
    }
    with pytest.raises(ValueError, match="nicht am Kopf"):
        tpl.render(params={}, printer=printer, action_raise_error=fail)


@pytest.mark.parametrize(
    "lo,hi",
    [
        ("-195,-195", "195,195"),  # a circle of R195
        ("-172,-157", "132,165"),  # extras spread round the bed
        ("60,60", "150,150"),
    ],
)
def test_probe_points_stay_inside_the_build_volume(lo, hi):
    tpl, var = macros()["DX_PAPIER_MESSEN"]
    out = lines(
        tpl.render(
            params={"PRINT_MIN": lo, "PRINT_MAX": hi},
            printer={},
            action_raise_error=fail,
            **var,
        )
    )
    pts = [
        tuple(map(float, re.findall(r"[XY](-?[\d.]+)", l)))
        for l in out
        if l.startswith("G1 X")
    ]
    mod, geometry = d5x_testlib.make_geometry_v15()
    assert len(set(pts)) == 3
    for x, y in pts:
        assert (x * x + y * y) ** 0.5 <= var["radius_max"] + 0.01
        bits, _ = geometry.check_pose([x, y, 10.0, 0, 0, 0, 0])
        assert not bits, (x, y, mod.violation_codes(bits))
