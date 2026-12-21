"""Ruckeln beim Start (Tom 21.12. 15:14: „muss sich jedes Mal erst fangen“): vorher (?lodsofort=1) gegen nachher.
Gemessen ab dem Laden: längster Block der Seite durch das Zusammenfassen, Zeit bis zum ersten Bild mit dem Druckteil,
Bildlücken in den ersten 8 s. Aufbau wie tests/messung_mesh_2112 (künstlicher Werkzeugweg mit N Linien).

Aufruf: python start_messung.py BASIS GCODE AUS [N ...] [--gpu]
(alter Kopf der Mesh-Messung folgt)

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
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "messung_mesh_2112"))
import synth

BASE, GC, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
NS = [int(float(a)) for a in sys.argv[4:] if not a.startswith("--")] or [1_000_000, 2_000_000, 5_000_000]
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


INIT = """window.__fr = []; (function f(t){ __fr.push(t); requestAnimationFrame(f); })(0);"""
res = {"gpu": GPU, "hinweis": "Toms Laptop nur 100-W-Netzteil" if GPU else "Cloud ohne Grafikkarte (SwiftShader, ?soft=0): Bildzeiten hier vom Software-Zeichnen bestimmt, aussagekräftig ist der längste Block", "messungen": []}
args = [] if GPU else ["--use-angle=swiftshader", "--enable-unsafe-swiftshader"]
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=args, headless=not GPU)
    for n in NS:
        for name, q in (("vorher", "&lodsofort=1"), ("nachher", "")):
            pg = b.new_page(viewport={"width": 1366, "height": 768}); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:300])); pg.add_init_script(INIT)
            url = f"{SYN_URL}/s{n}.bin"
            pg.route("**/phantom/toolpath*", lambda r, *_: r.fulfill(status=302, headers={"Location": url, "Access-Control-Allow-Origin": "*"}))
            t0 = time.time(); pg.goto(BASE + "/?ansicht=bett" + ("" if GPU else "&soft=0") + q)
            pg.wait_for_function(f"window.d5x && window.d5x.ready() && window.d5x.part().rows === {n}", timeout=900000, polling=50)
            t_ready = pg.evaluate("performance.now()")
            pg.wait_for_function("window.d5x.lodBusy() === 0 && window.d5x.lod()", timeout=900000)
            time.sleep(8)
            r = pg.evaluate("({fr: __fr, lod: window.d5x.lod(), part: window.d5x.part()})")
            fr = [t for t in r["fr"] if t >= t_ready - 2000]
            gaps = sorted(b2 - a for a, b2 in zip(fr, fr[1:]))
            m = {"linien": n, "art": name, "zusammenfassen_ms": r["lod"]["ms"], "laengster_block_ms": r["lod"].get("block_ms", r["lod"]["ms"]),
                 "zusammenfassen_wand_ms": r["lod"].get("wand_ms", r["lod"]["ms"]), "zeilen": r["part"]["merged"],
                 "groesste_bildluecken_ms": [round(x) for x in gaps[-3:]], "bild_p50_ms": round(gaps[len(gaps) // 2], 1) if gaps else None, "fehler": errs}
            res["messungen"].append(m); print(json.dumps(m, ensure_ascii=False), flush=True); pg.close()
    b.close()
json.dump(res, open(f"{OUT}/start_messung{'_gpu' if GPU else ''}.json", "w"), indent=1, ensure_ascii=False)
