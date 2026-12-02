#!/usr/bin/env python3
# D5X-TC: compare the simulated stepper motion (Kalico batch mode) with the
# digital twin
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Input: <name>.steps.json and <name>.trapq.jsonl from run_sim.py.

For every recorded step event (last step of each queue_step block) the
commanded pose at that print time is taken from the toolhead trapq dump
(x, y, z, a, b, i, j), the twin computes the joint position (Kinematics.state)
and the stepper position from the step count is compared. itersolve places
a step where the commanded position crosses the middle between two steps,
so the comparison uses the step position minus half a step in the step
direction ("half-step corrected"); the raw difference is also reported.

    python scripts/d5x/compare_sim.py <dir>/<name> [--plot out.png]
"""

import argparse
import bisect
import json
import math

import numpy as np

JOINTS = ["stepper_a1", "stepper_a2", "stepper_b1", "stepper_b2",
          "stepper_c1", "stepper_c2", "stepper_bed_a", "stepper_bed_b",
          "stepper_bed_c"]


def load_trapq(path):
    moves = {}
    with open(path) as f:
        for line in f:
            mv = json.loads(line)
            if mv[1] <= 0.0:
                continue  # position markers
            moves[round(mv[0], 9)] = mv
    out = sorted(moves.values(), key=lambda mv: mv[0])
    return out


class TrapqPose:
    def __init__(self, moves):
        self.moves = moves
        self.starts = [mv[0] for mv in moves]

    def pose(self, t):
        k = bisect.bisect_right(self.starts, t) - 1
        if k < 0:
            return None
        pt, mt, sv, acc, sp, r = self.moves[k]
        if t > pt + mt + 1e-9:
            return None  # gap (standstill, not in the dump)
        dt = min(max(t - pt, 0.0), mt)
        d = (sv + 0.5 * acc * dt) * dt
        return [sp[j] + r[j] * d for j in range(7)]


def twin_joints(kin, pose):
    from d5x_twin.transforms import EZ  # noqa: F401
    x, y, z, a, b, i, j = pose
    bp = kin.bed.pose(a, b, 0.0)
    pb = bp.R.T @ (np.array([x, y, z]) - bp.p)
    k = math.sqrt(max(0.0, 1.0 - i * i - j * j))
    nb = bp.R.T @ np.array([i, j, k])
    st = kin.state(pb, nb, (a, b), 3)
    return list(st.head.zc) + list(st.bed.slider)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base", help="path prefix <dir>/<name>")
    ap.add_argument("--plot", default=None)
    ap.add_argument("--json", default=None)
    a = ap.parse_args()
    from d5x_twin import Kinematics, load_machine
    kin = Kinematics(load_machine())
    res = json.load(open(a.base + ".steps.json"))
    tp = TrapqPose(load_trapq(a.base + ".trapq.jsonl"))
    freq = float(res["clock_freq"])
    gp = res["get_position"][-1]
    stats = {}
    series = {}
    for jn, name in enumerate(JOINTS):
        sd = res["step_dist"][name]
        samples = res["samples"][name]
        # offset mm = stepper position - mcu steps * step_dist (GET_POSITION)
        offset = gp["stepper"][name] - gp["mcu"][name] * sd
        final_ok = samples[-1][1] == gp["mcu"][name] if samples else True
        dev_raw, dev_half, ts, meas, ref = [], [], [], [], []
        for clock, pos, sdir in samples:
            t = clock / freq
            pose = tp.pose(t)
            if pose is None:
                continue
            q = twin_joints(kin, pose)[jn]
            m = pos * sd + offset
            dev_raw.append(m - q)
            dev_half.append(m - 0.5 * sd * sdir - q)
            ts.append(t)
            meas.append(m)
            ref.append(q)
        dr = np.abs(dev_raw) if dev_raw else np.zeros(1)
        dh = np.abs(dev_half) if dev_half else np.zeros(1)
        stats[name] = {
            "step_dist": sd, "events_compared": len(dev_raw),
            "max_abs_raw": float(dr.max()), "max_abs_half_step": float(dh.max()),
            "rms_half_step": float(np.sqrt(np.mean(np.square(dh)))),
            "final_count_matches_get_position": bool(final_ok),
        }
        series[name] = (ts, meas, ref)
    worst = max(s["max_abs_half_step"] for s in stats.values())
    total = sum(s["events_compared"] for s in stats.values())
    summary = {"joints": stats, "worst_half_step_mm": worst,
               "events": total, "trapq_moves": len(tp.moves)}
    print(json.dumps(summary, indent=1))
    if a.json:
        json.dump(summary, open(a.json, "w"), indent=1)
    if a.plot:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, axs = plt.subplots(3, 1, figsize=(11, 10), sharex=True)
        cols = plt.rcParams["axes.prop_cycle"].by_key()["color"]
        for k, name in enumerate(JOINTS[:6]):
            ts, meas, ref = series[name]
            axs[0].plot(ts, meas, ".", ms=1.5, color=cols[k % 10],
                        label=name.replace("stepper_", "").upper())
        axs[0].set_ylabel("Wagen-Gelenkhoehe [mm]")
        axs[0].legend(ncol=6, fontsize=8, markerscale=6)
        for k, name in enumerate(JOINTS[6:]):
            ts, meas, ref = series[name]
            axs[1].plot(ts, meas, ".", ms=1.5, color=cols[k % 10],
                        label="Bett " + name[-1].upper())
        axs[1].set_ylabel("Bettschlitten [mm]")
        axs[1].legend(ncol=3, fontsize=8, markerscale=6)
        for k, name in enumerate(JOINTS):
            ts, meas, ref = series[name]
            dev = (np.array(meas) - np.array(ref)) * 1000.0
            axs[2].plot(ts, dev, ".", ms=1, color=cols[k % 10])
        axs[2].set_ylabel("Schritt-Ist minus Twin [um]")
        axs[2].set_xlabel("Druckzeit [s] (Kalico-Simulator, Batch-Modus)")
        fig.suptitle("D5X AP9: Gelenkverlaeufe der I3-Testbahn im Kalico-Simulator"
                     " vs. Digital Twin\n(Abweichung = Schrittquantisierung,"
                     " max. 1/2 Schritt; halbschritt-korrigiert max %.4f um)"
                     % (worst * 1000.0))
        fig.tight_layout()
        fig.savefig(a.plot, dpi=130)
        print("plot", a.plot)


if __name__ == "__main__":
    main()
