# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): Moonraker mock of the D5X-TC for tests without a printer.
"""Moonraker/Klipper stand-in for the printer hub ("Druckerzentrale") of the D5XSlicer.

Own copy for AP2 (the twin's ``d5x_twin.moonraker_mock`` is not changed). It binds to 127.0.0.1
only and implements what the hub and Orca's Moonraker PrintHost class use:

HTTP  GET  /server/info, /printer/info, /printer/objects/list, /server/files/roots, /server/files/list,
           /server/webcams/list, /printer/objects/query?obj&obj2=a,b
      POST /printer/objects/query {"objects": {...}}, /printer/gcode/script {"script"} (or ?script=),
           /server/files/upload (multipart: file, root, path, print), /printer/print/start|pause|resume|cancel
      GET  /webcam/<cam>/snapshot (JPEG), /webcam/<cam>/stream (MJPEG), test pictures with a clock
WS    /websocket JSON-RPC 2.0: server.info, printer.info, printer.objects.list|query|subscribe,
           printer.gcode.script, printer.print.*; pushes notify_status_update (changed fields only),
           notify_klippy_shutdown / notify_klippy_ready
Test  GET  /mock/state (everything received), POST /mock/control (delay, klippy state, dry run, ...)

The printer model follows the AP9 firmware where it matters for the hub: ``toolhead.position`` has
8 values [X, Y, Z, E, A, B, P, Q] (I3), status object ``d5x_kinematics`` (tool, dry_run, tilt_mode,
homed, chamber_temp_max), D5X_DRY_RUN / D5X_TILT / D5X_PARK_BED / D5X_POSE_CHECK, heating ignored in
dry run, chamber target clamped to 55 C, ``SAVE_VARIABLE`` into ``save_variables``, T0..T7.
Motion is not simulated in detail: a G1 moves the position at once, M400 waits for the summed
move time divided by ``time_scale``.
"""
from __future__ import annotations

import argparse
import ast
import asyncio
import copy
import io
import json
import math
import re
import socket
import threading
import time
from urllib.parse import parse_qsl

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import JSONResponse, Response, StreamingResponse

HOME = (0.0, -60.0, 586.9)  # AP9-F1 home pose (assumed)
TOOL_HEATERS = ["extruder"] + [f"extruder{i}" for i in range(1, 8)]
HEATERS = ["heater_bed", "heater_generic bed_outer", "heater_generic chamber"] + TOOL_HEATERS
CAMERAS = {
    "k1": {"name": "K1 Rueckwand", "location": "back", "service": "mjpegstreamer-adaptive", "colour": (30, 110, 120)},
    "k2": {"name": "K2 rechte Wand", "location": "right", "service": "mjpegstreamer", "colour": (200, 110, 40)},
}


class KlipperError(Exception):
    pass


