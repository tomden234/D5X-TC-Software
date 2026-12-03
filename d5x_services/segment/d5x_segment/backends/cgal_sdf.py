# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""CPU fallback backend ``cgal_sdf``: part segmentation by the Shape Diameter Function.

Method of CGAL "Triangulated Surface Mesh Segmentation" (Shapira, Shamir, Cohen-Or 2008;
CGAL: Yaz, Loriot) re-implemented in numpy/scipy so that the service runs without a C++ build:

1. SDF per face: cone of rays (opening 120 deg) opposite to the face normal, first hits on the
   inside of the surface, outlier rejection around the median, weighted mean.
2. Bilateral smoothing over the face neighbourhood, normalisation to [0, 1].
3. Soft clustering: 1D Gaussian mixture (k clusters) on log-normalised SDF values.
4. Hard clustering: alpha-expansion graph cut, smoothness weighted by the dihedral angle
   (concave creases are cheap to cut, convex ones expensive: "minima rule").
5. Segments = connected components; tiny regions are merged into their neighbours.

It needs no model weights, no GPU and gives thickness-based parts (arms, legs, handles, pins).
Inside OrcaSlicer the same algorithm is available as C++ in CGAL (already an Orca dependency);
see ERGEBNIS.md, open question AP5-F2.
"""
from __future__ import annotations

import math
import time

import numpy as np

from ..mesh import Mesh, label_components, merge_small_regions, relabel_consecutive
from ..raycast import RayCaster, have_embree
from .. import graphcut
from .base import Backend, BackendResult, SegmentationError

NAME = "cgal_sdf"
VERSION = "0.1.0 (python port of the CGAL SDF method)"


def _cone_directions(count: int, half_angle: float) -> np.ndarray:
    """Deterministic, evenly spread unit directions inside a cone around +Z (Fibonacci spiral)."""
    if count <= 1:
        return np.array([[0.0, 0.0, 1.0]])
    i = np.arange(count)
    golden = math.pi * (3.0 - math.sqrt(5.0))
    # area-uniform in the spherical cap: cos(theta) uniform in [cos(half), 1]
    cos_t = 1.0 - (i / (count - 1)) * (1.0 - math.cos(half_angle))
    sin_t = np.sqrt(np.maximum(0.0, 1.0 - cos_t ** 2))
    phi = i * golden
    return np.stack([sin_t * np.cos(phi), sin_t * np.sin(phi), cos_t], axis=1)


def _frames(normals: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Two tangent vectors per normal (orthonormal frame)."""
    helper = np.where(np.abs(normals[:, [0]]) < 0.9, [[1.0, 0.0, 0.0]], [[0.0, 1.0, 0.0]])
    t1 = np.cross(normals, helper)
    t1 /= np.maximum(np.linalg.norm(t1, axis=1, keepdims=True), 1e-300)
    t2 = np.cross(normals, t1)
    return t1, t2


def _sample_points(mesh: Mesh, target: int) -> tuple[np.ndarray, np.ndarray]:
    """Area-proportional sample points (at least one per face, at most 16): (points, face index).

    Large flat triangles (typical for CAD exports) get several samples; their SDF is the median
    of the samples, which removes the bias of a single centroid near an edge."""
    areas = mesh.face_areas
    per = np.clip(np.rint(areas / max(areas.sum() / target, 1e-300)), 1, 16).astype(np.int64)
    face = np.repeat(np.arange(mesh.face_count), per)
    rng = np.random.default_rng(12345)
    u = rng.random(len(face))
    v = rng.random(len(face))
    flip = u + v > 1.0
    u[flip], v[flip] = 1.0 - u[flip], 1.0 - v[flip]
    first = np.r_[0, np.cumsum(per)[:-1]]
    u[first], v[first] = 1.0 / 3.0, 1.0 / 3.0          # the first sample is always the centroid
    tri = mesh.triangles[face]
    pts = tri[:, 0] + u[:, None] * (tri[:, 1] - tri[:, 0]) + v[:, None] * (tri[:, 2] - tri[:, 0])
    return pts, face


