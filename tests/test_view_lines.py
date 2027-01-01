"""Device page (3D view): every list covers all docks, and the picture of the finished lines (line cache, task 13)
draws the same as drawing every line each frame. The browser test needs Edge/Chrome and playwright, else it skips."""
import io
import json
import socket
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

from d5x_soak import camrender, config, phantom, timeline
from d5x_twin.moonraker_mock import MockPrinter


def test_tool_lists_cover_all_docks():
    n = MockPrinter.N_TOOLS
    assert len(timeline.DEFAULT_COLORS) >= n
    assert {f"T{i}" for i in range(n)} <= {lab for _, lab in phantom.HEATER_LABELS}
    cols, types = timeline.filament_info("; filament_colour = " + ";".join(f"#0000{i:02d}" for i in range(n)) + "\n"
                                         "; filament_type = " + ";".join(["PETG"] * n) + "\n")
    assert len(cols) == timeline.N_TOOLS == n + 1 and cols[n - 1] == f"#0000{n - 1:02d}" and types[n - 1] == "PETG"
    html = (phantom.VIEW).read_text(encoding="utf-8")
    assert f"uniform vec3 TC[{timeline.N_TOOLS}]" in html                         # the line shader takes one colour per dock


def _until(f, t=120.0):
    end = time.time() + t
    while time.time() < end:
        try:
            if f():
                return True
        except Exception:
            pass
        time.sleep(0.25)
    raise TimeoutError


def test_view_ten_docks_and_line_cache(tmp_path):
    sync = pytest.importorskip("playwright.sync_api")
    pil = pytest.importorskip("PIL.Image")
    import numpy as np
    import uvicorn

    if not camrender.browser_exe():
        pytest.skip("weder Edge noch Chrome installiert")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from make_phantom_demo import demo
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=400.0, data_dir=tmp_path / "data")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=2))
    th = threading.Thread(target=server.run, kwargs={"sockets": [s]}, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{port}"
    try:
        _until(lambda: server.started)
        bnd = "----t13"
        form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"root\"\r\n\r\ngcodes\r\n--{bnd}\r\nContent-Disposition: form-data; "
                f"name=\"file\"; filename=\"t13.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + demo(12).encode() + f"\r\n--{bnd}--\r\n".encode()
        urllib.request.urlopen(urllib.request.Request(base + "/server/files/upload", data=form,
                                                      headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=60).read()
        urllib.request.urlopen(urllib.request.Request(base + "/printer/print/start?filename=t13.gcode", data=b"", method="POST"), timeout=30).read()
        live = lambda: json.loads(urllib.request.urlopen(base + "/phantom/live", timeout=10).read())
        _until(lambda: live()["state"] == "complete", 300)          # a still picture: the clock stands at the end
        shots, lines, errors = {}, {}, []
        with sync.sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=camrender.browser_exe(), headless=True,
                                   args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            for name, q in (("cache", "?ansicht=bett"), ("direkt", "?ansicht=bett&cache=0")):
                pg = b.new_page(viewport={"width": 900, "height": 560})
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.goto(base + "/" + q)
                pg.wait_for_function("window.d5x && window.d5x.ready()", timeout=120000)
                # Der Wechsel vom leichten auf das genaue Modell kommt mit dem ersten Kamerabild und traf mal nur eine der
                # beiden Seiten; die Platte ist im genauen Modell 10 Stufen heller (Abweichung 1,05 statt 0,03).
                pg.wait_for_function("needFullModel(), !lightModel && !modelBusy", timeout=120000)
                pg.wait_for_timeout(5000)
                lines[name] = (pg.evaluate("window.d5x.lines()"), pg.evaluate("part.n"))
                shots[name] = np.asarray(pil.open(io.BytesIO(pg.locator("#c").screenshot())).convert("RGB"), dtype=np.int16)
                pg.close()
            b.close()
    finally:
        server.should_exit = True
        th.join(timeout=15)
        app.state.shutdown()
        s.close()
    assert not errors, errors
    drawn, total = lines["cache"]
    assert total > 10000 and drawn < 1000, lines                       # old lines come from the picture
    assert lines["direkt"][0] == total
    d = np.abs(shots["cache"] - shots["direkt"]).max(axis=2)
    assert d.mean() < 1.0 and (d > 60).mean() < 0.004, (float(d.mean()), float((d > 60).mean()))
