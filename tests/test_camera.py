# SPDX-License-Identifier: AGPL-3.0-or-later
"""AP14: calibration on synthetic pictures with known pose (<= 1 deg, <= 5 mm), error cases, service with webcam mock."""
import math

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
from d5x_camera import cad, calib, mock, render, store, targets  # noqa: E402

DIST = np.array([-0.12, 0.03, 0.001, -0.001, 0.0])


def true_cam(cam, shift=(12, -9, 15), down=2.5, roll=1.5):
    c = cad.nominal(cam)
    R = cad.rotation(c["nominal"]["look"], c["nominal"]["down_deg"] + down, roll)
    C = c["C"] + np.array(shift, float)
    return dict(c, R=R, t=-R @ C, C=C, dist=DIST)


@pytest.fixture(scope="module", params=["K1", "K2"])
def calibrated(request):
    cam = request.param
    tr = true_cam(cam)
    return cam, tr, calib.intrinsics(render.calibration_set(tr))


def test_intrinsics(calibrated):
    _, tr, I = calibrated
    assert I["ok"] and I["ampel"] == "gruen" and I["used"] >= 12
    assert abs(I["K"][0, 0] / tr["K"][0, 0] - 1) < 0.005


def test_extrinsics_within_5mm_and_1deg(calibrated):
    cam, tr, I = calibrated
    img = render.picture(tr, targets.load_targets()["boards"], seed=5)
    E = calib.extrinsics(img, cam, I["K"], I["dist"])
    assert E["ok"], E["reason"]
    dR = E["R"] @ tr["R"].T
    assert np.linalg.norm(E["C"] - tr["C"]) <= 5.0
    assert math.degrees(math.acos(min(1, (np.trace(dR) - 1) / 2))) <= 1.0
    txt = " ".join(E["advice"])
    assert "tiefer" in txt and "nach oben kippen" in txt and "gegen den" in txt
    P = np.array([[50.0, -80.0, 0.0], [-120.0, 30.0, 0.0]])          # pixel -> bed millimetres
    q, _ = cad.project(P, tr)
    assert np.abs(calib.pixel_to_bed(q, I["K"], I["dist"], E["homography"]) - P[:, :2]).max() < 2.0


def test_error_cases():
    tr = true_cam("K2")
    tg = targets.load_targets()["boards"]
    none = render.picture(tr, tg, hide=tuple(tg))
    assert not calib.extrinsics(none, "K2", tr["K"], DIST)["ok"]
    good = render.picture(tr, tg)
    q = {c["name"]: c["ok"] for c in calib.image_quality(good)["checks"]}
    assert all(q.values())
    blur = {c["name"]: c["ok"] for c in calib.image_quality(cv2.GaussianBlur(good, (0, 0), 9))["checks"]}
    assert not blur["Schärfe"]
    dark = render.picture(tr, tg, gain=0.1)
    assert not calib.image_quality(dark)["ok"]
    white = good.copy()
    white[:500, :900] = 255
    assert not calib.image_quality(white)["ok"]
    assert not calib.intrinsics([none] * 8)["ok"]


def test_advice_moves_towards_cad():
    for cam in ("K1", "K2"):
        n = cad.nominal(cam)
        assert cad.advice(cam, n["R"], n["C"]) == ["Lage passt zum CAD-Soll"]
        right = np.cross(n["R"][2], [0, 0, 1.0])
        right /= np.linalg.norm(right)
        assert "nach links" in cad.advice(cam, n["R"], n["C"] + 20 * right)[0]
        assert "höher" in cad.advice(cam, n["R"], n["C"] - [0, 0, 20])[0]


def test_boards_true_scale(tmp_path):
    from PIL import Image

    assert len(targets.write(tmp_path)) == 2 * len(targets.BOARDS)
    s = targets.svg("A4")
    assert 'width="297mm"' in s and "h100" in s
    ids = [set(range(v[4], v[4] + v[0] * v[1] // 2)) for v in targets.BOARDS.values()]
    assert sum(map(len, ids)) == len(set().union(*ids)) and max(set().union(*ids)) < 250
    for k in targets.BOARDS:
        im = cv2.copyMakeBorder(targets.image(k, 6), 30, 30, 30, 30, cv2.BORDER_CONSTANT, value=255)
        assert len(calib.detect(im, k)[1]) == (targets.BOARDS[k][0] - 1) * (targets.BOARDS[k][1] - 1)
    assert Image is not None


def test_fragments_and_urls():
    f = store.fragments("K2", {"resolution": "1920x1080", "fps": 15, "focus_absolute": 120})
    assert "focus_automatic_continuous=0,focus_absolute=120" in f["crowsnest.conf"] and "webcam2" in f["moonraker-obico.cfg"]
    with pytest.raises(ValueError):
        store.fragments("K1", {"resolution": "1x1; rm"})
    with pytest.raises(ValueError):
        store.fragments("K1", {"brightness": 9999})
    for bad in ("file:///etc/passwd", "http://8.8.8.8/x", "http://user:pw@127.0.0.1/", "ftp://127.0.0.1/"):
        with pytest.raises(ValueError):
            store.check_url(bad)


def test_service_with_mjpeg_mock(tmp_path):
    from fastapi.testclient import TestClient

    from d5x_camera.service import create_app

    tr = true_cam("K2")
    jpg = lambda im: cv2.imencode(".jpg", im, [1, 95])[1].tobytes()  # noqa: E731
    data = {"K1": [jpg(render.picture(tr, targets.load_targets()["boards"]))], "K2": [b""]}
    srv = mock.serve(0, data)
    base = f"http://127.0.0.1:{srv.server_port}"
    c = TestClient(create_app(tmp_path))
    h = {"X-D5X": "1"}
    assert c.post("/api/K2/source", json={"url": base}).status_code == 403                  # no header: refused
    assert c.post("/api/K2/source", json={"url": "http://8.8.8.8/"}, headers=h).status_code == 422
    assert c.get("/api/K2/image").status_code == 409
    for p in ("/webcam/?action=stream", "/webcam/?action=snapshot"):
        assert c.post("/api/K2/source", json={"url": base + p}, headers=h).json()["ok"]
        assert c.get("/api/K2/image?overlay=0.5").headers["content-type"] == "image/jpeg"
    assert c.post("/api/K2/extrinsics", headers=h).status_code == 409                       # lens first
    for im in render.calibration_set(tr, 10):
        data["K1"][0] = jpg(im)
        assert c.post("/api/K2/shot", headers=h).status_code == 200
    assert c.post("/api/K2/intrinsics", headers=h).json()["ok"]
    data["K1"][0] = jpg(render.picture(tr, targets.load_targets()["boards"]))
    r = c.post("/api/K2/extrinsics", headers=h).json()
    assert r["ok"] and np.linalg.norm(np.array(r["C"]) - tr["C"]) <= 5
    assert {x["name"] for x in c.get("/api/K2/check").json()["view"]} >= {"Druckbereich Ø 420 mm"}
    assert (tmp_path / "d5x_cameras.json").exists()
    assert c.get("/targets/d5x_charuco_A4.pdf").content[:4] == b"%PDF"
    assert c.get("/targets/..%2Fd5x_cameras.json").status_code == 404
    srv.shutdown()