def compute_sdf(mesh: Mesh, rays: int = 25, cone_angle: float = 2.0 * math.pi / 3.0,
                caster: RayCaster | None = None, samples: int = 20000) -> np.ndarray:
    """Raw SDF value per face in mm (NaN where no ray found the opposite wall)."""
    caster = caster or RayCaster(mesh)
    n = mesh.face_normals
    pts, pface = _sample_points(mesh, max(samples, mesh.face_count))
    s = len(pts)
    local = _cone_directions(rays, cone_angle / 2.0)               # (R, 3) around +Z
    axis = -n[pface]                                              # into the solid
    t1, t2 = _frames(axis)
    dirs = (local[None, :, 0:1] * t1[:, None, :] + local[None, :, 1:2] * t2[:, None, :]
            + local[None, :, 2:3] * axis[:, None, :])             # (S, R, 3)
    eps = 1e-5 * mesh.scale
    origins = np.repeat(pts + axis * eps, rays, axis=0)
    face, dist = caster.first_hit(origins, dirs.reshape(-1, 3))
    face = face.reshape(s, rays)
    dist = dist.reshape(s, rays) + eps
    # accept only hits on the inner side of a wall (hit normal along the ray)
    valid = face >= 0
    hit_n = n[np.where(valid, face, 0)]
    facing = np.einsum("mrk,mrk->mr", hit_n, dirs) > 0.0
    valid &= facing & np.isfinite(dist)
    # weights: rays closer to the cone axis count more (cos of the angle to the axis)
    w = np.broadcast_to(local[:, 2][None, :], (s, rays)).copy()
    d = np.where(valid, dist, np.nan)
    with np.errstate(all="ignore"), __import__("warnings").catch_warnings():
        __import__("warnings").simplefilter("ignore", RuntimeWarning)
        med = np.nanmedian(d, axis=1, keepdims=True)
        std = np.nanstd(d, axis=1, keepdims=True)
        inlier = valid & (np.abs(d - med) <= 1.5 * np.maximum(std, 1e-12) + 1e-12)
        ww = np.where(inlier, w, 0.0)
        sample_sdf = (np.where(inlier, d, 0.0) * ww).sum(axis=1) / ww.sum(axis=1)
    sample_sdf[~np.isfinite(sample_sdf)] = np.nan
    # per face: median of its samples (NaN-aware)
    order = np.lexsort((sample_sdf, pface))      # NaN sorts last inside each face
    pf, sv = pface[order], sample_sdf[order]
    valid_s = np.isfinite(sv)
    cnt = np.bincount(pf[valid_s], minlength=mesh.face_count)
    start = np.r_[0, np.cumsum(np.bincount(pf, minlength=mesh.face_count))[:-1]]
    sdf = np.full(mesh.face_count, np.nan)
    has = cnt > 0
    lo_i = start[has] + (cnt[has] - 1) // 2
    hi_i = start[has] + cnt[has] // 2
    sdf[has] = 0.5 * (sv[lo_i] + sv[hi_i])
    return sdf


def smooth_sdf(mesh: Mesh, sdf: np.ndarray, iterations: int = 3) -> np.ndarray:
    """Fill missing values from neighbours, then bilateral smoothing over face adjacency."""
    pairs = mesh.adjacency[0]
    m = mesh.face_count
    vals = sdf.copy()
    # fill NaN by neighbour diffusion (max 50 sweeps), then by the global median
    for _ in range(50):
        miss = ~np.isfinite(vals)
        if not miss.any():
            break
        acc = np.zeros(m)
        cnt = np.zeros(m)
        for a, b in ((0, 1), (1, 0)):
            src = vals[pairs[:, a]]
            ok = np.isfinite(src)
            np.add.at(acc, pairs[ok, b], src[ok])
            np.add.at(cnt, pairs[ok, b], 1)
        fill = miss & (cnt > 0)
        if not fill.any():
            break
        vals[fill] = acc[fill] / cnt[fill]
    finite = np.isfinite(vals)
    vals[~finite] = np.nanmedian(vals[finite]) if finite.any() else 1.0
    centroids = mesh.face_centroids
    sigma_s = np.median(np.linalg.norm(centroids[pairs[:, 0]] - centroids[pairs[:, 1]], axis=1)) * 2 + 1e-12
    for _ in range(iterations):
        sigma_r = max(np.std(vals) * 0.5, 1e-9)
        acc = vals.copy()
        wsum = np.ones(m)
        dd = np.linalg.norm(centroids[pairs[:, 0]] - centroids[pairs[:, 1]], axis=1)
        for a, b in ((0, 1), (1, 0)):
            dv = vals[pairs[:, a]] - vals[pairs[:, b]]
            w = np.exp(-(dd ** 2) / (2 * sigma_s ** 2) - (dv ** 2) / (2 * sigma_r ** 2))
            np.add.at(acc, pairs[:, b], w * vals[pairs[:, a]])
            np.add.at(wsum, pairs[:, b], w)
        vals = acc / wsum
    return vals


