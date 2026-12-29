# SPDX-License-Identifier: GPL-3.0-or-later
"""Impact watch (d5x_anstoss), without the simulator: the detection with made-up forces, and the module with a small
printer around it."""

import importlib
import json
import math
import random
import re
from types import SimpleNamespace

import pytest
from d5x_testlib import ROOT

A = importlib.import_module("klippy.extras.d5x_anstoss")
MM2 = A.FILAMENT_MM2


def force(q):
    return 59.0 * q**0.6


def curve(seconds, seed=1, drift=60.0):
    """(t, grams, flow): lines of 0.8 s with changing flow, 0.2 s travel in between; an INDX head shows less under
    pressure."""
    rnd, rows, pressed = random.Random(seed), [], 0.0
    flows = [6.0, 12.0, 3.0, 9.0]
    for i in range(int(seconds / A.BLOCK_S)):
        t = i * A.BLOCK_S
        q = flows[int(t) % 4] if t % 1.0 < 0.8 else 0.0
        pressed += (q - pressed) * A.BLOCK_S / 0.04
        g = 900.0 + drift * math.sin(t / 50.0) - force(pressed)
        rows.append((t, g + rnd.gauss(0.0, 8.0), q))
    return rows


def judge(rows, knocks=(), mark=150.0):
    det, hits, highest = A.Detector(mark), [], 0.0
    for t, g, q in rows:
        g += sum(h for a, d, h in knocks if a <= t < a + d)
        hit, off = det.feed(t, g, q)
        highest = max(highest, abs(off or 0.0))
        if hit:
            hits.append(hit)
    return hits, highest


@pytest.mark.parametrize("seed", range(5))
def test_good_print_stays_quiet(seed):
    hits, highest = judge(curve(120, seed))
    assert not hits
    assert 10.0 < highest < 140.0


@pytest.mark.parametrize("grams", [900.0, -900.0, 450.0])
def test_a_knock_is_one_impact(grams):
    hits, _ = judge(curve(60), [(30.3, 0.04, grams)])
    assert len(hits) == 1
    assert hits[0]["t"] == pytest.approx(30.3, abs=0.02)
    assert hits[0]["peak"] == pytest.approx(grams, abs=120.0)
    assert hits[0]["duration"] == pytest.approx(0.04, abs=0.03)


def test_a_force_that_stays_is_one_impact_and_then_normal():
    hits, _ = judge(curve(60), [(30.3, 99.0, 700.0)])
    assert len(hits) == 1
    assert hits[0]["duration"] >= A.LONG_S


def test_lost_samples_are_no_impact():
    rows = [r for r in curve(60) if not 20.0 < r[0] < 25.0]
    rows = [(t, g + (300.0 if t > 22.0 else 0.0), q) for t, g, q in rows]
    assert not judge(rows)[0]


def test_nothing_is_judged_before_the_tool_is_known():
    det = A.Detector(150.0)
    assert all(det.feed(t, g, 0.0) == (None, None) for t, g, _ in curve(5))


