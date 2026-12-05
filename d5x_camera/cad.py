# SPDX-License-Identifier: AGPL-3.0-or-later
"""CAD target poses of K1/K2 (D1-F12) and the pinhole model. World frame = I1. OpenCV camera frame: x right, y down, z forward."""
from __future__ import annotations

import math

import numpy as np

# Wall distance (y of K1, x of K2) and the meaning of 45/60 deg (below horizontal) are assumptions until Tom measures.
NOMINAL = {
    "K1": {"name": "Übersicht, Rückwand", "pos": [150.0, 430.0, 900.0], "look": [0.0, -1.0], "down_deg": 45.0, "hfov_deg": 102.0, "size": [1920, 1080], "assumed": True},
    "K2": {"name": "Druckbett, rechte Wand", "pos": [430.0, 0.0, 650.0], "look": [-1.0, 0.0], "down_deg": 60.0, "hfov_deg": 66.0, "size": [1920, 1080], "assumed": True},
}


def rotation(look, down_deg, roll_deg=0.0) -> np.ndarray:
    """World -> camera rotation for a horizontal look direction and an angle below the horizon."""
    d = math.radians(down_deg)
    h = np.array([look[0], look[1], 0.0], float)
    h /= np.linalg.norm(h)
    f = math.cos(d) * h + np.array([0, 0, -math.sin(d)])
    r = np.cross(f, [0, 0, 1.0])
    r /= np.linalg.norm(r)
    dn = np.cross(f, r)
    c, s = math.cos(math.radians(roll_deg)), math.sin(math.radians(roll_deg))
    return np.stack([c * r + s * dn, -s * r + c * dn, f])


def angles(R) -> dict:
    """down (deg below horizon), yaw (deg, direction of view in the plane), roll."""
    f = R[2]
    down = math.degrees(math.asin(max(-1.0, min(1.0, -f[2]))))
    yaw = math.degrees(math.atan2(f[1], f[0]))
    R0 = rotation([f[0], f[1]], down)
    roll = math.degrees(math.atan2(float(R[0] @ R0[1]), float(R[0] @ R0[0])))
    return {"down_deg": down, "yaw_deg": yaw, "roll_deg": roll}


def K_from_fov(size, hfov) -> np.ndarray:
    f = size[0] / 2 / math.tan(math.radians(hfov) / 2)
    return np.array([[f, 0, (size[0] - 1) / 2], [0, f, (size[1] - 1) / 2], [0, 0, 1.0]])


def nominal(cam: str) -> dict:
    n = NOMINAL[cam]
    R = rotation(n["look"], n["down_deg"])
    C = np.array(n["pos"], float)
    return {"K": K_from_fov(n["size"], n["hfov_deg"]), "dist": np.zeros(5), "R": R, "t": -R @ C, "C": C, "size": tuple(n["size"]), "nominal": n}


def project(P, cam: dict):
    """Pixels and depth of world points (n x 3)."""
    import cv2

    P = np.asarray(P, float).reshape(-1, 3)
    z = (cam["R"] @ P.T).T[:, 2] + cam["t"][2]
    q, _ = cv2.projectPoints(P, cv2.Rodrigues(cam["R"])[0], cam["t"], cam["K"], cam["dist"])
    return q.reshape(-1, 2), z


def advice(cam: str, R, C, ref: dict | None = None) -> list[str]:
    """Deviation to the CAD pose as plain instructions. ref: another target pose than the AP14 one (same keys as
    nominal())."""
    n = ref or nominal(cam)
    a, b, d = angles(R), angles(n["R"]), np.asarray(C) - n["C"]
    out = []
    dz, dd = d[2], a["down_deg"] - b["down_deg"]
    side = float(d @ np.array([-n["nominal"]["look"][1], n["nominal"]["look"][0], 0]))     # left of the view direction
    yaw = (a["yaw_deg"] - b["yaw_deg"] + 180) % 360 - 180
    if abs(dz) > 5:
        out.append(f"{cam} {abs(dz):.0f} mm {'tiefer' if dz > 0 else 'höher'} setzen")
    if abs(side) > 5:
        out.append(f"{cam} {abs(side):.0f} mm nach {'rechts' if side > 0 else 'links'} setzen (in Blickrichtung)")
    if abs(dd) > 1:
        out.append(f"{cam} {abs(dd):.1f}° nach {'oben' if dd > 0 else 'unten'} kippen")
    if abs(yaw) > 1:
        out.append(f"{cam} {abs(yaw):.1f}° nach {'rechts' if yaw > 0 else 'links'} drehen (in Blickrichtung)")
    if abs(a["roll_deg"]) > 1:
        out.append(f"{cam} {abs(a['roll_deg']):.1f}° {'gegen den' if a['roll_deg'] > 0 else 'im'} Uhrzeigersinn rollen (von hinten gesehen)")
    return out or ["Lage passt zum CAD-Soll"]
