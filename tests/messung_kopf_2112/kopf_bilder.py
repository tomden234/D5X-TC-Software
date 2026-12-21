"""Ansicht "Kopf" mit MAJORASMASK-artigem Druck (maske2.gcode): vorher (?lod=kurz, Sehnen-Grobkopie) gegen nachher
(?lod=form, formtreue Grobkopie wie mit Grafikkarte). Bilder während die Kamera mitfährt, Bildzeiten, Zeilen."""
import json, sys, time, urllib.request
from playwright.sync_api import sync_playwright
BASE = "http://127.0.0.1:7201"; GC = sys.argv[1]; FR = float(sys.argv[2]); OUT = sys.argv[3]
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
dur = get("/phantom/live")["duration"]; TSEEK = float(__import__("os").environ.get("TSEEK", "0")) or dur * FR
for _ in range(30):
    try: post(f"/phantom/seek?t={dur*FR:.1f}"); break
    except Exception: time.sleep(1)
post("/phantom/speed?x=1")
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for name, qs in (("vorher", "lod=kurz"), ("nachher", "lod=form")):
        pg = b.new_page(viewport={"width": 1366, "height": 768}, device_scale_factor=2); errs = []
        pg.on("pageerror", lambda e: errs.append(str(e)[:300]))
        pg.goto(BASE + "/?ansicht=kopf&" + qs); pg.wait_for_function("window.d5x && window.d5x.ready()", timeout=300000)
        time.sleep(3); post(f"/phantom/seek?t={TSEEK:.1f}"); time.sleep(2)
        for _ in range(240):
            st = pg.evaluate("window.d5x.step() || ''")
            if st.startswith("Drucken"): break
            time.sleep(0.5)
        time.sleep(3)
        d = pg.evaluate("""s => new Promise(ok => { const a = []; let p = performance.now(); const t0 = p;
            function f(t) { a.push(t - p); p = t; if (t - t0 < s*1000) requestAnimationFrame(f); else ok(a); } requestAnimationFrame(f); })""", 6)
        d.sort()
        pg.screenshot(path=f"{OUT}/kopf_{name}.png"); st = pg.evaluate("window.d5x.step() || ''")
        res[name] = {"lod": pg.evaluate("window.d5x.lod()"), "linien": pg.evaluate("window.d5x.lines()"), "bild_ms_p50": round(d[len(d)//2], 1), "bild_ms_max": round(d[-1], 1), "bilder_s": round(len(d) / 6, 1), "schritt": st, "fehler": errs}
        print(name, json.dumps(res[name]), flush=True)
        pg.close()
    b.close()
json.dump(res, open(f"{OUT}/kopf_messung.json", "w"), indent=1)
