# SPDX-License-Identifier: AGPL-3.0-or-later
# D5XSlicer (D5X-TC) - printer hub (AP2): integration tests of the C++ hub core (d5x_hub_cli) against the
# Moonraker mock and the real digital twin service. No printer.
from __future__ import annotations

import json
import math
import os
import re
import shutil
import time
from pathlib import Path

import httpx
import pytest

from conftest import free_port

ALLOWED_LINE = re.compile(
    r"^(G90|M400|SET_VELOCITY_LIMIT VELOCITY=[0-9.]+ ACCEL=[0-9.]+|G1 X-?[0-9.]+ Y-?[0-9.]+ Z-?[0-9.]+ F[0-9.]+"
    r"|SAVE_VARIABLE VARIABLE=[a-z0-9_]+ VALUE=-?[0-9.]+|D5X_DRY_RUN ENABLE=1)$")


def mstate(m):
    return httpx.get(f"{m.url}/mock/state", timeout=10).json()


def control(m, **kw):
    httpx.post(f"{m.url}/mock/control", json=kw, timeout=10)


def all_lines(m):
    return [ln for s in mstate(m)["received"] for ln in s.splitlines() if ln.strip()]


def test_status_webcams_stream(mock, cli):
    _, st = cli("status", printer=mock.url, expect=0)
    assert st["klippy_state"] == "ready" and st["has_d5x"] and st["dry_run"] and st["tool"] == 3
    assert len(st["position"]) == 8 and st["guard"]["allowed"]
    assert st["chamber"]["target"] == 0 and st["bed_outer"] is not None and len(st["tools"]) == 8
    _, cams = cli("webcams", printer=mock.url, expect=0)
    assert [c["stream"] for c in cams] == [f"{mock.url}/webcam/k1/stream", f"{mock.url}/webcam/k2/stream"]
    control(mock, targets={"heater_bed": 0.0})
    _, s = cli("stream", "2", printer=mock.url, expect=0)
    assert s["full"] == 1 and s["updates"] >= 2 and any(l.startswith("connected") for l in s["links"])


def test_offline_and_timeout(mock, cli):
    port = free_port()
    code, out = cli("status", printer=f"http://127.0.0.1:{port}")
    assert code == 1 and out["error"] == "offline"
    control(mock, delay=7.0)  # longer than the request timeout (5 s)
    t0 = time.time()
    code, out = cli("status", printer=mock.url)
    assert code == 1 and out["error"] == "timeout" and time.time() - t0 < 15
    control(mock, delay=0.0)
    code, out = cli("stream", "4", printer=f"http://127.0.0.1:{port}")
    assert code == 1 and any(l.startswith("lost") for l in out["links"])


def test_refusals_send_nothing(mock, cli, twin_url):
    # dry run off
    control(mock, dry_run=False)
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin=twin_url)
    assert code == 2 and not rep["sent"] and rep["problems"][0].startswith("dry_run")
    # heater on
    control(mock, dry_run=True, targets={"heater_generic chamber": 40.0})
    code, rep = cli("move", "dock_t3", "approach", printer=mock.url, twin=twin_url)
    assert code == 2 and any(p.startswith("heaters") for p in rep["problems"])
    # not homed
    control(mock, targets={"heater_generic chamber": 0.0}, homed=False)
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin=twin_url)
    assert code == 2 and any(p.startswith("homed") for p in rep["problems"])
    # tilted bed
    control(mock, homed=True, tilt_mode=True, position=[0, 0, 50, 0, 10, 0, 0, 0])
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin=twin_url)
    assert code == 2 and any(p.startswith("tilt") for p in rep["problems"])
    # Klipper shut down
    control(mock, tilt_mode=False, position=[0, 0, 50, 0, 0, 0, 0, 0], klippy_state="shutdown")
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin=twin_url)
    assert code == 2 and any(p.startswith("klippy") for p in rep["problems"])
    control(mock, klippy_state="ready")
    # twin offline
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin=f"http://127.0.0.1:{free_port()}")
    assert code == 2 and "twin_unavailable" in rep["problems"][0]
    # unreachable target: jog would leave the reachable space (bed plane at z 0 -> collision / volume)
    control(mock, position=[0, 0, 5, 0, 0, 0, 0, 0])
    code, rep = cli("jog", 0, 0, -10, printer=mock.url, twin=twin_url)
    assert code == 2 and "blocked" in rep["problems"][0]
    assert not any(l.startswith("G1") for l in all_lines(mock)), "a refused move reached the printer"