class D5XMockPrinter:
    def __init__(self, time_scale: float = 20.0, dry_run: bool = True, homed: bool = True, tool: int = 3,
                 start=(0.0, 0.0, 50.0), print_seconds: float = 120.0):
        self.lock = threading.RLock()
        self.time_scale = max(time_scale, 1e-3)
        self.pos = {"X": start[0], "Y": start[1], "Z": start[2], "E": 0.0, "A": 0.0, "B": 0.0, "P": 0.0, "Q": 0.0}
        self.relative = False
        self.homed_axes = "xyz" if homed else ""
        self.dry_run = dry_run
        self.tilt_mode = False
        self.tool = tool
        self.chamber_temp_max = 55.0
        self.limits = {"max_velocity": 300.0, "max_accel": 3000.0, "square_corner_velocity": 5.0}
        self.heaters = {h: {"temperature": 23.0 + i * 0.1, "target": 0.0, "power": 0.0} for i, h in enumerate(HEATERS)}
        self.klippy_state = "ready"
        self.state_message = "Printer is ready"
        self.print_state = "standby"
        self.filename = ""
        self.print_started = None
        self.print_paused_at = None
        self.print_seconds = print_seconds
        self.save_vars: dict = {}
        self.files: dict = {}
        self.received: list[str] = []
        self.http_log: list[str] = []
        self.pending_move_time = 0.0
        self.feed = 50.0  # mm/s
        self.delay = 0.0  # extra answer delay (timeout tests)
        self.t0 = time.time()
        self.moves = 0
        self.max_feed_seen = 0.0

    # ------------------------------------------------------------------ status
    def eventtime(self) -> float:
        return round(time.time() - self.t0, 3)

    def _progress(self) -> float:
        if self.print_started is None:
            return 0.0 if self.print_state != "complete" else 1.0
        now = self.print_paused_at or time.time()
        return min(1.0, (now - self.print_started) / self.print_seconds)  # real time, independent of time_scale

    def _update_print(self):
        if self.print_state == "printing" and self._progress() >= 1.0:
            self.print_state = "complete"
            self.print_started = None

    def status(self) -> dict:
        with self.lock:
            self._update_print()
            p = self.pos
            position = [p["X"], p["Y"], p["Z"], p["E"], p["A"], p["B"], p["P"], p["Q"]]
            st = {
                "webhooks": {"state": self.klippy_state, "state_message": self.state_message},
                "print_stats": {"state": self.print_state, "filename": self.filename,
                                "print_duration": round(self._progress() * self.print_seconds, 1)},
                "virtual_sdcard": {"progress": round(self._progress(), 4), "is_active": self.print_state == "printing"},
                "display_status": {"progress": round(self._progress(), 4), "message": None},
                "toolhead": {"position": [round(v, 4) for v in position], "homed_axes": self.homed_axes,
                             "extruder": TOOL_HEATERS[self.tool] if 0 <= self.tool < 8 else "extruder", **self.limits},
                "d5x_kinematics": {"tool": self.tool, "dry_run": self.dry_run, "tilt_mode": self.tilt_mode,
                                   "homed": bool(self.homed_axes), "chamber_temp_max": self.chamber_temp_max,
                                   "bed_angles": [p["A"], p["B"]], "head_tilt": [p["P"], p["Q"]]},
                "save_variables": {"variables": copy.deepcopy(self.save_vars)},
            }
            for h, v in self.heaters.items():
                # heaters slowly follow their target (cosmetic, for the GUI)
                st[h] = {k: round(x, 2) for k, x in v.items()}
            return st

    def tick(self, dt: float):
        with self.lock:
            for v in self.heaters.values():
                tgt = v["target"] if v["target"] > 0 else 23.0
                v["temperature"] += (tgt - v["temperature"]) * min(1.0, 0.05 * dt * self.time_scale)
                v["power"] = 0.6 if v["target"] > v["temperature"] + 1 else 0.0

    # ------------------------------------------------------------------ G-code
    def run_script(self, script: str) -> str:
        with self.lock:
            self.received.append(script)
        out = []
        for raw in script.splitlines():
            line = raw.split(";")[0].strip()
            if not line:
                continue
            res = self._run_line(line)
            if res:
                out.append(res)
        return "\n".join(out) or "ok"

    def _set_target(self, heater: str, value: float):
        if self.dry_run:
            return  # AP9: heating commands are ignored in dry run
        if heater == "heater_generic chamber":
            value = min(value, self.chamber_temp_max)
        self.heaters[heater]["target"] = max(0.0, value)

    def _run_line(self, line: str) -> str | None:
        up = line.upper()
        cmd = up.split()[0]
        if self.klippy_state != "ready" and cmd not in ("FIRMWARE_RESTART", "RESTART"):
            raise KlipperError("Klipper is not ready (%s)" % self.klippy_state)
        params = dict(re.findall(r"(\w+)=(\S+)", line))
        params_up = {k.upper(): v for k, v in params.items()}
        if cmd in ("G0", "G1"):
            words = {w[0]: w[1:] for w in re.findall(r"[XYZEABPQF][-+]?[0-9.]+", up)}
            if "F" in words:
                self.feed = float(words["F"]) / 60.0
                self.max_feed_seen = max(self.max_feed_seen, self.feed)
            with self.lock:
                old = dict(self.pos)
                for k in "XYZABPQ":
                    if k in words:
                        v = float(words[k])
                        self.pos[k] = self.pos[k] + v if self.relative else v
                if "E" in words and not self.dry_run:
                    self.pos["E"] += float(words["E"])
                if self.tilt_mode is False:
                    self.pos.update(A=0.0, B=0.0, P=0.0, Q=0.0)
                d = math.dist([old[k] for k in "XYZ"], [self.pos[k] for k in "XYZ"])
                self.pending_move_time += d / max(min(self.feed, self.limits["max_velocity"]), 1e-3)
                self.moves += 1
            return None
        if cmd == "G90":
            self.relative = False
        elif cmd == "G91":
            self.relative = True
        elif cmd in ("M400", "G4"):
            with self.lock:
                wait = self.pending_move_time / self.time_scale
                self.pending_move_time = 0.0
            if cmd == "G4":
                m = re.search(r"P([0-9.]+)", up)
                wait += float(m.group(1)) / 1000.0 / self.time_scale if m else 0.0
            time.sleep(min(wait, 30.0))
        elif cmd == "G28":
            with self.lock:
                self.pos.update(X=HOME[0], Y=HOME[1], Z=HOME[2], A=0.0, B=0.0, P=0.0, Q=0.0)
                self.homed_axes = "xyz"
        elif cmd in ("M104", "M109"):
            m = re.search(r"S([-+]?[0-9.]+)", up)
            t = re.search(r"T([0-7])", up)
            self._set_target(TOOL_HEATERS[int(t.group(1)) if t else max(self.tool, 0)], float(m.group(1)) if m else 0.0)
        elif cmd in ("M140", "M190"):
            m = re.search(r"S([-+]?[0-9.]+)", up)
            self._set_target("heater_bed", float(m.group(1)) if m else 0.0)
        elif cmd in ("M141", "M191"):
            m = re.search(r"S([-+]?[0-9.]+)", up)
            self._set_target("heater_generic chamber", float(m.group(1)) if m else 0.0)
        elif cmd == "SET_HEATER_TEMPERATURE":
            name = params_up.get("HEATER", "")
            full = name if name in self.heaters else f"heater_generic {name}"
            if full not in self.heaters:
                raise KlipperError(f'Heater "{name}" not found')
            self._set_target(full, float(params_up.get("TARGET", 0.0)))
        elif cmd == "TURN_OFF_HEATERS":
            for v in self.heaters.values():
                v["target"] = 0.0
        elif cmd == "D5X_DRY_RUN" or up.startswith("D5X_DRY_RUN="):
            val = params_up.get("ENABLE", params_up.get("D5X_DRY_RUN", "1"))
            self.dry_run = val not in ("0", "FALSE", "false")
            if self.dry_run:
                for v in self.heaters.values():
                    v["target"] = 0.0
            return "D5X dry run %s" % ("on" if self.dry_run else "off")
        elif cmd == "D5X_TILT":
            self.tilt_mode = "ON" in up.split()[1:2]
            if not self.tilt_mode:
                self.pos.update(A=0.0, B=0.0, P=0.0, Q=0.0)
        elif cmd == "D5X_PARK_BED":
            self.pos.update(A=0.0, B=0.0, P=0.0, Q=0.0)
        elif cmd == "D5X_POSE_CHECK":
            return "D5X_POSE_CHECK: ok {}"
        elif re.fullmatch(r"T[0-7]", cmd):
            self.pos.update(A=0.0, B=0.0, P=0.0, Q=0.0)
            self.tool = int(cmd[1:])
        elif cmd == "SAVE_VARIABLE":
            name = params.get("VARIABLE", params_up.get("VARIABLE", "")).lower()
            raw = params.get("VALUE", params_up.get("VALUE", ""))
            try:
                value = ast.literal_eval(raw)
            except Exception as e:
                raise KlipperError(f"Unable to parse '{raw}' as a literal: {e}")
            with self.lock:
                self.save_vars[name] = value
        elif cmd == "SET_VELOCITY_LIMIT":
            for key, name in (("VELOCITY", "max_velocity"), ("ACCEL", "max_accel"), ("SQUARE_CORNER_VELOCITY", "square_corner_velocity")):
                if key in params_up:
                    self.limits[name] = float(params_up[key])
        elif cmd == "SDCARD_PRINT_FILE":
            self.start_print(params.get("FILENAME", params_up.get("FILENAME", "")))
        elif cmd == "PAUSE":
            self.pause()
        elif cmd == "RESUME":
            self.resume()
        elif cmd == "CANCEL_PRINT":
            self.cancel()
        elif cmd in ("M83", "M82", "M107", "M106", "G92", "RESPOND", "CLEAR_PAUSE", "PRINT_START", "PRINT_END"):
            pass
        else:
            raise KlipperError(f'Unknown command:"{cmd}"')
        return None

    # ------------------------------------------------------------------ jobs
    def start_print(self, filename: str):
        with self.lock:
            if self.print_state in ("printing", "paused"):
                raise KlipperError("Print already in progress")
            if filename not in self.files:
                raise KlipperError(f"File not found: {filename}")
            self.filename = filename
            self.print_state = "printing"
            self.print_started = time.time()
            self.print_paused_at = None

    def pause(self):
        with self.lock:
            if self.print_state == "printing":
                self.print_state = "paused"
                self.print_paused_at = time.time()

    def resume(self):
        with self.lock:
            if self.print_state == "paused" and self.print_paused_at is not None:
                self.print_started += time.time() - self.print_paused_at
                self.print_paused_at = None
                self.print_state = "printing"

    def cancel(self):
        with self.lock:
            if self.print_state in ("printing", "paused"):
                self.print_state = "cancelled"
                self.print_started = None
                self.print_paused_at = None


