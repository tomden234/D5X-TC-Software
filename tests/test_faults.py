# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fehlersimulation: Katalog, Engine (Erkennung, Reaktion, Bewertung) und der Einbau in den Phantom-Drucker."""
import time

import pytest

from d5x_soak import faults
from d5x_soak.fault_catalog import CATALOG, CATALOG_LIST, SENSORS
from d5x_soak.faults import FaultEngine, FaultError

PRINT = {"printing": True, "tcp": [0.0, 0.0, 10.0], "part_top": 10.0, "tool": 0, "phase": "print", "time_scale": 5.0}
IDLE = {"printing": False, "tcp": [0.0, 0.0, 250.0], "part_top": 0.0, "tool": -1, "phase": None, "time_scale": 5.0}


def engine(seed=3, speed=1.0):
    log = []
    e = FaultEngine(lambda kind, inst, text: log.append((kind, inst["id"], text)), seed=seed)
    now = e.inject
    e.inject = lambda *a, **k: now(*a, **{"delay": 0, **k})          # these tests start the fault at once
    e.configure(speed=speed)
    return e, log


def run(e, ctx, seconds, step=0.5):
    for _ in range(int(seconds / step)):
        e.advance(step, ctx)


def test_catalog_is_consistent():
    ids = [f["id"] for f in CATALOG_LIST]
    assert len(ids) == len(set(ids)) >= 40
    for f in CATALOG_LIST:
        assert f["react"]["action"] in faults.LEVEL, f["id"]
        assert f["expect"] in faults.LEVEL, f["id"]
        assert 1 <= f["sev"] <= 4 and f["develop"] > 0
        assert f["det"], f["id"]
        for d in f["det"]:
            assert d["sensor"] in SENSORS and 0 <= d["at"] <= 1 and 0 < d["p"] <= 1, (f["id"], d)
        if f["react"]["action"] == "pause_retry":
            assert f["react"]["retry_s"] and f["react"]["ok_msg"] and f["react"]["fail_msg"], f["id"]
        if f["esc"] is not None:
            assert f["esc"] > f["develop"] * 0.5, f["id"]
        for k in ("msg", "ok_msg", "fail_msg"):
            f["react"][k].format(tool=0, car=1, cam="K1")
        f["esc_msg"].format(tool=0, car=1, cam="K1")


def test_every_fault_is_detected_and_graded_with_all_sensors():
    """With working sensors every case ends in a reaction or damage within its time frame, never hangs."""
    for fid, spec in CATALOG.items():
        e, log = engine(speed=1.0)
        ctx = dict(PRINT, phase="change") if spec["trig"] == "toolchange" else PRINT
        e.inject(fid, ctx, force=True)
        e.configure(sensitivity=3.0)
        run(e, ctx, (spec["esc"] or spec["develop"] + 8) + 40, 0.5)
        view = e.state()["active"] + e.state()["history"]
        item = [v for v in view if v["id"] == fid][0]
        assert item["grade"] != "pending" or item["state"] in ("stuck", "resolved"), (fid, item["state"], item["grade"])


def test_detection_then_pause():
    e, log = engine()
    e.inject("part_detach", PRINT)
    run(e, PRINT, 70)
    kinds = [k for k, _, _ in log]
    assert "pause" in kinds and any("Teil hat sich gelöst" in t for _, _, t in log)
    h = [x for x in e.state()["active"] if x["id"] == "part_detach"][0]
    assert h["detected_by"] in ("cam_ai", "accel") and h["reaction"] == "pause"
    assert h["grade"] in ("ok", "late")


def test_sensors_off_means_damage():
    e, log = engine()
    e.configure(monitors={"cam_ai": False, "accel": False})
    e.inject("part_detach", PRINT)
    run(e, PRINT, 90)
    assert ("cancel", "part_detach", "Düse hat das gelöste Teil gerammt, Teil und Kopf beschädigt") in log
    assert e.state()["active"][0]["grade"] == "missed"
    assert not any(k == "pause" for k, _, _ in log)


def test_blocked_camera_removes_coverage():
    e, log = engine()
    e.inject("cam_blocked", IDLE, params={"cam": "K2"})
    e.inject("part_detach", PRINT)
    spec = CATALOG["part_detach"]
    spec_cams = e._healthy_cams(spec, e.items[1])
    run(e, PRINT, 8)
    assert e.cam_modes() == {"K2": "dark"}
    assert "K2" not in e._healthy_cams(spec, e.items[1]) and "K1" in e._healthy_cams(spec, e.items[1])


