"""M109 S220 von kalt: Temperatur über der Simulationszeit (Klipper-eventtime) und der Wanduhr, bei Faktor X."""

import json
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

X = float(sys.argv[1])
OUT = sys.argv[2]
MR = "http://127.0.0.1"


def q():
    r = json.loads(
        urllib.request.urlopen(
            MR + "/printer/objects/query?extruder=temperature,target,power",
            timeout=5,
        ).read()
    )["result"]
    return r["eventtime"], r["status"]["extruder"]


def gc(s):
    urllib.request.urlopen(
        urllib.request.Request(
            MR + "/printer/gcode/script?script=" + urllib.parse.quote(s),
            method="POST",
            data=b"",
        ),
        timeout=900,
    ).read()


subprocess.run(["/home/user/sim/zeitraffer_set", "20"])
gc("M104 S0")
while q()[1]["temperature"] > 30:
    time.sleep(1)  # kalt (Abkühlen läuft im eingestellten Faktor)
subprocess.run(["/home/user/sim/zeitraffer_set", str(X)])
rows = []
done = {"m109": None}
w0 = time.time()
e0 = q()[0]


def heat():
    gc("M109 S220")
    done["m109"] = (time.time() - w0, q()[0] - e0)


th = threading.Thread(target=heat)
th.start()
while time.time() - w0 < 400 / X:
    e, ex = q()
    rows.append(
        [
            round(time.time() - w0, 2),
            round(e - e0, 2),
            round(ex["temperature"], 2),
            ex["target"],
            round(ex["power"], 3),
        ]
    )
    time.sleep(0.25 / X if X > 1 else 0.25)
th.join(timeout=5)
json.dump(
    {
        "x": X,
        "m109_wand_s": done["m109"] and round(done["m109"][0], 1),
        "m109_sim_s": done["m109"] and round(done["m109"][1], 1),
        "rows": rows,
    },
    open(OUT, "w"),
)
print(X, "M109 wand/sim s:", done["m109"])