# ------------------------------------------------------------------ the module
class Printer:
    command_error = RuntimeError

    def __init__(self, path, **config):
        self.now, self.said, self.remote, self.scripts = 0.0, [], [], []
        self.config = dict(config, log_file=str(path))
        self.handlers, self.feed, self.cells = {}, [], []
        self.pos, self.saved = (10.0, 20.0, 1.0), {}
        self.objects = {
            "gcode": SimpleNamespace(
                register_command=lambda *a, **k: None,
                respond_info=self.said.append,
                run_script_from_command=self.scripts.append,
            ),
            "d5x_kinematics": SimpleNamespace(active_tool=1),
            "print_stats": SimpleNamespace(
                state="printing",
                filename="teil.gcode",
                get_status=lambda t: {"info": {"current_layer": 7}},
            ),
            "toolhead": None,
            "gcode_macro _DX_START": SimpleNamespace(variables={"started": 1}),
            "save_variables": SimpleNamespace(allVariables=self.saved),
            "load_cell_probe": SimpleNamespace(
                _load_cell=SimpleNamespace(add_client=self.cells.append)
            ),
            "motion_report": SimpleNamespace(
                dtrapqs={
                    "toolhead": SimpleNamespace(extract_trapq=self.head),
                    "extruder": SimpleNamespace(extract_trapq=self.extruder),
                }
            ),
            "mcu": SimpleNamespace(estimated_print_time=lambda t: t),
            "webhooks": SimpleNamespace(
                call_remote_method=lambda name, **k: self.remote.append(
                    (name, k)
                )
            ),
        }

    # config
    def get_printer(self):
        return self

    def get(self, name, default=None, **_):
        return self.config.get(name, default)

    getfloat = getboolean = get

    # printer
    def get_reactor(self):
        return SimpleNamespace(monotonic=lambda: self.now)

    def lookup_object(self, name, *default):
        return (
            self.objects.get(name, *default) if default else self.objects[name]
        )

    def register_event_handler(self, name, handler):
        self.handlers[name] = handler

    # moves: one per block, like the flow of curve()
    def _rows(self, start, speed, pos, r):
        return [
            SimpleNamespace(
                print_time=t,
                move_t=A.BLOCK_S,
                start_v=speed(q),
                accel=0.0,
                start_x=pos[0],
                start_y=pos[1],
                start_z=pos[2],
                x_r=r[0],
                y_r=r[1],
                z_r=0.0,
            )
            for t, _, q in self.feed
            if t + A.BLOCK_S > start
        ], None

    def head(self, start):
        return self._rows(start, lambda q: 80.0, self.pos, (0.0, 0.0))

    def extruder(self, start):
        return self._rows(start, lambda q: q / MM2, (0.0, 0.0, 0.0), (1.0, 1.0))

    def play(self, rows, knock=None):
        """Give the samples to the module like the load cell does: every 0.1 s a batch."""
        for i in range(0, len(rows), 10):
            batch = rows[i : i + 10]
            self.now, self.feed = batch[-1][0], rows[max(0, i - 600) : i + 10]
            data = [
                (
                    t,
                    g + (knock[1] if knock and 0 <= t - knock[0] < 0.04 else 0),
                    0,
                    0,
                )
                for t, g, _ in batch
            ]
            for cell in self.cells:
                assert cell({"data": data})


@pytest.fixture
def make(tmp_path):
    def build(**config):
        p = Printer(tmp_path / "log.jsonl", **config)
        p.saved.update(config.pop("saved", {}))
        p.watch = A.load_config(p)
        p.handlers["klippy:ready"]()
        p.log = lambda: (
            [
                json.loads(z)
                for z in open(p.config["log_file"], encoding="utf-8")
            ]
            if (tmp_path / "log.jsonl").exists()
            else []
        )
        return p

    return build


def test_impact_is_logged_and_reported_with_a_picture(make):
    p = make()
    p.play(curve(40), (30.3, 900.0))
    (entry,) = p.log()
    assert entry["art"] == "stoss" and entry["werkzeug"] == "T1"
    assert entry["schicht"] == 7 and entry["ort"] == [10.0, 20.0, 1.0]
    assert entry["kraft_g"] == pytest.approx(900, abs=120)
    assert entry["gemeldet"] and not entry["gemessen"]
    status = p.watch.get_status(0.0)
    assert status["anzahl"] == 1 and status["alert"]["nummer"] == 1
    assert "läuft weiter" in status["alert"]["message"]
    assert "noch nicht gemessen" in status["alert"]["message"]
    ((name, args),) = p.remote
    assert name == "d5x_flug_stoss" and 0.0 <= args["vor_s"] < 2.0
    assert not p.scripts  # no command: the print is not touched


def test_warnings_off_still_writes(make):
    p = make(saved={"d5x_anstoss_warnen": 0})
    p.play(curve(40), (30.3, 900.0))
    (entry,) = p.log()
    assert not entry["gemeldet"]
    assert not p.said and not p.remote
    assert p.watch.get_status(0.0)["alert"] is None


def test_small_impact_is_only_written(make):
    p = make()
    p.play(curve(40), (30.3, 300.0))
    assert [e["gemeldet"] for e in p.log()] == [False] and not p.said


