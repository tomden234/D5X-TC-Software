# SPDX-License-Identifier: AGPL-3.0-or-later
# DTC digital twin - kinematics: linear hexapod delta (head) and 3-PRS bed, RTCP transforms.
"""Kinematics of the DTC.

Head: 6 carriages (2 per tower) move vertically; each drives one arm of fixed length L to a joint
on the effector plate. The effector has 6 DOF (position + tilt + yaw), so the head itself tilts.
Inverse kinematics is closed form; forward kinematics uses Newton iterations.

Bed: 3-PRS parallel mechanism (vertical slider P, revolute joint R with tangential axis,
cross joint ~ S at the bed star). Inputs: bed normal (tilt) and heave; the mechanism adds a small
centre shift and yaw (parasitic motion) that the twin computes and compensates (RTCP).
"""
from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field

import numpy as np

from .machine import Machine
from .transforms import EZ, angle_between, bed_normal, normal_to_az_tilt, rot_from_z, rot_tilt, rot_z, rotvec


# ====================================================================== head (hexapod)
@dataclass
class HeadIK:
    ok: bool
    zc: np.ndarray            # carriage joint heights (6)
    theta: np.ndarray         # arm angle from vertical, deg (6)
    Bw: np.ndarray            # effector joints, world (6x3)
    top: np.ndarray           # carriage joints, world (6x3)
    arm: np.ndarray           # unit vectors effector joint -> carriage joint (6x3)
    R: np.ndarray
    tcp: np.ndarray


class Hexapod:
    def __init__(self, m: Machine):
        self.m = m
        self.P = m.P.copy()
        self.B = m.B.copy()
        self.L = m.L
        self.h = m.h
        self._cones = None

    def ik(self, tcp, R=np.eye(3)) -> HeadIK:
        tcp = np.asarray(tcp, float)
        pf = tcp + R @ np.array([0.0, 0.0, self.h])
        Bw = pf + (R @ self.B.T).T
        d = np.linalg.norm(self.P[:, :2] - Bw[:, :2], axis=1)
        ok = bool(np.all(d < self.L))
        dd = np.minimum(d, self.L * (1 - 1e-12))
        zc = Bw[:, 2] + np.sqrt(self.L ** 2 - dd ** 2)
        top = self.P.copy()
        top[:, 2] = zc
        arm = (top - Bw) / self.L
        theta = np.degrees(np.arcsin(dd / self.L))
        return HeadIK(ok, zc, theta, Bw, top, arm, R, tcp)

    def fk(self, zc, guess_tcp=(0.0, 0.0, 150.0), guess_R=np.eye(3), tol=1e-9, it_max=50):
        """Forward kinematics: carriage heights -> (tcp, R). Newton on the IK residual."""
        zc = np.asarray(zc, float)
        tcp = np.array(guess_tcp, float)
        R = np.array(guess_R, float)
        for _ in range(it_max):
            r = self.ik(tcp, R).zc - zc
            if np.max(np.abs(r)) < tol:
                return tcp, R, True
            J = self.jacobian(tcp, R)
            dx = np.linalg.lstsq(J, -r, rcond=None)[0]
            tcp = tcp + dx[:3]
            R = rotvec(dx[3:]) @ R
        return tcp, R, bool(np.max(np.abs(self.ik(tcp, R).zc - zc)) < 1e-6)

    def jacobian(self, tcp, R, eps=1e-5) -> np.ndarray:
        """d zc / d (tcp, rotation vector in world)  (6x6)."""
        q0 = self.ik(tcp, R).zc
        J = np.zeros((6, 6))
        for i in range(6):
            d = np.zeros(6)
            d[i] = eps
            J[:, i] = (self.ik(np.asarray(tcp, float) + d[:3], rotvec(d[3:]) @ R).zc - q0) / eps
        return J

    def amplification(self, tcp, R) -> dict:
        """Error amplification (like kin5.Hexa.amp): worst TCP error per unit carriage error,
        RMS gain and worst tilt error (deg per mm). Large values = near singularity."""
        J = self.jacobian(tcp, R)
        cond = float(np.linalg.cond(J))
        try:
            Ji = np.linalg.inv(J)
        except np.linalg.LinAlgError:
            return dict(worst=math.inf, rms=math.inf, tilt_deg_per_mm=math.inf, cond=math.inf)
        A = Ji[:3]
        worst = max(float(np.linalg.norm(A @ np.array(s))) for s in itertools.product((-1, 1), repeat=6))
        return dict(worst=worst, rms=float(math.sqrt((A ** 2).sum())),
                    tilt_deg_per_mm=float(np.degrees(np.abs(Ji[3:]).sum(1).max())), cond=cond)

    # ------------------------------------------------------------------ joint cones
    def design_poses(self):
        """Pose set of the CAD study (kin12.study) used to place the joint cone axes."""
        m = self.m
        poses = []
        r = m.bed_print_r
        for rr in (0.0, 45.0, 90.0, 130.0, 175.0, 0.25 * r, 0.5 * r, 0.75 * r, 0.9 * r, r):
            for a in (range(0, 360, 30) if rr > 0 else (0,)):
                x, y = rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))
                for z in (0.0, 125.0, 250.0, 375.0, 500.0):
                    poses.append(((x, y, z), np.eye(3)))
                    sp = m.target_head_tilt(rr)
                    if sp > 0:
                        poses += [((x, y, z), rot_tilt(az, sp)) for az in range(0, 360, 30)]
        dk = m.raw["docks"]
        for t in m.raw["tools"]:
            d = t.get("dock")
            if not d:          # v24: T4 and T5 have no dock of their own
                continue
            for dy in (0.0, 13.0, 26.0, float(dk["safe_dx"])):
                poses.append(((d["x"], d["y"] + dy, d["z_tip"] - 2.0), np.eye(3)))
        return poses

    def cone_axes(self):
        """Axes of the smallest cones containing all arm directions of the design poses
        (effector frame and carriage/world frame), like kin5.min_cone."""
        if self._cones is None:
            armE = [[] for _ in range(6)]
            armC = [[] for _ in range(6)]
            for tcp, R in self.design_poses():
                k = self.ik(tcp, R)
                for j in range(6):
                    armE[j].append(R.T @ k.arm[j])
                    armC[j].append(k.arm[j])
            axE = [min_cone(np.array(a)) for a in armE]
            axC = [min_cone(np.array(a)) for a in armC]
            self._cones = dict(axE=np.array([a for a, _ in axE]), axC=np.array([a for a, _ in axC]),
                               coneE=[c for _, c in axE], coneC=[c for _, c in axC])
        return self._cones

    def joint_angles(self, k: HeadIK):
        c = self.cone_axes()
        e = np.array([angle_between(k.R.T @ k.arm[j], c["axE"][j]) for j in range(6)])
        w = np.array([angle_between(k.arm[j], c["axC"][j]) for j in range(6)])
        return e, w