def test_armed_until_toolchange():
    e, log = engine()
    e.inject("tc_dock_miss", IDLE)
    run(e, IDLE, 5)
    assert e.items[0]["state"] == "armed" and e.items[0]["t_onset"] is None
    chg = dict(IDLE, phase="change")
    e.advance(0.5, chg)
    assert e.items[0]["state"] == "developing"
    run(e, chg, 20)
    assert any(k == "pause" for k, _, _ in log)


def test_pause_retry_resolves_or_sticks():
    results = set()
    for seed in range(12):
        e, log = engine(seed=seed)
        e.inject("tc_dock_miss", dict(IDLE, phase="change"), seed=seed)
        run(e, dict(IDLE, phase="change"), 40)
        results.add(e.history[0]["state"] if e.history else e.items[0]["state"])
    assert results <= {"resolved", "stuck"} and len(results) == 2


def test_requires_printing_unless_forced():
    e, _ = engine()
    with pytest.raises(FaultError):
        e.inject("part_detach", IDLE)
    e.inject("part_detach", IDLE, force=True)
    with pytest.raises(FaultError):
        e.inject("part_detach", IDLE, force=True)          # already running


def test_heater_overlay_and_estop():
    e, log = engine()
    e.inject("thermal_runaway", IDLE, params={"tool": 2})
    run(e, IDLE, 12)
    assert e.heater_overlay("extruder2", 215.0, 215.0) > 215.0
    assert e.heater_overlay("extruder3", 215.0, 215.0) == 215.0       # other tool untouched
    run(e, IDLE, 40)
    assert any(k == "estop" for k, _, _ in log)
    assert e.state()["history"][0]["grade"] in ("ok", "late")


def test_visuals_and_clear():
    e, _ = engine()
    e.inject("spaghetti", PRINT)
    run(e, PRINT, 10)
    v = e.visuals()
    assert len(v) > 10 and all(b["r"] > 0 and all(len(p) == 3 for p in b["pts"]) for b in v if b["k"] == "tube")
    assert e.clear() == 1 and e.visuals() == [] and e.state()["active"] == []


def test_time_factor():
    e, _ = engine()
    e.configure(monitors={k: False for k in SENSORS})              # nobody notices: the print really runs faster
    e.inject("too_fast", PRINT)
    run(e, PRINT, 6)
    assert e.time_factor() > 1.5
    e.clear()
    assert e.time_factor() == 1.0


def test_pending_counts_real_time_then_begins():
    e, log = engine(speed=100.0)                                   # the fault clock does not shorten the delay
    r = e.inject("part_detach", PRINT, delay=15)
    assert r["state"] == "pending" and r["countdown"] == 15.0 and r["events"][-1]["text"] == "Fehler kommt in 15 s"
    run(e, PRINT, 14)
    assert e.items[0]["state"] == "pending" and e.state()["active"][0]["countdown"] == 1.0
    assert not log and not e.visuals() and e.items[0]["t_onset"] is None
    with pytest.raises(FaultError):
        e.inject("part_detach", PRINT, delay=0)                    # a pending case counts as running
    e.advance(1.0, PRINT)
    assert e.items[0]["state"] == "developing" and e.items[0]["t_onset"] is not None


def test_delay_default_limits_and_toolchange():
    e = FaultEngine(lambda *a: None, seed=1)
    assert e.inject("part_detach", PRINT)["countdown"] == faults.DEFAULT_DELAY == 15.0
    assert e.inject("spaghetti", PRINT, delay=500)["countdown"] == 60.0
    assert e.inject("warp_corner", PRINT, delay=0)["state"] == "developing"
    assert e.inject("tc_dock_miss", dict(IDLE, phase="change"), delay=2)["state"] == "pending"
    for _ in range(3):
        e.advance(1.0, IDLE)
    assert [i["state"] for i in e.items if i["id"] == "tc_dock_miss"] == ["armed"]
    with pytest.raises(FaultError):
        e.inject("first_layer", PRINT, delay="bald")


def test_pending_is_dropped_when_the_print_ended_and_clear_leaves_no_grade():
    e, log = engine()
    e.inject("part_detach", PRINT, delay=2)
    run(e, IDLE, 3)
    assert e.items[0]["state"] == "finished" and e.items[0]["t_onset"] is None and not log
    e.clear()
    e.inject("spaghetti", PRINT, delay=30)
    assert e.clear() == 1 and not any(h["id"] == "spaghetti" for h in e.history)


