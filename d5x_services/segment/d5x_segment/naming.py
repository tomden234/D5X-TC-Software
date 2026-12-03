# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Names for detected parts (decision G3: named when recognised, otherwise numbered).

None of the licence-compatible models gives semantic names ("hand", "wheel"). The service
therefore names parts by simple geometric primitives it can recognise reliably (plate, cylinder,
sphere, box, rod) and numbers everything else ("Teil 3"). Names are German because they are
shown to the user; the slicer lets the user rename every part.
"""
from __future__ import annotations

import numpy as np

from .mesh import Mesh

GENERIC = "Teil"


def _area_weighted_normal_stats(n: np.ndarray, a: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    w = a / max(a.sum(), 1e-300)
    cov = (n * w[:, None]).T @ n
    vals, vecs = np.linalg.eigh(cov)  # ascending
    return vals, vecs


def classify_part(mesh: Mesh, faces: np.ndarray) -> str | None:
    """Return a primitive name for the faces of one part or None if nothing fits."""
    if len(faces) < 2:
        return None
    n = mesh.face_normals[faces]
    a = mesh.face_areas[faces]
    c = mesh.face_centroids[faces]
    total = a.sum()
    if total <= 0:
        return None
    w = a / total
    vals, vecs = _area_weighted_normal_stats(n, a)
    extent = None
    pts = mesh.triangles[faces].reshape(-1, 3)
    centered = pts - pts.mean(axis=0)
    _, sv, _ = np.linalg.svd(centered, full_matrices=False)
    extent = np.sort(sv)[::-1]

    # plate / single face: all normals (anti)parallel
    if vals[2] > 0.985 and vals[1] < 0.01:
        return "Fläche"
    # sphere: normals point away from a common centre at roughly constant distance
    center, *_ = np.linalg.lstsq(np.c_[2 * c, np.ones(len(c))], (c ** 2).sum(axis=1), rcond=None)
    ctr = center[:3]
    r = np.linalg.norm(c - ctr, axis=1)
    radial = (c - ctr) / np.maximum(r[:, None], 1e-12)
    if (np.average(np.abs(np.einsum("ij,ij->i", radial, n)), weights=w) > 0.97
            and np.sqrt(np.average((r - np.average(r, weights=w)) ** 2, weights=w)) < 0.05 * np.average(r, weights=w)
            and vals[0] > 0.15):
        return "Kugel"
    # box: normals cluster on three orthogonal axes (+-); checked before the cylinder because a
    # coarse square prism would otherwise pass the cylinder test
    order = np.argsort(a)[::-1]
    d1 = n[order[0]]
    ortho = order[np.abs(n[order] @ d1) < 0.05]
    d2 = n[ortho[0]] if len(ortho) else np.cross(d1, [1.0, 0.0, 0.0] if abs(d1[0]) < 0.9 else [0.0, 1.0, 0.0])
    d2 = d2 - (d2 @ d1) * d1
    d2 /= max(np.linalg.norm(d2), 1e-12)
    dirs = np.stack([d1, d2, np.cross(d1, d2)])
    proj = np.abs(n @ dirs.T)  # (F, 3)
    if np.average(proj.max(axis=1), weights=w) > 0.995:
        if extent is not None and extent[2] < 0.15 * extent[0]:
            return "Platte"
        return "Quader"
    # cylinder: the side normals are perpendicular to one axis (smallest eigenvalue ~ 0 for the
    # mantle), spread around it in many directions; caps allowed while the mantle dominates
    axis = vecs[:, 0]
    along = np.abs(n @ axis)
    mantle = along < 0.15
    caps = along > 0.97
    if w[mantle].sum() > 0.55 and w[mantle | caps].sum() > 0.97:
        t1 = np.cross(axis, [1.0, 0.0, 0.0] if abs(axis[0]) < 0.9 else [0.0, 1.0, 0.0])
        t1 /= np.linalg.norm(t1)
        t2 = np.cross(axis, t1)
        ang = np.arctan2(n[mantle] @ t2, n[mantle] @ t1)
        sectors = len(np.unique(np.floor((ang + np.pi) / (2 * np.pi) * 16).astype(int)))
        mc = c[mantle] - c[mantle].mean(axis=0)
        radial_vec = mc - np.outer(mc @ axis, axis)
        rr = np.linalg.norm(radial_vec, axis=1)
        wm = w[mantle] / w[mantle].sum()
        r_mean = np.average(rr, weights=wm)
        if (sectors >= 8 and r_mean > 0
                and np.sqrt(np.average((rr - r_mean) ** 2, weights=wm)) < 0.08 * r_mean):
            length = np.ptp(pts @ axis)
            return "Stift" if length > 6 * r_mean else "Zylinder"
    if extent is not None and extent[0] > 4.0 * max(extent[1], 1e-12):
        return "Stab"
    return None


def name_parts(mesh: Mesh, labels: np.ndarray, ids: list[int]) -> list[tuple[str, str]]:
    """(name, source) per id in ``ids``: source is ``geometry`` or ``numbered``."""
    kinds = [classify_part(mesh, np.flatnonzero(labels == i)) for i in ids]
    counters: dict[str, int] = {}
    totals: dict[str, int] = {}
    for k in kinds:
        if k:
            totals[k] = totals.get(k, 0) + 1
    out = []
    for i, k in zip(ids, kinds):
        if k:
            counters[k] = counters.get(k, 0) + 1
            name = k if totals[k] == 1 else f"{k} {counters[k]}"
            out.append((name, "geometry"))
        else:
            out.append((f"{GENERIC} {i}", "numbered"))
    return out
