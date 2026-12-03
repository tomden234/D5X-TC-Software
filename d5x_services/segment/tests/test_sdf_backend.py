# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Required by the AP5 prompt: cube + cylinder -> 2 segments (CPU fallback cgal_sdf)."""
import numpy as np
import pytest

from conftest import need
from d5x_segment import segment
from d5x_segment.mesh import mesh_to_i2


def _req(mesh, mode="auto", **kw):
    r = {"i2_version": "0.1", "mesh": mesh_to_i2(mesh), "mode": mode, "quality": "fast",
         "backend": "cgal_sdf", "labels_format": "list"}
    r.update(kw)
    return r


@pytest.fixture(scope="module")
def cube_pin():
    need("manifold3d")
    from d5x_segment import testmodels
    return testmodels.cube_cylinder()


def test_cube_cylinder_gives_two_segments(cube_pin):
    res = segment(_req(cube_pin), strict_schema=True)
    assert res["status"] == "ok", res.get("error")
    assert res["backend"] == "cgal_sdf" and res["device"] == "cpu"
    assert len(res["segments"]) == 2
    labels = np.asarray(res["labels"])
    c = cube_pin.face_centroids
    pin = (np.hypot(c[:, 0] - 10, c[:, 1] - 10) < 4.2) & (c[:, 2] > 20.0)
    cube = c[:, 2] < 19.9
    # each geometric part is (almost) entirely one label and the labels differ
    lp = np.bincount(labels[pin]).argmax()
    lc = np.bincount(labels[cube]).argmax()
    assert lp != lc
    assert (labels[pin] == lp).mean() > 0.95 and (labels[cube] == lc).mean() > 0.95
    names = {s["name"] for s in res["segments"]}
    assert "Quader" in names and ({"Stift", "Zylinder"} & names)


def test_separate_shells_are_separate_parts():
    need("manifold3d")
    from d5x_segment import testmodels
    m = testmodels.cube_cylinder(separate=True)
    res = segment(_req(m))
    assert res["status"] == "ok" and len(res["segments"]) == 2


def test_click_returns_part_under_click(cube_pin):
    c = cube_pin.face_centroids
    face = int(np.argmax(c[:, 2]))                      # top of the pin
    res = segment(_req(cube_pin, "click", clicks=[{"face": face}]), strict_schema=True)
    assert res["status"] == "ok"
    sel = res["selected_segment"]
    labels = np.asarray(res["labels"])
    assert sel is not None and labels[face] == sel
    seg = next(s for s in res["segments"] if s["id"] == sel)
    assert seg["clicked"] is True
    assert seg["bbox_min"][2] > 19.0                     # the pin, not the cube


def test_two_positive_clicks_on_different_parts_merge(cube_pin):
    c = cube_pin.face_centroids
    res = segment(_req(cube_pin, "click", clicks=[{"face": int(np.argmax(c[:, 2]))},
                                                  {"face": int(np.argmin(c[:, 2]))}]))
    labels = np.asarray(res["labels"])
    assert res["status"] == "ok"
    assert (labels == res["selected_segment"]).all()


def test_results_are_deterministic(cube_pin):
    a = segment(_req(cube_pin, quality="normal"))
    b = segment(_req(cube_pin, quality="normal"))
    assert a["labels"] == b["labels"]
