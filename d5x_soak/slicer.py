# SPDX-License-Identifier: AGPL-3.0-or-later
"""Headless slicing: OrcaSlicer CLI (0 deg) and d5x_tilt_slice (5 axes), low priority, time limit."""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from pathlib import Path

from .jobs import write_models

LOW = 0x00004000 if os.name == "nt" else 0               # BELOW_NORMAL_PRIORITY_CLASS
NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run(cmd, out: Path, timeout: float) -> dict:
    t0 = time.time()
    env = {k: v for k, v in os.environ.items() if "MOONRAKER" not in k.upper()}
    try:
        r = subprocess.run([str(c) for c in cmd], cwd=out, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace",
                           timeout=timeout, creationflags=LOW | NO_WINDOW)
        rc, txt, to = r.returncode, (r.stdout or "") + (r.stderr or ""), False
    except subprocess.TimeoutExpired as e:
        rc, txt, to = None, str(e.stdout or ""), True
    (out / "slicer.log").write_text(txt[-200_000:], encoding="utf-8")
    return {"rc": rc, "timeout": to, "seconds": round(time.time() - t0, 1), "log": txt[-1500:]}


def slice_job(cfg: dict, j: dict, out: Path) -> dict:
    """{'gcode': path|None, 'rc', 'timeout', 'seconds', 'volume'}"""
    s, repo = cfg["slicer"], Path(cfg["slicer"]["repo"])
    out.mkdir(parents=True, exist_ok=True)
    (out / "job.json").write_text(json.dumps(j, indent=1), encoding="utf-8")
    if j["kind"] == "knee":
        g = out / "knee.gcode"
        r = _run([s["tilt"], "--settings", s["tilt_settings"], "--out", g, "--knee", ",".join(str(x) for x in j["knee"]), "--knee-plan"],
                 out, s["timeout_s"])
        r.update(gcode=str(g) if g.exists() else None, volume=None, fallback=r["rc"] == 3)
        return r
    prof = repo / "resources/profiles/D5X"
    opts = {"layer-height": j["layer"], "initial-layer-print-height": 0.2, "sparse-infill-density": f"{j['infill']}%",
            "wall-loops": j["walls"], "outer-wall-speed": j["speed"]}
    if j["kind"] == "cmyk" and Path(s["cmyk_model"]).exists():
        src = Path(s["cmyk_model"])
        mixed = json.loads((src / "orca_mixed.json").read_text(encoding="utf-8"))
        lst, vol, nf = src / "assemble_list.json", None, 8 + len(mixed["slots"])
        opts = {"layer-height": 0.2, "initial-layer-print-height": 0.2, **{k.replace("_", "-"): v for k, v in mixed["options"].items()}}
    else:
        lst, vol = write_models(j, out)
        nf = max(8, j["tools"])
    fil = prof / "filament" / f"Generic {j['material']} @D5X-TC.json"
    dd = out / "datadir"
    dd.mkdir(exist_ok=True)
    cmd = [s["orca"], "--datadir", dd, "--load-settings",
           f"{prof / 'machine' / 'D5X-TC 0.4 nozzle.json'};{prof / 'process' / '0.20mm Standard @D5X-TC.json'}",
           "--load-filaments", ";".join([str(fil)] * nf), "--load-assemble-list", lst]
    cmd += [f"--{k}={v}" for k, v in opts.items()] + ["--slice", "0", "--outputdir", out]
    r = _run(cmd, out, s["timeout_s"])
    g = sorted(out.glob("*.gcode"))
    r.update(gcode=str(g[0]) if g else None, volume=vol, fallback=False)
    shutil.rmtree(dd, ignore_errors=True)
    return r
