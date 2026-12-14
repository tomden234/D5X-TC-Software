# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - local Moonraker test server (mock printer) for the live connection (DT2).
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
import math
import re
import threading
import time
from urllib.parse import parse_qsl

import numpy as np
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse

from .planner import plan as make_plan

_WORKER_KIN = None


def _worker_init(kin):
    global _WORKER_KIN
    _WORKER_KIN = kin


def _worker_plan(path, limits):
    return make_plan(path, _WORKER_KIN, limits)


class GcodeError(Exception):
    """A command that Klipper would refuse: Moonraker answers 400 with the message."""


class MockPrinter:
    N_TOOLS = 10                        # CAD v18: 10 Docks T0-T9 (vorher 8)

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
        # D5X: 8 tool slots, bed inner and outer zone, heated chamber; temperatures follow the targets with a time
        # constant (simulated). Names as the slicer queries them.
        for i in range(1, self.N_TOOLS):
            self.heaters[f"extruder{i}"] = {"temperature": 25.0, "target": 0.0}
        self.heaters["heater_generic bed_outer"] = {"temperature": 24.0, "target": 0.0}
        self.heaters["heater_generic chamber"] = {"temperature": 24.0, "target": 0.0}
        self.heat_tau = {"heater_bed": 90.0, "heater_generic bed_outer": 120.0, "heater_generic chamber": 400.0}   # s, nozzles 25 s
        self.heat_max = {"heater_bed": 120.0, "heater_generic bed_outer": 120.0, "heater_generic chamber": 55.0}   # others 300
        self._heat_t = time.time()
        self.heat_model = None       # optional: f(name, true_t, target, amb, tau, dt) -> (true, shown); None = first order, exact
        self._true_t: dict = {}
        self.print_state = "standby"
        self.filename = ""
        self.klippy_state = "ready"
        self.received: list[str] = []
        self.motions: list = []      # queued plans: (plan, wall-clock start)
        self.t0 = time.time()
        self.tags: dict = {}         # id(plan) -> number of the plan's first G-code move (phantom printer)
        self.move_no = -1            # number of the move being executed (tagged scripts only)
        self.move_f = 0.0            # the same with the fraction done: 12.4 = 40 % of move 12
        self.paused_at: float | None = None
        self.next_tag: int | None = None
        self._plan_lock = threading.Lock()
        self.plan_pool = None        # set by use_plan_process(): plan in a worker process

    # ------------------------------------------------------------------ motion
    def _current(self):
        """Current (point_bed, bed_angles, velocity) incl. queued motions (Klipper executes them in order)."""
        now = self.paused_at or time.time()
        while self.motions:
            pl, ts = self.motions[0]
            t = (now - ts) * self.time_scale
            if t >= pl.duration:
                tag = self.tags.pop(id(pl), None)
                if tag is not None:
                    self.move_no = tag[0] + tag[1] - 1
                    self.move_f = float(tag[0] + tag[1])
                self.motions.pop(0)
                continue
            if t < 0:                                  # queued, not started: rest at its start point
                p, n, b = pl.config(-1, 0.0)
                return np.asarray(p, float), b, np.zeros(3)
            smp = pl.at(t)
            tag = self.tags.get(id(pl))
            if tag is not None:
                mv0 = pl.moves[smp.move]
                k = min(int(getattr(mv0, "segment", smp.move + 1)) - 1, tag[1] - 1)   # path index 0 is the start point
                self.move_no = tag[0] + k
                self.move_f = tag[0] + k + (min(1.0, max(0.0, smp.s / mv0.move_d)) if mv0.move_d > 0 else 1.0)
            p, n, b = pl.config(smp.move, smp.s)
            mv = pl.moves[smp.move]
            d = (mv.p1 - mv.p0) / mv.move_d if mv.kind == "linear" else np.zeros(3)
            return np.asarray(p, float), b, d * smp.sd
        return np.array([self.pos["X"], self.pos["Y"], self.pos["Z"]]), (self.pos["A"], self.pos["B"]), np.zeros(3)

    def busy(self) -> bool:
        with self.lock:
            self._current()
            return bool(self.motions)

    def _queue_moves(self, start: dict, moves: list[dict], axis, tool, limits: dict, tag):
        """Plan outside the state lock (planning 200 lines takes up to a second; the live view keeps reading the
        position meanwhile), then append. _plan_lock keeps the plans in the order of the scripts."""
        path = [{"p": [start["X"], start["Y"], start["Z"]], "bed": [start["A"], start["B"]], "n": list(axis),
                 "tool": tool}] + moves
        if self.plan_pool is not None:
            # own process: the planning does not hold this process's interpreter lock, the live view stays fluid
            pl = self.plan_pool.submit(_worker_plan, path, limits).result()
        else:
            pl = make_plan(path, self.kin, limits)
        with self.lock:
            t_start = time.time()
            if self.motions:
                last, ts = self.motions[-1]
                t_start = max(t_start, ts + last.duration / self.time_scale)
            self.motions.append((pl, t_start))
            if tag is not None:
                self.tags[id(pl)] = (tag, len(moves))

    def use_plan_process(self) -> bool:
        """Plan in one worker process (phantom printer at 20x and more: planning would starve the live view)."""
        try:
            from concurrent.futures import ProcessPoolExecutor

            self.plan_pool = ProcessPoolExecutor(1, initializer=_worker_init, initargs=(self.kin,))
            self.plan_pool.submit(int, 0).result(timeout=120)
            return True
        except Exception:
            self.plan_pool = None
            return False

    # ------------------------------------------------------------------ playback control (phantom printer)
    def pause(self):
        with self.lock:
            if self.paused_at is None:
                self.paused_at = time.time()

    def resume(self):
        with self.lock:
            if self.paused_at is not None:
                d = time.time() - self.paused_at
                self.motions = [(pl, ts + d) for pl, ts in self.motions]
                self.paused_at = None

    def set_time_scale(self, scale: float):
        """Change the speed without a jump: the running plan keeps its position."""
        with self.lock:
            now = self.paused_at or time.time()
            old, self.time_scale = self.time_scale, float(scale)
            self.motions = [(pl, now - (now - ts) * old / self.time_scale) for pl, ts in self.motions]

    def run_tagged(self, script: str, first_move: int) -> str:
        """run_script, remembering that the script's first G0/G1 is move number first_move."""
        with self.lock:
            self.next_tag = first_move
        return self.run_script(script)

    # ------------------------------------------------------------------ G-code
    def run_script(self, script: str) -> str:
        with self._plan_lock:
            job = self._parse_script(script)
            if job:
                self._queue_moves(*job)
        return "ok"

    def _parse_script(self, script: str):
        """Apply the script to the printer state; returns what is to be planned (or None)."""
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
                elif cmd in ("M104", "M109", "M140", "M190", "M141", "M191"):
                    m = re.search(r"S([-+]?[0-9.]+)", line)
                    t = re.search(r"\bT(\d)", line[4:])
                    h = (self._tool_heater(int(t.group(1)) if t else self.tool) if cmd in ("M104", "M109")
                         else "heater_bed" if cmd in ("M140", "M190") else "heater_generic chamber")
                    self._target(h, float(m.group(1)) if m else 0.0)
                    if cmd in ("M140", "M190"):
                        self._target("heater_generic bed_outer", float(m.group(1)) if m else 0.0)
                elif cmd in ("PRINT_START", "START_PRINT"):
                    w = dict(re.findall(r"([A-Z0-9_]+)=([-+]?[0-9.]+)\b", line))
                    if "BED_TEMP" in w:          # assumption: the outer zone follows the inner one unless given
                        self._target("heater_bed", float(w["BED_TEMP"]))
                        self._target("heater_generic bed_outer", float(w.get("BED_OUTER_TEMP", w["BED_TEMP"])))
                    if "CHAMBER_TEMP" in w:
                        self._target("heater_generic chamber", float(w["CHAMBER_TEMP"]))
                    for i in range(self.N_TOOLS):
                        if f"T{i}_TEMP" in w:
                            self._target(self._tool_heater(i), float(w[f"T{i}_TEMP"]))
                    if "TOOL" in w and "TOOL_TEMP" in w:
                        self._target(self._tool_heater(int(float(w["TOOL"]))), float(w["TOOL_TEMP"]))
                elif cmd in ("PRINT_END", "END_PRINT", "TURN_OFF_HEATERS"):
                    for h in self.heaters.values():
                        h["target"] = 0.0
                elif cmd == "SET_HEATER_TEMPERATURE":
                    hm, tm = re.search(r"HEATER=(\S+)", line), re.search(r"TARGET=([0-9.]+)", line)
                    if hm:
                        name = hm.group(1).lower()
                        name = name if name in self.heaters else "heater_generic " + name
                        if name in self.heaters:
                            self._target(name, float(tm.group(1)) if tm else 0.0)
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
            if not moves:
                return None
            tag, self.next_tag = self.next_tag, None
            return start, moves, list(self.axis), self.tool, dict(self.limits), tag

    @staticmethod
    def _tool_heater(i: int) -> str:
        return "extruder" if i <= 0 else f"extruder{min(i, MockPrinter.N_TOOLS - 1)}"

    def _target(self, name: str, value: float):
        self.heaters[name]["target"] = max(0.0, min(value, self.heat_max.get(name, 300.0)))

    def _heat(self):
        """Simulated heaters: first order towards the target (time scaled like the motion). Nothing real is heated."""
        now = self.paused_at or time.time()
        dt = (now - self._heat_t) * self.time_scale
        self._heat_t = now
        for name, h in self.heaters.items():
            amb = 24.0 if name != "extruder" and not name.startswith("extruder") else 25.0
            tau = self.heat_tau.get(name, 25.0)
            if self.heat_model is not None:
                tr, shown = self.heat_model(name, self._true_t.get(name, h["temperature"]), h["target"], amb, tau, dt)
                self._true_t[name] = tr
                h["temperature"] = round(shown, 2)
                continue
            goal = max(h["target"], amb)
            k = 1.0 - math.exp(-dt / tau)
            h["temperature"] = round(h["temperature"] + (goal - h["temperature"]) * k, 2)

    # ------------------------------------------------------------------ status
    def status(self) -> dict:
        with self.lock:
            self._heat()
            p, b, v = self._current()
            st = self.kin.state(p, self.axis, b, self.tool)
            return {
                "webhooks": {"state": self.klippy_state, "state_message": "Printer is ready (mock)"},
                "print_stats": {"state": self.print_state, "filename": self.filename},
                "toolhead": {"position": [float(p[0]), float(p[1]), float(p[2]), self.pos["E"], float(b[0]), float(b[1])],
                             "homed_axes": self.homed_axes, "extruder": "extruder", **self.limits},
                "motion_report": {"live_position": [float(p[0]), float(p[1]), float(p[2]), self.pos["E"], float(b[0]), float(b[1])],
                                  "live_velocity": float(np.linalg.norm(v))},
                **{k: dict(v) for k, v in self.heaters.items()},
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
    app = FastAPI(title="Moonraker mock (DTC twin)")
    app.state.printer = pr

    def server_info():
        return {"klippy_connected": True, "klippy_state": pr.klippy_state, "moonraker_version": "mock-dt2",
                "api_version": [1, 5, 0], "components": ["mock"], **getattr(pr, "server_extra", {})}

    def printer_info():
        return {"state": pr.klippy_state, "state_message": "Printer is ready (mock)", "hostname": "d5x-mock",
                "software_version": "mock-dt2", "klipper_path": "", "python_path": "", **getattr(pr, "info_extra", {})}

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
        try:
            await asyncio.to_thread(pr.run_script, script)
        except GcodeError as e:
            return JSONResponse({"error": {"code": 400, "message": str(e)}}, status_code=400)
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
                    try:
                        await asyncio.to_thread(pr.run_script, params.get("script", ""))
                    except GcodeError as e:
                        await websocket.send_json({"jsonrpc": "2.0", "id": mid, "error": {"code": 400, "message": str(e)}})
                        continue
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
