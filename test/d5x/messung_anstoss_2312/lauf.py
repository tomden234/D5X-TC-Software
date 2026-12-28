"""Anstoß-Wächter in der echten Klipper-Simulation (virtuelle Platinen, simulierte Waage mit 250 Proben je s).

    SIM_BASIS=... SIM_PY=... python lauf.py [gut|lang|stoss|weniger|aus]     ergänzt ergebnis.json

Umgebung wie bei messung_weiterdrucken_2212 (deren sim.py startet Klipper und die Platinen). Gedruckt wird deren
Testteil mit T1 und T3. Die v23-Maße bleiben draußen: mit ihnen bricht jedes Druckende ab (carriage_stroke, PR 132)."""

import json
import os
import pathlib
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FALL = sys.argv[1] if len(sys.argv) > 1 else "stoss"
os.environ["SIM_LAUF"] = "anstoss_" + FALL
import sim  # noqa: E402
import testteil  # noqa: E402

GRAMM = {"stoss": 900, "weniger": -900, "aus": 900}
VORHER = """SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1
SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397
D5X_SET_TOOL T=1
SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"""


def warte(bis, limit=240):
    ende = time.time() + limit
    while time.time() < ende:
        s = sim.status(print_stats=None)["print_stats"]
        if bis(s):
            return s
        time.sleep(0.05)
    raise RuntimeError("Zeit um: %s" % s)


def main():
    sim.setup()
    daten = sim.HOME / "printer_data"
    cfg = daten / "config/printer.cfg"
    cfg.write_text(cfg.read_text().replace("\n[include d5x_cad_v23.cfg]", ""))
    testteil.write(daten / "gcodes/k.gcode", 12 if FALL == "lang" else 6)
    protokoll = daten / "logs/d5x_anstoss.jsonl"
    protokoll.unlink(missing_ok=True)
    sim.zeit(1)
    sim.start()
    sim.zeit(20 if FALL == "lang" else 10)
    try:
        sim.gcode(VORHER)
        if FALL == "aus":
            sim.gcode("DX_ANSTOSS WARNEN=0")
        sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
        danach = None
        if FALL in GRAMM:
            warte(lambda s: (s["info"].get("current_layer") or 0) >= 2)
            time.sleep(0.3)
            sim.gcode("DX_SIM_STOSS GRAMM=%d" % GRAMM[FALL])
            time.sleep(0.5)
            danach = sim.status(print_stats=["state"])["print_stats"]["state"]
        ende = warte(lambda s: s["state"] in ("complete", "error"))
        time.sleep(0.5)
        r = {
            "stoss_g": GRAMM.get(FALL),
            "nach_dem_stoss": danach,
            "ende": ende["state"],
            "waechter": sim.status(d5x_anstoss=None)["d5x_anstoss"],
            "protokoll": [
                json.loads(z)
                for z in protokoll.read_text(encoding="utf-8").splitlines()
            ],
        }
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
