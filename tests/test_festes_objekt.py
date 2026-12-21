"""Tom 21.12. 17:57/17:58 (Issue 43): mit Grafikkarte ist das Gedruckte EIN festes Objekt auf der Karte. Drucken hängt nur
Zeilen an, eine Kamerabewegung baut nichts neu auf (kein Bild-Zwischenspeicher, keine Grobkopie), Optik A ist Standard.

Im Browser mit SwiftShader und ?soft=0 (derselbe Weg wie mit Grafikkarte). Braucht playwright + Chrome/Edge, sonst übersprungen."""
import socket
import sys
import threading
import urllib.request
from pathlib import Path

import pytest

from d5x_soak import camrender, config, phantom
from test_view_lines import _until

DRAG = """async () => { const c = document.getElementById('c'), r = c.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2;
  const ev = (t, dx) => c.dispatchEvent(new PointerEvent(t, {clientX: x + dx, clientY: y, button: 0, buttons: 1, pointerId: 1, bubbles: true}));
  try { ev('pointerdown', 0); } catch (e) {}
  const seen = [];
  for (let k = 1; k <= 12; k++) { ev('pointermove', 6 * k); await new Promise(ok => requestAnimationFrame(ok)); seen.push(window.d5x.lines()); }
  ev('pointerup', 72); return seen; }"""


def test_festes_objekt_ohne_neuaufbau(tmp_path):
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
        bnd = "----fo"
        form = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"root\"\r\n\r\ngcodes\r\n--{bnd}\r\nContent-Disposition: form-data; "
                f"name=\"file\"; filename=\"fo.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + demo(12).encode() + f"\r\n--{bnd}--\r\n".encode()
        urllib.request.urlopen(urllib.request.Request(base + "/server/files/upload", data=form,
                                                      headers={"Content-Type": f"multipart/form-data; boundary={bnd}"}), timeout=60).read()
        urllib.request.urlopen(urllib.request.Request(base + "/printer/print/start?filename=fo.gcode", data=b"", method="POST"), timeout=30).read()
        import json
        _until(lambda: json.loads(urllib.request.urlopen(base + "/phantom/live", timeout=10).read())["state"] == "complete", 300)
        with sync.sync_playwright() as pw:
            b = pw.chromium.launch(executable_path=camrender.browser_exe(), headless=True, args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
            for name, q in (("fest", "?ansicht=bett&soft=0"), ("vorher", "?ansicht=bett&soft=0&fest=0")):
                pg = b.new_page(viewport={"width": 900, "height": 560})
                pg.on("pageerror", lambda e: errors.append(str(e)))
                pg.goto(base + "/" + q)
                pg.wait_for_function("window.d5x && window.d5x.ready()", timeout=120000)
                pg.wait_for_timeout(4000)
                res[name] = {"part": pg.evaluate("window.d5x.part()"), "fixed": pg.evaluate("window.d5x.fixed()"), "optik": pg.evaluate("window.d5x.optik()"),
                             "steht": pg.evaluate("window.d5x.lines()"), "dreht": pg.evaluate(DRAG)}
                pg.wait_for_timeout(1500)
                res[name]["danach"] = pg.evaluate("window.d5x.lines()")
                pg.close()
            b.close()
    finally:
        server.should_exit = True
        th.join(timeout=15)
        app.state.shutdown()
        s.close()
    assert not [e for e in errors if "setPointerCapture" not in e], errors
    f, v = res["fest"], res["vorher"]
    assert f["fixed"] and not v["fixed"] and f["optik"] == "A"
    n, merged = f["part"]["rows"], f["part"]["merged"]
    assert n > 10000 and merged <= n                                   # zusammengefasst wird nur formtreu (test_kopf_grobkopie)
    # fest: stehend, beim Drehen und danach immer dasselbe ganze Objekt, kein Wechsel Grobkopie/Zwischenbild
    assert f["steht"] == merged and set(f["dreht"]) == {merged} and f["danach"] == merged, f
    # vorher (?fest=0): stehend kam fast alles aus dem Zwischenbild (< 1000 Zeilen live gezeichnet)
    assert v["steht"] < 1000, v
