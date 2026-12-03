#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP11 figures of a multi-nozzle print from Orca G-code (layer plan, preview cuts, comparison).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage:
    python src/d5x/tools/mn_figures.py <report dir> <output dir>

<report dir> is the folder the Catch2 test d5x_multinozzle writes (env D5X_MN_REPORT_DIR, default
<build>/tests/d5x/multinozzle/report): the G-code of every comparison case and
compare_single_vs_mixed.csv. Optional: cli_compare.csv from mn_cli_compare.py in the same folder.
Writes PNG files (matplotlib) into <output dir>. Reads only, no slicing.
"""
import csv
import math
import re
import sys
from collections import defaultdict
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt                       # noqa: E402
from matplotlib.collections import PolyCollection    # noqa: E402
from matplotlib.patches import Rectangle              # noqa: E402

# Reference categorical palette (dataviz skill, slots 1-3, validated all-pairs in light mode).
TOOL_COLOUR = {0: "#257de0", 6: "#f47230", 7: "#00b894"}
TOOL_LABEL = {0: "T0  0,4 mm (Wände, Böden, Decken)", 6: "T6  1,0 mm (Füllung, kombiniert)",
              7: "T7  0,2 mm (Schrift)"}
SURFACE, TEXT, TEXT2, GRID = "#ffffff", "#191919", "#666666", "#e5e5e5"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 9, "axes.edgecolor": TEXT2, "axes.labelcolor": TEXT,
    "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.titlecolor": TEXT, "figure.facecolor": SURFACE, "axes.facecolor": SURFACE,
    "axes.spines.top": False, "axes.spines.right": False, "savefig.dpi": 160,
})


# ------------------------------------------------------------------------------------------------
# G-code
# ------------------------------------------------------------------------------------------------
def parse(path):
    """Extrusions [(tool, layer, z, x0, y0, x1, y1, height, width, role)] and layer z list."""
    ex, layer_z = [], []
    x = y = z = e = 0.0
    abs_e, tool, layer, height, width, role = True, -1, -1, 0.0, 0.0, ""
    word = re.compile(r"([XYZEF])(-?[0-9.]+)")
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        code, _, comment = raw.partition(";")
        code, comment = code.strip(), comment.strip()
        if not code:
            if comment in ("CHANGE_LAYER", "LAYER_CHANGE"):
                layer += 1
                layer_z.append(z)
            elif (comment.startswith("Z_HEIGHT:") or comment.startswith("Z:")) and layer >= 0:
                layer_z[layer] = float(comment.split(":")[1])
            elif comment.startswith(("FEATURE:", "TYPE:")):
                role = comment.split(":", 1)[1].strip()
            elif comment.startswith(("LAYER_HEIGHT:", "HEIGHT:")):
                height = float(comment.split(":")[1])
            elif comment.startswith(("LINE_WIDTH:", "WIDTH:")):
                width = float(comment.split(":")[1])
            continue
        cmd = code.split()[0].upper()
        if re.fullmatch(r"T\d+", cmd):
            tool = int(cmd[1:])
            continue
        if cmd.startswith("PRINT_START") and "TOOL=" in code:
            tool = int(re.search(r"TOOL=(\d+)", code).group(1))
            continue
        if cmd == "M82":
            abs_e = True
        elif cmd == "M83":
            abs_e = False
        elif cmd == "G92":
            m = re.search(r"E(-?[0-9.]+)", code)
            if m:
                e = float(m.group(1))
        if cmd not in ("G0", "G1", "G2", "G3"):
            continue
        w = dict(word.findall(code.upper()))
        nx, ny, nz = float(w.get("X", x)), float(w.get("Y", y)), float(w.get("Z", z))
        de = 0.0
        if "E" in w:
            v = float(w["E"])
            de, e = (v - e, v) if abs_e else (v, e + v)
        if de > 1e-9 and (abs(nx - x) > 1e-9 or abs(ny - y) > 1e-9):
            ex.append((tool, layer, nz, x, y, nx, ny, height, width, role))
        x, y, z = nx, ny, nz
    return ex, layer_z


def segment_quad(x0, y0, x1, y1, w):
    dx, dy = x1 - x0, y1 - y0
    n = math.hypot(dx, dy) or 1.0
    ox, oy = -dy / n * w / 2, dx / n * w / 2
    return [(x0 + ox, y0 + oy), (x1 + ox, y1 + oy), (x1 - ox, y1 - oy), (x0 - ox, y0 - oy)]


def legend_handles(tools):
    return [Rectangle((0, 0), 1, 1, facecolor=TOOL_COLOUR[t], edgecolor="none", label=TOOL_LABEL[t]) for t in tools]


# ------------------------------------------------------------------------------------------------
# figures
# ------------------------------------------------------------------------------------------------
def layer_plan(ax, ex, title, zmax=None):
    """Per tool column: one bar per printed layer from z - extrusion height to z (as printed)."""
    per = defaultdict(dict)          # tool -> layer -> (z, height)
    for t, layer, z, *_rest in ex:
        h = _rest[4]
        cur = per[t].get(layer)
        if cur is None or h > cur[1]:
            per[t][layer] = (z, h)
    tools = sorted(per)
    for col, t in enumerate(tools):
        for _layer, (z, h) in sorted(per[t].items()):
            if zmax is not None and z - h > zmax:
                continue
            ax.add_patch(Rectangle((col - 0.32, z - h), 0.64, h, facecolor=TOOL_COLOUR.get(t, TEXT2),
                                   edgecolor=SURFACE, linewidth=1.0))
    ax.set_xlim(-0.6, len(tools) - 0.4)
    ax.set_xticks(range(len(tools)))
    ax.set_xticklabels([TOOL_LABEL.get(t, f"T{t}").replace("  ", "\n", 1).replace(" (", "\n(").replace(", ", ",\n") for t in tools])
    top = zmax if zmax is not None else max(z for _t, _l, z, *_ in ex)
    ax.set_ylim(0, top)
    ax.set_ylabel("Höhe Z (mm)")
    ax.set_title(title, loc="left")
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    return per


def section(ax, ex, y_cut, x_range, z_max, title):
    """Cut through the print at y = y_cut: every extrusion that crosses it as a width x height box."""
    for t, _layer, z, x0, y0, x1, y1, h, w, _role in ex:
        if z - h > z_max or (y0 - y_cut) * (y1 - y_cut) > 0 or abs(y1 - y0) < 1e-9:
            continue
        s = (y_cut - y0) / (y1 - y0)
        xc = x0 + s * (x1 - x0)
        # a line crossing the plane at an angle is cut wider than it is
        cos = abs(y1 - y0) / max(math.hypot(x1 - x0, y1 - y0), 1e-9)
        wc = w / max(cos, 0.25)
        if x_range[0] <= xc <= x_range[1]:
            ax.add_patch(Rectangle((xc - wc / 2, z - h), wc, h, facecolor=TOOL_COLOUR.get(t, TEXT2),
                                   edgecolor=SURFACE, linewidth=0.6))
    ax.set_xlim(*x_range)
    ax.set_ylim(0, z_max)
    ax.set_aspect("equal")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Z (mm)")
    ax.set_title(title, loc="left")


def top_view(ax, ex, layer, title, roles_excluded=()):
    polys, colours = [], []
    for t, l, _z, x0, y0, x1, y1, _h, w, role in ex:
        if l != layer or role in roles_excluded:
            continue
        polys.append(segment_quad(x0, y0, x1, y1, max(w, 0.1)))
        colours.append(TOOL_COLOUR.get(t, TEXT2))
    ax.add_collection(PolyCollection(polys, facecolors=colours, edgecolors="none"))
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.set_title(title, loc="left")
    ax.set_xlabel("X (mm)")
    ax.set_ylabel("Y (mm)")


def bbox(ex):
    xs = [p for e in ex for p in (e[3], e[5])]
    ys = [p for e in ex for p in (e[4], e[6])]
    return min(xs), max(xs), min(ys), max(ys)


def fig_layer_plan(rep, out):
    cube, _ = parse(rep / "cube40_mixed_T6_1.0_0.20mm.gcode")
    sign, _ = parse(rep / "sign_mixed_T6_T7_0.12mm.gcode")
    fig, axes = plt.subplots(1, 2, figsize=(10, 5.6), gridspec_kw={"width_ratios": [2, 3]})
    layer_plan(axes[0], cube, "Würfel 40 mm, 0,20-mm-Schichten\n(Ausschnitt 0–4 mm)", zmax=4.0)
    layer_plan(axes[1], sign, "Schild mit Schrift, 0,12-mm-Schichten")
    axes[0].annotate("Füllung über 3 Schichten\n= 0,6 mm, gedruckt in der\nobersten Schicht der Gruppe",
                     xy=(1, 1.8), xytext=(0.70, 2.12), fontsize=6.5, color=TEXT)
    fig.suptitle("AP11 Schichtplan: welches Werkzeug druckt in welcher Höhe (Balken = Extrusionshöhe)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    fig.savefig(out / "AP11_schichtplan.png")
    plt.close(fig)


def fig_section(rep, out):
    mixed, _ = parse(rep / "cube40_mixed_T6_1.0_0.20mm.gcode")
    single, _ = parse(rep / "cube40_single_0.4_0.20mm.gcode")
    x0, x1, y0, y1 = bbox(mixed)
    yc = (y0 + y1) / 2 + 0.37
    fig, axes = plt.subplots(2, 1, figsize=(10, 5.2), sharex=True)
    section(axes[0], single, yc, (x0 - 0.5, x0 + 14), 4.0, "Einzeldüse: alles mit T0 (0,4 mm), Füllung in jeder Schicht")
    section(axes[1], mixed, yc, (x0 - 0.5, x0 + 14), 4.0,
            "Mehrdüse: Wände T0 (0,4 mm) jede Schicht, Füllung T6 (1,0 mm) jede dritte Schicht, 0,6 mm hoch")
    axes[0].set_xlabel("")
    fig.legend(handles=legend_handles([0, 6]), loc="lower center", ncol=2, frameon=False, fontsize=8)
    fig.suptitle("AP11 Vorschau-Schnitt durch den Würfel (Ebene Y = Mitte, linker Rand, 0–4 mm)",
                 x=0.01, ha="left", fontsize=11, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0.05, 1, 0.95))
    fig.savefig(out / "AP11_vorschau_schnitt.png")
    plt.close(fig)


def fig_top(rep, out):
    cube, _ = parse(rep / "cube40_mixed_T6_1.0_0.20mm.gcode")
    sign, _ = parse(rep / "sign_mixed_T6_T7_0.12mm.gcode")
    # first combined layer of the cube and the layer below it
    comb = sorted({e[1] for e in cube if e[0] == 6 and e[7] > 0.25})
    lt = comb[3] if len(comb) > 3 else comb[0]
    # a layer of the sign where the lettering is printed
    letters = sorted({e[1] for e in sign if e[0] == 7})
    ls = letters[len(letters) // 2]
    sign_comb = sorted({e[1] for e in sign if e[0] == 6 and e[7] > 0.15})
    fig, axes = plt.subplots(1, 3, figsize=(12, 4.4), gridspec_kw={"width_ratios": [1, 1, 1.6]})
    top_view(axes[0], cube, lt - 1, f"Würfel, Schicht {lt}: nur Wände (T0)")
    top_view(axes[1], cube, lt, f"Würfel, Schicht {lt + 1}: Wände (T0) + Füllung 0,6 mm (T6)")
    top_view(axes[2], sign, ls, f"Schild, Schicht {ls + 1}: Schrift mit T7 (0,2 mm)")
    fig.legend(handles=legend_handles([0, 6, 7]), loc="lower center", ncol=3, frameon=False, fontsize=8)
    fig.suptitle("AP11 Vorschau einzelner Schichten (Linienbreite maßstäblich)", x=0.01, ha="left",
                 fontsize=11, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0.07, 1, 0.94))
    fig.savefig(out / "AP11_vorschau_schichten.png")
    plt.close(fig)
    return lt, ls, sign_comb


def read_rows(path):
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def fig_compare(rep, out):
    rows = {r["case"]: r for r in read_rows(rep / "compare_single_vs_mixed.csv")}
    cases = [("cube40_single_0.4_0.20mm", "Würfel\nEinzeldüse\n0,4"),
             ("cube40_single_0.4_0.20mm_orca_combination", "Würfel\n0,4 mit\nOrca-Komb."),
             ("cube40_mixed_T6_1.0_0.20mm", "Würfel\nMehrdüse\nT6 1,0"),
             ("sign_single_0.4_0.12mm", "Schild\nEinzeldüse\n0,4"),
             ("sign_mixed_T6_T7_0.12mm", "Schild\nMehrdüse\nT6/T7")]
    cases = [(k, n) for k, n in cases if k in rows]
    names = [n for _k, n in cases]
    t_print = [(float(rows[k]["time_s"]) - float(rows[k]["tool_change_time_s"])) / 60 for k, _ in cases]
    t_change = [float(rows[k]["tool_change_time_s"]) / 60 for k, _ in cases]
    weight = [float(rows[k]["weight_g"]) for k, _ in cases]
    purge = [float(rows[k]["purge_g_assumed"]) for k, _ in cases]
    changes = [int(rows[k]["tool_changes"]) for k, _ in cases]
    xs = range(len(cases))
    fig, axes = plt.subplots(1, 3, figsize=(14, 4.4))
    a = axes[0]
    a.bar(xs, t_print, width=0.6, color="#257de0", label="Drucken (Orca-Schätzung)")
    a.bar(xs, t_change, width=0.6, bottom=t_print, color="#f47230", label="Werkzeugwechsel (14 s je Wechsel)",
          edgecolor=SURFACE, linewidth=1.5)
    for i in xs:
        a.text(i, t_print[i] + t_change[i], f"{t_print[i] + t_change[i]:.0f}", ha="center", va="bottom", fontsize=8, color=TEXT)
    a.set_title("Druckzeit (min)", loc="left")
    a.legend(frameon=False, fontsize=7, loc="upper left")
    a = axes[1]
    a.bar(xs, weight, width=0.6, color="#257de0", label="Bauteil (Orca)")
    a.bar(xs, purge, width=0.6, bottom=weight, color="#f47230", label="Abfall Prime-Station (Annahme 28 mm³/Wechsel)",
          edgecolor=SURFACE, linewidth=1.5)
    for i in xs:
        a.text(i, weight[i] + purge[i], f"{weight[i] + purge[i]:.1f}", ha="center", va="bottom", fontsize=8, color=TEXT)
    a.set_title("Material (g PLA)", loc="left")
    a.legend(frameon=False, fontsize=7, loc="upper left")
    a = axes[2]
    a.bar(xs, changes, width=0.6, color="#257de0")
    for i in xs:
        a.text(i, changes[i], str(changes[i]), ha="center", va="bottom", fontsize=8, color=TEXT)
    a.set_title("Werkzeugwechsel (Anzahl)", loc="left")
    for a in axes:
        a.set_xticks(list(xs))
        a.set_xticklabels(names, fontsize=7)
        a.grid(axis="y", color=GRID, linewidth=0.6)
        a.set_axisbelow(True)
        a.set_ylim(0, a.get_ylim()[1] * 1.18)
    fig.suptitle("AP11 Vergleich Einzeldüse / Mehrdüse (Orca-Zeitschätzung, Unit-Test-Modelle)", x=0.01, ha="left",
                 fontsize=11, fontweight="bold", color=TEXT)
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    fig.savefig(out / "AP11_vergleich.png")
    plt.close(fig)


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    rep, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    fig_layer_plan(rep, out)
    fig_section(rep, out)
    print("top view layers", fig_top(rep, out))
    fig_compare(rep, out)
    print("written to", out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