_VAR_FLOOR = 2.5e-4   # (0.016)^2 on the log-normalised scale: thinner differences are not parts


def _fit_gmm(x: np.ndarray, k: int, weights: np.ndarray, iterations: int = 80) -> tuple[np.ndarray, float]:
    """Weighted 1D Gaussian mixture, init by weighted quantiles. Returns (responsibilities, log-lik)."""
    q = (np.arange(k) + 0.5) / k
    order = np.argsort(x)
    cw = np.cumsum(weights[order]) / weights.sum()
    mu = x[order][np.searchsorted(cw, q).clip(0, len(x) - 1)].astype(float)
    var = np.full(k, max(np.var(x) / (k * k), _VAR_FLOOR))
    pi = np.full(k, 1.0 / k)
    ll = -np.inf
    for _ in range(iterations):
        logp = (-0.5 * (x[:, None] - mu[None]) ** 2 / var[None] - 0.5 * np.log(2 * np.pi * var[None])
                + np.log(np.maximum(pi[None], 1e-300)))
        mx = logp.max(axis=1, keepdims=True)
        lse = mx[:, 0] + np.log(np.exp(logp - mx).sum(axis=1))
        ll = float((weights * lse).sum())
        resp = np.exp(logp - lse[:, None])
        rw = resp * weights[:, None]
        nk = rw.sum(axis=0) + 1e-12
        mu = (rw * x[:, None]).sum(axis=0) / nk
        var = np.maximum((rw * (x[:, None] - mu[None]) ** 2).sum(axis=0) / nk, _VAR_FLOOR)
        pi = nk / nk.sum()
    return resp, ll


def _gmm_1d(x: np.ndarray, k_max: int, weights: np.ndarray) -> np.ndarray:
    """Soft assignment (n, k) with k <= k_max chosen by BIC (avoids splitting one thickness into
    several clusters on simple shapes). ``weights`` are face areas."""
    n_eff = float(min(len(x), weights.sum() ** 2 / max(float((weights ** 2).sum()), 1e-300)))
    w = weights / weights.sum() * n_eff
    best = None
    for k in range(1, max(1, k_max) + 1):
        resp, ll = _fit_gmm(x, k, w)
        bic = -2.0 * ll + (3 * k - 1) * np.log(max(n_eff, 2.0))
        if best is None or bic < best[0] - 1e-9:
            best = (bic, resp)
    return best[1]


def _merge_similar_clusters(prob: np.ndarray, sdf: np.ndarray, areas: np.ndarray,
                            ratio: float) -> np.ndarray:
    """Merge mixture components whose mean thickness differs by less than ``ratio`` (e.g. 1.3 =
    30 %): a part must be noticeably thinner or thicker than its neighbour to count as a part."""
    if prob.shape[1] <= 1 or ratio <= 1.0:
        return prob
    w = prob * areas[:, None]
    means = (w * sdf[:, None]).sum(axis=0) / np.maximum(w.sum(axis=0), 1e-300)
    order = np.argsort(means)
    groups = [[order[0]]]
    for c in order[1:]:
        ref = means[groups[-1][0]]
        if means[c] <= ref * ratio or means[c] - ref < 1e-9:
            groups[-1].append(c)
        else:
            groups.append([c])
    return np.stack([prob[:, g].sum(axis=1) for g in groups], axis=1)


