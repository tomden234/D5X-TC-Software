"""Messung Laden in Teilen: Zeit bis Bahnen (key), Zeitleiste (tl_key), ganze Datei; längste Antwortzeit /phantom/live."""
import json, sys, time, urllib.request
port, label, mode = int(sys.argv[1]), sys.argv[2], sys.argv[3]
B = f"http://127.0.0.1:{port}"
def get(p, t=30):
    with urllib.request.urlopen(B + p, timeout=t) as r: return r.read()
def post(u, t=60):
    with urllib.request.urlopen(urllib.request.Request(u, method="POST", data=b""), timeout=t) as r: return r.read()
out = {"label": label, "mode": mode}
if mode == "replay":
    t0 = time.time(); r = json.loads(post(B + "/phantom/replay?name=maske.gcode&x=20")); out["replay_antwort_s"] = round(time.time() - t0, 2)
    out["teil"] = r.get("part")
    worst, first_tl, full = 0, None, None
    while time.time() - t0 < 40:
        a = time.time(); s = json.loads(get("/phantom/live")); d = time.time() - a; worst = max(worst, d)
        k = s.get("key") or ""
        if k and first_tl is None:
            get("/phantom/timeline?key=" + urllib.parse.quote(k)); first_tl = time.time() - t0
        if k and not k.endswith("#teil") and full is None: full = time.time() - t0
        if full and time.time() - t0 > full + 2: break
        time.sleep(0.05)
    post(B + "/phantom/replay/stop")
    out.update(zeitleiste_erste_s=round(first_tl, 2), ganz_s=round(full or -1, 2), live_laengste_antwort_s=round(worst, 3))
else:
    post("http://127.0.0.1/printer/print/cancel"); time.sleep(3)
    t0 = time.time(); post("http://127.0.0.1/printer/print/start?filename=maske.gcode")
    first_key = first_tl = full_key = full_tl = None; worst = 0
    while time.time() - t0 < 60:
        a = time.time(); s = json.loads(get("/phantom/live")); d = time.time() - a; worst = max(worst, d); t = time.time() - t0
        k, tk = s.get("key") or "", s.get("tl_key") or ""
        if s.get("state") == "printing" and "druckt_s" not in out: out["druckt_s"] = round(t, 2)
        if k and first_key is None: get("/phantom/toolpath?key=" + urllib.parse.quote(k)); first_key = time.time() - t0
        if tk and first_tl is None: get("/phantom/timeline?key=" + urllib.parse.quote(tk)); first_tl = time.time() - t0
        if k and "#teil" not in k and full_key is None: full_key = t
        if tk and "#teil" not in tk and full_tl is None: full_tl = t
        if full_key and full_tl: break
        time.sleep(0.05)
    post("http://127.0.0.1/printer/print/cancel")
    out.update(bahnen_erste_s=round(first_key or -1, 2), zeitleiste_erste_s=round(first_tl or -1, 2),
               bahnen_ganz_s=round(full_key or -1, 2), zeitleiste_ganz_s=round(full_tl or -1, 2), live_laengste_antwort_s=round(worst, 3))
print(json.dumps(out, ensure_ascii=False))
