"""Klipper-Sim: Druck starten, beim Aufheizen der Duese (M109) ueber Moonraker abbrechen (wie Slicer/Mainsail)."""

import json
import sys
import time
import urllib.request

MR = "http://127.0.0.1:80"


def get(p):
    return json.loads(urllib.request.urlopen(MR + p, timeout=10).read())


def post(p, to=120):
    t = time.time()
    urllib.request.urlopen(
        urllib.request.Request(MR + p, method="POST", data=b""), timeout=to
    ).read()
    return time.time() - t


res = []
for phase in sys.argv[1:] or ["m109"]:
    post("/printer/print/start?filename=DTC_Test_Benchy_3Lagen.gcode")
    t0 = time.time()
    while True:
        s = get("/printer/objects/query?extruder&print_stats&heater_bed")[
            "result"
        ]["status"]
        if phase == "m109" and s["extruder"]["target"] > 0:
            break
        if (
            phase == "m190"
            and s["heater_bed"]["target"] > 0
            and time.time() - t0 > 20
        ):
            break
        if time.time() - t0 > 400:
            raise SystemExit("Phase nicht erreicht")
        time.sleep(0.5)
    time.sleep(5)
    tc = time.time()
    try:
        antwort = round(post("/printer/print/cancel", 120), 2)
    except Exception as e:
        antwort = "keine Antwort in 120 s"
    while (
        get("/printer/objects/query?print_stats")["result"]["status"][
            "print_stats"
        ]["state"]
        == "printing"
        and time.time() - tc < 300
    ):
        time.sleep(0.2)
    r = {
        "phase": phase,
        "antwort_s": antwort,
        "bis_abgebrochen_s": round(time.time() - tc, 2),
        "zustand": get("/printer/objects/query?print_stats")["result"][
            "status"
        ]["print_stats"]["state"],
    }
    print(r, flush=True)
    res.append(r)
    time.sleep(8)
json.dump(res, open("/home/user/temp/abbruch_klipper.json", "w"), indent=1)
