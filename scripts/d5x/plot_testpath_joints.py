#!/usr/bin/env python3
# D5X-TC: joint values along the I3 test path, C kinematics vs twin
#
# Copyright (C) 2026  D5X-TC project (Hendrik Schuster, Tom Denner)
#
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Reads an I3 G-code file (G1 with X Y Z A B P Q), interpolates every
segment like the trapq does (all 7 trapq coordinates linear in the move
distance) and plots the 6 carriage and 3 slider positions of the C
kinematics together with the twin values (no timing; x axis = segment
index). The simulator version with real timing is compare_sim.py.

    python scripts/d5x/plot_testpath_joints.py test/d5x/i3_testpath.gcode out.png
"""

import math
import os
import re
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..",
                                "test", "d5x"))
from d5x_testlib import make_geometry  # noqa: E402


def read_poses(path):
    pos = {"X": 0.0, "Y": 0.0, "Z": 0.0, "A": 0.0, "B": 0.0, "P": 0.0,
           "Q": 0.0}
    out = []
    for line in open(path):
        line = line.split(";")[0].strip().upper()
        if not line.startswith("G1"):
            continue
        for k, v in re.findall(r"([XYZABPQ])([-+]?[0-9.]+)", line):
            pos[k] = float(v)
        out.append([pos[k] for k in "XYZABPQ"])
    return out


def main():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from d5x_twin import Kinematics, load_machine

    src, dst = sys.argv[1], sys.argv[2]
    mod, geo = make_geometry()
    kin = Kinematics(load_machine())
    poses = read_poses(src)
    xs, cj, tj = [], [], []
    for k in range(1, len(poses)):
        a = geo.pose7(*poses[k - 1])
        b = geo.pose7(*poses[k])
        for s in np.linspace(0.0, 1.0, 11)[(1 if k > 1 else 0):]:
            p7 = [u + (v - u) * s for u, v in zip(a, b)]
            xs.append(k - 1 + s)
            cj.append(geo.joints(p7))
            x, y, z, aa, bb, i, j = p7
            bp = kin.bed.pose(aa, bb, 0.0)
            pb = bp.R.T @ (np.array([x, y, z]) - bp.p)
            kk = math.sqrt(max(0.0, 1.0 - i * i - j * j))
            nb = bp.R.T @ np.array([i, j, kk])
            st = kin.state(pb, nb, (aa, bb), 3)
            tj.append(list(st.head.zc) + list(st.bed.slider))
    cj, tj = np.array(cj), np.array(tj)
    dev = np.abs(cj - tj).max()
    fig, axs = plt.subplots(3, 1, figsize=(11, 9), sharex=True)
    names = ["A1", "A2", "B1", "B2", "C1", "C2"]
    for c in range(6):
        axs[0].plot(xs, cj[:, c], lw=1.2, label=names[c])
        axs[0].plot(xs[::5], tj[::5, c], "k.", ms=2)
    axs[0].set_ylabel("Wagen-Gelenkhoehe [mm]")
    axs[0].legend(ncol=6, fontsize=8)
    for c in range(3):
        axs[1].plot(xs, cj[:, 6 + c], lw=1.2, label="Bett " + "ABC"[c])
        axs[1].plot(xs[::5], tj[::5, 6 + c], "k.", ms=2)
    axs[1].set_ylabel("Bettschlitten [mm]")
    axs[1].legend(ncol=3, fontsize=8)
    axs[2].semilogy(xs, np.maximum(np.abs(cj - tj).max(axis=1), 1e-16), lw=1)
    axs[2].set_ylabel("|C - Twin| max [mm]")
    axs[2].set_xlabel("Segment der I3-Testbahn (je 10 Zwischenpunkte)")
    fig.suptitle("D5X AP9: Gelenkverlaeufe der I3-Testbahn (Linien: C-Kinematik,"
                 " Punkte: Twin), max. Abweichung %.1e mm" % dev)
    fig.tight_layout()
    fig.savefig(dst, dpi=130)
    print("max deviation", dev, "samples", len(xs))


if __name__ == "__main__":
    main()
