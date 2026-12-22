"""Maske im Klipper-Twin (Cloud-Sim, Zeitraffer): 5x, nach 15 s „Alles überspringen“, dann während des Drucks noch einmal.
Protokoll: Dateiposition, Werkzeug, Düse, Zustand, Fehler. Nur Simulation."""

import json
import sys
import time
import urllib.request

MR, TW = "http://127.0.0.1", "http://127.0.0.1:8766"
OUT = sys.argv[1]
X = float(sys.argv[2]) if len(sys.argv) > 2 else 5


def get(u):
    return json.loads(urllib.request.urlopen(u, timeout=10).read())


def post(u):
    return json.loads(
        urllib.request.urlopen(
            urllib.request.Request(u, method="POST", data=b""), timeout=30
        ).read()
        or b"{}"
    )


post(f"{MR}/printer/print/start?filename=maske.gcode")
time.sleep(2)
print("tempo", post(f"{TW}/phantom/speed?x={X:g}"), flush=True)
t0 = time.time()
rows = []
ev = []


def snap():
    s = get(
        f"{MR}/printer/objects/query?extruder=temperature,target&print_stats=state,message&virtual_sdcard=file_position&d5x_kinematics=tool"
    )["result"]
    st = s["status"]
    return {
        "t": round(time.time() - t0, 1),
        "sim": round(s["eventtime"], 1),
        "pos": st["virtual_sdcard"]["file_position"],
        "tool": st["d5x_kinematics"].get("tool"),
        "e": round(st["extruder"]["temperature"], 1),
        "es": st["extruder"]["target"],
        "st": st["print_stats"]["state"],
        "msg": st["print_stats"].get("message", ""),
    }


skipped = 0
while time.time() - t0 < 240:
    r = snap()
    rows.append(r)
    if skipped == 0 and r["t"] > 15:
        ev.append((r["t"], "skip1", post(f"{TW}/phantom/heatskip")))
        skipped = 1
    if skipped == 1 and r["t"] > 120 and r["st"] == "printing":
        ev.append((r["t"], "skip2", post(f"{TW}/phantom/heatskip")))
        skipped = 2
    if r["st"] in ("error", "cancelled", "complete"):
        break
    time.sleep(1)
json.dump({"ev": ev, "rows": rows}, open(OUT, "w"), indent=0)
print(ev)
[print(r) for r in rows[::10]]
print(rows[-1])