def test_twin_point_checks(cli, twin_url, mock):
    code, ok = cli("check-point", 0, 0, 100, 3, twin=twin_url, printer=mock.url, expect=0)
    assert ok["class"] == "ok"
    code, out = cli("check-point", 0, -240, 30, 3, twin=twin_url, printer=mock.url, expect=0)
    assert out["class"] == "outside_volume"
    code, far = cli("check-point", 600, 0, 100, 3, twin=twin_url, printer=mock.url)
    assert code == 2 and far["class"] == "blocked"
    code, dock = cli("check-point", -25, -311.5, 520, 3, twin=twin_url, printer=mock.url, expect=0)
    assert dock["class"] == "dock_contact" and "collision" in dock["codes"]
    code, allp = cli("check-all", twin=twin_url, printer=mock.url, expect=0)
    assert allp["all_allowed"] and len(allp["points"]) == 16


def test_dock_sequence_t3(mock, cli, twin_url):
    code, rep = cli("move", "dock_t3", "approach", printer=mock.url, twin=twin_url, expect=0)
    assert rep["sent"] and rep["samples"] == 67 and rep["classes"]["blocked"] == 0
    pos = mstate(mock)["position"]
    assert math.isclose(pos["X"], -15.0, abs_tol=0.01) and math.isclose(pos["Y"], -186.9, abs_tol=0.01) and pos["Z"] == 520
    code, rep = cli("move", "dock_t3", "seat", printer=mock.url, twin=twin_url, expect=0)
    assert rep["sent"] and rep["classes"]["dock_contact"] >= 1
    pos = mstate(mock)["position"]
    assert math.isclose(pos["Y"], -311.5, abs_tol=1e-6)
    code, rep = cli("jog", 0.1, 0, 0, printer=mock.url, twin=twin_url, expect=0)
    # travelling to another dock from inside a dock zone is refused (retract first)
    code, rep = cli("plan", "dock_t4", "approach", printer=mock.url, twin=twin_url)
    assert code == 2 and "retract first" in rep["problems"][0]
    code, rep = cli("move", "dock_t3", "retract", printer=mock.url, twin=twin_url, expect=0)
    lines = all_lines(mock)
    assert lines and all(ALLOWED_LINE.match(l) for l in lines), [l for l in lines if not ALLOWED_LINE.match(l)]
    st = mstate(mock)
    assert st["max_feed_seen"] <= 20.0 + 1e-9
    assert st["limits"]["max_velocity"] == 300.0 and st["limits"]["max_accel"] == 3000.0  # restored after every move
    assert all(v == 0 for v in st["heater_targets"].values())


@pytest.mark.slow
def test_anteach_demo_all_points(mock, cli, twin_url, tmp_path):
    out = tmp_path / "d5x_anteach.json"
    code, rep = cli("anteach-demo", out, printer=mock.url, twin=twin_url, timeout=1800)
    assert code == 0, json.dumps(rep, indent=1)[:4000]
    assert rep["taught"] == 16
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["schema"] == "d5x_anteach" and len(data["points"]) == 16
    for p in data["points"]:
        assert p["taught"] and p["twin_check"]["allowed"]
        assert math.isclose(p["deviation"][0], 0.1, abs_tol=1e-6) and abs(p["deviation"][1]) < 1e-6
    sv = mstate(mock)["save_variables"]
    assert sv["d5x_dock_t0_x"] == -174.9 and sv["d5x_dock_t7_y"] == -311.5 and sv["d5x_prime_z"] == 30.0
    assert "d5x_wipe_end_x" in sv and "d5x_tool_offset_t3_x" in sv
    lines = all_lines(mock)
    assert all(ALLOWED_LINE.match(l) for l in lines), [l for l in lines if not ALLOWED_LINE.match(l)][:5]
    assert mstate(mock)["max_feed_seen"] <= 20.0
    keep = os.environ.get("D5X_HUB_KEEP_EXAMPLE")
    if keep:
        shutil.copy(out, keep)


def test_print_job_control(mock, cli):
    files = {"file": ("teil.gcode", b"G1 X0 Y0 Z1\n", "application/octet-stream")}
    assert httpx.post(f"{mock.url}/server/files/upload", data={"root": "gcodes"}, files=files).status_code == 201
    cli("print-start", "teil.gcode", printer=mock.url, expect=0)
    _, st = cli("status", printer=mock.url, expect=0)
    assert st["print_state"] == "printing" and st["filename"] == "teil.gcode"
    code, rep = cli("jog", 0, 0, 1, printer=mock.url, twin="http://127.0.0.1:1")
    assert code == 2 and any(p.startswith("printing") for p in rep["problems"])
    cli("pause", printer=mock.url, expect=0)
    _, st = cli("status", printer=mock.url, expect=0)
    assert st["print_state"] == "paused"
    cli("resume", printer=mock.url, expect=0)
    cli("cancel", printer=mock.url, expect=0)
    _, st = cli("status", printer=mock.url, expect=0)
    assert st["print_state"] == "cancelled"
    code, out = cli("print-start", "fehlt.gcode", printer=mock.url)
    assert code == 1 and out["kind"] == "http"
