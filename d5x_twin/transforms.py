# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - rotation helpers and angle conventions.
"""Rotation helpers.

Conventions (see d5x_machine.json, section "frame"):
- World frame: origin = centre of the print surface with the bed flat, x to the right,
  y to the back (door at -y), z up. Units mm and degrees.
- "tilt towards azimuth az": rotation that leans the +z axis by `tilt` towards the
  horizontal direction (cos az, sin az).
- Bed angles (a, b): normal n = Ry(b) @ Rx(a) @ ez, i.e. first a about world X, then b
  about world Y. Provisional convention until interface I3 is fixed.
"""
from __future__ import annotations

import math

import numpy as np

EZ = np.array([0.0, 0.0, 1.0])


def rot_x(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]], float)


def rot_y(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]], float)


def rot_z(deg: float) -> np.ndarray:
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]], float)


def skew(k: np.ndarray) -> np.ndarray:
    return np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]], float)


def rotvec(w) -> np.ndarray:
    """Rotation matrix from a rotation vector (radians)."""
    w = np.asarray(w, float)
    th = float(np.linalg.norm(w))
    if th < 1e-12:
        return np.eye(3)
    K = skew(w / th)
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K


def to_rotvec(R: np.ndarray) -> np.ndarray:
    """Inverse of rotvec (radians)."""
    c = (np.trace(R) - 1.0) / 2.0
    th = math.acos(max(-1.0, min(1.0, c)))
    if th < 1e-9:
        return np.zeros(3)
    if abs(th - math.pi) < 1e-6:
        # 180 deg: axis from the symmetric part
        M = (R + np.eye(3)) / 2.0
        i = int(np.argmax(np.diag(M)))
        k = M[:, i] / math.sqrt(max(M[i, i], 1e-12))
        return k * th
    k = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]]) / (2 * math.sin(th))
    return k * th


def rot_tilt(az_deg: float, tilt_deg: float) -> np.ndarray:
    """Lean +z by tilt_deg towards the horizontal direction az_deg (same as the CAD code kin5.rot_tilt)."""
    a, az = math.radians(tilt_deg), math.radians(az_deg)
    K = skew(np.array([-math.sin(az), math.cos(az), 0.0]))
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K


def rot_from_z(n, yaw_deg: float = 0.0) -> np.ndarray:
    """Minimal rotation that maps +z onto unit vector n, optionally preceded by a yaw about z."""
    n = np.asarray(n, float)
    n = n / np.linalg.norm(n)
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, n[2]))))
    az = math.degrees(math.atan2(n[1], n[0])) if tilt > 1e-9 else 0.0
    R = rot_tilt(az, tilt)
    return R @ rot_z(yaw_deg) if yaw_deg else R


def bed_normal(a_deg: float, b_deg: float) -> np.ndarray:
    """Bed normal for bed angles (a about X, then b about Y)."""
    return rot_y(b_deg) @ rot_x(a_deg) @ EZ


def normal_to_az_tilt(n) -> tuple[float, float]:
    n = np.asarray(n, float)
    n = n / np.linalg.norm(n)
    tilt = math.degrees(math.acos(max(-1.0, min(1.0, n[2]))))
    az = math.degrees(math.atan2(n[1], n[0])) if tilt > 1e-9 else 0.0
    return az % 360.0, tilt


def normal_to_ab(n) -> tuple[float, float]:
    """Inverse of bed_normal: n = (cos a sin b, -sin a, cos a cos b)."""
    n = np.asarray(n, float)
    n = n / np.linalg.norm(n)
    a = -math.degrees(math.asin(max(-1.0, min(1.0, n[1]))))
    b = math.degrees(math.atan2(n[0], n[2]))
    return a, b


def angle_between(u, v) -> float:
    u = np.asarray(u, float)
    v = np.asarray(v, float)
    c = float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def homogeneous(R: np.ndarray, p) -> np.ndarray:
    T = np.eye(4)
    T[:3, :3] = R
    T[:3, 3] = np.asarray(p, float)
    return T


def minimal_rotation(u, v) -> np.ndarray:
    """Smallest rotation that maps direction u onto direction v."""
    u = np.asarray(u, float) / np.linalg.norm(u)
    v = np.asarray(v, float) / np.linalg.norm(v)
    w = np.cross(u, v)
    s = float(np.linalg.norm(w))
    c = float(u @ v)
    if s < 1e-12:
        if c > 0:
            return np.eye(3)
        # opposite: rotate 180 deg about any axis orthogonal to u
        a = np.cross(u, [1.0, 0, 0])
        if np.linalg.norm(a) < 1e-6:
            a = np.cross(u, [0, 1.0, 0])
        return rotvec(a / np.linalg.norm(a) * math.pi)
    return rotvec(w / s * math.atan2(s, c))
