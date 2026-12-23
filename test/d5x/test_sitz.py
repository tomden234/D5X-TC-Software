# SPDX-License-Identifier: AGPL-3.0-or-later
"""Seat check of a tool change (d5x_sitz.cfg), without the simulator: the macros are expanded like Klipper does it
(every macro renders when it is reached), so moves, order and verdicts can be checked on any PC."""

import ast
import configparser
import shlex
from pathlib import Path
from types import SimpleNamespace

import jinja2
import pytest

BASE = Path(__file__).resolve().parents[2] / "config/d5x"


class Drucker:
    def __init__(self, sitz=True, kalibriert=True, cur=3, state="printing"):
        files = ["d5x_macros.cfg"] + (["d5x_sitz.cfg"] if sitz else [])
        cfg = configparser.RawConfigParser(
            strict=False, inline_comment_prefixes=("#",)
        )
        cfg.read([BASE / f for f in files], encoding="utf-8")
        env = jinja2.Environment(
            "{%", "%}", "{", "}", extensions=["jinja2.ext.do"]
        )
        self.macros, self.printer = {}, {}
        for sec in cfg.sections():
            if not sec.startswith("gcode_macro "):
                continue
            name = sec.split()[1]
            var = {
                k[9:]: ast.literal_eval(v.strip())
                for k, v in cfg[sec].items()
                if k.startswith("variable_")
            }
            self.printer[sec] = var
            code = "\n".join(
                x.split("#")[0] for x in cfg[sec]["gcode"].splitlines()
            )
            self.macros[name.upper()] = (sec, env.from_string(code))
        pos = SimpleNamespace(x=0.0, y=0.0, z=10.0)
        self.kin = {"tool": cur, "tool_known": True, "tilt_mode": False}
        self.sv = {}
        self.waage = dict(voll=0.0, leer=0.0, jetzt=0.0)
        self.waage.update(voll_ok=0, leer_ok=0, jetzt_ok=0)
        self.kalibriert = kalibriert
        self.kraft = []  # grams the next readings will show
        self.out = []
        self.printer.update(
            {
                "d5x_kinematics": self.kin,
                "d5x_sitz": self.waage,
                "save_variables": {"variables": self.sv},
                "print_stats": {"state": state},
                "toolhead": {"position": pos},
                "gcode_move": {"gcode_position": pos},
                "extruder": {"target": 215.0},
                "heater_bed": {"target": 60.0},
                "configfile": {"settings": {}},
            }
        )
        # lives in d5x_calibrate.cfg: 1 = the start of the print is finished
        self.printer["gcode_macro _DX_START"] = {"started": 1}

    def run(self, line):
        name, *rest = line.split(" ", 1)
        rest = rest[0] if rest else ""
        if name == "SET_GCODE_VARIABLE":
            p = dict(a.split("=", 1) for a in shlex.split(rest))
            self.printer["gcode_macro " + p["MACRO"]][p["VARIABLE"]] = (
                ast.literal_eval(p["VALUE"])
            )
        elif name == "SAVE_VARIABLE":
            p = dict(a.split("=", 1) for a in shlex.split(rest))
            self.sv[p["VARIABLE"]] = ast.literal_eval(p["VALUE"])
        elif name == "D5X_SET_TOOL":
            self.kin.update(tool=int(rest.split("=")[1]), tool_known=True)
        elif name == "D5X_TOOL_UNKNOWN":
            self.kin["tool_known"] = False
        elif name == "DX_WAAGE_LESEN":
            was = rest.split()[0].split("=")[1]
            if self.kalibriert:
                self.waage[was] = self.kraft.pop(0)
                self.waage[was + "_ok"] = 1
        if name in self.macros:
            sec, tpl = self.macros[name]
            params = dict(a.split("=", 1) for a in shlex.split(rest))

            def fail(msg):
                raise ValueError(msg)

            text = tpl.render(
                printer=self.printer,
                params=params,
                action_raise_error=fail,
                **self.printer[sec],
            )
            for x in text.splitlines():
                if x.strip():
                    self.run(x.strip())
        else:
            self.out.append(line)

    def sitz(self, name):
        return self.printer["gcode_macro _SITZ"][name]

    def moves(self):
        return [x for x in self.out if x.startswith(("G1 ", "D5X_PARK_BED"))]


# readings of a good change: before the put-down, empty head, after the pick-up
GUT = [1500.0, 100.0, 1500.0]


