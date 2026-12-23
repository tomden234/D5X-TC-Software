"""Turm-Check in der Klipper-Simulation: python lauf.py turm_a gut ... schreibt ergebnis.json.
Umgebung wie test/d5x/messung_weiterdrucken_2212/LIESMICH.md (SIM_BASIS, SIM_PY). Jeder Fall druckt mehrmals hintereinander
und dauert 1 bis 3 Minuten."""

import json
import os
import socket
import sys
import threading
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
TEMPO = float(os.environ.get("TEMPO", "60"))

GUT = (0, 0, 0)
# Je Druck: Endschalter A, B, C in mm zu hoch, Kammer in °C, G-Code davor
FAELLE = {
    "turm_a": [(GUT, 0, ""), ((0.2, 0, 0), 0, ""), (GUT, 0, "")],
    "turm_b": [(GUT, 0, ""), ((0, 0.2, 0), 0, ""), (GUT, 0, "")],
    "turm_c": [(GUT, 0, ""), ((0, 0, 0.2), 0, ""), (GUT, 0, "")],
    "turm_a_nach_unten": [(GUT, 0, ""), ((-0.2, 0, 0), 0, "")],
    "gut": [(GUT, 0, ""), (GUT, 0, ""), (GUT, 50, "")],
    "warm_turm_b": [(GUT, 0, ""), ((0, 0.2, 0), 50, "")],
    "zu_viel": [(GUT, 0, ""), ((0, 0, 0.6), 0, "")],
    "neu_eingestellt": [
        (GUT, 0, ""),
        ((0.2, 0, 0), 0, "G28\nDX_TURM_CHECK NEU=1"),
        ((0.2, 0, 0), 0, ""),
    ],
}  # fmt: skip


def lauf(fall):
    os.environ["SIM_LAUF"] = "turm_" + fall
    import sim
    import testteil

    sim.setup()
    datei = sim.HOME / "printer_data/gcodes/k.gcode"
    testteil.write(datei, 3)
    text = datei.read_text()
    # das simulierte Bett liegt nur 0,3 mm über Maschinen-Z 0: höher, damit auch warm und verstellt getastet werden kann
    with open(sim.HOME / "printer_data/config/printer.cfg", "a") as f:
        f.write("\n[d5x_sim]\nbett_hoeher: 0.4\n")
    ausgabe, drucke = [], []

    def mitlesen():
        s = socket.socket(socket.AF_UNIX)
        s.connect(sim.SOCK)
        frage = {"id": 9, "method": "gcode/subscribe_output"}
        frage["params"] = {"response_template": {"a": 1}}
        s.sendall(json.dumps(frage).encode() + b"\x03")
        rest = b""
        while True:
            teil = s.recv(65536)
            if not teil:
                return
            *fertig, rest = (rest + teil).split(b"\x03")
            for m in map(json.loads, fertig):
                ausgabe.append((m.get("params") or {}).get("response", ""))

    try:
        sim.zeit(1)
        sim.start()
        threading.Thread(target=mitlesen, daemon=True).start()
        sim.gcode(
            "SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1\n"
            "SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397\n"
            "D5X_SET_TOOL T=1\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
        )
        for schalter, kammer, davor in FAELLE[fall]:
            sim.zeit(20)
            sim.gcode("DX_SIM_ENDSCHALTER A=%g B=%g C=%g" % schalter)
            antwort = [sim.gcode(z) for z in davor.split("\n") if z]
            datei.write_text(
                text.replace("CHAMBER_TEMP=30", "CHAMBER_TEMP=%d" % kammer)
            )
            ausgabe.clear()
            sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
            sim.zeit(TEMPO)
            ende = time.time() + 200
            while time.time() < ende:
                s = sim.status(print_stats=None, d5x_turmcheck=None)
                if s["print_stats"]["state"] not in ("printing", "paused"):
                    break
                time.sleep(0.1)
            check = s["d5x_turmcheck"]
            drucke.append(
                {
                    "endschalter_a_b_c": schalter,
                    "kammer": kammer,
                    "davor": davor,
                    "fehler_davor": [a["error"]["message"] for a in antwort if "error" in a],
                    "check": check,
                    "bettnetz_neu": any("Bettnetz passt nicht mehr" in z for z in ausgabe),
                    "meldungen": [z for z in ausgabe if "Turm-Check" in z],
                    "ende": s["print_stats"]["state"],
                    "fehler": s["print_stats"]["message"],
                }
            )  # fmt: skip
    finally:
        sim.kill()
    return drucke


if __name__ == "__main__":
    ziel = HIER / "ergebnis.json"
    for fall in sys.argv[1:] or FAELLE:
        if len(sys.argv) != 2:  # je Fall ein eigener Prozess (eigene Boards)
            os.spawnv(
                os.P_WAIT, sys.executable, [sys.executable, __file__, fall]
            )
            continue
        ergebnis = lauf(fall)
        alles = json.loads(ziel.read_text()) if ziel.exists() else {}
        alles[fall] = ergebnis
        ziel.write_text(json.dumps(alles, ensure_ascii=False, indent=1) + "\n")
        for d in ergebnis:
            c = d["check"]
            print(fall, d["endschalter_a_b_c"], d["kammer"], "|", c["ergebnis"], c["turm"], c["endschalter_mm"], c["aenderung"], c["sekunden"], "|", d["bettnetz_neu"], d["ende"], d["fehler"], d["fehler_davor"])  # fmt: skip
