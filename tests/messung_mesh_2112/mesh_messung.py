"""Gedrucktes als festes GPU-Objekt: Messung mit 0,2 / 1 / 2 / 5 Mio. Linien (Tom 21.12. 17:58, Issue 43).

Ablauf: kleiner Druck im Phantom (Benchy 3 Lagen) läuft; die Seite bekommt statt dessen Werkzeugweg einen künstlichen
mit N Linien (synth.py, alle schon „gedruckt“). Gemessen: Laden/Hochladen, einmaliges Zusammenfassen, Bildzeit bei
stehender und bei drehender Kamera (Maus zieht), JS-Speicher vorher/nachher (Leck), Linienpuffer auf der Karte.

Aufruf: python mesh_messung.py BASIS GCODE AUS [N ...] [--gpu]
  --gpu: Chrome mit der echten Grafikkarte (für Toms Laptop/RTX); ohne: SwiftShader (Cloud, kein GPU) mit ?soft=0,
  damit derselbe Weg wie mit Grafikkarte läuft.
"""
import json, os, sys, time, urllib.request
import numpy as np
from playwright.sync_api import sync_playwright
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import synth

BASE, GC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
NS = [int(float(a)) for a in sys.argv[4:] if not a.startswith("--")] or [200_000, 1_000_000, 2_000_000, 5_000_000]
GPU = "--gpu" in sys.argv
VORHER = "--vorher" in sys.argv      # the way before (picture cache, coarse copy while moving) for comparison
def post(p): return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + p, method="POST", data=b""), timeout=60).read() or b"{}")
def get(p): return json.loads(urllib.request.urlopen(BASE + p, timeout=60).read())

# The synthetic toolpath comes from a small server of its own (a redirect): handing 160 MB through Playwright's route
# (base64 over the DevTools connection) closed the page at 5 million lines, a problem of the measurement, not of the page.
import http.server, threading, tempfile
SYN = tempfile.mkdtemp()
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=SYN, **k)
    def end_headers(self): self.send_header("Access-Control-Allow-Origin", "*"); super().end_headers()
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
SYN_URL = f"http://127.0.0.1:{srv.server_address[1]}"
for n in NS: synth.toolpath(n).tofile(f"{SYN}/s{n}.bin")      # before the job starts (5 million lines take a while)
try: post("/phantom/speed?x=50"); post("/phantom/stop")      # fast, so the stop sequence of an old job ends quickly
except Exception: pass
print("Werkzeugwege erzeugt, Druck wird gestartet", flush=True)
t0 = time.time()
while get("/phantom/live").get("state") in ("druckt", "printing", "wartet", "paused") and time.time() - t0 < 120: time.sleep(0.5)
data = open(GC, "rb").read(); bnd = "XxB"
body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"mesh_test.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
urllib.request.urlopen(urllib.request.Request(BASE + "/server/files/upload", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + bnd}), timeout=300).read()
t0 = time.time()
while get("/phantom/live").get("state") not in ("druckt", "printing"):
    if time.time() - t0 > 300: break
    time.sleep(0.5)
print("Druck läuft", flush=True)
live = get("/phantom/live"); post(f"/phantom/seek?t={live['duration'] * 0.6:.1f}"); post("/phantom/speed?x=0.01")   # the job must not end during a long measurement (a pause would run the pause sequence)

def frames(pg, sec, orbit):
    js = """([s, orbit]) => new Promise(ok => { const a = []; let p = performance.now(); const t0 = p; const c = document.getElementById('c');
      const r = c.getBoundingClientRect(), x = r.left + r.width / 2, y = r.top + r.height / 2; let k = 0;
      if (orbit) c.dispatchEvent(new PointerEvent('pointerdown', {clientX: x, clientY: y, button: 0, buttons: 1, pointerId: 1, bubbles: true}));
      function f(t) { a.push(t - p); p = t; k++;
        if (orbit) c.dispatchEvent(new PointerEvent('pointermove', {clientX: x + 3 * k, clientY: y + Math.sin(k / 9) * 20, buttons: 1, pointerId: 1, bubbles: true}));
        if (t - t0 < s * 1000 || a.length < 4) requestAnimationFrame(f);
        else { if (orbit) c.dispatchEvent(new PointerEvent('pointerup', {clientX: x, clientY: y, pointerId: 1, bubbles: true})); ok(a.slice(1)); } }
      requestAnimationFrame(f); })"""
    d = sorted(pg.evaluate(js, [sec, orbit]))
    return {"p50_ms": round(d[len(d) // 2], 1), "p95_ms": round(d[int(len(d) * 0.95)], 1), "max_ms": round(d[-1], 1), "bilder": len(d)}

res = {"gpu": GPU, "hinweis": "Toms Laptop nur 100-W-Netzteil" if GPU else "Cloud ohne Grafikkarte (SwiftShader), Weg wie mit Grafikkarte (?soft=0)", "messungen": []}
args = [] if GPU else ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=args + ["--enable-precise-memory-info", "--js-flags=--expose-gc"], headless=not GPU)
    for n in NS:
        pg = b.new_page(viewport={"width": 1366, "height": 768}); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        url = f"{SYN_URL}/s{n}.bin"         # (a lambda with n=n got Playwright's request object as n)
        pg.route("**/phantom/toolpath*", lambda r, *_: r.fulfill(status=302, headers={"Location": url, "Access-Control-Allow-Origin": "*"}))
        t0 = time.time()
        pg.goto(BASE + "/?ansicht=bett" + ("" if GPU else "&soft=0") + ("&fest=0" if VORHER else ""))
        pg.wait_for_function(f"window.d5x && window.d5x.ready() && window.d5x.part().rows === {n}", timeout=900000)
        t_load = time.time() - t0
        time.sleep(2)
        info = pg.evaluate("({part: window.d5x.part(), lod: window.d5x.lod(), fixed: window.d5x.fixed(), optik: window.d5x.optik(), q: window.d5x.quality()})")
        gc = lambda: pg.evaluate("(window.gc && gc(), performance.memory.usedJSHeapSize)")
        sec = 6 if n <= 1_000_000 or GPU else 4
        stand = frames(pg, sec, False); mem0 = gc()
        dreh = frames(pg, sec, True); mem1 = gc()
        dreh2 = frames(pg, sec, True); nach = frames(pg, 3, False); mem2 = gc()
        lines = pg.evaluate("window.d5x.lines()")
        pg.screenshot(path=f"{OUT}/mesh_{n // 1000}k{'_vorher' if VORHER else ''}.png")
        m = {"linien": n, "zeilen_auf_karte": info["part"]["merged"], "puffer_mb": round(info["part"]["bytes"] / 1e6, 1), "laden_s": round(t_load, 1),
             "hochladen_ms": info["part"]["ms"]["upload"], "zusammenfassen_ms": info["lod"]["ms"] if info["lod"] else 0,
             "gezeichnete_zeilen": lines, "bild_stehend": stand, "bild_drehend": dreh, "bild_drehend_2": dreh2, "bild_nach_loslassen": nach,
             "js_heap_mb": [round(x / 1e6, 1) for x in (mem0, mem1, mem2)], "fest": info["fixed"], "optik": info["optik"], "quality": info["q"], "fehler": errs}
        res["messungen"].append(m); print(json.dumps(m, ensure_ascii=False), flush=True)
        pg.close()
    b.close()
json.dump(res, open(f"{OUT}/mesh_messung{'_gpu' if GPU else ''}{'_vorher' if VORHER else ''}.json", "w"), indent=1, ensure_ascii=False)
