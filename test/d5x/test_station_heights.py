"""Offline template check of DX_PRIME_STATION (D5X_PRIME_STATION of the slicer): after a tool change the head
must not go back up to the dock height (z 520) after wiping; the clearance follows the print height."""

import ast
import configparser
import re
from collections import namedtuple
from pathlib import Path

import jinja2

Coord = namedtuple("Coord", "x y z e")


def macro():
    cfg = configparser.RawConfigParser()
    base = Path(__file__).resolve().parents[2] / "config/d5x"
    cfg.read([str(base / "d5x_station.cfg")], encoding="utf-8")
    sec = "gcode_macro DX_PRIME_STATION"
    variables = {}
    for k, v in cfg.items(sec):
        if k.startswith("variable_"):
            variables[k[len("variable_") :]] = ast.literal_eval(
                v.split("#")[0].strip()
            )
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    gcode = "\n".join(
        l.split("#")[0] for l in cfg.get(sec, "gcode").splitlines()
    )  # Klipper drops "#..." per line
    return env.from_string(gcode), variables


def render(head_z, gcode_z, service=0, kept=None):
    tpl, variables = macro()

    def fail(msg):
        raise ValueError(msg)

    printer = {
        "save_variables": {"variables": {}},
        "d5x_kinematics": {"dry_run": True, "tool": 3},
        "toolhead": {"position": Coord(-100.0, -156.5, head_z, 0.0)},
        "gcode_move": {"gcode_position": Coord(12.0, 30.0, gcode_z, 0.0)},
        "print_stats": {"state": "printing" if not service else "standby"},
        "extruder": {"can_extrude": True},
    }
    if kept is not None:  # what _TOOLCHANGE keeps of the print height
        printer["gcode_macro _TOOLCHANGE"] = {"print_z": kept, "dock_z": 520.0}
    text = tpl.render(
        params={
            "TOOL": "3",
            "MM3": "0" if service else "10.5",
            "TYPE": "PLA",
            "SERVICE": str(service),
        },
        printer=printer,
        action_raise_error=fail,
        **variables,
    )
    return [
        l.split("#")[0].strip()
        for l in text.splitlines()
        if l.strip() and not l.strip().startswith("#")
    ]


def z_moves(lines):
    return [
        float(m.group(1))
        for l in lines
        for m in [re.match(r"G1 .*Z(-?[\d.]+)", l)]
        if m
    ]


def test_after_tool_change_no_climb_back_to_the_docks():
    lines = render(
        head_z=520.0, gcode_z=1.2
    )  # just came from the dock row, printing layer z 1.2
    zs = z_moves(lines)
    assert 520.0 not in zs  # never up to the dock height again
    assert zs[-1] == 80.0  # leaves the station at the approach height
    first_xy = next(i for i, l in enumerate(lines) if l.startswith("G1 X"))
    assert not any(
        l.startswith("G1 Z") for l in lines[:first_xy]
    )  # no move down before leaving the dock line


def test_tall_part_clearance_and_normal_start():
    zs = z_moves(
        render(head_z=150.0, gcode_z=150.0)
    )  # tall print: 10 mm above the current layer
    assert zs[0] == 160.0 and zs[-1] == 160.0
    zs = z_moves(
        render(head_z=0.3, gcode_z=0.3)
    )  # print start: up to the approach height first
    assert zs[0] == 80.0 and zs[-1] == 80.0


def test_real_klipper_reports_dock_height_after_the_change():
    # RESTORE_GCODE_STATE MOVE=0 leaves the G-code position at the dock height, too
    zs = z_moves(render(head_z=520.0, gcode_z=520.0, kept=1.2))
    assert 520.0 not in zs and zs[-1] == 80.0
    zs = z_moves(render(head_z=520.0, gcode_z=520.0, kept=150.0))
    assert zs[-1] == 160.0
    # away from the docks a kept height is old and not used
    zs = z_moves(render(head_z=200.0, gcode_z=200.0, kept=1.2))
    assert zs[0] == 210.0 and zs[-1] == 210.0
