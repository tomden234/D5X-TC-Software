# SPDX-License-Identifier: AGPL-3.0-or-later
import pytest
from fastapi.testclient import TestClient

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.service import create_app
from d5x_twin.simulate import parse_gcode, simulate
from d5x_twin.machine import tilt_machine_path

TILT = tilt_machine_path()   # these tests cover the tilting bed and head (archived I1 1.1, before 2026-12-03)

GCODE = """G90
G1 X0 Y0 Z5 F6000
G1 X50 Y0 Z5 A0 B0 F3000
G1 X50 Y0 Z5 A10 B0 ; tilt the bed by 10 deg about X
T2
G1 X0 Y40 Z20 A0 B-5
"""


@pytest.fixture(scope="module")
def client():
    return TestClient(create_app(str(TILT)))


def test_parse_gcode():
    p = parse_gcode(GCODE)
    assert p[-1]["p"] == [0.0, 40.0, 20.0] and p[-1]["bed"] == [0.0, -5.0] and p[-1]["tool"] == 2
    assert p[2]["f"] == pytest.approx(50.0)


def test_simulate_path():
    R = Reachability(Kinematics(load_machine(TILT)))
    res = simulate(R, parse_gcode(GCODE))
    assert res["ok"], res["violations"]
    assert res["duration_s"] > 0.5
    s = res["samples"][-1]
    assert s["bed"] == pytest.approx([0.0, -5.0])


def test_simulate_reports_violation():
    R = Reachability(Kinematics(load_machine(TILT)))
    res = simulate(R, [{"p": [0, 0, 10]}, {"p": [300, 0, 10], "f": 100}])
    assert not res["ok"] and res["violations"]["reach"] > 0


def test_service(client):
    assert client.get("/health").json()["ok"]
    assert client.get("/machine").json()["machine"] == "D5X-TC"
    r = client.post("/reachable", json={"point_bed": [0, 0, 10]}).json()
    assert r["ok"] and len(r["state"]["carriage_z"]) == 6
    r = client.post("/reachable", json={"point_bed": [300, 0, 10]}).json()
    assert not r["ok"] and r["reasons"][0]["code"] == "build_volume"
    r = client.post("/reachable_path", json={"points_bed": [[0, 0, 10], [50, 0, 10]], "step": 10}).json()
    assert r["ok"]
    r = client.post("/simulate", json={"gcode": GCODE}).json()
    assert r["ok"]
    assert client.post("/simulate", json={}).status_code == 422
