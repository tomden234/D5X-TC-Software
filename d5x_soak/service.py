# SPDX-License-Identifier: AGPL-3.0-or-later
"""Local HTTP service (127.0.0.1) with the live page for the slicer and the browser."""
from __future__ import annotations

import subprocess
import sys
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel, Field

from . import config, engine, report
from .store import Store

FILES = {"PROTOKOLL.html", "PROTOKOLL.pdf", "PROTOKOLL.md", "BERICHT.md", "ZWISCHENBERICHT.md", "fehlerrate.png", "abweichung.png", "zeitleiste.png"}
MIME = {"md": "text/plain; charset=utf-8", "html": "text/html; charset=utf-8", "pdf": "application/pdf", "png": "image/png"}
FIELDS = ("zeit", "auftrag", "seed", "runde", "text", "code", "signatur", "ursache", "aktion", "anzahl", "wiederholt", "demo", "detail")


class StartRequest(BaseModel):
    hours: float = Field(..., gt=0, le=72)
    demo_fault: bool = False


def guard_local(request: Request):
    """Only pages of this service may press buttons (no cross-site requests, no DNS rebinding)."""
    host = (request.headers.get("host") or "").rsplit(":", 1)[0]
    if host not in ("127.0.0.1", "localhost", "testserver") or request.headers.get("x-d5x") != "1":
        raise HTTPException(403, "nur von der lokalen Seite aus")


def create_app(cfg: dict, cfg_path: str | None = None) -> FastAPI:
    app = FastAPI(title="DTC (5X) Dauerlauf")
    st = Store(cfg["workdir"])
    page = Path(__file__).with_name("live.html")

    def running() -> bool:
        try:
            return engine.pid_alive(int(st.path("run.lock").read_text()))
        except (OSError, ValueError):
            return False

    @app.get("/", response_class=HTMLResponse)
    def index():
        return page.read_text(encoding="utf-8")

    @app.get("/api/state")
    def state():
        s = st.read("state.json") or {}
        ev = st.events(s["run"]) if s.get("run") else []
        err = [{k: e.get(k) for k in FIELDS} for e in ev if e["typ"] == "fehler"][-200:][::-1]
        return {"state": s, "errors": err, "running": running(), "now": time.time(), "heartbeat": st.read("heartbeat.json") or {}, "reviews": report.reviews(st),
                "paused": st.path("PAUSE").exists(), "stopping": st.path("STOP").exists(), "files": [f for f in sorted(FILES) if st.path(f).exists()],
                "default_hours": cfg["hours"]}

    @app.get("/api/live")
    def live():
        return st.read("live.json") or {"job": None, "frames": []}

    @app.post("/api/start")
    def start(r: StartRequest, request: Request):
        guard_local(request)
        config.guard(cfg)
        if running():
            raise HTTPException(409, "es läuft schon ein Dauerlauf")
        cmd = [sys.executable, "-m", "d5x_soak", "run", "--hours", str(r.hours), "--workdir", str(cfg["workdir"])]
        cmd += (["--config", cfg_path] if cfg_path else []) + (["--demo-fault"] if r.demo_fault else [])
        with open(st.path("run.log"), "ab") as log:
            subprocess.Popen(cmd, cwd=Path(__file__).resolve().parents[1], stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                             creationflags=0x00004000 | 0x08000000 | 0x00000200 if sys.platform == "win32" else 0)
        return {"ok": True}

    @app.post("/api/pause")
    def pause(request: Request):
        guard_local(request)
        p = st.path("PAUSE")
        if p.exists():
            p.unlink()
        else:
            p.touch()
        return {"paused": p.exists()}

    @app.post("/api/stop")
    def stop(request: Request):
        guard_local(request)
        st.path("STOP").touch()
        return {"ok": True}

    @app.get("/files/{name}")
    def files(name: str):
        if name not in FILES or not st.path(name).exists():
            raise HTTPException(404)
        return FileResponse(st.path(name), media_type=MIME[name.rsplit(".", 1)[1]])

    return app
