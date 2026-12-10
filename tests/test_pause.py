# SPDX-License-Identifier: AGPL-3.0-or-later
"""Pause of a phantom print: the head parks; resume wipes the nozzle, returns and finishes the same print."""
import numpy as np
import pytest

from d5x_soak import config, pause, phantom, timeline

from test_hub import console, objects, until

LONG = ("G90\nM83\nPRINT_START TOOL=0 BED_TEMP=60 T0_TEMP=215\nG1 X-60 Y-30 Z0.3 F12000\n"
        "G1 X60 Y-30 E6 F60\nG1 X60 Y30 E3\nG1 Z5 F600\nPRINT_END\n")


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    d = tmp_path_factory.mktemp("pause")
    return phantom.create_app(config.load(), d / "work", time_scale=100.0, data_dir=d / "data")


def printing_segment(tl):
    i = int(np.nonzero(tl.kind == timeline.PRINT)[0][0])
    return i, 0.5 * (float(tl.t1[i - 1]) + float(tl.t1[i]))


def length(path):
    return float(np.linalg.norm(path[:, 3:6] - path[:, :3], axis=1).sum())


def test_park_and_resume_keep_the_print(app):
    kin = app.state.hub.pr.kin
    tl = timeline.build(LONG, kin)
    i, t = printing_segment(tl)
    ride = pause.Parked(tl, kin, t)
    assert ride.split and ride.i == i and np.allclose(ride.tl.at(t)["p"], tl.at(t)["p"], atol=1e-3)
    end = ride.tl.at(ride.tl.duration)
    assert end["p"][1] == pytest.approx(pause.PARK_Y) and end["p"][2] >= pause.PARK_Z and "geparkt" in end["step"]["label"]
    full, goes_on = ride.resumed()
    assert np.allclose(full.at(goes_on - 0.05)["p"], ride.p, atol=1e-3)              # back where it stopped
    assert np.allclose(full.at(full.duration)["p"], tl.at(tl.duration)["p"], atol=1e-3)
    between = [s["label"] for s in full.steps if ride.tl.duration - 0.1 <= s["t"] < goes_on]
    assert any("spülen" in x for x in between) and any("abstreifen" in x for x in between)
    assert length(full.path) == pytest.approx(length(tl.path), rel=1e-4)             # nothing printed twice or lost
    assert (np.diff(full.t1) >= -1e-9).all() and len(full.heat) == len(tl.heat)
    assert np.allclose(full.P[full.path[:, 6].astype(int) + 1], full.path[:, 3:6], atol=1e-3)
    again = pause.Parked(full, kin, goes_on + 1.0)                                   # a second pause on top
    assert length(again.resumed()[0].path) == pytest.approx(length(tl.path), rel=1e-4)


def test_pause_waits_for_the_running_sequence(app):
    kin = app.state.hub.pr.kin
    tl = timeline.build(LONG, kin)
    ride = pause.Parked(tl, kin, 5.0)                                                # homing
    assert ride.cut_t >= tl.start_end - 1e-6 and not ride.split
    assert ride.tl.start_end == tl.start_end
    with pytest.raises(ValueError):
        pause.Parked(tl, kin, tl.duration - 0.01)


