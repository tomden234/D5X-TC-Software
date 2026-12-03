#!/usr/bin/env python3
# D5X: cross-check of the AP4 sRGB->CIELAB conversion and CIEDE2000 against scikit-image
# (independent implementation). License: AGPL-3.0.
#
#   python crosscheck_ciede2000.py <d5x_color_demo.exe> <work_dir> [pairs]
#
# Needs numpy and scikit-image. Exit code 0 if the largest deviations are below 1e-2 (Lab: scikit-image
# uses the older sRGB matrix 0.412453/0.357580/..., we use 0.4124564/0.3575761/...) and 1e-6 (CIEDE2000
# on the same Lab values). End to end, CIEDE2000's known hue discontinuity for (nearly) opposite hues
# of almost grey colours turns the tiny Lab difference into larger dE jumps for single pairs; the
# script reports how often that happens.
import os
import subprocess
import sys

import numpy as np
from skimage.color import deltaE_ciede2000, rgb2lab


def main():
    exe, work = sys.argv[1], sys.argv[2]
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 20000
    os.makedirs(work, exist_ok=True)
    rng = np.random.default_rng(2026)
    rgb = rng.integers(0, 256, size=(n, 6))
    # Include near-identical and greyish pairs (hue edge cases of CIEDE2000).
    rgb[: n // 10, 3:] = np.clip(rgb[: n // 10, :3] + rng.integers(-3, 4, size=(n // 10, 3)), 0, 255)
    g = rng.integers(0, 256, size=(n // 10, 1))
    rgb[n // 10: n // 5, :] = np.repeat(g, 6, axis=1)
    src = os.path.join(work, "pairs.txt")
    dst = os.path.join(work, "pairs_out.txt")
    np.savetxt(src, rgb, fmt="%d")
    subprocess.run([exe, "--lab-de", src, dst], check=True)
    ours = np.loadtxt(dst)
    lab1 = rgb2lab((rgb[:, :3] / 255.0).reshape(-1, 1, 3), illuminant="D65", observer="2").reshape(-1, 3)
    lab2 = rgb2lab((rgb[:, 3:] / 255.0).reshape(-1, 1, 3), illuminant="D65", observer="2").reshape(-1, 3)
    de_ref = deltaE_ciede2000(lab1, lab2)
    d_lab = max(np.abs(ours[:, 0:3] - lab1).max(), np.abs(ours[:, 3:6] - lab2).max())
    d_de = np.abs(ours[:, 6] - deltaE_ciede2000(ours[:, 0:3], ours[:, 3:6])).max()
    d_de_total = np.abs(ours[:, 6] - de_ref).max()
    print("pairs: %d" % n)
    print("max |Lab ours - Lab skimage|          : %.2e" % d_lab)
    print("max |dE2000 ours - skimage (same Lab)| : %.2e" % d_de)
    diff = np.abs(ours[:, 6] - de_ref)
    print("max |dE2000 ours - skimage (end to end)| : %.2e (99.9 %% quantile %.2e, pairs > 0.01: %d)"
          % (d_de_total, np.quantile(diff, 0.999), int((diff > 0.01).sum())))
    ok = d_lab < 1e-2 and d_de < 1e-6
    print("OK" if ok else "DEVIATION TOO LARGE")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
