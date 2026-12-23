"""M104 mit Werkzeugnummer in der Klipper-Simulation (simuliert, kein echter Drucker, dry_run aus).

    python vorheizen_sim.py HOME_DER_SIM [FAKTOR] [AUSGABE.json]

HOME_DER_SIM ist das $HOME von `install.sh --sim`. Druckt ein Teil mit T0 (210 C) und T2 (240 C) mit den Vorheizzeilen
des Slicers und schreibt mit, welchen Sollwert die eine Kopfheizung nach jeder Zeile hat. Ein zweiter Druck laesst die
M104/M109 mit T2 weg, damit auch ohne die Korrektur zu sehen ist, was `M104 ... T0` mit T2 am Kopf macht."""

import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
OUT = sys.argv[3] if len(sys.argv) > 3 else "nachher.json"
sys.path.insert(0, str(HERE.parent / "messung_wartung_2212"))
import wartung_sim as ws  # noqa: E402

MACRO = """
[gcode_macro _ZIEL]
gcode:
  SAVE_VARIABLE VARIABLE=ziel_{params.N|lower} VALUE="({printer.d5x_kinematics.tool}, {printer.extruder.target})"
"""
# (name, line of the file, tool on the head, target expected afterwards)
STEPS = [
    ("start", None, 0, 210.0),
    ("vorheizen_T2", "M104 S240 T2 ; preheat T2 time: 30s", 0, 210.0),
    ("wechsel_T2", "T2\nD5X_PRIME_STATION TOOL=2 TEMP=240 TYPE=PLA", 2, 240.0),
    ("abgelegt_T0", "M104 S205 T0 ; set nozzle temperature", 2, 240.0),
    ("am_Kopf_T2", "M104 S245 T2 ; set nozzle temperature", 2, 245.0),
    ("warten_T2", "M109 S240 T2", 2, 240.0),
    ("ohne_T", "M104 S238", 2, 238.0),
    ("warten_T0", "M109 S205 T0", 2, 238.0),
    ("wechsel_T0", "T0\nD5X_PRIME_STATION TOOL=0 TEMP=210 TYPE=PLA", 0, 210.0),
]


def make_gcode(path, steps):
    out = [
        "M83",
        "PRINT_START BED_TEMP=40 EXTRUDER_TEMP=210 TOOL=0 TOOLS=0,2 PRINT_MIN=-30,-30 PRINT_MAX=30,30",
    ]
    for name, line, _, _ in steps:
        out += [line] if line else []
        out += ["_ZIEL N=" + name, "G1 X20 Y0 Z0.2 F6000", "G1 X-20 E1 F3000"]
    path.write_text("\n".join(out + ["PRINT_END"]) + "\n")


def run(sim, name, steps):
    for step in STEPS:
        sim.gcode(f'SAVE_VARIABLE VARIABLE=ziel_{step[0].lower()} VALUE="None"')
    end = "fertig gedruckt"
    try:
        sim.print_file(name + ".gcode")
    except SystemExit as e:
        end = str(e)
    st = sim.status("save_variables", "d5x_kinematics")
    seen = st["save_variables"]["variables"]
    dry = st["d5x_kinematics"]["dry_run"]
    rows, ok = [], end == "fertig gedruckt" and dry is False
    for step, line, tool, target in steps:
        got = seen["ziel_" + step.lower()]
        good = got is not None and list(got) == [tool, target]
        ok = ok and good
        rows.append(
            {"schritt": step, "zeile": line, "soll": [tool, target], "ist": got}
        )
        rows[-1]["ok"] = good
    return {"dry_run": dry, "ende": end, "schritte": rows, "ok": ok}


def main():
    ws.setup()
    with open(ws.DATA / "config/printer.cfg", "a", encoding="utf-8") as f:
        f.write(MACRO)
    files = {
        "alle_zeilen": STEPS,
        "ohne_M104_T2": [
            s
            for s in STEPS
            if not (s[1] or "").startswith("M10") or "T2" not in s[1]
        ],
    }
    for name, steps in files.items():
        make_gcode(ws.DATA / f"gcodes/{name}.gcode", steps)
    subprocess.run(
        [str(ws.BOARD / "out/zeitraffer_set"), ws.FACTOR], check=True
    )
    sim, res = ws.Sim(), {"simuliert": True}
    try:
        sim.boards()
        sim.start()
        for name, steps in files.items():
            res[name] = run(sim, name, steps)
    finally:
        sim.close()
        subprocess.run([str(ws.BOARD / "out/zeitraffer_set"), "1"], check=False)
    ok = res["bestanden"] = all(res[name]["ok"] for name in files)
    (HERE / OUT).write_text(
        json.dumps(res, indent=1, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(json.dumps(res, indent=1, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
