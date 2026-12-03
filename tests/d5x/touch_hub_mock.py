#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - stand-in for Moonraker to look at resources/d5x/touch_hub without a printer.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Usage: python tests/d5x/touch_hub_mock.py [port]   then open http://127.0.0.1:<port>/touch_hub/index.html
Needs fastapi, uvicorn and websockets. Listens on 127.0.0.1 only. GET /log lists the received commands."""
import asyncio
import sys
from pathlib import Path

import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

app = FastAPI()
HUB = Path(__file__).resolve().parents[2] / "resources" / "d5x" / "touch_hub"
log = []
heat = lambda t, target: {"temperature": t, "target": target, "power": 0.3}  # noqa: E731
state = {
    "webhooks": {"state": "ready", "state_message": ""},
    "print_stats": {"state": "printing", "filename": "Minifigur_8farbig.gcode", "print_duration": 9060.0, "message": ""},
    "virtual_sdcard": {"progress": 0.38}, "display_status": {"progress": 0.38},
    "toolhead": {"position": [30.2, -10.4, 82.4, 0, 12.5, -3.0, 8.0, 1.5], "homed_axes": "xyz", "extruder": "extruder2"},
    "d5x_kinematics": {"tool": 2}, "save_variables": {"variables": {"d5x_station_count": 2140, "d5x_station_limit": 10000}},
    "heater_bed": heat(60.1, 60), "heater_generic bed_outer": heat(59.8, 60), "heater_generic chamber": heat(34.2, 0),
    **{f"extruder{i or ''}": heat(215.2 if i == 2 else 24.0 + i, 215 if i == 2 else 0) for i in range(8)}}
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 480"><rect width="640" height="480" fill="#222"/><circle cx="320" cy="260" r="150" fill="#e0a840"/></svg>'


@app.get("/cam")
def cam():
    return Response(SVG, media_type="image/svg+xml")


@app.get("/log")
def get_log():
    return log


@app.get("/server/webcams/list")
def webcams():
    return {"result": {"webcams": [{"name": n, "service": "mjpegstreamer", "enabled": True, "stream_url": "/cam"} for n in ("K1 Rückwand", "K2 rechte Wand")]}}


@app.get("/server/files/list")
def files():
    return {"result": [{"path": f"teil_{i}.gcode", "modified": i, "size": 1000} for i in range(5)]}


@app.post("/printer/{path:path}")
async def command(path: str, request: Request):
    body = await request.json()
    log.append([path, body])
    s = state["print_stats"]
    if path == "print/start":
        s.update(state="printing", filename=body["filename"], print_duration=0.0)
    elif path == "emergency_stop":
        state["webhooks"]["state"] = "shutdown"
    else:
        s["state"] = {"print/pause": "paused", "print/resume": "printing", "print/cancel": "cancelled"}[path]
    return {"result": "ok"}


@app.websocket("/websocket")
async def ws(sock: WebSocket):
    await sock.accept()
    msg = await sock.receive_json()
    await sock.send_json({"jsonrpc": "2.0", "id": msg["id"], "result": {"eventtime": 0, "status": state}})
    try:
        while True:
            await asyncio.sleep(0.5)
            await sock.send_json({"jsonrpc": "2.0", "method": "notify_status_update", "params": [state, 0]})
    except (WebSocketDisconnect, RuntimeError):
        pass


app.mount("/touch_hub", StaticFiles(directory=HUB))
if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=int(sys.argv[1]) if len(sys.argv) > 1 else 7199, log_level="warning")
