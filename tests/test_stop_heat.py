# SPDX-License-Identifier: AGPL-3.0-or-later
"""06.12.2026: the print waits for the bed (M190) and the nozzle (M109); Stop parks like Pause and then ends the print."""
import pytest

from d5x_soak import config, pause, phantom

from test_hub import objects, until
from test_pause import LONG, printing_segment


@pytest.fixture()
def app(tmp_path):
    d = tmp_path
    return phantom.create_app(config.load(), d / "work", time_scale=100.0, data_dir=d / "data")


def test_print_waits_for_the_bed(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        live = lambda: c.get("/phantom/live").json()
        c.post("/phantom/speed?x=100")
        c.post("/server/files/upload", files={"file": ("warm.gcode", LONG.encode())}, data={"print": "true"})
        job = until(lambda: hub.ph.current if hub.ph.current and hub.ph.current.get("state") == "wartet" else None, 120.0)
        bed = objects(c, "heater_bed")["heater_bed"]
        assert bed["target"] == 60 and bed["temperature"] < 58, bed          # still cold: the print holds
        assert "Bett" in job["wait"]
        t_hold = hub.ph.play["player"].now()
        # while it waits, the clock does not run on
        import time
        time.sleep(0.3)
        assert hub.ph.play is None or hub.ph.play["player"].now() == pytest.approx(t_hold, abs=0.5) or job["state"] != "wartet"
        until(lambda: hub.ph.current is None or hub.ph.current.get("state") == "druckt", 120.0)
        assert objects(c, "heater_bed")["heater_bed"]["temperature"] >= 58.9 or hub.ph.current is None
        assert live()["state"] in ("printing", "complete")        # the rest of the (long) file is not waited for
        c.post("/printer/print/cancel")
        c.post("/phantom/speed?x=500")
        until(lambda: hub.ph.current is None and live()["state"] != "printing", 180.0)


def test_stop_parks_then_ends_and_cools(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        live = lambda: c.get("/phantom/live").json()
        c.post("/phantom/speed?x=0.1")
        c.post("/server/files/upload", files={"file": ("warm.gcode", LONG.encode())})
        c.post("/printer/print/start?filename=warm.gcode")
        until(lambda: live()["state"] == "printing" and live()["key"])
        hub.ph.stopping = False
        _, t = printing_segment(hub.ph.play["tl"])
        c.post(f"/phantom/seek?t={t}")
        c.post("/printer/print/cancel")
        assert hub.ph.stopping and hub.ph.play is not None             # it does not just stop: it drives to the park position
        c.post("/phantom/speed?x=500")
        until(lambda: live()["state"] == "cancelled", 180.0)
        assert hub.position()[1] == pytest.approx(pause.PARK_Y, abs=0.5) and hub.position()[2] >= pause.PARK_Z
        assert hub.ph.jobs[0]["state"] == "abgebrochen"
        assert all(h["target"] == 0 for h in hub.pr.heaters.values())


def test_emergency_stop_is_still_immediate(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        c.post("/phantom/speed?x=0.1")
        c.post("/printer/firmware_restart")
        c.post("/server/files/upload", files={"file": ("warm.gcode", LONG.encode())})
        c.post("/printer/print/start?filename=warm.gcode")
        until(lambda: c.get("/phantom/live").json()["state"] == "printing")
        c.post("/printer/emergency_stop")
        until(lambda: hub.ph.current is None, 10.0)


def test_machine_calibration_runs_in_order(app):
    from fastapi.testclient import TestClient

    with TestClient(app) as c:
        hub = app.state.hub
        c.post("/printer/firmware_restart")
        c.post("/phantom/speed?x=100")
        c.post("/printer/gcode/script", json={"script": "G28"})
        until(lambda: not hub.manual_motion(), 120.0)
        r = c.post("/printer/gcode/script", json={"script": "DX_CALIBRATE FULL=1"})   # seit 17.12. (11838a3): ohne FULL=1 nur Kreis + Netz
        assert r.status_code == 200
        until(lambda: hub.mcal["running"] or hub.mcal["mesh"], 30.0)
        until(lambda: not hub.mcal["running"], 400.0)
        m = hub.mcal
        assert sorted(m["towers"]) == ["1", "2", "3"] and m["top"]["ok"] and m["bed"]["z0_mm"] > 0 and m["mesh"]["points"] > 0
        st = objects(c, "d5x_calibration")["d5x_calibration"]
        assert st["simulated"] and not st["running"] and st["top"]
        # one tower again resets the common reference: it has to be touched together again
        c.post("/printer/gcode/script", json={"script": "DX_CAL_TOWER TOWER=2"})
        until(lambda: not hub.mcal["running"], 100.0)
        assert hub.mcal["top"] is None
