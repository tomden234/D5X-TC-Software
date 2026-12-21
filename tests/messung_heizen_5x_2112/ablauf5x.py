"""Toms Ablauf (21.12. 15:10): großes Projekt in die Klipper-Sim, Druck starten, im Aufheizen auf 5x, weiter bis in den Druck.
Misst: Bildintervalle der Twin-Seite (8766), Temperaturen, Tempo-Faktor, gezeichnete Linien, Zeit bis zur ersten Linie."""
import json, sys, threading, time, urllib.request
from playwright.sync_api import sync_playwright
TW = "http://127.0.0.1:8766"; M = "http://127.0.0.1:80"; GC = sys.argv[1]; OUT = sys.argv[2]; DUR = float(sys.argv[3]) if len(sys.argv) > 3 else 240
def get(u): return json.loads(urllib.request.urlopen(u, timeout=10).read())
def post(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, method="POST", data=b""), timeout=30).read())
def temps():
    s = get(M + "/printer/objects/query?extruder=temperature,target&heater_bed=temperature,target&print_stats=state&gcode_move=speed_factor")["result"]["status"]
    return s
try: post(M + "/printer/print/cancel")
except Exception: pass
time.sleep(3); post(M + "/printer/gcode/script?script=M104%20S0%0AM140%20S0")
while temps()["extruder"]["temperature"] > 40: open("/tmp/d5x_heat_x", "w").write("50"); time.sleep(1)
import os; os.path.exists("/tmp/d5x_heat_x") and os.remove("/tmp/d5x_heat_x")
post(TW + "/phantom/speed?x=1")
data = open(GC, "rb").read(); bnd = "XxB"
body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"gross.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
res = {"rows": []}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    pg = b.new_page(viewport={"width": 1366, "height": 768}); errs = []
    pg.on("pageerror", lambda e: errs.append(str(e)[:200]))
    pg.goto(TW + "/?ansicht=auto"); time.sleep(5)
    pg.evaluate("""() => { window._fr = []; let p = performance.now(); function f(t) { window._fr.push([t, t - p]); p = t; requestAnimationFrame(f); } requestAnimationFrame(f); }""")
    t0 = time.time()
    urllib.request.urlopen(urllib.request.Request(M + "/server/files/upload", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + bnd}), timeout=300).read()
    res["upload_s"] = round(time.time() - t0, 1); switched = None; first_line = None
    while time.time() - t0 < DUR:
        s = temps(); e, bd = s["extruder"], s["heater_bed"]
        lines = pg.evaluate("window.d5x ? window.d5x.lines() : 0")
        if switched is None and e["target"] > 0 and e["temperature"] < e["target"] - 30:
            post(TW + "/phantom/speed?x=5"); switched = round(time.time() - t0, 1); res["umgeschaltet_s"] = switched
        if first_line is None and lines > 0 and s["print_stats"]["state"] == "printing":
            first_line = round(time.time() - t0, 1); res["erste_linie_s"] = first_line
        hx = open("/tmp/d5x_heat_x").read().strip() if os.path.exists("/tmp/d5x_heat_x") else "1"
        res["rows"].append([round(time.time() - t0, 1), e["temperature"], e["target"], bd["temperature"], bd["target"], lines, s["gcode_move"]["speed_factor"], hx, s["print_stats"]["state"]])
        time.sleep(1)
    fr = pg.evaluate("window._fr"); b.close()
iv = sorted(x[1] for x in fr[1:]); n = len(iv)
res["bilder"] = {"n": n, "p50_ms": round(iv[n//2], 1), "p95_ms": round(iv[int(n*.95)], 1), "max_ms": round(iv[-1], 1), "ueber_250ms": sum(1 for v in iv if v > 250)}
res["bildzeiten"] = [[round(t / 1000, 2), round(d, 1)] for t, d in fr[1::3]]
res["fehler"] = errs
post(M + "/printer/print/cancel")
json.dump(res, open(OUT, "w")); print(json.dumps({k: v for k, v in res.items() if k not in ("rows", "bildzeiten")}))
