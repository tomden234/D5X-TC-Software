"""Ein Abbruch in der Simulation: python lauf.py FALL [Zeitraffer]
Fälle: fuellung (Schicht 2, mitten in der Füllung), wechsel (Kopf im Dock, neues Werkzeug), rand (Schicht 11, Außenwand),
ablegen (Kopf im Dock, altes Werkzeug), station (Reinigung nach dem Wechsel), pause (Druck pausiert), start (vor der
ersten Schicht), doppelt (zweiter Ausfall beim Fortsetzen), ohne_messung (nur der gesicherte Stand, Halteort unbekannt),
nachlauf (die Motoren stehen 0,2 s früher als der Rechner).
Schreibt FALL.json mit allen Messpunkten der virtuellen Wagen vor und nach dem Abbruch."""

import json
import sys
import threading
import time

import sim
import testteil

LAYERS = 12
OUT = sim.BASE.parent / "ergebnis"


def wait(cond, limit=900):
    end = time.time() + limit
    while time.time() < end:
        s = sim.status(print_stats=["state", "info", "message"], virtual_sdcard=["file_position"],
                       d5x_resume=None, pause_resume=["is_paused"])  # fmt: skip
        if s["print_stats"]["state"] in ("error", "cancelled"):
            raise RuntimeError(s)
        x = sim.head(sim.steps())
        if cond(s, x):
            return s, x
        time.sleep(0.02)
    raise RuntimeError("Zeit um: %s" % (s,))


def layer(s):
    return s["print_stats"]["info"]["current_layer"] or 0


def _still(script):
    try:
        sim.gcode(script)
    except OSError:
        pass  # Strom weg


def in_part(x):
    return -20.5 < x[0] < 40.5 and -10.5 < x[1] < 30.5


CASES = {
    "fuellung": lambda s, x: layer(s) >= 2 and in_part(x) and -15 < x[0] < 30 and -5 < x[1] < 25 and x[2] < 1.1 and x[2] > 0.6,
    "wechsel": lambda s, x: layer(s) >= 7 and x[2] > 510 and x[1] < -270 and x[0] > -100,
    "ablegen": lambda s, x: layer(s) >= 7 and x[2] > 510 and x[1] < -270 and x[0] < -100,
    "rand": lambda s, x: layer(s) >= 11 and in_part(x) and x[2] < 3 and (x[1] < -9.8 or x[1] > 29.8),
    "station": lambda s, x: layer(s) >= 4 and x[2] < 40 and x[1] < -270,
}  # fmt: skip
CASES["doppelt"] = CASES["ohne_messung"] = CASES["nachlauf"] = CASES["fuellung"]
VORHER = {
    "fuellung": 1,
    "wechsel": 6,
    "ablegen": 6,
    "rand": 10,
    "station": 3,
    "pause": 5,
}


def main(case, x=5.0):
    OUT.mkdir(exist_ok=True)
    name = "klotz.gcode"
    sim.setup()
    if case == "ohne_messung":
        c = sim.HOME / "printer_data/config/d5x_resume.cfg"
        c.write_text(
            c.read_text().replace("match_distance: 1.0", "match_distance: 0.0")
        )
    testteil.write(sim.HOME / "printer_data/gcodes" / name, LAYERS)
    sim.zeit(1)
    sim.start("vor_%s.log" % case)
    res = {"fall": case, "zeitraffer": x}
    rec = sim.Recorder()
    rec.start()
    try:
        sim.zeit(20)
        sim.gcode(
            "SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1\nSAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397"
            "\nD5X_SET_TOOL T=1\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
        )
        sim.gcode("SDCARD_PRINT_FILE FILENAME=" + name)
        if case == "start":
            wait(lambda s, h: s["print_stats"]["state"] == "printing")
            time.sleep(1.5)
        else:
            wait(lambda s, h: layer(s) >= VORHER.get(case, 1))
            sim.zeit(x)
            if case == "pause":
                time.sleep(1.0)
                sim.gcode("PAUSE")
                time.sleep(3.0)
            else:
                wait(CASES[case])
                time.sleep(0.137)
        s = sim.status(d5x_resume=None, print_stats=None)
        res["vorher"] = s
        res["wall_kill"] = time.time()
        if case == "nachlauf":
            sim.kill_motors()
            time.sleep(0.2 / x)
    finally:
        sim.kill()
        res["wall_tot"] = time.time()
        sim.zeit(1)
    time.sleep(0.3)
    res["weg_vor"] = rec.stop()
    res["halt"] = sim.head(sim.steps())
    print(
        case,
        "beendet bei",
        [round(v, 3) for v in res["halt"]],
        "Schicht",
        s["print_stats"]["info"],
        flush=True,
    )

    if case == "doppelt":
        # zweiter Ausfall mitten in der Referenzfahrt des Fortsetzens, dann erst weiter
        sim.start("zwischen_%s.log" % case)
        sim.zeit(20)
        threading.Thread(
            target=lambda: _still("DX_WEITERDRUCKEN"), daemon=True
        ).start()
        while sim.head(sim.steps())[2] < 200:
            time.sleep(0.01)
        sim.kill()
        sim.zeit(1)
        res["halt_2"] = sim.head(sim.steps())
        print("zweiter Ausfall bei", res["halt_2"], flush=True)
    sim.start("nach_%s.log" % case)
    rec = sim.Recorder()
    rec.start()
    try:
        s = sim.status(
            d5x_resume=None, extruder=["target"], heater_bed=["target"]
        )
        res["gefragt"] = s
        print(json.dumps(s, ensure_ascii=False), flush=True)
        p = s["d5x_resume"]["pending"]
        if p and p["moeglich"]:
            sim.zeit(20)
            if p["werkzeug_fragen"]:
                res["ohne_antwort"] = sim.gcode("DX_WEITERDRUCKEN")
                print(res["ohne_antwort"])
                sv = sim.status(save_variables=None)["save_variables"][
                    "variables"
                ]
                t = -1 if sv.get("dx_tool_docked") else sv["dx_tool"]
                r = sim.gcode("DX_WEITERDRUCKEN WERKZEUG=%d" % t)
            else:
                r = sim.gcode("DX_WEITERDRUCKEN")
            res["antwort"] = r
            res["wall_weiter"] = time.time()
            if "error" in r:
                print(r)
                return res
            sim.zeit(x)
            res["nachher"] = sim.status(
                d5x_resume=None,
                print_stats=None,
                d5x_kinematics=["tool"],
                bed_mesh=["profile_name"],
            )
            print(
                json.dumps(res["nachher"], ensure_ascii=False)[:900], flush=True
            )
            wait(lambda s, h: s["print_stats"]["state"] == "complete")
            res["fertig"] = sim.status(print_stats=None, d5x_resume=None)
            print(json.dumps(res["fertig"], ensure_ascii=False), flush=True)
    finally:
        sim.kill()
        sim.zeit(1)
        res["weg_nach"] = rec.stop()
        (OUT / (case + ".json")).write_text(json.dumps(res))
    return res


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 5.0)
