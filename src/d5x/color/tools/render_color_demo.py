#!/usr/bin/env python3
# D5X: renders the AP4 report images from the JSON written by d5x_color_demo. License: AGPL-3.0.
#
#   python render_color_demo.py <demo_out_dir> <image_dir>
#
# Needs numpy, Pillow and matplotlib. The 3D views use a small painter's-algorithm rasteriser
# (orthographic, flat shading, 2x supersampling), good enough for convex-ish test models.
import json
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

PETROL = "#1F7A8C"
ORANGE = "#E8731E"
GREY = "#9A9A9A"
BG = "#FAFAF8"


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def render(vertices, faces, face_rgb, size=(520, 640), azim=-25.0, elev=18.0, zoom=1.0, center=None):
    """Orthographic flat-shaded render; face_rgb is an (n, 3) uint8 array."""
    v = np.asarray(vertices, dtype=np.float64)
    f = np.asarray(faces, dtype=np.int64)
    if center is None:
        center = (v.min(axis=0) + v.max(axis=0)) / 2.0
    v = v - center
    a, e = math.radians(azim), math.radians(elev)
    # View: rotate around z by azim, then tilt by elev; camera looks along +y (front = -y side).
    rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, math.cos(e), -math.sin(e)], [0, math.sin(e), math.cos(e)]])
    p = v @ rz.T @ rx.T
    ss = 2
    w, h = size[0] * ss, size[1] * ss
    ext = np.abs(p[:, [0, 2]]).max() * 2.1 / zoom
    scale = min(w, h) / ext
    sx = w / 2 + p[:, 0] * scale
    sy = h / 2 - p[:, 2] * scale
    depth = p[:, 1]
    tri = p[f]
    n = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nl = np.linalg.norm(n, axis=1)
    nl[nl == 0] = 1
    n = n / nl[:, None]
    visible = n[:, 1] < 0  # facing the camera (camera at -y)
    light = np.array([-0.4, -0.8, 0.45])  # towards the light, view space (camera at -y)
    light /= np.linalg.norm(light)
    shade = 0.45 + 0.55 * np.clip(n @ light, 0, 1)
    order = np.argsort(-depth[f].mean(axis=1))  # far to near
    img = Image.new("RGB", (w, h), BG)
    d = ImageDraw.Draw(img)
    cols = np.asarray(face_rgb, dtype=np.float64)
    for i in order:
        if not visible[i]:
            continue
        c = np.clip(cols[i] * shade[i], 0, 255).astype(int)
        pts = [(sx[k], sy[k]) for k in f[i]]
        d.polygon(pts, fill=tuple(c), outline=tuple(c))
    img = img.resize(size, Image.LANCZOS)
    return crop(img)


def crop(img, margin=10):
    """Crops the background around the model."""
    a = np.asarray(img).astype(int)
    bg = np.array(hex_rgb(BG))
    mask = np.abs(a - bg).sum(axis=2) > 12
    ys, xs = np.nonzero(mask)
    if len(xs) == 0:
        return img
    x0, x1 = max(0, xs.min() - margin), min(img.width, xs.max() + margin)
    y0, y1 = max(0, ys.min() - margin), min(img.height, ys.max() + margin)
    return img.crop((x0, y0, x1, y1))


def face_colors(labels, palette_hex):
    pal = np.array([hex_rgb(h) for h in palette_hex], dtype=np.uint8)
    return pal[np.asarray(labels)]


