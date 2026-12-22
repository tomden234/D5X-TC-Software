"""Wie lange dauert M109 S220 (+ M190 S60) in der Simulation, mit Heizfaktor-Regler wie klipper_view (Variante)?"""

import json
import sys
import threading
import time
import urllib.parse
import urllib.request

M = "http://127.0.0.1:80"
VAR = sys.argv[1]
OUT = sys.argv[2]
X = float(sys.argv[3]) if len(sys.argv) > 3 else 5.0


def q():
    r = json.loads(
        urllib.request.urlopen(
            M
            + "/printer/objects/query?extruder=temperature,target&heater_bed=temperature,target",
            timeout=5,
        ).read()
    )["result"]["status"]
    return r


def gc(g, to=10):
    urllib.request.urlopen(
        urllib.request.Request(
            M + "/printer/gcode/script?script=" + urllib.parse.quote(g),
            method="POST",
            data=b"",
        ),
        timeout=to,
    ).read()


def write(f):
    if f > 1:
        open("/tmp/d5x_heat_x", "w").write("%g" % f)
    else:
        try:
            __import__("os").remove("/tmp/d5x_heat_x")
        except FileNotFoundError:
            pass


stop = False
rows = []


def gov():
    while not stop:
        st = q()
        want = 0.0
        gaps = [
            st[k]["target"] - st[k]["temperature"]
            for k in ("extruder", "heater_bed")
            if st[k]["target"] > 0
        ]
        devs = [abs(g) for g in gaps if g > -2.0]
        dev = min(devs) if devs else 0.0
        if VAR == "alt":
            want = (
                20.0
                if dev > 30
                else 6.0
                if dev > 12
                else 2.0
                if dev > 2
                else 0.0
            )
        elif VAR == "fest":
            want = X
        elif VAR == "neu":
            want = (
                X  # neues Sim-Modell: Faktor ganz durch, Modell bleibt stabil
            )
        write(want)
        rows.append(
            (
                round(time.time() - t0, 1),
                st["extruder"]["temperature"],
                st["heater_bed"]["temperature"],
                want,
            )
        )
        time.sleep(0.4)


gc("M104 S0\nM140 S0")
write(0)
# abkühlen lassen auf < 40
while (
    q()["extruder"]["temperature"] > 40 or q()["heater_bed"]["temperature"] > 35
):
    write(50 if VAR != "aus" else 0)
    time.sleep(1)
write(0)
t0 = time.time()
th = threading.Thread(target=gov, daemon=True)
if VAR != "aus":
    th.start()
res = {}
try:
    gc("M140 S60\nM109 S220", to=420)
    res["m109_s"] = round(time.time() - t0, 1)
    gc("M190 S60", to=420)
    res["m190_s"] = round(time.time() - t0, 1)
except Exception as e:
    res["fehler"] = str(e)[:100]
    res["nach_s"] = round(time.time() - t0, 1)
stop = True
time.sleep(0.6)
write(0)
try:
    gc("M104 S0\nM140 S0", to=60)
except Exception:
    pass
json.dump({"var": VAR, "x": X, **res, "rows": rows}, open(OUT, "w"))
print(VAR, X, res)
