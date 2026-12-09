# SPDX-License-Identifier: AGPL-3.0-or-later
"""Phantom printer: the slicer's Moonraker upload reaches the twin, which checks and plays the file back."""
import io
import time
import zipfile

import pytest
from fastapi.testclient import TestClient

from d5x_soak import config, phantom

GOOD = "G90\nM83\nT0\nPRINT_START TOOL=0\nM204 S5000\nG1 X-30 Y-30 Z0.3 F12000\n" + "".join(
    f"G1 X{x} Y{y} Z0.3 E1.5 F3000\n" for x, y in ((30, -30), (30, 30), (-30, 30), (-30, -30))) + "G1 Z5 F600\n"
BAD = GOOD + "G1 X260 Y0 Z5 E5 F3000\n"


@pytest.fixture()
def client(tmp_path):
    app = phantom.create_app(config.load(), tmp_path, time_scale=50.0)
    with TestClient(app) as c:
        yield c, app.state.phantom


def wait(ph, timeout=120):
    t0 = time.time()
    while (ph.current is not None or (ph.jobs and ph.jobs[0]["state"] == phantom.CHECK_PENDING)) and time.time() - t0 < timeout:
        time.sleep(0.1)
    return ph.jobs[0]


def test_server_info_like_moonraker(client):
    c, _ = client
    assert c.get("/server/info").json()["result"]["klippy_state"] == "ready"
    assert c.get("/server/files/roots").json()["result"][0]["name"] == "gcodes"
    assert "Phantom" in c.get("/").text


def test_upload_and_print_like_orca(client):
    c, ph = client
    r = c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
               files={"file": ("wuerfel.gcode", GOOD.encode(), "application/octet-stream")}).json()
    assert r["item"]["path"] == "wuerfel.gcode" and r["print_started"] is True
    j = wait(ph)
    assert j["state"] == "fertig, keine Fehler", j
    assert j["progress"] == 1.0 and j["moves"] >= 6
    assert "keine Fehler" in c.get("/phantom/report/wuerfel.gcode").text
    assert c.get("/printer/objects/query?print_stats").json()["result"]["status"]["print_stats"]["state"] == "complete"
    sent = "\n".join(ph.pr.received)
    assert not any(h in sent for h in ("M104", "M109", "M140", "M190"))      # nothing is heated


def test_bad_file_is_reported_and_upload_without_print(client):
    c, ph = client
    r = c.post("/server/files/upload", data={"root": "gcodes", "print": "false"},
               files={"file": ("..\\zu_weit.gcode", BAD.encode(), "application/octet-stream")}).json()
    assert r["item"]["path"] == "zu_weit.gcode" and r["print_started"] is False and not ph.jobs
    assert c.post("/printer/print/start", json={"filename": "zu_weit.gcode"}).json()["result"] == "ok"
    j = wait(ph)
    assert j["state"] == "fertig, Fehler gefunden" and "reach" in {f["kind"] for f in j["findings"]}
    assert c.post("/printer/print/start", json={"filename": "fehlt.gcode"}).status_code == 404


def test_gcode_3mf(client):
    c, ph = client
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("Metadata/plate_2.gcode", GOOD)
    r = c.post("/server/files/upload", data={"root": "gcodes", "print": "true", "plateindex": "2"},
               files={"file": ("teil.gcode.3mf", b.getvalue(), "application/octet-stream")}).json()
    assert r["print_started"]
    assert wait(ph)["state"] == "fertig, keine Fehler"


def test_device_page_live_data_and_toolpath(client):
    c, ph = client
    assert "WebGL" in c.get("/").text or "webgl2" in c.get("/").text
    c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
           files={"file": ("live.gcode", ("PRINT_START BED_TEMP=60 CHAMBER_TEMP=80 T0_TEMP=215\n" + GOOD).encode(), "application/octet-stream")})
    j = wait(ph)
    s = c.get("/phantom/live").json()
    assert s["state"] == "complete" and s["progress"] == 1.0 and len(s["transforms"]) == len(c.get("/ansicht/bodies").json()["moving"])
    seg = c.get("/phantom/toolpath", params={"key": j["key"]}).content
    assert len(seg) == 4 * 8 * 4                         # four extruded sides of the square
    st = c.get("/printer/objects/query?heater_bed&extruder7&heater_generic%20chamber").json()["result"]["status"]
    assert set(st) >= {"heater_bed", "extruder7"}
    pr = ph.pr
    assert pr.heaters["heater_generic chamber"]["target"] == 0.0     # print end switched it off; 80 would be capped at 55
    pr.run_script("PRINT_START CHAMBER_TEMP=80 BED_TEMP=150")
    assert pr.heaters["heater_generic chamber"]["target"] == 55.0 and pr.heaters["heater_bed"]["target"] == 120.0


def test_report_page_while_printing(client):
    c, ph = client
    assert "noch keinen Bericht" in c.get("/phantom/report/unbekannt.gcode").text


def test_view_script_parses():
    """The device page is one inline script: a syntax error there leaves the whole window empty."""
    import re
    import shutil
    import subprocess
    from pathlib import Path

    import pytest

    node = shutil.which("node")
    if not node:
        pytest.skip("node not installed")
    html = (Path(__file__).parents[1] / "d5x_soak" / "phantom_view.html").read_text(encoding="utf-8")
    js = re.findall(r"<script[^>]*>(.*?)</script>", html, re.S)[-1]
    r = subprocess.run([node, "--check", "-"], input=js, capture_output=True, text=True, encoding="utf-8")
    assert r.returncode == 0, r.stderr


def test_print_end_does_not_wait_for_the_check(client, monkeypatch):
    """1.1: the print ends with its file; a slow check no longer holds the job at 100 % (and blocks the next upload)."""
    c, ph = client
    import threading
    gate = threading.Event()
    slow = ph._check

    def held(job, text):
        gate.wait(60)
        slow(job, text)

    monkeypatch.setattr(ph, "_check", held)
    c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
           files={"file": ("eins.gcode", GOOD.encode(), "application/octet-stream")})
    t0 = time.time()
    while ph.current is not None and time.time() - t0 < 120:
        time.sleep(0.1)
    assert ph.current is None and ph.jobs[0]["state"] == phantom.CHECK_PENDING
    assert c.get("/printer/objects/query?print_stats").json()["result"]["status"]["print_stats"]["state"] == "complete"
    r = c.post("/server/files/upload", data={"root": "gcodes", "print": "true"},
               files={"file": ("zwei.gcode", GOOD.encode(), "application/octet-stream")}).json()
    assert r["print_started"] is True                     # the slicer can send the next file at once
    gate.set()
    t0 = time.time()
    while (ph.current is not None or any(j["state"] == phantom.CHECK_PENDING for j in ph.jobs[:2])) and time.time() - t0 < 120:
        time.sleep(0.1)
    assert ph.jobs[1]["state"] == "fertig, keine Fehler" and ph.jobs[0]["state"] == "fertig, keine Fehler"