def test_same_way_as_without_the_check():
    ohne, mit, stumm = Drucker(sitz=False), Drucker(), Drucker(kalibriert=False)
    mit.kraft = list(GUT)
    for d in (ohne, mit, stumm):
        d.run("T1")
    assert ohne.moves() == mit.moves() == stumm.moves()
    assert mit.kin == stumm.kin == {**ohne.kin, "tool": 1}
    assert mit.sitz("fehler") == stumm.sitz("fehler") == 0
    assert "BASE_PAUSE" not in mit.out + stumm.out


@pytest.mark.parametrize(
    "gramm,fehler", [(1500, 0), (680, 0), (679, 2), (230, 2), (229, 1), (0, 1)]
)
def test_limits(gramm, fehler):
    d = Drucker()
    d.printer["gcode_macro _SITZ_NOCHMAL"] = {}
    d.macros.pop("_SITZ_NOCHMAL")
    d.kraft = [1500.0, 100.0, 100.0 + gramm]
    d.run("T1")
    assert d.sitz("fehler") == fehler
    assert ("BASE_PAUSE" in d.out) == (fehler != 0)


def test_empty_head_gets_one_more_try():
    d = Drucker()
    d.kraft = [1500.0, 100.0, 100.0, 100.0, 1500.0]
    d.run("T1")
    assert d.sitz("fehler") == 0 and d.sitz("wdh") == 1
    assert d.out.count("G4 P500") == 4  # put 3, fetch 1, again and fetch 1


def test_second_miss_pauses_and_the_head_stays_empty():
    d = Drucker()
    d.kraft = [1500.0, 100.0, 100.0, 100.0, 100.0]
    d.run("T1")
    assert d.sitz("fehler") == 1 and d.sitz("offen") == 1
    assert "BASE_PAUSE" in d.out and d.sv["dx_tool_docked"] == 1
    assert "_PRIME_STATION" not in d.out


def test_half_seated_stops_at_once_and_nothing_moves_after_it():
    d = Drucker()
    d.kraft = [1500.0, 100.0, 550.0]
    d.run("T1")
    assert d.sitz("fehler") == 2 and d.sitz("wdh") == 0
    assert d.kin["tool_known"] is False and "BASE_PAUSE" in d.out
    with pytest.raises(ValueError):
        d.run("T6")


def test_tool_that_does_not_come_off():
    d = Drucker()
    d.kraft = [1500.0, 1400.0]
    d.run("T1")
    assert d.sitz("fehler") == 3 and d.kin["tool_known"] is False
    # only the put-down: the dock of the new tool is never approached
    assert not any("X-147.0" in x for x in d.moves())


def test_in_idle_an_error_instead_of_a_pause():
    d = Drucker(state="standby")
    d.kraft = [1500.0, 100.0, 550.0]
    with pytest.raises(ValueError, match="halb"):
        d.run("T1")
    assert "BASE_PAUSE" not in d.out


def test_print_end_never_fails_the_finished_print():
    d = Drucker()
    d.kraft = [1500.0, 1400.0]
    d.run("_TOOLCHANGE T=3 PUT_ONLY=1")
    assert d.sitz("fehler") == 3 and "BASE_PAUSE" not in d.out


def test_resume_fetches_the_tool_then_goes_on():
    d = Drucker()
    d.kraft = [1500.0, 100.0, 100.0, 100.0, 100.0]
    d.run("T1")
    d.printer["print_stats"]["state"] = "paused"
    d.printer["pause_resume"] = {"is_paused": True}
    d.out.clear()
    d.kraft = [100.0, 1500.0]
    d.run("_SITZ_WEITER")
    assert d.sitz("offen") == -1 and d.kin["tool"] == 1
    heat, go = d.out.index("M109 S215.0"), d.out.index("BASE_RESUME")
    assert d.out.index("M190 S60.0") < heat < go


def test_a_macro_that_handles_the_error_itself_gets_one():
    d = Drucker()
    d.kraft = [1500.0, 100.0, 550.0]
    with pytest.raises(ValueError):
        d.run("_TOOLCHANGE T=1 STOPP=1")
    assert "BASE_PAUSE" not in d.out
    ace = (BASE / "d5x_ace.cfg").read_text("utf-8")
    assert "_TOOLCHANGE T={to} STOPP=1" in ace
