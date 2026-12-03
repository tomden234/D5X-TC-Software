# SPDX-License-Identifier: AGPL-3.0-or-later
"""HTTP service DT2 endpoints (POST /dynamics, /live/*) and the I1 extension (optional 'dynamics' section)."""
import copy
import json

import pytest
from fastapi.testclient import TestClient

from d5x_twin import Kinematics, load_machine
from d5x_twin.machine import Machine, default_machine_path, validate
from d5x_twin.moonraker_mock import MockServer
from d5x_twin.service import create_app
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)

GCODE = "G90\nG1 X0 Y0 Z5 F6000\nG1 X60 Y0 Z5 F3000\nG1 X60 Y60 Z20 A10\n"


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(str(TILT)))


def test_dynamics_endpoint(client):
    r = client.post("/dynamics", json={"gcode": GCODE, "options": {"dt": 0.05}}).json()
    assert r["ok"], r["violations"]
    assert r["peaks"]["head.utilisation"]["max"] > 0 and r["peaks"]["bed.screw_force"]["min"] > 0
    assert r["samples"] > 0                                             # count only without series
    r2 = client.post("/dynamics", json={"gcode": GCODE, "options": {"dt": 0.05}, "series": True,
                                        "payload": {"mass": 3.0, "com_bed": [0, 0, 40]}}).json()
    assert isinstance(r2["samples"], list) and "head" in r2["samples"][1]
    assert r2["peaks"]["bed.screw_force"]["max"] > r["peaks"]["bed.screw_force"]["max"]
    assert client.post("/dynamics", json={}).status_code == 422


def test_live_endpoints_with_mock(client):
    assert client.get("/live/state").json()["connected"] is False
    kin = Kinematics(load_machine(TILT))
    with MockServer(kin) as srv:
        r = client.post("/live/connect", json={"url": srv.url, "websocket": False})
        assert r.status_code == 200 and "toolhead" in r.json()["objects"]
        s = client.get("/live/state", params={"transforms": True}).json()
        assert s["connected"] and s["twin"]["ok"] and len(s["transforms"]) == 20
        d = client.post("/live/dry_run", json={"gcode": "G1 X20 Y0 Z50", "send": True}).json()
        assert d["ok"] and not d["sent"]                                 # service not started with sending enabled
        assert srv.printer.received == []
        d = client.post("/live/dry_run", json={"gcode": "M109 S200"}).json()
        assert not d["ok"] and d["refused"][0]["reason"] == "heating"
        html = client.get("/live/view")
        assert html.status_code == 200 and "/live/state?transforms=true" in html.text
        assert client.post("/live/disconnect").json()["connected"] is False
    assert client.post("/live/connect", json={"url": "http://127.0.0.1:9"}).status_code == 503


def test_service_dry_run_send_enabled():
    c = TestClient(create_app(str(TILT), allow_dry_run_send=True))
    kin = Kinematics(load_machine(TILT))
    with MockServer(kin, time_scale=8.0) as srv:
        c.post("/live/connect", json={"url": srv.url, "websocket": False})
        d = c.post("/live/dry_run", json={"gcode": "G1 X20 Y0 Z50", "send": True}).json()
        assert d["ok"] and d["sent"] and len(srv.printer.received) == 1
        c.post("/live/disconnect")


def test_i1_extension_is_optional():
    d = json.loads(TILT.read_text(encoding="utf-8"))
    validate(d)
    assert d["schema_version"] == "1.1.0" and "dynamics" in d
    old = copy.deepcopy(d)
    old.pop("dynamics")
    old["schema_version"] = "1.0.0"
    validate(old)                                                      # DT1 files stay valid
    m = Machine(old)
    assert m.dynamics["planner"]["tilt_rate_max"] == d["dynamics"]["planner"]["tilt_rate_max"]
    bad = copy.deepcopy(d)
    bad["dynamics"]["planner"]["minimum_cruise_ratio"] = 2.0
    with pytest.raises(Exception):
        validate(bad)


def test_openapi_has_dt2_paths(client):
    paths = client.get("/openapi.json").json()["paths"]
    for p in ("/dynamics", "/live/state", "/live/connect", "/live/dry_run", "/simulate", "/reachable"):
        assert p in paths
