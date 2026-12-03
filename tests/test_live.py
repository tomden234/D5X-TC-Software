# SPDX-License-Identifier: AGPL-3.0-or-later
"""Live connection against the local Moonraker mock (127.0.0.1): read-only state, websocket sync, dry run."""
import time

import pytest

from d5x_twin import Kinematics, load_machine
from d5x_twin.live import DryRunCommander, LiveTwin, MoonrakerClient, MoonrakerError
from d5x_twin.moonraker_mock import MockServer
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)


@pytest.fixture(scope="module")
def kin():
    return Kinematics(load_machine(TILT))


@pytest.fixture()
def mock(kin):
    with MockServer(kin, time_scale=4.0) as srv:
        yield srv


def _wait(cond, timeout=8.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if cond():
            return True
        time.sleep(0.05)
    return False


def test_query_and_state_http(kin, mock):
    c = MoonrakerClient(mock.url)
    assert c.server_info()["klippy_state"] == "ready"
    assert "d5x_kinematics" in c.objects_list()
    st, et = c.query({"toolhead": ["position", "homed_axes"], "extruder": None})
    assert st["toolhead"]["homed_axes"] == "xyz" and "target" in st["extruder"] and et >= 0
    lt = LiveTwin(kin, mock.url).connect(websocket=False)
    s = lt.state(transforms=True)
    assert s["connected"] and s["source"] == "http"
    assert s["twin"]["pose_from"].startswith("joints")
    assert s["twin"]["deviation_mm"] < 0.01 and s["twin"]["ok"]
    assert len(s["transforms"]) == len(s["transform_names"]) == 20


def test_unreachable_printer():
    with pytest.raises(MoonrakerError):
        MoonrakerClient("http://127.0.0.1:9", timeout=0.5).server_info()
    lt = LiveTwin(Kinematics(load_machine(TILT)), "http://127.0.0.1:9", timeout=0.5)
    assert lt.state()["connected"] is False


def test_dry_run_refuses_forbidden_and_sends_nothing(kin, mock):
    lt = LiveTwin(kin, mock.url).connect(websocket=False)
    cmd = DryRunCommander(lt, allow_send=True)
    rep = cmd.execute("M104 S215\nM140 S60\nSET_HEATER_TEMPERATURE HEATER=extruder TARGET=200\nG1 X10 E2 F600\nT2\nG28\nM106 S255\nG1 X10 Y0 Z50")
    assert not rep["ok"] and not rep["sent"]
    reasons = [r["reason"] for r in rep["refused"]]
    assert reasons.count("heating") == 4 and "extrusion" in reasons and "tool_change" in reasons and "homing" in reasons
    assert mock.printer.received == []
    rep = cmd.execute("G1 X300 Y0 Z50")                                # outside the build volume
    assert not rep["ok"] and rep["twin"]["violations"]["reach"] > 0 and not rep["sent"]
    assert mock.printer.received == []


def test_dry_run_requires_cold_homed_ready_printer(kin, mock):
    lt = LiveTwin(kin, mock.url).connect(websocket=False)
    cmd = DryRunCommander(lt, allow_send=True)
    mock.printer.heaters["heater_bed"]["target"] = 60.0                 # someone heats at the printer
    rep = cmd.execute("G1 X10 Y0 Z50")
    assert not rep["ok"] and any("Heizung" in p for p in rep["printer"])
    mock.printer.heaters["heater_bed"]["target"] = 0.0
    mock.printer.homed_axes = ""
    rep = cmd.execute("G1 X10 Y0 Z50")
    assert not rep["ok"] and any("referenziert" in p for p in rep["printer"])
    assert mock.printer.received == []


def test_dry_run_check_only_then_send_and_follow(kin, mock):
    lt = LiveTwin(kin, mock.url).connect(websocket=True)
    try:
        assert lt.sub is not None and lt.sub.connected.is_set()
        rep = DryRunCommander(lt, allow_send=False).execute("G91\nG1 X30 F12000\nG1 Y20 Z10 A4")
        assert rep["ok"] and not rep["sent"] and "nur geprueft" in rep["note"]
        assert mock.printer.received == []
        assert "F3000" in rep["script"] and "F12000" not in rep["script"]      # feed clamped to 50 mm/s
        assert rep["script"].startswith("SET_VELOCITY_LIMIT VELOCITY=50 ACCEL=500")
        rep = DryRunCommander(lt, allow_send=True).execute("G91\nG1 X30 F12000\nG1 Y20 Z10 A4")
        assert rep["ok"] and rep["sent"]
        assert mock.printer.received == [rep["script"]]
        seen = []
        assert _wait(lambda: seen.append(lt.state()["twin"]["point_bed"]) or abs(seen[-1][0] - 30) < 1e-3 and abs(seen[-1][1] - 20) < 1e-3)
        s = lt.state()
        assert s["source"] == "websocket" and s["twin"]["bed_angles"][0] == pytest.approx(4.0, abs=1e-3)
        assert any(0.5 < p[0] < 29.5 for p in seen)                         # intermediate poses were streamed
    finally:
        lt.close()
