# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - load studies over the build volume (comparison with the CAD study DYNAMIK_v12) (DT2).
"""Studies with the inverse dynamics.

- arm_load_study: arm forces at rest, per m/s^2 horizontal acceleration and per N lateral force at the
  nozzle over a grid of poses (same quantities as dyn12.arm_loads / kraft12.loads of the CAD study).
- accel_limit / speed_limit: largest acceleration (at a given speed) and largest speed (at a given
  acceleration) of the head before a delta motor exceeds its torque curve with the safety factor
  (same criterion as dyn12.feasible). Uses that the torque is affine in the acceleration.
- dyn12_setup: model with the assumptions of DYNAMIK_v12 (point-mass head 1.57 kg, COM (40/0/147) in the
  v5 head frame = (0/40/147) world-oriented, massless arms, carriage 0.385 kg incl. half arm and belt,
  GT2 pulley, friction 3 N) to check that the twin reproduces the study before using the CAD masses.
"""
from __future__ import annotations

import copy
import math

import numpy as np

from .geometry import reference_state
from .massprops import Body, MassModel

DIRS = [np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0]) for a in range(0, 360, 15)]


def grid(rmax: float = 210.0, zs=(0.3, 250.0, 500.0), step: float = 35.0):
    """dyn12.grid: centre + rings every 35 mm, 12 azimuths, three heights."""
    P = [(0.0, 0.0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a)))
                        for r in np.arange(step, rmax + 1, step) for a in range(0, 360, 30)]
    return [(x, y, z) for z in zs for (x, y) in P]


def point_mass_head(dyn, mass: float, com_head, carriage_mass: float | None = None, arm_mass: float = 0.0) -> MassModel:
    """Mass model with a point-mass head (com_head relative to the nozzle tip, world-oriented head frame)."""
    ref = reference_state(dyn.kin)
    bodies = {k: copy.copy(v) for k, v in dyn.mass.bodies.items()}
    bodies["head"] = Body("head", mass, ref.head.tcp + np.asarray(com_head, float), np.zeros((3, 3)))
    for n in dyn.m.arm_names:
        if arm_mass <= 0:
            bodies[f"arm_{n}"] = Body(f"arm_{n}", 0.0, np.zeros(3), np.zeros((3, 3)))
        if carriage_mass is not None:
            old = bodies.get(f"carriage_{n}")
            bodies[f"carriage_{n}"] = Body(f"carriage_{n}", carriage_mass, old.com if old else np.zeros(3), np.zeros((3, 3)))
    return MassModel(bodies, dict(dyn.mass.source, variant=f"point-mass head {mass} kg"))


def with_masses(dyn, masses: MassModel):
    """Copy of a Dynamics object with another mass model (drive data unchanged)."""
    d = copy.copy(dyn)
    d.mass = masses
    d.arms = d._arm_params()
    return d


def dyn12_setup(dyn):
    """Dynamics with the assumptions of DYNAMIK_v12 (dyn12.py: MASS, COM, M_CAR, F_FRIC, MOTORS[60 mm], GT2 20 teeth)."""
    m_eff = 0.547 + 0.281 + 0.300 + 0.030 + 0.062 + 0.062 + 0.012 + 0.127 + 0.150      # dyn12.MASS
    m_car = 0.197 + 0.100 + 0.007 + 0.010 + 0.010 + 0.021 + 0.040                      # dyn12.M_CAR
    d = with_masses(dyn, point_mass_head(dyn, m_eff, (0.0, 40.0, 147.0), m_car))
    teeth, T, I, L, J = 20, 0.83, 2.0, 3.3e-3, 120e-7                                 # GT2 20 Z, NEMA 17 60 mm
    r = teeth * 2.0 / (2 * math.pi) * 1e-3
    Jr = J + 2 * 0.5 * (0.004 * teeth / 20.0) * r ** 2 * (teeth / 20.0)               # dyn12.feasible
    d.delta = dict(dyn.delta, T_hold=T, T_dyn=0.7 * T, n_corner=48.0 / (2 * L * I * 200.0), travel=teeth * 2.0e-3,
                   J=Jr, belt_mass=0.0, friction=3.0)
    d.sf = 2.0
    return d, {"m_eff": m_eff, "m_car": m_car}