def test_printer_pause_parks_and_resume_wipes(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        live = lambda: c.get("/phantom/live").json()
        c.post("/phantom/speed?x=0.1")
        c.post("/server/files/upload", files={"file": ("lang.gcode", LONG.encode())}, data={"print": "true"})
        until(lambda: live()["state"] == "printing" and live()["key"])
        _, t = printing_segment(hub.ph.play["tl"])
        c.post(f"/phantom/seek?t={t}")
        before = live()
        c.post("/printer/print/pause")
        s = live()
        assert s["paused"] and not s["halted"] and s["key"] != before["key"]          # paused, but the head still drives
        assert objects(c, "print_stats")["print_stats"]["state"] == "paused"
        assert c.post("/phantom/seek?t=1").status_code == 409
        c.post("/phantom/speed?x=500")
        s = until(lambda: (lambda x: x if x["halted"] else None)(live()))
        assert hub.position()[1] == pytest.approx(pause.PARK_Y, abs=0.5)
        assert s["progress"] < 0.999 and s["remaining_s"] > 10
        c.post("/phantom/speed?x=0.1")
        c.post("/printer/print/resume")
        s = live()
        assert not s["paused"] and objects(c, "print_stats")["print_stats"]["state"] == "printing"
        assert any("Düse wischen" in m for m in console(c))
        c.post("/phantom/speed?x=500")
        until(lambda: live()["state"] == "complete", 180.0)
        assert hub.ph.jobs[0]["state"].startswith("fertig")


def test_resume_before_the_head_left_forgets_the_pause_and_cancel_while_parked(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        live = lambda: c.get("/phantom/live").json()
        c.post("/phantom/speed?x=0.1")
        c.post("/printer/print/start?filename=lang.gcode")
        until(lambda: live()["state"] == "printing" and live()["key"])
        duration = hub.ph.play["tl"].duration
        c.post("/phantom/seek?t=5")                                                   # during homing
        c.post("/phantom/pause")
        assert live()["paused"]
        c.post("/phantom/resume")
        assert not live()["paused"] and live()["duration"] == pytest.approx(duration, abs=0.01)
        c.post("/printer/print/pause")
        c.post("/printer/print/cancel")                                               # Stop parks first, then it ends
        assert hub.ph.stopping or hub.ph.play is None
        c.post("/phantom/speed?x=500")
        until(lambda: live()["state"] == "cancelled", 180.0)
        assert not live()["paused"] and hub.ph.play is None


@pytest.mark.parametrize("fault", ["part_detach", "nozzle_clog"])
def test_pause_from_a_fault_parks_the_head(tmp_path, fault):
    from fastapi.testclient import TestClient

    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=100.0, data_dir=tmp_path / "data")   # own clock thread
    with TestClient(app) as c:
        hub = app.state.hub
        live = lambda: c.get("/phantom/live").json()
        c.post("/phantom/speed?x=0.1")
        c.post("/server/files/upload", files={"file": ("lang.gcode", LONG.encode())}, data={"print": "true"})
        until(lambda: live()["state"] == "printing" and live()["key"])
        _, t = printing_segment(hub.ph.play["tl"])
        c.post(f"/phantom/seek?t={t}")
        hub.faults.configure(200.0, None, 3.0)
        assert c.post("/phantom/faults/inject", json={"id": fault, "delay": 0, "force": True}).status_code == 200
        until(lambda: live()["paused"])
        c.post("/phantom/speed?x=500")
        until(lambda: any("pausiert" in m for m in console(c)))
        if fault == "part_detach":
            until(lambda: live()["halted"])
            assert hub.position()[1] == pytest.approx(pause.PARK_Y, abs=0.5)
            c.post("/printer/print/resume")
            assert not live()["paused"]
        c.post("/phantom/faults/clear", json={})
        if live()["paused"]:
            c.post("/printer/print/resume")
        c.post("/printer/print/cancel")
        until(lambda: live()["state"] == "cancelled")


def test_pause_while_waiting_over_the_bed_parks_at_once(app):
    kin = app.state.hub.pr.kin
    tl = timeline.build(LONG, kin)
    # seit v15 laeuft waehrend "Aufheizen: Bett" die Kalibrierung oben an den Tuermen (wird zu Ende gefahren);
    # ueber dem Bett wartet der Kopf erst in "Warten auf Bett und Platte" (JETZT2 Aufgabe 4)
    heat = next(s["t"] for s in tl.steps if s["label"].startswith("Warten auf Bett"))
    ride = pause.Parked(tl, kin, heat + 10.0)
    assert ride.cut_t == pytest.approx(heat + 10.0)
    assert ride.resumed()[0].duration > tl.duration


def test_pause_never_stops_inside_a_tool_change(app):
    kin = app.state.hub.pr.kin
    tl = timeline.build(LONG.replace("G1 X60 Y30 E3\n", "T1\nG1 X60 Y30 E3\n"), kin)
    seen = 0
    for i in range(len(tl.t1)):
        if tl.steps[int(tl.step[i])]["phase"] != "change":
            continue
        t0 = float(tl.t1[i - 1]) if i else 0.0
        cut = pause.find_cut(tl, 0.5 * (t0 + float(tl.t1[i])))
        if cut is None:
            continue
        seen += 1
        j = cut[0]                                       # the whole change, with the way back, comes first
        assert j > i and tl.steps[int(tl.step[j])]["phase"] == "print"
    assert seen