def min_cone(V: np.ndarray, iters: int = 400):
    a = V.mean(0)
    a /= np.linalg.norm(a)
    for _ in range(iters):
        i = int(np.argmin(V @ a))
        a = a + 0.02 * (V[i] - a)
        a /= np.linalg.norm(a)
    return a, math.degrees(math.acos(float(np.clip((V @ a).min(), -1, 1))))


# ====================================================================== bed (3-PRS)
@dataclass
class BedPose:
    ok: bool
    R: np.ndarray               # bed frame -> world rotation
    p: np.ndarray               # bed origin in world
    a: float                    # requested bed angles
    b: float
    tilt: float
    az: float
    heave: float
    yaw: float                  # parasitic yaw, deg
    star: np.ndarray            # star joint centres, world (3x3)
    pivot: np.ndarray           # slider pivot points, world (3x3)
    slider: np.ndarray          # pivot height relative to the flat bed (3)
    lean: np.ndarray            # strut lean, deg (3)
    reasons: list = field(default_factory=list)

    @property
    def T(self) -> np.ndarray:
        T = np.eye(4)
        T[:3, :3] = self.R
        T[:3, 3] = self.p
        return T


class Bed3PRS:
    def __init__(self, m: Machine):
        self.m = m
        self.u = np.array([[math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0] for a in m.bed_tower_angles])
        self.t = np.array([[-u[1], u[0], 0.0] for u in self.u])
        self.sP = m.bed_rs * self.u + np.array([0.0, 0.0, m.bed_zs])
        self.names = ["A", "B", "C"]
        flat = self._solve(0.0, 0.0, 0.0)
        self.pivot_flat = flat[3][:, 2].copy()

    def _solve(self, az, tilt, heave):
        Rt = rot_tilt(az, tilt)

        def f(x):
            R = Rt @ rot_z(math.degrees(x[2]))
            p = np.array([x[0], x[1], heave])
            S = (R @ self.sP.T).T + p
            return np.einsum("ij,ij->i", S, self.t), S, R, p

        x = np.zeros(3)
        for _ in range(40):
            f0 = f(x)[0]
            if np.max(np.abs(f0)) < 1e-11:
                break
            Jm = np.zeros((3, 3))
            for i in range(3):
                d = np.zeros(3)
                d[i] = 1e-6
                Jm[:, i] = (f(x + d)[0] - f0) / 1e-6
            x = x - np.linalg.solve(Jm, f0)
        _, S, R, p = f(x)
        dr = np.einsum("ij,ij->i", S, self.u) - self.m.bed_rr
        ok = bool(np.all(np.abs(dr) < self.m.bed_ls))
        drc = np.clip(dr, -self.m.bed_ls, self.m.bed_ls)
        zh = S[:, 2] - np.sqrt(self.m.bed_ls ** 2 - drc ** 2)
        pivot = self.m.bed_rr * self.u + np.outer(zh, EZ)
        lean = np.degrees(np.arcsin(drc / self.m.bed_ls))
        return R, p, S, pivot, lean, math.degrees(x[2]), ok

    def pose(self, a: float = 0.0, b: float = 0.0, heave: float = 0.0) -> BedPose:
        n = bed_normal(a, b)
        az, tilt = normal_to_az_tilt(n)
        R, p, S, pivot, lean, yaw, ok = self._solve(az, tilt, heave)
        slider = pivot[:, 2] - self.pivot_flat
        reasons = []
        m = self.m
        if not ok:
            reasons.append("bed: strut cannot reach the star joint")
        if tilt > m.bed_tilt_max + 1e-9:
            reasons.append(f"bed: tilt {tilt:.2f} > {m.bed_tilt_max:.1f} deg")
        if np.any(slider < m.bed_stroke[0] - 1e-9) or np.any(slider > m.bed_stroke[1] + 1e-9):
            reasons.append(f"bed: slider stroke {np.round(slider, 1).tolist()} outside {list(m.bed_stroke)}")
        if np.any(lean < m.bed_lean[0]) or np.any(lean > m.bed_lean[1]):
            reasons.append(f"bed: strut lean {np.round(lean, 1).tolist()} outside {list(m.bed_lean)}")
        return BedPose(not reasons, R, p, a, b, tilt, az, heave, yaw, S, pivot, slider, lean, reasons)

    def jacobian(self, a, b, heave, eps=1e-4) -> np.ndarray:
        """d slider / d (heave mm, a deg, b deg)  (3x3)."""
        q0 = self.pose(a, b, heave).slider
        J = np.zeros((3, 3))
        for i, d in enumerate(np.eye(3) * eps):
            J[:, i] = (self.pose(a + d[1], b + d[2], heave + d[0]).slider - q0) / eps
        return J

    def fk(self, slider, guess=(0.0, 0.0, 0.0), it_max=40):
        """Slider positions (relative to flat) -> (a, b, heave)."""
        x = np.array([guess[2], guess[0], guess[1]], float)   # heave, a, b
        target = np.asarray(slider, float)
        for _ in range(it_max):
            r = self.pose(x[1], x[2], x[0]).slider - target
            if np.max(np.abs(r)) < 1e-9:
                break
            x = x - np.linalg.solve(self.jacobian(x[1], x[2], x[0]), r)
        return float(x[1]), float(x[2]), float(x[0])


