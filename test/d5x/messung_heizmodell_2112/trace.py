"""Sim-Heizer: Verlauf Ist/Soll/Leistung der Düse nach M104, wie lange bis M109 fertig wäre (|T-Soll|<1 und ruhig)."""

import json
import sys
import time
import urllib.parse
import urllib.request

M = "http://127.0.0.1:80"
T = float(sys.argv[1])
DUR = float(sys.argv[2])
OUT = sys.argv[3]


def q():
    r = json.loads(
        urllib.request.urlopen(
            M + "/printer/objects/query?extruder=temperature,target,power",
            timeout=5,
        ).read()
    )
    return r["result"]["status"]["extruder"]


def gc(g):
    urllib.request.urlopen(
        urllib.request.Request(
            M + "/printer/gcode/script?script=" + urllib.parse.quote(g),
            method="POST",
            data=b"",
        ),
        timeout=10,
    ).read()


gc("M104 S0")
time.sleep(1)
gc("M104 S%g" % T)
t0 = time.time()
rows = []
while time.time() - t0 < DUR:
    e = q()
    rows.append(
        (round(time.time() - t0, 2), e["temperature"], e["target"], e["power"])
    )
    time.sleep(0.5)
gc("M104 S0")
json.dump(rows, open(OUT, "w"))
late = [r for r in rows if r[0] > DUR - 60]
print(
    "letzte 60 s: min %.2f max %.2f"
    % (min(r[1] for r in late), max(r[1] for r in late))
)