def test_one_warning_per_minute(make):
    p = make()
    rows = curve(60)
    p.play(rows[:3500], (30.3, 900.0))
    p.play(rows[3500:], (45.3, 900.0))
    assert [e["gemeldet"] for e in p.log()] == [True, False]


@pytest.mark.parametrize("why", ["dock", "pause", "start", "pen", "raw"])
def test_where_nothing_is_watched(make, why):
    p, rows = make(), curve(40)
    if why == "dock":
        p.pos = (-147.0, -271.0, 510.0)
    elif why == "pause":
        p.objects["print_stats"].state = "paused"
    elif why == "start":
        p.objects["gcode_macro _DX_START"].variables["started"] = 0
    elif why == "pen":
        p.objects["d5x_kinematics"].active_tool = A.PEN_TOOL
    if why == "raw":  # not calibrated: no grams
        p.feed = rows
        for cell in p.cells:
            assert cell({"data": [(t, None, 0, 0) for t, _, _ in rows]})
    else:
        p.play(rows, (30.3, 900.0))
    assert not p.log() and not p.said


def test_end_of_a_print_leaves_the_highest_force(make):
    p = make()
    p.play(curve(40))
    p.objects["print_stats"].state = "complete"
    p.play(curve(1))
    (entry,) = p.log()
    assert entry["art"] == "druck" and entry["stoesse"] == 0
    assert 10.0 < entry["spitze_g"]["T1"] < 140.0


def test_without_load_cell_or_recorder_nothing_breaks(make):
    p = make()

    def nobody(name, **k):
        raise RuntimeError("Remote method '%s' not registered" % name)

    p.objects["webhooks"].call_remote_method = nobody
    p.play(curve(40), (30.3, 900.0))
    assert p.watch.get_status(0.0)["anzahl"] == 1
    p.objects["load_cell_probe"] = None
    p.watch.connected = False
    p.handlers["klippy:ready"]()
    assert not p.watch.get_status(0.0)["an"]


def test_command_saves(make):
    p = make()
    told = []
    given = {"WARNEN": 0, "GRENZE": 350.0, "GEMESSEN": 1}
    gcmd = SimpleNamespace(
        get_int=lambda n, d, **k: given.get(n, d),
        get_float=lambda n, d, **k: given.get(n, d),
        respond_info=told.append,
    )
    p.watch.cmd_ANSTOSS(gcmd)
    assert "Warnungen aus, Grenze 350 g (gemessen)" in told[0]
    assert p.scripts == [
        "SAVE_VARIABLE VARIABLE=d5x_anstoss_warnen VALUE=0",
        "SAVE_VARIABLE VARIABLE=d5x_anstoss_grenze VALUE=350.0",
        "SAVE_VARIABLE VARIABLE=d5x_anstoss_gemessen VALUE=1",
    ]


def test_kalico_still_keeps_the_load_cell_where_we_look():
    text = (ROOT / "klippy/extras/load_cell/load_cell_probe.py").read_text(
        encoding="utf-8"
    )
    printer_probe = text.split("class LoadCellPrinterProbe", 1)[1]
    assert re.search(r"self\._load_cell\s*(:[^=]+)?=", printer_probe)


def test_the_limit_is_marked_as_not_measured():
    cfg = (ROOT / "config/d5x/d5x_anstoss.cfg").read_text(encoding="utf-8")
    assert re.search(r"^limit_measured: False", cfg, re.M)
    assert re.search(r"^limit_force:.*UNGEMESSEN", cfg, re.M)


def test_a_line_broken_by_a_power_cut_does_not_hide_the_other_prints(tmp_path):
    log = tmp_path / "anstoss.jsonl"
    good = {"art": "druck", "spitze_g": {"T1": 95.6}, "zeit": "x"}
    hit = {"art": "stoss", "kraft_g": 900}
    log.write_text(
        "\n".join([json.dumps(good), json.dumps(hit), '{"art": "dru'])
        + json.dumps(good)
        + "\n"
        + json.dumps(good)
        + "\n"
    )
    assert A.read_prints(log) == [good, good]
    assert A.read_prints(tmp_path / "missing") == []
