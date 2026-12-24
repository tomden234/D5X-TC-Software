# SPDX-License-Identifier: GPL-3.0-or-later
"""Clogged nozzle (d5x_duese, Issue 147, 16): the measurement at the purge, and what d5x_ace makes of it."""

import configparser
import importlib
import re
from types import SimpleNamespace

import pytest
from d5x_testlib import ROOT
from test_ace import Command, CommandError, Config
from test_ace import Printer as AcePrinter

D = importlib.import_module("klippy.extras.d5x_duese")
CFG = ROOT / "config/d5x/d5x_duese.cfg"
REST = 1500.0  # reading of the head with a tool
FREE, CLOGGED = 260.0, 1900.0


class Head:
    """A toolhead whose purges need the given force each, one after the other, and a load cell that shows it."""

    command_error = CommandError

    def __init__(self, forces, saved=None, cell=True):
        self.forces, self.scripts, self.said = list(forces), [], []
        self.now, self.end, self.sent, self.pushes = 0.0, 0.0, 0.0, []
        self.events, self.clients = {}, []
        self.kin = SimpleNamespace(active_tool=3)
        self.objects = {
            "gcode": self,
            "toolhead": self,
            "d5x_kinematics": self.kin,
            "save_variables": SimpleNamespace(allVariables=saved or {}),
        }
        if cell:
            self.objects["load_cell_probe"] = SimpleNamespace(
                _load_cell=SimpleNamespace(add_client=self.clients.append)
            )
        cp = configparser.RawConfigParser(inline_comment_prefixes=("#",))
        cp.read(CFG, encoding="utf-8")
        self.duese = D.load_config(Config(self, dict(cp.items("d5x_duese"))))
        self.events["klippy:ready"]()

    # printer, reactor
    def get_reactor(self):
        return self

    def lookup_object(self, name, default=None):
        return self.objects.get(name, default)

    def register_event_handler(self, name, func):
        self.events[name] = func

    def register_command(self, name, func, desc=None):
        pass

    def is_shutdown(self):
        return False

    def monotonic(self):
        return self.now

    def pause(self, until):
        """Time goes on, the load cell sends what it saw."""
        self.now = until
        rows = []
        while self.sent < self.now - 0.05:
            self.sent += 0.004
            push = next(
                (g for a, b, g in self.pushes if a <= self.sent <= b), 0.0
            )
            rows.append((self.sent, REST - push, 0, 0))
        for client in self.clients:
            assert client({"data": rows}) if rows else True

    # toolhead
    def get_last_move_time(self):
        self.end = max(self.end, self.now)
        return self.end

    def dwell(self, seconds):
        self.end = self.get_last_move_time() + seconds

    def wait_moves(self):
        while self.now < self.end:
            self.pause(self.now + 0.05)

    # gcode
    def run_script_from_command(self, script):
        self.scripts.append(script)
        m = re.match(r"G1 E(\S+) F(\S+)", script)
        if m:
            start = self.get_last_move_time()
            self.end = start + float(m[1]) / float(m[2]) * 60.0
            self.pushes.append((start, self.end, self.forces.pop(0)))

    def purge(self, line="_DX_DUESE_SPUELEN E=4.365 F=300"):
        g = Command(line)
        g.respond_info = self.said.append
        self.duese.cmd_SPUELEN(g)
        return self.duese.result


def test_free_nozzle_is_purged_once():
    h = Head([FREE])
    result = h.purge()
    assert result["gramm"] == pytest.approx(FREE, abs=2)
    assert not result["verstopft"] and len(h.pushes) == 1
    assert not h.said and h.duese.take() is None


def test_rinsing_helps():
    h = Head([CLOGGED, FREE])
    assert not h.purge()["verstopft"]
    assert len(h.pushes) == 2 and "DX_STATION_COUNT ADD=1" in h.scripts
    assert "Freispülen 1 von 2" in h.said[0] and "ungemessen" in h.said[0]
    assert "wieder frei" in h.said[1]


def test_stays_clogged_after_two_rinses():
    h = Head([CLOGGED] * 5)
    result = h.purge()
    assert result["verstopft"] and result["gespuelt"] == 2
    assert len(h.pushes) == 3
    assert h.duese.take() == 3
    assert h.duese.take() is None  # told once


@pytest.mark.parametrize("force", [FREE, CLOGGED])
def test_long_purge_still_knows_its_zero(force):
    """60 mm3 at M220 S40: 12.5 s, longer than the samples are kept otherwise."""
    h = Head([force] * 3)
    result = h.purge("_DX_DUESE_SPUELEN E=24.946 F=120")
    assert result["gramm"] == pytest.approx(force, abs=2)
    assert result["verstopft"] == (force == CLOGGED)
    h.now += 60.0
    h.pause(h.now)
    assert h.duese.samples[-1][0] - h.duese.samples[0][0] < D.KEEP_S + 0.1


def test_limit_of_a_tool_is_kept():
    h = Head([600.0], saved={"d5x_duese_grenze_t3": 500.0})
    h.duese.tries = 0
    assert h.purge()["verstopft"]
    h = Head([600.0])
    assert not h.purge()["verstopft"]


