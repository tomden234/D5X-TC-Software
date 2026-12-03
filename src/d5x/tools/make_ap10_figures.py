#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - figures of work package AP10 (dynamic tilting).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Figures for AP10 from the twin evaluation (ap10_twin_eval.py --series), the slicer reports and the
tilt limit table of the twin.

    python src/d5x/tools/make_ap10_figures.py --dir <AP10 result folder>

Expects in <dir>/auswertung: knie_ap8.npz/.json (AP8 program, angles per layer), knie_q05.npz/.json
(AP10, quality 0.5), pk_ap10.npz/.json (test body), plans *_plan.json, and in <dir>/beispiel_gcode the
reports of the quality sweep; resources/d5x/machine/d5x_tilt_limits.json of the slicer repository.
"""
import argparse
import json
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

# reference palette (dataviz skill): categorical slots in fixed order, text inks, recessive grid
C = {"ap10": "#257de0", "ap8": "#f47230", "aqua": "#00b894", "yellow": "#f2a600", "magenta": "#ee7fac",
     "green": "#008a17", "violet": "#6a4ce2", "ink": "#191919", "ink2": "#666666", "grid": "#e6e6e6", "limit": "#666666"}
plt.rcParams.update({"font.size": 9.5, "axes.edgecolor": C["ink2"], "axes.labelcolor": C["ink"], "xtick.color": C["ink2"],
                     "ytick.color": C["ink2"], "axes.grid": True, "grid.color": C["grid"], "grid.linewidth": 0.8,
                     "axes.spines.top": False, "axes.spines.right": False, "lines.linewidth": 1.6, "legend.frameon": False,
                     "figure.dpi": 130})


def load(d, name):
    z = np.load(os.path.join(d, name + ".npz"))
    j = json.load(open(os.path.join(d, name + ".json"), encoding="utf-8"))
    return z, j


def limit(ax, y, text):
    ax.axhline(y, color=C["limit"], lw=1, ls=":")
    ax.text(ax.get_xlim()[1], y, " " + text, va="bottom", ha="right", color=C["ink2"], fontsize=8.5)


def fan_window(z, pad=8.0):
    """Time range in which the bed tilts (fan transition)."""
    t, r = z["t"], z["bed_rate"]
    on = np.where(r > 1e-4)[0]
    if len(on) == 0:
        return float(t[0]), float(t[-1])
    return float(t[on[0]] - pad), float(t[on[-1]] + pad)


def fig_angles(a8, a10, out):
    z8, j8 = a8
    z10, j10 = a10
    t0_8, t1_8 = fan_window(z8)
    t0_10, t1_10 = fan_window(z10)
    fig, axs = plt.subplots(3, 1, figsize=(10, 8.4))
    ax = axs[0]
    for z, t0, lab, col in ((z8, t0_8, "AP8: Winkel je Schicht (Stufen)", C["ap8"]), (z10, t0_10, "AP10: dynamisch geglättet (Qualität 0,5)", C["ap10"])):
        m = (z["t"] >= t0) & (z["t"] <= t0 + max(t1_8 - t0_8, t1_10 - t0_10))
        ax.plot(z["t"][m] - t0, -z["B"][m], color=col, label=lab)
    ax.set_ylabel("Bettneigung −B [°]")
    ax.set_xlabel("Zeit ab Beginn des Fächers [s]")
    ax.set_title("Bettwinkel über dem ganzen Übergang (Fächer 0° → 45°, Knie 45° nach +x)", loc="left", fontsize=10)
    ax.legend(loc="upper left")
    # zoom: three layers in the middle of the fan
    ax = axs[1]
    for z, (t0, t1), lab, col in ((z8, (t0_8, t1_8), "AP8", C["ap8"]), (z10, (t0_10, t1_10), "AP10", C["ap10"])):
        mid = 0.5 * (t0 + t1)
        m = (z["t"] >= mid - 8) & (z["t"] <= mid + 8)
        ax.plot(z["t"][m] - mid, -z["B"][m], color=col, label=lab)
    ax.set_ylabel("−B [°]")
    ax.set_xlabel("Zeit relativ zur Mitte des Fächers [s]")
    ax.set_title("Ausschnitt 16 s: AP8 kippt in Sprüngen beim Schichtwechsel, AP10 während des Druckens", loc="left", fontsize=10)
    ax.legend(loc="upper left")
    ax = axs[2]
    for z, (t0, t1), lab, col in ((z8, (t0_8, t1_8), "AP8", C["ap8"]), (z10, (t0_10, t1_10), "AP10", C["ap10"])):
        mid = 0.5 * (t0 + t1)
        m = (z["t"] >= mid - 8) & (z["t"] <= mid + 8)
        ax.plot(z["t"][m] - mid, z["bed_rate"][m], color=col, label=lab)
    ax.set_xlim(-8, 8)
    limit(ax, j10["limits_i1"].get("tilt_rate_max", 8.0), "Grenze 8 °/s (I1)")
    ax.set_ylabel("Kipprate Bett [°/s]")
    ax.set_xlabel("Zeit relativ zur Mitte des Fächers [s]")
    ax.legend(loc="upper left")
    fig.suptitle("AP10 – Winkelverläufe vorher (AP8) / nachher (AP10), geplant mit dem Kalico-Look-ahead", x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_rates(a8, a10, out):
    z8, j8 = a8
    z10, j10 = a10
    fig, axs = plt.subplots(3, 2, figsize=(11, 8.2), sharex="col")
    lim = j10["limits_i1"]
    rows = (("bed_rate", "Kipprate [°/s]", lim.get("tilt_rate_max", 8.0), "Grenze 8 °/s"),
            ("bed_acc", "Kippbeschleunigung [°/s²]", lim.get("tilt_accel_max", 80.0), "Grenze 80 °/s²"),
            ("bed_jerk", "Kippruck [°/s³]", 10 * lim.get("tilt_accel_max", 80.0), "Annahme 800 °/s³"))
    for col_i, (z, lab, col) in enumerate(((z8, "AP8 (Winkel je Schicht)", C["ap8"]), (z10, "AP10 (dynamisch, Qualität 0,5)", C["ap10"]))):
        t0, t1 = fan_window(z)
        mid = 0.5 * (t0 + t1)
        m = (z["t"] >= mid - 10) & (z["t"] <= mid + 10)
        for r_i, (key, ylab, lv, ltxt) in enumerate(rows):
            ax = axs[r_i, col_i]
            ax.plot(z["t"][m] - mid, z[key][m], color=col, lw=1.2)
            ax.set_xlim(-10, 10)
            top = max(lv * 1.15, float(np.max(z[key][m])) * 1.1)
            ax.set_ylim(0, top)
            limit(ax, lv, ltxt)
            if col_i == 0:
                ax.set_ylabel(ylab)
            if r_i == 0:
                ax.set_title(lab + "\nmax. %.2f °/s · %.0f °/s² · %.0f °/s³" % (
                    float(np.max(z["bed_rate"])), float(np.max(z["bed_acc"])), float(np.max(z["bed_jerk"]))), loc="left", fontsize=9.5)
        axs[2, col_i].set_xlabel("Zeit relativ zur Mitte des Fächers [s]")
    fig.suptitle("AP10 – Rate, Beschleunigung und Ruck des Betts (nach zweifacher 10-ms-Mittelung = Antriebsbandbreite), 20-s-Ausschnitt",
                 x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_motor(a8, a10, pk, out):
    fig, axs = plt.subplots(2, 1, figsize=(10.5, 7.2))
    for ax, key, hold, title in ((axs[0], "bed_tq", "Tb", "Bettmotoren (3, Kugelgewinde)"), (axs[1], "head_tq", "Th", "Delta-Motoren (6, Riemen)")):
        for (z, j), lab, col in ((a8, "Knie AP8", C["ap8"]), (a10, "Knie AP10", C["ap10"]), (pk, "Prüfkörper PK-AP10 (AP10)", C["aqua"])):
            if z is None or len(z["dyn_t"]) == 0:
                continue
            T = float(z[hold])
            y = np.max(z[key], axis=1) / T
            ax.plot(z["dyn_t"], y, color=col, lw=0.9, label="%s: max. %.1f %% des Haltemoments" % (lab, 100 * y.max()))
        z, j = a10
        T = float(z[hold])
        ax.set_ylabel("|Moment| / Haltemoment")
        ax.set_title(title + " – Haltemoment %.2f Nm%s" % (T, " (Platzhalter DT1-F2)" if key == "bed_tq" else ""), loc="left", fontsize=10)
        ax.set_ylim(0, None)
        lim = 0.7 / 2.0
        ax.axhline(lim, color=C["limit"], lw=1, ls=":")
        ax.text(ax.get_xlim()[1], lim, "verfügbar bis Eckdrehzahl: 0,7 × Haltemoment / Sicherheit 2 ", va="bottom", ha="right", color=C["ink2"], fontsize=8.5)
        ax.legend(loc="upper left", fontsize=8.5)
    axs[1].set_xlabel("Druckzeit [s]")
    fig.suptitle("AP10 – Motorlast im Digital Twin (inverse Dynamik DT2, Zuladung = fertiges Teil)", x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_deviation(a8, a10, pk, out):
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.4))
    ax = axs[0]
    for (z, j), lab, col in ((a8, "Knie AP8", C["ap8"]), (a10, "Knie AP10", C["ap10"]), (pk, "PK-AP10", C["aqua"])):
        if z is None:
            continue
        d = z["dev"][z["dev_ext"]] * 1000.0
        ax.hist(d, bins=np.linspace(0, max(12.0, float(d.max()) * 1.05), 60), histtype="step", color=col, lw=1.6,
                label="%s: max. %.1f µm" % (lab, d.max()))
    ax.axvline(10.0, color=C["limit"], lw=1, ls=":")
    ax.text(10.0, ax.get_ylim()[1] * 0.95, " Toleranz Slicer 10 µm", color=C["ink2"], fontsize=8.5, va="top")
    ax.set_yscale("log")
    ax.set_xlabel("Abweichung der Düsenspitze von der Sollbahn im Bettsystem [µm]")
    ax.set_ylabel("Abtastpunkte (5 ms) beim Extrudieren")
    ax.set_title("Bahnabweichung (Twin-Kinematik)", loc="left", fontsize=10)
    ax.legend(loc="upper right", fontsize=8.5)
    ax = axs[1]
    for (z, j), lab, col in ((a8, "Knie AP8", C["ap8"]), (a10, "Knie AP10", C["ap10"]), (pk, "PK-AP10", C["aqua"])):
        if z is None:
            continue
        d = z["axdev"][z["dev_ext"]]
        ax.hist(d, bins=np.linspace(0, max(1.0, float(d.max()) * 1.05), 50), histtype="step", color=col, lw=1.6,
                label="%s: max. %.2f°" % (lab, d.max()))
    ax.set_yscale("log")
    ax.set_xlabel("Winkel Werkzeugachse ↔ Schichtorientierung (AP8-Soll) [°]")
    ax.set_ylabel("Abtastpunkte (5 ms) beim Extrudieren")
    ax.set_title("Orientierungsabweichung durch die Glättung", loc="left", fontsize=10)
    ax.legend(loc="upper right", fontsize=8.5)
    fig.suptitle("AP10 – Düsenabweichung im Twin (Firmware-Planung, Interpolation linear in Welt-XYZ / A B / i j)", x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_quality(rows, out):
    fig, axs = plt.subplots(1, 4, figsize=(12, 3.6))
    labels = [r["label"] for r in rows]
    x = np.arange(len(rows))
    cols = [C["ap8"]] + [C["ap10"]] * (len(rows) - 1)
    for ax, key, title, fmt in ((axs[0], "time", "Druckzeit (Firmware-Planung) [s]", "%.0f"),
                                (axs[1], "rate", "max. Kipprate Bett [°/s]", "%.2f"),
                                (axs[2], "stops", "Halte an Winkelbewegungen", "%d"),
                                (axs[3], "dev", "max. Achsabweichung [°]", "%.2f")):
        vals = [r[key] for r in rows]
        ax.bar(x, vals, color=cols, width=0.6)
        for xi, v in zip(x, vals):
            ax.text(xi, v, fmt % v, ha="center", va="bottom", color=C["ink"], fontsize=8.5)
        ax.set_xticks(x)
        ax.set_xticklabels(labels, fontsize=8.5)
        ax.set_title(title, loc="left", fontsize=9.5)
        ax.grid(axis="x", visible=False)
    fig.suptitle("AP10 – Regler Qualität ↔ Zeit (E6) am Knie 45°: AP8 zum Vergleich, AP10 mit Qualität 0 / 0,5 / 1", x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def fig_payload(table, out):
    rows = table["rows"]
    fig, axs = plt.subplots(1, 2, figsize=(11, 4.2))
    combos = sorted({(r["com_height_mm"], r["com_radius_mm"]) for r in rows})
    palette = [C["ap10"], C["ap8"], C["aqua"], C["yellow"], C["magenta"], C["green"]]
    for k, (h, rr) in enumerate(combos):
        sel = sorted([r for r in rows if r["com_height_mm"] == h and r["com_radius_mm"] == rr], key=lambda r: r["mass_kg"])
        m = [r["mass_kg"] for r in sel]
        axs[0].plot(m, [r["tilt_rate_max"] for r in sel], marker="o", ms=4, color=palette[k % len(palette)], label="h %g mm, r %g mm" % (h, rr))
        axs[1].plot(m, [r["utilisation_at_i1_limits"] for r in sel], marker="o", ms=4, color=palette[k % len(palette)], label="h %g mm, r %g mm" % (h, rr))
    rate_i1 = float((table.get("machine") or {}).get("planner", {}).get("tilt_rate_max", 8.0))
    axs[0].axhline(rate_i1, color=C["limit"], lw=1, ls=":")
    axs[0].text(axs[0].get_xlim()[1], rate_i1, "Planergrenze I1: %g °/s " % rate_i1, ha="right", va="bottom", color=C["ink2"], fontsize=8.5)
    axs[0].set_xlabel("Zuladung (Masse des Teils) [kg]")
    axs[0].set_ylabel("größte Kipprate (Motorgrenze) [°/s]")
    axs[0].set_title("Kipprate des Betts über der Zuladung (Twin)", loc="left", fontsize=10)
    axs[0].legend(fontsize=8)
    axs[1].axhline(1.0, color=C["limit"], lw=1, ls=":")
    axs[1].text(axs[1].get_xlim()[1], 1.0, "Grenze (Sicherheit 2) ", ha="right", va="bottom", color=C["ink2"], fontsize=8.5)
    axs[1].set_ylim(0, 1.1)
    axs[1].set_xlabel("Zuladung [kg]")
    axs[1].set_ylabel("Auslastung Bettmotor bei 8 °/s, 80 °/s²")
    axs[1].set_title("Auslastung bei der I1-Planergrenze", loc="left", fontsize=10)
    fig.suptitle("AP10 – Kippgeschwindigkeit mit Zuladung (Bett kippt 0 → 30° → 0, 4 Richtungen; Bettmotor 45 Ncm = Platzhalter)",
                 x=0.01, ha="left", color=C["ink"])
    fig.tight_layout()
    fig.savefig(out, bbox_inches="tight")
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ap.add_argument("--limits", required=True)
    ap.add_argument("--quality-json", help="rows for the quality figure (built by the driver)")
    a = ap.parse_args()
    ev = os.path.join(a.dir, "auswertung")
    img = os.path.join(a.dir, "bilder")
    os.makedirs(img, exist_ok=True)
    a8 = load(ev, "knie_ap8")
    a10 = load(ev, "knie_q05")
    pk = load(ev, "pk_ap10") if os.path.exists(os.path.join(ev, "pk_ap10.npz")) else (None, None)
    fig_angles(a8, a10, os.path.join(img, "AP10_winkel_vorher_nachher.png"))
    fig_rates(a8, a10, os.path.join(img, "AP10_rate_beschleunigung_ruck.png"))
    fig_motor(a8, a10, pk, os.path.join(img, "AP10_motorlast.png"))
    fig_deviation(a8, a10, pk, os.path.join(img, "AP10_duesenabweichung.png"))
    if a.quality_json:
        fig_quality(json.load(open(a.quality_json, encoding="utf-8")), os.path.join(img, "AP10_regler_qualitaet_zeit.png"))
    fig_payload(json.load(open(a.limits, encoding="utf-8")), os.path.join(img, "AP10_kipprate_zuladung.png"))
    print("figures written to", img)


if __name__ == "__main__":
    main()
