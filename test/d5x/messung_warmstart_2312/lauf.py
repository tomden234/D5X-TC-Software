"""Warmstart in der Klipper-Simulation: python lauf.py asa pla ... schreibt ergebnis.json.
Umgebung wie test/d5x/messung_weiterdrucken_2212/LIESMICH.md (SIM_BASIS, SIM_PY). Jeder Fall dauert 20 bis 90 s."""

import json
import os
import sys
import time
from pathlib import Path

HIER = Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
TEMPO = float(os.environ.get("TEMPO", "60"))

# Kammer in °C, Zusatz zu PRINT_START, Zusatz zur printer.cfg
FAELLE = {
    "asa": (50, "", ""),
    # Wärmeweg wie gerechnet; das Bett steht 0,4 mm höher, damit es warm nicht unter Maschinen-Z 0 liegt
    "asa_voller_waermeweg": (50, "", "[d5x_sim]\nwaermeweg: 1.0\nbett_hoeher: 0.4\n"),
    "pla": (0, "", ""),
    "pla_kammer_20": (20, "", ""),
    "asa_ohne_warten": (50, " CHAMBER_WAIT=0", ""),
    "zeitgrenze_hoehe": (50, "", "[d5x_warmstart]\nhoechstens_min: 30\n"),
    "kammer_nur_40": (50, "", "[d5x_sim]\nkammer_max: 40\n"),
    "kammer_nur_46": (50, "", "[d5x_sim]\nkammer_max: 46\n"),
    "stopp": (50, "", ""),
    "ueberspringen": (50, "", ""),
    "pause": (50, "", ""),
}  # fmt: skip


def lauf(fall):
    os.environ["SIM_LAUF"] = "warm_" + fall
    import sim
    import testteil

    kammer, zusatz, cfg = FAELLE[fall]
    r = {}

    def st():
        return sim.status(
            print_stats=None, toolhead=["print_time"], d5x_warmstart=None,
            **{"heater_generic chamber": ["temperature"]},
        )  # fmt: skip

    def warte(bedingung, sekunden=240):
        ende = time.time() + sekunden
        while time.time() < ende:
            s = st()
            if bedingung(s):
                return s
            time.sleep(0.05)
        raise RuntimeError("%s: Zeit um" % fall)

    sim.setup()
    datei = sim.HOME / "printer_data/gcodes/k.gcode"
    testteil.write(datei, 3)
    text = datei.read_text()
    datei.write_text(
        text.replace("CHAMBER_TEMP=30", "CHAMBER_TEMP=%d%s" % (kammer, zusatz))
    )
    if cfg:
        with open(sim.HOME / "printer_data/config/printer.cfg", "a") as f:
            f.write("\n" + cfg)
    try:
        sim.zeit(1)
        sim.start()
        sim.gcode(
            "SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1\n"
            "SAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397\n"
            "D5X_SET_TOOL T=1\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
        )
        sim.gcode("SDCARD_PRINT_FILE FILENAME=k.gcode")
        t0 = st()["toolhead"]["print_time"]
        sim.zeit(TEMPO)
        if fall in ("stopp", "ueberspringen", "pause"):
            warte(lambda s: len(s["d5x_warmstart"]["hoehen"]) >= 3)
            sim.zeit(5)
            if fall == "stopp":
                sim.rpc("pause_resume/cancel")
            elif fall == "ueberspringen":
                sim.rpc("d5x/skip_start")
            else:
                sim.rpc("pause_resume/pause")
                time.sleep(4)
                r["in_der_pause"] = sim.status(
                    print_stats=["state"], toolhead=["position"]
                )
                sim.rpc("pause_resume/resume")
            sim.zeit(TEMPO)
        s = warte(
            lambda s: (
                (s["print_stats"]["info"] or {}).get("current_layer") == 1
                or s["print_stats"]["state"] not in ("printing", "paused")
            )
        )
        r["erste_schicht_oder_ende_nach_min"] = round(
            (s["toolhead"]["print_time"] - t0) / 60, 1
        )
        r["kammer"] = round(s["heater_generic chamber"]["temperature"], 1)
        r["warmstart"] = s["d5x_warmstart"]
        sim.zeit(20)
        s = warte(
            lambda s: (
                s["print_stats"]["state"] in ("complete", "error", "cancelled")
            )
        )
        r["ende"] = s["print_stats"]["state"]
        r["meldung"] = s["print_stats"]["message"]
    finally:
        sim.kill()
    return r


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
        print(fall, json.dumps(ergebnis, ensure_ascii=False)[:300])
