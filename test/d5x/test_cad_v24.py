# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_cad_v24.cfg: 8 docks, the pen (T5) is put into a nozzle dock. With arm_angle_max 68 the outer docks stay out of reach."""

import ast
import configparser
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest
from d5x_testlib import make_geometry_v15

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def test_v24_docks():
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [
            BASE / "printer_v15.cfg",
            BASE / "d5x_macros.cfg",
            BASE / "d5x_cad_v24.cfg",
        ],
        encoding="utf-8",
    )
    kin, tc = cfg["d5x_kinematics"], cfg["gcode_macro _TOOLCHANGE"]

    def floats(text):
        return [float(v) for v in text.strip("[] \n").split(",")]

    names = """towers_center tower_radius_extra carriage_joint_radius arm_length
        joint_plane_height effector_joints effector_cone_axes carriage_cone_axes
        arm_angle_max effector_cone_limit carriage_cone_limit carriage_z_min
        carriage_z_max tower_angles joint_angles""".split()
    params = {}
    for n in names:
        v = floats(kin[n])
        params[n] = v[0] if len(v) == 1 else v
    mod, geo = make_geometry_v15(params)
    xs, y, z = (
        floats(tc["variable_dock_xs"]),
        float(tc["variable_dock_y"]),
        510.0,
    )
    ay = y + float(tc["variable_approach"])
    assert floats(tc["variable_locked"]) == [4]
    for t in (2, 3, 6, 7):
        for p in ((xs[t], y, z), (xs[t], ay, z)):
            bits = geo.check_pose(
                geo.pose7(*p, 0, 0, 0, 0), mod.CF_AMPLIFICATION
            )[0]
            assert not mod.violation_codes(bits), (t, p)
    for t in (0, 1, 8, 9):  # needs 74 deg, not approved: the 68 deg stop stays
        bits = geo.check_pose(
            geo.pose7(xs[t], y, z, 0, 0, 0, 0), mod.CF_AMPLIFICATION
        )[0]
        assert "arm_angle" in mod.violation_codes(bits), t
    assert (
        float(cfg["stepper_a"]["position_endstop"]) < params["carriage_z_max"]
    )


def macro(name, saved, tool=2, state="standby", **params):
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [BASE / "d5x_macros.cfg", BASE / "d5x_pen.cfg", BASE / "d5x_cad_v24.cfg"],
        encoding="utf-8",
    )

    def variables(section):
        return {
            k[9:]: ast.literal_eval(v.strip())
            for k, v in cfg[section].items()
            if k.startswith("variable_")
        }

    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    pos = SimpleNamespace(x=0.0, y=0.0, z=50.0)
    tc = variables("gcode_macro _TOOLCHANGE")
    printer = {
        "d5x_kinematics": {"tool": tool, "tool_known": True},
        "save_variables": {"variables": saved},
        "print_stats": {"state": state},
        "toolhead": {"position": pos},
        "gcode_move": {"gcode_position": pos},
        "gcode_macro _TOOLCHANGE": tc,
    }

    def fail(msg):
        raise ValueError(msg)

    return env.from_string(cfg["gcode_macro " + name]["gcode"]).render(
        printer=printer, params=params, action_raise_error=fail, **tc
    )


def test_v24_pen_uses_the_dock_of_a_nozzle():
    saved = {"d5x_pen_slot": 7}
    out = macro("_TOOLCHANGE", saved, T="5")
    assert "G1 X63.0 Y-271.0 F1200" in out
    for bad in ({}, {"d5x_pen_slot": -1}):
        with pytest.raises(ValueError):
            macro("_TOOLCHANGE", bad, T="5")  # no pen in a dock
    with pytest.raises(ValueError):
        macro("_TOOLCHANGE", saved, T="7")  # that nozzle is not in the machine


def test_v24_pen_slot_is_set_and_cleared_only_by_hand():
    out = macro("DX_PEN_SLOT", {}, SLOT="9", CONFIRM="1")
    assert "VARIABLE=d5x_pen_slot VALUE=9" in out
    for saved, tool, params in (
        ({}, 2, {"SLOT": "9"}),  # no CONFIRM
        ({}, 9, {"SLOT": "9", "CONFIRM": "1"}),  # T9 is on the head
        ({"d5x_pen_slot": 9}, 5, {"SLOT": "-1", "CONFIRM": "1"}),
        ({}, 2, {"SLOT": "0", "CONFIRM": "1"}),
        ({}, 2, {"SLOT": "5", "CONFIRM": "1"}),
    ):
        with pytest.raises(ValueError):
            macro("DX_PEN_SLOT", saved, tool=tool, **params)
