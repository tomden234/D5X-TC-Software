# SPDX-License-Identifier: AGPL-3.0-or-later
"""Detection, intrinsics (ChArUco), extrinsics (solvePnP against the world targets), bed homography, image checks."""
from __future__ import annotations

import math

import cv2
import numpy as np

from . import cad, targets

RED = {"rms_green": 0.6, "rms_yellow": 1.2}


def gray(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img


def detect(img, kind: str):
    """(corners n x 2, ids n) of one board."""
    p = cv2.aruco.DetectorParameters()
    p.cornerRefinementMethod = cv2.aruco.CORNER_REFINE_SUBPIX
    cp = cv2.aruco.CharucoParameters()
    c, i, _, _ = cv2.aruco.CharucoDetector(targets.board(kind), cp, p).detectBoard(gray(img))
    if i is None or len(i) < 6:
        return np.zeros((0, 2)), np.zeros(0, int)
    return c.reshape(-1, 2), i.reshape(-1)


def intrinsics(images, kind="A4") -> dict:
    b = targets.board(kind)
    obj, pix, used = [], [], 0
    size = images[0].shape[1], images[0].shape[0]
    cover = np.zeros((4, 4), bool)
    for im in images:
        c, i = detect(im, kind)
        if len(i) < 12:
            continue
        o, q = b.matchImagePoints(c.reshape(-1, 1, 2).astype(np.float32), i.reshape(-1, 1))
        obj.append(o)
        pix.append(q)
        used += 1
        for x, y in c:
            cover[min(3, int(4 * y / size[1])), min(3, int(4 * x / size[0]))] = True
    if used < 6:
        return {"ok": False, "used": used, "reason": f"nur {used} brauchbare Bilder, mindestens 6 nötig (Ziel 15)"}
    rms, K, dist, _, _ = cv2.calibrateCamera(obj, pix, size, None, None)
    light = "gruen" if rms < RED["rms_green"] and used >= 10 else "gelb" if rms < RED["rms_yellow"] else "rot"
    return {"ok": light != "rot", "K": K, "dist": dist.ravel(), "rms_px": float(rms), "used": used, "coverage": float(cover.mean()), "ampel": light, "size": size,
            "reason": "" if cover.mean() > 0.7 else "Bildränder schlecht abgedeckt, Tafel auch in die Ecken halten"}


def extrinsics(img, cam: str, K, dist, tg: dict | None = None, ref: dict | None = None) -> dict:
    """Pose of the camera in the machine frame from all visible world targets."""
    tg = tg or targets.load_targets()
    P, Q, seen = [], [], []
    for name, t in tg["boards"].items():
        c, i = detect(img, t["board"])
        if len(i) < 6:
            continue
        ch = targets.board(t["board"]).getChessboardCorners()
        P.append(targets.world(t, ch[i]))
        Q.append(c)
        seen.append({"board": name, "corners": len(i)})
        # two boards of the same kind share ids: the first one with enough corners wins
    kinds = [tg["boards"][s["board"]]["board"] for s in seen]
    keep = [k for k in range(len(seen)) if kinds.count(kinds[k]) == 1]
    if len(keep) < len(seen):
        P, Q, seen = [P[k] for k in keep], [Q[k] for k in keep], [seen[k] for k in keep]
    if not P:
        return {"ok": False, "seen": seen, "reason": "keine Kalibriertafel erkannt (verdeckt, unscharf oder zu dunkel)"}
    P, Q = np.concatenate(P).astype(float), np.concatenate(Q).astype(float)
    ok, rv, tv = cv2.solvePnP(P, Q, K, dist, flags=cv2.SOLVEPNP_SQPNP)
    rv, tv = cv2.solvePnPRefineLM(P, Q, K, dist, rv, tv)
    R = cv2.Rodrigues(rv)[0]
    C = (-R.T @ tv).ravel()
    q, _ = cv2.projectPoints(P, rv, tv, K, dist)
    err = float(np.sqrt(np.mean(np.sum((q.reshape(-1, 2) - Q) ** 2, axis=1))))
    n = ref or cad.nominal(cam)
    dR = R @ n["R"].T
    return {"ok": bool(ok) and err < 2.0 and C[2] > 0, "seen": seen, "R": R, "t": tv.ravel(), "C": C, "reprojection_px": err, "angles": cad.angles(R),
            "delta_mm": C - n["C"], "delta_deg": math.degrees(math.acos(max(-1.0, min(1.0, (np.trace(dR) - 1) / 2)))),
            "advice": cad.advice(cam, R, C, n), "homography": bed_homography(K, R, tv.ravel()), "reason": "" if err < 2.0 else "Abweichung der Markerpunkte zu groß, Tafellage prüfen"}


def bed_homography(K, R, t) -> np.ndarray:
    """Undistorted pixel (u, v, 1) -> bed plane z = 0 (mm)."""
    return np.linalg.inv(K @ np.column_stack([R[:, 0], R[:, 1], t]))


def pixel_to_bed(px, K, dist, H) -> np.ndarray:
    u = cv2.undistortPoints(np.asarray(px, float).reshape(-1, 1, 2), K, dist, P=K).reshape(-1, 2)
    q = (H @ np.column_stack([u, np.ones(len(u))]).T).T
    return q[:, :2] / q[:, 2:]


def image_quality(img) -> dict:
    """Sharpness, exposure and reflections. Thresholds are assumptions until real cameras exist."""
    g = gray(img)
    small = cv2.resize(g, (960, round(960 * g.shape[0] / g.shape[1])), interpolation=cv2.INTER_AREA)
    lap = float(cv2.Laplacian(small, cv2.CV_64F).var())
    mean, over, under = float(g.mean()), float((g >= 250).mean()), float((g <= 5).mean())
    sat = cv2.morphologyEx((small >= 250).astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(sat)
    spots = int(sum(st[k, cv2.CC_STAT_AREA] > 60 for k in range(1, n)))
    dark_block = float((cv2.blur(small, (41, 41)) < 12).mean())
    checks = [("Schärfe", lap > 60, f"Laplace-Varianz {lap:.0f}, Ziel über 60"), ("Helligkeit", 45 < mean < 210, f"Mittelwert {mean:.0f}, Ziel 45 bis 210"),
              ("Überbelichtung", over < 0.05, f"{100 * over:.1f} % der Pixel weiß"), ("Reflexe", spots <= 3, f"{spots} helle Flecken (Fensterspiegelung, Lampen)"),
              ("Verdeckung", dark_block < 0.35, f"{100 * dark_block:.0f} % der Fläche schwarz")]
    return {"sharpness": lap, "mean": mean, "over": over, "under": under, "spots": spots, "ok": all(c[1] for c in checks),
            "checks": [{"name": a, "ok": bool(b), "text": c} for a, b, c in checks]}


def view_checks(cam: dict, anteach: dict | None = None) -> list[dict]:
    """Does the (calibrated or CAD) pose see the print area and the anteach points?"""
    w, h = cam["size"]

    def inside(P):
        q, z = cad.project(P, cam)
        return (z > 0) & (q[:, 0] >= 0) & (q[:, 0] < w) & (q[:, 1] >= 0) & (q[:, 1] < h)
    a = np.linspace(0, 2 * math.pi, 72, endpoint=False)
    out = []
    for r, nm in ((210.0, "Druckbereich Ø 420 mm"), (60.0, "Detailfenster Bettmitte Ø 120 mm")):
        f = float(inside(np.stack([r * np.cos(a), r * np.sin(a), 0 * a], 1)).mean())
        out.append({"name": nm, "ok": f > 0.999, "text": f"{100 * f:.0f} % des Randes im Bild"})
    pts = {"Düse Bettmitte": [0, 0, 1.0], "Prime-Station (Annahme)": [212.1, -212.1, 420.0]}
    pts.update({f"Dock {k} (I1)": [-175.0 + 50 * k, -311.5, 520.0] for k in (0, 7)})
    pts.update(anteach or {})
    for nm, p in pts.items():
        ok = bool(inside(np.array([p], float))[0])
        out.append({"name": nm, "ok": ok, "text": "im Bild" if ok else "nicht im Bild"})
    return out
