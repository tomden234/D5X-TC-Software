"""Sim-Prüfung (Cloud-Sim mit Moonraker auf :80): python sim_start_kalibrierung.py turm|mitte DATEI.gcode
turm: spread_max=-1, Druckstart muss nach 2 Messungen mit Meldung abbrechen; mitte: DX_CAL_* nach dem Start abgelehnt."""

import json
import sys
import threading
import time
import urllib.parse
import urllib.request

M = "http://127.0.0.1:80"


def q(o):
    return json.loads(
        urllib.request.urlopen(
            M + "/printer/objects/query?" + o, timeout=10
        ).read()
    )["result"]["status"]


def post(p, t=900):
    try:
        return (
            urllib.request.urlopen(
                urllib.request.Request(M + p, method="POST", data=b""),
                timeout=t,
            )
            .read()
            .decode()
        )
    except urllib.error.HTTPError as e:
        return "HTTP %d %s" % (e.code, e.read().decode()[:300])


def gc(s, t=900):
    return post("/printer/gcode/script?script=" + urllib.parse.quote(s), t)


def bg(p):
    threading.Thread(target=post, args=(p,), daemon=True).start()


def store(since):
    r = json.loads(
        urllib.request.urlopen(
            M + "/server/gcode_store?count=200", timeout=10
        ).read()
    )["result"]["gcode_store"]
    return [x["message"] for x in r if x["time"] >= since]


FILE = sys.argv[2]
res = {}
if sys.argv[1] == "turm":
    print(
        gc("SET_GCODE_VARIABLE MACRO=_DX_CAL VARIABLE=spread_max VALUE=-1")
    )  # every measurement counts as outside the limit
    t0 = time.time()
    bg("/printer/print/start?filename=" + FILE)
    while time.time() - t0 < 600:
        s = q("print_stats&heater_bed=target&extruder=target")
        if s["print_stats"]["state"] in ("error", "cancelled", "complete"):
            break
        time.sleep(1)
    msgs = store(t0)
    res = {
        "state": s["print_stats"]["state"],
        "message": s["print_stats"]["message"],
        "bett_soll": s["heater_bed"]["target"],
        "duese_soll": s["extruder"]["target"],
        "dauer_s": round(time.time() - t0, 1),
        "wiederholt": sum("Messung oben wird wiederholt" in m for m in msgs),
        "tuerme_oben": sum(
            "all three towers together to the top" in m for m in msgs
        ),
        "start_7": any("start 7/7" in m for m in msgs),
    }
else:
    t0 = time.time()
    bg("/printer/print/start?filename=" + FILE)
    while time.time() - t0 < 900 and not any(
        "start fertig" in m for m in store(t0)
    ):
        time.sleep(2)
    res["start_fertig_s"] = round(time.time() - t0, 1)
    for c in ("DX_CAL_CENTER", "DX_CAL_MESH", "DX_CAL_TOP"):
        res[c] = gc(c, 60)[:200]
    res["state_danach"] = q("print_stats")["print_stats"]["state"]
    post("/printer/print/cancel", 120)
print(json.dumps(res, ensure_ascii=False, indent=1))
