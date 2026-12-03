#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP12 figures for the report (PNG).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Renders the AP12 figures from d5x_cmyk_cli results.

    python make_ap12_images.py --cli <d5x_cmyk_cli.exe> --models <make_cmyk_testmodels output> --out <bilder dir>
                               [--measured name=stats.json ...]

--measured adds tool change counts measured in sliced G-code (slice_with_orca.py stats.json), e.g.
  --measured "Orca 2.5.3=ref/stats.json" --measured "D5X Toleranz 1=d5x/stats.json"
Needs numpy and matplotlib.
"""
import argparse
import json
import subprocess
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

from cmyk_common import Cli, cost, hex_to_rgb, srgb_to_lab  # noqa: E402

COLORCHECKER = [
    ("Dark skin", "#735244"), ("Light skin", "#C29682"), ("Blue sky", "#627A9D"), ("Foliage", "#576C43"),
    ("Blue flower", "#8580B1"), ("Bluish green", "#67BDAA"), ("Orange", "#D67E2C"), ("Purplish blue", "#505BA6"),
    ("Moderate red", "#C15A63"), ("Purple", "#5E3C6C"), ("Yellow green", "#9DBC40"), ("Orange yellow", "#E0A32E"),
    ("Blue", "#383D96"), ("Green", "#469449"), ("Red", "#AF363C"), ("Yellow", "#E7C71F"),
    ("Magenta", "#BB5695"), ("Cyan", "#0885A1"), ("White", "#F3F3F2"), ("Neutral 8", "#C8C8C8"),
    ("Neutral 6.5", "#A0A0A0"), ("Neutral 5", "#7A7A79"), ("Neutral 3.5", "#555555"), ("Black", "#343434"),
]
DPI = 130
plt.rcParams.update({"font.size": 9, "axes.titlesize": 10, "figure.titlesize": 12})


# ---------------------------------------------------------------------------------------------------
def de2000(lab1, lab2):
    """CIEDE2000 for arrays (..., 3), vectorised (same formula as ColorSpace.cpp)."""
    L1, a1, b1 = lab1[..., 0], lab1[..., 1], lab1[..., 2]
    L2, a2, b2 = lab2[..., 0], lab2[..., 1], lab2[..., 2]
    C1, C2 = np.hypot(a1, b1), np.hypot(a2, b2)
    Cb = 0.5 * (C1 + C2)
    G = 0.5 * (1 - np.sqrt(Cb ** 7 / (Cb ** 7 + 25.0 ** 7)))
    a1p, a2p = (1 + G) * a1, (1 + G) * a2
    C1p, C2p = np.hypot(a1p, b1), np.hypot(a2p, b2)
    h1p = np.degrees(np.arctan2(b1, a1p)) % 360
    h2p = np.degrees(np.arctan2(b2, a2p)) % 360
    dLp, dCp = L2 - L1, C2p - C1p
    dh = h2p - h1p
    dh = np.where(dh > 180, dh - 360, np.where(dh < -180, dh + 360, dh))
    dh = np.where(C1p * C2p == 0, 0, dh)
    dHp = 2 * np.sqrt(C1p * C2p) * np.sin(np.radians(dh) / 2)
    Lbp, Cbp = 0.5 * (L1 + L2), 0.5 * (C1p + C2p)
    hs = h1p + h2p
    hbp = np.where(np.abs(h1p - h2p) <= 180, hs / 2, np.where(hs < 360, (hs + 360) / 2, (hs - 360) / 2))
    hbp = np.where(C1p * C2p == 0, hs, hbp)
    T = (1 - 0.17 * np.cos(np.radians(hbp - 30)) + 0.24 * np.cos(np.radians(2 * hbp))
         + 0.32 * np.cos(np.radians(3 * hbp + 6)) - 0.20 * np.cos(np.radians(4 * hbp - 63)))
    dTh = 30 * np.exp(-((hbp - 275) / 25) ** 2)
    RC = 2 * np.sqrt(Cbp ** 7 / (Cbp ** 7 + 25.0 ** 7))
    SL = 1 + 0.015 * (Lbp - 50) ** 2 / np.sqrt(20 + (Lbp - 50) ** 2)
    SC, SH = 1 + 0.045 * Cbp, 1 + 0.015 * Cbp * T
    RT = -np.sin(np.radians(2 * dTh)) * RC
    return np.sqrt((dLp / SL) ** 2 + (dCp / SC) ** 2 + (dHp / SH) ** 2 + RT * (dCp / SC) * (dHp / SH))


def srgb_to_lab_np(rgb):
    rgb = np.asarray(rgb, dtype=float)
    lin = np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)
    M = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ M.T / np.array([0.95047, 1.0, 1.08883])
    d = 6 / 29
    f = np.where(xyz > d ** 3, np.cbrt(xyz), xyz / (3 * d * d) + 4 / 29)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def swatch(ax, x, y, w, h, hexc, text=None, tcolor=None, fs=7):
    ax.add_patch(Rectangle((x, y), w, h, facecolor=hexc, edgecolor="#555555", linewidth=0.4))
    if text:
        L = srgb_to_lab(hex_to_rgb(hexc))[0]
        ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs,
                color=tcolor or ("black" if L > 55 else "white"))


def note(fig, text):
    fig.text(0.01, 0.005, text, fontsize=7, color="#555555", ha="left", va="bottom")


SOURCE = "D5XSlicer AP12, Modell: Hybrid prusa-fdm (Wand) / Zweiflussstapel (Oberseite); Filamentfarben Annahme bis Kalibrierung"


# ---------------------------------------------------------------------------------------------------
def fig_mischfarben(cli, models, out):
    rec = json.loads((models / "farbverlauf" / "recipes.json").read_text(encoding="utf-8"))
    st = json.loads((models / "filamentsatz.json").read_text(encoding="utf-8"))
    fig, ax = plt.subplots(figsize=(12, 6.2))
    ax.set_xlim(0, 16.6)
    ax.set_ylim(-0.6, 9.3)
    ax.axis("off")
    rows = {"A": 4.6, "B": 0.0}
    for r in rec["results"]:
        row, i = r["name"][0], int(r["name"][1:]) - 1
        x0, y0 = 0.6 + i * 2.0, rows[row]
        swatch(ax, x0, y0 + 2.6, 1.8, 1.0, r["target"], r["target"], fs=6.5)
        swatch(ax, x0, y0 + 1.5, 1.8, 1.0, r["best"]["predicted"], r["best"]["predicted"], fs=6.5)
        pr = cli.run("predict", "--set", models / "filamentsatz.json", "--recipe", r["best"]["recipe"]["text"])
        swatch(ax, x0, y0 + 0.4, 1.8, 1.0, pr["top_mean"], pr["top_mean"], fs=6.5)
        ax.text(x0 + 0.9, y0 + 0.25, r["best"]["recipe"]["text"].replace(" ", "\n"), ha="center", va="top", fontsize=6)
        ax.text(x0 + 0.9, y0 + 3.75, f"{r['name']}  ΔE00 {r['best']['de00']:.1f}", ha="center", va="bottom", fontsize=7)
    for row, y0 in rows.items():
        for dy, lab in ((3.1, "Ziel"), (2.0, "Wand\n(simuliert)"), (0.9, "Oberseite\n(simuliert)")):
            ax.text(0.5, y0 + dy, lab, ha="right", va="center", fontsize=7.5)
    tools = ", ".join(f"T{f['tool']} {f['name']} {f['color']}" for f in st["filaments"])
    fig.suptitle("AP12 – Simulierte Mischfarben des Farbverlauf-Testmodells (Regler 0,3)")
    ax.text(0.0, 9.0, f"Filamentsatz: {tools}; n = {st['model']['n']}, Schicht {st['model']['layer_height_mm']} mm",
            fontsize=7.5)
    note(fig, SOURCE + ". Rezept Tn:k = k Schichten Werkzeug n je Zyklus.")
    fig.savefig(out / "AP12_mischfarben_farbverlauf.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def fig_colorchecker(cli, models, out, tmp):
    targets = {"targets": [{"name": n, "color": c} for n, c in COLORCHECKER]}
    tp = tmp / "cc_targets.json"
    tp.write_text(json.dumps(targets), encoding="utf-8")
    sets = {"CMYKW (T0–T4)": models / "filamentsatz.json"}
    rgb_set = tmp / "set_rgb.json"
    cli.run("default-set", "--rgb", out=rgb_set)
    sets["CMYKW + RGB (T0–T7)"] = rgb_set
    results = {k: cli.run("solve", "--set", v, "--targets", tp, "--slider", "0.3") for k, v in sets.items()}
    results0 = {k: cli.run("solve", "--set", v, "--targets", tp, "--slider", "0") for k, v in sets.items()}
    fig, ax = plt.subplots(figsize=(12, 6.0))
    ax.set_xlim(0, 24.5)
    ax.set_ylim(-0.8, 6.8)
    ax.axis("off")
    names = list(sets)
    for i, (n, c) in enumerate(COLORCHECKER):
        x = 0.5 + i
        swatch(ax, x, 4.6, 0.95, 1.2, c)
        for k, name in enumerate(names):
            r = results[name]["results"][i]
            swatch(ax, x, 3.2 - k * 1.9, 0.95, 1.2, r["best"]["predicted"])
            ax.text(x + 0.47, 3.05 - k * 1.9, f"{r['best']['de00']:.1f}", ha="center", va="top", fontsize=6.5)
        ax.text(x + 0.47, 5.9, str(i + 1), ha="center", va="bottom", fontsize=7)
    ax.text(0.4, 5.2, "Ziel", ha="right", va="center", fontsize=8)
    lines = []
    for k, name in enumerate(names):
        des = np.array([r["best"]["de00"] for r in results[name]["results"]])
        des0 = np.array([r["best"]["de00"] for r in results0[name]["results"]])
        cpl = np.array([r["best"]["changes_per_layer"] for r in results[name]["results"]])
        ax.text(0.4, 3.8 - k * 1.9, name, ha="right", va="center", fontsize=8)
        lines.append(f"{name}: ΔE00 Mittel {des.mean():.1f}, Max {des.max():.1f}, ≤3: {np.sum(des <= 3)}/24, "
                     f"Wechsel/Schicht Mittel {cpl.mean():.2f} (Regler 0,3) | Regler 0: ΔE00 Mittel {des0.mean():.1f}")
    ax.text(0.0, -0.75, "\n".join(lines), fontsize=8, va="bottom")
    fig.suptitle("AP12 – ColorChecker (24 Felder, sRGB-Referenz) mit 5 und 8 Filamenten, Zahl = ΔE00")
    note(fig, SOURCE)
    fig.savefig(out / "AP12_mischfarben_colorchecker.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    return {name: {"mean": float(np.mean([r["best"]["de00"] for r in results[name]["results"]])),
                   "max": float(np.max([r["best"]["de00"] for r in results[name]["results"]])),
                   "mean_slider0": float(np.mean([r["best"]["de00"] for r in results0[name]["results"]])),
                   "cpl": float(np.mean([r["best"]["changes_per_layer"] for r in results[name]["results"]]))}
            for name in names}


def fig_streifen(cli, models, out):
    st = json.loads((models / "filamentsatz.json").read_text(encoding="utf-8"))
    col = {f["tool"]: f["color"] for f in st["filaments"]}
    recipes = ["T0:1 T2:1", "T1:1 T2:2", "T0:1 T1:1", "T3:1 T4:2", "T0:1 T1:1 T2:1"]
    fig, axes = plt.subplots(1, len(recipes), figsize=(12, 4.2))
    for ax, rtxt in zip(axes, recipes):
        pr = cli.run("predict", "--set", models / "filamentsatz.json", "--recipe", rtxt)
        seq = pr["recipe"]["sequence"]
        n_layers = 30  # 3 mm at 0.1 mm
        img = np.array([hex_to_rgb(col[seq[i % len(seq)]]) for i in range(n_layers)])[::-1]
        ax.imshow(np.repeat(img[:, None, :], 10, axis=1), extent=(0, 1, 0, 3), aspect="auto", interpolation="nearest")
        ax.add_patch(Rectangle((1.1, 0), 1, 3, facecolor=pr["wall"]))
        ax.add_patch(Rectangle((2.2, 0), 1, 3, facecolor=pr["top_mean"]))
        ax.set_xlim(0, 3.2)
        ax.set_ylim(0, 3)
        ax.set_xticks([0.5, 1.6, 2.7], ["Wand:\nStreifen", "Wand aus\nAbstand", "Ober-\nseite"], fontsize=7)
        ax.set_yticks([0, 1, 2, 3], ["0", "1", "2", "3 mm"], fontsize=7)
        ax.set_title(f"{rtxt}\n{pr['wall']} | Oberseite ΔE00 {pr['top_de00_mean']:.0f}", fontsize=8)
    fig.suptitle("AP12 – Wechselschichten: Streifen an der Wand, gemischter Eindruck aus Abstand, Oberseite")
    note(fig, SOURCE + ". Oberseite = letzte 5 Schichten über der Mischung (Mittel über die Zyklusphase).")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(out / "AP12_wechselschichten_streifen.png", dpi=DPI)
    plt.close(fig)


def run_plan(cli, models, tol, tmp, input_name="plan_input.json"):
    return cli.run("plan", "--set", models / "filamentsatz.json", "--input", models / "farbverlauf" / input_name,
                   "--tolerance", tol, out=tmp / f"plan_{tol}.json")


def fig_schichtplan(cli, models, out, tmp, measured):
    st = json.loads((models / "filamentsatz.json").read_text(encoding="utf-8"))
    col = {f["tool"]: hex_to_rgb(f["color"]) for f in st["filaments"]}
    plan_in = json.loads((models / "farbverlauf" / "plan_input.json").read_text(encoding="utf-8"))
    bands = [r["band"] for r in plan_in["regions"]]
    plans = {"Orca 2.5.3 (Toleranz 0)": run_plan(cli, models, 0, tmp), "D5X (Toleranz 1 Schicht)": run_plan(cli, models, 1, tmp)}
    n_show = 40
    fig, axes = plt.subplots(2, 2, figsize=(12, 8.2), gridspec_kw={"height_ratios": [3, 1]})
    for k, (name, plan) in enumerate(plans.items()):
        ax = axes[0, k]
        img = np.ones((n_show, len(bands), 3))
        for li in range(n_show):
            layer = plan["layers"][li]
            picks = dict(zip(layer["slots"], layer["picks"]))
            for bi, reg in enumerate(plan_in["regions"]):
                t = picks.get(reg["slot"]) if "slot" in reg else reg["tool"]
                img[li, bi] = col.get(t, (1, 1, 1))
        ax.imshow(img, aspect="auto", origin="lower", interpolation="nearest",
                  extent=(-0.5, len(bands) - 0.5, -0.5, n_show - 0.5))
        ax.set_xticks(range(len(bands)), bands, fontsize=7)
        ax.set_ylabel("Schicht")
        ax.set_title(f"{name}: {plan['orca_order_changes']} Wechsel gesamt, "
                     f"{plan['mean_tools_per_layer']:.2f} Werkzeuge/Schicht", fontsize=9)
        for li in range(n_show):
            ax.text(len(bands) - 0.3, li, f"{plan['layers'][li]['changes']}", fontsize=5.5, va="center")
        axb = axes[1, k]
        ch = [l["changes"] for l in plan["layers"]]
        axb.bar(range(len(ch)), ch, color="#00838F" if k else "#888888", width=1.0)
        axb.set_xlabel("Schicht")
        axb.set_ylabel("Wechsel je Schicht")
        axb.set_ylim(0, 6)
    txt = "Gemessen im G-Code (slice_with_orca.py): " + "; ".join(f"{k}: {v} Wechsel" for k, v in measured.items()) \
        if measured else "Nur Simulation"
    fig.suptitle("AP12 – Schichtplan Farbverlauf-Modell (16 Bänder, erste 40 Schichten): welches Werkzeug druckt welches Band")
    note(fig, txt + ". Farbe = gedrucktes Filament, Zahl rechts = Wechsel in der Schicht.")
    fig.tight_layout(rect=(0, 0.03, 1, 0.96))
    fig.savefig(out / "AP12_schichtplan.png", dpi=DPI)
    plt.close(fig)
    return plans


def fig_pareto(cli, models, out, tmp):
    targets = [("Orange", "#E87722"), ("Waldgrün", "#2E8B57"), ("Violett", "#7F3F98"), ("Hautton", "#C29682"),
               ("Himmelblau", "#627A9D"), ("Petrol", "#00838F")]
    tp = tmp / "pareto_targets.json"
    tp.write_text(json.dumps({"targets": [{"name": n, "color": c} for n, c in targets]}), encoding="utf-8")
    fig, ax = plt.subplots(figsize=(9, 5.5))
    sliders = [0.0, 0.3, 0.6, 0.9]
    marks = {0.0: "o", 0.3: "s", 0.6: "^", 0.9: "D"}
    res = {s: cli.run("solve", "--set", models / "filamentsatz.json", "--targets", tp, "--slider", s) for s in sliders}
    for i, (name, c) in enumerate(targets):
        p = res[0.0]["results"][i]["pareto"]
        xs = [q["changes_per_layer"] for q in p]
        ys = [q["de00"] for q in p]
        ax.plot(xs, ys, "-", color=c, lw=1.5, label=f"{name} {c}")
        for s in sliders:
            b = res[s]["results"][i]["best"]
            ax.plot(b["changes_per_layer"], b["de00"], marks[s], color=c, mec="black", ms=7)
    for s in sliders:
        ax.plot([], [], marks[s], color="white", mec="black", label=f"Wahl bei Regler {s:.1f}")
    ax.set_xlabel("Werkzeugwechsel je Schicht (Rezept allein)")
    ax.set_ylabel("Farbabstand ΔE00 zum Ziel")
    ax.set_title("AP12 – Regler „Farbtreue ↔ wenig Wechsel“: Pareto-Front je Zielfarbe und Wahl des Lösers")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=7, ncol=2)
    note(fig, SOURCE + ". Kosten = ΔE00 + λ·Wechsel/Schicht, λ = 4·s/(1−s).")
    fig.savefig(out / "AP12_regler_pareto.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def fig_farbfehler_karte(cli, models, out, tmp):
    # Synthetic "photo": hue across, lightness/saturation down (no external images).
    W, H = 96, 64
    hue = np.linspace(0, 360, W, endpoint=False)
    rows = np.linspace(0, 1, H)
    L = 85 - 60 * rows
    C = 25 + 30 * np.sin(np.pi * rows)
    lab = np.stack([np.repeat(L[:, None], W, 1), C[:, None] * np.cos(np.radians(hue))[None, :],
                    C[:, None] * np.sin(np.radians(hue))[None, :]], axis=-1)
    # Lab -> sRGB (clipped)
    fy = (lab[..., 0] + 16) / 116
    fx, fz = fy + lab[..., 1] / 500, fy - lab[..., 2] / 200
    d = 6 / 29

    def finv(t):
        return np.where(t > d, t ** 3, 3 * d * d * (t - 4 / 29))

    xyz = np.stack([0.95047 * finv(fx), finv(fy), 1.08883 * finv(fz)], -1)
    Minv = np.array([[3.2404542, -1.5371385, -0.4985314], [-0.9692660, 1.8760108, 0.0415560],
                     [0.0556434, -0.2040259, 1.0572252]])
    lin = np.clip(xyz @ Minv.T, 0, 1)
    srgb = np.where(lin <= 0.0031308, lin * 12.92, 1.055 * lin ** (1 / 2.4) - 0.055)
    target_lab = srgb_to_lab_np(srgb)

    results = {}
    for set_name, set_path in (("CMYKW", models / "filamentsatz.json"), ("CMYKW+RGB", tmp / "set_rgb.json")):
        table = cli.run("table", "--set", set_path, out=tmp / f"table_{set_name}.json")
        cand_lab = np.array([e["lab"] for e in table["entries"]])
        cand_rgb = np.array([hex_to_rgb(e["predicted"]) for e in table["entries"]])
        cand_cpl = np.array([e["changes_per_layer"] for e in table["entries"]])
        lam = 4 * 0.3 / 0.7
        flat = target_lab.reshape(-1, 3)
        best = np.empty(len(flat), dtype=int)
        bde = np.empty(len(flat))
        for s in range(0, len(flat), 256):
            de = de2000(flat[s:s + 256, None, :], cand_lab[None, :, :])
            cost_ = de + lam * cand_cpl[None, :]
            idx = np.argmin(cost_, axis=1)
            best[s:s + 256] = idx
            bde[s:s + 256] = de[np.arange(len(idx)), idx]
        results[set_name] = (cand_rgb[best].reshape(H, W, 3), bde.reshape(H, W), cand_cpl[best].reshape(H, W))

    fig, axes = plt.subplots(2, 3, figsize=(12, 6.4))
    axes[0, 0].imshow(srgb, interpolation="nearest")
    axes[0, 0].set_title("Vorlage (synthetisch: Farbton × Helligkeit)")
    for k, name in enumerate(results):
        sim, de, cpl = results[name]
        axes[0, k + 1].imshow(sim, interpolation="nearest")
        axes[0, k + 1].set_title(f"Simulierter Druck {name} (Regler 0,3)")
        im = axes[1, k + 1].imshow(de, cmap="magma_r", vmin=0, vmax=20, interpolation="nearest")
        axes[1, k + 1].set_title(f"ΔE00-Karte {name}: Mittel {de.mean():.1f}, ≤3: {100 * np.mean(de <= 3):.0f} %")
        fig.colorbar(im, ax=axes[1, k + 1], fraction=0.035)
    cplm = results["CMYKW"][2]
    im = axes[1, 0].imshow(cplm, cmap="viridis", vmin=0, vmax=1.5, interpolation="nearest")
    axes[1, 0].set_title(f"Wechsel/Schicht des Rezepts (CMYKW), Mittel {cplm.mean():.2f}")
    fig.colorbar(im, ax=axes[1, 0], fraction=0.035)
    for a in axes.flat:
        a.set_xticks([])
        a.set_yticks([])
    fig.suptitle("AP12 – Farbfehler-Karte: bestes Rezept je Pixel (bis 3 Filamente, Zyklus ≤ 10 Schichten)")
    note(fig, SOURCE + ". Dunkle Stellen der ΔE-Karte = Farben außerhalb des mit diesen Filamenten mischbaren Farbraums.")
    fig.tight_layout(rect=(0, 0.03, 1, 0.95))
    fig.savefig(out / "AP12_farbfehler_karte.png", dpi=DPI)
    plt.close(fig)
    return {k: {"mean_de": float(v[1].mean()), "p_le3": float(np.mean(v[1] <= 3)), "cpl": float(v[2].mean())}
            for k, v in results.items()}


def fig_zeit_abfall(models, out, plans, measured_stats):
    st = json.loads((models / "filamentsatz.json").read_text(encoding="utf-8"))
    costs = st["costs"]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(12, 4.6))
    labels, changes = [], []
    for name, plan in plans.items():
        labels.append(name.replace(" (", "\n(") + "\nSimulation")
        changes.append(plan["orca_order_changes"])
    for name, s in measured_stats.items():
        labels.append(name + "\n(G-Code)")
        changes.append(s)
    hours = [cost(c, costs)["total_time_s"] / 3600 for c in changes]
    grams = [cost(c, costs)["waste_g"] for c in changes]
    x = np.arange(len(labels))
    a1.bar(x - 0.2, hours, 0.4, color="#00838F", label="Zusatzzeit Wechsel + Priming [h]")
    a1b = a1.twinx()
    a1b.bar(x + 0.2, grams, 0.4, color="#F28C28", label="Abfall Prime-Pellets [g]")
    for i, c in enumerate(changes):
        a1.text(i - 0.2, hours[i] + 0.03, f"{c} W.\n{hours[i]:.2f} h", ha="center", va="bottom", fontsize=7)
        a1b.text(i + 0.2, grams[i] + 0.1, f"{grams[i]:.1f} g", ha="center", va="bottom", fontsize=7)
    a1.set_xticks(x, labels, fontsize=7)
    a1.set_ylabel("Stunden")
    a1b.set_ylabel("Gramm")
    a1.set_ylim(0, max(hours) * 1.35)
    a1b.set_ylim(0, max(grams) * 1.35)
    a1.set_title("Farbverlauf-Modell (15 mm, 149 Schichten)")
    h = np.linspace(0, 100, 101)
    for cpl, c in ((0.5, "#7FB3B8"), (1, "#00838F"), (2, "#F28C28"), (4, "#C0392B")):
        n = h / st["model"]["layer_height_mm"] * cpl
        a2.plot(h, n * (costs["tool_change_s"] + costs["prime_wipe_s"]) / 3600, color=c,
                label=f"{cpl:g} Wechsel/Schicht ({n[-1] * costs['purge_mg_per_change'] / 1000:.0f} g bei 100 mm)")
    a2.set_xlabel("Objekthöhe [mm] bei 0,1-mm-Schichten")
    a2.set_ylabel("Zusatzzeit [h]")
    a2.grid(alpha=0.3)
    a2.legend(fontsize=7)
    a2.set_title(f"Faustregel: {costs['tool_change_s']:g} s Wechsel + {costs['prime_wipe_s']:g} s Priming, "
                 f"{costs['purge_mg_per_change']:g} mg je Wechsel")
    fig.suptitle("AP12 – Zeit und Abfall der Werkzeugwechsel (D5X-TC, Prime-Station statt Prime-Tower)")
    note(fig, "14 s je Wechsel: DYNAMIK_v12/Bondtech; 13 mg Prime-Pellet: Prusa INDX (R1); 3 s Priming/Wischen: Annahme.")
    fig.tight_layout(rect=(0, 0.04, 1, 0.94))
    fig.savefig(out / "AP12_zeit_abfall.png", dpi=DPI)
    plt.close(fig)


def fig_kalibrierplatte(cli, models, out):
    plan = json.loads((models / "kalibrierung" / "kalibrierplan.json").read_text(encoding="utf-8"))
    g = plan["geometry"]
    st_path = models / "filamentsatz.json"
    st = json.loads(st_path.read_text(encoding="utf-8"))
    col = {f["tool"]: f["color"] for f in st["filaments"]}
    fig, ax = plt.subplots(figsize=(10, 8.4))
    for p in plan["patches"]:
        x, y = p["x_mm"], p["y_mm"]
        if p["kind"] == "wall":
            pr = cli.run("predict", "--set", st_path, "--recipe", p["recipe"]["text"])
            w, d = g["wall_width_mm"], g["wall_depth_mm"]
            ax.add_patch(Rectangle((x - w / 2, y - d / 2), w, d, facecolor=pr["wall"], edgecolor="black", lw=0.5))
            ax.text(x, y + d / 2 + 0.8, p["id"], ha="center", va="bottom", fontsize=6.5)
            ax.text(x, y - d / 2 - 0.8, p["label"], ha="center", va="top", fontsize=5.2)
        else:
            s = g["top_size_mm"]
            ax.add_patch(Rectangle((x - s / 2, y - s / 2), s, s, facecolor=col[p["base_tool"]], edgecolor="black", lw=0.5))
            m = s * 0.72
            ax.add_patch(Rectangle((x - m / 2, y - m / 2), m, m, facecolor=col[p["recipe"]["components"][0]["tool"]],
                                   alpha=min(1.0, 0.25 * p["cap_layers"]), edgecolor="none"))
            ax.text(x, y, f"{p['id']}\n{p['cap_layers']}×T{p['recipe']['components'][0]['tool']}", ha="center",
                    va="center", fontsize=6, color="#222222",
                    bbox=dict(boxstyle="round,pad=0.15", fc="white", alpha=0.6, lw=0))
    ax.add_patch(plt.Circle((0, 0), 210, fill=False, ls="--", color="#999999"))
    lim = max(abs(p["x_mm"]) for p in plan["patches"]) + 20
    ax.set_xlim(-lim, lim)
    ax.set_ylim(-lim * 0.8, lim * 0.8)
    ax.set_aspect("equal")
    ax.set_xlabel("x [mm] (Bettmitte = 0)")
    ax.set_ylabel("y [mm]")
    ax.set_title(f"AP12 – Kalibrierdruck „Filamentsatz einlernen“: {len(plan['patches'])} Felder "
                 f"(W = Wand-Mischung, D = Deckkraft-Treppe)")
    note(fig, "Wandfelder 16×3×12 mm stehend, Vorderseite messen; Treppen 16×16 mm, 1/2/3/5 Schichten auf Kontrastsockel, Oberseite messen.")
    fig.savefig(out / "AP12_kalibrierplatte.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)


def fig_regler_wirkung(cli, models, out, tmp):
    """Gradient model: solver slider x planner tolerance -> mean dE vs. tool changes."""
    rows = []
    for slider in (0.0, 0.3, 0.6, 0.85):
        d = tmp / f"slider_{slider}"
        d.mkdir(exist_ok=True)
        rec = cli.run("solve", "--set", models / "filamentsatz.json", "--targets", models / "farbverlauf" / "targets.json",
                      "--slider", slider, out=d / "recipes.json")
        mean_de = float(np.mean([r["best"]["de00"] for r in rec["results"]]))
        slots, regions = [], []
        for r in rec["results"]:
            comps = r["best"]["recipe"]["components"]
            if len(comps) == 1:
                regions.append({"tool": comps[0]["tool"], "z_from": 0, "z_to": 15})
            else:
                if r["best"]["recipe"]["text"] not in slots:
                    slots.append(r["best"]["recipe"]["text"])
                regions.append({"slot": slots.index(r["best"]["recipe"]["text"]), "z_from": 0, "z_to": 15})
        pi = {"layer_height_mm": 0.1, "first_layer_height_mm": 0.2, "height_mm": 15, "slots": slots, "regions": regions}
        (d / "plan_input.json").write_text(json.dumps(pi), encoding="utf-8")
        for tol in (0, 1, 2):
            pr = cli.run("plan", "--set", models / "filamentsatz.json", "--input", d / "plan_input.json", "--tolerance", tol)
            extra = max([s["de00"] for s in pr["slot_colours"]] + [0])
            rows.append((slider, tol, mean_de, pr["orca_order_changes"], extra))
    fig, ax = plt.subplots(figsize=(8.5, 5))
    cols = {0: "#888888", 1: "#00838F", 2: "#F28C28"}
    for tol in (0, 1, 2):
        pts = [(r[3], r[2], r[0]) for r in rows if r[1] == tol]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], "-o", color=cols[tol],
                label=f"Planer-Toleranz {tol} Schicht{'en' if tol != 1 else ''}" + (" (= Orca)" if tol == 0 else ""))
        for p in pts:
            ax.annotate(f"s={p[2]:g}", (p[0], p[1]), textcoords="offset points", xytext=(4, 4), fontsize=7)
    ax.set_xlabel("Werkzeugwechsel gesamt (Farbverlauf-Modell, 149 Schichten)")
    ax.set_ylabel("mittlerer ΔE00 der 16 Bänder (Rezept)")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    ax.set_title("AP12 – Wirkung von Regler (Rezeptwahl) und Planer-Toleranz (Schichtfolge)")
    note(fig, "Zusätzlicher Fehler durch die Toleranz (realisiertes Verhältnis): max. ΔE00 "
         + ", ".join(f"{max(r[4] for r in rows if r[1] == t):.2f} (Tol. {t})" for t in (0, 1, 2)))
    fig.savefig(out / "AP12_regler_wirkung.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    return rows


def fig_vollspektrum(cli, models, out, tmp):
    """Full Spectrum palette (24 mixed slots) and the choice of the primaries for the ColorChecker."""
    rec = json.loads((models / "vollspektrum" / "recipes.json").read_text(encoding="utf-8"))
    rgbset = cli.run("default-set", "--rgb", out=tmp / "set8.json")
    names = {f["tool"]: f["name"] for f in rgbset["filaments"]}
    (tmp / "cc_targets.json").write_text(json.dumps(
        {"targets": [{"name": n, "color": c} for n, c in COLORCHECKER]}), encoding="utf-8")
    best = {}
    for k in range(2, 9):
        best[k] = cli.run("primaries", "--set", tmp / "set8.json", "--targets", tmp / "cc_targets.json",
                          "--count", k, out=tmp / "prim.json")["choices"][0]
    fig, (ax, bx) = plt.subplots(1, 2, figsize=(13.5, 5.4), gridspec_kw={"width_ratios": [1.5, 1]})
    ax.set_xlim(0, 6)
    ax.set_ylim(-0.05, 4.05)
    ax.axis("off")
    seq_col = {f["tool"]: f["color"] for f in
               json.loads((models / "filamentsatz.json").read_text(encoding="utf-8"))["filaments"]}
    for n, r in enumerate(rec["results"]):
        x, y = n % 6, 3 - n // 6
        b = r["best"]
        swatch(ax, x + 0.04, y + 0.36, 0.92, 0.56, b["predicted"], f"{r['name']}\n{b['predicted']}", fs=7)
        seq = b["recipe"]["sequence"]
        for i, t in enumerate(seq):  # one cycle, left = first layer
            ax.add_patch(Rectangle((x + 0.04 + 0.92 * i / len(seq), y + 0.2), 0.92 / len(seq), 0.14,
                                   facecolor=seq_col[t], edgecolor="white", linewidth=0.3))
        ax.text(x + 0.5, y + 0.1, b["recipe"]["text"], ha="center", va="center", fontsize=6.5)
    ax.set_title(f"{len(rec['results'])} Mischfarben aus 5 Grundfilamenten (Balken: Schichtfolge eines Zyklus)", fontsize=10)
    ks = list(best)
    bx.plot(ks, [best[k]["mean_de00"] for k in ks], "o-", color="#00838F", label="Mittel")
    bx.plot(ks, [best[k]["max_de00"] for k in ks], "s--", color="#F28C28", label="Maximum")
    for k in ks:
        bx.annotate("\n".join(names[t] for t in best[k]["tools"]), (k, best[k]["max_de00"]), fontsize=6,
                    xytext=(0, 6), textcoords="offset points", ha="center")
    bx.set_xlabel("Anzahl Grundfilamente (beste Auswahl aus 8)")
    bx.set_ylabel("ΔE00 zu ColorChecker (24 Farben)")
    bx.set_ylim(0, max(best[k]["max_de00"] for k in ks) * 1.35)
    bx.grid(alpha=0.3)
    bx.legend(fontsize=8)
    fig.suptitle("AP12 – Full Spectrum: Mischpalette und Auswahl der Grundfarben")
    note(fig, SOURCE)
    fig.savefig(out / "AP12_vollspektrum.png", dpi=DPI, bbox_inches="tight")
    plt.close(fig)
    return {str(k): {"tools": best[k]["tools"], "mean": round(best[k]["mean_de00"], 2),
                     "max": round(best[k]["max_de00"], 2), "recipes": best[k]["recipes"]} for k in ks}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cli", required=True)
    ap.add_argument("--models", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--measured", action="append", default=[], help='"Name=stats.json" from slice_with_orca.py')
    args = ap.parse_args()
    cli = Cli(args.cli)
    models, out = Path(args.models), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / "_ap12_tmp"
    tmp.mkdir(exist_ok=True)
    measured = {}
    for m in args.measured:
        name, path = m.split("=", 1)
        measured[name] = json.loads(Path(path).read_text(encoding="utf-8"))["stats"]["total_changes"]

    summary = {}
    fig_mischfarben(cli, models, out)
    summary["colorchecker"] = fig_colorchecker(cli, models, out, tmp)
    fig_streifen(cli, models, out)
    plans = fig_schichtplan(cli, models, out, tmp, measured)
    summary["plans"] = {k: {"changes": v["orca_order_changes"], "best_order": v["total_changes"],
                            "tools_per_layer": v["mean_tools_per_layer"],
                            "max_slot_de": max(s["de00"] for s in v["slot_colours"])} for k, v in plans.items()}
    fig_pareto(cli, models, out, tmp)
    summary["error_map"] = fig_farbfehler_karte(cli, models, out, tmp)
    fig_zeit_abfall(models, out, plans, measured)
    fig_kalibrierplatte(cli, models, out)
    summary["slider_tolerance"] = fig_regler_wirkung(cli, models, out, tmp)
    summary["full_spectrum"] = fig_vollspektrum(cli, models, out, tmp)
    summary["measured"] = measured
    (out.parent / "ap12_bilder_zahlen.json").write_text(json.dumps(summary, indent=1, ensure_ascii=False),
                                                        encoding="utf-8")
    shutil_rm(tmp)
    print(json.dumps(summary, indent=1, ensure_ascii=False))


def shutil_rm(path):
    import shutil
    shutil.rmtree(path, ignore_errors=True)


if __name__ == "__main__":
    main()
