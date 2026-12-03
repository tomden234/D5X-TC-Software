#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - evaluation of a planned I3 print in the digital twin (work package AP10).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
r"""Complete example print through the twin: nozzle deviation, angle rates/accelerations/jerk, flow,
motor load and collision.

Input
  --plan   planned motion queue of the firmware (D5X-Klipper scripts/d5x/plan_i3.py: Kalico look-ahead,
           D5X kinematics, AP10 semantics); every planned move = what the toolhead appends to its trapq
  --csv    path dump of d5x_tilt_slice (--path-csv): intended bed-frame end point of every G1 with X/Y/Z
  --report report of d5x_tilt_slice (payload = finished part for the dynamics)
Evaluation (independent of the slicer C++ and of the firmware C code: twin kinematics d5x_twin)
  * trajectory sampled from the planned moves (trapezoid per move, X Y Z A B I J linear in the move)
  * nozzle tip in the bed frame (twin 3-PRS kinematics) vs the intended straight bed segment
  * tool axis vs the target orientation of the slicer (AP8 layer orientation)
  * bed tilt rate |(dA/dt, dB/dt)| and head axis rate; acceleration and jerk after two 10 ms moving
    averages (bandwidth model of drive and mechanics; the trapezoid itself has steps in the acceleration)
  * flow: E rate vs nozzle speed relative to the part, jumps at the junctions
  * inverse dynamics of the twin (DT2) at every phase boundary (both sides) and every --dyn-dt:
    motor torque of the 3 bed and 6 delta motors vs holding torque and vs the available torque
    (twin utilisation incl. safety factor), payload = part mass at its centre of mass
  * reachability (all dynamics samples) and CAD collision (every --col-dt, without clearance; every
    --clear-dt with the 2 mm clearance of DT1-F6)

    C:\dev\venvs\d5x\Scripts\python.exe src/d5x/tools/ap10_twin_eval.py --plan plan.json --csv path.csv \
        --report report.json --out eval.json --series eval.npz [--collision]
"""
import argparse
import csv
import json
import math
import sys
import time

import numpy as np

from d5x_twin import Kinematics, Reachability, load_machine
from d5x_twin.dynamics import Dynamics

DEG = 180.0 / math.pi


# ------------------------------------------------------------------ planned trajectory
class Traj:
    def __init__(self, plan):
        mv = plan["moves"]
        self.n = len(mv)
        f = lambda k: np.array([m[k] for m in mv], float)  # noqa: E731
        self.t0, self.ta, self.tc, self.td = f(0), f(1), f(2), f(3)
        self.v0, self.vc, self.ve, self.acc, self.move_d = f(4), f(5), f(6), f(7), f(8)
        self.s7 = np.array([m[9] for m in mv], float)
        self.r7 = np.array([m[10] for m in mv], float)
        self.e0, self.er = f(11), f(12)
        self.kin = np.array([m[13] for m in mv], bool)
        self.line = np.array([m[14] for m in mv], int)
        self.row = np.array([m[15] for m in mv], int)
        self.dur = self.ta + self.tc + self.td
        self.t_end = float(self.t0[-1] + self.dur[-1]) if self.n else 0.0

    def eval(self, T, idx=None):
        """dist, v, a, pose7, E at times T (vector)."""
        T = np.asarray(T, float)
        if idx is None:
            idx = np.clip(np.searchsorted(self.t0, T, side="right") - 1, 0, self.n - 1)
        tau = np.clip(T - self.t0[idx], 0.0, self.dur[idx])
        ta, tc, v0, vc, a = self.ta[idx], self.tc[idx], self.v0[idx], self.vc[idx], self.acc[idx]
        da = (v0 + 0.5 * a * ta) * ta
        dc = vc * tc
        t1 = tau - ta
        t2 = tau - ta - tc
        dist = np.where(tau < ta, v0 * tau + 0.5 * a * tau * tau,
                        np.where(tau < ta + tc, da + vc * t1, da + dc + vc * t2 - 0.5 * a * t2 * t2))
        vel = np.where(tau < ta, v0 + a * tau, np.where(tau < ta + tc, vc, vc - a * t2))
        acc = np.where(tau < ta, a, np.where(tau < ta + tc, 0.0, -a))
        pose = self.s7[idx] + self.r7[idx] * dist[:, None]
        e = self.e0[idx] + self.er[idx] * dist
        return idx, tau, dist, vel, acc, pose, e