# ====================================================================== whole machine state (RTCP)
@dataclass
class MachineState:
    bed: BedPose
    head: HeadIK
    tool: int
    tcp_world: np.ndarray       # nozzle tip of the active tool, world
    axis_world: np.ndarray      # tool axis (up), world
    head_tilt: float            # angle of the tool axis to world z, deg


class Kinematics:
    """Joins head and bed: bed coordinates -> world -> carriage heights (RTCP)."""

    def __init__(self, m: Machine):
        self.m = m
        self.hexa = Hexapod(m)
        self.bed = Bed3PRS(m)

    def state(self, point_bed, normal_bed=(0.0, 0.0, 1.0), bed_angles=(0.0, 0.0), tool: int = 3,
              bed_heave: float = 0.0, head_yaw: float = 0.0) -> MachineState:
        bp = self.bed.pose(bed_angles[0], bed_angles[1], bed_heave)
        P = bp.p + bp.R @ np.asarray(point_bed, float)
        n = bp.R @ np.asarray(normal_bed, float)
        n = n / np.linalg.norm(n)
        Rh = rot_from_z(n, head_yaw)
        off = self.m.tool_offsets.get(int(tool), np.zeros(3))
        tcp_ref = P - Rh @ off
        hk = self.hexa.ik(tcp_ref, Rh)
        return MachineState(bp, hk, int(tool), P, n, angle_between(n, EZ))

    def world_to_bed(self, p_world, bed_angles=(0.0, 0.0), heave=0.0):
        bp = self.bed.pose(bed_angles[0], bed_angles[1], heave)
        return bp.R.T @ (np.asarray(p_world, float) - bp.p)

    def bed_to_world(self, p_bed, bed_angles=(0.0, 0.0), heave=0.0):
        bp = self.bed.pose(bed_angles[0], bed_angles[1], heave)
        return bp.p + bp.R @ np.asarray(p_bed, float)
