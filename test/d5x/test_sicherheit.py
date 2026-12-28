"""Safety test (klippy/extras/d5x_sicherheit.py) and its sheet, without a simulation. The real runs: messung_sicherheit_2312."""

import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "deploy/d5x/ui"
spec = importlib.util.spec_from_file_location(
    "d5x_sicherheit", ROOT / "klippy/extras/d5x_sicherheit.py"
)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_sag_is_the_extra_way_to_the_end_switch():
    before = {"a": 700.0, "b": 710.0}
    ends = {"a": 1000.0, "b": 1000.0}
    assert mod.sag(before, {"a": 300.0, "b": 290.0}, ends) == {"a": 0, "b": 0}
    got = mod.sag(before, {"a": 312.5, "b": 289.0}, ends)
    assert got == {"a": 12.5, "b": -1.0}


def test_fall_time_of_a_free_fall():
    # 150 ms are 110 mm (Issue 147, point 13)
    assert mod.fall_time(110.36) == pytest.approx(150.0, abs=0.1)
    assert mod.fall_time(-0.3) == 0.0


class Reactor:
    NOW, NEVER = 0.0, 9e9

    def monotonic(self):
        return self.t


class Heater:
    min_temp, max_temp, last_temp = 0.0, 125.0, 22.0
    target = None

    def set_temp(self, t):
        self.target = t


def running(tmp_path, test, **more):
    s = object.__new__(mod.D5XSicherheit)
    s.reactor, s._heating = Reactor(), Heater()
    s.reactor.t = 100.0
    s.path, s.results, s.timer = str(tmp_path / "s.json"), {}, None
    s.limited, s._since, s._bad_since, s._last_good = None, 100.0, None, 22.0
    s.active = dict(more, test=test, heizer="heater_bed", t=1.0)
    return s


def test_missing_sensor_without_stop_fails_and_switches_off(tmp_path):
    s = running(tmp_path, "fuehler")
    s._heating.last_temp = -91.0
    assert s._tick(101.0) < Reactor.NEVER
    assert s._tick(112.0) == Reactor.NEVER
    r = s.results["fuehler heater_bed"]
    assert r["ok"] is False and r["durchgefallen"] and s._heating.target == 0.0


def test_too_hot_without_stop_fails_and_switches_off(tmp_path):
    s = running(tmp_path, "uebertemp", grenze=50.0)
    # a fast nozzle is well above the limit before the board has its four bad readings: no failure yet
    s._heating.last_temp = 58.0
    assert s._tick(101.0) < Reactor.NEVER
    assert s._tick(102.5) < Reactor.NEVER
    assert s._tick(106.5) == Reactor.NEVER
    assert s.results["uebertemp heater_bed"]["durchgefallen"]
    assert s._heating.target == 0.0


def test_only_the_temperature_protection_counts(tmp_path):
    s = running(tmp_path, "uebertemp", grenze=50.0)
    s._shutdown("Shutdown due to M112 command", {})
    r = s.results["uebertemp heater_bed"]
    assert r["ok"] is False and "durchgefallen" not in r
    s = running(tmp_path, "uebertemp", grenze=50.0)
    s._heating.last_temp = 50.4
    s._shutdown("MCU shutdown", {"reason": "ADC out of range"})
    r = s.results["uebertemp heater_bed"]
    assert r["ok"] is True and r["temp"] == 50.4
    # on the disk: the restart that follows must not lose it
    saved = json.loads((tmp_path / "s.json").read_text())
    assert saved["ergebnisse"]["uebertemp heater_bed"]["ok"] is True


class Printer:
    command_error = RuntimeError

    def __init__(self):
        self.said = []

    def lookup_object(self, name):
        return self

    def respond_info(self, text):
        self.said.append(text)


