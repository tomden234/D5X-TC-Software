# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_cad_v24.cfg: 8 docks, the pen (tool 8) is put into a nozzle dock. The outer docks need the arm angle limit of 74 deg."""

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
    assert tc["variable_locked"] == "[]"
    assert params["arm_angle_max"] == 74

    def codes(g, m, p):
        bits = g.check_pose(g.pose7(*p, 0, 0, 0, 0), m.CF_AMPLIFICATION)[0]
        return m.violation_codes(bits)

    for t in range(1, 7):
        for p in ((xs[t], y, z), (xs[t], ay, z)):
            assert not codes(geo, mod, p), (t, p)
    # the two outer docks need more than 40 deg (under 45) at the carriage joints. The limit is a safety
    # limit: the real printer keeps 40, only the simulation config raises it to 45.
    for t in (0, 7):
        assert codes(geo, mod, (xs[t], y, z)) == ["joint_carriage"], t
    mod45, geo45 = make_geometry_v15(dict(params, carriage_cone_limit=45))
    for t in (0, 7):
        for p in ((xs[t], y, z), (xs[t], ay, z)):
            assert not codes(geo45, mod45, p), (t, p)
    mod68, geo68 = make_geometry_v15(dict(params, arm_angle_max=68))
    for t in (0, 1, 6, 7):  # with the old stop they stay out of reach
        bits = geo68.check_pose(
            geo68.pose7(xs[t], y, z, 0, 0, 0, 0), mod68.CF_AMPLIFICATION
        )[0]
        assert "arm_angle" in mod68.violation_codes(bits), t
    assert (
        float(cfg["stepper_a"]["position_endstop"]) < params["carriage_z_max"]
    )


def macro(name, saved, tool=2, state="standby", at_z=50.0, **params):
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [
            BASE / "d5x_macros.cfg",
            BASE / "d5x_pen.cfg",
            BASE / "d5x_cad_v24.cfg",
        ],
        encoding="utf-8",
    )

    def variables(section):
        return {
            k[9:]: ast.literal_eval(v.strip())
            for k, v in cfg[section].items()
            if k.startswith("variable_")
        }

    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    pos = SimpleNamespace(x=0.0, y=0.0, z=at_z)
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
    saved = {"d5x_pen_slot": 6}
    out = macro("_TOOLCHANGE", saved, T="8")
    assert "G1 X105.0 Y-271.0 F1200" in out
    for bad in ({}, {"d5x_pen_slot": -1}):
        with pytest.raises(ValueError):
            macro("_TOOLCHANGE", bad, T="8")  # no pen in a dock
    with pytest.raises(ValueError):
        macro("_TOOLCHANGE", saved, T="6")  # that nozzle is not in the machine


def test_v24_tools_change_again_after_the_pen_is_taken_out():
    # DX_PEN_ABGABE leaves tool=8 and docked=1; then the pen is removed by hand
    macro(
        "_TOOLCHANGE", {"d5x_pen_slot": -1, "dx_tool_docked": 1}, tool=8, T="7"
    )


def test_v24_pen_slot_is_set_and_cleared_only_by_hand():
    for slot in range(1, 8):
        out = macro("DX_PEN_SLOT", {}, tool=0, SLOT=str(slot), CONFIRM="1")
        assert "VARIABLE=d5x_pen_slot VALUE=%d" % slot in out
    for saved, tool, params in (
        ({}, 2, {"SLOT": "7"}),  # no CONFIRM
        ({}, 7, {"SLOT": "7", "CONFIRM": "1"}),  # T7 is on the head
        ({"d5x_pen_slot": 7}, 8, {"SLOT": "-1", "CONFIRM": "1"}),
        ({}, 2, {"SLOT": "0", "CONFIRM": "1"}),
        ({}, 2, {"SLOT": "8", "CONFIRM": "1"}),
    ):
        with pytest.raises(ValueError):
            macro("DX_PEN_SLOT", saved, tool=tool, **params)


def test_v24_pen_slot_may_change_at_the_start_of_a_plot_from_a_file():
    params = {"SLOT": "7", "CONFIRM": "1"}
    with pytest.raises(ValueError):  # by hand in the middle of a print
        macro("DX_PEN_SLOT", {}, state="printing", **params)
    out = macro("DX_PEN_SLOT", {}, state="printing", START="1", **params)
    assert "VARIABLE=d5x_pen_slot VALUE=7" in out
    with pytest.raises(
        ValueError
    ):  # T7 is on the head: the pen cannot be there
        macro("DX_PEN_SLOT", {}, tool=7, state="printing", START="1", **params)


