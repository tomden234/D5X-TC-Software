"""Rettungs-Knopf in der Klipper-Simulation: python lauf.py FALL [Zeitraffer]
weiter   Druckfehler in Schicht 8, Bett bleibt warm, dann DX_WEITERDRUCKEN GUT=5 bis zum Ende
rest     Druckfehler in Schicht 8, DX_REST_DATEI GUT=5 und die neue Datei auf leerem Bett drucken
retten   DX_RETTEN aus dem laufenden Druck, Neustart von Klipper, dann weiter
zeit     Bett geht nach der Zeitgrenze aus
Umgebung wie ../messung_weiterdrucken_2212 (SIM_BASIS, SIM_PY, SIM_LAUF)."""

import json
import pathlib
import sys
import time

sys.path.insert(
    0,
    str(
        pathlib.Path(__file__).resolve().parents[1]
        / "messung_weiterdrucken_2212"
    ),
)
import sim  # noqa: E402
import testteil  # noqa: E402

LAYERS, H = 12, 0.2
NAME = "klotz.gcode"
BOOM = """
[gcode_macro TEST_BOOM]
variable_done: 0
gcode:
  {% if done == 0 %}
    SET_GCODE_VARIABLE MACRO=TEST_BOOM VARIABLE=done VALUE=1
    _TEST_FAIL
  {% endif %}

[gcode_macro _TEST_FAIL]
gcode:
  {action_raise_error("Testfehler mitten in Schicht 8")}
"""


def status():
    return sim.status(
        print_stats=None,
        d5x_resume=None,
        heater_bed=["target", "temperature"],
        extruder=["target"],
        d5x_kinematics=["tool"],
        virtual_sdcard=["file_position"],
    )


def wait(cond, limit=900):
    end = time.time() + limit
    while time.time() < end:
        s = status()
        if cond(s):
            return s
        time.sleep(0.05)
    raise RuntimeError("Zeit um: %s" % (s,))


def state(s):
    return s["print_stats"]["state"]


def layer(s):
    return s["print_stats"]["info"]["current_layer"] or 0


def message(r):
    return r.get("error", {}).get("message", "ok")


def path(rec):
    """Kopfweg als Liste von Punkten."""
    out = []
    for t, steps in rec:
        out.append((t, *sim.head(steps)))
    return out


def lowest_over_part(rec):
    """Tiefste Höhe, in der sich der Kopf seitlich über dem Teil bewegt hat."""
    low, prev = None, None
    for _, x, y, z in path(rec):
        if prev is not None:
            moved = abs(x - prev[0]) + abs(y - prev[1])
            if moved > 0.05 and -20.5 < x < 40.5 and -10.5 < y < 30.5:
                low = z if low is None else min(low, z)
        prev = (x, y)
    return low


def prepare(case, x):
    sim.setup()
    cfg = sim.HOME / "printer_data/config/printer.cfg"
    text = cfg.read_text()
    # die Messung der Kopfposition (sim.head) rechnet mit der Geometrie v21
    text = text.replace("\n[include d5x_cad_v23.cfg]", "")
    cfg.write_text(text + BOOM)
    if case == "zeit":
        c = sim.HOME / "printer_data/config/d5x_resume.cfg"
        c.write_text(
            c.read_text().replace(
                "variable_minuten: 30 ", "variable_minuten: 0.5 "
            )
        )
    gcode = sim.HOME / "printer_data/gcodes" / NAME
    testteil.write(gcode, LAYERS)
    if case != "retten":
        lines = gcode.read_text().split("\n")
        at = lines.index("SET_PRINT_STATS_INFO CURRENT_LAYER=8")
        at = lines.index(";TYPE:Sparse infill", at)
        lines.insert(at, "TEST_BOOM")
        gcode.write_text("\n".join(lines))
    sim.zeit(1)
    sim.start("vor_%s.log" % case)
    sim.zeit(20)
    sim.gcode(
        "SAVE_VARIABLE VARIABLE=d5x_top_ok VALUE=1\nSAVE_VARIABLE VARIABLE=d5x_cal_day VALUE=2461397"
        "\nD5X_SET_TOOL T=1\nSAVE_VARIABLE VARIABLE=dx_tool_docked VALUE=1"
    )
    sim.gcode("SDCARD_PRINT_FILE FILENAME=" + NAME)
    wait(lambda s: state(s) == "printing")
    sim.zeit(x)


def main(case, x=5.0):
    res = {"fall": case}
    prepare(case, x)
    try:
        if case == "retten":
            wait(lambda s: layer(s) >= 8)
            time.sleep(0.5)
            res["retten"] = message(sim.gcode("DX_RETTEN"))
        else:
            wait(lambda s: state(s) in ("error", "complete"))
        s = status()
        res["nach_stopp"] = {
            "state": state(s),
            "bett": s["heater_bed"]["target"],
            "duese": s["extruder"]["target"],
            "stand": s["d5x_resume"]["stand"],
            "rettung": s["d5x_resume"]["rettung"],
        }
        print(json.dumps(res, ensure_ascii=False), flush=True)
        if case == "zeit":
            wait(lambda s: s["heater_bed"]["target"] == 0, 120)
            res["bett_aus"] = True
            return res
        res["ohne_schicht"] = message(sim.gcode("DX_WEITERDRUCKEN"))
        res["zu_hoch"] = message(sim.gcode("DX_WEITERDRUCKEN GUT=11"))
        if case == "retten":
            sim.kill()
            sim.zeit(1)
            sim.start("nach_%s.log" % case)
            sim.zeit(x)
            s = status()
            res["nach_neustart"] = {
                "stand": s["d5x_resume"]["stand"],
                "rettung": s["d5x_resume"]["rettung"],
                "bett": s["heater_bed"]["target"],
            }
        rec = sim.Recorder()
        rec.start()
        if case == "rest":
            res["datei"] = message(sim.gcode("DX_REST_DATEI GUT=5"))
            s = status()
            res["rest"] = s["d5x_resume"]["rest"]
            res["start"] = message(
                sim.gcode(
                    'SDCARD_PRINT_FILE FILENAME="%s"' % res["rest"]["datei"]
                )
            )
        else:
            res["weiter"] = message(sim.gcode("DX_WEITERDRUCKEN GUT=5"))
        s = wait(lambda s: state(s) in ("printing", "error", "complete"))
        res["schicht_beim_start"] = layer(s)
        sim.zeit(x)
        s = wait(lambda s: state(s) in ("error", "complete"))
        res["ende"] = {
            "state": state(s),
            "message": s["print_stats"]["message"],
            "schicht": layer(s),
            "rettung": s["d5x_resume"]["rettung"],
        }
        way = rec.stop()
        res["tiefste_hoehe_seitlich_ueber_teil"] = round(
            lowest_over_part(way) or -1, 3
        )
        res["hoechste_beim_druck"] = None
    finally:
        sim.kill()
        sim.zeit(1)
        print(json.dumps(res, ensure_ascii=False), flush=True)
        (sim.BASE.parent / ("rettung_%s.json" % case)).write_text(
            json.dumps(res, ensure_ascii=False, indent=1)
        )
    return res


if __name__ == "__main__":
    main(sys.argv[1], float(sys.argv[2]) if len(sys.argv) > 2 else 5.0)
