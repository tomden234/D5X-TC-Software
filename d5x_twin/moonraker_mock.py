# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - local Moonraker test server (mock printer) for the live connection (DT2).
"""Moonraker mock.

A small stand-in for Moonraker + Klipper so that the live connection can be tested without a printer.
It binds to 127.0.0.1 only and implements the parts of the Moonraker API the twin uses:

HTTP   GET  /server/info, /printer/info, /printer/objects/list
       GET  /printer/objects/query?toolhead&motion_report=live_position   (Moonraker query syntax)
       POST /printer/objects/query   {"objects": {...}}
       POST /printer/gcode/script    {"script": "..."}  (or ?script=...)
WS     /websocket  JSON-RPC 2.0: server.info, printer.info, printer.objects.list, printer.objects.query,
       printer.objects.subscribe (then "notify_status_update" every `interval` s), printer.gcode.script

The mock printer executes G0/G1 (X Y Z = bed coordinates, A B = bed angles, provisional I3 dialect) with
the twin's own Klipper-like planner in real time (scaled by `time_scale`) and reports the joint positions
in the proposed object `d5x_kinematics` (carriage_z, slider, bed_angles, tool_axis, tool), which the
Klipper module (AP9) is asked to provide (Schnittstellenwunsch). It records every received script, so tests
can verify that nothing forbidden (heating, extrusion) was sent.
"""
from __future__ import annotations

import asyncio
import re
import threading
import time
from urllib.parse import parse_qsl

import numpy as np
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect

from .planner import plan as make_plan