@pytest.mark.parametrize(
    "saved,params,slot",
    [
        ({}, {}, 7),
        ({"d5x_pen_slot": 3}, {}, 3),
        ({"d5x_pen_slot": 3}, {"STIFT": "5"}, 5),
    ],
)
def test_v24_plot_start_names_the_dock_of_the_pen(saved, params, slot):
    cfg = configparser.RawConfigParser(strict=False)
    cfg.read(BASE / "d5x_pen.cfg", encoding="utf-8")
    text = cfg["gcode_macro DX_PLOT_START"]["gcode"]
    head = text.split("CLEAR_PAUSE")[0]
    env = jinja2.Environment("{%", "%}", "{", "}")
    printer = {
        "gcode_macro _TOOLCHANGE": {"pen_default": 7},
        "save_variables": {"variables": saved},
    }
    out = env.from_string(head).render(printer=printer, params=params)
    assert "DX_PEN_SLOT S=0 SLOT=%d CONFIRM=1 START=1" % slot in out


def test_v24_eight_pens_each_block_their_dock():
    saved = {"d5x_pen_s": 0, "d5x_pen_slot": 7, "d5x_pen_s3": 4}
    for dock in ("7", "4"):
        with pytest.raises(ValueError, match="Dock %s" % dock):
            macro("_TOOLCHANGE", saved, T=dock)
    macro("_TOOLCHANGE", saved, T="5")
    with pytest.raises(ValueError, match="Stift S3"):  # dock taken
        macro("DX_PEN_SLOT", saved, S="1", SLOT="4", CONFIRM="1")
    out = macro("DX_PEN_SLOT", saved, S="1", SLOT="5", CONFIRM="1")
    assert "VARIABLE=d5x_pen_s1 VALUE=5" in out
    assert "d5x_pen_slot" not in out  # the chosen pen stays S0


def test_v24_a_plot_start_may_move_a_dock_to_another_pen():
    saved = {"d5x_pen_s": 0, "d5x_pen_slot": 7, "d5x_pen_s1": 4}
    out = macro("DX_PEN_SLOT", saved, S="1", SLOT="7", CONFIRM="1", START="1")
    assert "VARIABLE=d5x_pen_slot VALUE=-1" in out  # S0 has left dock 7
    assert "VARIABLE=d5x_pen_s1 VALUE=7" in out
    with pytest.raises(ValueError, match="Stift S0"):  # S0 is on the head
        macro(
            "DX_PEN_SLOT",
            saved,
            tool=8,
            S="1",
            SLOT="7",
            CONFIRM="1",
            START="1",
        )


def test_v24_choosing_another_pen():
    saved = {"d5x_pen_s": 0, "d5x_pen_slot": 7, "d5x_pen_s3": 4}
    out = macro("_DX_PEN_WAEHLEN", saved, tool=8, S="3")
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    assert lines == [
        "_TOOLCHANGE T=8 PUT_ONLY=1",  # S0 goes home first
        "SAVE_VARIABLE VARIABLE=d5x_pen_s0 VALUE=7",
        "SAVE_VARIABLE VARIABLE=d5x_pen_s VALUE=3",
        "SAVE_VARIABLE VARIABLE=d5x_pen_slot VALUE=4",
    ]
    assert "_DX_PEN_WAEHLEN S=3" in macro("DX_STIFT", saved, S="3")
    with pytest.raises(ValueError, match="keinem Dock"):
        macro("DX_STIFT", saved, S="2")


def test_printer_and_simulation_raise_the_carriage_joint_limit():
    deploy = BASE.parents[1] / "deploy/d5x/config"
    sim = (deploy / "printer_sim.cfg").read_text(encoding="utf-8")
    sim = sim.replace(
        "d5x_cad_v25.cfg", "d5x_cad_v24.cfg"
    )  # the simulation is on v25 now
    assert sim.index("carriage_cone_limit: 45") > sim.index(
        "[include d5x_cad_v24.cfg]"
    )
    real = (deploy / "printer_drucker.cfg").read_text(encoding="utf-8")
    assert real.index("carriage_cone_limit: 45") > real.index(
        "[include d5x_cad_v25.cfg]"
    )
