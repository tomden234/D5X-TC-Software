# SPDX-License-Identifier: AGPL-3.0-or-later
# D5X-TC digital twin - motion simulation of a G-code excerpt or a path list (time, positions, limits).
"""Simulation.

Input A - path list (JSON): [{"p": [x, y, z] (bed frame), "n": [nx, ny, nz] (tool axis, bed frame, optional),
          "bed": [a, b] (deg, optional), "f": feed mm/s (optional), "tool": k (optional)}, ...]
Input B - G-code subset: G0/G1 X Y Z E F (bed frame), A B = bed angles in deg (PROVISIONAL until I3),
          T<n> tool change (no motion simulated), G90/G91, M82/M83 ignored. The head stays normal to the bed
          unless a comment '; D5X_AXIS nx ny nz' sets the tool axis (bed frame) for following moves.

Time model (DT2, default `planner: "klipper"`): look-ahead planning like Klipper (planner.py: square
corner velocity, minimum cruise ratio, per-axis tilt limits, joint speed limits); samples every <= dt
within each acceleration/cruise/deceleration phase. Joint velocities and accelerations (6 carriages,
3 sliders) are exact chain-rule derivatives of the plan.
DT1 time model (`planner: "trapezoid"`): per segment a trapezoidal profile with stop at every point;
kept for comparison.
Each sample: full machine state (RTCP), reachability with reasons, carriage and slider speeds against
limits, optional collision check with the CAD scene.
"""
from __future__ import annotations

import json
import math
import re
from pathlib import Path

import numpy as np

from .reach import Reachability

# tilt_rate/slider_speed_max: conservative defaults below the bed motor corner speed (see bom_derived.json);
# carriage_speed_max: below the delta motor corner speed. All assumptions, override with opts.
DEFAULTS = {"accel": 3000.0, "feed": 100.0, "rapid": 300.0, "tilt_rate": 8.0, "tilt_accel": 80.0, "dt": 0.05,
            "carriage_speed_max": 1000.0, "slider_speed_max": 50.0, "planner": "klipper"}
SPEED_TOLERANCE = 1.02      # joint speed limits are planned on sampled ratios; report only clear overshoots


def parse_gcode(text: str, start=(0.0, 0.0, 10.0)) -> list[dict]:
    pos = dict(X=start[0], Y=start[1], Z=start[2], A=0.0, B=0.0)
    feed, rel, tool, axis = DEFAULTS["feed"] * 60.0, False, 3, None
    out = [{"p": [pos["X"], pos["Y"], pos["Z"]], "bed": [0.0, 0.0], "f": DEFAULTS["rapid"], "tool": tool, "line": 0}]
    for ln, raw in enumerate(text.splitlines(), 1):
        m = re.search(r";\s*D5X_AXIS\s+(\S+)\s+(\S+)\s+(\S+)", raw)
        if m:
            axis = [float(m.group(i)) for i in (1, 2, 3)]
        line = raw.split(";")[0].strip().upper()
        if not line:
            continue
        words = dict((w[0], w[1:]) for w in re.findall(r"[A-Z][-+]?[0-9.]*", line))
        if "G" in words and words["G"] in ("90",):
            rel = False
        if "G" in words and words["G"] in ("91",):
            rel = True
        if "T" in words and "G" not in words and "M" not in words:
            tool = int(float(words["T"]))
            continue
        if "G" in words and words["G"] in ("0", "1", "00", "01"):
            if "F" in words:
                feed = float(words["F"])
            for k in "XYZAB":
                if k in words and words[k] not in ("", "+", "-"):
                    v = float(words[k])
                    pos[k] = pos[k] + v if rel else v
            f = DEFAULTS["rapid"] if words["G"] in ("0", "00") else feed / 60.0
            p = {"p": [pos["X"], pos["Y"], pos["Z"]], "bed": [pos["A"], pos["B"]], "f": f, "tool": tool, "line": ln}
            if axis:
                p["n"] = axis
            out.append(p)
    return out


def _trap_time(dist: float, v: float, a: float) -> float:
    if dist <= 0:
        return 0.0
    if v * v / a >= dist:                    # triangular
        return 2 * math.sqrt(dist / a)
    return dist / v + v / a


def _trap_s(t: float, T: float, dist: float, v: float, a: float) -> float:
    """distance travelled at time t of a trapezoid that lasts T."""
    if dist <= 0 or T <= 0:
        return 0.0
    if v * v / a >= dist:
        vp = math.sqrt(dist * a)
        th = T / 2
        return 0.5 * a * t * t if t <= th else dist - 0.5 * a * (T - t) ** 2
    ta = v / a
    if t <= ta:
        return 0.5 * a * t * t
    if t >= T - ta:
        return dist - 0.5 * a * (T - t) ** 2
    return 0.5 * a * ta * ta + v * (t - ta)