@pytest.mark.parametrize("why", ["aus", "keine Waage", "kurz", "Stift"])
def test_without_a_check_it_only_purges(why):
    h = Head(
        [CLOGGED],
        saved={"d5x_duese_an": 0} if why == "aus" else None,
        cell=why != "keine Waage",
    )
    h.kin.active_tool = 5 if why == "Stift" else 3
    line = "_DX_DUESE_SPUELEN E=%s F=300" % (1.0 if why == "kurz" else 4.365)
    assert h.purge(line) is None
    assert len(h.pushes) == 1 and h.now == 0.0  # no waiting either


def test_load_cell_that_went_silent_is_no_clog():
    h = Head([CLOGGED])
    h.clients.clear()
    assert h.purge() is None and len(h.pushes) == 1


def test_limits_are_marked_as_not_measured():
    text = CFG.read_text(encoding="utf-8")
    assert re.search(r"^limit_measured: False", text, re.M)
    assert "UNGEMESSEN" in text and "Einfarbige Drucke" in text
    limits = Head([]).duese.limits
    assert limits[4] == limits[5] == 0.0  # empty and pen
    assert all(limits[t] > 0.0 for t in (0, 1, 2, 3, 6, 7, 8, 9))


def test_station_uses_it_only_when_it_is_there():
    text = (ROOT / "config/d5x/d5x_station.cfg").read_text(encoding="utf-8")
    macro = text.split("[gcode_macro _DX_STATION_PURGE]")[1].split("[gcode")[0]
    assert "'d5x_duese' in printer" in macro and "G1 E{params.E" in macro


# ------------------------------------------------------------------ d5x_ace
class Printer(AcePrinter):
    """The spare change purges too; `clogged` lists the heads whose purge does not get through."""

    def __init__(self, tmp_path, **options):
        self.clogged, self.stuck = set(), None
        super().__init__(tmp_path, **options)
        self.objects["d5x_duese"] = SimpleNamespace(take=self.take)

    def take(self):
        tool, self.stuck = self.stuck, None
        return tool

    def felt(self):
        tool = self.kin.active_tool
        self.stuck = tool if tool in self.clogged else None

    def note(self, g):
        super().note(g)
        if g.name == "DX_PRIME_STATION":
            self.felt()

    def swap(self, g):
        super().swap(g)
        self.felt()

    def resume(self, g):
        self.felt()  # RESUME wipes and purges first
        super().resume(g)


@pytest.fixture
def printer(tmp_path):
    p = Printer(tmp_path)
    p.start(1)
    return p


def change(p, tool):
    p.run("T%d" % tool)
    p.run("DX_PRIME_STATION TOOL=%d" % tool)


def test_spare_head_takes_over(printer):
    printer.same_filament(3, 6)
    printer.clogged = {3}
    change(printer, 3)
    assert printer.log[-1] == "change T6" and printer.kin.active_tool == 6
    assert printer.ace.alert["reason"] == "clog"
    assert "Düse verstopft" in printer.ace.alert["message"]
    assert not printer.ace.alert["pause"]
    printer.log.clear()
    change(printer, 1)
    change(printer, 3)  # the file still says T3
    assert "change T3" not in printer.log and printer.log.count("change T6")


def test_clogged_spare_head_is_not_used_either(printer):
    printer.same_filament(3, 6, 8)
    printer.clogged = {3, 6}
    change(printer, 3)
    assert printer.kin.active_tool == 8 and "PAUSE" not in printer.log
    assert printer.ace.get_status(0.0)["clogged"][3]


def test_no_spare_head_pauses_until_it_is_clean(printer):
    printer.clogged = {3}
    change(printer, 3)
    assert printer.log[-1] == "PAUSE"
    assert "Düse reinigen" in printer.ace.alert["message"]
    printer.run("RESUME")  # nobody has cleaned it
    assert printer.log[-2:] == ["RESUME", "PAUSE"]
    printer.clogged = set()
    printer.run("RESUME")
    assert printer.log[-1] == "RESUME" and printer.ace.alert is None
    assert not any(printer.ace.clogged)


def test_other_colour_is_no_spare_head(printer):
    printer.same_filament(3)
    printer.run("DX_HEAD_SET HEAD=6 MATERIAL=PLA COLOR=0000FF")
    printer.clogged = {3}
    change(printer, 3)
    assert printer.log[-1] == "PAUSE"


def test_filament_end_with_a_clogged_spare_head(printer):
    printer.same_filament(3, 6, 7)
    change(printer, 3)
    printer.wait()
    printer.clogged = {6}
    printer.empty(3)
    assert printer.kin.active_tool == 7 and "PAUSE" not in printer.log


def test_next_print_tries_the_nozzle_again(printer):
    printer.same_filament(3, 6)
    printer.clogged = {3}
    change(printer, 3)
    printer.start(3)
    assert not any(printer.ace.clogged)


def test_retry_without_force_keeps_the_clogged_verdict():
    """The first purge is clogged, the retry gets no samples: the nozzle must not count as free."""
    h = Head([CLOGGED, CLOGGED, CLOGGED])
    real = h.duese._mean
    calls = []

    def mean(start, end):
        calls.append((start, end))
        # 1 = rest, 2 = push of the first purge (clogged), 3 = push of the retry: no samples
        return None if len(calls) >= 3 else real(start, end)

    h.duese._mean = mean
    result = h.purge()
    assert "Freispülen 1 von 2" in h.said[0]
    assert len(h.pushes) == 2
    assert result is not None and result["verstopft"]
    assert "DX_STATION_COUNT ADD=1" in h.scripts
    assert h.duese.take() == 3