# ---------------------------------------------------------------------- helpers
def _select(status: dict, objects: dict) -> dict:
    out = {}
    for name, fields in objects.items():
        if name not in status:
            continue
        out[name] = status[name] if not fields else {k: status[name][k] for k in fields if k in status[name]}
    return out


def _diff(old: dict, new: dict) -> dict:
    out = {}
    for name, obj in new.items():
        prev = old.get(name, {})
        ch = {k: v for k, v in obj.items() if prev.get(k) != v}
        if ch:
            out[name] = ch
    return out


def parse_multipart(body: bytes, content_type: str) -> dict:
    """Minimal multipart/form-data parser (no python-multipart dependency)."""
    m = re.search(r'boundary="?([^";]+)"?', content_type or "")
    if not m:
        raise ValueError("no multipart boundary")
    boundary = b"--" + m.group(1).encode()
    fields = {}
    for part in body.split(boundary)[1:]:
        if part.startswith(b"--"):
            break
        part = part.lstrip(b"\r\n")
        head, _, data = part.partition(b"\r\n\r\n")
        if data.endswith(b"\r\n"):
            data = data[:-2]
        disp = re.search(rb'name="([^"]*)"(?:; filename="([^"]*)")?', head)
        if not disp:
            continue
        name = disp.group(1).decode()
        filename = disp.group(2).decode() if disp.group(2) is not None else None
        fields[name] = {"filename": filename, "data": data}
    return fields


