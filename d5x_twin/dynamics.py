# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - rigid-body inverse dynamics of head (hexapod) and bed (3-PRS) (DT2).
"""Inverse dynamics.

Model (all bodies rigid, mass properties from the CAD, see massprops.py):

Head side
- head (effector with INDX, CFK plate, supply share), 6 arms, 6 carriages, belts, pulleys, motors.
- Each arm is a rigid rod with a spherical joint at both ends (cross joint + rotation bearing of the arm,
  UMBAU option C): its spin about its own axis is free and its axial inertia is neglected. For a given
  axial force f_j at the carriage joint the transverse joint forces follow from the moment balance of the
  rod about the effector joint; the 6 axial forces follow from Newton-Euler of the head (6 x 6 system,
  same matrix as the statics in DYNAMIK_v12 / kraft12).
- Carriage: vertical guide, belt force F = m_c (a + g) + F_joint,z + friction sign(v).
- Motor: torque = (F + m_belt a) r + (J_rotor + J_pulleys) a / r, r = travel_per_rev / 2 pi.
Bed side
- bed plate assembly (+ optional payload), 3 struts (revolute joint at the slider, axis tangential,
  cross joint ~ spherical at the star), 3 sliders on ball screws.
- Force from strut i on the bed: F_i = f_i d_i + c_i t_i + n_i w_i (d strut axis, t revolute axis,
  w = t x d). n_i follows from the moment balance of the strut about its revolute axis (zero for a
  massless strut, which gives exactly DT1's bom.leg_forces); f_i, c_i from Newton-Euler of the bed.
- Slider: screw force F = m_s (a + g) + F_pivot,z + friction sign(v);
  motor torque = F lead / (2 pi eta) + (J_rotor + J_screw + J_coupling) a 2 pi / lead (conservative:
  efficiency always applied as a loss, like DT1 bom.py).
Motor check (model of bom.py / DYNAMIK_v12): available torque 0.7 x holding torque up to the corner speed
n_c = U / (2 L I steps), above it ~ 1/n; utilisation = |torque| x safety factor / available torque.

Velocities and accelerations come from the motion plan: every quantity X(s) along a move is
differentiated numerically in the path parameter s (central differences, step h), then
dX/dt = X' ds/dt and d2X/dt2 = X'' (ds/dt)^2 + X' d2s/dt2 (exact chain rule, no time differencing).
Units inside: SI (m, kg, s, N); geometry in mm is converted.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .geometry import reference_state
from .massprops import MassModel, load_mass_model

G = 9.81
GV = np.array([0.0, 0.0, -G])


def _cross(a, b) -> np.ndarray:
    """Cross product of two 3-vectors (np.cross is slow for single vectors)."""
    return np.array([a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]])


def _dyn_transforms(ref, st) -> dict:
    """Transforms of the bodies the dynamics needs as rigid bodies (head, bed, struts); arms, carriages
    and sliders are handled through their joint points."""
    from .transforms import minimal_rotation

    T = {}
    Rh = st.head.R @ ref.head.R.T
    T["head"] = (Rh, st.head.tcp - Rh @ ref.head.tcp)
    T["bed"] = (st.bed.R, st.bed.p)
    for i, X in enumerate("ABC"):
        Rs = minimal_rotation(ref.bed.star[i] - ref.bed.pivot[i], st.bed.star[i] - st.bed.pivot[i])
        T[f"strut_{X}"] = (Rs, st.bed.pivot[i] - Rs @ ref.bed.pivot[i])
    return T


def _vee_skew(M: np.ndarray) -> np.ndarray:
    S = 0.5 * (M - M.T)
    return np.array([S[2, 1], S[0, 2], S[1, 0]])


def motor_available_torque(T_dyn: float, n_corner: float, n: np.ndarray) -> np.ndarray:
    n = np.abs(np.asarray(n, float))
    return T_dyn * np.minimum(1.0, n_corner / np.maximum(n, 1e-12))


@dataclass
class KinDeriv:
    """Machine configuration at s and its first/second derivative with respect to s."""
    st: object                    # MachineState at s
    T: dict                       # body -> (R, R', R'', t, t', t'') (mm)
    q: dict                       # joint arrays -> (X, X', X'') (mm)
    ok: bool


class Dynamics:
    def __init__(self, kin, masses: MassModel | None = None, cache=None, h: float = 0.02):
        self.kin = kin
        self.m = kin.m
        self.mass = masses if masses is not None else load_mass_model(kin.m, cache)
        self.ref = reference_state(kin)
        self.h = h
        dyn = kin.m.dynamics
        self.sf = float(dyn.get("safety_factor", 2.0))
        self.dyn_factor = float((dyn.get("motor_model") or {}).get("dynamic_factor", 0.7))
        self.delta = self._drive("delta")
        self.bed = None if kin.m.bed_fixed else self._drive("bed")   # fixed bed: no bed drive
        self.arms = self._arm_params()
        arm = dyn.get("arm") or {}
        do, di = float(arm.get("tube_outer_diameter", 10.0)), float(arm.get("tube_inner_diameter", 8.0))
        Iz = math.pi * (do ** 4 - di ** 4) / 64.0                                  # mm^4
        Lk = float(arm.get("buckling_length", self.m.L))
        self.arm_buckling_N = math.pi ** 2 * float(arm.get("youngs_modulus", 110000.0)) * Iz / Lk ** 2

    # ------------------------------------------------------------------ parameters
    def _drive(self, kind: str) -> dict:
        drv = self.m.drives[kind]
        ext = self.m.dynamics.get(kind) or {}
        from .bom import MOTOR_DEFAULTS

        T0 = float(drv["holding_torque"])
        I = float(drv.get("rated_current", 1.5))
        U = float(drv.get("supply_voltage", 24.0))
        L = float(ext.get("inductance", MOTOR_DEFAULTS["inductance_mH"][kind] * 1e-3))
        spr = int(drv.get("full_steps_per_rev", 200))
        travel = float(drv["travel_per_rev"]) * 1e-3                                # m per rev
        J = float(ext.get("rotor_inertia", MOTOR_DEFAULTS["rotor_inertia_kgm2"][kind]))
        if kind == "delta":
            J += float(ext.get("pulley_inertia", 0.0))
            belt = float(ext.get("belt_mass_per_m", 0.0)) * float(ext.get("belt_length", 0.0))
        else:
            J += float(ext.get("screw_inertia", 0.0)) + float(ext.get("coupling_inertia", 0.0))
            belt = 0.0
        return {"T_hold": T0, "T_dyn": self.dyn_factor * T0, "n_corner": U / (2.0 * L * I * spr), "travel": travel,
                "J": J, "belt_mass": belt, "friction": float(ext.get("friction", 0.0)),
                "eta": float(ext.get("screw_efficiency", 0.9)),
                "belt_force_max": float(ext["belt_force_max"]) if "belt_force_max" in ext else None}

    def _arm_params(self) -> list[dict]:
        out = []
        r = self.ref.head
        for j, n in enumerate(self.m.arm_names):
            b = self.mass.bodies.get(f"arm_{n}")
            A, C = r.Bw[j], r.top[j]
            L = float(np.linalg.norm(C - A))
            u = (C - A) / L
            if b is None or b.mass <= 0:
                out.append({"m": 0.0, "sG": 0.0, "Ip": 0.0, "offset_mm": 0.0})
                continue
            sG = float((b.com - A) @ u)
            off = float(np.linalg.norm(b.com - A - sG * u))
            e1 = _cross(u, [1.0, 0.0, 0.0] if abs(u[0]) < 0.9 else [0.0, 1.0, 0.0])
            e1 /= np.linalg.norm(e1)
            e2 = _cross(u, e1)
            Ip = 0.5 * float(e1 @ b.inertia @ e1 + e2 @ b.inertia @ e2) * 1e-6     # kg m^2
            out.append({"m": b.mass, "sG": sG * 1e-3, "Ip": Ip, "offset_mm": off})
        return out

    # ------------------------------------------------------------------ kinematic derivatives
    def kin_derivs(self, cfg, s: float, tool: int = 3, h: float | None = None) -> KinDeriv:
        """cfg(s) -> (point_bed, normal_bed, bed_angles). Central differences with step h in s."""
        h = self.h if h is None else h
        sts = [self.kin.state(*cfg(s + k * h), tool=tool) for k in (-1, 0, 1)]
        ok = all(x.head.ok for x in sts)
        Ts = [_dyn_transforms(self.ref, x) for x in sts]
        T = {}
        for name in Ts[1]:
            (Rm, tm), (R0, t0), (Rp, tp) = Ts[0][name], Ts[1][name], Ts[2][name]
            T[name] = (R0, (Rp - Rm) / (2 * h), (Rp - 2 * R0 + Rm) / h ** 2, t0, (tp - tm) / (2 * h), (tp - 2 * t0 + tm) / h ** 2)
        q = {}
        for key, get in (("zc", lambda x: x.head.zc), ("slider", lambda x: x.bed.slider), ("Bw", lambda x: x.head.Bw),
                         ("top", lambda x: x.head.top), ("star", lambda x: x.bed.star), ("pivot", lambda x: x.bed.pivot),
                         ("tcp", lambda x: x.tcp_world)):
            xm, x0, xp = (np.asarray(get(x), float) for x in sts)
            q[key] = (x0, (xp - xm) / (2 * h), (xp - 2 * x0 + xm) / h ** 2)
        return KinDeriv(sts[1], T, q, ok)

    @staticmethod
    def _rate(X, sd, sdd, scale=1e-3):
        x0, x1, x2 = X
        return x0 * scale, x1 * sd * scale, (x2 * sd * sd + x1 * sdd) * scale

    def body_motion(self, kd: KinDeriv, name: str, com_ref, inertia_ref, sd: float, sdd: float):
        """(com [m], v [m/s], a [m/s^2], omega, alpha [rad/s, rad/s^2], I_world [kg m^2]) of a rigid body."""
        R, R1, R2, t, t1, t2 = kd.T[name]
        c = np.asarray(com_ref, float)
        x0, x1, x2 = R @ c + t, R1 @ c + t1, R2 @ c + t2
        W = _vee_skew(R1 @ R.T)
        W1 = _vee_skew(R2 @ R.T)
        I = R @ (np.asarray(inertia_ref, float) * 1e-6) @ R.T
        return (x0 * 1e-3, x1 * sd * 1e-3, (x2 * sd * sd + x1 * sdd) * 1e-3, W * sd, W1 * sd * sd + W * sdd, I)

    # ------------------------------------------------------------------ head
    def solve_head(self, kd: KinDeriv, sd: float, sdd: float, nozzle_force=None) -> dict:
        mb = self.mass.bodies["head"]
        c, v_c, a_c, w, al, I = self.body_motion(kd, "head", mb.com, mb.inertia, sd, sdd)
        F_in = mb.mass * (a_c - GV)
        M_in = I @ al + _cross(w, I @ w)
        P_in = float(F_in @ v_c + w @ M_in)
        if nozzle_force is not None:
            Fe = np.asarray(nozzle_force, float)
            tcp = kd.q["tcp"][0] * 1e-3
            F_in = F_in - Fe
            M_in = M_in - _cross(tcp - c, Fe)
        A6 = np.zeros((6, 6))
        rhs = np.r_[F_in, M_in]
        A, A1, A2 = kd.q["Bw"]
        C, C1, C2 = kd.q["top"]
        rods = []
        for j, ap in enumerate(self.arms):
            pA, vA, aA = self._rate((A[j], A1[j], A2[j]), sd, sdd)
            pC, vC, aC = self._rate((C[j], C1[j], C2[j]), sd, sdd)
            r = pC - pA
            L2 = float(r @ r)
            u = r / math.sqrt(L2)
            m, sG, Ip = ap["m"], ap["sG"], ap["Ip"]
            om = _cross(r, vC - vA) / L2
            alp = _cross(r, aC - aA) / L2
            rG = sG * u
            aG = aA + _cross(alp, rG) + _cross(om, _cross(om, rG))
            vG = vA + _cross(om, rG)
            Mr = Ip * alp + m * _cross(rG, aG - GV)
            FCp = _cross(Mr, r) / L2
            Tj = FCp - m * (aG - GV)
            A6[:3, j] = u
            A6[3:, j] = _cross(pA - c, u)
            rhs[:3] -= Tj
            rhs[3:] -= _cross(pA - c, Tj)
            P_in += float(m * (aG - GV) @ vG + Ip * (om @ alp))
            rods.append((u, FCp, m, aG))
        f = np.linalg.solve(A6, rhs)
        zc, zc1, zc2 = kd.q["zc"]
        vz = zc1 * sd * 1e-3
        az = (zc2 * sd * sd + zc1 * sdd) * 1e-3
        d = self.delta
        t_car, t_eff, F_car, F_eff, belt, rail = (np.zeros(6) for _ in range(6))
        for j, (u, FCp, m, aG) in enumerate(rods):
            FC = f[j] * u + FCp                                   # force of the carriage on the rod
            FA = m * (aG - GV) - FC                               # force of the effector on the rod
            t_car[j] = f[j]
            t_eff[j] = -float(u @ FA)
            F_car[j] = float(np.linalg.norm(FC))
            F_eff[j] = float(np.linalg.norm(FA))
            mc = self.mass.bodies.get(f"carriage_{self.m.arm_names[j]}")
            mcar = mc.mass if mc else 0.0
            P_in += mcar * (az[j] + G) * vz[j]
            sgn = np.sign(vz[j]) if abs(vz[j]) > 1e-9 else np.sign(az[j])
            belt[j] = mcar * (az[j] + G) + FC[2] + d["friction"] * sgn
            rail[j] = float(np.hypot(FC[0], FC[1]))
        if self.m.shared_carriage:
            # v15: both arms of a tower hang on one carriage with one belt and one motor. The carriage body is booked
            # on arm "..1"; the pair then reports the common belt force on both entries.
            for a, b in ((0, 1), (2, 3), (4, 5)):
                sgn = np.sign(vz[a]) if abs(vz[a]) > 1e-9 else np.sign(az[a])
                total = belt[a] + belt[b] - d["friction"] * sgn          # friction only once
                belt[a] = belt[b] = total
                rail[a] = rail[b] = rail[a] + rail[b]
        r_p = d["travel"] / (2 * math.pi)
        torque = (belt + d["belt_mass"] * az) * r_p + d["J"] * az / r_p
        n = np.abs(vz) / d["travel"]
        Tav = motor_available_torque(d["T_dyn"], d["n_corner"], n)
        return {"arm_tension_carriage": t_car, "arm_tension_effector": t_eff, "joint_force_carriage": F_car,
                "joint_force_effector": F_eff, "belt_force": belt, "belt_force_total": belt + d["belt_mass"] * az,
                "rail_force": rail, "carriage_v": vz, "carriage_a": az, "motor_torque": torque, "motor_speed": n,
                "torque_available": Tav, "utilisation": np.abs(torque) * self.sf / Tav, "inertial_power": P_in}

    # ------------------------------------------------------------------ bed
    def solve_bed(self, kd: KinDeriv, sd: float, sdd: float, payload=None, nozzle_force=None) -> dict:
        mb = self.mass.bodies["bed"]
        c, v_c, a_c, w, al, I = self.body_motion(kd, "bed", mb.com, mb.inertia, sd, sdd)
        F_in = mb.mass * (a_c - GV)
        M_in = I @ al + _cross(w, I @ w)
        P_in = float(F_in @ v_c + w @ M_in)
        if payload:
            mp = float(payload["mass"])
            cp_ref = np.asarray(payload.get("com_bed", (0.0, 0.0, 0.0)), float)
            Ip_ref = np.asarray(payload.get("inertia", np.zeros((3, 3))), float)
            cp, vp, ap, _, _, Ip = self.body_motion(kd, "bed", cp_ref, Ip_ref, sd, sdd)
            Fp = mp * (ap - GV)
            F_in = F_in + Fp
            M_in = M_in + Ip @ al + _cross(w, Ip @ w) + _cross(cp - c, Fp)
            P_in += float(Fp @ vp + w @ (Ip @ al))
        if nozzle_force is not None:                             # reaction of the nozzle force on the bed
            Fe = -np.asarray(nozzle_force, float)
            tcp = kd.q["tcp"][0] * 1e-3
            F_in = F_in - Fe
            M_in = M_in - _cross(tcp - c, Fe)
        S, _, _ = kd.q["star"]
        Pv, _, _ = kd.q["pivot"]
        S = S * 1e-3
        Pv = Pv * 1e-3
        tax = self.kin.bed.t
        A6 = np.zeros((6, 6))
        rhs = np.r_[F_in, M_in]
        struts = []
        for i, X in enumerate("ABC"):
            ls = float(np.linalg.norm(S[i] - Pv[i]))
            dvec = (S[i] - Pv[i]) / ls
            t = tax[i]
            wv = _cross(t, dvec)
            sb = self.mass.bodies.get(f"strut_{X}")
            if sb is not None and sb.mass > 0:
                cs, vs, as_, ws, als, Is = self.body_motion(kd, f"strut_{X}", sb.com, sb.inertia, sd, sdd)
                ms = sb.mass
                MdP = Is @ als + _cross(ws, Is @ ws) + _cross(cs - Pv[i], ms * as_)
                n_i = (float(t @ _cross(cs - Pv[i], ms * GV)) - float(t @ MdP)) / ls
                P_in += float(ms * (as_ - GV) @ vs + ws @ (Is @ als))
            else:
                ms, as_, n_i = 0.0, np.zeros(3), 0.0
            A6[:3, i] = dvec
            A6[3:, i] = _cross(S[i] - c, dvec)
            A6[:3, 3 + i] = t
            A6[3:, 3 + i] = _cross(S[i] - c, t)
            rhs[:3] -= n_i * wv
            rhs[3:] -= _cross(S[i] - c, n_i * wv)
            struts.append((dvec, t, wv, n_i, ms, as_))
        x = np.linalg.solve(A6, rhs)
        sl, sl1, sl2 = kd.q["slider"]
        vz = sl1 * sd * 1e-3
        az = (sl2 * sd * sd + sl1 * sdd) * 1e-3
        d = self.bed
        f_ax, f_tan, F_star, F_piv, screw = (np.zeros(3) for _ in range(5))
        for i, (dvec, t, wv, n_i, ms, as_) in enumerate(struts):
            Fi = x[i] * dvec + x[3 + i] * t + n_i * wv               # force of strut i on the bed
            RP = ms * (as_ - GV) + Fi                                  # force of the slider on the strut
            f_ax[i] = x[i]
            f_tan[i] = x[3 + i]
            F_star[i] = float(np.linalg.norm(Fi))
            F_piv[i] = float(np.linalg.norm(RP))
            sb = self.mass.bodies.get(f"slider_{'ABC'[i]}")
            msl = sb.mass if sb else 0.0
            P_in += msl * (az[i] + G) * vz[i]
            sgn = np.sign(vz[i]) if abs(vz[i]) > 1e-9 else np.sign(az[i])
            screw[i] = msl * (az[i] + G) + RP[2] + d["friction"] * sgn
        lead = d["travel"]
        torque = screw * lead / (2 * math.pi * d["eta"]) + d["J"] * az * 2 * math.pi / lead
        n = np.abs(vz) / lead
        Tav = motor_available_torque(d["T_dyn"], d["n_corner"], n)
        return {"strut_force": f_ax, "strut_tangential": f_tan, "star_force": F_star, "pivot_force": F_piv,
                "screw_force": screw, "slider_v": vz, "slider_a": az, "motor_torque": torque, "motor_speed": n,
                "torque_available": Tav, "utilisation": np.abs(torque) * self.sf / Tav, "inertial_power": P_in}

    # ------------------------------------------------------------------ one instant
    def at(self, cfg, s: float, sd: float, sdd: float, tool: int = 3, payload=None, nozzle_force=None,
           parts=("head", "bed")) -> dict:
        kd = self.kin_derivs(cfg, s, tool)
        out = {"ok": kd.ok}                     # ok = head inverse kinematics valid (the bed side is always solvable)
        if "bed" in parts and self.bed is not None:
            out["bed"] = self.solve_bed(kd, sd, sdd, payload, nozzle_force)
        if "head" in parts and kd.ok:
            out["head"] = self.solve_head(kd, sd, sdd, nozzle_force)
        return out

    def static(self, point_bed, normal_bed=(0, 0, 1), bed_angles=(0.0, 0.0), tool: int = 3, payload=None,
               nozzle_force=None) -> dict:
        """Forces at rest in one pose."""
        p, n = np.asarray(point_bed, float), np.asarray(normal_bed, float)
        return self.at(lambda s: (p, n, bed_angles), 0.0, 0.0, 0.0, tool, payload, nozzle_force)

    def violations(self, r: dict) -> list[str]:
        out = []
        if not r.get("ok"):
            return out
        h, b = r.get("head"), r.get("bed")
        if h is not None:
            if np.any(h["utilisation"] > 1.0):
                out.append("motor_delta")
            if np.any(-np.minimum(h["arm_tension_carriage"], h["arm_tension_effector"]) * self.sf > self.arm_buckling_N):
                out.append("arm_buckling")
            bmax = self.delta.get("belt_force_max")
            if bmax and np.any(np.abs(h["belt_force_total"]) * self.sf > bmax):
                out.append("belt_force")
        if b is not None and np.any(b["utilisation"] > 1.0):
            out.append("motor_bed")
        return out

    def info(self) -> dict:
        d = {k: v for k, v in self.delta.items()}
        b = {k: v for k, v in self.bed.items()} if self.bed is not None else None
        return {"mass_source": self.mass.source, "masses": self.mass.totals(), "safety_factor": self.sf,
                "drive_delta": d, "drive_bed": b, "arm_buckling_N": round(self.arm_buckling_N, 1),
                "arm_rod": [{k: (round(v, 6) if isinstance(v, float) else v) for k, v in a.items()} for a in self.arms]}


# ====================================================================== whole path
DYN_CODES = {
    "motor_delta": "Motormoment Delta-Antrieb ueber der Grenze (Sicherheit eingerechnet)",
    "motor_bed": "Motormoment Bettantrieb ueber der Grenze (Sicherheit eingerechnet)",
    "arm_buckling": "Druckkraft im Arm ueber der Knickgrenze / Sicherheit",
    "belt_force": "Riemenkraft ueber der zulaessigen Zugkraft / Sicherheit (ohne Vorspannung)",
}

SERIES_KEYS_HEAD = ("arm_tension_carriage", "arm_tension_effector", "belt_force", "motor_torque", "utilisation", "rail_force")
SERIES_KEYS_BED = ("strut_force", "strut_tangential", "screw_force", "motor_torque", "utilisation")


def run(kin, path: list[dict], opts: dict | None = None, dyn: Dynamics | None = None, payload=None,
        nozzle_force=None, series: bool = True) -> dict:
    """Plan the path like Klipper, then inverse dynamics at every sample (both sides of every phase change)."""
    from .planner import plan as make_plan
    from .reach import Reachability

    o = dict(opts or {})
    dt = float(o.get("dt", 0.02))
    dyn = dyn or Dynamics(kin)
    pl = make_plan(path, kin, o)
    R = Reachability(kin, None, amp_check=False)
    rows = []
    peaks: dict = {}
    viol = {k: 0 for k in ("reach", *DYN_CODES)}
    first: dict = {}

    def peak(key, arr, t):
        a = np.asarray(arr, float)
        mx, mn = float(a.max()), float(a.min())
        p = peaks.setdefault(key, {"max": -math.inf, "t_max": None, "min": math.inf, "t_min": None})
        if mx > p["max"]:
            p["max"], p["t_max"] = mx, t
        if mn < p["min"]:
            p["min"], p["t_min"] = mn, t

    for smp in pl.samples(dt, both_sides=True):
        tool = pl.tool(smp.move)
        cfg = (lambda s, k=smp.move: pl.config(k, s))
        p, n, b = cfg(smp.s)
        chk = R.check_state(kin.state(p, n, b, tool), p, collision=False)
        row = {"t": round(smp.t, 5), "move": smp.move, "line": pl.line(smp.move), "phase": smp.phase,
               "point_bed": np.round(p, 2).tolist(), "bed_angles": [round(b[0], 3), round(b[1], 3)],
               "v": round(smp.sd, 4), "a": round(smp.sdd, 3), "ok": chk.ok, "reasons": [x["code"] for x in chk.reasons]}
        if not chk.ok:
            viol["reach"] += 1
            first.setdefault("reach", smp.t)
            rows.append(row)
            continue
        r = dyn.at(cfg, smp.s, smp.sd, smp.sdd, tool, payload, nozzle_force)
        if not r["ok"]:
            row["ok"] = False
            row["reasons"].append("arm_reach")
            viol["reach"] += 1
            rows.append(row)
            continue
        codes = dyn.violations(r)
        for c in codes:
            viol[c] += 1
            first.setdefault(c, smp.t)
        row["reasons"] += codes
        row["ok"] = row["ok"] and not codes
        h, bd = r["head"], r.get("bed")
        for k in SERIES_KEYS_HEAD:
            peak("head." + k, h[k], smp.t)
        for k in SERIES_KEYS_BED if bd is not None else ():
            peak("bed." + k, bd[k], smp.t)
        if series:
            row["head"] = {k: np.round(h[k], 4).tolist() for k in SERIES_KEYS_HEAD + ("carriage_v", "carriage_a", "motor_speed")}
            if bd is not None:
                row["bed"] = {k: np.round(bd[k], 4).tolist() for k in SERIES_KEYS_BED + ("slider_v", "slider_a", "motor_speed")}
        rows.append(row)
    summary = {k: {kk: (round(vv, 4) if isinstance(vv, float) else vv) for kk, vv in v.items()} for k, v in peaks.items()}
    return {"duration_s": round(pl.duration, 4), "ok": all(v == 0 for v in viol.values()), "violations": viol,
            "first_violation_t": first, "peaks": summary, "codes": DYN_CODES, "model": dyn.info(),
            "plan": pl.to_json(), "samples": rows if series else len(rows)}
