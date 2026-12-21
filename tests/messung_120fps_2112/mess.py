import json, os, sys, time, subprocess
from playwright.sync_api import sync_playwright
HZ = os.sysconf('SC_CLK_TCK')
def chrome_cpu():
    tot = 0
    for pid in os.listdir('/proc'):
        if not pid.isdigit(): continue
        try:
            cmd = open(f'/proc/{pid}/cmdline','rb').read()
            if b'chrome' not in cmd: continue
            st = open(f'/proc/{pid}/stat').read().rsplit(')',1)[1].split()
            tot += int(st[11]) + int(st[12])
        except Exception: pass
    return tot / HZ
res = {}
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--disable-gpu-vsync", "--disable-frame-rate-limit", "--use-angle=swiftshader", "--enable-unsafe-swiftshader"])
    for name, q in [("vorher_ohne_grenze", "?fps=0"), ("nachher_120", ""), ("nachher_60_schirm", "?fps=60")]:
        pg = b.new_page(viewport={"width": 1366, "height": 768})
        pg.goto("http://127.0.0.1:7125/" + q + ("&" if q else "?") + "ansicht=auto")
        pg.wait_for_function("window.d5x && window.d5x.quality().triangles > 0", timeout=240000)
        time.sleep(8)
        fs = []; c0 = chrome_cpu(); t0 = time.time()
        for _ in range(20):
            time.sleep(1); fs.append(float(pg.eval_on_selector('#fps', 'e => e.dataset.f || 0')))
        c1 = chrome_cpu(); t1 = time.time()
        res[name] = {"fps_mittel": round(sum(fs)/len(fs), 1), "fps_min": round(min(fs), 1), "fps_max": round(max(fs), 1),
                     "cpu_kerne": round((c1 - c0) / (t1 - t0), 2), "quality": pg.evaluate("window.d5x.quality()")}
        print(name, res[name], flush=True)
        pg.close()
    b.close()
json.dump(res, open("/home/user/twfps/mess.json", "w"), indent=1)