def simulate(reach: Reachability, path: list[dict], collision: bool = False, printed_part=None, opts: dict | None = None) -> dict:
    o = dict(DEFAULTS, **(opts or {}))
    if o.get("planner", "klipper") == "trapezoid":
        return _simulate_trapezoid(reach, path, collision, printed_part, o)
    return _simulate_planned(reach, path, collision, printed_part, dict(opts or {}), o)


def joint_rates(kin, cfg, s: float, sd: float, sdd: float, tool: int, h: float = 0.02):
    """Carriage and slider positions, velocities and accelerations (mm, mm/s, mm/s^2) at path parameter s."""
    sts = [kin.state(*cfg(s + k * h), tool=tool) for k in (-1, 0, 1)]
    out = []
    for get in (lambda x: x.head.zc, lambda x: x.bed.slider):
        qm, q0, qp = (np.asarray(get(x), float) for x in sts)
        q1, q2 = (qp - qm) / (2 * h), (qp - 2 * q0 + qm) / h ** 2
        out.append((q0, q1 * sd, q2 * sd * sd + q1 * sdd))
    return sts[1], out[0], out[1]


def _simulate_planned(reach: Reachability, path: list[dict], collision, printed_part, user_opts: dict, o: dict) -> dict:
    from .planner import plan as make_plan

    kin = reach.kin
    pl = make_plan(path, kin, user_opts)
    lim = pl.limits
    samples = []
    viol = {"reach": 0, "collision": 0, "carriage_speed": 0, "slider_speed": 0}
    for smp in pl.samples(float(o["dt"])):
        tool = pl.tool(smp.move)
        cfg = (lambda s, k=smp.move: pl.config(k, s))
        st, (zc, vc, ac), (sl, vs, as_) = joint_rates(kin, cfg, smp.s, smp.sd, smp.sdd, tool)
        pt, nv, ba = cfg(smp.s)
        r = reach.check_state(st, pt, collision, printed_part)
        mv = pl.moves[smp.move] if smp.move >= 0 else None
        rec = {"t": round(smp.t, 4), "segment": mv.segment if mv else 0, "line": pl.line(smp.move),
               "point_bed": np.round(pt, 4).tolist(), "normal_bed": np.round(nv, 6).tolist(), "bed": np.round(ba, 4).tolist(),
               "tool": tool, "tcp_world": st.tcp_world.round(3).tolist(), "head_tilt": round(st.head_tilt, 3),
               "carriage_z": st.head.zc.round(3).tolist(), "slider": st.bed.slider.round(3).tolist(), "ok": r.ok,
               "reasons": [x["code"] for x in r.reasons], "phase": smp.phase, "speed": round(smp.sd, 4),
               "carriage_v": np.round(vc, 3).tolist(), "carriage_a": np.round(ac, 2).tolist(),
               "slider_v": np.round(vs, 4).tolist(), "slider_a": np.round(as_, 3).tolist()}
        if st.head.ok:
            rec["carriage_speed"] = round(float(np.abs(vc).max()), 2)
            rec["slider_speed"] = round(float(np.abs(vs).max()), 2)
            if rec["carriage_speed"] > lim["carriage_speed_max"] * SPEED_TOLERANCE:
                rec["reasons"].append("carriage_speed")
                viol["carriage_speed"] += 1
            if rec["slider_speed"] > lim["slider_speed_max"] * SPEED_TOLERANCE:
                rec["reasons"].append("slider_speed")
                viol["slider_speed"] += 1
        if not r.ok:
            viol["reach"] += 1
            if any(x["code"] == "collision" for x in r.reasons):
                viol["collision"] += 1
        samples.append(rec)
    o = dict(o, **{k: v for k, v in lim.items()})
    return {"duration_s": round(pl.duration, 3), "samples": samples, "violations": viol,
            "ok": all(v == 0 for v in viol.values()), "options": o, "plan": pl.to_json()}


