# SPDX-License-Identifier: AGPL-3.0-or-later
"""Self-improvement with limits. Stage 1: lower a planner limit in autotune.json; stage 2: scaffold with a
failing case. Both only as a commit on auto/<date>-<signature> in a private clone of the twin repository.
Never main, never a merge, never a push, never a safety limit."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date
from pathlib import Path

from .config import SAFETY_KEYS, GuardError, inside



def _planner() -> dict:
    from d5x_twin import load_machine
    from d5x_twin.planner import planner_limits

    return planner_limits(load_machine())


_P = _planner()
# only speeds and accelerations, only downwards, with a floor; references from I1 dynamics.planner
TUNABLE = {"max_accel": (_P["max_accel"], 500.0), "max_velocity": (_P["max_velocity"], 50.0), "tilt_rate_max": (8.0, 1.0), "tilt_accel_max": (80.0, 10.0),
           "head_tilt_rate_max": (20.0, 2.0), "head_tilt_accel_max": (200.0, 20.0), "carriage_speed_max": (1000.0, 200.0),
           "slider_speed_max": (50.0, 5.0), "square_corner_velocity": (5.0, 1.0)}
BY_CODE = {"motor_delta": ["max_accel"], "belt_force": ["max_accel"], "arm_buckling": ["max_accel"], "motor_bed": ["tilt_accel_max", "max_accel"]}


def check_proposal(old: dict, new: dict) -> None:
    for k, v in new.items():
        if k in SAFETY_KEYS or k not in TUNABLE:
            raise GuardError(f"{k} darf nicht automatisch geaendert werden")
        ref = float(old.get(k, TUNABLE[k][0]))
        if not TUNABLE[k][1] <= float(v) < ref:
            raise GuardError(f"{k}: nur herunter bis {TUNABLE[k][1]} erlaubt ({ref} -> {v})")


def propose(code: str, opts: dict) -> list[dict]:
    """Candidates for a dynamics finding, gentlest first."""
    out = []
    for scale in (0.8, 0.6, 0.4, 0.25, 0.12, 0.06, 0.03):
        n = {}
        for k in BY_CODE.get(code, []):
            ref = float(opts.get(k, TUNABLE[k][0]))
            v = round(ref * scale, 3)
            if v >= TUNABLE[k][1]:
                n[k] = v
        if n:
            out.append(n)
    return out


class Branches:
    def __init__(self, workdir: Path, source: Path, bundle_dir: Path | None, run: str):
        self.work, self.src, self.bundles, self.run = Path(workdir), Path(source), bundle_dir, run
        self.repo = inside(self.work, self.work / "repo")

    def git(self, *a, cwd=None, check=True):
        return subprocess.run(["git", "-c", "user.name=D5X Dauerlauf", "-c", "user.email=soak@localhost", "-c", "core.autocrlf=false", *a],
                              cwd=cwd or self.repo, check=check, capture_output=True, text=True, encoding="utf-8", errors="replace").stdout.strip()

    def prepare(self):
        if not (self.repo / ".git").exists():
            self.work.mkdir(parents=True, exist_ok=True)
            self.git("clone", "-q", "--no-hardlinks", str(self.src), str(self.repo), cwd=self.work)
            self.git("remote", "remove", "origin")          # nothing can be pushed from here
        if not (self.repo / ".git" / "d5x_base").exists():
            (self.repo / ".git" / "d5x_base").write_text(self.git("rev-parse", "HEAD"), encoding="utf-8")
        return (self.repo / ".git" / "d5x_base").read_text(encoding="utf-8").strip()

    def backup(self) -> str | None:
        if not self.bundles:
            return None
        Path(self.bundles).mkdir(parents=True, exist_ok=True)
        f = Path(self.bundles) / f"d5x-twin_dauerlauf_{self.run}.bundle"
        self.git("bundle", "create", str(f), "--all")
        return str(f)

    def commit(self, sig: str, stage: int, files: dict[str, str], message: str, test: str | None) -> dict:
        base = self.prepare()
        bundle = self.backup()
        branch = f"auto/{date.today():%Y-%m-%d}-{sig[:60]}"
        if self.git("branch", "--list", branch):
            return {"branch": branch, "commit": self.git("rev-parse", "--short", branch), "test": "schon vorhanden", "bundle": bundle, "neu": False}
        self.git("checkout", "-q", "-B", branch, base)
        for rel, txt in files.items():
            if not rel.startswith("auto/"):
                raise GuardError(f"automatische Aenderungen nur unter auto/: {rel}")
            p = inside(self.repo, self.repo / rel)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(txt, encoding="utf-8", newline="\n")
        status = "kein Test"
        if test:
            env = dict(os.environ, PYTHONPATH=str(self.repo))
            r = subprocess.run([sys.executable, "-m", "pytest", "-q", test], cwd=self.repo, env=env, capture_output=True, text=True, timeout=900)
            status = "bestanden" if r.returncode == 0 else "rot (Fall reproduziert, Korrektur offen)" if stage == 2 else "nicht bestanden"
        self.git("add", "auto")
        self.git("commit", "-q", "-m", message + f"\n\nAutomatischer Vorschlag Stufe {stage}. Nicht gemergt, Pruefung durch Claude, Entscheidung durch Tom.")
        out = {"branch": branch, "commit": self.git("rev-parse", "--short", "HEAD"), "test": status, "neu": True}
        self.git("checkout", "-q", "--detach", base)
        out["bundle"] = self.backup() or bundle
        return out


TEST = '''# SPDX-License-Identifier: AGPL-3.0-or-later
"""Automatically written by d5x_soak (DT3) for signature {sig}."""
import json
from pathlib import Path

from d5x_soak import checks, config

HERE = Path(__file__).parent


def test_case(tmp_path):
    c = checks.Checker(config.load(), tmp_path, collision={col})
    prog = checks.parse_i3((HERE / "case.gcode").read_text(encoding="utf-8"))
    opts = json.loads((HERE / "opts.json").read_text(encoding="utf-8"))
    tune = json.loads((HERE / "autotune.json").read_text(encoding="utf-8")) if (HERE / "autotune.json").exists() else {{}}
    found, _ = c.run(prog, full=True, opts={{**opts, **tune}}, dynamics={dyn})
    assert not [f for f in found if f.kind == "{kind}" and f.code == "{code}"]
'''


def files_for(sig, f, gcode, opts, tune, text) -> tuple[dict, str]:
    d = f"auto/{sig[:60]}"
    fs = {f"{d}/case.gcode": gcode, f"{d}/opts.json": json.dumps(opts), f"{d}/VORSCHLAG.md": text,
          f"{d}/test_case.py": TEST.format(sig=sig, col=f.kind == "collision", dyn=f.kind == "dynamics", kind=f.kind, code=f.code)}
    if tune:
        fs[f"{d}/autotune.json"] = json.dumps(tune, indent=1)
    return fs, f"{d}/test_case.py"
