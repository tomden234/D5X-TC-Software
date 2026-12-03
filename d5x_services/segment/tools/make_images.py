#!/usr/bin/env python3
# D5X: AP5 - result images (segmented test models) from a benchmark run.
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Usage: python tools/make_images.py BENCH.json OUT_DIR

Reads the labels stored by ``python -m d5x_segment bench --out BENCH.json`` (BENCH.json.labels.npz)
and renders every model with its parts coloured (ray casting, no OpenGL needed).
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from d5x_segment import testmodels  # noqa: E402
from d5x_segment.mesh import Mesh  # noqa: E402
from d5x_segment.raycast import RayCaster  # noqa: E402

# D5X palette from the CAD colours (D1-F3) plus distinguishable extras
PALETTE = ["#BA8246", "#2E86C1", "#27AE60", "#C0392B", "#8E44AD", "#D2B563", "#16A085", "#E67E22",
           "#5D6D7E", "#F1C40F", "#1ABC9C", "#E84393"]
NEUTRAL = (205, 200, 192)
HIGHLIGHT = (192, 57, 43)
TITLES = {"minifigure": "Minifigur", "mechanical": "Mechanikteil", "organic": "Organisch (Hand)",
          "cube_cylinder": "Würfel + Zylinder"}


def hex_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def shade(mesh: Mesh, face_rgb: np.ndarray, az: float, el: float, size: int = 520) -> Image.Image:
    lo, hi = mesh.bounds
    ctr = (lo + hi) / 2
    rad = np.linalg.norm(hi - lo) / 2
    a, e = math.radians(az), math.radians(el)
    eye = ctr + 2.6 * rad * np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
    f = (ctr - eye) / np.linalg.norm(ctr - eye)
    x = np.cross(f, [0, 0, 1.0])
    x /= np.linalg.norm(x)
    y = np.cross(x, f)
    t = math.tan(math.radians(22))
    jj, ii = np.meshgrid(np.arange(size) + 0.5, np.arange(size) + 0.5, indexing="ij")
    u = (ii / size * 2 - 1) * t
    v = (1 - jj / size * 2) * t
    d = (f[None, None] + u[..., None] * x + v[..., None] * y).reshape(-1, 3)
    face, _ = RayCaster(mesh).first_hit(np.broadcast_to(eye, d.shape), d)
    img = np.full((size * size, 3), 255.0)
    hit = face >= 0
    n = mesh.face_normals[face[hit]]
    light = np.array([0.4, -0.6, 0.7])
    light /= np.linalg.norm(light)
    lam = 0.45 + 0.55 * np.abs(n @ light)
    img[hit] = face_rgb[face[hit]] * lam[:, None]
    return Image.fromarray(np.clip(img, 0, 255).astype(np.uint8).reshape(size, size, 3))


def colours(labels: np.ndarray, highlight_only: bool = False) -> np.ndarray:
    rgb = np.tile(np.array(NEUTRAL, float), (len(labels), 1))
    for k, lab in enumerate(sorted(set(labels.tolist()) - {0})):
        rgb[labels == lab] = HIGHLIGHT if highlight_only else hex_rgb(PALETTE[k % len(PALETTE)])
    return rgb


def font(sz):
    for name in ("segoeui.ttf", "arial.ttf", "DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(name, sz)
        except OSError:
            continue
    return ImageFont.load_default()


VIEWS = {"minifigure": (300, 20), "mechanical": (240, 35), "organic": (250, 15), "cube_cylinder": (235, 30)}


def panel(model, mesh, labels, caption, sub, highlight_only=False):
    img = shade(mesh, colours(labels, highlight_only), *VIEWS.get(model, (240, 25)))
    canvas = Image.new("RGB", (img.width, img.height + 62), "white")
    canvas.paste(img, (0, 0))
    dr = ImageDraw.Draw(canvas)
    dr.text((10, img.height + 6), caption, fill=(40, 36, 29), font=font(19))
    dr.text((10, img.height + 34), sub, fill=(110, 100, 90), font=font(15))
    return canvas


def main(bench_path: str, out_dir: str) -> int:
    bench = json.loads(Path(bench_path).read_text(encoding="utf-8"))
    labels = np.load(bench_path + ".labels.npz")
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    by_model: dict[str, list] = {}
    for run in bench["runs"]:
        key = f"{run['model']}|{run['kind']}"
        if key in labels.files:
            by_model.setdefault(run["model"], []).append((run, labels[key]))
    written = []
    for model, runs in by_model.items():
        mesh = testmodels.load(model)
        panels = []
        for run, lab in runs:
            kind = run["kind"]
            if kind.startswith("cgal_sdf/auto/normal"):
                panels.append(panel(model, mesh, lab, "CGAL-SDF: Teile vorschlagen",
                                    f"{run['parts']} Teile · {run['wall_s']:.1f} s (CPU)"))
            elif kind.startswith("geosam2/click/"):
                name = kind.split("/", 2)[2]
                panels.append(panel(model, mesh, lab, f"GeoSAM2: Klick „{name}“",
                                    f"{run['wall_s']:.0f} s (CPU, Ansichten vorbereitet)", highlight_only=True))
            elif kind.startswith("geosam2/auto"):
                panels.append(panel(model, mesh, lab, "GeoSAM2: Teile vorschlagen",
                                    f"{run['parts']} Teile · {run['wall_s']:.0f} s (CPU)"))
        if not panels:
            continue
        w = sum(p.width for p in panels)
        h = max(p.height for p in panels) + 48
        sheet = Image.new("RGB", (w, h), "white")
        ImageDraw.Draw(sheet).text((12, 10), f"AP5 KI-Teileerkennung – {TITLES.get(model, model)} "
                                             f"({mesh.face_count} Dreiecke)", fill=(40, 36, 29), font=font(24))
        x = 0
        for p in panels:
            sheet.paste(p, (x, 48))
            x += p.width
        path = out / f"ap5_{model}_segmente.png"
        sheet.save(path, optimize=True)
        written.append(path)
    # the test case of the prompt: cube + cylinder -> 2 segments
    from d5x_segment import segment
    from d5x_segment.mesh import mesh_to_i2
    m = testmodels.cube_cylinder()
    res = segment({"i2_version": "0.1", "mesh": mesh_to_i2(m), "mode": "auto", "quality": "fast",
                   "backend": "cgal_sdf", "labels_format": "list"})
    lab = np.asarray(res["labels"])
    names = ", ".join(s["name"] for s in res["segments"])
    p = panel("cube_cylinder", m, lab, f"Würfel + Zylinder → {len(res['segments'])} Segmente", f"CGAL-SDF: {names}")
    path = out / "ap5_wuerfel_zylinder.png"
    p.save(path, optimize=True)
    written.append(path)
    for p in written:
        print(p)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
