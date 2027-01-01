#!/usr/bin/env python3
"""Einmalig beim Einspielen: gespeicherte Werkzeugnummern auf T0-T7 umrechnen (25.12.2026).

alt T6-T9 -> neu T4-T7, alt T5 (Stift) -> Werkzeug 8, alt T4 (leer) entfällt.
Vorher wird alles nach <DATA>/backup-vor-T0-T7-<Zeit>/ kopiert. Klipper muss dabei gestoppt sein.

Aufruf: nummern_t07.py [DATA]   (Standard: ~/printer_data)
"""

import json
import os
import pathlib
import re
import shutil
import sys
import time

NEW = {0: 0, 1: 1, 2: 2, 3: 3, 5: 8, 6: 4, 7: 5, 8: 6, 9: 7}
# shipped files that carry tool numbers: a changed old copy must not be mixed with the new module
OLD_CFG = (
    "d5x_macros d5x_pen d5x_ace d5x_wartung d5x_station d5x_calibrate"
    " d5x_filament d5x_resume d5x_cad_v23"
).split()


def number(text):
    try:
        return NEW.get(int(str(text).strip().strip("'\"")))
    except ValueError:
        return None


def variables(text):
    """d5x_variables.cfg: the lines 'name = value' of [Variables]."""
    out, marked = [], False
    for line in text.splitlines():
        m = re.match(r"(\w+)\s*=\s*(.*)$", line)
        if not m:
            out.append(line)
            continue
        key, value = m.groups()
        # taught dock places belong to the old geometry; a saved print and the calibration as well
        if re.match(r"d5x_dock_t\d+_[xyz]$|dx_ausfall_|d5x_cal_day$", key):
            continue
        if key == "d5x_nummern":
            marked = True
        elif key in ("dx_tool", "d5x_pen_slot") and value.strip() != "-1":
            value = number(value)
            if value is None or (key == "d5x_pen_slot" and value == 8):
                continue
        elif key == "d5x_cal_tools_pending":
            tools = [number(t) for t in value.strip("'\" ").split(",")]
            value = "'%s'" % ",".join(
                str(t) for t in tools if t is not None and t != 8
            )
        m = re.match(r"dx_parked_t(\d+)$", key)
        if m:
            tool = number(m.group(1))
            if tool is None:
                continue
            key = "dx_parked_t%d" % tool
        out.append("%s = %s" % (key, value))
    if not marked:
        if "[Variables]" not in out:
            out.insert(0, "[Variables]")
        out.insert(out.index("[Variables]") + 1, "d5x_nummern = 2")
    return "\n".join(out) + "\n"


def by_tool(table):
    return {str(NEW[int(t)]): v for t, v in table.items() if int(t) in NEW}


def wartung(data):
    for key in ("werkzeuge", "docks"):
        data[key] = by_tool(data.get(key, {}))
    return data


def heads(data):
    old = data.get("heads", [])
    if data.get("version") != 4 or len(old) != 10:
        return data
    return {"version": 5, "heads": [old[t] for t in (0, 1, 2, 3, 6, 7, 8, 9)]}


def offsets(text):
    """tool_offset_t<n> and initial_tool in a printer config, also in the SAVE_CONFIG block."""

    def offset(m):
        tool = NEW.get(int(m.group(2)))
        # T4 had no dock: its line goes
        return "" if tool is None else "%s%d%s" % (m.group(1), tool, m.group(3))

    text = re.sub(r"(?m)^((?:#\*# )?tool_offset_t)(\d+)(\b.*\n?)", offset, text)
    return re.sub(
        r"(?m)^((?:#\*# )?initial_tool\s*[:=]\s*)(\d+)",
        lambda m: m.group(1) + str(NEW.get(int(m.group(2)), 3)),
        text,
    )


def run(data):
    config = data / "config"
    done = config / ".dtc-t07"
    if done.exists():
        return None
    files = [config / "d5x_variables.cfg", config / "d5x_heads.json"]
    files += [config / "printer.cfg", config / "printer_v15.cfg"]
    files += [data / "d5x_wartung.json", data / "d5x_lastpos.json"]
    # an installation that already runs: a fresh PC has nothing to convert
    backup = None
    if (config / "printer.cfg").exists():
        backup = data / ("backup-vor-T0-T7-" + time.strftime("%Y%m%d-%H%M%S"))
        shutil.copytree(config, backup / "config")
        for f in files:
            if f.parent == data and f.exists():
                shutil.copy2(f, backup / f.name)
        var, head, printer, v15, wart, lastpos = files
        if var.exists():
            var.write_text(variables(var.read_text()))
        for f, convert in ((head, heads), (wart, wartung)):
            if f.exists():
                try:
                    f.write_text(
                        json.dumps(convert(json.loads(f.read_text())), indent=1)
                    )
                except (ValueError, KeyError, TypeError, AttributeError):
                    print("Hinweis: %s ist unlesbar, bleibt wie es ist" % f)
        for f in (printer, v15):
            if f.exists():
                f.write_text(offsets(f.read_text()))
        # a print saved for after a power cut cannot go on with other docks
        lastpos.unlink(missing_ok=True)
        if (data / "d5x_resume").is_dir():
            shutil.move(str(data / "d5x_resume"), str(backup / "d5x_resume"))
        for name in OLD_CFG:
            (config / (name + ".cfg")).unlink(missing_ok=True)
    config.mkdir(parents=True, exist_ok=True)
    done.write_text("T0-T7\n")
    return backup


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else "~/printer_data"
    saved = run(pathlib.Path(os.path.expanduser(root)))
    if saved:
        print("Werkzeugnummern auf T0-T7 umgerechnet, Sicherung: %s" % saved)
