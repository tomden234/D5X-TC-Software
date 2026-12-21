"""Druck starten, abbrechen, wieder starten: wie lange bis der nächste Start geht (Phantom-Twin)."""
import json, time, urllib.request, urllib.error, sys
B = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:7200"
NAME = sys.argv[2] if len(sys.argv) > 2 else "gross.gcode"
def post(p):
    try: urllib.request.urlopen(urllib.request.Request(B + p, method="POST", data=b""), timeout=60).read(); return 200
    except urllib.error.HTTPError as e: return e.code
def get(p): return json.loads(urllib.request.urlopen(B + p, timeout=60).read())
def jobstate(): j = get("/phantom/live").get("job"); return j and j.get("state")
res = []
for fall, warte in [("abbruch_in_pruefung", 2.0), ("abbruch_beim_drucken", None), ("abbruch_in_pruefung", 2.0), ("abbruch_beim_drucken", None)]:
    t = time.time()
    while post(f"/printer/print/start?filename={NAME}") != 200:
        if time.time() - t > 300: raise SystemExit("Start geht nicht")
        time.sleep(0.2)
    if warte is None:
        while jobstate() not in ("druckt", "wartet"): time.sleep(0.2)
        time.sleep(3)
    else:
        time.sleep(warte)
    st0 = jobstate(); t0 = time.time(); post("/printer/print/cancel"); t_ok = time.time() - t0
    while get("/phantom/live")["state"] == "printing": time.sleep(0.05)
    t_state = time.time() - t0
    # wie lange bis ein neuer Start angenommen wird
    while post(f"/printer/print/start?filename={NAME}") != 200:
        if time.time() - t0 > 300: break
        time.sleep(0.1)
    t_next = time.time() - t0
    post("/phantom/stop")
    while jobstate() not in ("abgebrochen", None) and time.time() - t0 < 400: time.sleep(0.2)
    r = {"fall": fall, "zustand_beim_abbruch": st0, "antwort_s": round(t_ok, 2), "bis_nicht_mehr_druckt_s": round(t_state, 2), "bis_neuer_start_geht_s": round(t_next, 2)}
    print(r, flush=True); res.append(r)
    time.sleep(2)
json.dump(res, open(sys.argv[3] if len(sys.argv) > 3 else "/home/user/gross/abbruch.json", "w"), indent=1, ensure_ascii=False)