def segment_sdf(mesh: Mesh, sdf_smoothed: np.ndarray, clusters: int = 5,
                smoothing_lambda: float = 0.26, merge_ratio: float = 1.3) -> np.ndarray:
    """Graph-cut clustering of SDF values; returns one cluster id per face (not yet split)."""
    lo, hi = float(sdf_smoothed.min()), float(sdf_smoothed.max())
    norm = (sdf_smoothed - lo) / max(hi - lo, 1e-12)
    alpha = 4.0
    logn = np.log(norm * alpha + 1.0) / math.log(alpha + 1.0)
    prob = _gmm_1d(logn, clusters, mesh.face_areas + 1e-12)
    prob = _merge_similar_clusters(prob, sdf_smoothed, mesh.face_areas, merge_ratio)
    data = -np.log(np.maximum(prob, 1e-8))
    pairs, _, lengths = mesh.adjacency
    angle, concave = mesh.dihedral()
    theta = angle / math.pi
    theta = np.where(concave, theta, theta * 0.08)                 # convex creases: keep together
    smooth = -np.log(np.maximum(theta, 1e-5))
    smooth *= smoothing_lambda * (lengths / max(float(np.mean(lengths)), 1e-12))
    return graphcut.alpha_expansion(data, pairs, smooth, cycles=3)


class CgalSdfBackend(Backend):
    name = NAME
    version = VERSION

    def __init__(self) -> None:
        self._cache: dict[tuple, np.ndarray] = {}

    def availability(self) -> dict:
        return {"available": True, "devices": ["cpu"],
                "ray_engine": "embree" if have_embree() else "numpy (slow, small meshes only)",
                "implementation": "python"}

    def _segments(self, mesh: Mesh, params: dict, timing: dict) -> np.ndarray:
        rays = int(params.get("sdf_rays", 25))
        clusters = int(params.get("sdf_clusters", 5))
        lam = float(params.get("smoothing_lambda", 0.26))
        min_frac = float(params.get("min_part_fraction", 0.01))
        max_parts = params.get("max_parts")
        key = (mesh.key, rays, clusters, lam, min_frac, max_parts)
        if key in self._cache:
            timing["cache"] = 1.0
            return self._cache[key]
        if mesh.face_count > 20000 and not have_embree():
            raise SegmentationError("backend_unavailable",
                                    "cgal_sdf needs Embree (embreex) for meshes above 20000 faces")
        t0 = time.perf_counter()
        raw = compute_sdf(mesh, rays=rays)
        t1 = time.perf_counter()
        sm = smooth_sdf(mesh, raw)
        clusters_ = segment_sdf(mesh, sm, clusters=clusters, smoothing_lambda=lam)
        # every shell is its own part at least
        clusters_ = clusters_ * (int(mesh.shells().max()) + 1) + mesh.shells()
        t2 = time.perf_counter()
        labels = merge_small_regions(mesh, clusters_, min_area=min_frac * mesh.face_areas.sum(),
                                     max_regions=int(max_parts) if max_parts else None)
        labels = relabel_consecutive(label_components(mesh, labels) + 1)
        t3 = time.perf_counter()
        timing.update({"sdf": t1 - t0, "graphcut": t2 - t1, "postprocess": t3 - t2})
        if len(self._cache) > 8:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = labels
        return labels

    def run(self, mesh: Mesh, mode: str, clicks: list[dict], params: dict) -> BackendResult:
        timing: dict = {}
        labels = self._segments(mesh, params, timing)
        selected = None
        if mode == "click":
            positive = [c for c in clicks if c.get("positive", True)]
            if not positive:
                raise SegmentationError("invalid_request", "click mode needs at least one positive click")
            selected = sorted({int(labels[c["face"]]) for c in positive})
        return BackendResult(labels=labels.astype(np.int64), selected=selected, timing=timing,
                             device="cpu", info={"sdf_rays": int(params.get("sdf_rays", 25)),
                                                 "ray_engine": "embree" if have_embree() else "numpy"})
