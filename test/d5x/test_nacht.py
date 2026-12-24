"""Quiet night mode (Issue 147, point 20): clock, hand, finish times. The real run: messung_nacht_2312."""

import asyncio
import importlib.util
import json
import subprocess
import sys
import zoneinfo
from datetime import datetime
from pathlib import Path

import jinja2
import moonraker_nachbau
import pytest

ROOT = Path(__file__).resolve().parents[2]
PARTS = ROOT / "moonraker/components"
ZONE = zoneinfo.ZoneInfo("Europe/Berlin")


def load(name):
    spec = importlib.util.spec_from_file_location(name, PARTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


nm, rz = load("d5x_nacht"), load("d5x_restzeit")
NIGHT = nm.Night("22:00", "06:00", ZONE)


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=ZONE).timestamp()


@pytest.mark.parametrize(
    "t, dark, change",
    [
        ("2026-12-23T21:59:59", False, "2026-12-23T22:00:00"),
        ("2026-12-23T22:00:00", True, "2026-12-24T06:00:00"),
        ("2026-12-24T05:59:59", True, "2026-12-24T06:00:00"),
        ("2026-12-24T06:00:00", False, "2026-12-24T22:00:00"),
        # summer time begins and ends in the night: 7 and 9 hours, the wall clock counts
        ("2027-03-27T23:00:00", True, "2027-03-28T06:00:00"),
        ("2027-10-30T23:00:00", True, "2027-10-31T06:00:00"),
    ],
)
def test_clock(t, dark, change):
    assert NIGHT.at(at(t)) == (dark, at(change))


def test_window_inside_one_day():
    n = nm.Night("13:00", "15:00", ZONE)
    assert n.at(at("2026-12-23T14:00:00")) == (True, at("2026-12-23T15:00:00"))
    assert n.at(at("2026-12-23T16:00:00")) == (False, at("2026-12-24T13:00:00"))


def test_finish_time_by_hand():
    h = 3600.0
    # 4 h of work from 20:00: 2 h until 22:00, the rest at half speed until 2:00
    t = nm.walk([(4 * h, 8 * h)], at("2026-12-23T20:00:00"), NIGHT)
    assert t == pytest.approx(at("2026-12-24T02:00:00"))
    # 10 h: 2 h, then 4 h of work in 8 h of night, then 4 h in the morning
    t = nm.walk([(1 * h, 2 * h)] * 10, at("2026-12-23T20:00:00"), NIGHT)
    assert t == pytest.approx(at("2026-12-24T10:00:00"))
    # waits do not get longer
    t = nm.walk([(1 * h, 1 * h)], at("2026-12-23T23:00:00"), NIGHT)
    assert t == pytest.approx(at("2026-12-24T00:00:00"))


class Printer:
    """Speed of the printer as Klipper has it, with the conditional command."""

    def __init__(self):
        self.f, self.t, self.sp = 1.0, 0.0, nm.Speed()
        self.sp.begin("a.gcode", 1.0)

    def second(self, quiet, by_hand=None):
        self.t += 1.0
        if by_hand is not None:
            self.f = by_hand
        self.sp.seen(self.f, self.t)
        change = self.sp.next(self.f, quiet)
        if change:
            self.sp.sending = change
            if nm.same(self.f, change[0]):
                self.f = change[1]
            self.sp.seen(self.f, self.t)
            self.sp.sent(self.t, self.f)

    def run(self, quiet, n=5):
        for _ in range(n):
            self.second(quiet)
        return round(self.f * 100)


def test_both_ways():
    p = Printer()
    assert [p.run(q) for q in (False, True, False, True)] == [100, 50, 100, 50]


@pytest.mark.parametrize("night", [False, True])
@pytest.mark.parametrize("value", [0.8, 1.24, 1.66])
def test_speed_by_hand_is_never_touched(night, value):
    p = Printer()
    p.run(night)
    p.second(night, by_hand=value)
    for q in (night, not night, night):
        assert p.run(q, 30) == round(value * 100)
    assert p.sp.hand


def test_back_to_full_speed_at_night_stays():
    p = Printer()
    p.run(True)
    p.second(True, by_hand=1.0)
    assert p.run(True, 30) == 100


def test_speed_by_hand_while_the_command_waits():
    """print start runs for minutes: the command waits, somebody chooses 124 % meanwhile"""
    p = Printer()
    p.sp.sending = p.sp.next(1.0, True)
    p.sp.seen(1.24, 1.0)
    p.f, p.t = 1.24, 100.0
    p.sp.sent(p.t, p.f)
    assert p.run(True, 10) == 124 and p.run(False, 10) == 124


def test_pause_brings_back_the_old_speed():
    p = Printer()
    p.run(True)  # 50 %, pause in the night, resume in the morning
    p.sp.sort_out(0.5)
    assert p.run(False) == 100
    # pause in the evening, resume in the night
    p.sp.sort_out(1.0)
    assert p.run(True) == 50 and not p.sp.hand


def test_restart_of_moonraker_keeps_what_is_known():
    p = Printer()
    p.run(True)
    p.sp = nm.Speed(json.loads(json.dumps(p.sp.stored())))
    p.sp.begin("a.gcode", p.f)
    assert p.run(False) == 100
    p.second(False, by_hand=0.5)  # 50 % by hand in the day
    p.sp = nm.Speed(json.loads(json.dumps(p.sp.stored())))
    p.sp.begin("a.gcode", p.f)
    assert p.run(True) == 50 and p.run(False) == 50


def test_choice_belongs_to_one_print():
    s = nm.Speed()
    s.begin("a.gcode", 1.0, False)
    s.sort_out(1.0)
    assert s.choice is False
    s.begin("b.gcode", 1.0)
    assert s.choice is None


