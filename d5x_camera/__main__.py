# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x_camera: serve (local page for the slicer), targets (boards as PDF/SVG), mock (webcam mock)."""
from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="d5x_camera")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("serve")
    s.add_argument("--port", type=int, default=8767)
    s.add_argument("--data", default=str(Path.home() / "d5x_camera"), help="Ordner für d5x_cameras.json und Bilder")
    t = sub.add_parser("targets")
    t.add_argument("out")
    m = sub.add_parser("mock")
    m.add_argument("--port", type=int, default=8768)
    a = ap.parse_args(argv)
    if a.cmd == "serve":
        import uvicorn

        from .service import create_app

        uvicorn.run(create_app(a.data), host="127.0.0.1", port=a.port, log_level="warning")
    elif a.cmd == "targets":
        from .targets import write

        for f in write(Path(a.out)):
            print(f)
    else:
        from .mock import serve

        serve(a.port)
        print(f"http://127.0.0.1:{a.port}/webcam/?action=snapshot", flush=True)
        while True:
            time.sleep(1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
