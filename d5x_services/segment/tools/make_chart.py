#!/usr/bin/env python3
# D5X: AP5 - runtime chart (dot plot, log time axis) from a benchmark run.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usage: python tools/make_chart.py BENCH.json OUT.png [--cuda-factor 40]

Measured CPU times as filled dots, CUDA values as hollow dots = ESTIMATE (CPU time divided by
--cuda-factor; no NVIDIA GPU on the measuring laptop). Colours: validated default categorical
palette slots 1-3 in fixed order (one per test model), marker shape as second encoding.
"""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import matplotlib.ticker  # noqa: E402

MODELS = [("minifigure", "Minifigur", "#257de0", "o"), ("mechanical", "Mechanikteil", "#f47230", "s"),
          ("organic", "Organisch (Hand)", "#00b894", "D")]
ROWS = [
    ("cgal_sdf/auto/fast", "CGAL-SDF · Teile vorschlagen · fast"),
    ("cgal_sdf/auto/normal", "CGAL-SDF · Teile vorschlagen · normal"),
    ("cgal_sdf/auto/high", "CGAL-SDF · Teile vorschlagen · high"),
    ("geosam2/prepare", "GeoSAM2 · Vorbereitung (12 Ansichten)"),
    ("geosam2/click/", "GeoSAM2 · Klick (vorbereitet)"),
    ("geosam2/auto/", "GeoSAM2 · Teile vorschlagen (6 Objekte)"),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("bench")
    ap.add_argument("out")
    ap.add_argument("--cuda-factor", type=float, default=40.0)
    a = ap.parse_args()
    runs = json.loads(Path(a.bench).read_text(encoding="utf-8"))["runs"]
    fig, ax = plt.subplots(figsize=(10.5, 5.8), dpi=150)
    labels = []
    y = 0
    for prefix, label in ROWS:
        found = False
        for mi, (model, _, colour, marker) in enumerate(MODELS):
            vals = [r["wall_s"] for r in runs if r["model"] == model and r["status"] == "ok"
                    and r["kind"].startswith(prefix) and "cached" not in r["kind"]]
            if not vals:
                continue
            found = True
            v = sum(vals) / len(vals)
            off = (mi - 1) * 0.18
            ax.scatter([v], [y + off], s=46, color=colour, marker=marker, edgecolors="white", linewidths=1.5, zorder=3)
            if prefix.startswith("geosam2") and "bf16" not in prefix:
                ax.scatter([v / a.cuda_factor], [y + off], s=46, facecolors="white", edgecolors=colour,
                           marker=marker, linewidths=1.6, zorder=3)
                ax.plot([v / a.cuda_factor, v], [y + off, y + off], color="#d0d0d0", lw=1, zorder=1)
        if found:
            labels.append(label)
            y += 1
    ax.set_yticks(range(len(labels)))
    ax.set_yticklabels(labels, fontsize=9, color="#191919")
    ax.invert_yaxis()
    ax.set_xscale("log")
    ax.set_xlabel("Laufzeit in Sekunden (logarithmisch)", color="#666666")
    ax.grid(axis="x", color="#e8e8e8", lw=0.8)
    ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color("#bbbbbb")
    ax.tick_params(colors="#666666")
    for t in (1, 10, 60, 300):
        ax.axvline(t, color="#f0f0f0", lw=0.6, zorder=0)
    handles = [plt.Line2D([], [], ls="", marker=m, color=c, markersize=7, label=n) for _, n, c, m in MODELS]
    handles.append(plt.Line2D([], [], ls="", marker="o", markerfacecolor="white", markeredgecolor="#666666",
                              markersize=7, label=f"CUDA-Schätzung (CPU ÷ {a.cuda_factor:.0f})"))
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.45, -0.13), ncol=4, frameon=False, fontsize=8.5)
    ax.xaxis.set_major_formatter(matplotlib.ticker.FuncFormatter(lambda v, _: f"{v:g}"))
    ax.set_title("AP5 KI-Teileerkennung – Laufzeiten auf Hendriks Laptop (CPU, Radeon 880M ohne CUDA)",
                 loc="left", fontsize=11, color="#191919")
    fig.tight_layout()
    fig.savefig(a.out, facecolor="white")
    print(a.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
