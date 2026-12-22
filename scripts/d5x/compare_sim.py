#!/usr/bin/env python3
# DTC: compare the simulated stepper motion (Kalico batch mode) with the
# digital twin
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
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

Step count -> mm: a toolhead.set_position() (set_position marker in the
trapq dump) can restart the itersolve step grid at the exact joint value of
the new pose. In the D5X firmware the bookkeeping calls (D5X_TILT OFF and
D5X_PARK_BED with the angles already 0, D5X_SET_TOOL) keep the grid of every
joint within half a step of it; homing re-anchors (the first marker always,
later homing markers are assumed to move the joints by more than half a
step). The offset of a re-anchored segment is the twin joint value at the
marker pose minus the step count at the marker time. Runs of the firmware
before this rule (every set_position re-anchored, up to commit 6bc9fd12)
need --reanchor-all. The last segment is checked against GET_POSITION
("offset_check_mm", must be ~0). The remaining deviation is the
step time tolerance of stepcompress (steps up to MAX_STEPCOMPRESS_ERROR =
25 us, but at most half the step interval, early): it is also reported as
time error = deviation / joint velocity ("step_time_error_us"), and it is
never larger than half a step.

    python scripts/d5x/compare_sim.py <dir>/<name> [--plot out.png]
        [--json out.json] [--reanchor-all]
