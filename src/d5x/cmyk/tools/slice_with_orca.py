#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP12 slices a test model from make_cmyk_testmodels.py with the OrcaSlicer CLI.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Slices <model dir> (assemble_list.json + orca_mixed.json) with orca-slicer.exe and the D5X-TC
profile, then counts the tool changes in the G-code (gcode_stats).

    python slice_with_orca.py --orca <orca-slicer.exe> --repo <D5XSlicer checkout> --model <dir>
                              --out <dir> [--tolerance 1.0] [--layer-height 0.1] [--export-3mf]

--tolerance sets D5X_CMYK_TOLERANCE for the run (only a D5X build reads it; 0 = Orca behaviour).
Writes <out>/plate_1.gcode (Orca's name), <out>/stats.json and, with --export-3mf, <out>/model.3mf.
"""
import argparse
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from cmyk_common import PHYSICAL_TOOLS, cost, gcode_stats

MACHINE = r"resources\profiles\D5X\machine\D5X-TC 0.4 nozzle.json"
PROCESS = r"resources\profiles\D5X\process\0.12mm Fine @D5X-TC.json"
FILAMENT = r"resources\profiles\D5X\filament\Generic PLA @D5X-TC.json"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--orca", required=True)
    ap.add_argument("--repo", required=True, help="D5XSlicer checkout (for the D5X profile files)")
    ap.add_argument("--model", required=True, help="directory with assemble_list.json and orca_mixed.json")
    ap.add_argument("--out", required=True)
    ap.add_argument("--set", help="filament set JSON for the cost estimate (default <model>/../filamentsatz.json)")
    ap.add_argument("--tolerance", type=float, default=None)
    ap.add_argument("--layer-height", type=float, default=0.1)
    ap.add_argument("--export-3mf", action="store_true")
    ap.add_argument("--timeout", type=int, default=900)
    args = ap.parse_args()

    repo, model, out = Path(args.repo), Path(args.model), Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    datadir = out / "datadir"
    datadir.mkdir()
    mixed = json.loads((model / "orca_mixed.json").read_text(encoding="utf-8"))
    total = PHYSICAL_TOOLS + len(mixed["slots"])
    filaments = ";".join([str(repo / FILAMENT)] * total)

    cmd = [args.orca, "--datadir", str(datadir),
           "--load-settings", f"{repo / MACHINE};{repo / PROCESS}",
           "--load-filaments", filaments,
           "--load-assemble-list", str(model / "assemble_list.json"),
           "--layer-height", f"{args.layer_height}",
           "--initial-layer-print-height", "0.2"]
    for k, v in mixed["options"].items():
        # "--key=value": a bare "--bool-vector-option" is read as the flag "true" by Orca's CLI parser.
        cmd.append(f"--{k.replace('_', '-')}={v}")
    cmd += ["--slice", "0", "--outputdir", str(out)]
    if args.export_3mf:
        cmd += ["--export-3mf", "model.3mf"]
    env = dict(os.environ)
    if args.tolerance is not None:
        env["D5X_CMYK_TOLERANCE"] = f"{args.tolerance}"
    (out / "command.json").write_text(json.dumps(cmd, indent=1), encoding="utf-8")
    t0 = time.time()
    res = subprocess.run(cmd, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                         timeout=args.timeout)
    dt = time.time() - t0
    (out / "orca_stdout.txt").write_text(res.stdout + "\n--- stderr ---\n" + res.stderr, encoding="utf-8")
    gcodes = sorted(out.glob("*.gcode"))
    result = {"returncode": res.returncode, "seconds": round(dt, 1), "gcode": [g.name for g in gcodes],
              "tolerance_env": env.get("D5X_CMYK_TOLERANCE")}
    if gcodes:
        st = gcode_stats(gcodes[0])
        set_path = Path(args.set) if args.set else model.parent / "filamentsatz.json"
        if set_path.exists():
            costs = json.loads(set_path.read_text(encoding="utf-8"))["costs"]
            st["cost"] = cost(st["total_changes"], costs)
        result["stats"] = st
    (out / "stats.json").write_text(json.dumps(result, indent=1), encoding="utf-8")
    summary = {k: result[k] for k in ("returncode", "seconds", "gcode")}
    if "stats" in result:
        s = result["stats"]
        summary.update(total_changes=s["total_changes"], layers=s["layer_count"], tools=s["tools_used"],
                       orca_time=s["orca_time_estimate"])
    print(json.dumps(summary))
    return 0 if res.returncode == 0 and gcodes else 1


if __name__ == "__main__":
    raise SystemExit(main())
