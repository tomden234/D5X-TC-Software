"""Bondtech INDX toolhead for the 3D views (live view of the phantom printer, print preview, live page of the twin).

Source (GPL-3.0, kept outside the repo, tessellated by tools/indx_mesh.py):
- preferred: the integration reference on Printables 1637698 (Drak, from github.com/BondtechAB/INDX,
  INDX_simplified_1.11), upright, nozzle tip at the origin, front -y, carrier +y, face colours from the STEP;
- fallback: INDX_simplified_1.19 from github.com/BondtechAB/INDX (tool axis along y, turned upright here).
The tool holder in front of the tool is left out (Tom 2026-12-04). The INDX is only drawn: reach, collision and
camera checks still use the V12 head of the CAD until the new head CAD exists.
"""
from __future__ import annotations

import os
from pathlib import Path

import numpy as np

CANDIDATES = (r"C:\dev\cad\bondtech_indx_printables\indx_mesh.npz", r"C:\dev\cad\bondtech_indx\indx_mesh.npz")
CARRIER = (42.0, 12.0)          # placeholder carrier plate between the INDX and the effector (until the new CAD)
_cache: dict = {}


def mesh_file() -> Path | None:
    for c in (os.environ.get("D5X_INDX_MESH", ""),) + CANDIDATES:
        if c and Path(c).is_file():
            return Path(c)
    return None


def load() -> dict | None:
    """{"V", "F", "C" (face colour 0..1), "back" (largest y), "source", "file"} in the tool frame (tip at 0), or None."""
    if "m" in _cache:
        return _cache["m"]
    fn = mesh_file()
    if fn is None:
        _cache["m"] = None
        return None
    z = np.load(fn)
    V, F, part = z["v"], z["f"], z["part"]
    if "col" in z.files:
        keep = np.ones(len(F), bool)
        for k in np.unique(part):                     # tool holder: parts more than 15 mm in front of the nozzle
            sel = part == k
            if V[np.unique(F[sel])][:, 1].min() < -15.0:
                keep &= ~sel
        F, part = F[keep], part[keep]
        W = V.astype(np.float32)
        C = z["col"][keep].copy()
        for k in np.unique(part):                     # parts without a colour in the STEP
            sel = part == k
            if (C[sel, 0] >= 0).all():
                continue
            vv = V[np.unique(F[sel])]
            lo, hi = vv.min(0), vv.max(0)
            if hi[1] - lo[1] < 0.5:
                c = (0.92, 0.92, 0.92)                  # logo
            elif hi[2] - lo[2] > 90 and hi[0] - lo[0] < 25:
                c = (0.91, 0.57, 0.23)                  # covers, orange as in Tom's CAD
            elif np.linalg.norm(hi - lo) < 15:
                c = (0.72, 0.74, 0.76)                  # small metal parts
            else:
                c = (0.16, 0.17, 0.19)
            C[sel & (C[:, 0] < 0)] = c
        low = W[F].max(1)[:, 2] < 4.0                 # lowest 4 mm of the hot end: brass nozzle
        C[low & (np.abs(W[F][:, :, :2]).max((1, 2)) < 4.5)] = (0.79, 0.64, 0.29)
        src = "Bondtech INDX integration reference (INDX_simplified_1.11, Printables 1637698), GPL-3.0"
    else:
        ax = V[(np.abs(V[:, 0]) < 2) & (np.abs(V[:, 2]) < 2)]
        tip = float(ax[:, 1].min())
        W = np.column_stack([V[:, 0], -V[:, 2], V[:, 1] - tip]).astype(np.float32)
        C = np.tile(np.float32([0.16, 0.17, 0.19]), (len(F), 1))
        src = "Bondtech INDX reference geometry (INDX_simplified_1.19.step), GPL-3.0"
    C = np.maximum(C, 0.06)
    _cache["m"] = {"V": W, "F": F.astype(np.int32), "C": C.astype(np.float32), "back": float(W[:, 1].max()),
                   "top": float(W[:, 2].max()), "source": src, "file": fn.name}
    return _cache["m"]


def color_groups(F: np.ndarray, C: np.ndarray) -> list[tuple[str, np.ndarray]]:
    """Faces grouped by colour (steps of 1/20): [(hex, faces)]."""
    key = np.round(C * 20).astype(int)
    groups: dict = {}
    for i, kk in enumerate(map(tuple, key)):
        groups.setdefault(kk, []).append(i)
    return [("#%02x%02x%02x" % tuple(int(min(255, round(v / 20 * 255))) for v in kk), F[idx]) for kk, idx in groups.items()]


def _box(x0, x1, y0, y1, z0, z1):
    V = np.array([[x, y, z] for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))], np.float32)
    F = []
    for i in range(4):
        j = (i + 1) % 4
        F += [(i, j, 4 + j), (i, 4 + j, 4 + i)]
    F += [(0, 2, 1), (0, 3, 2), (4, 5, 6), (4, 6, 7)]
    return V, np.array(F, np.int32)


def assembly(head_v: np.ndarray, head_f: np.ndarray, tip, faces: int | None = 8000) -> list[tuple[str, np.ndarray, np.ndarray, str]]:
    """The head of the views at the reference pose: [(body name, V, F, colour)]. "head" keeps only the effector of the
    V12 head (everything above its underside), then the carrier plate and the INDX in colour groups, nozzle tip at tip.
    faces: face budget of the INDX (decimated), None = full."""
    m = load()
    if m is None:
        return [("head", head_v, head_f, "")]
    tip = np.asarray(tip, np.float32)
    rel = head_v[:, 2] - tip[2]
    lo = float(rel.min())
    mount = float(rel[rel > lo + 100].min()) if (rel > lo + 100).any() else lo
    keep = rel[head_f].min(1) > mount - 1.0
    out = [("head", head_v, head_f[keep], "#2a2c30")]
    w, d = CARRIER
    bv, bf = _box(-w / 2, w / 2, m["back"], m["back"] + d, 50.0, mount + 1.0)
    out.append(("head_traeger", bv + tip, bf, "#3d4047"))
    groups = color_groups(m["F"], m["C"])
    n_all = sum(len(f) for _, f in groups)
    for k, (col, f) in enumerate(groups):
        v = m["V"]
        used = np.unique(f)
        remap = np.full(len(v), -1, np.int64)
        remap[used] = np.arange(len(used))
        vv, ff = v[used], remap[f].astype(np.int32)
        if faces and n_all > faces:
            n = max(40, int(faces * len(f) / n_all))
            if len(ff) > n:
                try:
                    import trimesh

                    tm = trimesh.Trimesh(vv, ff, process=True)        # weld the B-rep faces first
                    tm = tm.simplify_quadric_decimation(face_count=n)
                    vv, ff = np.asarray(tm.vertices, np.float32), np.asarray(tm.faces, np.int32)
                except Exception:
                    pass
        out.append((f"head_indx{k}", vv + tip, ff, col))
    return out
