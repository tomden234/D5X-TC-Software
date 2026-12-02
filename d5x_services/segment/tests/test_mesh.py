# D5X: tests of the segmentation service (AP5).
# SPDX-License-Identifier: AGPL-3.0-or-later
import numpy as np
import pytest

from conftest import box_mesh
from d5x_segment.mesh import (Mesh, MeshError, decode_array, encode_array, label_components,
                              merge_small_regions, mesh_from_i2, mesh_to_i2, relabel_consecutive)


def test_binary_array_roundtrip():
    a = np.arange(12, dtype=np.int32).reshape(4, 3)
    enc = encode_array(a, "int32")
    assert enc["shape"] == [4, 3]
    back = decode_array(enc, cols=3, kind="i", name="x")
    assert back.dtype == np.int64 and np.array_equal(back, a)


def test_decode_rejects_bad_input():
    with pytest.raises(MeshError):
        decode_array([[0.0, 1.0]], cols=3, kind="f", name="v")
    with pytest.raises(MeshError):
        decode_array({"dtype": "float32", "shape": [2, 3], "data_b64": "AAAA"}, cols=3, kind="f", name="v")
    with pytest.raises(MeshError):
        decode_array([[0.0, float("nan"), 1.0]], cols=3, kind="f", name="v")
    with pytest.raises(MeshError):
        Mesh(np.zeros((3, 3)), np.array([[0, 1, 5]]))


def test_mesh_i2_roundtrip(cube):
    m2 = mesh_from_i2(mesh_to_i2(cube, binary=True))
    assert np.allclose(m2.vertices, cube.vertices) and np.array_equal(m2.faces, cube.faces)
    m3 = mesh_from_i2(mesh_to_i2(cube, binary=False))
    assert np.array_equal(m3.faces, cube.faces)


def test_cube_geometry_and_adjacency(cube):
    assert cube.face_count == 12
    assert np.isclose(cube.face_areas.sum(), 600.0)
    pairs, _, lengths = cube.adjacency
    assert len(pairs) == 18                      # 18 edges in a closed triangulated cube
    assert np.all(lengths > 0)
    assert len(np.unique(cube.shells())) == 1
    angle, concave = cube.dihedral()
    assert not concave.any()                      # a cube has only convex or flat edges
    assert np.isclose(angle.max(), np.pi / 2)


def test_welding_of_triangle_soup(cube):
    soup = Mesh(cube.triangles.reshape(-1, 3), np.arange(36).reshape(12, 3))
    assert len(soup.adjacency[0]) == 18
    assert len(np.unique(soup.shells())) == 1


def test_two_shells():
    a = box_mesh((1, 1, 1))
    b = box_mesh((1, 1, 1), offset=(3, 0, 0))
    m = Mesh(np.vstack([a.vertices, b.vertices]), np.vstack([a.faces, b.faces + 8]))
    assert len(np.unique(m.shells())) == 2


def test_label_helpers(cube):
    labels = np.array([5] * 6 + [7] * 6)
    comp = label_components(cube, labels)
    assert len(np.unique(comp)) >= 2
    assert relabel_consecutive(np.array([0, 9, 9, 4, 0, 4])).tolist() == [0, 1, 1, 2, 0, 2]


def test_merge_small_regions(cube):
    labels = np.ones(12, dtype=int)
    labels[0] = 2                                  # one tiny triangle region
    merged = merge_small_regions(cube, labels, min_area=60.0)
    assert len(np.unique(merged)) == 1
    # max_regions forces merging even without small regions
    labels = np.repeat(np.arange(6), 2)            # six sides
    merged = merge_small_regions(cube, labels, min_area=0.0, max_regions=3)
    assert len(np.unique(merged)) <= 3
