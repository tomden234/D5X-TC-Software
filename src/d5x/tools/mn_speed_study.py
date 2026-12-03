#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP11 study: from which part size and tool change time do mixed nozzles save time?
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (from the repository root, after building with -DD5X_ENABLE=ON):
    python src/d5x/tools/mn_speed_study.py <build dir> <output dir>

Slices 40 mm high boxes of different footprint and infill density with one 0.4 mm nozzle and with the
mixed nozzles (D5X profiles, Orca CLI) and writes speed_study.csv and speed_study.png.

The print time is linear in the time per tool change, so one slice per case is enough:
    T_mixed(t) = T_mixed(14 s) - changes * (14 - t)
    break-even change time = (T_single - T_mixed without changes) / changes
"""
import argparse
import csv
import json
import struct
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mn_cli_compare import PROFILES, TOOLS  # noqa: E402

FOOTPRINTS = [40, 80, 120, 180, 240]
DENSITIES = [15, 40]
HEIGHT = 40
CHANGE_TIME = 14.0  # machine_tool_change_time of the profile
PAIRS = [("single", "D5X-TC 0.4 nozzle", "0.20mm Standard @D5X-TC", 1),
         ("mixed", "D5X-TC Mixed nozzles", "0.20mm Mixed Infill @D5X-TC", TOOLS)]


def write_box_stl(path: Path, x: float, y: float, z: float):
    v = [(a * x, b * y, c * z) for c in (0, 1) for b in (0, 1) for a in (0, 1)]
    faces = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
             (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    with open(path, "wb") as f:
        f.write(b"D5X AP11 box".ljust(80, b" ") + struct.pack("<I", len(faces)))
        for face in faces:
            f.write(struct.pack("<3f", 0, 0, 0))
            for i in face:
                f.write(struct.pack("<3f", *v[i]))
            f.write(b"\0\0")


def slice_case(exe, report, out, stl, name, machine, process, filaments, density):
    case = out / name
    case.mkdir(exist_ok=True)
    # a user process preset on top of the shipped one, only the infill density differs
    preset = case / "process.json"
    preset.write_text(json.dumps({"type": "process", "name": f"{process} {density}%", "inherits": process, "from": "User",
                                  "version": "2.5.3.0", "sparse_infill_density": f"{density}%"}), encoding="utf-8")
    fil = ";".join([str(PROFILES / "filament" / "Generic PLA @D5X-TC.json")] * filaments)
    cmd = [str(exe), "--datadir", str(out / "datadir"),
           "--load-settings", f"{PROFILES / 'machine' / (machine + '.json')};{preset}",
           "--load-filaments", fil, "--arrange", "1", "--slice", "0", "--outputdir", str(case), str(stl)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    (case / "orca_cli.log").write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
    gcodes = sorted(case.glob("*.gcode"))
    if r.returncode != 0 or not gcodes:
        raise RuntimeError(f"{name}: orca-slicer failed ({r.returncode}), see {case / 'orca_cli.log'}")
    text = gcodes[0].read_text(encoding="utf-8", errors="replace")
    if f"; sparse_infill_density = {density}%" not in text:
        raise RuntimeError(f"{name}: the infill density was not applied")
    rep = subprocess.run([str(report), str(gcodes[0])], capture_output=True, text=True)
    return json.loads(rep.stdout)


def figure(rows, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, density in zip(axes, DENSITIES):
        sel = [r for r in rows if r["infill_percent"] == density]
        x = range(len(sel))
        for t, colour in ((14, "#FF6F00"), (8, "#00695C"), (5, "#4DB6AC")):
            y = [100 * (r[f"mixed_min_{t}s"] / r["single_min"] - 1) for r in sel]
            ax.plot(x, y, marker="o", color=colour, label=f"{t} s je Wechsel")
        ax.axhline(0, color="#555555", lw=1)
        ax.set_xticks(list(x), [f"{r['footprint_mm']}²" for r in sel])
        ax.set_title(f"Füllung {density} %")
        ax.set_xlabel("Grundfläche in mm, Höhe 40 mm")
        ax.grid(alpha=.3)
    axes[0].set_ylabel("Druckzeit gegen 0,4-mm-Düse in %\n(unter 0: Mischdüsen schneller)")
    axes[0].legend()
    fig.tight_layout()
    fig.savefig(path, dpi=150)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("out")
    a = ap.parse_args()
    build, out = Path(a.build), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    exe = build / "src" / "Release" / "orca-slicer.exe"
    report = build / "src" / "d5x" / "Release" / "d5x_multinozzle_report.exe"
    rows = []
    for density in DENSITIES:
        for size in FOOTPRINTS:
            stl = out / f"box{size}.stl"
            write_box_stl(stl, size, size, HEIGHT)
            data = {key: slice_case(exe, report, out, stl, f"{key}_{size}_{density}", machine, process, filaments, density)
                    for key, machine, process, filaments in PAIRS}
            single, mixed, n = data["single"]["orca_estimated_time_s"], data["mixed"]["orca_estimated_time_s"], data["mixed"]["tool_changes"]
            without = mixed - n * CHANGE_TIME
            row = {"footprint_mm": size, "infill_percent": density, "single_min": round(single / 60, 1), "tool_changes": n,
                   "height_rule_ok": data["mixed"]["height_rule"]["ok"], "break_even_change_s": round((single - without) / n, 1)}
            for t in (14, 8, 5):
                row[f"mixed_min_{t}s"] = round((without + n * t) / 60, 1)
            row["single_g"], row["mixed_g"] = data["single"]["orca_filament_weight_g"], data["mixed"]["orca_filament_weight_g"]
            rows.append(row)
            print(row, flush=True)
    with open(out / "speed_study.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        w.writerows(rows)
    figure(rows, out / "speed_study.png")
    return 0


if __name__ == "__main__":
    sys.exit(main())
