# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""HTTP transport of I2 (in a thread) and the plugin's service process (real child process)."""
import json
import sys
import threading
import urllib.error
import urllib.request
from pathlib import Path

import pytest

from conftest import box_mesh
from d5x_segment.mesh import mesh_to_i2
from d5x_segment.server import make_server


@pytest.fixture(scope="module")
def server():
    srv = make_server(0, token="secret")
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    yield srv.server_address[1]
    srv.shutdown()
    srv.server_close()


def _call(port, method, path, body=None, token="secret", raw=None):
    data = raw if raw is not None else (None if body is None else json.dumps(body).encode())
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method)
    if token:
        req.add_header("X-D5X-Token", token)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_health_and_auth(server):
    assert _call(server, "GET", "/health")[0] == 200
    code, body = _call(server, "GET", "/health", token=None)
    assert code == 401 and body["error"]["code"] == "unauthorized"
    assert _call(server, "GET", "/health", token="wrong")[0] == 401


def test_backends(server):
    code, body = _call(server, "GET", "/backends")
    assert code == 200 and body["backends"]["cgal_sdf"]["available"] is True
    assert body["quality_levels"] == ["fast", "normal", "high"]


def test_segment_over_http(server):
    req = {"i2_version": "0.1", "mesh": mesh_to_i2(box_mesh((10, 10, 10))), "mode": "auto",
           "backend": "cgal_sdf", "quality": "fast"}
    code, body = _call(server, "POST", "/segment", req)
    assert code == 200 and body["status"] == "ok" and body["face_count"] == 12


def test_bad_json_and_unknown_path(server):
    assert _call(server, "POST", "/segment", raw=b"{nope")[0] == 400
    assert _call(server, "GET", "/nothing")[0] == 404


def test_only_localhost():
    with pytest.raises(ValueError):
        make_server(0, host="0.0.0.0")


def test_service_process_start_segment_stop():
    """What the plugin does: start `python -m d5x_segment serve` as a child, call it, stop it."""
    from d5x_segment import plugin_logic as pl
    root = str(Path(__file__).resolve().parents[1])
    proc = pl.ServiceProcess(sys.executable, [root])
    client = proc.start(timeout=120)
    try:
        assert client.health()["status"] == "ok"
        req = pl.build_request(pl.encode_mesh(box_mesh((5, 5, 5)).vertices, box_mesh((5, 5, 5)).faces),
                               "auto", {**pl.DEFAULT_CONFIG, "quality": "fast", "backend": "cgal_sdf"})
        res = client.segment(req)
        assert res["status"] == "ok"
    finally:
        proc.stop()
    assert proc.proc is None
