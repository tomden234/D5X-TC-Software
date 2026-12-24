"""Acceptance report (Issue 147, point 18): test body, tool change test and sheet, without a simulation.
The real run in the interface: messung_abnahme_2312."""

import configparser
import importlib.util
import json
import math
import re
import shutil
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter
from pathlib import Path

import jinja2
import pytest

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "deploy/d5x/ui"
TOWERS = {"A": 220.0, "B": 320.0, "C": 90.0}  # v24, form B
NS = "{http://schemas.microsoft.com/3dmanufacturing/core/2015/02}"


def mesh():
    with zipfile.ZipFile(UI / "messkoerper_v24.3mf") as z:
        root = ET.fromstring(z.read("3D/3dmodel.model"))
    assert root.get("unit") == "millimeter"
    pts = [
        tuple(float(v.get(a)) for a in "xyz") for v in root.iter(NS + "vertex")
    ]
    tris = [
        tuple(int(t.get(a)) for a in ("v1", "v2", "v3"))
        for t in root.iter(NS + "triangle")
    ]
    return pts, tris


def test_body_is_closed():
    pts, tris = mesh()
    edges = Counter((t[i], t[(i + 1) % 3]) for t in tris for i in range(3))
    assert set(edges.values()) == {1}
    assert all((b, a) in edges for a, b in edges)
    vol = 0.0
    for a, b, c in ([pts[i] for i in t] for t in tris):
        vol += (
            a[0] * (b[1] * c[2] - b[2] * c[1])
            - a[1] * (b[0] * c[2] - b[2] * c[0])
            + a[2] * (b[0] * c[1] - b[1] * c[0])
        ) / 6
    assert 50000 < vol < 54000


def test_arms_point_to_the_towers_and_are_80_long():
    pts, _ = mesh()
    top = [p for p in pts if p[2] > 1.0]
    for name, deg in TOWERS.items():
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        along = [x * c + y * s for x, y, _ in top]
        # end face square to the direction of the tower, centred on it; caliper to the far side of the disc
        assert max(along) == pytest.approx(110.0, abs=0.001), name
        face = [
            -x * s + y * c for (x, y, _), a in zip(top, along) if a > 109.99
        ]
        assert (min(face), max(face)) == pytest.approx((-12, 12), abs=0.001)
        far = [
            a
            for (x, y, _), a in zip(top, along)
            if a < 0 and abs(-x * s + y * c) < 5
        ]
        assert min(far) == pytest.approx(-30.0, abs=0.02), name
    # above the arms there is only the round disc: its diameter can be measured in every direction
    high = [math.hypot(x, y) for x, y, z in pts if z > 6.1]
    assert max(high) == pytest.approx(30.0, abs=0.001)


def test_step_is_there_and_names_nobody():
    text = (UI / "messkoerper_v24.step").read_text(encoding="utf-8")
    assert text.startswith("ISO-10303-21") and "MANIFOLD_SOLID_BREP" in text
    assert "('Author')" in text and "MILLI" in text


# ---------------------------------------------------------------- tool change test (config/d5x/d5x_abnahme.cfg)
def macro(name, printer, params=None, **own):
    c = configparser.RawConfigParser()
    c.read([str(ROOT / "config/d5x/d5x_abnahme.cfg")], encoding="utf-8")
    env = jinja2.Environment("{%", "%}", "{", "}")

    def fail(msg):
        raise RuntimeError(msg)

    out = env.from_string(c.get("gcode_macro " + name, "gcode")).render(
        printer=printer, params=params or {}, action_raise_error=fail, **own
    )
    return [line.strip() for line in out.splitlines() if line.strip()]


def state(tool=0, **test):
    v = {"stand": "laeuft", "soll": 50, "geschafft": 0, "bei": -1, **test}
    return {
        "gcode_macro DX_WECHSELTEST": v,
        "d5x_kinematics": {"tool": tool},
        "print_stats": {"state": "standby"},
        "toolhead": {"homed_axes": "xyz"},
    }


def test_every_change_takes_another_real_tool():
    tool, seen = 0, []
    for _ in range(16):
        out = macro("_DX_WECHSELTEST_SCHRITT", state(tool))
        now = next(int(x[1:]) for x in out if re.fullmatch(r"T\d", x))
        assert now != tool
        tool = now
        seen.append(now)
    assert seen == [1, 2, 3, 6, 7, 8, 9, 0] * 2
    # pen or empty place on the head: starts with T0
    assert "T0" in macro("_DX_WECHSELTEST_SCHRITT", state(5))


def test_ends_after_the_last_change_and_after_a_stop():
    last = macro("_DX_WECHSELTEST_SCHRITT", state(geschafft=49))
    assert any("'fertig'" in x for x in last)
    assert not any("WEITER" in x for x in last)
    assert macro("_DX_WECHSELTEST_SCHRITT", state(stand="gestoppt")) == []


def test_a_broken_change_is_an_error():
    out = macro("_DX_WECHSELTEST_PRUEFEN", state(bei=3, geschafft=7))
    assert any("'fehler'" in x for x in out)
    assert any("T3" in x and "7 geschafft" in x for x in out)
    assert macro("_DX_WECHSELTEST_PRUEFEN", state()) == []


