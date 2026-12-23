# SPDX-License-Identifier: AGPL-3.0-or-later
"""Large jobs (Tom 21.12.: 3000 tool changes, 8 colours): a cancel while the timeline is computed must free the
printer at once, and the device page must not draw a million lines in one frame nor blend the timeline bar."""
import re
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from d5x_soak import config, laden, phantom, timeline
from d5x_twin import load_machine
from d5x_twin.kinematics import Kinematics

PAGE = (Path(__file__).resolve().parents[1] / "d5x_soak" / "phantom_view.html").read_text(encoding="utf-8")
TOOLS = (0, 1, 2, 3, 6, 7, 8, 9)


def big(changes: int = 400, per_block: int = 60) -> str:
    """A file like the slicer's with many tool changes (8 colours, rings of small moves)."""
    out = ["G90", "M83", "PRINT_START TOOL=0 BED=60 HOTEND=220 PRINT_MIN=-60,-60 PRINT_MAX=60,60"]
    cur, n, layer = 0, 0, 0
    while n < changes:
        z = 0.2 + 0.2 * layer
        out.append(f"G1 Z{z:.2f} F600")
        for k in range(8):
            t = TOOLS[(layer + k) % 8]
            if t != cur:
                out += [f"T{t}", f"D5X_PRIME_STATION TOOL={t} MM3=20"]
                cur, n = t, n + 1
            r = 8 + 6 * k
            out += [f"G1 X{r * __import__('math').cos(i / per_block * 6.283):.3f} Y{r * __import__('math').sin(i / per_block * 6.283):.3f} E0.02 F6000"
                    for i in range(per_block)]
        layer += 1
    return "\n".join(out + ["PRINT_END"])


def test_build_stops_when_asked():
    kin = Kinematics(load_machine())
    text = big()
    asked = []
    t0 = time.time()
    with pytest.raises(timeline.Cancelled):
        timeline.build(text, kin, stop=lambda: asked.append(1) or len(asked) > 1)
    assert time.time() - t0 < 5.0
    full = timeline.build(text, kin)                       # without stop nothing changes
    assert len(full.t1) > 10000


def test_cancel_while_computing_frees_the_printer_within_two_seconds(tmp_path, monkeypatch):
    app = phantom.create_app(config.load(), tmp_path, time_scale=50.0)
    slow = laden.build

    def slower(*a, **k):                                   # a big file: the timeline takes long to compute
        stop = k.get("stop")
        for _ in range(200):
            if stop and stop():
                raise timeline.Cancelled()
            time.sleep(0.05)
        return slow(*a, **k)
    monkeypatch.setattr(laden, "build", slower)
    with TestClient(app) as c:
        ph = app.state.phantom
        c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
               files={"file": ("gross.gcode", big(40, 10).encode(), "application/octet-stream")})
        time.sleep(0.5)
        t0 = time.time()
        assert c.post("/printer/print/cancel").status_code == 200
        while ph.current is not None and time.time() - t0 < 10:
            time.sleep(0.05)
        assert time.time() - t0 < 2.0, "the next print could only start after the timeline was finished"
        assert ph.jobs[0]["state"] == "abgebrochen"
        assert c.post("/printer/print/start", json={"filename": "gross.gcode"}).json()["result"] == "ok"
        ph.stop(hard=True)


def test_page_fills_the_line_picture_in_slices():
    assert re.search(r"const CACHE_SLICE = .*SOFT \? 60000 : 200000", PAGE)
    assert "Math.min(want, c.end + CACHE_SLICE)" in PAGE
    assert "drawCoarse(lo, c.end)" in PAGE                 # the rest is drawn from the coarse copy meanwhile


def test_timeline_bar_takes_the_main_phase_of_each_pixel():
    body = PAGE[PAGE.index("function drawScrub()"):PAGE.index("function barTimeline()")]
    assert "share[x * keys.length + k]" in body
    assert "Math.max(1, (e - s.t)" not in body              # the 1-px minimum painted every step over the others


def test_build_reports_progress_and_the_check_waits_for_the_timeline():
    kin = Kinematics(load_machine())
    seen = []
    timeline.build(big(60, 20), kin, progress=seen.append)
    assert seen and seen[0] == 0.0 and all(0.0 <= f < 1.0 for f in seen)
    src = (Path(__file__).resolve().parents[1] / "d5x_soak" / "phantom.py").read_text(encoding="utf-8")
    assert "self._play(job, gcode, start_check)" in src and "if built:\n            built()" in src
    assert '"checked", "calc")' in src


def test_phantom_answers_the_app_question_without_404(tmp_path):
    app = phantom.create_app(config.load(), tmp_path, time_scale=50.0)
    with TestClient(app) as c:
        r = c.get("/phantom/app")
        assert r.status_code == 200 and r.json()["ok"] is False
