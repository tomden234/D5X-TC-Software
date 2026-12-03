# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - Klipper-like look-ahead motion planner in bed coordinates (DT2).
"""Motion planner (time planning like Klipper).

Re-implementation of the planning rules of Klipper's toolhead (klippy/toolhead.py, GPL-3.0; algorithm
re-written here, no code copied) for the D5X-TC:

- Every move is a straight line in **bed coordinates** (x, y, z of the nozzle tip in the bed frame) with
  linear interpolation of the bed angles (a, b) and spherical interpolation of the tool axis. The
  velocity profile is trapezoidal along the move ("move_d"); moves without xyz motion are angular moves
  (move_d = largest angle change in deg, velocity in deg/s).
- Per-axis limits like Klipper's kinematic `check_move`: the bed tilt rate/acceleration and the head
  tilt rate/acceleration scale the speed and acceleration of a move with the ratio move_d / angle change
  (as Klipper does for z). Optional joint-space limits (carriage and slider speed) use the largest
  joint-velocity ratio sampled along the move (like the delta kinematics' speed limit near the towers).
- Junction speeds with the square-corner-velocity rule (junction deviation
  jd = scv^2 (sqrt 2 - 1) / max_accel, "approximated centripetal velocity", at most to mid-move) and the
  minimum cruise ratio (smoothed v^2) from Klipper. Junctions between a linear and an angular move stop
  (Klipper does the same between kinematic and extrude-only moves). In addition (twin convention) the
  jump of the angular rates at a junction is limited to `angular_corner_rate` deg/s.
- Look-ahead over the whole path (equivalent to Klipper's final flush; Klipper flushes lazily while
  streaming, which gives the same profile as long as the look-ahead buffer is long enough).

Output: Plan with moves (start/cruise/end velocity, acceleration, phase times) that can be evaluated at
any time, sampled for the simulation and the dynamics (s, ds/dt, d2s/dt2 per sample).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .transforms import rotvec, to_rotvec

EPS_LIN = 1e-9      # mm
EPS_ANG = 1e-7      # deg

DEFAULTS = {
    "max_velocity": 300.0, "max_accel": 3000.0, "square_corner_velocity": 5.0, "minimum_cruise_ratio": 0.5,
    "tilt_rate_max": 8.0, "tilt_accel_max": 80.0, "head_tilt_rate_max": 20.0, "head_tilt_accel_max": 200.0,
    "angular_corner_rate": 1.0, "carriage_speed_max": 1000.0, "slider_speed_max": 50.0,
    "joint_limit_samples": 5,
}
# names used by DT1 simulate() options (kept for backward compatibility)
ALIASES = {"accel": "max_accel", "tilt_rate": "tilt_rate_max", "tilt_accel": "tilt_accel_max", "scv": "square_corner_velocity"}


def planner_limits(machine=None, opts: dict | None = None) -> dict:
    """Limits: package defaults < I1 dynamics.planner < options (DT1 option names are accepted)."""
    lim = dict(DEFAULTS)
    if machine is not None:
        for k, v in (machine.dynamics.get("planner") or {}).items():
            if k in DEFAULTS and isinstance(v, (int, float)) and not isinstance(v, bool):
                lim[k] = float(v)
    for k, v in (opts or {}).items():
        k = ALIASES.get(k, k)
        if k in DEFAULTS and v is not None:
            lim[k] = float(v)
    lim["junction_deviation"] = lim["square_corner_velocity"] ** 2 * (math.sqrt(2.0) - 1.0) / lim["max_accel"]
    return lim


def _unit(v):
    v = np.asarray(v, float)
    n = float(np.linalg.norm(v))
    return v / n if n > 0 else np.array([0.0, 0.0, 1.0])


def slerp(n0, n1, u: float) -> np.ndarray:
    """Spherical interpolation of unit vectors (u may lie slightly outside [0, 1] for finite differences)."""
    w = np.cross(n0, n1)
    s = float(np.linalg.norm(w))
    c = float(np.clip(n0 @ n1, -1.0, 1.0))
    if s < 1e-12:
        return np.asarray(n0, float).copy()
    ang = math.atan2(s, c)
    return rotvec(w / s * ang * u) @ n0


@dataclass
class Move:
    index: int
    p0: np.ndarray
    p1: np.ndarray
    b0: np.ndarray
    b1: np.ndarray
    n0: np.ndarray
    n1: np.ndarray
    tool: int
    line: int | None
    kind: str                       # "linear" (move_d in mm, v in mm/s) or "angular" (deg, deg/s)
    move_d: float
    accel: float
    max_cruise_v2: float
    delta_v2: float = 0.0
    smooth_delta_v2: float = 0.0
    max_start_v2: float = 0.0
    max_smoothed_v2: float = 0.0
    axes_r: np.ndarray = field(default_factory=lambda: np.zeros(3))
    ang_r: np.ndarray = field(default_factory=lambda: np.zeros(5))
    limits: list = field(default_factory=list)       # which limits reduced speed/accel
    segment: int = 0                                  # index of the end waypoint in the input path
    # set by set_junction
    start_v: float = 0.0
    cruise_v: float = 0.0
    end_v: float = 0.0
    accel_t: float = 0.0
    cruise_t: float = 0.0
    decel_t: float = 0.0
    accel_d: float = 0.0
    cruise_d: float = 0.0
    t0: float = 0.0

    @property
    def duration(self) -> float:
        return self.accel_t + self.cruise_t + self.decel_t

    def limit_speed(self, speed: float, accel: float, why: str):
        v2 = speed * speed
        changed = False
        if v2 < self.max_cruise_v2:
            self.max_cruise_v2 = v2
            changed = True
        if accel < self.accel:
            self.accel = accel
            changed = True
        if changed:
            self.limits.append(why)

    def finalize(self, lim: dict):
        self.delta_v2 = 2.0 * self.move_d * self.accel
        base = (getattr(self, "cmd_accel", None) or lim["max_accel"]) if self.kind == "linear" else self.accel
        self.smooth_delta_v2 = min(2.0 * self.move_d * base * (1.0 - lim["minimum_cruise_ratio"]), self.delta_v2)

    # ------------------------------------------------------------------ configuration along the move
    def config(self, s: float):
        """(point_bed, normal_bed, bed_angles) at path parameter s (mm or deg)."""
        u = s / self.move_d if self.move_d > 0 else 0.0
        p = self.p0 + (self.p1 - self.p0) * u
        b = self.b0 + (self.b1 - self.b0) * u
        n = slerp(self.n0, self.n1, u)
        return p, n, (float(b[0]), float(b[1]))

    def set_junction(self, start_v2: float, cruise_v2: float, end_v2: float):
        half_inv_accel = 0.5 / self.accel
        accel_d = (cruise_v2 - start_v2) * half_inv_accel
        decel_d = (cruise_v2 - end_v2) * half_inv_accel
        cruise_d = self.move_d - accel_d - decel_d
        self.start_v = sv = math.sqrt(max(start_v2, 0.0))
        self.cruise_v = cv = math.sqrt(max(cruise_v2, 0.0))
        self.end_v = ev = math.sqrt(max(end_v2, 0.0))
        self.accel_d, self.cruise_d = accel_d, max(cruise_d, 0.0)
        self.accel_t = accel_d / ((sv + cv) * 0.5) if accel_d > 1e-15 else 0.0
        self.cruise_t = cruise_d / cv if cruise_d > 1e-12 and cv > 0 else 0.0
        self.decel_t = decel_d / ((ev + cv) * 0.5) if decel_d > 1e-15 else 0.0

    def eval(self, t: float):
        """(s, ds/dt, d2s/dt2, phase) at local time t in [0, duration]."""
        if t <= self.accel_t:
            return self.start_v * t + 0.5 * self.accel * t * t, self.start_v + self.accel * t, self.accel, "accel"
        t2 = t - self.accel_t
        if t2 <= self.cruise_t:
            return self.accel_d + self.cruise_v * t2, self.cruise_v, 0.0, "cruise"
        t3 = min(t2 - self.cruise_t, self.decel_t)
        return (self.accel_d + self.cruise_d + self.cruise_v * t3 - 0.5 * self.accel * t3 * t3,
                self.cruise_v - self.accel * t3, -self.accel, "decel")

    def phases(self):
        return [(ph, T) for ph, T in (("accel", self.accel_t), ("cruise", self.cruise_t), ("decel", self.decel_t)) if T > 1e-12]

    def to_json(self) -> dict:
        return {"index": self.index, "segment": self.segment, "line": self.line, "kind": self.kind, "move_d": round(self.move_d, 6),
                "start_v": round(self.start_v, 4), "cruise_v": round(self.cruise_v, 4), "end_v": round(self.end_v, 4),
                "accel": round(self.accel, 3), "t0": round(self.t0, 6), "duration": round(self.duration, 6),
                "limits": sorted(set(self.limits))}


@dataclass
class Sample:
    t: float
    move: int            # index into Plan.moves (-1: no motion)
    phase: str
    s: float
    sd: float
    sdd: float


class Plan:
    def __init__(self, moves: list[Move], start: dict, limits: dict):
        self.moves = moves
        self.start = start          # first waypoint (also used if there is no motion)
        self.limits = limits
        t = 0.0
        for mv in moves:
            mv.t0 = t
            t += mv.duration
        self.duration = t

    def config(self, move: int, s: float):
        if move < 0:
            w = self.start
            return np.asarray(w["p"], float), _unit(w.get("n", (0, 0, 1))), tuple(float(x) for x in w.get("bed", (0.0, 0.0)))
        return self.moves[move].config(s)

    def tool(self, move: int) -> int:
        return int(self.start.get("tool", 3)) if move < 0 else self.moves[move].tool

    def line(self, move: int):
        return self.start.get("line") if move < 0 else self.moves[move].line

    def at(self, t: float) -> Sample:
        """Sample at absolute time t."""
        if not self.moves:
            return Sample(0.0, -1, "rest", 0.0, 0.0, 0.0)
        t = min(max(t, 0.0), self.duration)
        lo, hi = 0, len(self.moves) - 1
        while lo < hi:                                   # last move with t0 <= t
            mid = (lo + hi + 1) // 2
            if self.moves[mid].t0 <= t:
                lo = mid
            else:
                hi = mid - 1
        mv = self.moves[lo]
        s, sd, sdd, ph = mv.eval(t - mv.t0)
        return Sample(t, lo, ph, s, sd, sdd)

    def samples(self, dt: float, both_sides: bool = False) -> list[Sample]:
        """Samples every <= dt within each acceleration/cruise/deceleration phase, including the phase ends.
        both_sides=True also adds the start of every phase (same time as the end of the previous phase, but
        with the acceleration of the new phase) so that force jumps are captured."""
        out: list[Sample] = []
        if not self.moves:
            return [Sample(0.0, -1, "rest", 0.0, 0.0, 0.0)]
        for i, mv in enumerate(self.moves):
            tl = 0.0
            for ph, T in mv.phases():
                k = max(1, int(math.ceil(T / dt - 1e-9)))
                first = 0 if (both_sides or not out) else 1
                for j in range(first, k + 1):
                    tt = tl + T * j / k
                    s, sd, sdd, _ = mv.eval(min(tt, mv.duration))
                    if ph == "accel":
                        sdd = mv.accel
                    elif ph == "decel":
                        sdd = -mv.accel
                    else:
                        sdd = 0.0
                    out.append(Sample(mv.t0 + tt, i, ph, s, sd, sdd))
                tl += T
        return out

    def to_json(self) -> dict:
        return {"duration_s": round(self.duration, 6), "moves": [m.to_json() for m in self.moves],
                "limits": {k: v for k, v in self.limits.items()}}


# ====================================================================== planning
def _joint_ratios(kin, mv: Move, k: int):
    """Largest |d joint / ds| of carriages and sliders sampled along the move (mm per mm or per deg)."""
    rc = rs = 0.0
    h = 1e-3 * mv.move_d if mv.move_d > 0 else 1e-3
    for s in np.linspace(0.0, mv.move_d, max(2, k)):
        try:
            p, n, b = mv.config(s - h)
            q0 = kin.state(p, n, b, mv.tool)
            p, n, b = mv.config(s + h)
            q1 = kin.state(p, n, b, mv.tool)
        except Exception:               # unreachable configuration: the reachability check reports it
            continue
        if not (q0.head.ok and q1.head.ok):
            continue
        rc = max(rc, float(np.abs(q1.head.zc - q0.head.zc).max() / (2 * h)))
        rs = max(rs, float(np.abs(q1.bed.slider - q0.bed.slider).max() / (2 * h)))
    return rc, rs


def make_moves(path: list[dict], lim: dict, kin=None) -> list[Move]:
    moves: list[Move] = []
    prev = path[0]
    for i in range(1, len(path)):
        w = path[i]
        p0, p1 = np.asarray(prev["p"], float), np.asarray(w["p"], float)
        b0 = np.asarray(prev.get("bed", (0.0, 0.0)), float)
        b1 = np.asarray(w.get("bed", (0.0, 0.0)), float)
        n0, n1 = _unit(prev.get("n", (0, 0, 1))), _unit(w.get("n", (0, 0, 1)))
        dp = p1 - p0
        L = float(np.linalg.norm(dp))
        db = b1 - b0
        dang_b = float(np.abs(db).max())
        rv = np.degrees(to_rotvec(_rot_between(n0, n1)))
        dang_n = float(np.linalg.norm(rv))
        tool = int(w.get("tool", prev.get("tool", 3)))
        prev = w
        if L > EPS_LIN:
            kind, move_d = "linear", L
            speed = min(float(w.get("f") or lim["max_velocity"]), lim["max_velocity"])
            accel = lim["max_accel"]
            if w.get("a"):                               # acceleration commanded for this move (M204 / SET_VELOCITY_LIMIT)
                accel = min(accel, float(w["a"]))
        elif max(dang_b, dang_n) > EPS_ANG:
            kind, move_d = "angular", max(dang_b, dang_n)
            speed, accel = math.inf, math.inf
        else:
            continue                                     # no motion (e.g. tool change only)
        mv = Move(len(moves), p0, p1, b0, b1, n0, n1, tool, w.get("line"), kind, move_d, accel, speed * speed)
        mv.segment = i
        mv.cmd_accel = accel if kind == "linear" else None
        mv.axes_r = dp / move_d if kind == "linear" else np.zeros(3)
        mv.ang_r = np.r_[db, rv] / move_d
        if dang_b > EPS_ANG:
            r = move_d / dang_b
            mv.limit_speed(lim["tilt_rate_max"] * r, lim["tilt_accel_max"] * r, "bed_tilt_rate")
        if dang_n > EPS_ANG:
            r = move_d / dang_n
            mv.limit_speed(lim["head_tilt_rate_max"] * r, lim["head_tilt_accel_max"] * r, "head_tilt_rate")
        if kin is not None and lim.get("joint_limit_samples", 0) > 0:
            rc, rs = _joint_ratios(kin, mv, int(lim["joint_limit_samples"]))
            if rc > 1e-12:
                mv.limit_speed(lim["carriage_speed_max"] / rc, mv.accel, "carriage_speed")
            if rs > 1e-12:
                mv.limit_speed(lim["slider_speed_max"] / rs, mv.accel, "slider_speed")
        if not math.isfinite(mv.max_cruise_v2) or not math.isfinite(mv.accel):     # angular move without limits
            mv.max_cruise_v2 = min(mv.max_cruise_v2, lim["tilt_rate_max"] ** 2)
            mv.accel = min(mv.accel, lim["tilt_accel_max"])
        mv.finalize(lim)
        moves.append(mv)
    return moves


def _rot_between(n0, n1):
    from .transforms import minimal_rotation

    return minimal_rotation(n0, n1)


def calc_junction(prev: Move, mv: Move, lim: dict):
    """Maximum start velocity^2 of `mv` after `prev` (square corner velocity, minimum cruise ratio)."""
    if prev.kind != mv.kind:
        mv.max_start_v2 = 0.0
        mv.max_smoothed_v2 = 0.0
        return
    max_start_v2 = min(mv.max_cruise_v2, prev.max_cruise_v2, prev.max_start_v2 + prev.delta_v2)
    if mv.kind == "linear":
        junction_cos_theta = -float(mv.axes_r @ prev.axes_r)
        sin_theta_d2 = math.sqrt(max(0.5 * (1.0 - junction_cos_theta), 0.0))
        cos_theta_d2 = math.sqrt(max(0.5 * (1.0 + junction_cos_theta), 0.0))
        one_minus_sin = 1.0 - sin_theta_d2
        if one_minus_sin > 0.0 and cos_theta_d2 > 0.0:
            R_jd = sin_theta_d2 / one_minus_sin
            move_jd_v2 = R_jd * lim["junction_deviation"] * mv.accel
            pmove_jd_v2 = R_jd * lim["junction_deviation"] * prev.accel
            quarter_tan = 0.25 * sin_theta_d2 / cos_theta_d2
            max_start_v2 = min(max_start_v2, move_jd_v2, pmove_jd_v2, mv.delta_v2 * quarter_tan, prev.delta_v2 * quarter_tan)
        # sin_theta_d2 == 1: moves are colinear in the same direction -> no corner limit
    # jump of the angular rates (bed a/b, tool axis) at the junction
    dr = float(np.linalg.norm(mv.ang_r - prev.ang_r))
    if dr > 1e-12:
        max_start_v2 = min(max_start_v2, (lim["angular_corner_rate"] / dr) ** 2)
    mv.max_start_v2 = max_start_v2
    mv.max_smoothed_v2 = min(max_start_v2, prev.max_smoothed_v2 + prev.smooth_delta_v2)


def flush(moves: list[Move]):
    """Look-ahead: backward pass with full stop after the last move, then set the trapezoids
    (same procedure as Klipper's LookAheadQueue.flush with lazy=False)."""
    delayed = []
    next_end_v2 = next_smoothed_v2 = peak_cruise_v2 = 0.0
    for i in range(len(moves) - 1, -1, -1):
        move = moves[i]
        reachable_start_v2 = next_end_v2 + move.delta_v2
        start_v2 = min(move.max_start_v2, reachable_start_v2)
        reachable_smoothed_v2 = next_smoothed_v2 + move.smooth_delta_v2
        smoothed_v2 = min(move.max_smoothed_v2, reachable_smoothed_v2)
        if smoothed_v2 < reachable_smoothed_v2:
            if smoothed_v2 + move.smooth_delta_v2 > next_smoothed_v2 or delayed:
                peak_cruise_v2 = min(move.max_cruise_v2, (smoothed_v2 + reachable_smoothed_v2) * 0.5)
                if delayed:
                    mc_v2 = peak_cruise_v2
                    for m, ms_v2, me_v2 in reversed(delayed):
                        mc_v2 = min(mc_v2, ms_v2)
                        m.set_junction(min(ms_v2, mc_v2), mc_v2, min(me_v2, mc_v2))
                    delayed = []
            cruise_v2 = min((start_v2 + reachable_start_v2) * 0.5, move.max_cruise_v2, peak_cruise_v2)
            move.set_junction(min(start_v2, cruise_v2), cruise_v2, min(next_end_v2, cruise_v2))
        else:
            delayed.append((move, start_v2, next_end_v2))
        next_end_v2 = start_v2
        next_smoothed_v2 = smoothed_v2
    if delayed:                                           # only possible without any accelerating move
        mc_v2 = peak_cruise_v2
        for m, ms_v2, me_v2 in reversed(delayed):
            mc_v2 = min(mc_v2, ms_v2) if mc_v2 > 0 else ms_v2
            m.set_junction(min(ms_v2, mc_v2), mc_v2, min(me_v2, mc_v2))


def plan(path: list[dict], kin=None, opts: dict | None = None, machine=None) -> Plan:
    """Plan a path (list of waypoints {"p", "n", "bed", "f", "tool", "line"} in bed coordinates)."""
    if machine is None and kin is not None:
        machine = kin.m
    lim = planner_limits(machine, opts)
    if not path:
        raise ValueError("empty path")
    moves = make_moves(path, lim, kin)
    for k in range(len(moves)):
        if k == 0:
            moves[0].max_start_v2 = 0.0
            moves[0].max_smoothed_v2 = 0.0
        else:
            calc_junction(moves[k - 1], moves[k], lim)
    flush(moves)
    return Plan(moves, path[0], lim)
