#!/usr/bin/env python3
# DTC: plots C kinematics (kin_d5x.c) vs digital twin for the AP9 report
#
# Copyright (C) 2026  DTC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""python scripts/d5x/plot_kin_vs_twin.py <out_dir>

Needs gcc, cffi, numpy, matplotlib and d5x_twin (CAD geometry cache optional).
Writes AP9_kinematik_vs_twin.png, AP9_kopfneigung_huelle_vs_twin.png and
AP9_kinematik_vs_twin.json."""

import json
import os
import random
import sys
import time

import numpy as np

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "..", "test", "d5x")
)
from d5x_testlib import ROOT, make_geometry  # noqa: E402


def main():
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from d5x_twin import Kinematics, load_machine, reach
    from d5x_twin.transforms import EZ, rot_tilt

    out = sys.argv[1] if len(sys.argv) > 1 else "."
    os.makedirs(out, exist_ok=True)
    mod, geo = make_geometry()
    kin = Kinematics(load_machine())
    rch = reach.Reachability(kin)
    rng = random.Random(20261202)
    N = 20000
    dev_c, dev_s, agree, n_ok = [], [], 0, 0
    t_twin = t_c = 0.0
    flags = mod.CF_VOLUME | mod.CF_AMPLIFICATION | mod.CF_BED_COND
    code_hist = {}
    for _ in range(N):
        pose = (
            rng.uniform(-260, 260),
            rng.uniform(-260, 260),
            rng.uniform(-30, 560),
            rng.uniform(-32, 32),
            rng.uniform(-32, 32),
            rng.uniform(0, 45),
            rng.uniform(0, 360),
        )
        t0 = time.perf_counter()
        bp = kin.bed.pose(pose[3], pose[4], 0.0)
        pb = bp.R.T @ (np.array(pose[:3]) - bp.p)
        nb = bp.R.T @ (rot_tilt(pose[6], pose[5]) @ EZ)
        st = kin.state(pb, nb, (pose[3], pose[4]), 3)
        r = rch.check_state(st, pb, collision=False)
        t_twin += time.perf_counter() - t0
        p7 = geo.pose7(*pose)
        t0 = time.perf_counter()
        bits, _ = geo.check_pose(p7, flags)
        j = geo.joints(p7)
        t_c += time.perf_counter() - t0
        dev_c.append(float(np.max(np.abs(np.array(j[:6]) - st.head.zc))))
        dev_s.append(float(np.max(np.abs(np.array(j[6:]) - st.bed.slider))))
        tc = sorted({c["code"] for c in r.reasons})
        cc = sorted(mod.violation_codes(bits))
        agree += tc == cc
        n_ok += not cc
        for c in cc:
            code_hist[c] = code_hist.get(c, 0) + 1
    summary = {
        "poses": N,
        "reachable": n_ok,
        "codes_agree": agree,
        "max_dev_carriage_mm": max(dev_c),
        "max_dev_slider_mm": max(dev_s),
        "twin_ms_per_pose": 1000 * t_twin / N,
        "c_ms_per_pose": 1000 * t_c / N,
        "code_counts": code_hist,
    }
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
    eps = 1e-16
    axs[0].hist(
        np.log10(np.array(dev_c) + eps),
        bins=60,
        alpha=0.7,
        label="6 Wagen (max je Pose)",
    )
    axs[0].hist(
        np.log10(np.array(dev_s) + eps),
        bins=60,
        alpha=0.7,
        label="3 Bettschlitten (max je Pose)",
    )
    axs[0].axvline(-2, color="red", ls="--", label="Anforderung 0,01 mm")
    axs[0].set_xlabel("log10 |C-Kinematik - Twin| [mm]")
    axs[0].set_ylabel("Anzahl Posen")
    axs[0].set_title(
        "Gelenkpositionen, %d Zufallsposen\nmax. Abweichung %.1e mm"
        % (N, max(max(dev_c), max(dev_s)))
    )
    axs[0].legend(fontsize=8)
    names = sorted(code_hist, key=lambda c: -code_hist[c])
    axs[1].barh(names, [code_hist[c] for c in names], color="#BA8246")
    axs[1].invert_yaxis()
    axs[1].set_xlabel("Anzahl Posen mit diesem Grund")
    axs[1].set_title(
        "Grenzprüfung: Gründe identisch mit Twin in %d/%d Posen\n"
        "(%d erreichbar; C %.3f ms, Twin %.2f ms je Pose)"
        % (
            agree,
            N,
            n_ok,
            summary["c_ms_per_pose"],
            summary["twin_ms_per_pose"],
        ),
        fontsize=10,
    )
    fig.suptitle(
        "D5X AP9: C-Kinematik (kin_d5x.c) gegen Digital Twin (DT1/DT2)"
    )
    fig.tight_layout()
    fig.savefig(os.path.join(out, "AP9_kinematik_vs_twin.png"), dpi=130)

    # head tilt limit near the plate: CAD point hull / disc hull / twin
    try:
        from d5x_twin.geometry import Scene

        scene = Scene(kin)
    except Exception as e:
        print("no CAD geometry:", e)
        scene = None
    if scene is not None:
        pts = json.loads(
            (ROOT / "config" / "d5x" / "head_hull_v12.json").read_text(
                encoding="utf-8"
            )
        )["points"]
        geo_p = mod.D5XGeometry({"head_hull_points": pts}, geo.ffi, geo.lib)
        rch_c = reach.Reachability(kin, scene)
        cf = mod.CF_COLLISION | mod.CF_VOLUME

        def fw(g, h, az):
            lo, hi = 0.0, 60.0
            for _ in range(25):
                mid = 0.5 * (lo + hi)
                if g.check_pose(g.pose7(0, 0, h, 0, 0, mid, az), cf)[0]:
                    hi = mid
                else:
                    lo = mid
            return lo

        azs = np.arange(0, 360, 15)
        fig = plt.figure(figsize=(12, 5))
        res = {}
        for k, h in enumerate((0.3, 3.0, 10.0)):
            ax = fig.add_subplot(1, 3, k + 1, projection="polar")
            tw = [
                rch_c.max_head_tilt((0, 0, h), az, collision=True) for az in azs
            ]
            fp = [fw(geo_p, h, az) for az in azs]
            fd = [fw(geo, h, az) for az in azs]
            th = np.radians(np.append(azs, azs[0]))
            ax.plot(
                th, np.append(tw, tw[0]), "k-", lw=2, label="Twin (CAD-Netz)"
            )
            ax.plot(
                th,
                np.append(fp, fp[0]),
                "--",
                color="#BA8246",
                label="Firmware: Punkthuelle CAD",
            )
            ax.plot(
                th,
                np.append(fd, fd[0]),
                ":",
                color="#1f77b4",
                label="Firmware: Scheiben (Standard)",
            )
            ax.set_title("Duese %.1f mm ueber Platte" % h, fontsize=10)
            res[str(h)] = {
                "azimuth": azs.tolist(),
                "twin": tw,
                "hull_points": fp,
                "hull_discs": fd,
            }
        fig.axes[0].legend(
            loc="lower left", fontsize=7, bbox_to_anchor=(-0.2, -0.25)
        )
        fig.suptitle(
            "D5X AP9: groesste Kopfneigung [Grad] je Richtung, Bett"
            " eben, Bettmitte (Kopf gegen Bettebene)"
        )
        fig.tight_layout()
        fig.savefig(
            os.path.join(out, "AP9_kopfneigung_huelle_vs_twin.png"), dpi=130
        )
        summary["head_tilt_hull"] = res
    with open(os.path.join(out, "AP9_kinematik_vs_twin.json"), "w") as f:
        json.dump(summary, f, indent=1)
    print(
        json.dumps(
            {k: v for k, v in summary.items() if k != "head_tilt_hull"},
            indent=1,
        )
    )


if __name__ == "__main__":
    main()
