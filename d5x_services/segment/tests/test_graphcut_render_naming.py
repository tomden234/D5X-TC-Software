# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
import math

import numpy as np
import pytest

from conftest import box_mesh, need
from d5x_segment import graphcut
from d5x_segment.mesh import Mesh
from d5x_segment.naming import classify_part, name_parts


# ---------------------------------------------------------------- graph cut
def test_alpha_expansion_smooths_noise_on_a_chain():
    n = 30
    truth = np.array([0] * 15 + [1] * 15)
    rng = np.random.default_rng(1)
    cost = np.zeros((n, 2))
    cost[np.arange(n), 1 - truth] = 1.0
    flip = rng.choice(n, 4, replace=False)               # noisy unary terms
    cost[flip] = cost[flip][:, ::-1]
    pairs = np.stack([np.arange(n - 1), np.arange(1, n)], axis=1)
    w = np.full(n - 1, 1.5)
    noisy = np.argmin(cost, axis=1)
    out = graphcut.alpha_expansion(cost, pairs, w)
    assert graphcut.energy(cost, pairs, w, out) <= graphcut.energy(cost, pairs, w, noisy)
    assert (out == truth).mean() >= 0.9


def test_alpha_expansion_three_labels_and_trivial_cases():
    cost = np.array([[0, 5, 5], [5, 0, 5], [5, 5, 0], [5, 5, 0.]])
    pairs = np.array([[0, 1], [1, 2], [2, 3]])
    out = graphcut.alpha_expansion(cost, pairs, np.zeros(3))
    assert out.tolist() == [0, 1, 2, 2]
    one = graphcut.alpha_expansion(np.zeros((4, 1)), pairs, np.ones(3))
    assert one.tolist() == [0, 0, 0, 0]


# ---------------------------------------------------------------- renderer
def test_render_views_small_cube():
    need("embreex")
    from d5x_segment.render import AZIMUTHS, render_views
    m = box_mesh((10, 10, 10))
    v = render_views(m, resolution=96)
    assert v.face_id.shape == (12, 96, 96) and len(AZIMUTHS) == 12
    assert v.alpha.mean() > 0.05
    assert v.face_id.max() < m.face_count and v.face_id[v.alpha].min() >= 0
    assert np.all(np.isfinite(v.depth[v.alpha])) and np.all(v.depth[v.alpha] > 0)
    assert np.all(np.abs(v.pos) <= 1.0 + 1e-6)
    assert np.all(v.normal_rgb[~v.alpha] == 255)          # white background like Blender + compositing
    # every hit pixel re-projects onto itself
    vi = 3
    ys, xs = np.nonzero(v.alpha[vi])
    for y, x in list(zip(ys, xs))[:: max(1, len(ys) // 20)]:
        u, w, z = v.project(v.pos[vi, y, x].astype(float), vi)
        assert abs(u - (x + 0.5)) < 0.6 and abs(w - (y + 0.5)) < 0.6
        assert abs(z - v.depth[vi, y, x]) < 1e-3


def test_camera_poses_look_at_origin():
    from d5x_segment.render import camera_poses
    p = camera_poses(np.array([1.0, 1.0, 1.0]))
    for c2w in p:
        fwd = -c2w[:3, 2]
        eye = c2w[:3, 3]
        assert np.allclose(np.cross(fwd, -eye / np.linalg.norm(eye)), 0, atol=1e-9)
        assert abs(np.linalg.det(c2w[:3, :3]) - 1) < 1e-9
    assert np.isclose(np.linalg.norm(p[0][:3, 3]), 50 / 36 * math.sqrt(3))


# ---------------------------------------------------------------- naming (G3)
def _cylinder(r=5.0, h=20.0, n=48):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    ring = np.stack([r * np.cos(a), r * np.sin(a)], axis=1)
    v = np.vstack([np.c_[ring, np.zeros(n)], np.c_[ring, np.full(n, h)], [[0, 0, 0], [0, 0, h]]])
    f = []
    for i in range(n):
        j = (i + 1) % n
        f += [[i, j, n + j], [i, n + j, n + i], [2 * n, j, i], [2 * n + 1, n + i, n + j]]
    return Mesh(v, np.array(f))


def test_classify_primitives():
    cyl = _cylinder()
    assert classify_part(cyl, np.arange(cyl.face_count)) == "Zylinder"
    pin = _cylinder(r=1.0, h=20.0)
    assert classify_part(pin, np.arange(pin.face_count)) == "Stift"
    cube = box_mesh((10, 10, 10))
    assert classify_part(cube, np.arange(12)) == "Quader"
    plate = box_mesh((40, 30, 2))
    assert classify_part(plate, np.arange(12)) == "Platte"
    assert classify_part(cube, np.array([0, 1])) == "Fläche"


def test_classify_sphere():
    trimesh = need("trimesh")
    s = trimesh.creation.icosphere(subdivisions=3, radius=7.0)
    m = Mesh(s.vertices, s.faces)
    assert classify_part(m, np.arange(m.face_count)) == "Kugel"


def test_name_parts_numbers_duplicates_and_unknowns():
    a = box_mesh((10, 10, 10))
    b = box_mesh((10, 10, 10), offset=(20, 0, 0))
    m = Mesh(np.vstack([a.vertices, b.vertices]), np.vstack([a.faces, b.faces + 8]))
    labels = np.array([1] * 12 + [2] * 12)
    assert name_parts(m, labels, [1, 2]) == [("Quader 1", "geometry"), ("Quader 2", "geometry")]
    labels[0] = 3                                        # a single triangle cannot be classified
    names = dict(zip([1, 2, 3], name_parts(m, labels, [1, 2, 3])))
    assert names[3] == ("Teil 3", "numbered")
    assert names[2][1] == "geometry"
