#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP11 check of a multi-nozzle G-code against the Digital Twin (reachability, time).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage:
    python src/d5x/tools/mn_twin_check.py <file.gcode> <out dir> [--layers 0:12] [--twin <d5x-twin.exe>]

The twin's G-code reader understands motion (G0/G1, G90/G91) and "T<n>" lines. Klipper macros of the
D5X profile (PRINT_START, SET_PRINT_STATS_INFO, PRINT_END ...) are not motion and are dropped, as are
comments. Only the layers in --layers (default: the first 12, i.e. several groups of combined
infill) are kept, so that the simulation stays short. Runs `d5x-twin simulate` and prints its verdict
(duration_s, violations, ok); the full result is written to <out dir>/<name>_twin.json.
Tool changes themselves (dock/pick-up path) are AP2/AP9 macros and are not part of the G-code.
"""
import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEFAULT_TWIN = r"C:\dev\venvs\d5x\Scripts\d5x-twin.exe"


def strip(gcode: str, first: int, last: int) -> str:
    out, layer = [], -1
    for raw in gcode.splitlines():
        code, _, comment = raw.partition(";")
        comment, code = comment.strip(), code.strip()
        if comment in ("CHANGE_LAYER", "LAYER_CHANGE"):
            layer += 1
            if layer > last:
                break
            continue
        if not code or layer < first:
            if re.fullmatch(r"G9[01]|M8[23]|T\d+", code.upper()):
                out.append(code)
            continue
        word = code.split()[0].upper()
        if re.fullmatch(r"G[0-3]|G9[01]|M8[23]|T\d+", word):
            out.append(code)
    # the twin starts with its own default tool: select the first tool of the print before any move
    tool = next((line for line in out if re.fullmatch(r"T\d+", line.split()[0])), None)
    return "\n".join(([tool] if tool else []) + out) + "\n"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("gcode")
    ap.add_argument("out")
    ap.add_argument("--layers", default="0:12")
    ap.add_argument("--twin", default=DEFAULT_TWIN)
    a = ap.parse_args()
    first, last = (int(v) for v in a.layers.split(":"))
    src = Path(a.gcode)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    motion = out / f"{src.stem}_layers{first}-{last}_motion.gcode"
    motion.write_text(strip(src.read_text(encoding="utf-8", errors="replace"), first, last), encoding="utf-8")
    result = out / f"{src.stem}_twin.json"
    r = subprocess.run([a.twin, "simulate", str(motion), "--out", str(result)], capture_output=True, text=True)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr[-2000:], file=sys.stderr)
        return r.returncode
    verdict = json.loads(result.read_text(encoding="utf-8"))
    tools = sorted({p.get("tool") for p in verdict.get("samples", []) if isinstance(p, dict) and "tool" in p})
    print(json.dumps({"file": str(src), "layers": [first, last], "duration_s": verdict.get("duration_s"),
                      "violations": sum((verdict.get("violations") or {}).values()), "ok": verdict.get("ok"),
                      "tools_seen": tools}))
    return 0 if verdict.get("ok") else 2


if __name__ == "__main__":
    sys.exit(main())