# ---------------------------------------------------------------------- arm loads
def arm_load_study(dyn, points, tilt_fn=None, tilt_az=range(0, 360, 45)) -> dict:
    """Arm tension (N, + tension) at rest, increase per m/s^2 horizontal (worst direction) and per N lateral nozzle
    force, over the poses. tilt_fn(r) -> head tilt (deg) as in kin12.spec; poses with tilt 0 are skipped then."""
    from .transforms import EZ, rot_tilt

    rest, per_acc, per_force, rows = [], [], [], []
    for p in points:
        r = math.hypot(p[0], p[1])
        normals = [EZ] if tilt_fn is None else [rot_tilt(az, tilt_fn(r)) @ EZ for az in tilt_az if tilt_fn(r) > 0]
        for n in normals:
            st = dyn.kin.state(p, n)
            if not st.head.ok:
                continue
            P = np.asarray(p, float)
            cfg0 = (lambda s, P=P, n=n: (P, n, (0.0, 0.0)))
            kd = dyn.kin_derivs(cfg0, 0.0, 3)
            if not kd.ok:
                continue
            f0 = dyn.solve_head(kd, 0.0, 0.0)
            t0 = np.minimum(f0["arm_tension_carriage"], f0["arm_tension_effector"])
            tmax0 = np.maximum(f0["arm_tension_carriage"], f0["arm_tension_effector"])
            ka = np.zeros(6)
            for dvec in (np.array([1.0, 0, 0]), np.array([0, 1.0, 0])):
                cfg = (lambda s, P=P, n=n, dvec=dvec: (P + s * dvec, n, (0.0, 0.0)))
                kdd = dyn.kin_derivs(cfg, 0.0, 3)
                fa = dyn.solve_head(kdd, 0.0, 1000.0)                    # 1 m/s^2
                ka = np.hypot(ka, fa["arm_tension_carriage"] - f0["arm_tension_carriage"])
            kn = np.zeros(6)
            for dvec in DIRS:
                ff = dyn.solve_head(kd, 0.0, 0.0, nozzle_force=dvec)       # 1 N at the nozzle
                kn = np.maximum(kn, np.abs(ff["arm_tension_carriage"] - f0["arm_tension_carriage"]))
            rest.append(tmax0.max())
            per_acc.append(ka.max())
            per_force.append(kn.max())
            rows.append({"p": p, "n": np.round(n, 4).tolist(), "rest_max": float(tmax0.max()), "rest_min": float(t0.min()),
                         "per_ms2": float(ka.max()), "per_N": float(kn.max())})
    return {"rest_max_N": float(max(rest)), "rest_min_N": float(min(r["rest_min"] for r in rows)),
            "per_ms2_N": float(max(per_acc)), "per_N_nozzle": float(max(per_force)), "poses": len(rows), "rows": rows}


# ---------------------------------------------------------------------- motor limits (head)
def _pre(dyn, points, dirs):
    pre = []
    for p in points:
        P = np.asarray(p, float)
        for dvec in dirs:
            kd = dyn.kin_derivs(lambda s, P=P, dvec=dvec: (P + s * dvec, np.array([0, 0, 1.0]), (0.0, 0.0)), 0.0, 3)
            if kd.ok:
                pre.append(kd)
    return pre


def accel_limit(dyn, points, v: float = 50.0, dirs=DIRS, pre=None) -> float:
    """Largest horizontal acceleration (mm/s^2, both signs) at speed v (mm/s) over all poses/directions."""
    pre = pre if pre is not None else _pre(dyn, points, dirs)
    a_max = math.inf
    for kd in pre:
        r0 = dyn.solve_head(kd, v, 0.0)
        r1 = dyn.solve_head(kd, v, 1.0)
        C = r0["torque_available"] / dyn.sf
        t0, t1 = r0["motor_torque"], r1["motor_torque"] - r0["motor_torque"]
        lim = np.where(np.abs(t1) > 1e-15, (C - np.abs(t0)) / np.maximum(np.abs(t1), 1e-15), math.inf)
        a_max = min(a_max, float(lim.min()))
    return max(a_max, 0.0)


def speed_limit(dyn, points, a: float, dirs=DIRS, pre=None, v_lo: float = 20.0, v_hi: float = 3000.0, it: int = 11) -> float:
    """Largest speed (mm/s) at acceleration a (mm/s^2, both signs) - bisection like dyn12.vmax."""
    pre = pre if pre is not None else _pre(dyn, points, dirs)

    def ok(v):
        for kd in pre:
            for sg in (1.0, -1.0):
                r = dyn.solve_head(kd, v, sg * a)
                if np.any(r["utilisation"] > 1.0):
                    return False
        return True

    if not ok(v_lo):
        return 0.0
    if ok(v_hi):
        return v_hi
    lo, hi = v_lo, v_hi
    for _ in range(it):
        mid = 0.5 * (lo + hi)
        if ok(mid):
            lo = mid
        else:
            hi = mid
    return lo


def transmission_ratio(dyn, points, dirs=DIRS) -> float:
    """Largest carriage speed per TCP speed (dyn12 'Uebersetzung')."""
    out = 0.0
    for kd in _pre(dyn, points, dirs):
        out = max(out, float(np.abs(kd.q["zc"][1]).max()))
    return out
