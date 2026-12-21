"""App-Live-Daten: Zeitpunkt, an dem jede Änderung über den App-WebSocket ankommt, gegen direktes Abfragen bei Moonraker."""
import json, sys, time, threading, urllib.request
def norm(v):
    try: return json.dumps(round(float(v), 4))
    except (TypeError, ValueError): return json.dumps(v)
from playwright.sync_api import sync_playwright
M = "http://127.0.0.1:80"
F = {"Fortschritt": ("virtual_sdcard", "progress"), "Dateiposition": ("virtual_sdcard", "file_position"), "Status": ("print_stats", "state"),
     "Düse Ist": ("extruder", "temperature"), "Düse Soll": ("extruder", "target"), "Bett Ist": ("heater_bed", "temperature"),
     "Werkzeug": ("d5x_kinematics", "tool"), "Tempo": ("gcode_move", "speed_factor"), "Schicht": ("print_stats", "info"),
     "Druckdauer": ("print_stats", "print_duration"), "Meldung": ("display_status", "message"), "Pause (Sofort-Weg)": ("d5x_instant", "hold"),
     "Licht Kammer": ("output_pin light_chamber", "value")}
q = "&".join(sorted({o.replace(" ", "%20") for o, _ in F.values()}))
http = {k: [] for k in F}; stop = False
def poll():
    last = {}
    while not stop:
        t = time.time()
        try: s = json.loads(urllib.request.urlopen(M + "/printer/objects/query?" + q, timeout=3).read())["result"]["status"]
        except Exception: time.sleep(0.2); continue
        for k, (o, f) in F.items():
            v = norm((s.get(o) or {}).get(f))
            if last.get(k) != v: last[k] = v; http[k].append((t, v))
        time.sleep(0.1)
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 60
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome")
    pg = b.new_context(viewport={"width": 412, "height": 915}).new_page()
    pg.add_init_script("""(() => { window._ws = []; const W = window.WebSocket; window.WebSocket = function(u, pr) { const ws = new W(u, pr);
      ws.addEventListener('message', ev => { try { const m = JSON.parse(ev.data); if (m.method === 'notify_status_update') window._ws.push([Date.now() / 1000, m.params[0]]);
        else if (m.result && m.result.status) window._ws.push([Date.now() / 1000, m.result.status]); } catch (e) {} }); return ws; }; window.WebSocket.prototype = W.prototype; })();""")
    pg.goto("http://127.0.0.1:8766/dtc/"); time.sleep(4)
    th = threading.Thread(target=poll); th.start()
    def g(c):
        threading.Thread(target=lambda: urllib.request.urlopen(urllib.request.Request(M + "/printer/gcode/script?script=" + c, method="POST", data=b""), timeout=120), daemon=True).start()
    def post(pfad):
        threading.Thread(target=lambda: urllib.request.urlopen(urllib.request.Request(M + pfad, method="POST", data=b""), timeout=120), daemon=True).start()
    schritte = [("LICHT_UMSCHALTEN", None), ("SET_PRINT_STATS_INFO%20TOTAL_LAYER=40%20CURRENT_LAYER=5", None), ("M117%20Messung%20App", None),
                ("M220%20S150", None), (None, "/printer/print/pause"), (None, "/printer/print/resume"), ("LICHT_UMSCHALTEN", None),
                ("SET_PRINT_STATS_INFO%20CURRENT_LAYER=6", None), ("LICHT%20KANAL=kammer%20WERT=0.8", None), ("M220%20S100", None)]
    for c, pf in schritte:
        g(c) if c else post(pf)
        time.sleep(DUR / len(schritte))
    stop = True; th.join()
    ws = pg.evaluate("window._ws"); b.close()
threading.Thread(target=lambda: urllib.request.urlopen(urllib.request.Request(M + "/printer/gcode/script?script=M220%20S100", method="POST", data=b""), timeout=120), daemon=True).start()
app = {k: [] for k in F}; cur = {}
for t, d in ws:
    for k, (o, f) in F.items():
        if o in d and f in d[o]:
            cur.setdefault(o, {})[f] = d[o][f]; app[k].append((t, norm(d[o][f])))
res = {}
for k in F:
    lags = []
    for t, v in http[k][1:]:
        hit = [ta for ta, va in app[k] if va == v and ta >= t - 1.0]
        if hit: lags.append(round(hit[0] - t, 2))
    res[k] = {"quelle": "%s.%s" % F[k], "aenderungen_klipper": max(0, len(http[k]) - 1), "in_app": len(lags), "verzoegerung_s_median": sorted(lags)[len(lags) // 2] if lags else None,
              "abonniert": bool(app[k]) or any(F[k][0] in d for _, d in ws)}
    print(k, json.dumps(res[k], ensure_ascii=False))
json.dump(res, open(sys.argv[2] if len(sys.argv) > 2 else "/home/user/appbild/live_messung.json", "w"), indent=1, ensure_ascii=False)
