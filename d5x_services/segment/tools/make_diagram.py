#!/usr/bin/env python3
# D5X: AP5 - architecture sketch of the KI part detection (PNG, drawn with Pillow).
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usage: python tools/make_diagram.py OUT.png"""
import sys

from PIL import Image, ImageDraw, ImageFont

INK = (42, 36, 29)
MUTED = (122, 111, 99)
BRONZE = (186, 130, 70)
GOLD = (210, 181, 99)
ALU = (161, 170, 180)
BG = (251, 248, 243)


def font(sz, bold=False):
    for name in (("segoeuib.ttf" if bold else "segoeui.ttf"), "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, sz)
        except OSError:
            continue
    return ImageFont.load_default()


def box(d, xy, title, lines, fill, edge):
    d.rounded_rectangle(xy, 12, fill=fill, outline=edge, width=3)
    x0, y0 = xy[0] + 14, xy[1] + 10
    d.text((x0, y0), title, fill=INK, font=font(20, True))
    for i, t in enumerate(lines):
        d.text((x0, y0 + 32 + i * 23), t, fill=INK, font=font(16))


def arrow(d, a, b, label=None, both=False):
    d.line([a, b], fill=MUTED, width=3)
    import math
    for p, q in ((b, a),) + (((a, b),) if both else ()):
        ang = math.atan2(p[1] - q[1], p[0] - q[0])
        pts = [p, (p[0] - 14 * math.cos(ang - 0.4), p[1] - 14 * math.sin(ang - 0.4)),
               (p[0] - 14 * math.cos(ang + 0.4), p[1] - 14 * math.sin(ang + 0.4))]
        d.polygon(pts, fill=MUTED)
    if label:
        mx, my = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
        d.text((mx + 8, my - 22), label, fill=MUTED, font=font(15))


def main(out):
    img = Image.new("RGB", (1500, 860), BG)
    d = ImageDraw.Draw(img)
    d.text((30, 20), "AP5 KI-Teileerkennung im D5XSlicer – Aufbau", fill=INK, font=font(30, True))
    d.text((30, 62), "alles lokal auf dem Laptop, kein Cloud-Dienst, kein Zusatzprogramm (G4)", fill=MUTED, font=font(18))
    white = (255, 255, 255)
    box(d, (30, 110, 520, 380), "Plugin „D5X Teile erkennen“", [
        "Orca-2.5-Skript-Plugin, Fenster mit 3D-Ansicht",
        "Klick aufs Teil · Teile vorschlagen (G2)",
        "Namen ändern (G3) · Werkzeug T0–T7",
        "Qualität fast/normal/high in Plugin-Config (G10)",
        "„KI einrichten“: PyTorch + GeoSAM2 laden",
        "Logik ohne GUI: plugin_logic.py (getestet)"], white, BRONZE)
    box(d, (620, 110, 1110, 380), "Dienst d5x_segment (Kindprozess)", [
        "I2: POST /segment, /prepare (127.0.0.1 + Token)",
        "oder In-Prozess: segment(request)",
        "Qualitätsstufe → Backend",
        "Namen nach Grundform, sonst „Teil n“",
        "endet mit dem Plugin-Fenster"], white, BRONZE)
    box(d, (1170, 110, 1470, 245), "geosam2", ["GeoSAM2 (Apache-2.0)", "CUDA (Tom) / CPU"], (250, 244, 228), GOLD)
    box(d, (1170, 260, 1470, 380), "cgal_sdf", ["SDF + Graph-Cut", "CPU-Rückfall, Sekunden"], (250, 244, 228), GOLD)
    box(d, (620, 460, 1110, 650), "Renderer render.py", [
        "12 Ansichten wie GeoSAM2 (statt Blender)",
        "Embree-Strahlen: Normalen, Positionen,",
        "Dreiecks-ID je Pixel → exakte Rückprojektion"], white, ALU)
    box(d, (30, 460, 520, 700), "C++-Einhängepunkt (D5X-Build)", [
        "orca.host.d5x.apply_segment_labels()",
        "Labels → TriangleSelector → Bemalung",
        "Rückgängig-Schritt, UI-Thread",
        "3MF: paint_color (Orca-Format unverändert)",
        "+ I4-Entwurf Metadata/D5X/segments.json",
        "Stand: geschrieben, noch nicht gebaut"], (247, 240, 240), (192, 57, 43))
    arrow(d, (520, 300), (620, 300), both=True)
    d.text((532, 262), "I2", fill=MUTED, font=font(16, True))
    arrow(d, (1110, 180), (1170, 180))
    arrow(d, (1110, 320), (1170, 320))
    arrow(d, (865, 380), (865, 460), "12 Ansichten für geosam2")
    arrow(d, (275, 380), (275, 460), "Teile + Werkzeuge")
    d.text((30, 760), "Labels: eine Teil-ID je Dreieck des Orca-Volumens (Reihenfolge its.indices). "
                      "Werkzeug Tn = Orca-Malzustand Extruder(n+1).", fill=MUTED, font=font(17))
    d.text((30, 790), "D5X-TC · AGPL-3.0 · Stand 2026-12-02", fill=MUTED, font=font(15))
    img.save(out, optimize=True)
    print(out)


if __name__ == "__main__":
    main(sys.argv[1])
