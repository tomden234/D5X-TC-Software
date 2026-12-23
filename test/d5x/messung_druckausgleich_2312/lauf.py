"""Druckausgleich und Höchsttempo aller 8 Düsen in der echten Klipper-Simulation (virtuelle Platinen, simulierte Waage).

    SIM_BASIS=... SIM_PY=... python lauf.py [messen|v24|wechsel]     ergänzt ergebnis.json

messen   misst alle 8 Werkzeuge und vergleicht mit den Werten, die in d5x_sim_waage.py stehen
v24      dasselbe mit den Dockplätzen von v24 (Teilung 42, y -271, z 510) aus d5x_cad_v23.cfg
wechsel  druckt danach mit T1 und T3 und schreibt mit, welcher Druckausgleich nach jedem Wechsel gilt

Umgebung wie bei messung_weiterdrucken_2212 (deren sim.py startet Klipper und die Platinen)."""

import ast
import json
import os
import pathlib
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FALL = sys.argv[1] if len(sys.argv) > 1 else "messen"
os.environ["SIM_LAUF"] = "druckausgleich_" + FALL
import sim  # noqa: E402
import testteil  # noqa: E402

WERKZEUGE = tuple(
    int(t)
    for t in os.environ.get("SIM_WERKZEUGE", "0,1,2,3,6,7,8,9").split(",")
)
VORHER = """SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1
SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397
D5X_SET_TOOL T=1
SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1
G28"""


def wahrheit():
    """Die Werte der simulierten Düsen, aus dem Quelltext gelesen."""
    text = (HIER.parents[2] / "klippy/extras/d5x_sim_waage.py").read_text()
    baum = ast.parse(text)
    for knoten in baum.body:
        if isinstance(knoten, ast.Assign) and knoten.targets[0].id == "DUESEN":
            return ast.literal_eval(knoten.value)


def stand():
    return sim.status(
        d5x_druckausgleich=None,
        toolhead=["print_time", "position"],
        extruder=["pressure_advance", "target"],
        d5x_kinematics=["tool"],
        print_stats=["state"],
    )


def messen(r):
    anfang = stand()["toolhead"]["print_time"]
    sim.gcode("DX_DRUCKAUSGLEICH ALLE=1")
    ende = time.time() + float(os.environ.get("SIM_ZEIT", "500"))
    orte, vorher = set(), None
    while True:
        s = stand()
        d = s["d5x_druckausgleich"]
        if d["schritt"] in ("tempo", "ecken"):
            orte.add(tuple(round(x) for x in s["toolhead"]["position"][:3]))
        if (d["werkzeug"], d["schritt"]) != vorher:
            vorher = (d["werkzeug"], d["schritt"])
            print("T%d %s" % vorher, flush=True)
        if not d["laeuft"]:
            break
        if time.time() > ende:
            raise RuntimeError("Zeit um")
        time.sleep(0.05)
    s = stand()
    r["minuten"] = round((s["toolhead"]["print_time"] - anfang) / 60.0, 1)
    r["ergebnis"] = d["ergebnis"]
    r["duese_soll_am_ende"] = s["extruder"]["target"]
    r["messplatz"] = sorted(orte)
    wahr = wahrheit()
    r["vergleich"] = {
        "T%d" % t: {
            "pa_wahr": wahr[t][0],
            "pa_gemessen": d["werte"].get("T%d" % t, {}).get("pa"),
            "tempo_wahr": wahr[t][1],
            "tempo_gemessen": d["werte"].get("T%d" % t, {}).get("tempo"),
        }
        for t in WERKZEUGE
    }


def wechsel(r):
    """Druck mit T1 und T3: nach jedem Wechsel muss der Wert des Werkzeugs gelten."""
    datei = sim.HOME / "printer_data/gcodes/k.gcode"
    testteil.write(datei, 5)
    sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
    gesehen, ende = {}, time.time() + 90
    while time.time() < ende:
        s = stand()
        if s["print_stats"]["state"] in ("complete", "error", "paused"):
            break
        t = "T%d" % s["d5x_kinematics"]["tool"]
        gesehen.setdefault(t, set()).add(s["extruder"]["pressure_advance"])
        time.sleep(0.02)
    r["druck"] = s["print_stats"]["state"]
    r["gilt_beim_druck"] = {t: sorted(w) for t, w in gesehen.items()}


def main():
    sim.setup()
    daten = sim.HOME / "printer_data"
    cfg = daten / "config/printer.cfg"
    if FALL != "v24":
        cfg.write_text(
            cfg.read_text().replace("\n[include d5x_cad_v23.cfg]", "")
        )
    sim.zeit(1)
    sim.start()
    sim.zeit(float(os.environ.get("SIM_FAKTOR", "10")))
    r = {}
    try:
        sim.gcode(VORHER)
        for i, h in enumerate(WERKZEUGE):
            sim.gcode(
                "D5X_HEAD_SET HEAD=%d MATERIAL=PLA COLOR=%02X0000" % (h, i * 30)
            )
        messen(r)
        if FALL == "wechsel":
            wechsel(r)
    finally:
        sim.kill()
        print(json.dumps(r, ensure_ascii=False, indent=1))
    ziel = HIER / "ergebnis.json"
    alle = json.loads(ziel.read_text()) if ziel.exists() else {}
    alle[FALL] = r
    ziel.write_text(
        json.dumps(alle, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


main()