def _simulate_trapezoid(reach: Reachability, path: list[dict], collision: bool, printed_part, o: dict) -> dict:
    """DT1 time model: trapezoid per segment with stop at every waypoint."""
    samples, t_now = [], 0.0
    prev = None
    viol = {"reach": 0, "collision": 0, "carriage_speed": 0, "slider_speed": 0}
    for i in range(1, len(path)):
        A, B = path[i - 1], path[i]
        p0, p1 = np.array(A["p"], float), np.array(B["p"], float)
        b0, b1 = np.array(A.get("bed", [0, 0]), float), np.array(B.get("bed", [0, 0]), float)
        n0 = np.array(A.get("n", [0, 0, 1]), float)
        n1 = np.array(B.get("n", [0, 0, 1]), float)
        dist = float(np.linalg.norm(p1 - p0))
        dang = float(np.abs(b1 - b0).max())
        v = float(B.get("f", o["feed"]))
        T = max(_trap_time(dist, v, o["accel"]), _trap_time(dang, o["tilt_rate"], o["tilt_accel"]), 1e-9)
        k = max(1, int(math.ceil(T / o["dt"])))
        for s_i in range(1 if samples else 0, k + 1):
            t = T * s_i / k
            sl = _trap_s(t, T, dist, v, o["accel"]) / dist if dist > 0 else t / T
            sa = _trap_s(t, T, dang, o["tilt_rate"], o["tilt_accel"]) / dang if dang > 0 else t / T
            sl, sa = min(max(sl, 0.0), 1.0), min(max(sa, 0.0), 1.0)
            pt = p0 + (p1 - p0) * sl
            ba = b0 + (b1 - b0) * sa
            nv = n0 + (n1 - n0) * sl
            nv /= np.linalg.norm(nv)
            r = reach.reachable(pt, nv, (float(ba[0]), float(ba[1])), int(B.get("tool", 3)), collision=collision, printed_part=printed_part)
            st = r.state
            rec = {"t": round(t_now + t, 4), "segment": i, "line": B.get("line"), "point_bed": pt.round(4).tolist(),
                   "bed": ba.round(4).tolist(), "tcp_world": st.tcp_world.round(3).tolist(), "head_tilt": round(st.head_tilt, 3),
                   "carriage_z": st.head.zc.round(3).tolist(), "slider": st.bed.slider.round(3).tolist(), "ok": r.ok,
                   "reasons": [x["code"] for x in r.reasons]}
            if prev is not None:
                dt = rec["t"] - prev["t"]
                if dt > 0:
                    vc = float(np.abs(np.array(rec["carriage_z"]) - np.array(prev["carriage_z"])).max() / dt)
                    vs = float(np.abs(np.array(rec["slider"]) - np.array(prev["slider"])).max() / dt)
                    rec["carriage_speed"] = round(vc, 2)
                    rec["slider_speed"] = round(vs, 2)
                    if vc > o["carriage_speed_max"]:
                        rec["reasons"].append("carriage_speed")
                        viol["carriage_speed"] += 1
                    if vs > o["slider_speed_max"]:
                        rec["reasons"].append("slider_speed")
                        viol["slider_speed"] += 1
            if not r.ok:
                viol["reach"] += 1
                if any(x["code"] == "collision" for x in r.reasons):
                    viol["collision"] += 1
            samples.append(rec)
            prev = rec
        t_now += T
    return {"duration_s": round(t_now, 3), "samples": samples, "violations": viol,
            "ok": all(v == 0 for v in viol.values()), "options": o}


def animate(kin, sim: dict, out_path: str | Path, every: int = 1, fps: int = 15) -> Path:
    """Stick-figure animation (towers, carriages, arms, head, bed disk, path) as GIF."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.animation import FuncAnimation, PillowWriter

    from .transforms import EZ, rot_from_z

    m = kin.m
    fig = plt.figure(figsize=(7, 7))
    ax = fig.add_subplot(projection="3d")
    S = sim["samples"][::every]
    circ = np.array([[m.bed_print_r * math.cos(a), m.bed_print_r * math.sin(a), 0.0] for a in np.linspace(0, 2 * math.pi, 73)])
    trace = []

    def draw(i):
        ax.cla()
        s = S[i]
        st = kin.state(s["point_bed"], (0, 0, 1), tuple(s["bed"]), 3)
        hk, bp = st.head, st.bed
        for j in range(6):
            P = m.P[j]
            ax.plot([P[0], P[0]], [P[1], P[1]], [-150, 1300], color="0.75", lw=0.8)
            ax.plot([hk.Bw[j, 0], hk.top[j, 0]], [hk.Bw[j, 1], hk.top[j, 1]], [hk.Bw[j, 2], hk.top[j, 2]], color="#333333", lw=1.5)
            ax.scatter(*hk.top[j], color="#B07A3B", s=12)
        tri = np.vstack([hk.Bw, hk.Bw[:1]])
        ax.plot(tri[:, 0], tri[:, 1], tri[:, 2], color="#B07A3B", lw=2)
        ax.plot([hk.tcp[0], hk.tcp[0] + 185 * hk.R[0, 2]], [hk.tcp[1], hk.tcp[1] + 185 * hk.R[1, 2]], [hk.tcp[2], hk.tcp[2] + 185 * hk.R[2, 2]], color="#B07A3B")
        c = (bp.R @ circ.T).T + bp.p
        ax.plot(c[:, 0], c[:, 1], c[:, 2], color="#2F5FB3", lw=2)
        trace.append(st.tcp_world)
        T = np.array(trace)
        ax.plot(T[:, 0], T[:, 1], T[:, 2], color="#C00000", lw=1)
        ax.set_xlim(-450, 450); ax.set_ylim(-450, 450); ax.set_zlim(-200, 1300)
        ax.set_title(f"t = {s['t']:.2f} s   Bett a/b = {s['bed'][0]:.1f}/{s['bed'][1]:.1f} Grad   {'OK' if s['ok'] else ','.join(s['reasons'])}", fontsize=9)
        ax.set_xlabel("x"); ax.set_ylabel("y"); ax.set_zlabel("z")
        return []

    anim = FuncAnimation(fig, draw, frames=len(S), blit=False)
    out_path = Path(out_path)
    anim.save(str(out_path), writer=PillowWriter(fps=fps))
    plt.close(fig)
    return out_path
