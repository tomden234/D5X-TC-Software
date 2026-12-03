#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP12 shared helpers for the CMYK tools (CLI wrapper, STL writer, G-code statistics).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Helpers used by make_cmyk_testmodels.py, gcode_stats.py and make_ap12_images.py.

Only the Python standard library is needed here (numpy/matplotlib only for the images).
"""
import json
import re
import struct
import subprocess
from pathlib import Path

PHYSICAL_TOOLS = 8  # T0..T7 (ANTWORTEN D1-F4)


# ---------------------------------------------------------------------------------------------------
# d5x_cmyk_cli
class Cli:
    def __init__(self, exe):
        self.exe = str(exe)

    def run(self, *args, out=None):
        cmd = [self.exe, *map(str, args)]
        if out is not None:
            cmd += ["--out", str(out)]
        res = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        if res.returncode != 0:
            raise RuntimeError(f"{' '.join(cmd)} failed: {res.stderr.strip()}")
        if out is not None:
            return json.loads(Path(out).read_text(encoding="utf-8"))
        return json.loads(res.stdout)


# ---------------------------------------------------------------------------------------------------
# Colours
def hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def rgb_to_hex(c):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02X}" for v in c)


def srgb_to_linear(v):
    return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4


def linear_to_srgb(v):
    return v * 12.92 if v <= 0.0031308 else 1.055 * v ** (1 / 2.4) - 0.055


def srgb_to_lab(c):
    r, g, b = (srgb_to_linear(v) for v in c)
    x = 0.4124564 * r + 0.3575761 * g + 0.1804375 * b
    y = 0.2126729 * r + 0.7151522 * g + 0.0721750 * b
    z = 0.0193339 * r + 0.1191920 * g + 0.9503041 * b

    def f(t):
        d = 6 / 29
        return t ** (1 / 3) if t > d ** 3 else t / (3 * d * d) + 4 / 29

    fx, fy, fz = f(x / 0.95047), f(y / 1.0), f(z / 1.08883)
    return (116 * fy - 16, 500 * (fx - fy), 200 * (fy - fz))


def lab_to_srgb(lab):
    L, a, b = lab
    fy = (L + 16) / 116
    fx, fz = fy + a / 500, fy - b / 200

    def finv(t):
        d = 6 / 29
        return t ** 3 if t > d else 3 * d * d * (t - 4 / 29)

    x, y, z = 0.95047 * finv(fx), finv(fy), 1.08883 * finv(fz)
    r = 3.2404542 * x - 1.5371385 * y - 0.4985314 * z
    g = -0.9692660 * x + 1.8760108 * y + 0.0415560 * z
    bb = 0.0556434 * x - 0.2040259 * y + 1.0572252 * z
    return tuple(min(1.0, max(0.0, linear_to_srgb(max(0.0, v)))) for v in (r, g, bb))


def lab_gradient(hex_a, hex_b, steps):
    """Colours evenly spaced in CIELAB between two sRGB colours (inclusive)."""
    la, lb = srgb_to_lab(hex_to_rgb(hex_a)), srgb_to_lab(hex_to_rgb(hex_b))
    out = []
    for i in range(steps):
        t = i / (steps - 1) if steps > 1 else 0.0
        out.append(rgb_to_hex(lab_to_srgb(tuple(la[k] + (lb[k] - la[k]) * t for k in range(3)))))
    return out


# ---------------------------------------------------------------------------------------------------
# STL (binary) for axis aligned boxes
def box_triangles(x0, y0, z0, x1, y1, z1):
    v = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [((0, 2, 1), (0, 3, 2), (0, 0, -1)), ((4, 5, 6), (4, 6, 7), (0, 0, 1)),
             ((0, 1, 5), (0, 5, 4), (0, -1, 0)), ((2, 3, 7), (2, 7, 6), (0, 1, 0)),
             ((1, 2, 6), (1, 6, 5), (1, 0, 0)), ((0, 4, 7), (0, 7, 3), (-1, 0, 0))]
    tris = []
    for t1, t2, n in faces:
        tris.append((n, v[t1[0]], v[t1[1]], v[t1[2]]))
        tris.append((n, v[t2[0]], v[t2[1]], v[t2[2]]))
    return tris


def write_stl(path, triangles, name="d5x_ap12"):
    path = Path(path)
    with path.open("wb") as f:
        f.write(name.encode("ascii", "replace")[:80].ljust(80, b" "))
        f.write(struct.pack("<I", len(triangles)))
        for n, a, b, c in triangles:
            f.write(struct.pack("<12fH", *n, *a, *b, *c, 0))


def read_stl_bbox(path):
    data = Path(path).read_bytes()
    count = struct.unpack_from("<I", data, 80)[0]
    mins, maxs = [1e9] * 3, [-1e9] * 3
    for i in range(count):
        vals = struct.unpack_from("<12f", data, 84 + i * 50)
        for k in range(3):
            for p in (vals[3 + k], vals[6 + k], vals[9 + k]):
                mins[k] = min(mins[k], p)
                maxs[k] = max(maxs[k], p)
    return count, mins, maxs


# ---------------------------------------------------------------------------------------------------
# G-code statistics (tool changes per layer)
TOOL_RE = re.compile(r"^T(\d+)\s*(?:;.*)?$")
PRINT_START_RE = re.compile(r"^PRINT_START\b.*\bTOOL=(\d+)")
LAYER_RE = re.compile(r"^;\s*(?:LAYER_CHANGE|CHANGE_LAYER)\b")
EST_RE = re.compile(r"^;\s*(?:estimated printing time|total estimated time).*?[=:]\s*(.+)$", re.I)


MOVE_RE = re.compile(r"^G[0-3]\b")
E_RE = re.compile(r"\bE(-?\d*\.?\d+)")


def gcode_stats(path):
    """Counts tool changes (`T<n>` lines that select another tool) per layer.

    A tool belongs to a layer when it extrudes on it (G0-G3 with positive E in relative mode, or
    increasing E in absolute mode). Returns a dict with total changes, per-layer changes and tool
    sets, layer count, the tools used and Orca's own time estimate text (if present).
    """
    current = None
    layers = []          # list of dicts {changes, tools}
    layer = {"changes": 0, "tools": set()}
    changes = 0
    est = None
    tools_used = set()
    relative_e, last_e = True, 0.0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s:
                continue
            if s.startswith(";"):
                if LAYER_RE.match(s):
                    layers.append(layer)
                    layer = {"changes": 0, "tools": set()}
                    continue
                m = EST_RE.match(s)
                if m and est is None:
                    est = m.group(1).strip()
                continue
            code = s.split(";", 1)[0].strip()
            if MOVE_RE.match(code):
                m = E_RE.search(code)
                if m and current is not None:
                    e = float(m.group(1))
                    extrudes = e > 0 if relative_e else e > last_e + 1e-9
                    if not relative_e:
                        last_e = e
                    if extrudes:
                        layer["tools"].add(current)
                continue
            if code in ("M83",):
                relative_e = True
                continue
            if code in ("M82",):
                relative_e = False
                continue
            if code.startswith("G92"):
                m = E_RE.search(code)
                if m:
                    last_e = float(m.group(1))
                continue
            m = PRINT_START_RE.match(code)
            if m and current is None:
                current = int(m.group(1))
                continue
            m = TOOL_RE.match(code)
            if m:
                t = int(m.group(1))
                tools_used.add(t)
                if current is not None and t != current:
                    changes += 1
                    layer["changes"] += 1
                current = t
                continue
    layers.append(layer)
    # The block before the first layer marker is the start G-code.
    start, printed = layers[0], layers[1:]
    return {
        "total_changes": changes,
        "changes_in_start": start["changes"],
        "layer_count": len(printed),
        "per_layer_changes": [l["changes"] for l in printed],
        "per_layer_tools": [sorted(l["tools"]) for l in printed],
        "tools_used": sorted(tools_used),
        "orca_time_estimate": est,
    }


def cost(changes, costs):
    """Same formula as CostModel.cpp."""
    t = changes * costs["tool_change_s"]
    p = changes * costs["prime_wipe_s"]
    w = changes * costs["purge_mg_per_change"] / 1000.0
    return {"changes": changes, "change_time_s": t, "prime_time_s": p, "total_time_s": t + p,
            "waste_g": w, "waste_eur": w / 1000.0 * costs["filament_eur_per_kg"]}
