"""Ruckeln beim Start (Tom 21.12. 15:14, Issue 43): das Zusammenfassen der festen Fassung lief in einem Stück (5 Mio.
Linien: 804 ms auf der RTX 4070) und gl.finish() wartete aufs Hochladen. Jetzt in Häppchen von 8 ms; das Ergebnis muss
gleich sein wie in einem Stück (?lodsofort=1). Browser mit SwiftShader und ?soft=0, sonst übersprungen."""
import socket
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

from d5x_soak import camrender, config, phantom
from test_view_lines import _until

def test_zusammenfassen_in_haeppchen(tmp_path):
    sync = pytest.importorskip("playwright.sync_api")
    import uvicorn

    if not camrender.browser_exe():
        pytest.skip("weder Edge noch Chrome installiert")
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
    from make_phantom_demo import demo
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=400.0, data_dir=tmp_path / "data")
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning", timeout_graceful_shutdown=2))
    th = threading.Thread(target=server.run, kwargs={"sockets": [s]}, daemon=True)
    th.start()
    base = f"http://127.0.0.1:{s.getsockname()[1]}"
    res, errors = {}, []
    try:
        _until(lambda: server.started)
        bnd = "----hp"
        form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"root\"\r\n\r\ngcodes\r\n--{bnd}\r\nContent-Disposition: form-data; "
                f"name=\"file\"; filename=\"hp.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + demo(12).encode() + f"\r\n--{bnd}--\r\n".encode()
        urllib.request.urlopen(urllib.request.Request(base + "/server/files/upload", data=form,
                                                      headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=60).read()
        urllib.request.urlopen(urllib.request.Request(base + "/printer/print/start?filename=hp.gcode", data=b"", method="POST"), timeout=30).read()
        import json
        _until(lambda: json.loads(urllib.request.urlopen(base + "/phantom/live", timeout=10).read())["state"] == "complete", 300)
        with sync.sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=camrender.browser_exe(), headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            for name, q in (("sofort", "?ansicht=bett&soft=0&lodsofort=1"), ("haeppchen", "?ansicht=bett&soft=0")):
                pg = b.new_page(viewport={"width": 600, "height": 400})
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.goto(base + "/" + q)
                pg.wait_for_function("window.d5x && window.d5x.ready() && window.d5x.lodBusy() === 0 && window.d5x.lod()", timeout=120000)
                res[name] = pg.evaluate("({lod: window.d5x.lod(), part: window.d5x.part()})")
                pg.close()
            b.close()
    finally:
        server.should_exit = True
        th.join(10)
    assert not errors, errors
    assert res["haeppchen"]["part"]["merged"] == res["sofort"]["part"]["merged"]
    assert res["haeppchen"]["lod"]["block_ms"] <= 60, res          # 8-ms-Häppchen (+ Ausreißer der Test-Maschine)
