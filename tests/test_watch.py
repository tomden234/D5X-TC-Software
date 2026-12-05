# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fehlererkennung (Obico-Ersatz), erste Schicht und Zeitraffer des Phantom-Druckers."""
import io
import time

from fastapi.testclient import TestClient
from PIL import Image

from d5x_soak import config, phantom, watch

GOOD = "G90\nM83\nT0\nPRINT_START TOOL=0\nM204 S5000\nSET_PRINT_STATS_INFO TOTAL_LAYER=12\n" + "".join(
    f"SET_PRINT_STATS_INFO CURRENT_LAYER={n + 1}\n" + "".join(
        f"G1 X{x} Y{y} Z{0.3 + n * 0.2:.1f} E1.5 F600\n" for _ in range(3) for x, y in ((30, -30), (30, 30), (-30, 30), (-30, -30)))
    for n in range(12))


def jpeg():
    out = io.BytesIO()
    Image.new("RGB", (1920, 1080), (20, 40, 60)).save(out, "JPEG")
    return out.getvalue()


def until(cond, feed=None, timeout=60.0):
    t0 = time.time()
    while time.time() - t0 < timeout:
        if feed:
            feed()
        v = cond()
        if v:
            return v
        time.sleep(0.1)
    raise AssertionError("timeout")


def test_first_layer_pause_time_lapse_and_obico(tmp_path):
    app = phantom.create_app(config.load(), tmp_path / "work", time_scale=20.0, data_dir=tmp_path / "data")
    with TestClient(app) as c:
        def feed():                                       # stands in for the rendered cameras
            for cam in ("K1", "K3"):
                c.post(f"/phantom/camera/{cam}/frame", content=jpeg())

        def state():
            return c.get("/phantom/watch").json()

        assert state()["obico"]["level"] == "ok" and state()["settings"]["timelapse"] is True
        c.post("/phantom/faults/config", json={"speed": 100, "monitors": {k: False for k in ("accel", "load_cell", "flow_sensor")}})
        c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
               files={"file": ("w.gcode", GOOD.encode(), "application/octet-stream")})
        until(lambda: (state()["first_layer"] or {}).get("state") == "läuft", feed)
        c.post("/phantom/faults/inject", json={"id": "first_layer", "delay": 0})
        first = until(lambda: (lambda f: f if f and f["state"] != "läuft" else None)(state()["first_layer"]), feed)
        assert first["state"] == "auffällig" and "Erste Schicht" in first["faults"][0], first
        pic = until(lambda: state()["first_layer"]["picture"], feed)
        assert Image.open(io.BytesIO(c.get(pic).content)).width == watch.WIDTH
        s = until(lambda: (lambda s: s if s["obico"]["events"] else None)(state()), feed)
        assert s["obico"]["level"] == "fehler"
        assert c.get("/printer/objects/query?pause_resume").json()["result"]["status"]["pause_resume"]["is_paused"]
        c.post("/phantom/resume")
        rec = until(lambda: next((r for r in state()["recordings"] if r["frames"] >= 3), None), feed)
        frames = c.get(f"/phantom/watch/rec/{rec['id']}").json()["frames"]
        assert c.get(f"/phantom/watch/rec/{rec['id']}/{frames[0]}").content.startswith(b"\xff\xd8")
        assert c.get("/phantom/watch/rec/..%2F..").status_code == 404
        off = c.post("/phantom/watch", json={"obico": False, "obico_pause": False}).json()
        assert off["obico"]["level"] == "aus" and off["settings"]["obico_pause"] is False
        assert app.state.calibration and (tmp_path / "data" / "d5x_watch" / "settings.json").is_file()
        c.post("/printer/print/cancel")


def test_camera_view_grows_with_the_fault():
    item = {"id": "spaghetti", "name": "S", "t_onset": 0.0, "state": "developing", "detected_by": None, "progress": 0.2}
    assert watch.camera_view([item])[0] == 0.0
    assert 0.3 < watch.camera_view([dict(item, progress=0.65)])[0] < 0.7
    assert watch.camera_view([dict(item, detected_by="cam_ai")])[0] == 0.95
    assert watch.camera_view([dict(item, id="cam_frozen")])[0] == 0.0


def test_camera_report_only_turns_a_pause_into_a_warning():
    from d5x_soak.faults import FaultEngine

    log = []
    e = FaultEngine(lambda kind, inst, text: log.append(kind), seed=1)
    e.camera_warns_only = True
    e.configure(speed=1.0, monitors={"flow_sensor": False})
    ctx = {"printing": True, "tcp": [0, 0, 5], "tool": 0, "phase": "print", "part_top": 5.0}
    e.inject("spaghetti", ctx, delay=0)
    for _ in range(300):
        e.advance(0.5, ctx)
        if e.items[0]["reaction"]:
            break
    assert e.items[0]["reaction"] == "warn" and "pause" not in log