def minifigure_images(mf, out):
    mesh = mf["mesh"]
    combined = mf["combined_colors"]
    orig = face_colors(mf["labels"], combined)
    variants = mf["variants"]
    renders = {}
    renders["orig"] = render(mesh["vertices"], mesh["faces"], orig)
    for key in ("100", "65", "35", "0"):
        renders[key] = render(mesh["vertices"], mesh["faces"], face_colors(variants[key]["labels"], combined))

    # 1) Colour reduction before/after.
    fig = plt.figure(figsize=(15, 9.2), facecolor=BG)
    gs = fig.add_gridspec(2, 3, height_ratios=[3.2, 1.25], hspace=0.12, wspace=0.05)
    titles = [
        ("orig", "Vorher: %d Modellfarben" % (len(mf["label_colors"]) - 1), variants["100"]["original"]),
        ("100", "Nachher: auf 8 Werkzeuge reduziert (CIEDE2000)", variants["100"]["final"]),
        ("35", "Zusätzlich Regler 35 % (wenig Wechsel)", variants["35"]["final"]),
    ]
    for col, (key, title, st) in enumerate(titles):
        ax = fig.add_subplot(gs[0, col])
        ax.imshow(renders[key])
        ax.set_axis_off()
        ax.set_title(title, fontsize=12)
        ax.text(0.5, -0.02, "%d Werkzeugwechsel  ·  +%d min  ·  Prime %.1f g" % (st["total_changes"], round(st["time_s"] / 60), st["prime_g"]),
                transform=ax.transAxes, ha="center", va="top", fontsize=10.5, color="#333333")
    # Mapping table: source colour -> tool, delta E.
    ax = fig.add_subplot(gs[1, :])
    ax.set_axis_off()
    names = mf["label_names"]
    srcs = [i for i in range(1, len(mf["label_colors"])) if mf["label_area_mm2"][i] > 0] if len(mf["label_area_mm2"]) > 1 else []
    tools = mf["tools"]
    tool_names = mf["tool_names"]
    asg = mf["reduction"]["assignment"]
    de = mf["reduction"]["delta_e"]
    ncol = 6
    rows = math.ceil(len(srcs) / ncol)
    for k, s in enumerate(srcs):
        r, c = divmod(k, ncol)
        x0 = c / ncol
        y0 = 1 - (r + 1) / (rows + 0.3)
        ax.add_patch(plt.Rectangle((x0 + 0.005, y0 + 0.02), 0.022, 0.16, color=mf["label_colors"][s], transform=ax.transAxes, ec="#777"))
        ax.text(x0 + 0.032, y0 + 0.10, "→", transform=ax.transAxes, va="center", fontsize=11)
        t = asg[s]
        ax.add_patch(plt.Rectangle((x0 + 0.045, y0 + 0.02), 0.022, 0.16, color=tools[t], transform=ax.transAxes, ec="#777"))
        ax.text(x0 + 0.072, y0 + 0.10, "%s\nT%d  ΔE %.1f" % (names[s][:22], t, de[s]), transform=ax.transAxes, va="center", fontsize=7.8)
    ax.set_title("Zuordnung Modellfarbe → Werkzeug (Filamente wie im D2-Entwurf: T0 Weiß, T1 Schwarz, T2 Rot, T3 Gelb, T4 Blau, T5 Grün, T6 Braun, T7 Grau)",
                 fontsize=10, loc="left")
    fig.suptitle("AP4 Farbreduktion – Testmodell Minifigur (%d Dreiecke, 3 %% Sprenkel wie nach einem Textur-Import)" % len(mesh["faces"]),
                 fontsize=14, x=0.01, ha="left")
    fig.savefig(os.path.join(out, "ap4_farbreduktion_minifigur.png"), dpi=110, facecolor=BG, bbox_inches="tight")
    plt.close(fig)

    # 2) Slider effect.
    sw = mf["sweep"]
    fx = [p["fidelity"] for p in sw]
    ch = [p["changes"] for p in sw]
    tm = [p["time_s"] / 60 for p in sw]
    dE = [p["mean_delta_e"] for p in sw]
    isl = [p["islands"] for p in sw]
    fig = plt.figure(figsize=(15, 9.6), facecolor=BG)
    gs = fig.add_gridspec(2, 4, height_ratios=[2.3, 1.6], hspace=0.25, wspace=0.05)
    for col, key in enumerate(("0", "35", "65", "100")):
        ax = fig.add_subplot(gs[0, col])
        ax.imshow(renders[key])
        ax.set_axis_off()
        st = variants[key]["final"]
        ax.set_title("Regler %s %%: %d Wechsel, +%d min" % (key, st["total_changes"], round(st["time_s"] / 60)), fontsize=11)
    ax = fig.add_subplot(gs[1, :])
    ax.plot(fx, ch, "-o", color=PETROL, label="Werkzeugwechsel (Schätzung)")
    ax.set_xlabel("Regler: 0 % = wenige Wechsel  …  100 % = hohe Farbtreue")
    ax.set_ylabel("Werkzeugwechsel", color=PETROL)
    ax.set_xlim(-2, 102)
    ax.grid(alpha=0.3)
    ax2 = ax.twinx()
    ax2.plot(fx, dE, "-s", color=ORANGE, label="mittlerer Farbfehler ΔE00")
    ax2.set_ylabel("mittlerer Farbfehler ΔE00 (flächengewichtet)", color=ORANGE)
    for x in (35, 65):
        ax.axvline(x, color=GREY, ls=":", lw=1)
    lines = ax.get_lines()[:1] + ax2.get_lines()[:1]
    ax.legend(lines, [l.get_label() for l in lines], loc="upper left")
    ax.text(0.99, 0.04, "Zeit = Wechsel × 14 s (INDX, Annahme)   Prime = Wechsel × 13 mg (Annahme)\n"
                        "Farbinseln: %d (100 %%) → %d (0 %%)" % (isl[-1], isl[0]),
            transform=ax.transAxes, ha="right", va="bottom", fontsize=9, color="#444")
    fig.suptitle("AP4 Regler „Farbtreue ↔ wenig Wechsel“ (G7) – Minifigur, Schicht 0,2 mm", fontsize=14, x=0.01, ha="left")
    fig.savefig(os.path.join(out, "ap4_regler_wirkung.png"), dpi=110, facecolor=BG, bbox_inches="tight")
    plt.close(fig)

    # 3) Changes per layer.
    fig, ax = plt.subplots(figsize=(14, 4.8), facecolor=BG)
    series = [
        (variants["100"]["original"]["changes_per_layer"], "alle %d Modellfarben" % (len(mf["label_colors"]) - 1), "#BBBBBB"),
        (variants["100"]["final"]["changes_per_layer"], "8 Werkzeuge (Regler 100 %)", GREY),
        (variants["65"]["final"]["changes_per_layer"], "Regler 65 %", ORANGE),
        (variants["35"]["final"]["changes_per_layer"], "Regler 35 %", PETROL),
    ]
    for data, label, color in series:
        z = np.arange(len(data)) * 0.2 + 0.1
        ax.step(z, data, where="mid", label="%s: %d" % (label, sum(data)), color=color, lw=1.4)
    ax.set_xlabel("Höhe z [mm]")
    ax.set_ylabel("Wechsel in der Schicht")
    ax.grid(alpha=0.3)
    ax.legend(loc="upper right", fontsize=9)
    ax.set_title("Werkzeugwechsel je Schicht (Minifigur, optimale Reihenfolge je Schicht)", fontsize=12, loc="left")
    fig.savefig(os.path.join(out, "ap4_wechsel_je_schicht.png"), dpi=110, facecolor=BG, bbox_inches="tight")
    plt.close(fig)


