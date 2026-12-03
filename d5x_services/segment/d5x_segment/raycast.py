# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Ray casting against a triangle mesh (first hit), used by the SDF backend and the renderer.

Uses Embree through trimesh/embreex when available (fast, multithreaded). Without Embree a
pure-numpy BVH-free fallback is used, which is only practical for small meshes (tests).
"""
from __future__ import annotations

import numpy as np

from .mesh import Mesh

try:  # pragma: no cover - availability depends on the installation
    import trimesh
    from trimesh.ray import ray_pyembree  # noqa: F401  (import fails without embreex)
    _HAVE_EMBREE = True
except Exception:  # pragma: no cover
    _HAVE_EMBREE = False


def have_embree() -> bool:
    return _HAVE_EMBREE


class RayCaster:
    """First-hit ray queries. Returns (face index or -1, distance along the unit direction)."""

    def __init__(self, mesh: Mesh, use_embree: bool | None = None):
        self.mesh = mesh
        self.use_embree = _HAVE_EMBREE if use_embree is None else (use_embree and _HAVE_EMBREE)
        if self.use_embree:
            tm = trimesh.Trimesh(mesh.vertices, mesh.faces, process=False, validate=False)
            from trimesh.ray.ray_pyembree import RayMeshIntersector
            self._intersector = RayMeshIntersector(tm, scale_to_box=False)
        else:
            self._tri = mesh.triangles

    @property
    def engine(self) -> str:
        return "embree" if self.use_embree else "numpy"

    def first_hit(self, origins: np.ndarray, directions: np.ndarray,
                  chunk: int = 1 << 20) -> tuple[np.ndarray, np.ndarray]:
        origins = np.asarray(origins, dtype=np.float64)
        directions = np.asarray(directions, dtype=np.float64)
        directions = directions / np.maximum(np.linalg.norm(directions, axis=1, keepdims=True), 1e-300)
        n = len(origins)
        face = np.full(n, -1, dtype=np.int64)
        dist = np.full(n, np.inf)
        for s in range(0, n, chunk):
            e = min(n, s + chunk)
            f, d = (self._embree if self.use_embree else self._numpy)(origins[s:e], directions[s:e])
            face[s:e] = f
            dist[s:e] = d
        return face, dist

    # ------------------------------------------------------------------ engines
    def _embree(self, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        tri, ray, loc = self._intersector.intersects_id(
            o, d, multiple_hits=False, return_locations=True)
        face = np.full(len(o), -1, dtype=np.int64)
        dist = np.full(len(o), np.inf)
        face[ray] = tri
        dist[ray] = np.einsum("ij,ij->i", loc - o[ray], d[ray])
        return face, dist

    def _numpy(self, o: np.ndarray, d: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Moeller-Trumbore against all triangles, blocked to bound memory. O(rays * faces)."""
        tri = self._tri
        v0 = tri[:, 0]
        e1 = tri[:, 1] - v0
        e2 = tri[:, 2] - v0
        face = np.full(len(o), -1, dtype=np.int64)
        dist = np.full(len(o), np.inf)
        block = max(1, int(4_000_000 // max(len(tri), 1)))
        for s in range(0, len(o), block):
            oo = o[s:s + block, None, :]
            dd = d[s:s + block, None, :]
            p = np.cross(dd, e2[None])
            det = np.einsum("rfk,fk->rf", p, e1)
            ok = np.abs(det) > 1e-14
            inv = np.where(ok, 1.0 / np.where(ok, det, 1.0), 0.0)
            tvec = oo - v0[None]
            u = np.einsum("rfk,rfk->rf", tvec, p) * inv
            q = np.cross(tvec, e1[None])
            v = np.einsum("rfk,rfk->rf", dd, q) * inv
            t = np.einsum("fk,rfk->rf", e2, q) * inv
            hit = ok & (u >= 0) & (v >= 0) & (u + v <= 1) & (t > 1e-12)
            t = np.where(hit, t, np.inf)
            best = np.argmin(t, axis=1)
            bt = t[np.arange(len(best)), best]
            has = np.isfinite(bt)
            face[s:s + block][has] = best[has]
            dist[s:s + block][has] = bt[has]
        return face, dist
