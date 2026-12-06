# SPDX-License-Identifier: AGPL-3.0-or-later
"""Testlauf der Fehlerbehandlung: Zeitraffer, Auswertung, Ablage, Live-Lauf im Phantom-Drucker."""
import time

import pytest

from d5x_soak import training
from d5x_soak.fault_catalog import CATALOG, SENSORS


def test_time_lapse_counts_every_case_once_and_is_repeatable():
    a = training.simulate(240, 120, seed=7)
    s = a["summary"]
    assert s["n"] > 50 and s["n"] == len(a["records"]) == sum(c["n"] for c in s["cases"])
    assert s["detected"] + s["undetected"] == s["n"] and s["hits"] <= s["detected"]
    assert a["records"] == training.simulate(240, 120, seed=7)["records"]
    assert any(r["overlap"] for r in a["records"])
    assert not any(r["overlap"] for r in training.simulate(240, 120, overlap=False, seed=7)["records"])


def test_bad_conditions_miss_more_and_blind_sensors_miss_everything():
    good = training.simulate(600, 120, seed=5)["summary"]
    bad = training.simulate(600, 120, sensitivity=0.15, seed=5)["summary"]
    assert bad["hit_pct"] < good["hit_pct"] - 15 and bad["missed"]
    blind = training.simulate(60, 120, monitors={k: False for k in SENSORS}, seed=5)["summary"]
    assert blind["n"] and blind["detected"] == 0 and blind["hits"] == 0


def test_groups_and_wrong_input():
    r = training.simulate(120, 120, cats=["kamera"], seed=1)
    assert r["records"] and {CATALOG[x["id"]]["cat"] for x in r["records"]} == {"kamera"}
    with pytest.raises(training.TrainingError):
        training.simulate(60, 120, cats=["gibtsnicht"])
    with pytest.raises(training.TrainingError):
        training.simulate("abc", 120)


def test_store_and_checklist(tmp_path):
    st = training.Store(tmp_path)
    a = st.save(training.simulate(60, 120, seed=3))
    b = st.save(training.simulate(60, 120, seed=4))
    assert a["id"] != b["id"] and {x["id"] for x in st.listing()} == {a["id"], b["id"]}
    assert st.load(a["id"])["records"] == a["records"]
    lines = st.checklist_csv().strip().split("\r\n")
    assert len(lines) == len(CATALOG) + 1 and "Echte Firmware" in lines[0]
    assert (tmp_path / "d5x_training" / f"{a['id']}.csv").read_bytes().startswith(b"\xef\xbb\xbf")
    with pytest.raises(training.TrainingError):
        st.load("../x")


# ---------------------------------------------------------------------- im Phantom-Drucker
from fastapi.testclient import TestClient

from d5x_soak import config, phantom

GOOD = "G90\nM83\nT0\nPRINT_START TOOL=0\nM204 S5000\n" + "".join(
    f"G1 X{x} Y{y} Z{0.3 + k * 0.2:.1f} E1.5 F600\n" for k in range(150) for x, y in ((30, -30), (30, 30), (-30, 30), (-30, -30)))


def until(cond, timeout=60.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = cond()
        if v:
            return v
        time.sleep(0.1)
    raise AssertionError("timeout")


def test_api_time_lapse_and_live_run(tmp_path, monkeypatch):
    monkeypatch.setattr(training, "LIVE_HOLD", 0.5)
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=20.0, data_dir=tmp_path / "data")
    with TestClient(app) as c:
        r = c.post("/phantom/training/start", json={"mode": "zeitraffer", "minutes": 60, "interval": 120, "seed": 2}).json()
        assert r["report"]["summary"]["n"] > 5
        assert c.get(f"/phantom/training/run/{r['report']['id']}/csv").status_code == 200
        assert c.get("/phantom/training/checklist.csv").status_code == 200
        assert c.post("/phantom/training/start", json={"mode": "live"}).status_code == 400       # nothing to print yet
        c.post("/server/files/upload", data={"root": "gcodes", "print": "false"},
               files={"file": ("lauf.gcode", GOOD.encode(), "application/octet-stream")})
        c.post("/phantom/faults/config", json={"speed": 100})
        r = c.post("/phantom/training/start", json={"mode": "live", "minutes": 5, "interval": 5, "delay": 0, "overlap": False,
                                                     "cats": ["thermik", "kamera", "haftung"], "seed": 4})
        assert r.status_code == 200, r.text
        assert c.post("/phantom/training/start", json={"mode": "live"}).status_code == 400       # one at a time
        got = until(lambda: (lambda s: s if len(s["report"]["records"]) >= 3 else None)(c.get("/phantom/training").json()), 120)
        assert got["live"]["active"]
        end = c.post("/phantom/training/stop").json()
        assert not end["live"]["active"] and end["report"]["id"] and end["report"]["summary"]["n"] >= 3
        assert end["report"]["prints"]["started"] >= 1
        assert "Testlauf" in c.get("/fehler").text


def test_realistic_detection_is_worse_than_ideal_and_has_false_alarms():
    ideal = training.simulate(1440, 180, seed=3, realism="ideal")
    real = training.simulate(1440, 180, seed=3)                     # realistic is the default
    assert real["realism"] == "realistic" and ideal["false_alarms"]["n"] == 0
    assert real["false_alarms"]["n"] > 0 and real["false_alarms"]["down_s"] > 0
    assert real["summary"]["detected_pct"] < ideal["summary"]["detected_pct"] - 3
    assert real["summary"]["hit_pct"] < ideal["summary"]["hit_pct"] - 15
    assert real["summary"]["median_s"] > ideal["summary"]["median_s"]


def test_live_run_at_50x_restores_speed(tmp_path, monkeypatch):
    monkeypatch.setattr(training, "LIVE_HOLD", 0.2)
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=20.0, data_dir=tmp_path / "data")
    with TestClient(app) as c:
        c.post("/server/files/upload", data={"root": "gcodes", "print": "false"},
               files={"file": ("lauf.gcode", GOOD.encode(), "application/octet-stream")})
        r = c.post("/phantom/training/start", json={"mode": "live", "minutes": 240, "rate": 50, "interval": 120, "delay": 0,
                                                     "cats": ["thermik", "kamera"], "seed": 4})
        assert r.status_code == 200 and r.json()["live"]["rate"] == 50
        until(lambda: len(c.get("/phantom/training").json()["report"]["records"]) >= 2, 120)
        end = c.post("/phantom/training/stop").json()
        assert end["report"]["rate"] == 50 and end["report"]["realism"] == "realistic"
