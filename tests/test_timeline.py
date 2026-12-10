# SPDX-License-Identifier: AGPL-3.0-or-later
"""Playback timeline of the phantom printer: start sequence, tool changes, wiping; the same maths in the page."""
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from fastapi.testclient import TestClient

from d5x_soak import config, phantom, timeline
from d5x_twin import Kinematics, load_machine, viewmesh

ROOT = Path(__file__).parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from make_phantom_demo import demo  # noqa: E402

PAGE = ROOT / "d5x_soak" / "phantom_view.html"


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine())


@pytest.fixture(scope="module")
def tl(kin):
    return timeline.build(demo(2), kin)


def test_all_phases_and_steps(tl):
    labels = [s["label"] for s in tl.steps]
    for word in ("Referenzfahrt", "Selbsttest", "Aufheizen", "Bettmessung (nur Druckbereich): Punkt 5/5", "Werkzeugwechsel T0 → T1", "spülen", "abstreifen",
                 "Drucken mit T3: Schicht 2/2", "Druckende"):
        assert any(word in x for x in labels), word
    cal = {x.split(":")[0] for x in labels if x.startswith("Kalibrierung Werkzeugversatz")}      # only the file's tools
    assert cal == {f"Kalibrierung Werkzeugversatz {k}/4 (T0, T1, T2, T3)" for k in range(1, 5)}
    assert tl.cal_tools == [0, 1, 2, 3]
    assert len(tl.probes) == 4 + 6
    assert labels.index(next(x for x in labels if "Referenzfahrt" in x)) == 0
    assert 0 < tl.start_end < tl.duration
    assert np.all(np.diff(tl.t1) >= -1e-9)
    assert sorted(set(tl.tool.tolist())) == list(range(-1, 4))
    assert {"M104 T1 S220", "TURN_OFF_HEATERS"} <= {line for _, line in tl.heat}       # the prime macro heats its tool


def test_one_station_visit_before_the_first_layer(tl):
    first = next(i for i, s in enumerate(tl.steps) if s["phase"] == "print")
    nozzle = next(i for i, s in enumerate(tl.steps) if s["label"] == "Düse aufheizen")
    assert [s["label"] for s in tl.steps[nozzle:first]].count("T0: zur Reinigungsstation") == 1


@pytest.mark.parametrize("body, start, tools", [
    ([], 5, [5]),                                                       # one tool: no needless dock and pick after it
    (["T6", "G1 X10 Y0 E1", "D5X_PRIME_STATION TOOL=2 MM3=5"], 4, [2, 4, 6]),
])
def test_offset_calibration_only_for_used_tools(kin, body, start, tools):
    text = "\n".join(["T1", f"PRINT_START TOOL={start}", "G1 X0 Y0 Z0.4 F6000", "G1 X20 Y0 E1", *body, "PRINT_END"])
    t = timeline.build(text, kin)                                       # T1 before PRINT_START is not a used tool
    head = json.loads(t.pack()[4:4 + int.from_bytes(t.pack()[:4], "little")])
    assert t.cal_tools == tools == head["cal_tools"]
    labels = [s["label"] for s in t.steps]
    which = ", ".join(f"T{i}" for i in tools)
    assert {x.split(":")[0] for x in labels if x.startswith("Kalibrierung Werkzeugversatz")} == \
        {f"Kalibrierung Werkzeugversatz {k}/{len(tools)} ({which})" for k in range(1, len(tools) + 1)}
    assert len(t.probes) == len(tools) + 6
    assert any(x.startswith("Druckwerkzeug:") for x in labels) == (tools[-1] != start)


def test_motion_stays_inside_the_carriage_limits(kin, tl):
    other = np.where(tl.kind != timeline.PRINT)[0]
    for i in np.r_[other[::3], np.arange(0, len(tl.t1), 41)]:
        for f in (0.0, 0.5, 1.0):
            s = kin.hexa.ik(tl.P[i] + (tl.P[i + 1] - tl.P[i]) * f)
            label = tl.steps[tl.step[i]]["label"]
            assert s.ok and s.zc.min() >= kin.m.zc_min and s.zc.max() <= kin.m.zc_max and s.theta.max() <= kin.m.theta_max, label


def test_player_jumps_and_speed(tl):
    p = timeline.Player(tl, 100.0)
    p.pause()
    p.seek(tl.start_end)
    assert p.now() == pytest.approx(tl.start_end) and p.epoch == 1
    t = p.next_step("change")
    assert t is not None and t > tl.start_end


def test_page_maths_equal_python(kin, tl, tmp_path):
    """The page interpolates the timeline and solves the inverse kinematics itself."""
    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    html = PAGE.read_text(encoding="utf-8")
    code = "".join(re.search(rf"// <{n}>.*?// </{n}>", html, re.S).group(0) + "\n" for n in ("ik", "timeline"))
    (tmp_path / "t.bin").write_bytes(tl.pack())
    times = np.linspace(0.0, tl.duration, 400).tolist()
    code += """const fs = require('fs');
const raw = fs.readFileSync(process.argv[2]), K = JSON.parse(process.argv[3]);
const L = unpackTimeline(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length));
console.log(JSON.stringify(JSON.parse(fs.readFileSync(0, 'utf8')).map(t => { const s = timelineAt(L, t);
  return [...s.p, s.tool, ...ik(K, s.p).zc]; })));
"""
    (tmp_path / "t.js").write_text(code, encoding="utf-8")
    r = subprocess.run([node, str(tmp_path / "t.js"), str(tmp_path / "t.bin"), json.dumps(viewmesh.geometry_info(kin))],
                       input=json.dumps(times), capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    for t, row in zip(times, json.loads(r.stdout)):
        a = tl.at(t)
        assert np.allclose(row[:3], a["p"], atol=0.05) and row[3] == a["tool"]
        assert np.allclose(row[4:], kin.hexa.ik(np.array(row[:3])).zc, atol=1e-6)


def test_display_model_without_cad(kin):
    h = viewmesh.header(viewmesh.build_stick(kin))
    assert h["cad"] == "stick" and len(h["kin"]["docks"]) == 10 and h["kin"]["station"]
    assert {b["layer"] for b in h["bodies"]} >= {"head", "bed", "arm", "carriage", "docks", "tool"}


def test_seek_skip_and_timeline_endpoints(tmp_path):
    app = phantom.create_app(config.load(), tmp_path, time_scale=1.0)
    with TestClient(app) as c:
        ph = app.state.phantom
        assert c.post("/phantom/seek?to=print").status_code == 409
        c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
               files={"file": ("demo.gcode", demo(1).encode(), "application/octet-stream")})
        for _ in range(200):
            s = c.get("/phantom/live").json()
            if s["state"] == "printing" and s["key"]:
                break
            time.sleep(0.05)
        end = s["job"]["start_end_s"]
        assert s["t"] < end and c.get("/phantom/timeline", params={"key": s["key"]}).content[:4] != b""
        assert c.post("/phantom/seek?to=print").json()["t"] == pytest.approx(end, abs=2.0)
        assert c.post("/phantom/options?skip_start=true").status_code == 200 and ph.skip_start
        c.post("/printer/print/cancel")
        for _ in range(200):
            if ph.current is None:
                break
            time.sleep(0.05)
        assert ph.jobs[0]["state"] == "abgebrochen"