def test_debris_lies_at_the_part_not_at_the_head():
    e, _ = engine()
    e.inject("spaghetti", dict(PRINT, tcp=[-175.0, -250.0, 520.0], part_pos=[10.0, 20.0, 3.0]))
    run(e, PRINT, 5)
    tubes = [b for b in e.visuals() if b["k"] == "tube" and len(b["pts"]) > 1]
    assert tubes and all(abs(p[0] - 10) <= 75 and abs(p[1] - 20) <= 75 for b in tubes for p in b["pts"])


def test_stringing_pulls_threads_before_the_camera_sees_them():
    e, _ = engine()
    ctx = dict(PRINT, seg=10, travels=lambda a, b: [([0.0, 0.0, 2.0], [30.0, 0.0, 2.0])])
    e.inject("stringing", ctx, delay=0)
    seen = []
    for k in range(400):
        e.advance(0.2, dict(ctx, seg=11 + k))
        if e.items[0]["t_detect"] is not None:
            break
        seen.append(len(e.visuals()))
    assert e.items[0]["t_detect"] is not None and seen[-1] >= 20 and seen[0] < seen[-1]
    assert e.items[0]["threads"]


def test_loose_part_warped_corner_and_no_growth_while_paused():
    e, _ = engine()
    e.configure(monitors={k: False for k in SENSORS})
    ctx = dict(PRINT, seg=50)
    e.inject("part_detach", ctx, delay=0)
    e.inject("warp_corner", ctx, delay=0)
    run(e, ctx, 4)
    v = {b["k"]: b for b in e.visuals()}
    assert v["loose"]["seg"] == 50 and v["loose"]["tilt"] > 0 and v["warp"]["lift"] > 0
    run(e, dict(ctx, paused=True), 3)
    assert {b["k"]: b for b in e.visuals()}["warp"]["lift"] == v["warp"]["lift"]


# ---------------------------------------------------------------------- im Phantom-Drucker
try:
    from fastapi.testclient import TestClient

    from d5x_soak import config, phantom
except ImportError:                                              # pragma: no cover
    TestClient = None


@pytest.fixture()
def client(tmp_path):
    if TestClient is None:
        pytest.skip("fastapi fehlt")
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=50.0, data_dir=tmp_path / "data")
    with TestClient(app) as c:
        yield c, app


def until(cond, timeout=30.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        v = cond()
        if v:
            return v
        time.sleep(0.05)
    raise AssertionError("timeout")


def test_api_inject_detect_and_console(client):
    c, app = client
    cat = c.get("/phantom/faults?catalog=true").json()
    assert len(cat["catalog"]) >= 40 and cat["state"]["monitors"]["cam_ai"] is True
    assert c.post("/phantom/faults/inject", json={"id": "part_detach"}).status_code == 400          # no print running
    c.post("/phantom/faults/config", json={"speed": 200})
    r = c.post("/phantom/faults/inject", json={"id": "cam_blocked", "params": {"cam": "K1"}, "delay": 0})
    assert r.status_code == 200
    live = c.get("/phantom/live").json()
    assert live["faults"]["n"] == 1
    until(lambda: any("Kamera K1" in m["message"] for m in c.get("/server/gcode_store?count=200").json()["result"]["gcode_store"]))
    assert c.get("/phantom/live").json()["faults"]["cam"] == {"K1": "dark"}
    assert c.post("/phantom/faults/clear", json={}).json()["cleared"] == 1
    assert c.get("/fehler").status_code == 200


def test_gcode_command_and_estop(client):
    c, app = client
    c.post("/phantom/faults/config", json={"speed": 200})
    c.post("/printer/gcode/script", json={"script": "D5X_FAULT ID=thermal_runaway DELAY=0"})
    until(lambda: c.get("/server/info").json()["result"]["klippy_state"] == "shutdown")
    msg = c.get("/printer/info").json()["result"]["state_message"]
    assert "runaway" in msg or "300 Grad" in msg      # Heizungsschutz oder Eskalation der Fehlersimulation
    c.post("/printer/gcode/script", json={"script": "FIRMWARE_RESTART"})
    assert c.get("/server/info").json()["result"]["klippy_state"] == "ready"
    assert c.get("/phantom/faults").json()["state"]["active"] == []
