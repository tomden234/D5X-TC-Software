# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Procedural test models (own geometry, no third-party files, licence AGPL-3.0 like the code).

* ``cube_cylinder``  20 mm cube with a 4 mm-radius pin on top (one watertight shell): 2 parts.
* ``minifigure``     toy figure ~44 mm: legs, hips, torso, arms, C-shaped hands, neck, head, stud.
* ``mechanical``     flange with four bolt holes, boss with bore and two ribs.
* ``organic``        smooth hand (palm, four bent fingers, thumb, wrist), marching cubes.

Needs ``manifold3d`` (booleans) and, for ``organic``, ``scikit-image`` (marching cubes); both are
development/test dependencies only.
"""
from __future__ import annotations

import math

import numpy as np

from .mesh import Mesh


def _m3d():
    import manifold3d as m3d
    m3d.set_circular_segments(48) if hasattr(m3d, "set_circular_segments") else None
    return m3d


def _to_mesh(man) -> Mesh:
    mm = man.to_mesh()
    v = np.asarray(mm.vert_properties)[:, :3].astype(np.float64)
    f = np.asarray(mm.tri_verts).astype(np.int64)
    return Mesh(v, f)


def _cyl(m3d, r, h, segs=48):
    return m3d.Manifold.cylinder(h, r, r, segs)


def cube_cylinder(separate: bool = False) -> Mesh:
    m3d = _m3d()
    cube = m3d.Manifold.cube([20, 20, 20])
    pin = _cyl(m3d, 4.0, 25.0 if separate else 26.0).translate([10, 10, 20.5 if separate else 19.0])
    if separate:
        a, b = _to_mesh(cube), _to_mesh(pin)
        return Mesh(np.vstack([a.vertices, b.vertices]), np.vstack([a.faces, b.faces + len(a.vertices)]))
    return _to_mesh(cube + pin)


def _rot_to(m3d, man, direction):
    """Rotate a +Z-aligned solid so that +Z points along ``direction`` (degrees for manifold3d)."""
    d = np.asarray(direction, dtype=float)
    d /= np.linalg.norm(d)
    tilt = math.degrees(math.acos(np.clip(d[2], -1, 1)))
    yaw = math.degrees(math.atan2(d[1], d[0]))
    return man.rotate([0, tilt, 0]).rotate([0, 0, yaw])


def minifigure() -> Mesh:
    m3d = _m3d()
    box = m3d.Manifold.cube
    parts = []
    for sx in (-1, 1):  # legs
        parts.append(box([7.6, 7.0, 12.0]).translate([sx * 4.2 - 3.8, -3.5, 0.0]))
    parts.append(box([16.0, 7.0, 3.2]).translate([-8.0, -3.5, 11.8]))            # hips
    torso = m3d.Manifold.batch_hull([box([16.0, 7.6, 0.1]).translate([-8.0, -3.8, 15.0]),
                                     box([11.0, 7.6, 0.1]).translate([-5.5, -3.8, 26.9])])
    parts.append(torso)
    for sx in (-1, 1):  # arms + C-hands
        shoulder = np.array([sx * 6.8, 0.0, 25.0])
        hand_c = np.array([sx * 9.6, -4.0, 16.0])
        d = hand_c - shoulder
        arm = _rot_to(m3d, _cyl(m3d, 2.3, float(np.linalg.norm(d)) - 1.5), d).translate(shoulder.tolist())
        parts.append(arm + m3d.Manifold.sphere(2.3, 32).translate(shoulder.tolist()))
        ring = (_cyl(m3d, 2.4, 2.6) - _cyl(m3d, 1.4, 2.6).translate([0, 0, 0])).translate([0, 0, -1.3])
        ring = ring - box([3.0, 1.6, 4.0]).translate([0.0, -0.8, -2.0])          # open the C
        ring = ring.rotate([90, 0, 0]).rotate([0, 0, 90 if sx > 0 else -90])
        parts.append(ring.translate((hand_c + np.array([0, -0.6, -1.2])).tolist()))
        wrist = _rot_to(m3d, _cyl(m3d, 1.1, 2.2), [0, 0, -1]).translate((hand_c + [0, 0, 1.8]).tolist())
        parts.append(wrist)
    parts.append(_cyl(m3d, 2.6, 1.6).translate([0, 0, 26.9]))                     # neck
    head = _cyl(m3d, 4.8, 7.0).translate([0, 0, 28.4])
    head = head + m3d.Manifold.sphere(4.8, 48).scale([1, 1, 0.35]).translate([0, 0, 35.4])
    head = head + m3d.Manifold.sphere(4.8, 48).scale([1, 1, 0.35]).translate([0, 0, 28.4])
    parts.append(head)
    parts.append(_cyl(m3d, 2.4, 1.8).translate([0, 0, 36.6]))                     # stud
    return _to_mesh(m3d.Manifold.batch_boolean(parts, m3d.OpType.Add))


def mechanical() -> Mesh:
    m3d = _m3d()
    box = m3d.Manifold.cube
    plate = box([60.0, 40.0, 8.0]).translate([-30.0, -20.0, 0.0])
    for sx in (-1, 1):
        for sy in (-1, 1):
            plate = plate - _cyl(m3d, 3.2, 10.0).translate([sx * 23.0, sy * 13.0, -1.0])
    boss = _cyl(m3d, 12.0, 26.0, 64).translate([0, 0, 0])
    ribs = [box([3.0, 34.0, 14.0]).translate([-1.5, -17.0, 8.0])
            .__sub__(box([3.2, 40.0, 30.0]).rotate([45, 0, 0]).translate([-1.6, 0.0, 22.0]))]
    ribs.append(box([46.0, 3.0, 12.0]).translate([-23.0, -1.5, 8.0]))
    body = m3d.Manifold.batch_boolean([plate, boss] + ribs, m3d.OpType.Add)
    body = body - _cyl(m3d, 6.0, 40.0, 64).translate([0, 0, -5.0])
    body = body - _cyl(m3d, 8.0, 3.0, 64).translate([0, 0, 24.0])                 # counterbore
    return _to_mesh(body)


def _capsule_sdf(p, a, b, r):
    pa = p - a
    ba = b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0.0, 1.0)
    return np.linalg.norm(pa - h[..., None] * ba, axis=-1) - r


def _smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
    return b * (1 - h) + a * h - k * h * (1 - h)


def organic(voxel: float = 0.8) -> Mesh:
    from skimage import measure
    lo = np.array([-30.0, -18.0, -12.0])
    hi = np.array([30.0, 18.0, 82.0])
    n = np.ceil((hi - lo) / voxel).astype(int) + 1
    xs = [np.linspace(lo[i], lo[i] + (n[i] - 1) * voxel, n[i]) for i in range(3)]
    P = np.stack(np.meshgrid(*xs, indexing="ij"), axis=-1)
    # palm: scaled sphere
    q = P / np.array([14.0, 6.0, 15.0])
    d = (np.linalg.norm(q, axis=-1) - 1.0) * 6.0
    d = _smin(d, _capsule_sdf(P, np.array([0.0, 0.0, -10.0]), np.array([0.0, 0.0, -2.0]), 7.0), 4.0)  # wrist
    fingers = [(-9.0, 34.0, 2.5), (-3.0, 40.0, 2.7), (3.0, 38.0, 2.7), (9.0, 31.0, 2.4)]
    for x, length, r in fingers:
        a = np.array([x, 0.0, 12.0])
        b = np.array([x * 1.15, -3.0, 12.0 + length * 0.55])
        c = np.array([x * 1.25, -9.0, 12.0 + length * 0.9])
        f = np.minimum(_capsule_sdf(P, a, b, r), _capsule_sdf(P, b, c, r * 0.9))
        d = _smin(d, f, 2.0)
    t0, t1, t2 = np.array([-12.0, 0.0, 2.0]), np.array([-21.0, -4.0, 12.0]), np.array([-24.0, -9.0, 20.0])
    d = _smin(d, np.minimum(_capsule_sdf(P, t0, t1, 3.2), _capsule_sdf(P, t1, t2, 2.9)), 3.0)
    verts, faces, _, _ = measure.marching_cubes(d, level=0.0, spacing=(voxel, voxel, voxel))
    verts = verts + lo
    # marching_cubes orients faces by gradient (outward normal for SDF > 0 outside)
    mesh = Mesh(verts, faces[:, ::-1].copy())
    # make sure normals point outward (positive volume)
    vol = np.einsum("ij,ij->i", mesh.triangles[:, 0], np.cross(mesh.triangles[:, 1], mesh.triangles[:, 2])).sum()
    if vol < 0:
        mesh = Mesh(verts, faces.copy())
    return mesh


MODELS = {"cube_cylinder": cube_cylinder, "minifigure": minifigure, "mechanical": mechanical,
          "organic": organic}


def load(name: str) -> Mesh:
    return MODELS[name]()


def export_stl(mesh: Mesh, path) -> None:
    import trimesh
    trimesh.Trimesh(mesh.vertices, mesh.faces, process=False).export(path)