def vase_image(v, out):
    mesh = v["mesh"]
    labels = np.asarray(v["labels"])
    lc = v["label_colors"]
    def mapped(asg, pal):
        a = np.asarray(asg)
        pal_rgb = np.array([hex_rgb(h) for h in pal], dtype=np.uint8)
        src = np.zeros((len(lc), 3), dtype=np.uint8)
        for l in range(1, len(lc)):
            src[l] = pal_rgb[a[l]]
        return src[labels]
    views = [
        (face_colors(labels, lc), "Vorher: Farbverlauf, %d Farben" % (len(lc) - 1), None),
        (mapped(v["reduction_tools"]["assignment"], v["tools"]), "8 Werkzeuge (D2-Filamente)", v["reduction_tools"]),
        (mapped(v["reduction_suggested"]["assignment"], v["suggested"]), "8 vorgeschlagene Filamente (k-Medoids)", v["reduction_suggested"]),
        (mapped(v["reduction_mixes"]["assignment"], v["candidates_with_mixes"]), "8 Werkzeuge + %d Mischfarben" % (len(v["candidates_with_mixes"]) - 8), v["reduction_mixes"]),
    ]
    fig = plt.figure(figsize=(16, 7.4), facecolor=BG)
    gs = fig.add_gridspec(1, 4, wspace=0.04)
    for col, (cols, title, red) in enumerate(views):
        ax = fig.add_subplot(gs[0, col])
        ax.imshow(render(mesh["vertices"], mesh["faces"], cols, size=(420, 520), elev=12))
        ax.set_axis_off()
        ax.set_title(title, fontsize=11)
        if red is not None:
            txt = "ΔE00 Mittel %.1f · max %.1f" % (red["weighted_mean_delta_e"], red["max_delta_e"])
            if col == 1:
                txt += "\n%d Wechsel (0,1 mm Schicht)" % v["changes_tools"]["total_changes"]
            if col == 3:
                txt += "\n%d Wechsel (Wechselschichten)" % v["changes_mixes"]["total_changes"]
            ax.text(0.5, -0.01, txt, transform=ax.transAxes, ha="center", va="top", fontsize=10)
    fig.suptitle("AP4 Farbverlauf: Reduktion auf 8 Werkzeuge und Mischfarben (G8) – Vase Ø 60 × 80 mm", fontsize=14, x=0.01, ha="left")
    fig.savefig(os.path.join(out, "ap4_farbverlauf_mischen.png"), dpi=110, facecolor=BG, bbox_inches="tight")
    plt.close(fig)


