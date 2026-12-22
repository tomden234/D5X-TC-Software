# DTC: Python layer of the I3 module (extras/d5x_kinematics.py) with fakes
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Tests the command parser, the F conversion (TCP speed relative to the
bed), the tilt-off/park sequence, tilt mode and dry run of the move transform
without a running Klipper (fake toolhead, real C geometry). On Windows the
POSIX-only modules imported by klippy are replaced by empty stubs."""

import math
import sys
import types

import pytest

pytest.importorskip("jinja2")
pytest.importorskip("greenlet")

if sys.platform.startswith("win"):
    for _name in ("fcntl", "termios", "pty", "tty", "grp", "resource", "pwd"):
        sys.modules.setdefault(_name, types.ModuleType(_name))
try:
    import serial  # noqa: F401  (pyserial, only used when talking to a MCU)
except ImportError:
    sys.modules["serial"] = types.ModuleType("serial")

from d5x_testlib import ROOT, make_geometry  # noqa: E402

sys.path.insert(0, str(ROOT))
d5x_mod = pytest.importorskip("klippy.extras.d5x_kinematics")
d5x_kin = pytest.importorskip("klippy.kinematics.d5x")


class FakeToolhead:
    def __init__(self):
        self.pos = [0.0, 0.0, 100.0, 0.0, 0.0, 0.0, 0.0, 0.0]
        self.moves = []
        self.set_positions = []

    def get_position(self):
        return list(self.pos)

    def move(self, newpos, speed):
        self.moves.append((list(newpos), speed))
        self.pos = list(newpos)

    def set_position(self, newpos, homing_axes=""):
        self.set_positions.append(list(newpos))
        self.pos = list(newpos)

    def wait_moves(self):
        pass


class FakeGcodeMove:
    def reset_last_position(self):
        pass


class FakePrinter:
    def __init__(self):
        self.objs = {"gcode_move": FakeGcodeMove()}

    def lookup_object(self, name, default=None):
        return self.objs.get(name, default)


def make_module():
    mod, geo = make_geometry()
    kin = types.SimpleNamespace(geo=geo, axis_index=4)
    for name in (
        "pose_from_position",
        "position_angles",
        "_angle_deltas",
        "calc_sync_move_d",
    ):
        setattr(
            kin,
            name,
            types.MethodType(getattr(d5x_kin.D5XKinematics, name), kin),
        )
    m = d5x_mod.D5XKinematicsModule.__new__(d5x_mod.D5XKinematicsModule)
    m.kin = kin
    m.toolhead = FakeToolhead()
    m.next_transform = m.toolhead
    m.printer = FakePrinter()
    m.tilt_enabled = True
    m.dry_run = False
    return m


def test_parse_d5x_line():
    P = d5x_mod.D5XKinematicsModule.parse_d5x_line
    assert P("D5X_TILT ON") == ("D5X_TILT", {}, ["ON"])
    assert P("d5x_tilt off ; comment") == ("D5X_TILT", {}, ["OFF"])
    name, params, words = P("D5X_POSE_CHECK X10 Y-4.2 Z31.5 A12 B-3.5 P18 Q40")
    assert name == "D5X_POSE_CHECK" and params["Y"] == "-4.2"
    assert params["Q"] == "40" and not words
    assert P("D5X_DRY_RUN=1") == ("D5X_DRY_RUN", {"VALUE": "1"}, [])
    assert P("N12 D5X_PARK_BED Z=520 SPEED=40") == (
        "D5X_PARK_BED",
        {"Z": "520", "SPEED": "40"},
        [],
    )


def test_world_speed_bed_static_and_tilting():
    m = make_module()
    cur = [0.0, 0.0, 50.0, 0.0, 10.0, 0.0, 0.0, 0.0, 0.0][:8]
    new = [10.0, 0.0, 50.0, 0.0, 10.0, 0.0, 0.0, 0.0][:8]
    assert m._world_speed(cur, new, 20.0) == 20.0  # bed angles unchanged
    # TCP fixed in the world, bed tilts: duration = L_rel / F
    cur = [0.0, 100.0, 50.0, 0.0, 0.0, 0.0, 0.0, 0.0]
    new = [0.0, 100.0, 50.0, 0.0, 5.0, 0.0, 0.0, 0.0]
    v = m._world_speed(cur, new, 10.0)
    geo = m.kin.geo
    b0 = geo.bed_world_to_bed(0.0, 0.0, cur[:3])
    b1 = geo.bed_world_to_bed(5.0, 0.0, new[:3])
    l_rel = math.dist(b0, b1)
    assert l_rel > 1.0
    virt = m.kin.calc_sync_move_d(cur, new)  # 5 deg
    assert abs(virt - 5.0) < 1e-9
    assert abs(v - virt / (l_rel / 10.0)) < 1e-9
    # TCP moves and bed tilts: world speed scaled with L_world / L_rel
    new2 = [10.0, 100.0, 50.0, 0.0, 5.0, 0.0, 0.0, 0.0]
    v2 = m._world_speed(cur, new2, 10.0)
    b2 = geo.bed_world_to_bed(5.0, 0.0, new2[:3])
    assert abs(v2 - 10.0 * 10.0 / math.dist(b0, b2)) < 1e-9


def test_tilt_off_sequence():
    m = make_module()
    th = m.toolhead
    th.pos = [10.0, 0.0, 30.0, 0.0, 12.0, -3.0, 15.0, 40.0]
    m._go_flat(520.0, 50.0)
    zs = [mv[0][2] for mv in th.moves]
    # 1) lift inside the build volume, 2) angles to 0, 3) final height
    assert zs == [450.0, 450.0, 520.0]
    assert th.moves[0][0][4:] == [12.0, -3.0, 15.0, 40.0]
    assert th.moves[1][0][4:] == [0.0, 0.0, 0.0, 0.0]
    assert th.moves[1][0][:2] == [10.0, 0.0]


def test_park_when_flat_needs_no_angle_move():
    m = make_module()
    th = m.toolhead
    th.pos = [10.0, 0.0, 30.0, 0.0, 0.0, 0.0, 0.0, 77.0]
    flags = []
    set_position = th.set_position

    def recording_set_position(newpos, homing_axes=""):
        flags.append(m.kin.keep_step_grid)
        set_position(newpos, homing_axes)

    th.set_position = recording_set_position
    m._go_flat(100.0, 50.0)
    assert th.set_positions[-1][4:] == [0.0, 0.0, 0.0, 0.0]
    assert [mv[0][2] for mv in th.moves] == [100.0]
    # bookkeeping only: the kinematics keeps the step grid during the call
    assert flags == [True] and m.kin.keep_step_grid is False


class FakeStepper:
    """Joint value = first trapq axis (test only)."""

    def __init__(self, commanded, step_dist=0.02):
        self.commanded, self.step_dist = commanded, step_dist
        self.anchored = False

    def calc_position_from_axes(self, arr):
        return arr[0]

    def get_commanded_position(self):
        return self.commanded

    def get_step_dist(self):
        return self.step_dist

    def set_position_axes(self, arr):
        self.anchored = True
        self.commanded = arr[0]


def test_bookkeeping_set_position_keeps_step_grid():
    steppers = []
    kin = types.SimpleNamespace(
        keep_step_grid=True,
        head_homed=False,
        toolhead=types.SimpleNamespace(get_position=lambda: [0.0] * 8),
        get_steppers=lambda: steppers,
        calc_trapq_position=lambda pos: [10.0] + list(pos[1:7]),
    )
    set_position = types.MethodType(d5x_kin.D5XKinematics.set_position, kin)
    # within half a step of the grid: kept; farther away: re-anchored
    steppers[:] = [FakeStepper(10.0099), FakeStepper(10.0101)]
    set_position([10.0, 0.0, 0.0], "")
    assert [s.anchored for s in steppers] == [False, True]
    assert steppers[0].commanded == 10.0099
    # homing and all other callers (flag not set) always re-anchor
    steppers[:] = [FakeStepper(10.005)]
    set_position([10.0, 0.0, 0.0], "xyz")
    assert steppers[0].anchored and kin.head_homed
    kin.keep_step_grid = False
    steppers[:] = [FakeStepper(10.005)]
    set_position([10.0, 0.0, 0.0], "")
    assert steppers[0].anchored


def test_move_transform_tilt_off_and_dry_run():
    m = make_module()
    th = m.toolhead
    th.pos = [0.0, 0.0, 50.0, 1.0, 0.0, 0.0, 0.0, 0.0]
    m.tilt_enabled = False
    newpos = [5.0, 0.0, 50.0, 2.0, 10.0, 5.0, 20.0, 30.0]
    m.move(newpos, 30.0)
    assert th.moves[-1][0] == [5.0, 0.0, 50.0, 2.0, 0.0, 0.0, 0.0, 0.0]
    assert newpos[4:] == [0.0, 0.0, 0.0, 0.0]  # G-code state follows
    m.tilt_enabled = True
    m.dry_run = True
    m.move([6.0, 0.0, 50.0, 3.0, 0.0, 0.0, 0.0, 0.0], 30.0)
    assert th.moves[-1][0][3] == 2.0  # no extrusion in dry run


class MoveError(Exception):
    pass


def fixed_kin(bed_fixed, head_tilt_enabled):
    kin = types.SimpleNamespace(
        axis_index=4,
        head_homed=True,
        bed_homed=True,
        homing=False,
        home_pos=[0.0, 0.0, 400.0],
        bed_fixed=bed_fixed,
        head_tilt_enabled=head_tilt_enabled,
    )
    for name in ("pose_from_position", "position_angles", "_angle_deltas"):
        setattr(
            kin,
            name,
            types.MethodType(getattr(d5x_kin.D5XKinematics, name), kin),
        )
    return types.MethodType(d5x_kin.D5XKinematics.check_move, kin)


def fake_move(end):
    return types.SimpleNamespace(
        start_pos=[0.0, 0.0, 50.0, 0.0, 0.0, 0.0, 0.0, 0.0],
        end_pos=end,
        axes_d=[e for e in end[:4]],
        move_d=1.0,
        move_error=lambda msg: MoveError(msg),
    )


@pytest.mark.parametrize(
    "end, bed_fixed, head_on, word",
    [
        ([0.0, 0.0, 50.0, 0.0, 5.0, 0.0, 0.0, 0.0], True, True, "bed is fixed"),
        (
            [0.0, 0.0, 50.0, 0.0, 0.0, -1.0, 0.0, 0.0],
            True,
            True,
            "bed is fixed",
        ),
        (
            [0.0, 0.0, 50.0, 0.0, 0.0, 0.0, 10.0, 0.0],
            True,
            False,
            "head tilt is off",
        ),
        (
            [0.0, 0.0, 50.0, 0.0, 0.0, 0.0, 0.0, 90.0],
            False,
            False,
            "head tilt is off",
        ),
    ],
)
def test_fixed_bed_and_level_head_reject_angles(end, bed_fixed, head_on, word):
    """2026-12-03 (Tom): bed_kinematics fixed keeps A/B at 0,
    head_tilt_enabled False keeps P/Q at 0 (I1 1.2)."""
    check_move = fixed_kin(bed_fixed, head_on)
    with pytest.raises(MoveError, match=word):
        check_move(fake_move(end))


def test_tilt_on_refused_when_nothing_can_tilt():
    m = make_module()
    m.kin.bed_fixed, m.kin.head_tilt_enabled = True, False
    m.tilt_enabled = False

    class Cmd:
        def get(self, name, default=None):
            return "ON" if name == "MODE" else default

        def error(self, msg):
            return MoveError(msg)

        def respond_info(self, msg):
            pass

    with pytest.raises(MoveError, match="bed fixed and head tilt off"):
        m.cmd_D5X_TILT(Cmd())
    assert not m.tilt_enabled
