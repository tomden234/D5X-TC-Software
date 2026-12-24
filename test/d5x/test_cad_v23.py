# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_cad_v23.cfg on top of printer_v15.cfg: every unlocked dock is reachable, T4/T5 stay locked."""

import ast
import configparser
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest
from d5x_testlib import make_geometry_v15

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


def test_v23_docks():
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [
            BASE / "printer_v15.cfg",
            BASE / "d5x_macros.cfg",
            BASE / "d5x_cad_v23.cfg",
        ],
        encoding="utf-8",
    )
    kin, tc = cfg["d5x_kinematics"], cfg["gcode_macro _TOOLCHANGE"]

    def floats(text):
        return [float(v) for v in text.strip("[] \n").split(",")]

    names = """towers_center tower_radius_extra carriage_joint_radius arm_length
        joint_plane_height effector_joints effector_cone_axes carriage_cone_axes
        arm_angle_max effector_cone_limit carriage_cone_limit carriage_z_min
        carriage_z_max""".split()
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
    assert floats(tc["variable_locked"]) == [4, 5]
    for t in (0, 1, 2, 3, 6, 7, 8, 9):
        for p in ((xs[t], y, z), (xs[t], ay, z)):
            bits = geo.check_pose(
                geo.pose7(*p, 0, 0, 0, 0), mod.CF_AMPLIFICATION
            )[0]
            assert not mod.violation_codes(bits), (t, p)
    bits = geo.check_pose(
        geo.pose7(xs[5], y, z, 0, 0, 0, 0), mod.CF_AMPLIFICATION
    )[0]
    assert "arm_angle" in mod.violation_codes(bits)  # the 68 deg stop stays
    assert (
        float(cfg["stepper_a"]["position_endstop"]) < params["carriage_z_max"]
    )


def test_v23_toolchange_macro():
    cfg = configparser.RawConfigParser(
        strict=False, inline_comment_prefixes=("#",)
    )
    cfg.read(
        [BASE / "d5x_macros.cfg", BASE / "d5x_cad_v23.cfg"], encoding="utf-8"
    )
    tc = cfg["gcode_macro _TOOLCHANGE"]
    variables = {
        k[9:]: ast.literal_eval(v.strip())
        for k, v in tc.items()
        if k.startswith("variable_")
    }
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    pos = SimpleNamespace(x=0.0, y=0.0, z=50.0)
    printer = {
        "d5x_kinematics": {"tool": 0, "tool_known": True},
        "save_variables": {"variables": {}},
        "print_stats": {"state": "printing"},
        "toolhead": {"position": pos},
        "gcode_move": {"gcode_position": pos},
    }

    def render(t):
        def fail(msg):
            raise ValueError(msg)

        return env.from_string(tc["gcode"]).render(
            printer=printer,
            params={"T": t},
            action_raise_error=fail,
            **variables,
        )

    out = render("9")
    assert (
        "G1 X-147.0 Y-271.0 F1200" in out and "G1 X147.0 Y-271.0 F1200" in out
    )
    for t in ("4", "5"):
        with pytest.raises(ValueError):
            render(t)
