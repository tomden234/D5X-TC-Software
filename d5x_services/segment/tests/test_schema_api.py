# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""I2 schema validation and error handling of the in-process API."""
import json

import numpy as np
import pytest

from conftest import box_mesh
from d5x_segment import api, segment
from d5x_segment.mesh import mesh_to_i2
from d5x_segment.schema import i2_schema, validation_errors

jsonschema = pytest.importorskip("jsonschema")


def test_schema_is_valid_draft_2020_12():
    schema = i2_schema()
    jsonschema.Draft202012Validator.check_schema(schema)
    assert set(schema["$defs"]) >= {"request", "response", "segment", "mesh", "click", "prepareResponse"}


def _req(**kw):
    r = {"i2_version": "0.1", "mesh": mesh_to_i2(box_mesh((10, 10, 10))), "mode": "auto",
         "backend": "cgal_sdf", "quality": "fast"}
    r.update(kw)
    return r


def test_valid_requests_pass_schema():
    assert validation_errors(_req(), "request") == []
    assert validation_errors(_req(mode="click", clicks=[{"face": 3, "point": [1, 2, 3], "positive": False}]),
                             "request") == []
    plain = _req(mesh={"vertices": [[0, 0, 0], [1, 0, 0], [0, 1, 0]], "faces": [[0, 1, 2]]})
    assert validation_errors(plain, "request") == []


@pytest.mark.parametrize("bad, field", [
    ({"mode": "paint"}, "mode"),
    ({"quality": "ultra"}, "quality"),
    ({"mode": "click"}, "clicks"),
    ({"i2_version": "9"}, "i2_version"),
    ({"extra": 1}, "extra"),
    ({"max_parts": 0}, "max_parts"),
])
def test_invalid_requests_fail_schema_and_api(bad, field):
    req = _req(**bad)
    assert validation_errors(req, "request")
    res = segment(req)
    assert res["status"] == "error" and res["error"]["code"] == "invalid_request"
    assert validation_errors(res, "response") == []


def test_ok_response_matches_schema_both_label_formats():
    for fmt in ("list", "binary"):
        res = segment(_req(labels_format=fmt), strict_schema=True)
        assert res["status"] == "ok", res.get("error")
        assert validation_errors(res, "response") == []
        json.dumps(res)                                   # JSON serialisable


def test_invalid_mesh_and_click_range():
    res = segment(_req(mesh={"vertices": [[0, 0, 0]], "faces": [[0, 1, 2]]}))
    assert res["error"]["code"] == "invalid_mesh"
    res = segment(_req(mode="click", clicks=[{"face": 999}]))
    assert res["error"]["code"] == "invalid_request"
    res = segment("not a dict")                           # never raises
    assert res["status"] == "error"


def test_request_id_is_echoed():
    res = segment(_req(request_id="abc-1"))
    assert res["request_id"] == "abc-1"


def test_quality_resolution_rules():
    from d5x_segment.quality import resolve
    no_gs = {"geosam2": {"available": False}}
    gs_cpu = {"geosam2": {"available": True, "devices": ["cpu"]}}
    gs_cuda = {"geosam2": {"available": True, "devices": ["cpu", "cuda"]}}
    assert resolve("fast", "auto", "click", gs_cuda)[0] == "cgal_sdf"
    assert resolve("normal", "auto", "auto", gs_cpu)[0] == "cgal_sdf"      # CPU: auto mode too slow
    assert resolve("normal", "auto", "click", gs_cpu)[0] == "geosam2"
    assert resolve("normal", "auto", "auto", gs_cuda)[0] == "geosam2"
    assert resolve("high", "auto", "auto", gs_cpu)[0] == "geosam2"
    name, _, warns = resolve("high", "auto", "click", no_gs)
    assert name == "cgal_sdf" and warns
    name, _, warns = resolve("normal", "geosam2", "click", no_gs)
    assert name == "cgal_sdf" and warns


def test_prepare_with_sdf_backend_is_noop():
    res = api.prepare(_req())
    assert res["status"] == "ok" and res["backend"] == "cgal_sdf"
    assert validation_errors(res, "prepareResponse") == []


def test_health():
    h = api.health()
    assert h["status"] == "ok" and h["i2_version"] == "0.1"