def test_command_only_changes_the_expected_speed():
    text = (ROOT / "config/d5x/d5x_nacht.cfg").read_text().split("gcode:\n")[1]
    macro = jinja2.Environment(
        "{%", "%}", "{", "}", extensions=["jinja2.ext.do"]
    ).from_string(text)

    def run(speed, paused=False):
        printer = {
            "gcode_move": {"speed_factor": speed},
            "pause_resume": {"is_paused": paused},
        }
        return macro.render(
            printer=printer, params={"VON": "100", "NACH": "50"}
        ).split()

    assert run(1.0000000000000002) == ["M220", "S50.0"]
    assert run(1.24) == [] and run(1.0, paused=True) == []


def test_two_plans_of_one_file(tmp_path):
    f = tmp_path / "a.gcode"
    f.write_text(
        "PRINT_START BED=60 CHAMBER=0 EXTRUDER=220 TOOL=0\nM83\nM204 S8000\n"
        + "".join(f"G1 X{100 * (k % 2)} Y{k} E5 F6000\n" for k in range(600))
        + "T7\nG1 X0 Y0 F30000\nG1 E.8 F1800\n"
        + "".join(f"G1 X{k % 2} Y0 E.1 F18000\n" for k in range(600))
        + "PRINT_END\n"
    )
    out = subprocess.run(
        [sys.executable, str(PARTS / "d5x_nacht.py"), str(f), "{}"],
        capture_output=True,
        check=True,
    ).stdout
    day, night, line = json.loads(out)
    assert line == "PRINT_START BED=60 CHAMBER=0"
    day, night = rz.Estimator(day), rz.Estimator(night)
    segs = nm.segments(day, night, 1.0, (42.0, 0.0), 30.0, 600.0)
    long, short = [s for s in segs if s[0] > 1.0][1], segs[-3]
    assert long[1] / long[0] == pytest.approx(2.0, rel=0.03)
    assert short[1] / short[0] < 1.5  # never reaches its speed anyway
    assert (42.0, pytest.approx(75.6)) in segs
    assert (600.0, 600.0) in segs and (30.0, 30.0) in segs
    full = sum(s[0] for s in segs)
    assert full == pytest.approx(600 + 42 + 30 + day.plan[-1], rel=0.001)
    # from the middle on: without start, change and first half
    rest = nm.segments(
        day, night, 1.0, (42.0, 0.0), 30.0, 0.0, day.blocks[1][1]
    )
    assert sum(s[0] for s in rest) < 0.7 * day.plan[-1]


class Klipper(moonraker_nachbau.Server):
    """Speed and pause as Klipper has them, and the macro DX_TEMPO_WENN"""

    factor, paused = 1.0, False

    async def run_gcode(self, text):
        await asyncio.sleep(0)
        old, new = (float(w.split("=")[1]) / 100 for w in text.split()[1:])
        if nm.same(self.factor, old) and not self.paused:
            self.factor = new

    async def query_objects(self, objects):
        return {"gcode_move": {"speed_factor": self.factor}}


class Night:
    """The component with a clock that is set by hand"""

    def __init__(self):
        self.k = Klipper()
        base = moonraker_nachbau.load("d5x_nacht").D5XNacht
        self.n = type("D5XNacht", (base,), {"night": self})(self.k)
        self.dark, self.t = False, 0.0

    def at(self, now):
        return self.dark, now + 3600.0

    def tell(self, state=None, file="a.gcode"):
        ps = {} if state is None else {"print_stats": {"state": state, "filename": file}}  # fmt: skip
        self.n._status({**ps, "gcode_move": {"speed_factor": self.k.factor}}, 0)

    async def run(self, seconds=15):
        for _ in range(seconds):
            self.t += 1.0
            self.n._tick(self.t + 1e9)
            for _ in range(5):
                await asyncio.sleep(0)
            self.tell()
        return round(self.k.factor * 100)


def test_reset_after_the_print_is_repeated():
    """Klipper still counts as paused when the print ends: the reset does nothing at first. The next print must not
    begin with 50 % and count these as set by hand."""

    async def go():
        n = Night()
        n.dark = True
        n.tell("printing")
        assert await n.run() == 50
        n.k.paused = True
        n.tell("cancelled")
        assert await n.run(3) == 50
        n.k.paused = False
        assert await n.run() == 100
        n.dark = False
        n.tell("printing", "b.gcode")
        assert await n.run() == 100 and not n.n.speed.hand

    asyncio.run(go())


def test_next_print_begins_before_the_reset():
    async def go():
        n = Night()
        n.dark = True
        n.tell("printing")
        await n.run()
        n.k.paused = True
        n.tell("complete")
        await n.run(3)
        n.k.paused, n.dark = False, False
        n.tell("printing", "b.gcode")
        assert not n.n.speed.hand
        assert await n.run() == 100

    asyncio.run(go())


def test_command_that_meets_a_pause():
    """the night ends, the command waits behind a macro, and then somebody pauses"""

    async def go():
        n = Night()
        n.dark = True
        n.tell("printing")
        assert await n.run() == 50
        n.dark, n.k.paused = False, True
        assert await n.run(2) == 50
        n.tell("paused")
        await n.run(3)
        n.k.paused = False
        n.tell("printing")
        assert await n.run() == 100 and not n.n.speed.hand

    asyncio.run(go())


def test_answer_counts_for_the_same_file_again():
    s = nm.Speed()
    s.begin("a.gcode", 1.0, True)
    s.begin("a.gcode", 1.0, False)
    assert s.choice is False
    s.begin("a.gcode", 1.0)  # Moonraker came back
    assert s.choice is False
