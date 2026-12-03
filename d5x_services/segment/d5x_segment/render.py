# D5X: segmentation service (AP5, interface I2).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Multi-view renderer for GeoSAM2, replacing the Blender script ``geosam2_render.py``.

Reproduces the camera setup of GeoSAM2 (Apache-2.0, VAST-AI-Research): the mesh is scaled to a
unit bounding box and centred, 12 perspective views (lens 50 mm, sensor 36 mm) at elevations
0/25/0/-25... and azimuths 180, 210, ..., 150 deg on a sphere of radius 50/36 * |bbox|, Z up,
1024 x 1024 pixels. Output per view: face id map, z-depth, world position map (clipped to
[-1, 1]), world-space normal map encoded as RGB (n * 0.5 + 0.5, white background), alpha mask.
Normals are smooth-shaded with a 30 deg crease angle like Blender's auto smooth.

Rendering is done by ray casting (Embree), so no OpenGL context and no Blender are needed.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .mesh import Mesh
from .raycast import RayCaster

ELEVATIONS = [0, 25, 0, -25, 0, 25, 0, -25, 0, 25, 0, -25]
AZIMUTHS = [180.0, 210.0, 240.0, 270.0, 300.0, 330.0, 0.0, 30.0, 60.0, 90.0, 120.0, 150.0]
LENS_MM = 50.0
SENSOR_MM = 36.0
CAMERA_ANGLE_X = 2.0 * math.atan(SENSOR_MM / 2.0 / LENS_MM)
CREASE_DEG = 30.0


@dataclass
class Views:
    c2w: np.ndarray          # (V, 4, 4) camera-to-world, OpenGL convention (camera looks along -Z)
    face_id: np.ndarray      # (V, H, W) int32, -1 = background
    depth: np.ndarray        # (V, H, W) float32 z-depth, inf = background
    pos: np.ndarray          # (V, H, W, 3) float32 normalised world position, 0 on background
    normal_rgb: np.ndarray   # (V, H, W, 3) uint8, white background
    alpha: np.ndarray        # (V, H, W) bool
    center: np.ndarray       # normalisation: p_norm = (p - center) * scale
    scale: float
    resolution: int
    angle_x: float = CAMERA_ANGLE_X

    @property
    def focal(self) -> float:
        return 0.5 * self.resolution / math.tan(0.5 * self.angle_x)

    def to_normalized(self, p: np.ndarray) -> np.ndarray:
        return (np.asarray(p, dtype=np.float64) - self.center) * self.scale

    def project(self, p_norm: np.ndarray, view: int) -> tuple[float, float, float]:
        """Continuous pixel coordinates (x right, y down; pixel i covers [i, i+1)) and z-depth."""
        w2c = np.linalg.inv(self.c2w[view])
        pc = w2c[:3, :3] @ p_norm + w2c[:3, 3]
        z = -pc[2]
        c = self.resolution // 2
        return c + self.focal * pc[0] / z, c - self.focal * pc[1] / z, z

    def shading_rgb(self, view: int) -> np.ndarray:
        """Grey headlight shading (only for previews and debugging images)."""
        n = self.normal_rgb[view].astype(np.float32) / 127.5 - 1.0
        fwd = -self.c2w[view][:3, 2]
        lam = np.clip(-(n @ fwd), 0.0, 1.0)
        img = (60 + 180 * lam)[..., None].repeat(3, axis=-1)
        img[~self.alpha[view]] = 255
        return img.astype(np.uint8)


def normalization(mesh: Mesh) -> tuple[np.ndarray, float]:
    lo, hi = mesh.bounds
    scale = 1.0 / max(float((hi - lo).max()), 1e-12)
    return (lo + hi) / 2.0, scale


def camera_poses(bbox_size_norm: np.ndarray) -> np.ndarray:
    distance = LENS_MM / SENSOR_MM * float(np.linalg.norm(bbox_size_norm))
    up = np.array([0.0, 0.0, 1.0])
    poses = []
    for el, az in zip(ELEVATIONS, AZIMUTHS):
        e, a = math.radians(el), math.radians(az)
        eye = distance * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        f = -eye / np.linalg.norm(eye)
        x = np.cross(f, up)
        x /= np.linalg.norm(x)
        y = np.cross(x, f)
        c2w = np.eye(4)
        c2w[:3, 0], c2w[:3, 1], c2w[:3, 2], c2w[:3, 3] = x, y, -f, eye
        poses.append(c2w)
    return np.stack(poses)


