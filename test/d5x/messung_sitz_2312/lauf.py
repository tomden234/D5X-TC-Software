"""Sitz-Prüfung nach dem Werkzeugwechsel in der echten Klipper-Simulation (virtuelle Platinen, simulierte Waage).

    SIM_BASIS=... SIM_PY=... python lauf.py [Fall ...]     schreibt ergebnis.json

Umgebung wie bei messung_weiterdrucken_2212 (deren sim.py startet Klipper und die Platinen)."""

import json
import os
import pathlib
import sys
import time

HIER = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HIER.parent / "messung_weiterdrucken_2212"))
FALL = sys.argv[1] if len(sys.argv) > 1 else "gut"
os.environ["SIM_LAUF"] = "sitz_" + FALL
import sim  # noqa: E402

DRUCK = [
    "SET_GCODE_VARIABLE MACRO=_DX_START VARIABLE=started VALUE=1",
    "G90", "M83", "G1 X0 Y0 Z10 F9000",
]  # fmt: skip
FOLGE = [3, 1, 4, 7]


def status():
    s = sim.status(
        print_stats=["state", "message"],
        pause_resume=["is_paused"],
        d5x_kinematics=["tool", "tool_known"],
        load_cell_probe=["kopf", "verloren"],
        save_variables=["variables"],
        heater_bed=["target"],
        extruder=["target"],
        toolhead=["position", "print_time"],
        **{"gcode_macro _SITZ": None},
    )
    v = s["save_variables"]["variables"]
    m = s["gcode_macro _SITZ"]
    return {
        "druck": s["print_stats"]["state"],
        "meldung": s["print_stats"]["message"],
        "glaubt": s["d5x_kinematics"]["tool"]
        if s["d5x_kinematics"]["tool_known"]
        else None,
        "kopf_leer": int(v.get("dx_tool_docked", 0)) == 1,
        "wirklich": s["load_cell_probe"]["kopf"],
        "verloren": s["load_cell_probe"]["verloren"],
        "gramm": m["gramm"],
        "fehler": m["fehler"],
        "zweite_versuche": m["wdh"],
        "offen": m["offen"],
        "bett": s["heater_bed"]["target"],
        "duese": s["extruder"]["target"],
        "ort": [round(x, 1) for x in s["toolhead"]["position"][:3]],
        "zeit": round(s["toolhead"]["print_time"], 2),
    }


def warte(bis, limit=100):
    ende = time.time() + limit
    while time.time() < ende:
        s = status()
        if s["druck"] in bis:
            return s
        time.sleep(0.1)
    raise RuntimeError("Zeit um: %s" % s)


def drucken(vorher, an=1):
    """Klein: vier Wechsel, dazwischen eine Linie. T3, T1, T4, T7."""
    z = list(DRUCK)
    for t in FOLGE:
        z += [
            "T%d" % t,
            "G1 X20 Y0 F9000",
            "G1 Z10 F6000",
            "G1 X-20 Y0 E1 F3000",
        ]
    z += ["M400"]
    (sim.HOME / "printer_data/gcodes/sitz.gcode").write_text(
        "\n".join(z) + "\n"
    )
    sim.gcode("SET_GCODE_VARIABLE MACRO=_SITZ VARIABLE=an VALUE=%d" % an)
    sim.gcode("M140 S60\nM109 S215")
    for x in vorher:
        sim.gcode(x)
    a = status()["zeit"]
    sim.gcode("SDCARD_PRINT_FILE FILENAME=sitz.gcode")
    s = warte(("complete", "paused", "error"))
    s["dauer"] = round(s["zeit"] - a, 2)
    return s


def wechsel_zeit(an):
    sim.gcode("SET_GCODE_VARIABLE MACRO=_SITZ VARIABLE=an VALUE=%d" % an)
    sim.gcode("T3\nM400")
    sim.zeit(1)
    a = status()["zeit"]
    for t in (1, 3) * 2:
        sim.gcode("T%d\nM400" % t)
    return round((status()["zeit"] - a) / 4, 3)


def fall(name):
    r = {}
    if name == "gut":
        r["druck"] = drucken([])
    elif name in (
        "zeit0",
        "zeit1",
    ):  # Zeit je Wechsel ohne und mit Prüfung, in Echtzeit gemessen
        r["s_je_wechsel"] = wechsel_zeit(int(name[-1]))
    elif name == "leer":  # einmal daneben: der zweite Versuch holt es
        r["druck"] = drucken(["DX_SIM_WAAGE FEHLER=leer ANZAHL=1"])
    elif name == "leer2":  # zweimal daneben: Halt, dann Weiter
        r["halt"] = drucken(["DX_SIM_WAAGE FEHLER=leer ANZAHL=2"])
        sim.gcode("RESUME")
        r["druck"] = warte(("complete", "error"))
    elif (
        name == "halb"
    ):  # unklar: sofort Halt, Weiter verweigert, bis jemand nachgesehen hat
        r["halt"] = drucken(["DX_SIM_WAAGE FEHLER=halb"])
        sim.gcode("RESUME")
        r["weiter_ohne_nachsehen"] = status()
        r["wechsel_verweigert"] = "error" in sim.gcode("T1")
        sim.gcode("DX_SIM_WAAGE KOPF=-1\nDX_KOPF_LEER\nRESUME")
        r["druck"] = warte(("complete", "error"))
    elif name == "halb_fest":  # von Hand richtig eingerastet
        r["halt"] = drucken(["DX_SIM_WAAGE FEHLER=halb"])
        sim.gcode("DX_SIM_WAAGE KOPF=3\nDX_KOPF_SITZT\nRESUME")
        r["druck"] = warte(("complete", "error"))
    elif name == "klebt":  # altes Werkzeug geht nicht ab
        r["halt"] = drucken(["DX_SIM_WAAGE FEHLER=klebt"])
        sim.gcode("DX_KOPF_SITZT T=0\nRESUME")
        r["druck"] = warte(("complete", "error"))
    elif name == "leerlauf":  # von Hand gewechselt: Fehler statt Pause
        sim.gcode("DX_SIM_WAAGE FEHLER=leer ANZAHL=2")
        r["antwort"] = sim.gcode("T3").get("error", {}).get("message")
        r["danach"] = status()
    elif (
        name == "abbruch"
    ):  # in der Pause abgebrochen: der nächste Druck fängt sauber an
        r["halt"] = drucken(["DX_SIM_WAAGE FEHLER=leer ANZAHL=2"])
        sim.gcode("CANCEL_PRINT")
        r["danach"] = status()
        r["druck"] = drucken([])
    return r


if __name__ == "__main__":
    sim.setup()
    try:
        sim.zeit(1)
        sim.start()
        sim.zeit(10)
        sim.gcode(
            "D5X_SET_TOOL T=0\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=0"
            "\nDX_SIM_WAAGE KOPF=0"
        )
        sim.gcode("G28")
        sim.zeit(20)
        erg = fall(FALL)
    finally:
        sim.kill()
    (sim.HOME / "ergebnis.json").write_text(json.dumps(erg, indent=1))
    print(FALL, json.dumps(erg, indent=1))