def head_axis(i, j):
    k = np.sqrt(np.clip(1.0 - i * i - j * j, 0.0, None))
    return np.stack([i, j, k], axis=-1)


def box(x, n):
    if n <= 1:
        return x
    c = np.cumsum(np.concatenate([[0.0], x]))
    out = np.empty_like(x)
    h = n // 2
    for_lo = np.clip(np.arange(len(x)) - h, 0, len(x))
    for_hi = np.clip(np.arange(len(x)) + h + 1, 0, len(x))
    out[:] = (c[for_hi] - c[for_lo]) / (for_hi - for_lo)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--plan", required=True)
    ap.add_argument("--csv", required=True)
    ap.add_argument("--report")
    ap.add_argument("--out", required=True)
    ap.add_argument("--series")
    ap.add_argument("--label", default="")
    ap.add_argument("--dt", type=float, default=0.001, help="sampling of the angle signals (s)")
    ap.add_argument("--dev-dt", type=float, default=0.005, help="sampling of the nozzle deviation (s)")
    ap.add_argument("--dyn-dt", type=float, default=0.1, help="dynamics: sampling inside the phases (s)")
    ap.add_argument("--dyn-stride", type=int, default=1, help="dynamics: every n-th move (1 = all)")
    ap.add_argument("--collision", action="store_true")
    ap.add_argument("--col-dt", type=float, default=0.25)
    ap.add_argument("--clear-dt", type=float, default=10.0)
    ap.add_argument("--t-from", type=float, default=0.0)
    ap.add_argument("--t-to", type=float, default=1e12)
    a = ap.parse_args()
    t_start = time.time()
    plan = json.load(open(a.plan, encoding="utf-8"))
    tr = Traj(plan)
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    P = np.array([[float(r["x_bed"]), float(r["y_bed"]), float(r["z_bed"])] for r in rows])
    has_target = "nx_target" in rows[0]
    NT = np.array([[float(r["nx_target" if has_target else "nx_bed"]), float(r["ny_target" if has_target else "ny_bed"]),
                    float(r["nz_target" if has_target else "nz_bed"])] for r in rows])
    E_row = np.array([float(r["e"]) for r in rows])
    rep = json.load(open(a.report, encoding="utf-8")) if a.report else {}
    machine = load_machine()
    kin = Kinematics(machine)
    lim = (machine.dynamics or {}).get("planner") or {}
    res = {"label": a.label, "plan": a.plan, "csv": a.csv, "semantics": plan.get("semantics"),
           "planned_duration_s": tr.t_end, "moves": tr.n, "limits_i1": lim}
    t_lo, t_hi = max(0.0, a.t_from), min(tr.t_end, a.t_to)

    # ------------------------------------------------------------------ angles: rates, accel, jerk
    T = np.arange(t_lo, t_hi, a.dt)
    idx, tau, dist, vel, acc, pose, e = tr.eval(T)
    r7 = tr.r7[idx]
    kinm = tr.kin[idx]
    vel = np.where(kinm, vel, 0.0)
    acc = np.where(kinm, acc, 0.0)
    wA, wB = r7[:, 3] * vel, r7[:, 4] * vel                       # deg/s
    ax = head_axis(pose[:, 5], pose[:, 6])
    k = np.maximum(ax[:, 2], 1e-9)
    dax = np.stack([r7[:, 5], r7[:, 6], -(pose[:, 5] * r7[:, 5] + pose[:, 6] * r7[:, 6]) / k], axis=1)
    w_head = np.linalg.norm(dax, axis=1) * vel * DEG
    bed_rate = np.hypot(wA, wB)
    bed_acc_raw = np.hypot(r7[:, 3], r7[:, 4]) * np.abs(acc)
    head_acc_raw = np.linalg.norm(dax, axis=1) * np.abs(acc) * DEG
    nf = max(1, int(round(0.010 / a.dt)))
    # bandwidth model: two 10 ms moving averages of the angular velocity, then derivatives
    wAf, wBf = box(box(wA, nf), nf), box(box(wB, nf), nf)
    whf = box(box(w_head, nf), nf)
    aA, aB = np.gradient(wAf, a.dt), np.gradient(wBf, a.dt)
    jA, jB = np.gradient(aA, a.dt), np.gradient(aB, a.dt)
    bed_acc_f = np.hypot(aA, aB)
    bed_jerk_f = np.hypot(jA, jB)
    head_acc_f = np.abs(np.gradient(whf, a.dt))
    head_jerk_f = np.abs(np.gradient(np.gradient(whf, a.dt), a.dt))
    # velocity jumps of the angles at the junctions (kinematic -> kinematic)
    jumps_bed, jumps_head, stops_angle = [], [], 0
    for m in range(1, tr.n):
        if not (tr.kin[m] and tr.kin[m - 1]):
            continue
        if tr.t0[m] < t_lo or tr.t0[m] > t_hi:
            continue
        d_bed = np.hypot(tr.r7[m, 3] * tr.v0[m] - tr.r7[m - 1, 3] * tr.ve[m - 1], tr.r7[m, 4] * tr.v0[m] - tr.r7[m - 1, 4] * tr.ve[m - 1])
        jumps_bed.append(d_bed)
        ang_m = np.hypot(tr.r7[m, 3], tr.r7[m, 4]) > 1e-9 or abs(tr.r7[m, 5]) + abs(tr.r7[m, 6]) > 1e-12
        ang_p = np.hypot(tr.r7[m - 1, 3], tr.r7[m - 1, 4]) > 1e-9 or abs(tr.r7[m - 1, 5]) + abs(tr.r7[m - 1, 6]) > 1e-12
        if (ang_m or ang_p) and tr.v0[m] < 1.0:
            stops_angle += 1
    tilt = np.hypot(pose[:, 3], pose[:, 4])
    res["angles"] = {
        "bed_tilt_rate_max_deg_s": float(bed_rate.max()),
        "bed_tilt_accel_max_deg_s2_raw": float(bed_acc_raw.max()),
        "bed_tilt_accel_max_deg_s2_10ms": float(bed_acc_f.max()),
        "bed_tilt_jerk_max_deg_s3_10ms": float(bed_jerk_f.max()),
        "head_rate_max_deg_s": float(w_head.max()),
        "head_accel_max_deg_s2_raw": float(head_acc_raw.max()),
        "head_accel_max_deg_s2_10ms": float(head_acc_f.max()),
        "head_jerk_max_deg_s3_10ms": float(head_jerk_f.max()),
        "bed_rate_jump_at_junctions_max_deg_s": float(max(jumps_bed) if jumps_bed else 0.0),
        "stops_at_angle_moves": int(stops_angle),
        "time_with_bed_motion_s": float(np.sum(bed_rate > 1e-6) * a.dt),
        "bed_tilt_max_deg": float(tilt.max()),
        "note": "accel/jerk *_10ms: after two 10 ms moving averages of the angular velocity (drive bandwidth model); *_raw: trapezoid inside the moves",
    }
    # ------------------------------------------------------------------ flow
    ext = tr.kin & (tr.er > 1e-9)
    e_jumps, v_jumps = [], []
    for m in range(1, tr.n):
        if ext[m] and ext[m - 1] and t_lo <= tr.t0[m] <= t_hi:
            e_jumps.append(abs(tr.er[m] * tr.v0[m] - tr.er[m - 1] * tr.ve[m - 1]))
    res["flow"] = {"extrusion_moves": int(ext.sum()), "e_rate_jump_max_mm_s": float(max(e_jumps) if e_jumps else 0.0),
                   "e_rate_jump_p99_mm_s": float(np.percentile(e_jumps, 99) if e_jumps else 0.0)}
    print("angles/flow done [%.0f s]" % (time.time() - t_start), flush=True)

    # ------------------------------------------------------------------ nozzle deviation (twin kinematics)
    Td = np.arange(t_lo, t_hi, a.dev_dt)
    idd, taud, distd, veld, accd, posed, ed = tr.eval(Td)
    sel = tr.kin[idd] & (tr.row[idd] >= 1)
    Td, idd, posed, veld = Td[sel], idd[sel], posed[sel], veld[sel]
    p_bed = np.empty((len(Td), 3))
    n_bed = np.empty((len(Td), 3))
    cache = {}
    for q in range(len(Td)):
        ab = (round(posed[q, 3], 9), round(posed[q, 4], 9))
        bp = cache.get(ab)
        if bp is None:
            bp = kin.bed.pose(posed[q, 3], posed[q, 4])
            if len(cache) > 20000:
                cache.clear()
            cache[ab] = bp
        p_bed[q] = bp.R.T @ (posed[q, :3] - bp.p)
        n_bed[q] = bp.R.T @ head_axis(posed[q, 5], posed[q, 6])
    rw = tr.row[idd]
    A0, A1 = P[rw - 1], P[rw]
    seg = A1 - A0
    L2 = np.maximum(np.einsum("ij,ij->i", seg, seg), 1e-18)
    u = np.clip(np.einsum("ij,ij->i", p_bed - A0, seg) / L2, 0.0, 1.0)
    dev = np.linalg.norm(p_bed - (A0 + u[:, None] * seg), axis=1)
    is_ext = tr.er[idd] > 1e-9
    nt = NT[rw]
    ax_dev = np.degrees(np.arccos(np.clip(np.einsum("ij,ij->i", n_bed, nt / np.linalg.norm(nt, axis=1)[:, None]), -1, 1)))
    res["nozzle"] = {
        "samples": int(len(Td)),
        "deviation_max_mm": float(dev.max()) if len(dev) else 0.0,
        "deviation_max_extrusion_mm": float(dev[is_ext].max()) if is_ext.any() else 0.0,
        "deviation_p99_extrusion_mm": float(np.percentile(dev[is_ext], 99)) if is_ext.any() else 0.0,
        "tool_axis_vs_target_max_extrusion_deg": float(ax_dev[is_ext].max()) if is_ext.any() else 0.0,
        "tool_axis_vs_target_mean_extrusion_deg": float(ax_dev[is_ext].mean()) if is_ext.any() else 0.0,
    }
    print("nozzle deviation done: max %.4f mm [%.0f s]" % (res["nozzle"]["deviation_max_mm"], time.time() - t_start), flush=True)

    # ------------------------------------------------------------------ dynamics + reachability (+ collision)
    dyn = Dynamics(kin)
    reach = Reachability(kin, None, amp_check=False)
    scene = None
    if a.collision:
        from d5x_twin.geometry import Scene
        scene = Scene(kin)
        scene.distances_default = False
    payload = None
    pl = (rep.get("dynamic") or {}).get("payload")
    if pl and pl.get("mass_kg", 0) > 0:
        payload = {"mass": float(pl["mass_kg"]), "com_bed": [float(v) for v in pl["com_bed"]]}
    res["payload"] = payload

    def cfg_of(m):
        s7, r7m = tr.s7[m], tr.r7[m]

        def cfg(s):
            p = s7 + r7m * s
            bp = kin.bed.pose(p[3], p[4])
            pb = bp.R.T @ (p[:3] - bp.p)
            nb = bp.R.T @ head_axis(p[5], p[6])
            return pb, nb, (float(p[3]), float(p[4]))
        return cfg

    dsamp = []
    for m in range(0, tr.n, max(1, a.dyn_stride)):
        if not tr.kin[m] or tr.t0[m] + tr.dur[m] < t_lo or tr.t0[m] > t_hi:
            continue
        bnds = [0.0, tr.ta[m], tr.ta[m] + tr.tc[m], tr.dur[m]]
        taus = set()
        for b in bnds:
            taus.add(max(0.0, b - 1e-6))
            taus.add(min(tr.dur[m], b + 1e-6))
        nin = int(tr.dur[m] / a.dyn_dt)
        for q in range(1, nin + 1):
            taus.add(q * tr.dur[m] / (nin + 1))
        for tq in sorted(taus):
            dsamp.append((m, tq))
    print("dynamics: %d samples" % len(dsamp), flush=True)
    dyn_t, bed_tq, bed_ut, head_tq, head_ut, sl_v, car_v = [], [], [], [], [], [], []
    reach_fail, col_hits, col_n, clear_hits, clear_n, codes = 0, 0, 0, 0, 0, {}
    next_col = t_lo
    next_clear = t_lo
    for (m, tq) in dsamp:
        T1 = tr.t0[m] + tq
        _, _, dd, vv, aa, pp, _ = tr.eval(np.array([T1]), np.array([m]))
        s, sd, sdd = float(dd[0]), float(vv[0]), float(aa[0])
        cfg = cfg_of(m)
        pb, nb, bab = cfg(s)
        st = kin.state(pb, nb, bab, 3)
        chk = reach.check_state(st, pb, collision=False)
        if not chk.ok:
            reach_fail += 1
            for x in chk.reasons:
                codes[x["code"]] = codes.get(x["code"], 0) + 1
            continue
        if scene is not None and T1 >= next_col:
            next_col = T1 + a.col_dt
            col_n += 1
            c = scene.check(st, distances=False)
            if c["pairs"]:
                col_hits += 1
                codes["collision"] = codes.get("collision", 0) + 1
            if T1 >= next_clear:
                next_clear = T1 + a.clear_dt
                clear_n += 1
                c2 = scene.check(st, distances=True)
                if c2["pairs"]:
                    clear_hits += 1
                    codes["clearance"] = codes.get("clearance", 0) + 1
        r = dyn.at(cfg, s, sd, sdd, 3, payload)
        if not r.get("ok") or "head" not in r:
            reach_fail += 1
            continue
        dyn_t.append(T1)
        bed_tq.append(r["bed"]["motor_torque"])
        bed_ut.append(r["bed"]["utilisation"])
        head_tq.append(r["head"]["motor_torque"])
        head_ut.append(r["head"]["utilisation"])
        sl_v.append(r["bed"]["slider_v"] * 1e3)
        car_v.append(r["head"]["carriage_v"] * 1e3 if "carriage_v" in r["head"] else np.zeros(6))
    bed_tq, bed_ut, head_tq, head_ut = map(lambda x: np.abs(np.array(x)), (bed_tq, bed_ut, head_tq, head_ut))
    sl_v, car_v = np.abs(np.array(sl_v)), np.abs(np.array(car_v))
    info = dyn.info()
    Tb, Th = float(info["drive_bed"]["T_hold"]), float(info["drive_delta"]["T_hold"])
    res["dynamics"] = {
        "samples": len(dyn_t), "safety_factor": info["safety_factor"],
        "bed_holding_torque_Nm": Tb, "delta_holding_torque_Nm": Th,
        "bed_torque_max_Nm": float(bed_tq.max()) if len(bed_tq) else 0.0,
        "bed_torque_over_holding_max": float(bed_tq.max() / Tb) if len(bed_tq) else 0.0,
        "bed_utilisation_max": float(bed_ut.max()) if len(bed_ut) else 0.0,
        "delta_torque_max_Nm": float(head_tq.max()) if len(head_tq) else 0.0,
        "delta_torque_over_holding_max": float(head_tq.max() / Th) if len(head_tq) else 0.0,
        "delta_utilisation_max": float(head_ut.max()) if len(head_ut) else 0.0,
        "slider_speed_max_mm_s": float(sl_v.max()) if len(sl_v) else 0.0,
        "carriage_speed_max_mm_s": float(car_v.max()) if len(car_v) else 0.0,
        "mass_source": info.get("mass_source"),
    }
    res["reach"] = {"failures": reach_fail, "codes": codes, "collision_samples": col_n, "collision_hits": col_hits,
                    "clearance_samples": clear_n, "clearance_hits": clear_hits,
                    "note": "collision: CAD hulls of the twin without clearance every col_dt; with the 2 mm (+0.3) clearance every clear_dt; printed part not checked (AP8-F4)"}
    res["seconds"] = round(time.time() - t_start, 1)
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    if a.series:
        step = max(1, int(round(0.01 / a.dt)))
        np.savez_compressed(
            a.series, t=T[::step], A=pose[::step, 3], B=pose[::step, 4], I=pose[::step, 5], J=pose[::step, 6],
            bed_rate=bed_rate[::step], head_rate=w_head[::step], bed_acc=bed_acc_f[::step], bed_jerk=bed_jerk_f[::step],
            head_acc=head_acc_f[::step], head_jerk=head_jerk_f[::step], v=vel[::step],
            dev_t=Td, dev=dev, dev_ext=is_ext, axdev=ax_dev,
            dyn_t=np.array(dyn_t), bed_tq=bed_tq, bed_ut=bed_ut, head_tq=head_tq, head_ut=head_ut, slider_v=sl_v,
            Tb=Tb, Th=Th)
    print(json.dumps({k: res[k] for k in ("angles", "flow", "nozzle", "dynamics", "reach")}, indent=1))
    print("done in %.0f s" % (time.time() - t_start))
    return 0


if __name__ == "__main__":
    sys.exit(main())