def corner_normals(mesh: Mesh, crease_deg: float = CREASE_DEG) -> np.ndarray:
    """(M, 3, 3) smooth normals per triangle corner; faces only blend with neighbours around the
    same vertex whose normal deviates less than ``crease_deg``."""
    wf = mesh.welded_faces
    fn = mesh.face_normals
    area = mesh.face_areas
    m = len(wf)
    corner_vertex = wf.reshape(-1)
    corner_face = np.repeat(np.arange(m), 3)
    order = np.argsort(corner_vertex, kind="stable")
    sv = corner_vertex[order]
    starts = np.flatnonzero(np.r_[True, sv[1:] != sv[:-1]])
    counts = np.diff(np.r_[starts, len(sv)])
    group_of = np.repeat(np.arange(len(starts)), counts)          # group per sorted corner
    k = counts[group_of]                                          # group size per sorted corner
    total = int(k.sum())
    rep_corner = np.repeat(np.arange(len(sv)), k)                 # sorted corner index
    offs = np.arange(total) - np.repeat(np.cumsum(k) - k, k)      # 0..k-1 inside the group
    partner = starts[group_of[rep_corner]] + offs                 # sorted index of partner corner
    fa = corner_face[order][rep_corner]
    fb = corner_face[order][partner]
    cos_lim = math.cos(math.radians(crease_deg))
    ok = np.einsum("ij,ij->i", fn[fa], fn[fb]) >= cos_lim
    acc = np.zeros((len(sv), 3))
    np.add.at(acc, rep_corner[ok], fn[fb[ok]] * area[fb[ok], None])
    norm = np.linalg.norm(acc, axis=1, keepdims=True)
    acc = np.where(norm > 1e-20, acc / np.maximum(norm, 1e-300), fn[corner_face[order]])
    out = np.empty((len(sv), 3))
    out[order] = acc
    return out.reshape(m, 3, 3)


def render_views(mesh: Mesh, resolution: int = 1024, caster: RayCaster | None = None,
                 smooth: bool = True) -> Views:
    center, scale = normalization(mesh)
    vn = (mesh.vertices - center) * scale
    norm_mesh = Mesh(vn, mesh.faces)
    caster = caster or RayCaster(norm_mesh)
    size = (mesh.bounds[1] - mesh.bounds[0]) * scale
    poses = camera_poses(size)
    n_views = len(poses)
    H = W = resolution
    focal = 0.5 * W / math.tan(0.5 * CAMERA_ANGLE_X)
    c = W // 2
    jj, ii = np.meshgrid(np.arange(H, dtype=np.float64) + 0.5, np.arange(W, dtype=np.float64) + 0.5,
                         indexing="ij")
    dirs_cam = np.stack([(ii - c) / focal, -(jj - c) / focal, -np.ones_like(ii)], axis=-1).reshape(-1, 3)
    dir_len = np.linalg.norm(dirs_cam, axis=1)
    cn = corner_normals(norm_mesh) if smooth else None
    tri = norm_mesh.triangles

    face_id = np.full((n_views, H, W), -1, dtype=np.int32)
    depth = np.full((n_views, H, W), np.inf, dtype=np.float32)
    pos = np.zeros((n_views, H, W, 3), dtype=np.float32)
    normal_rgb = np.full((n_views, H, W, 3), 255, dtype=np.uint8)
    for v, c2w in enumerate(poses):
        R, eye = c2w[:3, :3], c2w[:3, 3]
        d_world = dirs_cam @ R.T
        origins = np.broadcast_to(eye, d_world.shape)
        f, t = caster.first_hit(origins, d_world)
        hit = f >= 0
        fh = f[hit]
        p = eye + (d_world[hit] / dir_len[hit, None]) * t[hit, None]
        if smooth:
            a, b, cc = tri[fh, 0], tri[fh, 1], tri[fh, 2]
            v0, v1, v2 = b - a, cc - a, p - a
            d00 = np.einsum("ij,ij->i", v0, v0)
            d01 = np.einsum("ij,ij->i", v0, v1)
            d11 = np.einsum("ij,ij->i", v1, v1)
            d20 = np.einsum("ij,ij->i", v2, v0)
            d21 = np.einsum("ij,ij->i", v2, v1)
            den = d00 * d11 - d01 * d01
            den = np.where(np.abs(den) > 1e-30, den, 1e-30)
            bv = (d11 * d20 - d01 * d21) / den
            bw = (d00 * d21 - d01 * d20) / den
            bu = 1.0 - bv - bw
            nrm = cn[fh, 0] * bu[:, None] + cn[fh, 1] * bv[:, None] + cn[fh, 2] * bw[:, None]
            nrm /= np.maximum(np.linalg.norm(nrm, axis=1, keepdims=True), 1e-12)
        else:
            nrm = norm_mesh.face_normals[fh]
        fid = face_id[v].reshape(-1)
        fid[hit] = fh
        dep = depth[v].reshape(-1)
        dep[hit] = t[hit] / dir_len[hit]
        ps = pos[v].reshape(-1, 3)
        ps[hit] = np.clip(p, -1.0, 1.0)
        rgb = normal_rgb[v].reshape(-1, 3)
        rgb[hit] = np.clip(np.rint((nrm * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    return Views(c2w=poses, face_id=face_id, depth=depth, pos=pos, normal_rgb=normal_rgb,
                 alpha=face_id >= 0, center=center, scale=scale, resolution=resolution)
