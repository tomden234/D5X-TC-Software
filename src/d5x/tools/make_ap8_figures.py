#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - figures of the AP8 result (tilted layers, axis curves, path in the twin).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (venv with d5x_twin and matplotlib):
    python src/d5x/tools/make_ap8_figures.py <path.csv> <report.json> <out dir> [--prefix AP8_knie] [--render-twin]
<path.csv> and <report.json> come from d5x_tilt_slice (--path-csv, --report).
"""
import argparse
import csv
import json
import math
import os

import numpy as np

COL = {"rigid0": "#2F6FB3", "fan1": "#E07B39", "rigid1": "#2A9D8F", "fan2": "#C0392B", "rigid2": "#8E44AD"}


def load(path_csv):
    rows = list(csv.DictReader(open(path_csv, encoding="utf-8")))
    f = lambda k: np.array([float(r[k]) for r in rows])
    d = {k: f(k) for k in ("x_bed", "y_bed", "z_bed", "nx_bed", "ny_bed", "nz_bed", "a", "b", "x_world", "y_world", "z_world", "P", "Q", "e", "f")}
    d["piece"] = np.array([r["piece"] for r in rows])
    d["kind"] = np.array([r["kind"] for r in rows])
    d["line"] = np.array([int(r["line"]) for r in rows])
    return d


def fig_layers(d, out, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ext = d["kind"] == "extrude"
    fig = plt.figure(figsize=(13, 6.2))
    ax = fig.add_subplot(1, 2, 1, projection="3d")
    prev = None
    for piece in dict.fromkeys(d["piece"]):
        m = (d["piece"] == piece)
        idx = np.where(m)[0]
        # draw extrusion segments (consecutive extrude rows)
        xs, ys, zs = [], [], []
        for i in idx:
            if ext[i] and i > 0 and (ext[i - 1] or d["kind"][i - 1] in ("travel", "join")):
                xs += [d["x_bed"][i - 1], d["x_bed"][i], np.nan]
                ys += [d["y_bed"][i - 1], d["y_bed"][i], np.nan]
                zs += [d["z_bed"][i - 1], d["z_bed"][i], np.nan]
        ax.plot(xs, ys, zs, lw=0.35, color=COL.get(piece, "#555555"), label=piece)
    ax.set_xlabel("x Bett [mm]"); ax.set_ylabel("y Bett [mm]"); ax.set_zlabel("z Bett [mm]")
    rng = max(np.ptp(d["x_bed"][ext]), np.ptp(d["y_bed"][ext]), np.ptp(d["z_bed"][ext])) / 2 + 2
    cx, cy, cz = (np.mean([d[k][ext].min(), d[k][ext].max()]) for k in ("x_bed", "y_bed", "z_bed"))
    ax.set_xlim(cx - rng, cx + rng); ax.set_ylim(cy - rng, cy + rng); ax.set_zlim(max(0, cz - rng), cz + rng)
    ax.view_init(elev=12, azim=-80)
    ax.legend(fontsize=8, loc="upper left")
    ax.set_title("Extrusionsbahnen im Bettsystem", fontsize=10)
    # side cut: points close to the plane through the part centre that contains the lean direction
    ax2 = fig.add_subplot(1, 2, 2)
    n_last = np.array([d["nx_bed"][-1], d["ny_bed"][-1], d["nz_bed"][-1]])
    lean = n_last[:2] / (np.linalg.norm(n_last[:2]) + 1e-12)
    if np.linalg.norm(n_last[:2]) < 1e-6:
        lean = np.array([1.0, 0.0])
    side = np.array([-lean[1], lean[0]])
    c0 = np.array([np.mean(d["x_bed"][ext]), np.mean(d["y_bed"][ext])])
    u = (d["x_bed"] - c0[0]) * lean[0] + (d["y_bed"] - c0[1]) * lean[1]
    v = (d["x_bed"] - c0[0]) * side[0] + (d["y_bed"] - c0[1]) * side[1]
    # intersections of the extrusion segments with the mid plane v = 0 (one dot per crossing)
    i1 = np.where(ext[1:])[0] + 1
    i0 = i1 - 1
    cross = (v[i0] * v[i1] < 0)
    i0, i1 = i0[cross], i1[cross]
    t = v[i0] / (v[i0] - v[i1])
    uc = u[i0] + t * (u[i1] - u[i0])
    zc = d["z_bed"][i0] + t * (d["z_bed"][i1] - d["z_bed"][i0])
    pc = d["piece"][i1]
    for piece in dict.fromkeys(d["piece"]):
        m = pc == piece
        ax2.scatter(uc[m], zc[m], s=0.6, color=COL.get(piece, "#555555"), label=piece)
    # layer normals as arrows every few layers
    ax2.set_aspect("equal")
    ax2.set_xlabel("Richtung der Neigung [mm]"); ax2.set_ylabel("z Bett [mm]")
    ax2.set_title("Schnitt durch die Mitte (Bahnen schneiden die Ebene): senkrecht, Fächer, geneigt", fontsize=10)
    ax2.grid(alpha=0.3)
    ax2.legend(fontsize=8, markerscale=6)
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=140)
    plt.close(fig)


def fig_axes(d, out, title):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    i = np.arange(len(d["a"]))
    tilt_bed = np.degrees(np.arccos(np.clip(np.cos(np.radians(d["a"])) * np.cos(np.radians(d["b"])), -1, 1)))
    fig, axs = plt.subplots(3, 1, figsize=(11, 8), sharex=True)
    axs[0].plot(i, d["a"], label="A (Bett um X)", lw=1)
    axs[0].plot(i, d["b"], label="B (Bett um Y)", lw=1)
    axs[0].plot(i, tilt_bed, label="Bettneigung gesamt", lw=1.4, color="k")
    axs[0].set_ylabel("Grad"); axs[0].legend(fontsize=8); axs[0].grid(alpha=0.3)
    axs[1].plot(i, d["P"], label="P (Kopfneigung)", lw=1.2, color="#E07B39")
    q = np.where(d["P"] > 1e-4, d["Q"], np.nan)
    ax1b = axs[1].twinx()
    ax1b.plot(i, q, ".", ms=1, color="#888888", label="Q (Azimut)")
    ax1b.set_ylabel("Q [Grad]")
    axs[1].set_ylabel("P [Grad]"); axs[1].legend(fontsize=8, loc="upper left"); axs[1].grid(alpha=0.3)
    shift = np.hypot(d["x_world"] - d["x_bed"], d["y_world"] - d["y_bed"])
    axs[2].plot(i, d["z_bed"], label="z Düse im Bettsystem", lw=1)
    axs[2].plot(i, d["z_world"], label="Z im G-Code (Welt, RTCP)", lw=1)
    axs[2].plot(i, shift, label="|XY Welt − XY Bett|", lw=1)
    axs[2].set_ylabel("mm"); axs[2].set_xlabel("G1-Zeile (Index)"); axs[2].legend(fontsize=8); axs[2].grid(alpha=0.3)
    for ax in axs:
        for p, c in zip(*np.unique(d["piece"], return_index=True)):
            ax.axvline(c, color=COL.get(p, "#999"), lw=0.8, ls="--")
    fig.suptitle(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(out, dpi=130)
    plt.close(fig)


def fig_twin(d, out, title, frac=0.85):
    """Machine pose (twin, CAD hulls) at a point of the last piece plus the printed path in world coordinates."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    from d5x_twin import Kinematics, load_machine
    from d5x_twin.geometry import Scene

    kin = Kinematics(load_machine())
    sc = Scene(kin, mode="hull")
    ext = np.where(d["kind"] == "extrude")[0]
    k = ext[int(frac * (len(ext) - 1))]
    st = kin.state([d["x_bed"][k], d["y_bed"][k], d["z_bed"][k]], [d["nx_bed"][k], d["ny_bed"][k], d["nz_bed"][k]], (d["a"][k], d["b"][k]), tool=0)
    meshes = sc.posed_meshes(st, which="hull")
    colors = {"bed": "#2F5FB3", "head": "#B07A3B", "static": "#BBBBBB"}
    fig = plt.figure(figsize=(13, 7))
    for sp, (elev, azim, zoom) in enumerate(((16, -62, False), (1, -90, True))):
        ax = fig.add_subplot(1, 2, sp + 1, projection="3d")
        for name, m in meshes.items():
            if name == "static":
                if zoom:
                    continue
                cen = m.triangles_center
                keep = (np.abs(cen[:, 0]) < 520) & (cen[:, 1] > -480) & (cen[:, 1] < 480) & (cen[:, 2] < 1400) & (cen[:, 2] > -320)
                tris, alpha = m.triangles[keep][::3], 0.06
            else:
                tris, alpha = m.triangles, ((0.18 if name == "bed" else 0.5) if zoom else 0.85)
                if zoom:  # only what is near the nozzle
                    keep = np.linalg.norm(m.triangles_center - st.tcp_world, axis=1) < 140
                    tris = m.triangles[keep]
            c = colors.get(name, "#555555" if name.startswith(("arm", "strut")) else "#8E949B")
            ax.add_collection3d(Poly3DCollection(tris, facecolor=c, edgecolor="none", alpha=alpha))
        # printed path up to k, moved with the bed into the world frame at the current pose
        R, p = st.bed.R, st.bed.p
        pts = np.stack([d["x_bed"][: k + 1], d["y_bed"][: k + 1], d["z_bed"][: k + 1]], 1)
        e = d["kind"][: k + 1] == "extrude"
        w = pts @ R.T + p
        w[~e] = np.nan
        ax.plot(w[:, 0], w[:, 1], w[:, 2], lw=0.9 if zoom else 0.6, color="#E63946", zorder=10)
        tcp = st.tcp_world
        if zoom:
            r = 45
            ax.set_xlim(tcp[0] - r, tcp[0] + r); ax.set_ylim(tcp[1] - r, tcp[1] + r); ax.set_zlim(tcp[2] - 50, tcp[2] + 40)
            ax.set_box_aspect((2 * r, 2 * r, 90))
            ax.set_title("Ausschnitt, Blick entlang +y: Teil (rot) senkrecht unter der geneigten Düse", fontsize=9)
        else:
            ax.set_xlim(-500, 500); ax.set_ylim(-500, 500); ax.set_zlim(-350, 1350)
            ax.set_box_aspect((1000, 1000, 1700))
        ax.view_init(elev=elev, azim=azim)
        ax.set_axis_off()
    P = math.degrees(math.acos(min(1.0, max(-1.0, st.axis_world[2]))))
    fig.suptitle(f"{title}\nBett {st.bed.tilt:.1f}° (A {d['a'][k]:.1f}°, B {d['b'][k]:.1f}°), Kopf {P:.1f}°, "
                 f"Bettmitte verschoben um {np.linalg.norm(st.bed.p[:2]):.1f} mm (RTCP)", fontsize=10)
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(out, dpi=115)
    plt.close(fig)
    return dict(index=int(k), bed_tilt=float(st.bed.tilt), head_tilt=P, centre_shift=float(np.linalg.norm(st.bed.p[:2])))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path_csv")
    ap.add_argument("report")
    ap.add_argument("outdir")
    ap.add_argument("--prefix", default="AP8_knie")
    ap.add_argument("--title", default="Knie 12 × 12 mm, 45° geneigt")
    ap.add_argument("--render-twin", action="store_true")
    a = ap.parse_args()
    os.makedirs(a.outdir, exist_ok=True)
    d = load(a.path_csv)
    rep = json.load(open(a.report, encoding="utf-8"))
    st = rep["result"]["stats"]
    sub = f"bis {st['max_bed_tilt_deg']:.1f}° Bett + {st['max_head_tilt_deg']:.1f}° Kopf, max. Interpolationsfehler {st['max_interpolation_error_mm']:.4f} mm"
    fig_layers(d, os.path.join(a.outdir, f"{a.prefix}_schichten.png"), f"{a.title}: gekippte Schichten ({sub})")
    fig_axes(d, os.path.join(a.outdir, f"{a.prefix}_achsen.png"), f"{a.title}: Achsen im I3-G-Code (A B P Q, Welt-Z, RTCP)")
    if a.render_twin:
        info = fig_twin(d, os.path.join(a.outdir, f"{a.prefix}_twin.png"), f"{a.title}: Pose im Digital Twin (CAD-Hüllen) mit gedruckter Bahn")
        print("twin pose", info)
    print("figures written to", a.outdir)


if __name__ == "__main__":
    main()
