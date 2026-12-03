# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - reachability of points/paths and the head tilt map.
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .kinematics import Kinematics, MachineState
from .transforms import EZ, rot_tilt

# reason codes (stable, used by the HTTP service and the slicer)
REASONS = {
    "build_volume": "Punkt ausserhalb des Bauraums (Zylinder D 420 x 500 in Bettkoordinaten)",
    "bed_tilt": "Bettneigung ueber der Grenze",
    "bed_stroke": "Bettschlitten ausserhalb des Hubs",
    "bed_strut": "Strebenwinkel des Betts ausserhalb der Grenze",
    "bed_singularity": "Bettmechanik nahe einer Singularitaet",
    "angle_representation": "Darstellungs-Singularitaet der Bettwinkel (a nahe +-90 Grad, Gimbal-Lock)",
    "arm_reach": "Arm erreicht den Effektor nicht (Turmgrenze)",
    "arm_angle": "Armwinkel zur Senkrechten zu gross",
    "carriage_stroke": "Wagen ausserhalb des Hubs (Turmgrenze)",
    "joint_effector": "Gelenkgrenze am Kopf (Gelenkkegel)",
    "joint_carriage": "Gelenkgrenze am Wagen (Gelenkkegel)",
    "head_singularity": "Kopfkinematik nahe einer Singularitaet (Fehlerverstaerkung zu gross)",
    "collision": "Kollision",
    "head_tilt": "Kopf ist geneigt, die Maschine haelt ihn aber gerade (I1 head_tilt_enabled = false)",
}


@dataclass
class Reach:
    ok: bool
    reasons: list = field(default_factory=list)      # [{"code", "text", "detail"}]
    state: MachineState | None = None
    metrics: dict = field(default_factory=dict)

    def to_json(self) -> dict:
        s = self.state
        out = {"ok": self.ok, "reasons": self.reasons, "metrics": self.metrics}
        if s is not None:
            out["state"] = {
                "tcp_world": s.tcp_world.round(4).tolist(), "tool_axis_world": s.axis_world.round(6).tolist(),
                "head_tilt": round(s.head_tilt, 4), "carriage_z": s.head.zc.round(4).tolist(),
                "arm_angle": s.head.theta.round(3).tolist(),
                "bed": {"a": s.bed.a, "b": s.bed.b, "tilt": round(s.bed.tilt, 4), "azimuth": round(s.bed.az, 3),
                        "yaw_parasitic": round(s.bed.yaw, 5), "centre_world": s.bed.p.round(4).tolist(),
                        "slider": s.bed.slider.round(4).tolist(), "strut_lean": s.bed.lean.round(3).tolist()},
            }
        return out