def test_full_disk_never_stops_the_printer_with_a_lowered_limit(tmp_path):
    s = running(tmp_path, "uebertemp", grenze=50.0)
    s.printer, s.path = Printer(), str(tmp_path / "missing" / "s.json")
    s.limited, limits = s._heating, []
    s._limit = lambda heater, limit: limits.append(limit)
    s._heating.last_temp = 58.0
    s._tick(101.0)
    assert s._tick(106.5) == Reactor.NEVER
    assert limits == [None] and s._heating.target == 0.0
    assert s.results["uebertemp heater_bed"]["durchgefallen"]
    assert "Neustart" in s.printer.said[0]
    # and a test that cannot be written down does not start
    with pytest.raises(RuntimeError):
        s._watch("uebertemp", "heater_bed", s._heating, 60.0, grenze=50.0)
    assert s.active is None and limits[-1] is None
    assert s._heating.target == 0.0


def test_a_running_heater_test_does_not_survive_a_restart(tmp_path):
    (tmp_path / "s.json").write_text(
        json.dumps({"aktiv": {"test": "strom", "wagen": {}, "t": 1}})
    )
    s = object.__new__(mod.D5XSicherheit)
    s.path, s.active, s.results = str(tmp_path / "s.json"), None, {}
    s._load()
    assert s.active["test"] == "strom" and s.results == {}


def test_page_and_module_use_the_same_names():
    js = (UI / "sicherheit.js").read_text(encoding="utf-8")
    html = (UI / "index.html").read_text(encoding="utf-8")
    assert (
        html.index("watch.js")
        < html.index("pdf.js")
        < html.index("sicherheit.js")
    )
    for t in mod.SAG_TESTS:
        assert "['%s'," % t in js
    assert len(re.findall(r"\{k: '\w+', t: ", js)) == 7


SHEET = r"""
const fs = require('fs'), vm = require('vm');
const el = {addEventListener() {}};
const ctx = {document: el, structuredClone, console, PAGES: {Inbetriebnahme: {}, Maschine: {}, Einstellungen: {}}, day: () => '',
  esc: s => s, module: undefined};
vm.createContext(ctx);
vm.runInContext(fs.readFileSync(process.argv[1] + '/pdf.js', 'utf8') + fs.readFileSync(process.argv[1] + '/sicherheit.js', 'utf8') +
  ';globalThis.sheet = si => siSheet({...structuredClone(SI_ZERO), ...si});', ctx);
const p = ctx.sheet(JSON.parse(process.argv[2]));
const text = p.pages.map(o => o.join('\n').match(/<([0-9a-f]*)> Tj/g).map(h => Buffer.from(h.slice(1, -4), 'hex').toString('latin1')).join('\n'));
const s = p.toString(), start = +s.match(/startxref\n(\d+)/)[1];
const offsets = s.slice(start).match(/^\d{10} 00000 n/gm).map(l => +l.slice(0, 10));
console.log(JSON.stringify({pages: text.length, text: text.join('\n'), good: s.startsWith('%PDF-1.4') && s.startsWith('xref', start) &&
  offsets.every((o, i) => s.startsWith((i + 1) + ' 0 obj', o))}));
"""


def sheet(si):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node fehlt")
    res = subprocess.run(
        [node, "-e", SHEET, str(UI), json.dumps(si)],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res.returncode == 0, res.stderr
    out = json.loads(res.stdout)
    assert out["good"] and out["pages"] == 1
    return out["text"]


def test_empty_sheet_says_not_measured_everywhere():
    text = sheet({})
    assert text.count("nicht gemessen") == 19
    assert text.count("\noffen") == 7
    assert "in Ordnung" not in text and "SIMULATION" not in text


def test_sheet_shows_values_and_marks_a_simulation():
    w = {"v": 12.34, "t": 1798060537, "name": "A", "sim": False}
    si = {
        "werte": {"notstopp": w, "pe_bett": dict(w, v=0.125)},
        "urteil": {"bremse": {"ok": False, "name": "A", "t": 1798060537}},
    }
    text = sheet(si)
    assert "12,34 mm" in text and "0,125 Ohm" in text
    assert "NICHT in Ordnung (A, 23.12.2026)" in text
    assert text.count("nicht gemessen") == 17 and "SIMULATION" not in text
    si["werte"]["notstopp"]["sim"] = True
    assert "SIMULATION: Werte aus der Simulation" in sheet(si)
