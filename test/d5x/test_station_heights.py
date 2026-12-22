"""Offline template check of DX_PRIME_STATION (D5X_PRIME_STATION of the slicer): after a tool change the head
must not go back up to the dock height (z 520) after wiping; the clearance follows the print height."""

import ast
import configparser
import re
from collections import namedtuple
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest

from klippy.extras import d5x_kinematics as mod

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


def render(head_z, gcode_z, service=0, kept=None, top=0.0, state="printing"):
    tpl, variables = macro()

    def fail(msg):
        raise ValueError(msg)

    printer = {
        "save_variables": {"variables": {}},
        "d5x_kinematics": {"dry_run": True, "tool": 3, "print_top": top},
        "toolhead": {"position": Coord(-100.0, -156.5, head_z, 0.0)},
        "gcode_move": {"gcode_position": Coord(12.0, 30.0, gcode_z, 0.0)},
        "print_stats": {"state": state if not service else "standby"},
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


def after_change(**kw):
    return z_moves(render(head_z=520.0, gcode_z=520.0, **kw))[-1]


def test_object_by_object_stays_above_the_finished_parts():
    # part of 100 mm stands on the bed, the next object starts at 0.2
    assert after_change(kept=0.2, top=100.0) == 110.0
    # the same without a tool change just before (head low)
    zs = z_moves(render(head_z=0.2, gcode_z=0.2, top=100.0))
    assert zs[0] == 110.0 and zs[-1] == 110.0


@pytest.mark.parametrize(
    "state", ["standby", "paused", "complete", "cancelled", "error"]
)
def test_no_way_down_outside_a_running_print(state):
    assert after_change(kept=1.2, top=1.2, state=state) == 520.0


def test_no_way_down_without_known_top_or_kept_height():
    assert (
        after_change(kept=1.2, top=-1.0) == 520.0
    )  # restart, power loss: PRINT_START did not run
    assert (
        after_change(kept=-1.0, top=1.2) == 520.0
    )  # G28, CANCEL_PRINT, PRINT_START cleared it


@pytest.mark.parametrize(
    "file,macro",
    [
        ("d5x_macros.cfg", "PRINT_START"),
        ("d5x_macros.cfg", "PRINT_END"),
        ("d5x_macros.cfg", "CANCEL_PRINT"),
        ("d5x_bremse.cfg", "G28"),
    ],
)
def test_kept_height_is_cleared(file, macro):
    text = (
        Path(__file__).resolve().parents[2] / "config/d5x" / file
    ).read_text(encoding="utf-8")
    body = text.split("[gcode_macro %s]" % macro)[1].split("\n[")[0]
    assert (
        "SET_GCODE_VARIABLE MACRO=_TOOLCHANGE VARIABLE=print_z VALUE=-1" in body
    )


def test_module_keeps_the_highest_printed_z():
    sent = []
    m = mod.D5XKinematicsModule.__new__(mod.D5XKinematicsModule)
    m.print_top, m.dry_run, m.tilt_enabled = -1.0, False, False
    m.kin = SimpleNamespace(axis_index=None)
    pos = [0.0, 0.0, 0.0, 0.0]

    def move(new, speed):
        sent.append(list(new))
        pos[:] = new

    m.next_transform = SimpleNamespace(
        get_position=lambda: list(pos), move=move
    )
    m.move([0.0, 0.0, 5.0, 1.0], 10.0)
    assert m.print_top == -1.0  # unknown until PRINT_START
    m.cmd_D5X_PRINT_TOP(
        SimpleNamespace(get_int=lambda *a: 1, respond_info=lambda *a: None)
    )
    for z, e in (
        (0.2, 2.0),
        (100.0, 3.0),
        (110.0, 3.0),
        (0.2, 4.0),
        (300.0, 3.5),
    ):
        m.move([1.0, 0.0, z, e], 10.0)
    assert m.print_top == 100.0  # travel and retract moves do not count