_FONT_CACHE = {}


def camera_jpeg(cam: str, width: int = 640, height: int = 360) -> bytes:
    """Test picture: colour per camera, name, time - so a frozen stream is visible."""
    from PIL import Image, ImageDraw, ImageFont

    info = CAMERAS.get(cam, {"name": cam, "colour": (90, 90, 90)})
    img = Image.new("RGB", (width, height), (24, 26, 28))
    d = ImageDraw.Draw(img)
    r, g, b = info["colour"]
    # a "bed" ellipse and a moving marker
    d.ellipse([width * 0.25, height * 0.45, width * 0.75, height * 0.9], fill=(210, 181, 99), outline=(120, 100, 50))
    t = time.time()
    x = width * 0.5 + math.cos(t) * width * 0.15
    y = height * 0.67 + math.sin(t) * height * 0.08
    d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=(r, g, b))
    if "font" not in _FONT_CACHE:
        try:
            _FONT_CACHE["font"] = ImageFont.truetype("arial.ttf", 22)
        except Exception:
            _FONT_CACHE["font"] = ImageFont.load_default()
    f = _FONT_CACHE["font"]
    d.rectangle([0, 0, width, 34], fill=(r, g, b))
    d.text((10, 6), f"{info['name']}  (Moonraker-Mock, Testbild)", fill=(255, 255, 255), font=f)
    d.text((10, height - 32), time.strftime("%H:%M:%S"), fill=(230, 230, 230), font=f)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=70)
    return buf.getvalue()


