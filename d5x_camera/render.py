# SPDX-License-Identifier: AGPL-3.0-or-later
"""Twin view of a camera (overlay) and synthetic camera pictures with known pose for the tests."""
from __future__ import annotations

import cv2
import numpy as np

from . import cad, targets


def _rays(cam):
    w, h = cam["size"]
    u, v = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32))
    p = cv2.undistortPoints(np.stack([u.ravel(), v.ravel()], 1).reshape(-1, 1, 2), cam["K"], cam["dist"]).reshape(h, w, 2)
    d = np.concatenate([p, np.ones((h, w, 1), np.float32)], 2) @ cam["R"]         # camera -> world
    return d, -cam["R"].T @ cam["t"]


def picture(cam: dict, boards: dict, noise=3.0, blur=0.6, gain=1.0, seed=0, hide=(), px_mm=6.0) -> np.ndarray:
    """Grey picture: bed disc, background and the boards {name: target}; exact ray casting incl. lens distortion."""
    d, C = _rays(cam)
    h, w = d.shape[:2]
    img = np.full((h, w), 62.0, np.float32)
    s = -C[2] / np.where(np.abs(d[..., 2]) < 1e-9, -1e-9, d[..., 2])
    P = C + d * s[..., None]
    img[(s > 0) & (np.hypot(P[..., 0], P[..., 1]) < 220)] = 118
    for name, t in boards.items():
        if name in hide:
            continue
        x, y, o = np.array(t["x_axis"], float), np.array(t["y_axis"], float), np.array(t["origin"], float)
        n = np.cross(x, y)
        s = ((o - C) @ n) / np.where(np.abs(d @ n) < 1e-9, 1e-9, d @ n)
        P = C + d * s[..., None] - o
        a, b = P @ x, P @ y
        nx, ny, sq, *_ = targets.BOARDS[t["board"]]
        tex = targets.image(t["board"], px_mm).astype(np.float32) * 0.85 + 12
        m = (s > 0) & (a > -8) & (a < nx * sq + 8) & (b > -8) & (b < ny * sq + 8)
        val = cv2.remap(tex, (a * px_mm - 0.5).astype(np.float32), (b * px_mm - 0.5).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=230)
        img[m] = val[m]
    img = cv2.GaussianBlur(img, (0, 0), blur) if blur else img
    img = img * gain + np.random.default_rng(seed).normal(0, noise, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def calibration_set(cam: dict, n=16, seed=1, kind="A4", on_picture=None) -> list[np.ndarray]:
    """Pictures of a hand-held board in n positions (camera frame random, covering the image)."""
    r, out = np.random.default_rng(seed), []
    nx, ny, sq, *_ = targets.BOARDS[kind]
    W, H = nx * sq, ny * sq
    w, h = cam["size"]
    f = cam["K"][0, 0]
    for k in range(n):
        z = f * W / (w * r.uniform(0.35, 0.6))
        u, v = ((k % 4) + .5) / 4 * w * .7 + .15 * w, ((k // 4 % 4) + .5) / 4 * h * .6 + .2 * h
        c = np.array([(u - cam["K"][0, 2]) / f * z, (v - cam["K"][1, 2]) / f * z, z])
        Rb = cv2.Rodrigues(np.array([r.uniform(-.6, .6), r.uniform(-.6, .6), r.uniform(-.3, .3)]))[0]
        o = c - Rb[:, 0] * W / 2 - Rb[:, 1] * H / 2
        C = -cam["R"].T @ cam["t"]
        if on_picture:
            on_picture(k + 1)
        out.append(picture(cam, {"b": {"board": kind, "origin": C + cam["R"].T @ o, "x_axis": cam["R"].T @ Rb[:, 0], "y_axis": cam["R"].T @ Rb[:, 1]}}, seed=k))
    return out


_hull = None


def machine_shapes(tcp=(0.0, 0.0, 60.0)) -> list[dict]:
    """Simplified machine: bed, print area, head hull (CAD v12, AP9 file), docks, station (assumed)."""
    global _hull
    if _hull is None:
        import json
        from pathlib import Path

        import d5x_soak.firmware as fw

        _hull = np.array(json.loads((Path(fw.__file__).with_name("head_hull_v15.json")).read_text(encoding="utf-8"))["points"], float)
    a = np.linspace(0, 2 * np.pi, 97)
    ring = lambda r, z=0.0: np.stack([r * np.cos(a), r * np.sin(a), 0 * a + z], 1)  # noqa: E731

    def box(c, s):
        return np.array([[c[0] + i * s[0] / 2, c[1] + j * s[1] / 2, c[2] + k * s[2] / 2] for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)])
    out = [{"name": "Bett", "line": ring(220), "color": (190, 130, 20)}, {"name": "", "line": ring(210), "color": (80, 170, 60)},
           {"name": "Kopf", "hull": _hull + np.array(tcp), "color": (40, 90, 220)}, {"name": "Station", "hull": box((199.5, -143.9, 7.0), (70, 70, 32)), "color": (150, 60, 170)}]
    out += [{"name": f"T{k}" if k in (0, 9) else "", "hull": box(((k - 4.5) * 42.0, -311.5, 560.0), (30, 40, 80)), "color": (110, 110, 110)} for k in range(10)]   # CAD v18: 10 Docks, Teilung 42
    return out


def overlay(cam: dict, tcp=(0.0, 0.0, 60.0), img=None, alpha=0.5) -> np.ndarray:
    """What the camera should see; blended over img if given."""
    w, h = cam["size"]
    base = np.full((h, w, 3), 245, np.uint8) if img is None else cv2.resize(img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR), (w, h))
    top = base.copy()
    lw = max(2, w // 500)
    for s in machine_shapes(tcp):
        P = s.get("line", s.get("hull"))
        q, z = cad.project(P, cam)
        ok = (z > 20) & (np.abs(q) < 20000).all(axis=1)
        if "line" in s:
            for k in range(len(q) - 1):
                if ok[k] and ok[k + 1]:
                    cv2.line(top, tuple(int(v) for v in q[k]), tuple(int(v) for v in q[k + 1]), s["color"], lw, cv2.LINE_AA)
        elif ok.all():
            hull = cv2.convexHull(q.astype(np.float32)).astype(np.int32)
            layer = top.copy()
            cv2.fillConvexPoly(layer, hull, s["color"], cv2.LINE_AA)
            top = cv2.addWeighted(layer, 0.25, top, 0.75, 0)
            cv2.polylines(top, [hull], True, s["color"], lw, cv2.LINE_AA)
        if s["name"] and ok.any():
            c = q[ok].mean(axis=0) if "hull" in s else q[ok][np.argmin(q[ok][:, 0])]
            cv2.putText(top, s["name"], (int(min(max(c[0], 5), w - 150)), int(min(max(c[1], 30), h - 10))), cv2.FONT_HERSHEY_SIMPLEX, w / 2000, (20, 20, 20), lw, cv2.LINE_AA)
    return cv2.addWeighted(top, alpha, base, 1 - alpha, 0) if img is not None else top