class MockPrinter:
    def __init__(self, kin, time_scale: float = 1.0, start=(0.0, 0.0, 50.0)):
        self.kin = kin
        self.time_scale = time_scale
        self.lock = threading.Lock()
        self.pos = {"X": start[0], "Y": start[1], "Z": start[2], "E": 0.0, "A": 0.0, "B": 0.0}
        self.relative = False
        self.tool = 3
        self.axis = (0.0, 0.0, 1.0)
        self.homed_axes = "xyz"
        self.limits = {"max_velocity": 300.0, "max_accel": 3000.0, "square_corner_velocity": 5.0}
        self.heaters = {"extruder": {"temperature": 25.0, "target": 0.0}, "heater_bed": {"temperature": 24.0, "target": 0.0}}
        self.print_state = "standby"
        self.filename = ""
        self.klippy_state = "ready"
        self.received: list[str] = []
        self.motions: list = []      # queued plans: (plan, wall-clock start)
        self.t0 = time.time()

    # ------------------------------------------------------------------ motion
    def _current(self):
        """Current (point_bed, bed_angles, velocity) incl. queued motions (Klipper executes them in order)."""
        now = time.time()
        while self.motions:
            pl, ts = self.motions[0]
            t = (now - ts) * self.time_scale
            if t >= pl.duration:
                self.motions.pop(0)
                continue
            if t < 0:                                  # queued, not started: rest at its start point
                p, n, b = pl.config(-1, 0.0)
                return np.asarray(p, float), b, np.zeros(3)
            smp = pl.at(t)
            p, n, b = pl.config(smp.move, smp.s)
            mv = pl.moves[smp.move]
            d = (mv.p1 - mv.p0) / mv.move_d if mv.kind == "linear" else np.zeros(3)
            return np.asarray(p, float), b, d * smp.sd
        return np.array([self.pos["X"], self.pos["Y"], self.pos["Z"]]), (self.pos["A"], self.pos["B"]), np.zeros(3)

    def busy(self) -> bool:
        with self.lock:
            self._current()
            return bool(self.motions)

    def _queue_moves(self, start: dict, moves: list[dict]):
        path = [{"p": [start["X"], start["Y"], start["Z"]], "bed": [start["A"], start["B"]], "n": list(self.axis),
                 "tool": self.tool}] + moves
        pl = make_plan(path, self.kin, self.limits)
        t_start = time.time()
        if self.motions:
            last, ts = self.motions[-1]
            t_start = max(t_start, ts + last.duration / self.time_scale)
        self.motions.append((pl, t_start))

    # ------------------------------------------------------------------ G-code
    def run_script(self, script: str) -> str:
        with self.lock:
            self.received.append(script)
            moves = []
            start = dict(self.pos)
            for raw in script.splitlines():
                line = raw.split(";")[0].strip().upper()
                if not line:
                    continue
                cmd = line.split()[0]
                if cmd in ("G0", "G1"):
                    words = dict((w[0], w[1:]) for w in re.findall(r"[A-Z][-+]?[0-9.]*", line))
                    f = float(words["F"]) / 60.0 if "F" in words else None
                    for k in "XYZEAB":
                        if k in words and words[k] not in ("", "+", "-"):
                            v = float(words[k])
                            self.pos[k] = self.pos[k] + v if self.relative else v
                    mv = {"p": [self.pos["X"], self.pos["Y"], self.pos["Z"]], "bed": [self.pos["A"], self.pos["B"]],
                          "n": list(self.axis), "tool": self.tool}
                    if f:
                        mv["f"] = f
                    moves.append(mv)
                elif cmd == "G90":
                    self.relative = False
                elif cmd == "G91":
                    self.relative = True
                elif cmd == "G28":
                    self.pos.update(X=0.0, Y=0.0, Z=50.0, A=0.0, B=0.0)
                    self.homed_axes = "xyz"
                elif cmd in ("M104", "M109", "M140", "M190"):
                    m = re.search(r"S([-+]?[0-9.]+)", line)
                    h = "extruder" if cmd in ("M104", "M109") else "heater_bed"
                    self.heaters[h]["target"] = float(m.group(1)) if m else 0.0
                elif cmd == "SET_VELOCITY_LIMIT":
                    for key, name in (("VELOCITY", "max_velocity"), ("ACCEL", "max_accel"), ("SQUARE_CORNER_VELOCITY", "square_corner_velocity")):
                        m = re.search(key + r"=([0-9.]+)", line)
                        if m:
                            self.limits[name] = float(m.group(1))
                elif cmd == "M204":
                    m = re.search(r"[SPT]([0-9.]+)", line[4:])
                    if m:
                        self.limits["max_accel"] = float(m.group(1))
                elif re.match(r"T\d+$", cmd):
                    self.tool = int(cmd[1:])
            if moves:
                self._queue_moves(start, moves)
        return "ok"

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        with self.lock:
            p, b, v = self._current()
            st = self.kin.state(p, self.axis, b, self.tool)
            return {
                "webhooks": {"state": self.klippy_state, "state_message": "Printer is ready (mock)"},
                "print_stats": {"state": self.print_state, "filename": self.filename},
                "toolhead": {"position": [float(p[0]), float(p[1]), float(p[2]), self.pos["E"], float(b[0]), float(b[1])],
                             "homed_axes": self.homed_axes, "extruder": "extruder", **self.limits},
                "motion_report": {"live_position": [float(p[0]), float(p[1]), float(p[2]), self.pos["E"], float(b[0]), float(b[1])],
                                  "live_velocity": float(np.linalg.norm(v))},
                "extruder": dict(self.heaters["extruder"]),
                "heater_bed": dict(self.heaters["heater_bed"]),
                "d5x_kinematics": {"carriage_z": st.head.zc.round(4).tolist(), "slider": st.bed.slider.round(4).tolist(),
                                   "bed_angles": [float(b[0]), float(b[1])], "tool_axis": list(self.axis), "tool": self.tool},
            }

    def eventtime(self) -> float:
        return round(time.time() - self.t0, 4)


def _select(status: dict, objects: dict) -> dict:
    out = {}
    for name, fields in objects.items():
        if name not in status:
            continue
        if not fields:
            out[name] = status[name]
        else:
            out[name] = {k: status[name][k] for k in fields if k in status[name]}
    return out


def _parse_query(params) -> dict:
    return {k: ([x for x in v.split(",") if x] if v else None) for k, v in params}


