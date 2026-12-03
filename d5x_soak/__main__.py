# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x-soak: run, serve, report, replay, status, stop."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if s and hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="d5x-soak", description="D5X-TC Dauerlauf im Digital Twin (nur Simulation)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("run", "serve", "report", "replay", "status", "stop", "phantom"):
        p = sub.add_parser(n)
        p.add_argument("--config")
        p.add_argument("--workdir")
        if n == "run":
            p.add_argument("--hours", type=float)
            p.add_argument("--stage", type=int)
            p.add_argument("--demo-fault", action="store_true")
            p.add_argument("--rounds", type=int, help="spätestens nach n Runden aufhören")
        if n in ("run", "replay"):
            p.add_argument("--seed", type=int)
        if n == "serve":
            p.add_argument("--port", type=int, default=8766)
        if n == "replay":
            p.add_argument("--round", type=int, required=True)
        if n == "phantom":
            p.add_argument("--port", type=int, default=7125)
            p.add_argument("--time-scale", type=float, default=20.0, help="so viel schneller als echt wird abgefahren")
            p.add_argument("--dir", help="Ordner für Dateien und Berichte (Vorgabe: neben dem Dauerlauf-Ordner, phantom)")
    a = ap.parse_args(argv)
    from . import config, report
    from .store import Store

    over = {"workdir": a.workdir, "hours": getattr(a, "hours", None), "seed": getattr(a, "seed", None), "stage": getattr(a, "stage", None)}
    try:
        cfg = config.load(a.config, **over)
    except config.GuardError as e:
        print("Abbruch:", e, file=sys.stderr)
        return 2
    if a.cmd == "run":
        from .engine import Soak

        try:
            s = Soak(cfg, a.demo_fault, max_rounds=a.rounds).main()
        except config.GuardError as e:
            print("Abbruch:", e, file=sys.stderr)
            return 2
        print(json.dumps({k: s[k] for k in ("run", "round", "errors", "new", "fixed", "stop_reason")}, ensure_ascii=False))
    elif a.cmd == "serve":
        import uvicorn

        from .service import create_app

        uvicorn.run(create_app(cfg, a.config), host="127.0.0.1", port=a.port, log_level="warning")
    elif a.cmd == "phantom":
        from .phantom import main as phantom_main

        phantom_main(cfg, a.port, a.time_scale, a.dir)
    elif a.cmd == "report":
        report.final(Store(cfg["workdir"]), cfg)
    elif a.cmd == "status":
        print(json.dumps(Store(cfg["workdir"]).read("state.json"), ensure_ascii=False, indent=1))
    elif a.cmd == "stop":
        (Path(cfg["workdir"]) / "STOP").touch()
    elif a.cmd == "replay":
        from . import jobs, slicer
        from .checks import Checker, parse_i3

        j = jobs.spec(cfg["seed"], a.round)
        r = slicer.slice_job(cfg, j, Path(cfg["workdir"]) / "replay" / j["id"])
        print(json.dumps(j), r["rc"], r["seconds"], "s")
        if not r["gcode"]:
            print(r["log"])
            return 1
        f, m = Checker(cfg, Path(cfg["workdir"]) / "lib").run(parse_i3(Path(r["gcode"]).read_text(encoding="utf-8", errors="replace")),
                                                              seed=j["round"], volume=r["volume"])
        m.pop("frames", None)
        print(m)
        for x in f:
            print("FEHLER", x.signature(j["kind"]), x.detail)
    return 0


if __name__ == "__main__":
    sys.exit(main())
