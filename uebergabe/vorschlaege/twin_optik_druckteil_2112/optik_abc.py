"""Optik-Vorschläge A/B/C: alle Varianten an derselben, angehaltenen Stelle; Nahbild, halbnah, Bildzeiten ruhend/gleitend."""
import json, sys, time, urllib.request
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:7200"; GC = sys.argv[1]; FR = float(sys.argv[2]); OUT = "/home/user/optik/abc/"
def post(p): return json.loads(urllib.request.urlopen(urllib.request.Request(BASE + p, method="POST", data=b""), timeout=60).read())
def get(p): return json.loads(urllib.request.urlopen(BASE + p, timeout=60).read())
if "--neu" in sys.argv:
    try: post("/phantom/stop")
    except Exception: pass
    data = open(GC, "rb").read(); bnd = "XxB"
    body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"maske.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
    urllib.request.urlopen(urllib.request.Request(BASE + "/server/files/upload", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + bnd}), timeout=300).read()
    t0 = time.time()
    while get("/phantom/live").get("state") not in ("druckt", "wartet", "printing"):
        if time.time() - t0 > 300: break
        time.sleep(0.5)
dur = get("/phantom/live")["duration"]
for _ in range(30):
    try: post(f"/phantom/seek?t={dur*FR:.1f}"); break
    except Exception: time.sleep(1)
time.sleep(2); post("/phantom/pause")
def frames(pg, sec):
    d = pg.evaluate("""s => new Promise(ok => { const a = []; let p = performance.now(); const t0 = p;
        function f(t) { a.push(t - p); p = t; if (t - t0 < s*1000) requestAnimationFrame(f); else ok(a); } requestAnimationFrame(f); })""", sec)
    d.sort(); return {"p50": round(d[len(d)//2], 1), "max": round(d[-1], 1), "bilder_s": round(len(d) / sec, 1)}
KAMS = {"nah": "0,0,40,110,-1.2,0.5", "halb": "0,0,40,260,-1.0,0.45"}
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for v, qs in (("heute", ""), ("a", "&optik=a"), ("b", "&optik=b"), ("c", "&optik=c")):
        r = {}
        for kn, kam in KAMS.items():
            pg = b.new_page(viewport={"width": 1600, "height": 900}, device_scale_factor=2); errs = []
            pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
            pg.goto(BASE + "/?ansicht=bett" + qs + "&kam=" + kam); pg.wait_for_function("window.d5x && window.d5x.ready()", timeout=300000)
            time.sleep(12)
            pg.screenshot(path=OUT + f"{v}_{kn}.png", clip={"x": 0, "y": 42, "width": 1228, "height": 800})
            if kn == "halb":
                r["ruhe"] = frames(pg, 3)
                pg.evaluate("window.d5x.view('prozess')"); time.sleep(0.2); r["gleitet"] = frames(pg, 2)
                r["fest"] = pg.evaluate("window.d5x.fixed ? window.d5x.fixed() : null")
            r["fehler_" + kn] = errs; pg.close()
        res[v] = r; print(v, json.dumps(r), flush=True)
    b.close()
post("/phantom/resume")
json.dump(res, open(OUT + "messung.json", "w"), indent=1)
