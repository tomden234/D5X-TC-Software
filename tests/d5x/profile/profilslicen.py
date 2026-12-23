#!/usr/bin/env python3
# D5XSlicer (DTC) - slices a test part with every selectable D5X profile and checks the G-code.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (from the repository root, Python 3.9+, no extra packages):
    python tests/d5x/profile/profilslicen.py <orca-slicer> <output dir> [--jobs 4] [--only TEXT]

Cases: every selectable process with every selectable filament, printed with the nozzle the process is made for, and the
standard profile once on each other 0.5 mm head. The limits come from the machine profile and from
resources/d5x/machine/d5x_machine.json. Writes ergebnis.csv and ergebnis.md, exit code 1 on any finding.
Rest areas of the combined infill are only a note ("Hinweis"): where not all layers of a group have infill, Orca lets
the 1.0 mm head print single layers, see docs/d5x/MEHRDUESEN.md.
"""
import argparse
import csv
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profilwerte import (BED_MAX, DOCKS, FIRST_LAYER_MAX_025, MACHINE, NOZZLE_MAX, PROFILES, Profile, first)  # noqa: E402

FILAMENT_AREA = math.pi * 1.75 ** 2 / 4
STANDARD = "0.25mm Standard 0.5 nozzle @DTC (5X)"
T9_MIN_LAYER = 0.2                   # min_layer_height of the 1.0 mm head
SLOT = {0.25: 1, 0.5: 2, 1.0: 8}     # filament slot whose head has this nozzle


def write_part(path):
    """Plate, two pillars and a deck: walls, sparse and solid infill, top surface and a 24 mm bridge."""
    boxes = [((0, 0, 0), (40, 40, 6)), ((0, 0, 5.9), (8, 40, 14)), ((32, 0, 5.9), (40, 40, 14)),
             ((0, 0, 13.9), (40, 40, 20)), ((16, 16, 19.9), (24, 24, 26))]
    tris = []
    for lo, hi in boxes:
        v = [(x, y, z) for z in (lo[2], hi[2]) for y in (lo[1], hi[1]) for x in (lo[0], hi[0])]
        for f in [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
                  (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]:
            tris.append([v[i] for i in f])
    with open(path, "wb") as out:
        out.write(b"D5X profile test part".ljust(80, b" ") + struct.pack("<I", len(tris)))
        for tri in tris:
            out.write(struct.pack("<12fH", 0, 0, 0, *[c for p in tri for c in p], 0))


def cases(profiles):
    """(name, process, filament, slot) of every combination to slice."""
    out = [(f"{process.split(' @')[0]} + {filament.split(' @')[0]}", process, filament, SLOT[profiles.nozzle_of(process)])
           for process in profiles.selectable("process") for filament in profiles.selectable("filament")]
    for slot in range(3, 8):     # the other 0.5 mm heads: same profile, other dock
        out.append((f"T{DOCKS[slot - 1]}: {STANDARD.split(' @')[0]} + Generic PLA", STANDARD, "Generic PLA @DTC (5X)", slot))
    return out


def analyse(path):
    """Values the printer would really get, read from the G-code itself."""
    r = {"tools": set(), "layers": 0, "print_speed": 0.0, "travel_speed": 0.0, "accel": 0.0, "flow": 0.0, "flow_type": "",
         "nozzle_temp": set(), "bed_temp": set(), "chamber": 0.0, "start": "", "radius": 0.0, "z": 0.0,
         "rest": 0.0, "infill": 0.0, "widths": defaultdict(set), "heights": defaultdict(set), "first_speed": 0.0, "unknown": set()}
    x = y = z = feed = 0.0
    tool, feature, width, height = None, "", 0.0, 0.0
    for raw in open(path, encoding="utf-8", errors="replace"):
        line = raw.strip()
        if line.startswith(";"):
            if line == ";LAYER_CHANGE":
                r["layers"] += 1
            elif line.startswith(";TYPE:"):
                feature = line[6:]
            elif line.startswith(";WIDTH:"):
                width = float(line[7:])
            elif line.startswith(";HEIGHT:"):
                height = float(line[8:])
            continue
        code = line.split(";")[0].strip()
        if not code:
            continue
        cmd, *rest = code.split()
        if cmd == "PRINT_START":
            r["start"] = code
            args = dict(a.split("=", 1) for a in rest)
            r["bed_temp"].add(float(args["BED"]))
            r["chamber"] = float(args["CHAMBER"])
            r["nozzle_temp"].add(float(args["EXTRUDER"]))
            tool = int(args["TOOL"])
            r["tools"] |= {int(t) for t in args["TOOLS"].split(",")}
        elif re.fullmatch(r"T\d+", cmd):
            tool = int(cmd[1:])
            r["tools"].add(tool)
        elif cmd in ("M104", "M109", "M140", "M190"):
            for a in rest:
                if a[0] == "S" and float(a[1:]) > 0:
                    r["nozzle_temp" if cmd in ("M104", "M109") else "bed_temp"].add(float(a[1:]))
        elif cmd == "SET_VELOCITY_LIMIT":
            for a in rest:
                if a.startswith("ACCEL="):
                    r["accel"] = max(r["accel"], float(a[6:]))
        elif cmd in ("M900", "M142", "M572"):
            r["unknown"].add(cmd)
        elif cmd in ("G0", "G1"):
            v = {a[0]: float(a[1:]) for a in rest if len(a) > 1}
            nx, ny, nz = v.get("X", x), v.get("Y", y), v.get("Z", z)
            feed = v.get("F", feed * 60) / 60
            dist = math.dist((x, y, z), (nx, ny, nz))
            if dist > 0 and v.get("E", 0) > 0:
                r["print_speed"] = max(r["print_speed"], feed)
                r["radius"] = max(r["radius"], math.hypot(nx, ny))
                r["z"] = max(r["z"], nz)
                if r["layers"] <= 1:
                    r["first_speed"] = max(r["first_speed"], feed)
                # bridges are round threads hanging in the air, their ;HEIGHT is the thread and not the layer
                if feature != "Custom" and "ridge" not in feature and feature != "Overhang wall":
                    if feature == "Sparse infill" and tool == DOCKS[-1]:
                        r["infill"] += v["E"]
                        r["rest"] += v["E"] if height < T9_MIN_LAYER - 1e-3 else 0
                    r["heights"][tool].add((r["layers"] <= 1, feature, round(height, 3)))
                    if feature != "Gap infill":
                        r["widths"][tool].add(width)
                if dist > 1:
                    flow = v["E"] * FILAMENT_AREA / dist * feed
                    if flow > r["flow"]:
                        r["flow"], r["flow_type"] = flow, feature
            elif dist > 0 and "E" not in v:
                r["travel_speed"] = max(r["travel_speed"], feed)
            x, y, z = nx, ny, nz
    return r


def judge(r, profiles, process, filament, slot):
    """Findings of one sliced file, empty = fine."""
    bad = []
    m, f = profiles.resolve(MACHINE, "machine"), profiles.resolve(filament, "filament")
    limits = profiles.limits
    if not r["layers"]:
        return ["keine Schicht im G-Code"]
    if r["tools"] - set(DOCKS):
        bad.append(f"verbotenes Werkzeug {sorted(r['tools'] - set(DOCKS))}")
    if DOCKS[slot - 1] not in r["tools"]:
        bad.append(f"T{DOCKS[slot - 1]} nicht benutzt: {sorted(r['tools'])}")
    for tool, values in r["heights"].items():
        if tool not in DOCKS:
            continue
        i = DOCKS.index(tool)
        lo, hi, d = (float(m[k][i]) for k in ("min_layer_height", "max_layer_height", "nozzle_diameter"))
        for is_first, feature, h in values:
            if feature == "Sparse infill" and tool == DOCKS[-1] and h < lo:
                continue     # rest area, reported by note()
            top = FIRST_LAYER_MAX_025 if is_first and d == 0.25 else hi
            if not lo - 1e-3 <= h <= top + 1e-3:
                bad.append(f"T{tool} ({d} mm): {'erste ' if is_first else ''}Schicht {h:g} mm außerhalb {lo:g} bis {top:g}")
        wide = [w for w in r["widths"][tool] if w > 2 * d + 1e-3]
        if wide:
            bad.append(f"T{tool} ({d} mm): Linie {max(wide):g} mm breit")
    if max(r["print_speed"], r["travel_speed"]) > limits["speed"] + 0.5:
        bad.append(f"Tempo {max(r['print_speed'], r['travel_speed']):.0f} mm/s über {limits['speed']:.0f}")
    if r["accel"] > limits["accel"]:
        bad.append(f"Beschleunigung {r['accel']:.0f} über {limits['accel']:.0f}")
    if r["first_speed"] > limits["first_infill"] + 0.5:
        bad.append(f"erste Schicht {r['first_speed']:.0f} mm/s über {limits['first_infill']:.0f}")
    cap = float(first(f["filament_max_volumetric_speed"]))
    if r["flow"] > cap * 1.02:
        bad.append(f"Fluss {r['flow']:.1f} mm³/s über {cap:g} ({r['flow_type']})")
    want = {float(first(f[k])) for k in ("nozzle_temperature_initial_layer", "nozzle_temperature")}
    low, high = float(first(f["nozzle_temperature_range_low"])), min(NOZZLE_MAX, float(first(f["nozzle_temperature_range_high"])))
    if not r["nozzle_temp"] <= want or any(not low <= t <= high for t in r["nozzle_temp"]):
        bad.append(f"Düse {sorted(r['nozzle_temp'])} °C, Filament erlaubt {low:g} bis {high:g}")
    want = {float(first(f[k])) for k in ("hot_plate_temp_initial_layer", "hot_plate_temp")}
    if not r["bed_temp"] <= want or max(r["bed_temp"]) > BED_MAX:
        bad.append(f"Bett {sorted(r['bed_temp'])} °C statt {sorted(want)}")
    if r["chamber"] > limits["chamber"]:
        bad.append(f"Kammer {r['chamber']:g} °C über {limits['chamber']:g}")
    if r["radius"] > limits["radius"]:
        bad.append(f"Druck bis r {r['radius']:.1f} mm")
    if r["unknown"]:
        bad.append(f"Klipper kennt {', '.join(sorted(r['unknown']))} nicht")
    return bad


def note(r):
    if r and r["rest"]:
        return f"Hinweis: T9 druckt {100 * r['rest'] / r['infill']:.0f} % der Füllung in Schichten unter {T9_MIN_LAYER:g} mm"
    return ""


def run(exe, out, part, case):
    name, process, filament, slot = case
    work = out / re.sub(r"[^\w.-]+", "_", name)
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    settings = f"{PROFILES / 'D5X' / 'machine' / (MACHINE + '.json')};{PROFILES / 'D5X' / 'process' / (process + '.json')}"
    fila = ";".join([str(PROFILES / "D5X" / "filament" / (filament + ".json"))] * len(DOCKS))
    cmd = [str(exe), "--datadir", str(work / "data"), "--debug", "2", "--load-settings", settings,
           "--load-filaments", fila, "--load-filament-ids", str(slot), "--curr-bed-type", "High Temp Plate",
           "--arrange", "1", "--slice", "0", "--outputdir", str(work), str(part)]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    (work / "orca.log").write_text(" ".join(cmd) + "\n" + p.stdout + "\n" + p.stderr, encoding="utf-8")
    files = sorted(work.glob("*.gcode"))
    if p.returncode or not files:
        text = [ln for ln in (p.stdout + p.stderr).splitlines() if ln.strip()]
        return case, None, [f"Slicen fehlgeschlagen ({p.returncode}): {' | '.join(text[-3:])}"]
    return case, analyse(files[0]), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("orca", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--jobs", type=int, default=os.cpu_count() or 1)
    ap.add_argument("--only", default="")
    a = ap.parse_args()
    out = a.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    part = out / "pruefteil.stl"
    write_part(part)
    profiles = Profile()
    todo = [c for c in cases(profiles) if a.only in c[0]]
    rows, failed = [], 0
    with ThreadPoolExecutor(a.jobs) as pool:
        for case, r, bad in pool.map(lambda c: run(a.orca.resolve(), out, part, c), todo):
            name, process, filament, slot = case
            bad = judge(r, profiles, process, filament, slot) if r else bad
            failed += bool(bad)
            row = {"Fall": name, "Werkzeuge": "", "Schichten": "", "erste Schicht mm": "", "Druck mm/s": "", "Weg mm/s": "",
                   "erste Schicht mm/s": "", "Beschl.": "", "Fluss mm³/s": "", "Düse °C": "", "Bett °C": "", "Kammer °C": "",
                   "Ergebnis": "; ".join(bad) or note(r) or "ok"}
            if r:
                row.update({"Werkzeuge": " ".join(f"T{t}" for t in sorted(r["tools"])), "Schichten": r["layers"],
                            "erste Schicht mm": " ".join(sorted({f"{h:g}" for v in r["heights"].values() for one, _, h in v if one})),
                            "Druck mm/s": round(r["print_speed"]), "Weg mm/s": round(r["travel_speed"]),
                            "erste Schicht mm/s": round(r["first_speed"]), "Beschl.": round(r["accel"]),
                            "Fluss mm³/s": round(r["flow"], 1), "Düse °C": "/".join(f"{t:g}" for t in sorted(r["nozzle_temp"])),
                            "Bett °C": "/".join(f"{t:g}" for t in sorted(r["bed_temp"])), "Kammer °C": round(r["chamber"])})
            rows.append(row)
            print(("FEHLER " if bad else "ok     ") + name + (": " + row["Ergebnis"] if row["Ergebnis"] != "ok" else ""), flush=True)
    if not rows:
        print("keine Fälle")
        return 1
    with open(out / "ergebnis.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    table = ["| " + " | ".join(rows[0]) + " |", "|" + " --- |" * len(rows[0])]
    table += ["| " + " | ".join(str(v) for v in row.values()) + " |" for row in rows]
    (out / "ergebnis.md").write_text("\n".join(table) + "\n", encoding="utf-8")
    print(f"{len(rows) - failed} von {len(rows)} ohne Befund")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