# ---------------------------------------------------------------------- app
def create_app(pr: D5XMockPrinter, interval: float = 0.25) -> FastAPI:
    app = FastAPI(title="Moonraker mock (D5X-TC, AP2 printer hub)")
    app.state.printer = pr

    def server_info():
        return {"klippy_connected": True, "klippy_state": pr.klippy_state, "moonraker_version": "mock-ap2",
                "api_version": [1, 5, 0], "components": ["file_manager", "webcam", "mock"], "warnings": []}

    def printer_info():
        return {"state": pr.klippy_state, "state_message": pr.state_message, "hostname": "d5x-tc-mock",
                "software_version": "mock-ap2 (D5X-Klipper AP9 model)", "klipper_path": "", "python_path": ""}

    def webcams(base: str):
        return {"webcams": [
            {"name": CAMERAS["k1"]["name"], "location": "back", "service": CAMERAS["k1"]["service"], "enabled": True,
             "icon": "mdiWebcam", "target_fps": 10, "stream_url": f"{base}/webcam/k1/stream",
             "snapshot_url": f"{base}/webcam/k1/snapshot", "flip_horizontal": False, "flip_vertical": False,
             "rotation": 0, "aspect_ratio": "16:9", "source": "database"},
            {"name": CAMERAS["k2"]["name"], "location": "right", "service": CAMERAS["k2"]["service"], "enabled": True,
             "icon": "mdiWebcam", "target_fps": 10, "stream_url": "/webcam/k2/stream",
             "snapshot_url": "/webcam/k2/snapshot", "flip_horizontal": False, "flip_vertical": False,
             "rotation": 0, "aspect_ratio": "16:9", "source": "database"},
        ]}

    async def delayed():
        if pr.delay > 0:
            await asyncio.sleep(pr.delay)

    def err(code: int, msg: str):
        return JSONResponse({"error": {"code": code, "message": msg}}, status_code=code)

    @app.middleware("http")
    async def log_requests(request: Request, call_next):
        pr.http_log.append(f"{request.method} {request.url.path}")
        return await call_next(request)

    @app.get("/server/info")
    async def http_server_info():
        await delayed()
        return {"result": server_info()}

    @app.get("/printer/info")
    async def http_printer_info():
        await delayed()
        return {"result": printer_info()}

    @app.get("/printer/objects/list")
    async def http_list():
        return {"result": {"objects": sorted(pr.status())}}

    @app.get("/printer/objects/query")
    async def http_query_get(request: Request):
        await delayed()
        objs = {k: ([x for x in v.split(",") if x] if v else None)
                for k, v in parse_qsl(str(request.url.query), keep_blank_values=True)}
        return {"result": {"eventtime": pr.eventtime(), "status": _select(pr.status(), objs)}}

    @app.post("/printer/objects/query")
    async def http_query_post(request: Request):
        await delayed()
        body = await request.json()
        return {"result": {"eventtime": pr.eventtime(), "status": _select(pr.status(), body.get("objects", {}))}}

    @app.post("/printer/gcode/script")
    async def http_gcode(request: Request):
        await delayed()
        script = request.query_params.get("script")
        if script is None:
            try:
                script = (await request.json()).get("script", "")
            except Exception:
                script = ""
        try:
            await asyncio.to_thread(pr.run_script, script)
        except KlipperError as e:
            return err(400, str(e))
        return {"result": "ok"}

    @app.get("/server/files/roots")
    async def http_roots():
        return {"result": [{"name": "gcodes", "path": "/home/pi/printer_data/gcodes", "permissions": "rw"},
                           {"name": "config", "path": "/home/pi/printer_data/config", "permissions": "rw"}]}

    @app.get("/server/files/list")
    async def http_files():
        return {"result": [{"path": k, "size": v["size"], "modified": v["modified"], "permissions": "rw"} for k, v in pr.files.items()]}

    @app.post("/server/files/upload")
    async def http_upload(request: Request):
        await delayed()
        body = await request.body()
        try:
            form = parse_multipart(body, request.headers.get("content-type", ""))
        except ValueError as e:
            return err(400, str(e))
        if "file" not in form or not form["file"]["filename"]:
            return err(400, "No file name specified in upload form")
        root = form.get("root", {}).get("data", b"gcodes").decode() or "gcodes"
        if root != "gcodes":
            return err(400, f"Invalid root request: {root}")
        sub = form.get("path", {}).get("data", b"").decode().strip("/")
        name = form["file"]["filename"].strip().lstrip("/")
        path = f"{sub}/{name}" if sub else name
        pr.files[path] = {"size": len(form["file"]["data"]), "modified": time.time(),
                          "head": form["file"]["data"][:200].decode("utf-8", "replace")}
        want_print = form.get("print", {}).get("data", b"false").decode().lower() == "true"
        started = False
        if want_print:
            try:
                pr.start_print(path)
                started = True
            except KlipperError:
                started = False
        return JSONResponse({"item": {"path": path, "root": root, "size": len(form["file"]["data"])},
                             "print_started": started, "print_queued": False, "action": "create_file"}, status_code=201)

    async def job(request: Request, action: str):
        await delayed()
        try:
            if action == "start":
                filename = request.query_params.get("filename")
                if filename is None:
                    try:
                        filename = (await request.json()).get("filename", "")
                    except Exception:
                        filename = ""
                pr.start_print(filename)
            elif action == "pause":
                pr.pause()
            elif action == "resume":
                pr.resume()
            elif action == "cancel":
                pr.cancel()
        except KlipperError as e:
            return err(400, str(e))
        return {"result": "ok"}

    @app.post("/printer/print/{action}")
    async def http_job(action: str, request: Request):
        if action not in ("start", "pause", "resume", "cancel"):
            return err(404, "Not Found")
        return await job(request, action)

    @app.get("/server/webcams/list")
    async def http_webcams(request: Request):
        base = f"{request.url.scheme}://{request.url.netloc}"
        return {"result": webcams(base)}

    @app.get("/webcam/{cam}/snapshot")
    async def http_snapshot(cam: str):
        if cam not in CAMERAS:
            return err(404, "camera not found")
        return Response(camera_jpeg(cam), media_type="image/jpeg")

    @app.get("/webcam/{cam}/stream")
    async def http_stream(cam: str):
        if cam not in CAMERAS:
            return err(404, "camera not found")

        async def frames():
            for _ in range(60 * 60 * 5):  # at most one hour
                jpg = camera_jpeg(cam)
                yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: " + str(len(jpg)).encode() +
                       b"\r\n\r\n" + jpg + b"\r\n")
                await asyncio.sleep(0.2)

        return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.get("/mock/state")
    async def mock_state():
        with pr.lock:
            return {"received": pr.received, "http": pr.http_log[-200:], "save_variables": pr.save_vars,
                    "files": {k: {"size": v["size"], "head": v["head"]} for k, v in pr.files.items()},
                    "position": pr.pos, "dry_run": pr.dry_run, "tool": pr.tool, "print_state": pr.print_state,
                    "limits": pr.limits, "moves": pr.moves, "max_feed_seen": pr.max_feed_seen,
                    "heater_targets": {k: v["target"] for k, v in pr.heaters.items()}}

    @app.post("/mock/control")
    async def mock_control(request: Request):
        body = await request.json()
        with pr.lock:
            if "delay" in body:
                pr.delay = float(body["delay"])
            if "klippy_state" in body:
                pr.klippy_state = body["klippy_state"]
                pr.state_message = body.get("state_message", pr.klippy_state)
            if "dry_run" in body:
                pr.dry_run = bool(body["dry_run"])
            if "homed" in body:
                pr.homed_axes = "xyz" if body["homed"] else ""
            if "tool" in body:
                pr.tool = int(body["tool"])
            if "position" in body:
                for k, v in zip("XYZEABPQ", body["position"]):
                    pr.pos[k] = float(v)
            if "tilt_mode" in body:
                pr.tilt_mode = bool(body["tilt_mode"])
            for h, t in body.get("targets", {}).items():
                pr.heaters[h]["target"] = float(t)
            if "time_scale" in body:
                pr.time_scale = float(body["time_scale"])
        return {"ok": True}

    @app.websocket("/websocket")
    async def ws(websocket: WebSocket):
        await websocket.accept()
        subs: dict = {}
        last: dict = {}
        last_klippy = [pr.klippy_state]
        stop = asyncio.Event()

        async def pusher():
            while not stop.is_set():
                await asyncio.sleep(interval)
                pr.tick(interval)
                try:
                    if pr.klippy_state != last_klippy[0]:
                        method = "notify_klippy_ready" if pr.klippy_state == "ready" else "notify_klippy_shutdown"
                        last_klippy[0] = pr.klippy_state
                        await websocket.send_json({"jsonrpc": "2.0", "method": method})
                    if subs:
                        cur = _select(pr.status(), subs)
                        ch = _diff(last, cur)
                        last.clear()
                        last.update(copy.deepcopy(cur))
                        if ch:
                            await websocket.send_json({"jsonrpc": "2.0", "method": "notify_status_update",
                                                       "params": [ch, pr.eventtime()]})
                except Exception:
                    return

        task = asyncio.create_task(pusher())
        try:
            while True:
                msg = await websocket.receive_json()
                mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
                try:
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
                        cur = _select(pr.status(), subs)
                        last.clear()
                        last.update(copy.deepcopy(cur))
                        res = {"eventtime": pr.eventtime(), "status": cur}
                    elif method == "printer.gcode.script":
                        await asyncio.to_thread(pr.run_script, params.get("script", ""))
                        res = "ok"
                    elif method in ("printer.print.pause", "printer.print.resume", "printer.print.cancel"):
                        getattr(pr, method.rsplit(".", 1)[1])()
                        res = "ok"
                    elif method == "printer.print.start":
                        pr.start_print(params.get("filename", ""))
                        res = "ok"
                    else:
                        await websocket.send_json({"jsonrpc": "2.0", "id": mid,
                                                   "error": {"code": -32601, "message": f"Method not found: {method}"}})
                        continue
                except KlipperError as e:
                    await websocket.send_json({"jsonrpc": "2.0", "id": mid, "error": {"code": 400, "message": str(e)}})
                    continue
                await websocket.send_json({"jsonrpc": "2.0", "id": mid, "result": res})
        except WebSocketDisconnect:
            pass
        finally:
            stop.set()
            task.cancel()

    return app


