# SPDX-License-Identifier: AGPL-3.0-or-later
"""ChArUco boards: OpenCV objects, PDF and SVG in true scale, world coordinates of the corners."""
from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np

DATA = Path(__file__).with_name("d5x_camera_targets.json")
# squares x/y, square mm, marker mm, first marker id, page mm
BOARDS = {"A4": (10, 7, 25.0, 18.0, 0, (297, 210)), "A3": (7, 5, 45.0, 34.0, 40, (420, 297)), "S": (5, 4, 18.0, 13.0, 120, (148, 105)), "S2": (5, 4, 18.0, 13.0, 140, (148, 105))}
DICT = cv2.aruco.DICT_4X4_250


def board(kind: str):
    nx, ny, sq, mk, first, _ = BOARDS[kind]
    n = nx * ny // 2
    b = cv2.aruco.CharucoBoard((nx, ny), sq, mk, cv2.aruco.getPredefinedDictionary(DICT), np.arange(first, first + n))
    return b


def image(kind: str, px_mm: float = 8.0) -> np.ndarray:
    nx, ny, sq, *_ = BOARDS[kind]
    return board(kind).generateImage((int(nx * sq * px_mm), int(ny * sq * px_mm)), marginSize=0, borderBits=1)


def load_targets(path=None) -> dict:
    return json.loads(Path(path or DATA).read_text(encoding="utf-8"))


def world(target: dict, pts) -> np.ndarray:
    """Board coordinates (mm, from the top left corner) -> world."""
    p = np.asarray(pts, float).reshape(-1, 3)
    x, y = np.array(target["x_axis"], float), np.array(target["y_axis"], float)
    return np.array(target["origin"], float) + p[:, :1] * x + p[:, 1:2] * y


def svg(kind: str) -> str:
    nx, ny, sq, mk, first, (W, H) = BOARDS[kind]
    ox, oy = (W - nx * sq) / 2, max(6.0, (H - ny * sq) / 2 - 4)
    d = cv2.aruco.getPredefinedDictionary(DICT)
    S = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}mm" height="{H}mm" viewBox="0 0 {W} {H}"><rect width="{W}" height="{H}" fill="#fff"/><g shape-rendering="crispEdges">']
    n = 0
    for r in range(ny):
        for c in range(nx):
            x, y = ox + c * sq, oy + r * sq
            if (r + c) % 2 == 0:
                S.append(f'<rect x="{x:g}" y="{y:g}" width="{sq:g}" height="{sq:g}"/>')
                continue
            m = cv2.aruco.generateImageMarker(d, first + n, 6, borderBits=1)
            n += 1
            b, o = mk / 6, (sq - mk) / 2
            for i in range(6):
                for j in range(6):
                    if m[i, j] < 128:
                        S.append(f'<rect x="{x + o + j * b:.4f}" y="{y + o + i * b:.4f}" width="{b + .002:.4f}" height="{b + .002:.4f}"/>')
    y = oy + ny * sq + 5
    S.append(f'</g><path d="M{ox} {y}h100M{ox} {y - 1.5}v3M{ox + 100} {y - 1.5}v3" stroke="#000" stroke-width=".3" fill="none"/>'
             f'<text x="{ox + 103 if W > 200 else ox}" y="{y + (1 if W > 200 else 4.5)}" font-family="Arial" font-size="{3.2 if W > 200 else 2.6}">Strecke muss 100,0 mm messen. Tafel {kind}, Feld {sq:g} mm, 100 % drucken. Linke obere Ecke = Ursprung.</text></svg>')
    return "".join(S)


def write(out: Path) -> list[Path]:
    """SVG (vector) and PDF (600 dpi, exact page size) of all boards."""
    from PIL import Image, ImageDraw, ImageFont

    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    res = []
    for k, (nx, ny, sq, _, _, (W, H)) in BOARDS.items():
        f = out / f"d5x_charuco_{k}.svg"
        f.write_text(svg(k), encoding="utf-8")
        s = 600 / 25.4
        pg = Image.new("L", (round(W * s), round(H * s)), 255)
        ox, oy = (W - nx * sq) / 2, max(6.0, (H - ny * sq) / 2 - 4)
        im = cv2.resize(image(k, 36), (round(nx * sq * s), round(ny * sq * s)), interpolation=cv2.INTER_NEAREST)
        pg.paste(Image.fromarray(im), (round(ox * s), round(oy * s)))
        d = ImageDraw.Draw(pg)
        y = (oy + ny * sq + 5) * s
        d.line([(ox * s, y), ((ox + 100) * s, y)], fill=0, width=7)
        for x in (ox, ox + 100):
            d.line([(x * s, y - 35), (x * s, y + 35)], fill=0, width=7)
        try:
            font = ImageFont.truetype("arial.ttf", round((3.2 if W > 200 else 2.6) * s))
        except OSError:
            font = ImageFont.load_default(60)
        d.text(((ox + (103 if W > 200 else 0)) * s, y + (-40 if W > 200 else 45)), f"Strecke muss 100,0 mm messen. Tafel {k}, Feld {sq:g} mm, 100 % drucken. Linke obere Ecke = Ursprung.", fill=0, font=font)
        p = out / f"d5x_charuco_{k}.pdf"
        pg.save(p, resolution=600)
        res += [f, p]
    return res
