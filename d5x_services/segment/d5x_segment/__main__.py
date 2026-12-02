# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Command line:

    python -m d5x_segment serve [--port 0] [--token T] [--preload cpu|cuda|auto|none]
    python -m d5x_segment run MESH.stl [--mode auto|click] [--face N] [--quality fast|normal|high]
                                       [--backend auto|cgal_sdf|geosam2] [--out labels.json]
    python -m d5x_segment info
    python -m d5x_segment bench [--models minifigure,mechanical,organic] [--out bench.json]
"""
from __future__ import annotations

import argparse
import json
import sys


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="d5x_segment", description="D5X segmentation service (I2)")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve", help="run the local HTTP service")
    s.add_argument("--port", type=int, default=0)
    s.add_argument("--token", default=None)
    s.add_argument("--preload", default="none", choices=["none", "auto", "cpu", "cuda"])
    s.add_argument("--verbose", action="store_true")
    r = sub.add_parser("run", help="segment one mesh file")
    r.add_argument("mesh")
    r.add_argument("--mode", default="auto", choices=["auto", "click"])
    r.add_argument("--face", type=int, action="append", default=[])
    r.add_argument("--quality", default="normal", choices=["fast", "normal", "high"])
    r.add_argument("--backend", default="auto", choices=["auto", "cgal_sdf", "geosam2"])
    r.add_argument("--device", default="auto", choices=["auto", "cpu", "cuda"])
    r.add_argument("--out", default=None)
    sub.add_parser("info", help="show available backends and devices")
    b = sub.add_parser("bench", help="runtime benchmark on the procedural test models")
    b.add_argument("--models", default="minifigure,mechanical,organic")
    b.add_argument("--out", default=None)
    b.add_argument("--skip-geosam2", action="store_true")
    a = p.parse_args(argv)

    if a.cmd == "serve":
        from .server import serve
        serve(a.port, a.token, preload=a.preload, verbose=a.verbose)
        return 0
    if a.cmd == "info":
        from . import backends, health
        print(json.dumps({"health": health(), "backends": backends.availability()}, indent=2))
        return 0
    if a.cmd == "run":
        import trimesh
        from . import segment
        from .mesh import Mesh, mesh_to_i2
        tm = trimesh.load(a.mesh, force="mesh", process=False)
        mesh = Mesh(tm.vertices, tm.faces)
        req = {"i2_version": "0.1", "mode": a.mode, "mesh": mesh_to_i2(mesh), "quality": a.quality,
               "backend": a.backend, "device": a.device, "labels_format": "list"}
        if a.mode == "click":
            req["clicks"] = [{"face": f} for f in a.face]
        res = segment(req)
        text = json.dumps(res)
        if a.out:
            with open(a.out, "w", encoding="utf-8") as fh:
                fh.write(text)
        summary = {k: res.get(k) for k in ("status", "backend", "device", "selected_segment", "timing_s",
                                            "warnings", "error")}
        summary["segments"] = [(s["id"], s["name"], s["face_count"]) for s in res.get("segments", [])]
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0 if res["status"] == "ok" else 1
    if a.cmd == "bench":
        from .bench import run_bench
        run_bench(a.models.split(","), a.out, skip_geosam2=a.skip_geosam2)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
