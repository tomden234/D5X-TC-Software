"""The speed switch of a tool change (_TOOLCHANGE lift_speed): faster means only faster. Same way, same order and the
same slow last millimetres into every dock at 50 (real printer, motors untested) and at 200 mm/s (simulation)."""

import ast
import configparser
import re
from collections import namedtuple
from pathlib import Path

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[2]
CFG = ROOT / "config/d5x"
Coord = namedtuple("Coord", "x y z e")
DOCKS = [0, 1, 2, 3, 5, 6, 7, 8, 9]  # T4 is the empty dock
NOZZLES = [t for t in DOCKS if t != 5]
MAX_Z_F = 200 * 60  # max_z_velocity of the machine configs
MAX_TRAVEL_F = 300 * 60


def cfg(path):
    c = configparser.RawConfigParser(strict=False)
    c.read(path, encoding="utf-8")
    return c


def macro(file, section, **override):
    c = cfg(CFG / file)
    sec = "gcode_macro " + section
    variables = {
        k[len("variable_") :]: ast.literal_eval(v.split("#")[0].strip())
        for k, v in c.items(sec)
        if k.startswith("variable_")
    }
    variables.update(override)
    env = jinja2.Environment("{%", "%}", "{", "}", extensions=["jinja2.ext.do"])
    text = "\n".join(
        line.split("#")[0] for line in c.get(sec, "gcode").splitlines()
    )
    return env.from_string(text), variables


def lines(text):
    return [line.strip() for line in text.splitlines() if line.strip()]


def fail(msg):
    raise ValueError(msg)


def change(cur, t, speed, tilt=False, state="printing"):
    tpl, variables = macro("d5x_macros.cfg", "_TOOLCHANGE", lift_speed=speed)
    printer = {
        "d5x_kinematics": {"tool": cur, "tool_known": True, "tilt_mode": tilt},
        "print_stats": {"state": state},
        "save_variables": {"variables": {"dx_tool_docked": 0}},
        "gcode_move": {"gcode_position": Coord(0.0, 0.0, 10.0, 0.0)},
        "toolhead": {"position": Coord(0.0, 0.0, 10.0, 0.0)},
    }
    return lines(
        tpl.render(
            params={"T": str(t)},
            printer=printer,
            action_raise_error=fail,
            **variables,
        )
    )


def test_one_switch_and_only_the_simulation_uses_200():
    assert macro("d5x_macros.cfg", "_TOOLCHANGE")[1]["lift_speed"] == 50
    sim = cfg(ROOT / "deploy/d5x/config/printer_sim.cfg")
    assert sim.getint("gcode_macro _TOOLCHANGE", "variable_lift_speed") == 200
    real = (ROOT / "deploy/d5x/config/printer_drucker.cfg").read_text("utf-8")
    assert "lift_speed" not in real
    for name in ("printer_v15.cfg", "printer.cfg"):
        text = (CFG / name).read_text("utf-8")
        assert (
            float(re.search(r"(?m)^max_z_velocity: (\d+)", text).group(1))
            == 200
        )


@pytest.mark.parametrize("cur", DOCKS)
def test_every_dock_same_way_at_both_speeds(cur):
    for t in DOCKS:
        if t == cur:
            continue
        slow, fast = change(cur, t, 50), change(cur, t, 200)
        # the only difference is the speed of the lift up to the dock height
        diff = [(a, b) for a, b in zip(slow, fast) if a != b]
        assert len(slow) == len(fast)
        assert diff == [
            (
                "D5X_PARK_BED Z=520.0 SPEED=50",
                "D5X_PARK_BED Z=520.0 SPEED=200",
            )
        ]
        for i, line in enumerate(fast):
            f = re.search(r"\bF([\d.]+)", line)
            if f:
                assert float(f.group(1)) <= MAX_TRAVEL_F
            # into a dock and out of it: the last 26 mm stay at 20 mm/s
            if line.startswith("G4 P"):
                assert fast[i - 1].endswith("F1200")
                assert any(x.endswith("F1200") for x in fast[i + 1 : i + 5])


def test_a_tilted_bed_is_levelled_at_park_speed():
    for speed in (50, 200):
        out = change(0, 1, speed, tilt=True)
        assert "D5X_PARK_BED Z=520.0" in out
        assert not any("SPEED=" in line for line in out)