"""

import argparse
import bisect
import json
import math

import numpy as np

JOINTS = [
    "stepper_a1",
    "stepper_a2",
    "stepper_b1",
    "stepper_b2",
    "stepper_c1",
    "stepper_c2",
    "stepper_bed_a",
    "stepper_bed_b",
    "stepper_bed_c",
]


def load_trapq(path):
    """Moves and set_position markers (move_t 0) of the trapq dump."""
    moves, markers = {}, {}
    with open(path) as f:
        for line in f:
            mv = json.loads(line)
            if mv[1] <= 0.0:
                markers[round(mv[0], 9)] = mv  # set_position markers
                continue
            moves[round(mv[0], 9)] = mv
    out = sorted(moves.values(), key=lambda mv: mv[0])
    marks = sorted(markers.values(), key=lambda mv: mv[0])
    return out, marks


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
    ap.add_argument(
        "--reanchor-all",
        action="store_true",
        help="every set_position re-anchors the step grid"
        " (firmware up to commit 6bc9fd12)",
    )
    a = ap.parse_args()
    from d5x_twin import Kinematics, load_machine

    kin = Kinematics(load_machine())
    res = json.load(open(a.base + ".steps.json"))
    moves, marks = load_trapq(a.base + ".trapq.jsonl")
    tp = TrapqPose(moves)
    mark_t = [mv[0] for mv in marks]
    mark_q = [twin_joints(kin, mv[4][:7]) for mv in marks]
    freq = float(res["clock_freq"])
    gp = res["get_position"][-1]
    stats = {}
    series = {}
    dt_v = 1e-5  # s, central difference for the joint velocity
    for jn, name in enumerate(JOINTS):
        sd = res["step_dist"][name]
        samples = res["samples"][name]
        times = [s[0] / freq for s in samples]
        # offset mm = joint position - step count * step_dist, per segment
        # between set_position markers (see module doc)
        offsets, reanchored = [], 0
        for t_m, q_m in zip(mark_t, mark_q):
            k = bisect.bisect_right(times, t_m) - 1
            steps = (samples[k][1] if k >= 0 else 0) * sd
            if (
                offsets
                and not a.reanchor_all
                and abs(q_m[jn] - steps - offsets[-1]) <= 0.5 * sd + 1e-9
            ):
                offsets.append(offsets[-1])  # grid kept
            else:
                offsets.append(q_m[jn] - steps)
                reanchored += 1
        gp_offset = gp["stepper"][name] - gp["mcu"][name] * sd
        if not offsets:
            offsets, mark_seg = [gp_offset], [-1e30]
        else:
            mark_seg = mark_t
        final_ok = samples[-1][1] == gp["mcu"][name] if samples else True
        dev_raw, dev_half, ts, meas, ref, t_err = [], [], [], [], [], []
        for (clock, pos, sdir), t in zip(samples, times):
            seg = bisect.bisect_right(mark_seg, t) - 1
            pose = tp.pose(t)
            if pose is None or seg < 0:
                continue
            q = twin_joints(kin, pose)[jn]
            m = pos * sd + offsets[seg]
            dh = m - 0.5 * sd * sdir - q
            dev_raw.append(m - q)
            dev_half.append(dh)
            ts.append(t)
            meas.append(m)
            ref.append(q)
            p0, p1 = tp.pose(t - dt_v), tp.pose(t + dt_v)
            if p0 is not None and p1 is not None:
                v = (twin_joints(kin, p1)[jn] - twin_joints(kin, p0)[jn]) / (
                    2 * dt_v
                )
                if abs(v) > 1.0:
                    t_err.append(dh / v * 1e6)
        dr = np.abs(dev_raw) if dev_raw else np.zeros(1)
        dh = np.abs(dev_half) if dev_half else np.zeros(1)
        stats[name] = {
            "step_dist": sd,
            "events_compared": len(dev_raw),
            "max_abs_raw": float(dr.max()),
            "max_abs_half_step": float(dh.max()),
            "rms_half_step": float(np.sqrt(np.mean(np.square(dh)))),
            "step_time_error_us": [float(min(t_err)), float(max(t_err))]
            if t_err
            else None,
            "segment_offsets_steps": [(o - offsets[-1]) / sd for o in offsets],
            "markers_reanchored": reanchored,
            "offset_check_mm": float(offsets[-1] - gp_offset),
            "final_count_matches_get_position": bool(final_ok),
        }
        series[name] = (ts, meas, ref, dev_half)
    worst = max(s["max_abs_half_step"] for s in stats.values())
    worst_c = max(stats[n]["max_abs_half_step"] for n in JOINTS[:6])
    worst_b = max(stats[n]["max_abs_half_step"] for n in JOINTS[6:])
    total = sum(s["events_compared"] for s in stats.values())
    terr = [
        v
        for s in stats.values()
        if s["step_time_error_us"]
        for v in s["step_time_error_us"]
    ]
    summary = {
        "joints": stats,
        "worst_half_step_mm": worst,
        "worst_half_step_carriage_mm": worst_c,
        "worst_half_step_slider_mm": worst_b,
        "step_time_error_us": [min(terr), max(terr)] if terr else None,
        "set_position_markers": [[mv[0], mv[4][:7]] for mv in marks],
        "events": total,
        "trapq_moves": len(tp.moves),
        "print_time_s": [moves[0][0], moves[-1][0] + moves[-1][1]]
        if moves
        else None,
    }
    print(json.dumps(summary, indent=1))
    if a.json:
        json.dump(summary, open(a.json, "w"), indent=1)
    if a.plot:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axs = plt.subplots(4, 1, figsize=(11, 13), sharex=True)
        cols = plt.rcParams["axes.prop_cycle"].by_key()["color"]
        for k, name in enumerate(JOINTS[:6]):
            ts, meas, ref, dev_h = series[name]
            axs[0].plot(
                ts,
                meas,
                ".",
                ms=1.5,
                color=cols[k % 10],
                label=name.replace("stepper_", "").upper(),
            )
        axs[0].set_ylabel("Wagen-Gelenkhoehe [mm]")
        axs[0].legend(ncol=6, fontsize=8, markerscale=6)
        for k, name in enumerate(JOINTS[6:]):
            ts, meas, ref, dev_h = series[name]
            axs[1].plot(
                ts,
                meas,
                ".",
                ms=1.5,
                color=cols[6 + k],
                label="Bett " + name[-1].upper(),
            )
        axs[1].set_ylabel("Bettschlitten [mm]")
        axs[1].legend(ncol=3, fontsize=8, markerscale=6)
        for k, name in enumerate(JOINTS):
            ts, meas, ref, dev_h = series[name]
            dev = (np.array(meas) - np.array(ref)) * 1000.0
            axs[2].plot(ts, dev, ".", ms=1, color=cols[k % 10])
            axs[3].plot(
                ts, np.array(dev_h) * 1000.0, ".", ms=1, color=cols[k % 10]
            )
        for ax, sd in ((axs[2], 1.0), (axs[3], 0.5)):
            for n, ls in ((JOINTS[0], "--"), (JOINTS[6], ":")):
                h = sd * res["step_dist"][n] * 1000.0
                ax.axhline(h, color="0.5", lw=0.8, ls=ls)
                ax.axhline(-h, color="0.5", lw=0.8, ls=ls)
        axs[2].set_ylabel(
            "Schritt-Ist minus Twin [um]\n(roh; -- 1 Schritt"
            " Wagen, : Schlitten)"
        )
        axs[3].set_ylabel(
            "halbschritt-korrigiert [um]\n(-- 1/2 Schritt Wagen, : Schlitten)"
        )
        axs[3].set_xlabel("Druckzeit [s] (Kalico-Simulator, Batch-Modus)")
        t_wrap = 2.0**32 / freq  # 32-bit MCU clock wraps (run_sim.py)
        if summary["print_time_s"] and (
            summary["print_time_s"][0] < t_wrap < summary["print_time_s"][1]
        ):
            for ax in axs:
                ax.axvline(t_wrap, color="0.3", lw=0.8, ls="-.")
            axs[3].text(
                t_wrap,
                axs[3].get_ylim()[0],
                " 32-Bit-Takt-\n Ueberlauf",
                fontsize=7,
                va="bottom",
            )
        st = summary["step_time_error_us"] or [0.0, 0.0]
        fig.suptitle(
            "D5X AP9: Gelenkverlaeufe der I3-Testbahn im Kalico-Simulator"
            " vs. Digital Twin\nhalbschritt-korrigiert max. %.2f um"
            " (Wagen), %.2f um (Schlitten) = Schrittzeit-Toleranz"
            " von stepcompress\n(%.1f...%.1f us, hoechstens 1/2"
            " Schrittabstand)"
            % (worst_c * 1000.0, worst_b * 1000.0, st[0], st[1])
        )
        fig.tight_layout()
        fig.savefig(a.plot, dpi=130)
        print("plot", a.plot)


if __name__ == "__main__":
    main()