class Reachability:
    def __init__(self, kin: Kinematics, scene=None, amp_check: bool = True):
        self.kin = kin
        self.m = kin.m
        self.scene = scene            # optional geometry.Scene for collision checks
        self.amp_check = amp_check

    def _add(self, out, code, detail=""):
        out.append({"code": code, "text": REASONS[code], "detail": detail})

    def check_state(self, st: MachineState, point_bed=None, collision: bool | None = None, printed_part=None) -> Reach:
        m = self.m
        rs: list = []
        met: dict = {}
        if point_bed is not None:
            p = np.asarray(point_bed, float)
            r = math.hypot(p[0], p[1])
            if r > m.vol_r + 1e-9 or p[2] < -1e-9 or p[2] > m.vol_h + 1e-9:
                self._add(rs, "build_volume", f"r={r:.1f}, h={p[2]:.1f}")
        if not m.head_tilt_enabled and st.head_tilt > 0.01:
            self._add(rs, "head_tilt", f"{st.head_tilt:.2f} deg")
        b = st.bed
        if abs(abs(b.a) - 90.0) < 1.0:
            self._add(rs, "angle_representation", f"a={b.a:.2f}")
        for txt in b.reasons:
            code = "bed_tilt" if "tilt" in txt else "bed_stroke" if "stroke" in txt else "bed_strut"
            self._add(rs, code, txt)
        Jb = self.kin.bed.jacobian(b.a, b.b, b.heave)
        cb = float(np.linalg.cond(Jb))
        met["bed_condition"] = cb
        if cb > 1e3:
            self._add(rs, "bed_singularity", f"cond={cb:.0f}")
        h = st.head
        if not h.ok:
            self._add(rs, "arm_reach", "")
        if np.any(h.theta > m.theta_max):
            j = int(np.argmax(h.theta))
            self._add(rs, "arm_angle", f"{self.m.arm_names[j]}: {h.theta[j]:.1f} > {m.theta_max:.0f} deg")
        if np.any(h.zc < m.zc_min) or np.any(h.zc > m.zc_max):
            self._add(rs, "carriage_stroke", f"z={np.round(h.zc, 1).tolist()} not in [{m.zc_min}, {m.zc_max}]")
        e, c = self.kin.hexa.joint_angles(h)
        met["joint_effector_max"] = float(e.max())
        met["joint_carriage_max"] = float(c.max())
        if e.max() > m.cone_eff:
            j = int(np.argmax(e))
            self._add(rs, "joint_effector", f"{m.arm_names[j]}: {e[j]:.1f} > {m.cone_eff:.0f} deg")
        if c.max() > m.cone_car:
            j = int(np.argmax(c))
            self._add(rs, "joint_carriage", f"{m.arm_names[j]}: {c[j]:.1f} > {m.cone_car:.0f} deg")
        if self.amp_check and h.ok:
            a = self.kin.hexa.amplification(h.tcp, h.R)
            met["error_amplification"] = a["worst"]
            if a["worst"] > m.amp_max:
                self._add(rs, "head_singularity", f"amplification {a['worst']:.1f} > {m.amp_max:.0f}")
        use_col = (self.scene is not None) if collision is None else (collision and self.scene is not None)
        if use_col and h.ok:
            col = self.scene.check(st, printed_part=printed_part)
            met["collision_pairs"] = col["pairs"]
            met["min_distance"] = col.get("min_distance")
            if col["pairs"]:
                self._add(rs, "collision", "; ".join(f"{p['a']} / {p['b']}" for p in col["pairs"][:6]))
        return Reach(not rs, rs, st, met)

    def reachable(self, point_bed, normal_bed=(0, 0, 1), bed_angles=(0.0, 0.0), tool: int = 3,
                  bed_heave: float = 0.0, head_yaw: float = 0.0, collision: bool | None = None, printed_part=None) -> Reach:
        st = self.kin.state(point_bed, normal_bed, bed_angles, tool, bed_heave, head_yaw)
        return self.check_state(st, point_bed, collision, printed_part)

    def reachable_path(self, points_bed, normals_bed=None, bed_angles=None, tool: int = 3, step: float = 1.0,
                       collision: bool | None = None, printed_part=None, stop_at_first: bool = False) -> dict:
        """Check a polyline in bed coordinates. normals/bed_angles: one per waypoint or one for all.
        Samples every `step` mm (and at least every 1 deg of normal/bed change)."""
        P = np.asarray(points_bed, float)
        n = len(P)
        N = np.tile(EZ, (n, 1)) if normals_bed is None else np.asarray(normals_bed, float).reshape(-1, 3)
        if len(N) == 1:
            N = np.tile(N[0], (n, 1))
        A = np.zeros((n, 2)) if bed_angles is None else np.asarray(bed_angles, float).reshape(-1, 2)
        if len(A) == 1:
            A = np.tile(A[0], (n, 1))
        fails, samples = [], 0
        for i in range(max(n - 1, 1)):
            p0, p1 = P[i], P[min(i + 1, n - 1)]
            n0, n1 = N[i] / np.linalg.norm(N[i]), N[min(i + 1, n - 1)] / np.linalg.norm(N[min(i + 1, n - 1)])
            a0, a1 = A[i], A[min(i + 1, n - 1)]
            ang = math.degrees(math.acos(float(np.clip(n0 @ n1, -1, 1))))
            k = max(1, int(math.ceil(max(np.linalg.norm(p1 - p0) / step, ang, float(np.abs(a1 - a0).max())))))
            for s in np.linspace(0.0, 1.0, k + 1)[(1 if i > 0 else 0):]:
                pt = p0 + (p1 - p0) * s
                nv = n0 + (n1 - n0) * s
                nv = nv / np.linalg.norm(nv)
                ba = a0 + (a1 - a0) * s
                r = self.reachable(pt, nv, (float(ba[0]), float(ba[1])), tool, collision=collision, printed_part=printed_part)
                samples += 1
                if not r.ok:
                    fails.append({"segment": i, "s": float(s), "point_bed": pt.round(4).tolist(), "reasons": r.reasons})
                    if stop_at_first:
                        return {"ok": False, "samples": samples, "failures": fails}
            if n == 1:
                break
        return {"ok": not fails, "samples": samples, "failures": fails}

    # ------------------------------------------------------------------ head tilt map
    def max_head_tilt(self, point_bed, azimuth: float, tool: int = 3, tilt_max: float = 60.0, tol: float = 0.25,
                      collision: bool | None = False) -> float:
        """Largest head tilt (deg) towards `azimuth` at a point on the flat bed (bisection on reachability).
        Assumes reachability is monotonic in tilt along one azimuth (checked coarsely first)."""
        def ok(t):
            n = rot_tilt(azimuth, t) @ EZ
            return self.reachable(point_bed, n, (0.0, 0.0), tool, collision=collision).ok
        if not ok(0.0):
            return -1.0
        lo, hi = 0.0, None
        for t in np.arange(2.5, tilt_max + 1e-9, 2.5):
            if ok(t):
                lo = t
            else:
                hi = t
                break
        if hi is None:
            return tilt_max
        while hi - lo > tol:
            mid = (lo + hi) / 2
            if ok(mid):
                lo = mid
            else:
                hi = mid
        return lo

    def tilt_map(self, radii=(0, 50, 90, 130, 175, 200, 210), heights=(0, 250, 500), az_step=30.0, dir_step=30.0,
                 tool: int = 3, collision: bool | None = False) -> dict:
        rows = []
        for h in heights:
            for r in radii:
                vals = []
                for phi in (np.arange(0, 360, az_step) if r > 0 else [0.0]):
                    p = (r * math.cos(math.radians(phi)), r * math.sin(math.radians(phi)), h)
                    for d in np.arange(0, 360, dir_step):
                        vals.append(self.max_head_tilt(p, float(d), tool, collision=collision))
                v = np.array(vals)
                rows.append({"height": h, "radius": r, "min": float(v.min()), "median": float(np.median(v)), "max": float(v.max()),
                             "target": self.m.target_head_tilt(r)})
        return {"rows": rows, "note": "tilt of the tool axis in every direction, bed flat; kinematic limits" + (" + collision" if collision else "")}
