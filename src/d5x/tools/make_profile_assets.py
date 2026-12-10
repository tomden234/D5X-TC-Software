#!/usr/bin/env python3
# D5XSlicer (DTC) - generates the derived files of the DTC printer profile from interface I1.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage:  python src/d5x/tools/make_profile_assets.py            write all files
        python src/d5x/tools/make_profile_assets.py --check    exit 1 if a committed file is stale
        python src/d5x/tools/make_profile_assets.py --preview DIR   also write report previews (PNG)

Input:  resources/d5x/machine/d5x_machine.json (copy of interface I1, see its README).
Output (all in resources/profiles/D5X/):
  * machine/DTC (5X) 0.4 nozzle.json: "printable_area" (circle as a 72-point polygon, exactly the
    points Orca's BedShapePanel::update_shape() writes, so BuildVolume detects a circle) and
    "printable_height". All other keys of that file are left untouched.
  * d5x_tc_buildplate_model.stl: bed plate as a flat disc (plate diameter from I1), top face at z=0.
  * d5x_tc_buildplate_texture.svg: bed texture. Orca maps it onto the bounding box of the
    printable area, so the SVG square is the 420 mm square around the print circle. It marks
    the print area edge, rings at 100/200/300 mm, the bed centre and the tower directions.
    Labels are stroked paths (Orca's SVG rasteriser does not render <text>).
  * DTC_cover.png: 240x240 picture for the printer selection (needs matplotlib; not --check'ed
    because PNG bytes depend on the matplotlib version).
The STL and SVG are written byte-for-byte deterministically, so --check can compare them.
"""
import argparse
import json
import math
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
I1_PATH = REPO / "resources" / "d5x" / "machine" / "d5x_machine.json"
VENDOR_DIR = REPO / "resources" / "profiles" / "D5X"
MACHINE_JSON = VENDOR_DIR / "machine" / "DTC (5X) 0.4 nozzle.json"
BED_STL = VENDOR_DIR / "d5x_tc_buildplate_model.stl"
BED_SVG = VENDOR_DIR / "d5x_tc_buildplate_texture.svg"
COVER_PNG = VENDOR_DIR / "DTC_cover.png"

# Orca: BedShapePanel::update_shape() discretises a round bed into 72 edges and
# BuildVolume::BuildVolume() only accepts a circle with vertex error <= 0.005 mm. Keep both in sync.
CIRCLE_EDGES = 72
COORD_DECIMALS = 4            # rounding error <= 5e-5 mm, far below the 0.005 mm detection limit
PLATE_THICKNESS = 2.0         # display only, not a machine dimension (I1 has no plate thickness)
STL_SEGMENTS = 144            # smoothness of the display disc
SVG_SCALE = 10                # SVG units per mm
INK = "#8C8C8C"               # stroke colour of the texture
RING_DIAMETERS = (100, 200, 300)


# --------------------------------------------------------------------------------------------
# Machine data
# --------------------------------------------------------------------------------------------
def load_i1(path=I1_PATH):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def bed_data(i1):
    """The few I1 values this profile depends on."""
    vol = i1["build_volume"]
    if vol.get("shape") != "cylinder":
        raise ValueError(f"I1 build_volume.shape is {vol.get('shape')!r}, the profile expects a cylinder")
    return {
        "print_diameter": float(vol["diameter"]),
        "print_height": float(vol["height"]),
        "plate_diameter": float(i1["bed"]["plate_diameter"]),
        "towers": [(t["name"], float(t["angle"]), float(t["axis_radius"])) for t in i1["towers"]],
        "docks": [(float(t["dock"]["x"]), float(t["dock"]["y"])) for t in i1["tools"]],
        "tool_count": len(i1["tools"]),
    }


def fmt(value):
    """Number as Orca profiles write it: shortest decimal form, no '-0'."""
    text = f"{value:.{COORD_DECIMALS}f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def circle_points(diameter, edges=CIRCLE_EDGES):
    """Counter-clockwise points i = 1..edges at angle i*2*pi/edges, like BedShapePanel."""
    r = diameter / 2.0
    return [(r * math.cos(i * 2.0 * math.pi / edges), r * math.sin(i * 2.0 * math.pi / edges))
            for i in range(1, edges + 1)]


def printable_area(diameter):
    return [f"{fmt(x)}x{fmt(y)}" for x, y in circle_points(diameter)]


# --------------------------------------------------------------------------------------------
# Machine profile (only printable_area / printable_height are owned by this script)
# --------------------------------------------------------------------------------------------
def machine_values(bed):
    return {
        "printable_area": printable_area(bed["print_diameter"]),
        "printable_height": fmt(bed["print_height"]),
    }


def write_json(path, data):
    # Same format as scripts/orca_profile_tool.py write_profile_json (tabs, LF, final newline).
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(data, f, indent="\t", ensure_ascii=False)
        f.write("\n")


def sync_machine_json(bed, check):
    with open(MACHINE_JSON, encoding="utf-8") as f:
        data = json.load(f)
    wanted = machine_values(bed)
    stale = [k for k, v in wanted.items() if data.get(k) != v]
    if check or not stale:
        return stale
    data.update(wanted)  # keeps the key order of existing keys
    write_json(MACHINE_JSON, data)
    return stale


# --------------------------------------------------------------------------------------------
# Bed model (binary STL)
# --------------------------------------------------------------------------------------------
def _normal(a, b, c):
    ux, uy, uz = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
    vx, vy, vz = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    length = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
    return tuple(v / length for v in n)


def disc_triangles(diameter, thickness=PLATE_THICKNESS, segments=STL_SEGMENTS):
    r = diameter / 2.0
    ring = [(r * math.cos(2 * math.pi * i / segments), r * math.sin(2 * math.pi * i / segments))
            for i in range(segments)]
    top, bottom = 0.0, -thickness
    tris = []
    for i in range(segments):
        (x0, y0), (x1, y1) = ring[i], ring[(i + 1) % segments]
        tris.append(((0.0, 0.0, top), (x0, y0, top), (x1, y1, top)))                 # top, +z
        tris.append(((0.0, 0.0, bottom), (x1, y1, bottom), (x0, y0, bottom)))        # bottom, -z
        tris.append(((x0, y0, top), (x0, y0, bottom), (x1, y1, bottom)))             # side
        tris.append(((x0, y0, top), (x1, y1, bottom), (x1, y1, top)))                # side
    return tris


def stl_bytes(diameter):
    tris = disc_triangles(diameter)
    header = f"DTC bed plate D{fmt(diameter)} display model, make_profile_assets.py".encode("ascii")
    out = bytearray(header[:80].ljust(80, b" "))
    out += struct.pack("<I", len(tris))
    for a, b, c in tris:
        out += struct.pack("<3f", *_normal(a, b, c))
        for v in (a, b, c):
            out += struct.pack("<3f", *v)
        out += struct.pack("<H", 0)
    return bytes(out)


# --------------------------------------------------------------------------------------------
# Bed texture: primitives in bed millimetres (y up), rendered to SVG and, for previews, to PNG
# --------------------------------------------------------------------------------------------
# Minimal stroke font, glyph box 4 x 6 units, baseline at y = 0, advance 6 units.
GLYPHS = {
    "0": [[(0, 0), (4, 0), (4, 6), (0, 6), (0, 0)]],
    "1": [[(1, 5), (2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "2": [[(0, 6), (4, 6), (4, 3), (0, 3), (0, 0), (4, 0)]],
    "3": [[(0, 6), (4, 6), (4, 0), (0, 0)], [(1, 3), (4, 3)]],
    "4": [[(0, 6), (0, 3), (4, 3)], [(4, 6), (4, 0)]],
    "5": [[(4, 6), (0, 6), (0, 3), (4, 3), (4, 0), (0, 0)]],
    "A": [[(0, 0), (0, 4), (2, 6), (4, 4), (4, 0)], [(0, 3), (4, 3)]],
    "B": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)]],
    "C": [[(4, 6), (0, 6), (0, 0), (4, 0)]],
    "D": [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "X": [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    "-": [[(1, 3), (3, 3)]],
    "(": [[(3, 6), (1, 4), (1, 2), (3, 0)]],
    ")": [[(1, 6), (3, 4), (3, 2), (1, 0)]],
    " ": [],
}
GLYPH_ADVANCE = 6.0
GLYPH_HEIGHT = 6.0


def text_strokes(text, x, y, height, anchor="middle"):
    """Polylines for `text` with its baseline at y; anchor 'start', 'middle' or 'end' at x."""
    unit = height / GLYPH_HEIGHT
    width = (len(text) * GLYPH_ADVANCE - (GLYPH_ADVANCE - 4)) * unit
    x0 = x - {"start": 0.0, "middle": width / 2.0, "end": width}[anchor]
    lines = []
    for i, ch in enumerate(text):
        for stroke in GLYPHS[ch]:
            lines.append([(x0 + (i * GLYPH_ADVANCE + gx) * unit, y + gy * unit) for gx, gy in stroke])
    return lines


def texture_primitives(bed):
    """List of ('circle', cx, cy, r, width) and ('line', points, width) in bed mm."""
    r_print = bed["print_diameter"] / 2.0
    prims = [("circle", 0.0, 0.0, r_print - 1.5, 3.0)]                     # print area edge
    for d in RING_DIAMETERS:
        if d / 2.0 < r_print - 10:
            prims.append(("circle", 0.0, 0.0, d / 2.0, 0.8))
            for pts in text_strokes(str(d), d / 2.0 + 2.0, 2.0, 6.0, "start"):
                prims.append(("line", pts, 0.8))
    prims.append(("line", [(-5.0, 0.0), (5.0, 0.0)], 0.8))                  # bed centre = origin
    prims.append(("line", [(0.0, -5.0), (0.0, 5.0)], 0.8))
    for pts in text_strokes(fmt(bed["print_diameter"]), r_print - 8.0, 2.0, 6.0, "end"):
        prims.append(("line", pts, 0.8))
    for name, angle, _radius in bed["towers"]:                               # tower directions
        c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
        prims.append(("line", [((r_print - 14) * c, (r_print - 14) * s),
                               ((r_print - 4) * c, (r_print - 4) * s)], 1.5))
        lx, ly = (r_print - 24) * c, (r_print - 24) * s - 4.0
        for pts in text_strokes(name, lx, ly, 8.0, "middle"):
            prims.append(("line", pts, 1.2))
    for pts in text_strokes("DTC (5X)", 0.0, -0.83 * r_print, 16.0, "middle"):  # front label (-Y = door)
        prims.append(("line", pts, 2.0))
    return prims


def _px(v):
    text = f"{v:.1f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def svg_text(bed):
    r = bed["print_diameter"] / 2.0
    size = bed["print_diameter"] * SVG_SCALE

    def x(v):
        return _px((v + r) * SVG_SCALE)

    def y(v):
        return _px((r - v) * SVG_SCALE)

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           "<!-- DTC bed texture: covers the bounding square of the print circle "
           f"(D {fmt(bed['print_diameter'])} mm), {SVG_SCALE} units per mm. "
           "Generated by src/d5x/tools/make_profile_assets.py, do not edit. AGPL-3.0. -->",
           f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {_px(size)} {_px(size)}">',
           f'<g fill="none" stroke="{INK}" stroke-linecap="round" stroke-linejoin="round">']
    for p in texture_primitives(bed):
        if p[0] == "circle":
            _, cx, cy, rr, w = p
            out.append(f'<circle cx="{x(cx)}" cy="{y(cy)}" r="{_px(rr * SVG_SCALE)}" '
                       f'stroke-width="{_px(w * SVG_SCALE)}"/>')
        else:
            _, pts, w = p
            d = "M" + " L".join(f"{x(px)} {y(py)}" for px, py in pts)
            out.append(f'<path d="{d}" stroke-width="{_px(w * SVG_SCALE)}"/>')
    out += ["</g>", "</svg>", ""]
    return "\n".join(out)


# --------------------------------------------------------------------------------------------
# Pictures (matplotlib, optional)
# --------------------------------------------------------------------------------------------
def _plt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    return plt


def draw_texture(ax, bed, scale=1.0):
    from matplotlib.patches import Circle
    for p in texture_primitives(bed):
        if p[0] == "circle":
            _, cx, cy, rr, w = p
            ax.add_patch(Circle((cx, cy), rr, fill=False, ec=INK, lw=w * scale))
        else:
            _, pts, w = p
            ax.plot([q[0] for q in pts], [q[1] for q in pts], color=INK, lw=w * scale,
                    solid_capstyle="round", solid_joinstyle="round")


def write_cover(path, bed):
    plt = _plt()
    from matplotlib.patches import Circle, Rectangle, FancyBboxPatch
    fig = plt.figure(figsize=(2.4, 2.4), dpi=100)
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(-450, 450)
    ax.set_ylim(-430, 470)
    ax.set_aspect("equal")
    ax.axis("off")
    pts = [(rad * math.cos(math.radians(a)), rad * math.sin(math.radians(a))) for _, a, rad in bed["towers"]]
    ax.fill([p[0] for p in pts], [p[1] for p in pts], color="#D9D4CC", zorder=0)
    for px, py in pts:
        ax.add_patch(FancyBboxPatch((px - 32, py - 32), 64, 64, boxstyle="round,pad=4", color="#4A4A4A"))
    ax.add_patch(Circle((0, 0), bed["plate_diameter"] / 2, color="#9E7B4F"))
    ax.add_patch(Circle((0, 0), bed["print_diameter"] / 2, fill=False, ec="#F2E6D0", lw=1.5))
    for dx, dy in bed["docks"]:
        ax.add_patch(Rectangle((dx - 18, dy - 18), 36, 36, color="#5B7FA6"))
    ax.text(0, 20, "DTC", ha="center", va="center", fontsize=17, fontweight="bold", color="#FFFFFF")
    fig.savefig(path, transparent=True)
    plt.close(fig)


def write_previews(outdir, bed):
    plt = _plt()
    from matplotlib.patches import Circle, Rectangle
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    r_print, r_plate = bed["print_diameter"] / 2, bed["plate_diameter"] / 2

    # 1) Top view with the printable_area polygon, towers and docks from I1.
    fig, ax = plt.subplots(figsize=(9, 9), dpi=110)
    ax.add_patch(Circle((0, 0), r_plate, color="#E8DCC8", zorder=0, label=f"Platte Ø {fmt(2 * r_plate)} mm (I1)"))
    poly = circle_points(bed["print_diameter"])
    ax.plot([p[0] for p in poly + poly[:1]], [p[1] for p in poly + poly[:1]], color="#9E5B1A", lw=1.2,
            label=f"printable_area: {len(poly)}-Punkte-Polygon, Ø {fmt(bed['print_diameter'])} mm")
    ax.plot([p[0] for p in poly], [p[1] for p in poly], "o", ms=2.5, color="#9E5B1A")
    for name, angle, rad in bed["towers"]:
        x, y = rad * math.cos(math.radians(angle)), rad * math.sin(math.radians(angle))
        ax.add_patch(Rectangle((x - 20, y - 20), 40, 40, color="#4A4A4A"))
        ax.annotate(f"Turm {name} ({angle:g}°)", (x, y), xytext=(0, 26), textcoords="offset points",
                    ha="center", fontsize=9)
    for i, (dx, dy) in enumerate(bed["docks"]):
        ax.add_patch(Rectangle((dx - 15, dy - 15), 30, 30, color="#5B7FA6"))
        ax.text(dx, dy - 32, f"T{i}", ha="center", fontsize=8)
    ax.plot(0, 0, "+", color="k", ms=12)
    ax.annotate("Ursprung (0,0) = Bettmitte", (0, 0), xytext=(8, -16), textcoords="offset points", fontsize=9)
    ax.annotate("Tür (−Y)", (0, -440), ha="center", fontsize=9)
    ax.set_xlim(-460, 460)
    ax.set_ylim(-460, 460)
    ax.set_aspect("equal")
    ax.grid(True, lw=0.3)
    ax.set_xlabel("X [mm]")
    ax.set_ylabel("Y [mm]")
    ax.set_title(f"DTC Druckerprofil (AP1): Bett von oben, Höhe {fmt(bed['print_height'])} mm, "
                 f"{bed['tool_count']} Werkzeuge", fontsize=11)
    ax.legend(loc="upper right", fontsize=8)
    fig.savefig(outdir / "AP1_bett_draufsicht.png", bbox_inches="tight")
    plt.close(fig)

    # 2) Texture as Orca maps it onto the printable area (plate around it).
    fig, ax = plt.subplots(figsize=(7, 7), dpi=110)
    ax.add_patch(Circle((0, 0), r_plate, color="#3A3A3A", zorder=0))
    ax.add_patch(Circle((0, 0), r_print, color="#4A4A4A", zorder=0))
    draw_texture(ax, bed, scale=0.9)
    ax.set_xlim(-r_plate - 5, r_plate + 5)
    ax.set_ylim(-r_plate - 5, r_plate + 5)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_title("Bettmodell Ø 440 (STL) mit Textur (SVG) – Vorschau", fontsize=11)
    fig.savefig(outdir / "AP1_bett_textur.png", bbox_inches="tight")
    plt.close(fig)

    write_cover(outdir / "AP1_cover.png", bed)


# --------------------------------------------------------------------------------------------
def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="only compare, exit 1 if a file is stale")
    parser.add_argument("--preview", metavar="DIR", help="also write report preview PNGs to DIR")
    parser.add_argument("--no-cover", action="store_true", help="do not (re)write the cover PNG")
    args = parser.parse_args(argv)

    bed = bed_data(load_i1())
    problems = []

    stale = sync_machine_json(bed, args.check)
    if stale and args.check:
        problems.append(f"{MACHINE_JSON.name}: {', '.join(stale)} differ from I1")

    for path, content in ((BED_STL, stl_bytes(bed["plate_diameter"])),
                          (BED_SVG, svg_text(bed).encode("utf-8"))):
        current = path.read_bytes() if path.exists() else None
        if path.suffix == ".svg" and current is not None:
            current = current.replace(b"\r\n", b"\n")  # core.autocrlf may have converted it
        if current == content:
            continue
        if args.check:
            problems.append(f"{path.name}: missing or stale")
        else:
            path.write_bytes(content)

    if not args.check and not args.no_cover:
        write_cover(COVER_PNG, bed)
    if args.preview:
        write_previews(args.preview, bed)

    for p in problems:
        print("STALE", p)
    print("make_profile_assets: " + ("OK" if not problems else f"{len(problems)} stale file(s), "
                                     "run python src/d5x/tools/make_profile_assets.py"))
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
