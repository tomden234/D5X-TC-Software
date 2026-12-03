#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP11 comparison single nozzle / mixed nozzles with the real D5X-TC profile (Orca CLI).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (from the repository root, after building with -DD5X_ENABLE=ON):
    python src/d5x/tools/mn_cli_compare.py <build dir> <output dir> [--size 40]

Slices a cube (default 40 mm) with the shipped D5X profiles through orca-slicer.exe:
    single  "D5X-TC 0.4 nozzle"    + "0.20mm Standard @D5X-TC"  / "0.12mm Fine @D5X-TC"
    mixed   "D5X-TC Mixed nozzles" + "0.20mm Mixed Infill @D5X-TC" / "0.12mm Mixed Detail @D5X-TC"
with "Generic PLA @D5X-TC" on every tool, analyses each G-code with d5x_multinozzle_report and
writes cli_compare.csv plus the G-code files into <output dir>. Uses a fresh --datadir in the output
dir, so the user's settings are never touched.
"""
import argparse
import csv
import json
import struct
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PROFILES = REPO / "resources" / "profiles" / "D5X"
TOOLS = 8

CASES = [
    ("cube_single_0.20", "D5X-TC 0.4 nozzle", "0.20mm Standard @D5X-TC", 1),
    ("cube_mixed_0.20", "D5X-TC Mixed nozzles", "0.20mm Mixed Infill @D5X-TC", TOOLS),
    ("cube_single_0.12", "D5X-TC 0.4 nozzle", "0.12mm Fine @D5X-TC", 1),
    ("cube_mixed_0.12", "D5X-TC Mixed nozzles", "0.12mm Mixed Detail @D5X-TC", TOOLS),
]


def write_cube_stl(path: Path, size: float):
    v = [(x, y, z) for z in (0, size) for y in (0, size) for x in (0, size)]
    # 12 triangles, outward normals
    faces = [(0, 2, 1), (1, 2, 3), (4, 5, 6), (5, 7, 6), (0, 1, 4), (1, 5, 4),
             (2, 6, 3), (3, 6, 7), (0, 4, 2), (2, 4, 6), (1, 3, 5), (3, 7, 5)]
    with open(path, "wb") as f:
        f.write(b"D5X AP11 test cube".ljust(80, b" "))
        f.write(struct.pack("<I", len(faces)))
        for a, b, c in faces:
            pa, pb, pc = v[a], v[b], v[c]
            u = [pb[i] - pa[i] for i in range(3)]
            w = [pc[i] - pa[i] for i in range(3)]
            n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
            f.write(struct.pack("<3f", *n))
            for p in (pa, pb, pc):
                f.write(struct.pack("<3f", *p))
            f.write(b"\0\0")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("build")
    ap.add_argument("out")
    ap.add_argument("--size", type=float, default=40.0)
    a = ap.parse_args()
    build, out = Path(a.build), Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    exe = build / "src" / "Release" / "orca-slicer.exe"
    report = build / "src" / "d5x" / "Release" / "d5x_multinozzle_report.exe"
    stl = out / f"cube{int(a.size)}.stl"
    write_cube_stl(stl, a.size)
    rows = []
    for name, machine, process, filaments in CASES:
        case_dir = out / name
        case_dir.mkdir(exist_ok=True)
        fil = ";".join([str(PROFILES / "filament" / "Generic PLA @D5X-TC.json")] * filaments)
        cmd = [str(exe), "--datadir", str(out / "datadir"),
               "--load-settings", f"{PROFILES / 'machine' / (machine + '.json')};{PROFILES / 'process' / (process + '.json')}",
               "--load-filaments", fil, "--arrange", "1", "--slice", "0", "--outputdir", str(case_dir), str(stl)]
        print(" ".join(f'"{c}"' if " " in c else c for c in cmd), flush=True)
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        (case_dir / "orca_cli.log").write_text(r.stdout + "\n" + r.stderr, encoding="utf-8")
        gcodes = sorted(case_dir.glob("*.gcode"))
        if r.returncode != 0 or not gcodes:
            print(f"  orca-slicer failed ({r.returncode}), see {case_dir / 'orca_cli.log'}", file=sys.stderr)
            continue
        gcode = out / f"{name}.gcode"
        gcode.write_bytes(gcodes[0].read_bytes())
        rep = subprocess.run([str(report), str(gcode), "--layers", str(out / f"{name}_layers.csv")],
                             capture_output=True, text=True)
        data = json.loads(rep.stdout)
        (out / f"{name}_report.json").write_text(rep.stdout, encoding="utf-8")
        t6 = next((t for t in data["tools"] if t["tool"] == 6), {"layers": 0, "combined_layers": 0, "max_extrusion_height_mm": 0})
        rows.append({
            "case": name, "machine": machine, "process": process,
            "orca_time_s": data["orca_estimated_time_s"], "orca_weight_g": data["orca_filament_weight_g"],
            "layers": data["layers"], "tool_changes": data["tool_changes"],
            "minimal_tool_changes": data["minimal_tool_changes"],
            "change_time_s": data["change_estimate"]["time_s"], "purge_g_assumed": data["change_estimate"]["purge_g"],
            "t6_layers": t6["layers"], "t6_combined_layers": t6["combined_layers"],
            "t6_max_height_mm": t6["max_extrusion_height_mm"],
            "height_rule_ok": data["height_rule"]["ok"],
        })
        print(f"  {name}: {rows[-1]}", flush=True)
    with open(out / "cli_compare.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()) if rows else ["case"], delimiter=";")
        w.writeheader()
        w.writerows(rows)
    return 0 if len(rows) == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