def _ws_impl() -> str:
    try:
        import uvicorn.protocols.websockets.websockets_sansio_impl  # noqa: F401

        return "websockets-sansio"
    except Exception:
        return "auto"


class MockServer:
    """Runs the mock in a background thread on 127.0.0.1 (port 0 = a free port)."""

    def __init__(self, port: int = 0, **printer_kw):
        import uvicorn

        self.printer = D5XMockPrinter(**printer_kw)
        self.app = create_app(self.printer)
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


def main(argv=None):
    ap = argparse.ArgumentParser(description="Moonraker mock of the D5X-TC (127.0.0.1 only)")
    ap.add_argument("--port", type=int, default=7125)
    ap.add_argument("--time-scale", type=float, default=1.0, help="motion runs this many times faster (M400)")
    ap.add_argument("--no-dry-run", action="store_true", help="start with the dry run off (to test the refusal)")
    ap.add_argument("--print-seconds", type=float, default=600.0)
    a = ap.parse_args(argv)
    import uvicorn

    pr = D5XMockPrinter(time_scale=a.time_scale, dry_run=not a.no_dry_run, print_seconds=a.print_seconds)
    uvicorn.run(create_app(pr), host="127.0.0.1", port=a.port, log_level="info", ws=_ws_impl())


if __name__ == "__main__":
    main()