def station(speed, head_z=520.0, kept=10.0, top=10.0, state="printing", **kw):
    tpl, variables = macro("d5x_station.cfg", "DX_PRIME_STATION")
    params = {"TOOL": "3", "MM3": "15", "TYPE": "PLA", "TEMP": "215"}
    params.update(kw)
    printer = {
        "save_variables": {
            "variables": {
                "d5x_prime_x": -198.5,
                "d5x_prime_y": -148.6,
                "d5x_wipe_start_x": -175.6,
                "d5x_wipe_end_x": -158.9,
            }
        },
        "d5x_kinematics": {"dry_run": False, "tool": 3, "print_top": top},
        "toolhead": {"position": Coord(-100.0, -156.5, head_z, 0.0)},
        "gcode_move": {"gcode_position": Coord(0.0, 0.0, head_z, 0.0)},
        "print_stats": {"state": state},
        "extruder": {"can_extrude": False},  # cold new nozzle right after T<n>
        "gcode_macro _TOOLCHANGE": {
            "print_z": kept,
            "dock_z": 520.0,
            "lift_speed": speed,
        },
    }
    return lines(
        tpl.render(
            params=params,
            printer=printer,
            action_raise_error=fail,
            **variables,
        )
    )


def moves(out):
    return [line for line in out if line.startswith("G1 ")]


def test_station_at_50_moves_as_before():
    out = station(50)
    z = [line for line in moves(out) if " Z" in line]
    assert "G1 Z80.0 F12000.0" not in out
    assert not any("F12000" in line for line in z)
    assert "G1 Z23.0 F6000" in out and "G1 Z80.0 F3000.0" in out


def test_station_at_200_only_the_part_above_the_clearance_is_faster():
    slow, fast = moves(station(50)), moves(station(200))
    extra = "G1 Z80.0 F12000.0"
    assert fast[fast.index(extra) + 1] == "G1 Z23.0 F6000"
    # without the extra line and ignoring the speed of the climb back, the way is the same
    rest = list(fast)
    rest.remove(
        extra
    )  # the first one is on the way down, the second the climb back
    assert [a.split(" F")[0] for a in rest] == [a.split(" F")[0] for a in slow]
    for line in fast:
        if " Z" in line:
            assert float(line.split("F")[1]) <= MAX_Z_F


def descent(out):
    """The faster way down at the station: (height) of the line in front of the last part, or None."""
    line = out[out.index("G1 Z23.0 F6000") - 1]
    m = re.match(r"G1 Z([\d.]+) F12000", line)
    return float(m.group(1)) if m else None


@pytest.mark.parametrize(
    "case,expected",
    [
        ({}, 80.0),  # running print, layer 10
        ({"top": 100.0}, 110.0),  # object by object: a finished part of 100 mm
        ({"state": "standby"}, None),  # change in idle
        ({"state": "paused"}, None),
        ({"state": "cancelled"}, None),
        ({"top": -1.0}, None),  # restart or power loss
        ({"kept": -1.0}, None),  # G28, cancel
    ],
)
def test_fast_descent_never_below_what_stands_on_the_bed(case, expected):
    out = station(200, **case)
    assert descent(out) == expected
    # after wiping the head leaves no lower than it came down to
    back = [x for x in moves(out) if x.startswith("G1 Z")][-1]
    assert float(back.split()[1][1:]) == (expected or 520.0)


def test_heats_on_the_way_and_purges_after_the_wait():
    out = station(50)
    first_move = next(i for i, x in enumerate(out) if x.startswith("G1 "))
    down = out.index("G1 Z23.0 F6000")
    heat, wait = out.index("M104 S215.0"), out.index("M109 S215.0")
    purge = next(
        i for i, x in enumerate(out) if x.startswith("_DX_STATION_PURGE")
    )
    assert heat < first_move < down < wait < purge
    assert not any(x.startswith("G1 E") for x in out)
    tpl, _ = macro("d5x_station.cfg", "_DX_STATION_PURGE")
    for can, expect in ((True, ["M83", "G1 E6.237 F300.0"]), (False, [])):
        text = tpl.render(
            params={"E": "6.237", "F": "300"},
            printer={"extruder": {"can_extrude": can}},
        )
        assert lines(text) == expect