def create_app(kin, printer: MockPrinter | None = None, interval: float = 0.05):
    pr = printer or MockPrinter(kin)
    app = FastAPI(title="Moonraker mock (D5X-TC twin)")
    app.state.printer = pr

    def server_info():
        return {"klippy_connected": True, "klippy_state": pr.klippy_state, "moonraker_version": "mock-dt2",
                "api_version": [1, 5, 0], "components": ["mock"]}

    def printer_info():
        return {"state": pr.klippy_state, "state_message": "Printer is ready (mock)", "hostname": "d5x-mock",
                "software_version": "mock-dt2", "klipper_path": "", "python_path": ""}

    @app.get("/server/info")
    def http_server_info():
        return {"result": server_info()}

    @app.get("/printer/info")
    def http_printer_info():
        return {"result": printer_info()}

    @app.get("/printer/objects/list")
    def http_list():
        return {"result": {"objects": sorted(pr.status())}}

    @app.get("/printer/objects/query")
    def http_query_get(request: Request):
        objs = _parse_query(parse_qsl(str(request.url.query), keep_blank_values=True))
        return {"result": {"eventtime": pr.eventtime(), "status": _select(pr.status(), objs)}}

    @app.post("/printer/objects/query")
    async def http_query_post(request: Request):
        body = await request.json()
        return {"result": {"eventtime": pr.eventtime(), "status": _select(pr.status(), body.get("objects", {}))}}

    @app.post("/printer/gcode/script")
    async def http_gcode(request: Request):
        script = request.query_params.get("script")
        if script is None:
            try:
                script = (await request.json()).get("script", "")
            except Exception:
                script = ""
        await asyncio.to_thread(pr.run_script, script)
        return {"result": "ok"}

    @app.websocket("/websocket")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        subs: dict = {}
        stop = asyncio.Event()

        async def pusher():
            while not stop.is_set():
                await asyncio.sleep(interval)
                if subs:
                    try:
                        await websocket.send_json({"jsonrpc": "2.0", "method": "notify_status_update",
                                                   "params": [_select(pr.status(), subs), pr.eventtime()]})
                    except Exception:
                        return

        task = asyncio.create_task(pusher())
        try:
            while True:
                msg = await websocket.receive_json()
                mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
                if method == "server.info":
                    res = server_info()
                elif method == "printer.info":
                    res = printer_info()
                elif method == "printer.objects.list":
                    res = {"objects": sorted(pr.status())}
                elif method == "printer.objects.query":
                    res = {"eventtime": pr.eventtime(), "status": _select(pr.status(), params.get("objects", {}))}
                elif method == "printer.objects.subscribe":
                    subs.clear()
                    subs.update(params.get("objects", {}))
                    res = {"eventtime": pr.eventtime(), "status": _select(pr.status(), subs)}
                elif method == "printer.gcode.script":
                    await asyncio.to_thread(pr.run_script, params.get("script", ""))
                    res = "ok"
                else:
                    await websocket.send_json({"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"Method not found: {method}"}})
                    continue
                await websocket.send_json({"jsonrpc": "2.0", "id": mid, "result": res})
        except WebSocketDisconnect:
            pass
        finally:
            stop.set()
            task.cancel()

    return app


def _ws_impl() -> str:
    """uvicorn websocket implementation: the sans-I/O one where available (no deprecation warning)."""
    try:
        import uvicorn.protocols.websockets.websockets_sansio_impl  # noqa: F401

        return "websockets-sansio"
    except Exception:
        return "auto"


class MockServer:
    """Runs the mock in a background thread on 127.0.0.1 (port 0 = free port)."""

    def __init__(self, kin, port: int = 0, time_scale: float = 1.0, interval: float = 0.05):
        import socket

        import uvicorn

        self.printer = MockPrinter(kin, time_scale)
        self.app = create_app(kin, self.printer, interval)
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.sock.bind(("127.0.0.1", port))
        self.port = self.sock.getsockname()[1]
        self.server = uvicorn.Server(uvicorn.Config(self.app, log_level="warning", ws=_ws_impl()))
        self.thread = threading.Thread(target=self.server.run, kwargs={"sockets": [self.sock]}, daemon=True)

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, timeout: float = 10.0) -> "MockServer":
        self.thread.start()
        t0 = time.time()
        while not self.server.started:
            if time.time() - t0 > timeout:
                raise RuntimeError("mock server did not start")
            time.sleep(0.02)
        return self

    def stop(self):
        self.server.should_exit = True
        self.thread.join(timeout=5)
        try:
            self.sock.close()
        except OSError:
            pass

    def __enter__(self):
        return self.start()

    def __exit__(self, *a):
        self.stop()


def main(port: int = 7125, time_scale: float = 1.0):
    import uvicorn

    from . import Kinematics, load_machine

    kin = Kinematics(load_machine())
    uvicorn.run(create_app(kin, MockPrinter(kin, time_scale)), host="127.0.0.1", port=port, log_level="info", ws=_ws_impl())
