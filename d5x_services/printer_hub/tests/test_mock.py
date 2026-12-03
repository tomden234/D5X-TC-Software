# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): tests of the Moonraker mock itself (behaves like the AP9 firmware where it matters).
from __future__ import annotations

import asyncio
import json
import time

import httpx
import websockets


def gcode(m, script):
    return httpx.post(f"{m.url}/printer/gcode/script", json={"script": script}, timeout=10)


def state(m):
    return httpx.get(f"{m.url}/mock/state", timeout=10).json()


def query(m, *objs):
    r = httpx.post(f"{m.url}/printer/objects/query", json={"objects": {o: None for o in objs}}, timeout=10)
    return r.json()["result"]["status"]


def test_info_and_objects(mock):
    info = httpx.get(f"{mock.url}/server/info").json()["result"]
    assert info["klippy_state"] == "ready"
    objs = httpx.get(f"{mock.url}/printer/objects/list").json()["result"]["objects"]
    for o in ("d5x_kinematics", "heater_bed", "heater_generic bed_outer", "heater_generic chamber", "extruder7", "save_variables"):
        assert o in objs
    st = query(mock, "toolhead", "d5x_kinematics")
    assert len(st["toolhead"]["position"]) == 8
    assert st["d5x_kinematics"]["dry_run"] is True and st["d5x_kinematics"]["tool"] == 3
    # GET query syntax with field selection
    r = httpx.get(f"{mock.url}/printer/objects/query?toolhead=position,homed_axes&webhooks").json()["result"]["status"]
    assert set(r["toolhead"]) == {"position", "homed_axes"} and r["webhooks"]["state"] == "ready"


def test_dry_run_ignores_heating_and_chamber_clamp(mock):
    assert gcode(mock, "M104 S215\nM140 S60\nM141 S50").status_code == 200
    assert all(v == 0 for v in state(mock)["heater_targets"].values())
    assert gcode(mock, "D5X_DRY_RUN ENABLE=0").status_code == 200
    gcode(mock, "M141 S80\nSET_HEATER_TEMPERATURE HEATER=bed_outer TARGET=60\nM104 T5 S200")
    t = state(mock)["heater_targets"]
    assert t["heater_generic chamber"] == 55.0 and t["heater_generic bed_outer"] == 60.0 and t["extruder5"] == 200.0
    gcode(mock, "D5X_DRY_RUN ENABLE=1")  # switching the dry run on also switches all heaters off
    assert all(v == 0 for v in state(mock)["heater_targets"].values())


def test_moves_save_variables_and_unknown(mock):
    t0 = time.time()
    assert gcode(mock, "G90\nG1 X10 Y-20 Z60 F1200\nM400").status_code == 200
    s = state(mock)
    assert s["position"]["X"] == 10 and s["position"]["Z"] == 60
    assert s["max_feed_seen"] == 20.0
    assert time.time() - t0 < 5
    assert gcode(mock, "SAVE_VARIABLE VARIABLE=d5x_dock_t3_x VALUE=-25.0").status_code == 200
    assert query(mock, "save_variables")["save_variables"]["variables"]["d5x_dock_t3_x"] == -25.0
    r = gcode(mock, "FOO_BAR")
    assert r.status_code == 400 and "Unknown command" in r.json()["error"]["message"]
    gcode(mock, "T5")
    assert query(mock, "d5x_kinematics")["d5x_kinematics"]["tool"] == 5


def test_upload_print_and_job_control(mock):
    files = {"file": ("demo.gcode", b"; test\nG1 X0 Y0 Z1\n", "application/octet-stream")}
    r = httpx.post(f"{mock.url}/server/files/upload", data={"root": "gcodes", "print": "true"}, files=files)
    assert r.status_code == 201
    j = r.json()
    assert j["item"]["path"] == "demo.gcode" and j["print_started"] is True
    assert query(mock, "print_stats")["print_stats"]["state"] == "printing"
    assert httpx.post(f"{mock.url}/printer/print/pause").status_code == 200
    assert query(mock, "print_stats")["print_stats"]["state"] == "paused"
    assert httpx.post(f"{mock.url}/printer/print/resume").status_code == 200
    assert httpx.post(f"{mock.url}/printer/print/cancel").status_code == 200
    assert query(mock, "print_stats")["print_stats"]["state"] == "cancelled"
    assert httpx.post(f"{mock.url}/printer/print/start", json={"filename": "missing.gcode"}).status_code == 400
    r = httpx.post(f"{mock.url}/server/files/upload", data={"root": "config"}, files=files)
    assert r.status_code == 400


def test_webcams_and_snapshot(mock):
    cams = httpx.get(f"{mock.url}/server/webcams/list").json()["result"]["webcams"]
    assert len(cams) == 2
    assert cams[0]["stream_url"].startswith("http://127.0.0.1:") and cams[1]["stream_url"] == "/webcam/k2/stream"
    snap = httpx.get(f"{mock.url}/webcam/k1/snapshot")
    assert snap.status_code == 200 and snap.content[:2] == b"\xff\xd8"
    with httpx.stream("GET", f"{mock.url}/webcam/k2/stream") as s:
        assert s.headers["content-type"].startswith("multipart/x-mixed-replace")
        chunk = next(s.iter_bytes())
        assert b"--frame" in chunk


def test_websocket_subscribe_and_partial_updates(mock):
    async def run():
        async with websockets.connect(mock.url.replace("http", "ws") + "/websocket") as ws:
            await ws.send(json.dumps({"jsonrpc": "2.0", "method": "printer.objects.subscribe", "id": 7,
                                      "params": {"objects": {"toolhead": None, "heater_bed": None, "webhooks": None}}}))
            first = json.loads(await ws.recv())
            assert first["id"] == 7 and "toolhead" in first["result"]["status"]
            httpx.post(f"{mock.url}/mock/control", json={"targets": {"heater_bed": 70}})
            for _ in range(40):
                msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
                if msg.get("method") == "notify_status_update" and "heater_bed" in msg["params"][0]:
                    upd = msg["params"][0]["heater_bed"]
                    assert "target" in upd and upd["target"] == 70.0
                    assert "toolhead" not in msg["params"][0]  # only changed objects
                    break
            else:
                raise AssertionError("no update")
            httpx.post(f"{mock.url}/mock/control", json={"klippy_state": "shutdown"})
            for _ in range(40):
                msg = json.loads(await asyncio.wait_for(ws.recv(), 5))
                if msg.get("method") == "notify_klippy_shutdown":
                    break
            else:
                raise AssertionError("no shutdown notification")

    asyncio.run(run())


def test_not_ready_refuses_gcode(mock):
    httpx.post(f"{mock.url}/mock/control", json={"klippy_state": "shutdown"})
    r = gcode(mock, "G1 X0 Y0 Z50 F600")
    assert r.status_code == 400 and "not ready" in r.json()["error"]["message"]
