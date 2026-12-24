"""Verstopfte Düse in der echten Klipper-Simulation (virtuelle Platinen, simulierte Waage).

    SIM_BASIS=... SIM_PY=... python lauf.py [gut|aus|freispuelen|ersatz|ersatz_auch|halt|start|waage_weg|langsam]
    ergänzt ergebnis.json

Umgebung wie bei messung_weiterdrucken_2212 (deren sim.py startet Klipper und die Platinen). Gedruckt wird deren
Testteil: Schicht 1 bis 3 mit T1, dann Wechsel auf T3. Die v23-Maße bleiben draußen: mit ihnen bricht jedes Druckende
ab (carriage_stroke, PR 132).

waage_weg  die Waage verstummt, während T3 zum zweiten Mal spült
langsam    größte Spülmenge der Station bei halbem Tempo (M220 S40): 10 s je Spülstoß"""

import json
import os
import pathlib
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FALL = sys.argv[1] if len(sys.argv) > 1 else "ersatz"
os.environ["SIM_LAUF"] = "duese_" + FALL
import sim  # noqa: E402
import testteil  # noqa: E402

VORHER = """SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1
SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397
D5X_SET_TOOL T=1
SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"""
PRIME = "D5X_PRIME_STATION TOOL=1 TEMP=215 MM3=10.5 TYPE=PLA"
GLEICH = {
    "ersatz": (3, 6),
    "ersatz_auch": (3, 6, 8),
    "start": (1, 2),
    "waage_weg": (3, 6),
    "langsam": (3, 6),
}
ZU = {
    "freispuelen": ["T=3 FREI_NACH=7"],
    "ersatz": ["T=3"],
    "ersatz_auch": ["T=3", "T=6"],
    "halt": ["T=3"],
    "start": ["T=1"],
    "waage_weg": ["T=3 STUMM_NACH=6"],
    "langsam": ["T=3"],
}


def warte(bis, limit=70):
    ende = time.time() + limit
    while time.time() < ende:
        s = sim.status(print_stats=None)["print_stats"]
        if bis(s):
            return s
        time.sleep(0.05)
    raise RuntimeError("Zeit um: %s" % s)


def stand():
    s = sim.status(
        print_stats=["state"],
        d5x_ace=["alert", "remap", "clogged"],
        d5x_duese=["zuletzt_g"],
        extruder=["target"],
        toolhead=["print_time", "position"],
    )
    ace = s["d5x_ace"]
    return {
        "druck": s["print_stats"]["state"],
        "meldung": ace["alert"].get("message"),
        "verstopft": [i for i, zu in enumerate(ace["clogged"]) if zu],
        "ersetzt": {
            "T%d" % i: "T%d" % t for i, t in enumerate(ace["remap"]) if i != t
        },
        "zuletzt_g": s["d5x_duese"]["zuletzt_g"],
        "duese_soll": s["extruder"]["target"],
        "ort": [round(x, 1) for x in s["toolhead"]["position"][:3]],
        "druckzeit": round(s["toolhead"]["print_time"], 1),
    }


def steht(s):
    return s["state"] in ("paused", "complete", "error")


def main():
    sim.setup()
    daten = sim.HOME / "printer_data"
    cfg = daten / "config/printer.cfg"
    cfg.write_text(cfg.read_text().replace("\n[include d5x_cad_v23.cfg]", ""))
    datei = daten / "gcodes/k.gcode"
    testteil.write(datei, 5)
    if (
        FALL == "start"
    ):  # wie der Slicer: das erste Werkzeug spült vor Schicht 1
        zeilen = datei.read_text().splitlines()
        i = next(i for i, z in enumerate(zeilen) if z.startswith("PRINT_START"))
        datei.write_text("\n".join(zeilen[: i + 1] + [PRIME] + zeilen[i + 1 :]))
    if FALL == "langsam":
        text = datei.read_text().replace("MM3=10.5", "MM3=60")
        datei.write_text(text.replace("\nG90\n", "\nG90\nM220 S40\n", 1))
    sim.zeit(1)
    sim.start()
    sim.zeit(10)
    r = {}
    try:
        sim.gcode(VORHER)
        if FALL == "aus":
            sim.gcode("DX_DUESE AN=0")
        for h in GLEICH.get(FALL, ()):
            sim.gcode("D5X_HEAD_SET HEAD=%d MATERIAL=PLA COLOR=FF0000" % h)
        for zu in ZU.get(FALL, ()):
            sim.gcode("DX_SIM_DUESE " + zu)
        sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
        if FALL == "halt":
            warte(steht)
            time.sleep(1)
            r["pause"] = stand()
            sim.gcode("RESUME")  # nicht gereinigt: haelt wieder an
            time.sleep(1)
            warte(steht)
            time.sleep(1)
            r["weiter_ohne_reinigen"] = stand()
            sim.gcode("DX_SIM_DUESE T=3 FAKTOR=1")
            sim.gcode("RESUME")
            time.sleep(1)
        warte(steht)
        r["ende"] = stand()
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
