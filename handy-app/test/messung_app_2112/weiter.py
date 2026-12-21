"""Fortsetzen nach Pause in der Cloud-Simulation (Klipper-Sim, App über den Twin :8766/dtc/): Knopftext und Bild alle 3 s
vom Druck auf „Fortsetzen“ bis der Drucker wieder druckt. Nur Simulation."""
import json, sys, time, urllib.request
from playwright.sync_api import sync_playwright
MR = "http://127.0.0.1"; OUT = sys.argv[1] if len(sys.argv) > 1 else "."
def q(o): return json.loads(urllib.request.urlopen(f"{MR}/printer/objects/query?{o}", timeout=10).read())["result"]["status"]
def post(p): return urllib.request.urlopen(urllib.request.Request(MR + p, method="POST", data=b""), timeout=60).read()
post("/printer/print/start?filename=DTC_Test_Benchy_3Lagen.gcode")
t0 = time.time()
while True:   # warten bis der Start fertig ist und wirklich gedruckt wird
    st = q("print_stats=state,info&extruder=temperature")
    if st["print_stats"]["state"] == "printing" and (st["print_stats"]["info"] or {}).get("current_layer") and st["extruder"]["temperature"] > 200: break
    if time.time() - t0 > 600: sys.exit("Start dauert zu lange")
    time.sleep(2)
print("druckt nach", round(time.time() - t0), "s", flush=True)
rows = []
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_page(viewport={"width": 412, "height": 915}, device_scale_factor=2)
    pg.goto("http://127.0.0.1:8766/dtc/"); time.sleep(5)
    pg.click("#pause"); print("Pause gedrückt", flush=True)
    pg.wait_for_function("document.querySelector('#pause').textContent.includes('Fortsetzen')", timeout=300000)
    time.sleep(20)
    pg.screenshot(path=f"{OUT}/weiter_0_pause.png")
    t1 = time.time(); pg.click("#pause")
    k = 0
    while time.time() - t1 < 240:
        time.sleep(3); k += 1
        txt = pg.inner_text("#pause"); e = q("extruder=temperature,target&print_stats=state")
        rows.append({"s": round(time.time() - t1, 1), "knopf": txt, "duese": round(e["extruder"]["temperature"], 1), "soll": e["extruder"]["target"], "zustand": e["print_stats"]["state"]})
        print(json.dumps(rows[-1], ensure_ascii=False), flush=True)
        if k in (1, 4, 8) or "Fortsetzen" in txt and k % 3 == 0: pg.screenshot(path=f"{OUT}/weiter_{k:02d}.png")
        if txt.strip() == "Pause" and e["print_stats"]["state"] == "printing": pg.screenshot(path=f"{OUT}/weiter_ende.png"); break
    b.close()
post("/printer/print/cancel")
json.dump(rows, open(f"{OUT}/weiter_messung.json", "w"), ensure_ascii=False, indent=1)
