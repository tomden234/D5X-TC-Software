"""Twin mit großem Projekt: Laden, Speicher, Bilder/s bei 1/5/20/100x, gezeichnete Linien, Zeitleiste."""
import json, os, sys, time, urllib.request
from playwright.sync_api import sync_playwright
BASE = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:7200"
OUT = sys.argv[2] if len(sys.argv) > 2 else "/home/user/gross/mess.json"
GC = sys.argv[3] if len(sys.argv) > 3 else "/home/user/gross/gross.gcode"
def post(path):
    r = urllib.request.Request(BASE + path, method="POST", data=b""); return json.loads(urllib.request.urlopen(r, timeout=60).read())
def get(path): return json.loads(urllib.request.urlopen(BASE + path, timeout=60).read())
res = {}
# Auftrag hochladen und starten
data = open(GC, "rb").read(); bnd = "XxBOUNDxX"
body = (f"--{bnd}\r\nContent-Disposition: form-data; name=\"print\"\r\n\r\ntrue\r\n--{bnd}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"gross.gcode\"\r\nContent-Type: application/octet-stream\r\n\r\n").encode() + data + f"\r\n--{bnd}--\r\n".encode()
t0 = time.time()
urllib.request.urlopen(urllib.request.Request(BASE + "/server/files/upload", data=body, headers={"Content-Type": "multipart/form-data; boundary=" + bnd}), timeout=300).read()
while True:
    L = get("/phantom/live")
    if L.get("key"): break
    if time.time() - t0 > 600: raise SystemExit("kein Ablauf")
    time.sleep(0.5)
res["server_bis_ablauf_s"] = round(time.time() - t0, 1)
print("server", res, flush=True)
post("/phantom/speed?x=1")
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--enable-precise-memory-info"])
    pg = b.new_page(viewport={"width": 1366, "height": 768})
    errs = []; pg.on("pageerror", lambda e: errs.append(str(e)[:300])); pg.on("console", lambda m: m.type == "error" and errs.append(m.text[:300]))
    t1 = time.time(); pg.goto(BASE + "/?ansicht=auto")
    try:
        pg.wait_for_function("window.d5x && window.d5x.ready()", timeout=300000)
        res["seite_bis_bereit_s"] = round(time.time() - t1, 1)
    except Exception as e:
        res["seite_bis_bereit_s"] = None; res["bereit_fehler"] = str(e)[:200]
    time.sleep(5)
    res["js_heap_mb"] = pg.evaluate("performance.memory ? Math.round(performance.memory.usedJSHeapSize/1e6) : null")
    dur = get("/phantom/live")["duration"]; FR = float(os.environ.get("FR", "0.5"))
    post(f"/phantom/seek?t={dur*FR:.1f}"); time.sleep(6); res["seek_frac"] = FR
    for x in (1, 5, 20, 100):
        post(f"/phantom/speed?x={x}"); time.sleep(4)
        c0 = pg.evaluate("window.d5x.time()"); w0 = time.time()
        d = pg.evaluate("""() => new Promise(ok => { const a = []; let p = performance.now(); const t0 = p;
            function f(t) { a.push(t - p); p = t; if (t - t0 < 10000) requestAnimationFrame(f); else ok(a); } requestAnimationFrame(f); })""")
        c1 = pg.evaluate("window.d5x.time()"); w1 = time.time()
        d.sort(); n = len(d)
        res[f"x{x}"] = {"bilder_s": round(n / 10, 1), "bildzeit_p50_ms": round(d[n // 2], 1), "bildzeit_p95_ms": round(d[int(n * .95)], 1),
                        "bildzeit_max_ms": round(d[-1], 1), "bilder_ueber_100ms": sum(1 for v in d if v > 100),
                        "tempo_echt": round((c1 - c0) / (w1 - w0), 2), "tempo_soll": x}
        print(x, res[f"x{x}"], flush=True)
    # Zeitleiste: Pixel der farbigen Leiste
    res["zeitleiste"] = pg.evaluate("""(() => { const c = document.getElementById('scrub'); if (!c) return 'fehlt';
        const r = c.getBoundingClientRect(); return {breite: r.width, hoehe: r.height, kinder: c.querySelectorAll('*').length, sichtbar: r.height > 0}; })()""")
    pg.screenshot(path=OUT.replace(".json", ".png"))
    res["js_heap_mb_ende"] = pg.evaluate("performance.memory ? Math.round(performance.memory.usedJSHeapSize/1e6) : null")
    res["fehler"] = errs[:10]
    b.close()
post("/phantom/stop")
json.dump(res, open(OUT, "w"), indent=1, ensure_ascii=False); print(json.dumps(res, ensure_ascii=False))