def recipes_image(r, out):
    alts = r["alternatives"]
    fig, ax = plt.subplots(figsize=(13, 0.9 + 0.62 * len(alts) * 2), facecolor=BG)
    ax.set_axis_off()
    y = 1.0
    dy = 1.0 / (len(alts) * 2 + 1)
    ax.text(0.0, y, "Zielfarbe", fontsize=10, weight="bold", transform=ax.transAxes)
    ax.text(0.2, y, "Rezept (Werkzeuge · Gewichte)", fontsize=10, weight="bold", transform=ax.transAxes)
    ax.text(0.55, y, "Vorhersage", fontsize=10, weight="bold", transform=ax.transAxes)
    ax.text(0.72, y, "ΔE00", fontsize=10, weight="bold", transform=ax.transAxes)
    y -= dy
    for a in alts:
        cands = [c for c in a["candidates"] if c["components"] >= 2][:2]
        for k, c in enumerate(cands):
            if k == 0:
                ax.add_patch(plt.Rectangle((0.0, y - 0.6 * dy), 0.05, 1.3 * dy, color=a["target"], ec="#666", transform=ax.transAxes))
                ax.text(0.06, y, "%s\n%s" % (a["name"], a["target"]), fontsize=9, va="center", transform=ax.transAxes)
            ax.text(0.2, y, c["recipe"], fontsize=11, va="center", transform=ax.transAxes, family="monospace")
            ax.add_patch(plt.Rectangle((0.55, y - 0.35 * dy), 0.05, 0.7 * dy, color=c["predicted"], ec="#666", transform=ax.transAxes))
            ax.text(0.61, y, c["predicted"], fontsize=9, va="center", transform=ax.transAxes)
            ax.text(0.72, y, "%.1f" % c["delta_e"], fontsize=11, va="center", transform=ax.transAxes)
            y -= dy
    ax.text(0.0, 0.0, "Werkzeuge: T0 Weiß, T1 Schwarz, T2 Rot, T3 Gelb, T4 Blau, T5 Grün, T6 Braun, T7 Grau. Vorhersage Yule-Nielsen n = 3, "
                      "nicht kalibriert (AP12 misst).\nEin Rezept wird in Orca 2.5.3 als „Mixed Filament“ angelegt (Wechselschichten), "
                      "die D5X-Angaben (Name, Zielfarbe) liegen im 3MF (D5X_MixRecipes).", fontsize=8.5, transform=ax.transAxes, color="#444")
    ax.set_title("AP4 Mischfarben-Rezepte (G8): beste Kombinationen aus 2–3 Werkzeugen", fontsize=13, loc="left", pad=26)
    fig.savefig(os.path.join(out, "ap4_mischrezepte.png"), dpi=110, facecolor=BG, bbox_inches="tight")
    plt.close(fig)


def main():
    if len(sys.argv) != 3:
        print(__doc__ or "usage: render_color_demo.py <demo_out_dir> <image_dir>")
        return 2
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    with open(os.path.join(src, "minifigure.json"), encoding="utf-8") as f:
        minifigure_images(json.load(f), out)
    with open(os.path.join(src, "gradient_vase.json"), encoding="utf-8") as f:
        vase_image(json.load(f), out)
    with open(os.path.join(src, "recipes.json"), encoding="utf-8") as f:
        recipes_image(json.load(f), out)
    print("images written to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