def test_only_in_idle():
    p = state()
    p["print_stats"]["state"] = "paused"
    with pytest.raises(RuntimeError):
        macro("DX_WECHSELTEST", p, stand="aus")
    with pytest.raises(RuntimeError):
        macro("DX_WECHSELTEST", state(), stand="laeuft")
    p = state()
    p["d5x_kinematics"]["tool_known"] = False
    with pytest.raises(RuntimeError, match="welches Werkzeug"):
        macro("DX_WECHSELTEST", p, stand="aus")


# ---------------------------------------------------------------- page and sheet
JS = r"""
const fs = require('fs'), vm = require('vm'), dir = process.argv[1], [what, arg] = JSON.parse(process.argv[2]);
const ctx = {document: {addEventListener() {}}, structuredClone, console, PAGES: {Inbetriebnahme: {}, Maschine: {}, Einstellungen: {}},
  day: () => '', esc: s => s, module: undefined};
vm.createContext(ctx);
vm.runInContext(['pdf', 'sicherheit', 'abnahme'].map(f => fs.readFileSync(`${dir}/${f}.js`, 'utf8')).join('\n') +
  ';globalThis.api = {tower: d => d.map(abTower), sheet: ab => abSheet({...structuredClone(AB_ZERO), ...ab}), const: () => ({AB_TOWER, AB_ARM, AB_ALL, AB_DISC})};', ctx);
let r = ctx.api[what](arg);
if (what === 'sheet') r = {pages: r.pages.length, text: r.pages.map(o => o.join('\n').match(/<([0-9a-f]*)> Tj/g).map(h => Buffer.from(h.slice(1, -4), 'hex').toString('latin1')).join('\n')).join('\n')};
console.log(JSON.stringify(r));
"""


def js(what, arg=None):
    node = shutil.which("node")
    if node is None:
        pytest.skip("node fehlt")
    res = subprocess.run(
        [node, "-e", JS, str(UI), json.dumps([what, arg])],
        capture_output=True,
        text=True,
        encoding="utf-8",
    )
    assert res.returncode == 0, res.stderr
    return json.loads(res.stdout)


def test_page_and_body_have_the_same_measures():
    c = js("const")
    assert c["AB_TOWER"] == TOWERS
    assert (c["AB_ARM"], c["AB_ALL"], c["AB_DISC"]) == (80, 140, 60)


def test_hint_finds_the_wrong_tower():
    pytest.importorskip("numpy")
    spec = importlib.util.spec_from_file_location(
        "muster", ROOT / "test/d5x/messung_abnahme_2312/muster.py"
    )
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    cases, want = [], []
    for kind in (0, 1, 2):  # distance, sideways, arm length
        for i, name in enumerate("ABC"):
            arms = m.arme(m.fehler(kind, i, 1.0), m.tuerme(m.NULL))
            mean = sum(arms.values()) / 3
            cases.append({n: v - mean for n, v in arms.items()})
            want.append(name)
    assert [r["tower"] for r in js("tower", cases)] == want
    same = js("tower", [{"A": 0.02, "B": -0.02, "C": 0.0}, None])
    assert same[0]["tower"] is None and same[1] is None


def test_empty_sheet_invents_nothing():
    s = js("sheet", {})
    assert s["pages"] == 1
    # 3 x over all, 4 x disc, 3 x arm, roundness, 16 x nozzle, 2 x changes, 10 x warm
    assert s["text"].count("nicht gemessen") == 39 + 1
    assert "35 von 35 Werten nicht gemessen" in s["text"]
    assert "Ergebnis: offen" in s["text"] and "SIMULATION" not in s["text"]


def test_sheet_shows_what_was_typed():
    w = {"d_A": 59.9, "m_A": 139.55, "v9_x": -0.04, "wechsel": 50}
    w.update({"kammer_b": 54.6, "b_C": 1.25, "halten": 10.1, "alarm": 0})
    ab = {
        "name": "P",
        "werte": {k: {"v": v, "t": 1e9, "sim": True} for k, v in w.items()},
        "urteil": {"ok": False, "name": "P", "t": 1e9},
    }
    text = js("sheet", ab)["text"]
    for part in (
        "139,55 mm",
        "79,65 mm",
        "-0,04 mm",
        "50 von 50",
        "54,6 °C",
        "1,25 mm",
        "10,1 min",
    ):
        assert part in text
    assert "SIMULATION" in text and "NICHT abgenommen" in text


# ---------------------------------------------------------------- brake and encoder in a warm chamber
def warm(teil, temp=55.0, **own):
    p = state()
    if temp is not None:
        p["heater_generic chamber"] = {"temperature": temp}
    v = dict(kammer_min=53.0, halten_s=600, huebe=15, tempo=9000, **own)
    return macro("DX_WARMTEST", p, {"TEIL": teil}, **v)


def test_brake_holds_alone_and_then_g28_measures():
    out = warm("bremse")
    i = out.index("DX_SICHER_START TEST=warm")
    assert out[i + 1] == "M84"
    assert out[i + 2 : -2] == ["G4 P10000", "M400"] * 60
    assert out[-2] == "G28"


def test_encoder_drive_keeps_the_motors_on():
    out = warm("geber")
    i = out.index("DX_SICHER_START TEST=geber")
    assert "M84" not in out and out[-2] == "G28"
    assert sum(x.startswith("G1 ") for x in out[i:]) == 60


def test_cold_chamber_is_no_warm_test():
    with pytest.raises(RuntimeError, match="erst 41 Grad"):
        warm("bremse", 41.0)
    assert warm("bremse", None)  # no sensor in Klipper: typed in by hand
    with pytest.raises(RuntimeError):
        warm("beides")
