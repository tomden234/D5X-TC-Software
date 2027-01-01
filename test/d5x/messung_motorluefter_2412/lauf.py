"""Motorlüfter in der Klipper-Simulation: python lauf.py [druck_warm druck_kalt nur_kammer notaus]
schreibt ergebnis.json. Umgebung wie test/d5x/messung_weiterdrucken_2212/LIESMICH.md (SIM_BASIS, SIM_PY)."""

import json
import os
import sys
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FAELLE = ("druck_warm", "druck_kalt", "nur_kammer", "notaus")  # fmt: skip
LUEFTER = ["heater_fan motor_" + t for t in "abc"]


def lauf(fall):
    os.environ["SIM_LAUF"] = "luefter_" + fall
    import sim
    import testteil

    zeilen = []

    def lies(was):
        s = sim.status(**dict.fromkeys(LUEFTER), **{"heater_generic chamber": None, "print_stats": None, "fan": None})  # fmt: skip
        k = s["heater_generic chamber"]
        z = {
            "was": was,
            "kammer_ist": round(k["temperature"], 1),
            "kammer_soll": k["target"],
            "luefter_a_b_c": [s[n]["speed"] for n in LUEFTER],
            "bauteilluefter": round(s["fan"]["speed"], 2),
            "druck": s["print_stats"]["state"],
        }
        zeilen.append(z)
        return z

    def warte(was, bis, sekunden=120):
        """Liest laufend mit, hält jeden Wechsel der Lüfter fest, endet mit der Bedingung."""
        ende, vorher = time.time() + sekunden, None
        while time.time() < ende:
            z = lies(was)
            if vorher == (z["luefter_a_b_c"], z["druck"]) and not bis(z):
                zeilen.pop()
            vorher = (z["luefter_a_b_c"], z["druck"])
            if bis(z):
                return z
            time.sleep(0.05)
        raise RuntimeError("nicht erreicht: " + was)

    def drucke(kammer):
        datei = sim.HOME / "printer_data/gcodes/k.gcode"
        testteil.write(datei, 3)
        text = datei.read_text()
        assert "CHAMBER_TEMP=30" in text
        datei.write_text(text.replace("CHAMBER_TEMP=30", "CHAMBER_TEMP=%d" % kammer))  # fmt: skip
        for z in (
            "SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1",
            "SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397",
            "D5X_SET_TOOL T=1",
            "SAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1",
            "SDCARD_PRINT_FILE FILENAME=k.gcode",
        ):
            sim.gcode(z)
        sim.zeit(30)
        warte("Druck", lambda z: z["druck"] not in ("standby", "printing"), 300)

    sim.setup()
    try:
        sim.zeit(1)
        sim.start()
        lies("Start")
        if fall == "druck_warm":
            drucke(50)
            warte("nach dem Druck", lambda z: z["luefter_a_b_c"] == [0, 0, 0])
        elif fall == "druck_kalt":
            drucke(0)
        elif fall in ("nur_kammer", "notaus"):
            sim.gcode("M141 S50")
            time.sleep(2.5)
            lies("2,5 s nach M141 S50")
            sim.zeit(20)
            warte("aufheizen", lambda z: z["kammer_ist"] > 48)
            sim.zeit(1)
            if fall == "nur_kammer":
                sim.gcode("M141 S0")
                time.sleep(2.5)
                lies("2,5 s nach M141 S0")
                sim.zeit(20)
                warte("abkühlen", lambda z: z["luefter_a_b_c"] == [0, 0, 0])
            else:
                sim.gcode("M112")
                time.sleep(1)
                zeilen.append(
                    {
                        "was": "nach M112",
                        "klipper": sim.rpc("info")["result"]["state"],
                    }
                )
    finally:
        sim.kill()
    return zeilen


if __name__ == "__main__":
    ziel = HIER / "ergebnis.json"
    for fall in sys.argv[1:] or FAELLE:
        if len(sys.argv) != 2:  # je Fall ein eigener Prozess (eigene Boards)
            os.spawnv(os.P_WAIT, sys.executable, [sys.executable, __file__, fall])  # fmt: skip
            continue
        ergebnis = lauf(fall)
        alles = json.loads(ziel.read_text()) if ziel.exists() else {}
        alles[fall] = ergebnis
        ziel.write_text(json.dumps(alles, ensure_ascii=False, indent=1) + "\n")
        print("==", fall)
        for z in ergebnis:
            print("  ", *z.values(), sep=" | ")
