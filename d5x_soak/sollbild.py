# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fehlererkennung per Soll-Bild: Kamerabild gegen das aus dem G-Code berechnete Bild (nur CPU, numpy + Pillow).

Idee nach kdmukAI-bot/3d-print-monitor (MIT), nur das Verfahren, kein Code übernommen.
Die Kamera ist genau das Modell der simulierten Twin-Kameras (phantom_view.html: Lochkamera + Tonnenverzeichnung).
Eine echte Kamera braucht eine eigene Kalibrierung, die gibt es hier noch nicht.

Bausteine: parse_gcode -> expected (Soll-Masken/-Umrisse je Teil) -> head_mask (Kopf und Arme) ->
outline_score + PartMonitor (Umriss steht noch?) und SceneMonitor (Vergleich mit der leeren Platte: Filament, wo keins
sein soll, und Teile, die nicht mehr an ihrem Platz stehen).
"""
from __future__ import annotations

import math
import re
from collections import deque
from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

LINE_WIDTH = 0.45          # mm, extruded line
SKIP_LAYERS = 10           # the first layers are too flat to be judged
WINDOW = 8                 # median over the last pictures
HEAD_HULL = "head_hull_v15_v24.json"        # both head shapes together: a piece of the head outside the mask counts as filament on the plate
GOOD, BAD = 0.80, 0.50     # a part that once reached GOOD (share of its own baseline) and falls below BAD is gone


# ------------------------------------------------------------------ camera
class Camera:
    """c: entry of phantom.camera_list (pos, target, hfov, k). Pictures of size (w, h), 16:9."""

    def __init__(self, c: dict, size=(1280, 720)):
        self.w, self.h = size
        self.pos = np.array(c["pos"], float)
        f = np.array(c["target"], float) - self.pos
        f /= np.linalg.norm(f)
        r = np.cross(f, (0.0, 0.0, 1.0))
        r /= np.linalg.norm(r)
        self.R = np.stack([r, np.cross(f, r), f])          # rows: right, down, forward
        self.tan = math.tan(math.radians(c["hfov"]) / 2)
        self.k = float(c.get("k", 0.0))

    def project(self, pts) -> tuple[np.ndarray, np.ndarray]:
        """World points (n, 3) -> (pixels (n, 2), depth (n,)). Points behind the camera get depth <= 0."""
        q = (np.asarray(pts, float).reshape(-1, 3) - self.pos) @ self.R.T
        z = q[:, 2]
        d = q[:, :2] / np.where(z > 1.0, z, np.nan)[:, None] / self.tan
        p = d.copy()                                       # the lens pass reads the scene at p * (1 + k r²)
        for _ in range(12):
            p = d / (1.0 + self.k * np.sum(p * p, axis=1))[:, None]
        aspect = self.h / self.w
        return np.stack([(p[:, 0] + 1) / 2 * self.w, (p[:, 1] / aspect + 1) / 2 * self.h], 1), z


# ------------------------------------------------------------------ G-code
@dataclass
class Part:
    name: str
    segments: list = field(default_factory=list)          # (x0, y0, x1, y1, z, layer)


_WORD = re.compile(r"([XYZE])(-?\d*\.?\d+)")


def parse_gcode(text: str) -> dict[str, Part]:
    """Extruding moves per part (EXCLUDE_OBJECT_START/END). Moves outside a part (skirt, prime tower) are left out;
    a file without parts is one part 'DRUCK'. G2/G3 are taken as straight lines."""
    return parse_file(text)[0]


def parse_file(text: str) -> tuple[dict[str, Part], Part]:
    """-> (parts as in parse_gcode, everything printed outside of them: it may lie there, but is not judged)."""
    parts: dict[str, Part] = {}
    loose = Part("DRUCK")
    pos, e, rel, erel, name, layer, last_z = [0.0, 0.0, 0.0], 0.0, False, False, None, 0, None
    for raw in text.splitlines():
        s = raw.split(";", 1)[0].strip().upper()
        if not s:
            continue
        cmd = s.split()[0]
        if cmd == "EXCLUDE_OBJECT_START":
            m = re.search(r"NAME=(\S+)", s)
            name = m.group(1) if m else None
        elif cmd == "EXCLUDE_OBJECT_END":
            name = None
        elif cmd in ("G90", "G91"):
            rel = erel = cmd == "G91"
        elif cmd in ("M82", "M83"):
            erel = cmd == "M83"
        elif cmd == "G92":
            w = dict(_WORD.findall(s[3:]))
            e = float(w.get("E", e))
        elif cmd in ("G0", "G1", "G2", "G3"):
            w = {k: float(v) for k, v in _WORD.findall(s[len(cmd):])}
            new = [pos[i] + w[a] if rel and a in w else w.get(a, pos[i]) for i, a in enumerate("XYZ")]
            de = 0.0
            if "E" in w:
                de = w["E"] if erel else w["E"] - e
                e = e + w["E"] if erel else w["E"]
            if de > 0 and new[:2] != pos[:2]:
                if last_z is None or new[2] > last_z + 1e-6:
                    layer, last_z = layer + 1, new[2]
                target = parts.setdefault(name, Part(name)) if name else loose
                target.segments.append((pos[0], pos[1], new[0], new[1], new[2], layer))
            pos = new
    return (parts, loose) if parts else ({"DRUCK": loose} if loose.segments else {}, Part("DRUCK"))


# ------------------------------------------------------------------ expected picture
def _blank(cam: Camera) -> Image.Image:
    return Image.new("L", (cam.w, cam.h), 0)


def part_mask(cam: Camera, part: Part, layer: int) -> np.ndarray:
    """Pixels the part covers after `layer` layers. Every extruded line is drawn with its width, bottom to top."""
    seg = np.array([s for s in part.segments if s[5] <= layer], float)
    im = _blank(cam)
    if not len(seg):
        return np.zeros((cam.h, cam.w), bool)
    a, za = cam.project(seg[:, [0, 1, 4]])
    b, zb = cam.project(seg[:, [2, 3, 4]])
    focal = cam.w / 2 / cam.tan
    d = ImageDraw.Draw(im)
    for p, q, z0, z1 in zip(a, b, za, zb):
        if z0 > 1 and z1 > 1 and np.isfinite(p).all() and np.isfinite(q).all():
            d.line([tuple(p), tuple(q)], fill=255, width=max(2, int(round(LINE_WIDTH * focal / z0 * 2))))
    return shrink(grow(np.array(im) > 0, 1), 1)              # close gaps between lines


def grow(mask: np.ndarray, px: int) -> np.ndarray:
    """Widen the mask by px on all four sides (square window). Pillow's MaxFilter gives the same pixels, but it took
    nine tenths of the time of a whole check (1.1 s a picture): here each axis is done in a few shifted ORs."""
    if px <= 0 or not mask.any():
        return mask
    out = mask
    for axis in (0, 1):
        for sign in (1, -1):
            done = 0
            while done < px:                               # widened by `done` already: that much more in one step
                step = min(done + 1, px - done)
                a = [slice(None), slice(None)]
                b = [slice(None), slice(None)]
                a[axis], b[axis] = (slice(step, None), slice(None, -step)) if sign > 0 else (slice(None, -step), slice(step, None))
                new = out.copy()
                new[tuple(a)] |= out[tuple(b)]
                out, done = new, done + step
    return out


def shrink(mask: np.ndarray, px: int) -> np.ndarray:
    return ~grow(~mask, px)


def outline(mask: np.ndarray) -> np.ndarray:
    return mask & ~shrink(mask, 1)


def expected(cam: Camera, parts: dict[str, Part], layer: int) -> dict[str, tuple[np.ndarray, np.ndarray]]:
    """{name: (mask, outline)}. Outline pixels hidden behind a part that stands nearer to the camera are left out."""
    def dist(p: Part) -> float:
        xy = np.array([s[:2] for s in p.segments])
        return float(np.linalg.norm(xy.mean(0) - cam.pos[:2])) if len(xy) else 0.0

    front = np.zeros((cam.h, cam.w), bool)
    out = {}
    for name, part in sorted(parts.items(), key=lambda kv: dist(kv[1])):
        m = part_mask(cam, part, layer)
        out[name] = (m, outline(m) & ~front)
        front |= m
    return out


# ------------------------------------------------------------------ head mask
def _hull2d(pts: np.ndarray) -> list[tuple[float, float]]:
    """Convex hull (monotone chain)."""
    p = sorted(set(map(tuple, pts.tolist())))
    if len(p) < 3:
        return p

    def half(seq):
        h = []
        for q in seq:
            while len(h) > 1 and (h[-1][0] - h[-2][0]) * (q[1] - h[-2][1]) - (h[-1][1] - h[-2][1]) * (q[0] - h[-2][0]) <= 0:
                h.pop()
            h.append(q)
        return h[:-1]

    return half(p) + half(reversed(p))


def head_mask(cam: Camera, hull_points, tcp, arms=(), arm_width=14.0, margin=8, joint=25.0) -> np.ndarray:
    """What head and arms hide at tool position tcp. hull_points: head hull relative to the nozzle (mm);
    arms: list of (start, end) world points, start at the head; the joints there stick out
    beyond head and rod (radius joint, mm): seen from K2's wide lens one of them passed as filament on the plate. Everything in front of the camera is masked, near or far."""
    im = _blank(cam)
    d = ImageDraw.Draw(im)
    q, z = cam.project(np.asarray(hull_points, float) + np.asarray(tcp, float))
    q = q[(z > 20) & np.isfinite(q).all(1)]
    if len(q) >= 3:
        d.polygon(_hull2d(q), fill=255)
    focal = cam.w / 2 / cam.tan
    for a, b in arms:
        pts = np.linspace(a, b, 25)
        p, z = cam.project(pts)
        if z[0] > 20 and np.isfinite(p[0]).all():
            r = joint * focal / z[0]
            d.ellipse([p[0][0] - r, p[0][1] - r, p[0][0] + r, p[0][1] + r], fill=255)
        for i in range(len(pts) - 1):
            if z[i] > 20 and z[i + 1] > 20 and np.isfinite(p[i:i + 2]).all():
                d.line([tuple(p[i]), tuple(p[i + 1])], fill=255, width=max(3, int(arm_width * focal / z[i])))
    return grow(np.array(im) > 0, margin)


# ------------------------------------------------------------------ outline score
def edges(rgb: np.ndarray, threshold=18.0) -> np.ndarray:
    """Strong brightness steps of a picture (h, w, 3 or h, w)."""
    g = rgb.astype(np.float32)
    if g.ndim == 3:
        g = g @ np.array([0.299, 0.587, 0.114], np.float32)
    g = np.array(Image.fromarray(g.astype(np.uint8)).filter(ImageFilter.GaussianBlur(0.8)), np.float32)
    gx, gy = np.zeros_like(g), np.zeros_like(g)
    gx[:, 1:-1] = g[:, 2:] - g[:, :-2]
    gy[1:-1, :] = g[2:, :] - g[:-2, :]
    return np.hypot(gx, gy) >= threshold


def outline_score(edge_near: np.ndarray, line: np.ndarray, hidden: np.ndarray, min_pixels=40) -> float | None:
    """Share of the visible expected outline that has an edge nearby; None if too little of it is visible."""
    visible = line & ~hidden
    n = int(visible.sum())
    if n < min_pixels or n < 0.25 * line.sum():
        return None
    return float(edge_near[visible].mean())


class PartMonitor:
    """Scores of one camera over time. A part is judged against its own usual median, so that weak contrast
    (grey on grey) does not raise an alarm by itself; such a part never reaches `seen` and stays unjudged. Usual, not
    best: with camera noise one lucky moment set the mark so high that a good part fell below it later."""

    def __init__(self, window=WINDOW, good=GOOD, bad=BAD, seen=0.45, skip_layers=SKIP_LAYERS):
        self.window, self.good, self.bad, self.seen, self.skip_layers = window, good, bad, seen, skip_layers
        self.scores: dict[str, deque] = {}
        self.base: dict[str, float] = {}
        self.medians: dict[str, list[float]] = {}
        self.low: dict[str, int] = {}                     # pictures in a row below the limit
        self.failed: set[str] = set()

    def add(self, rgb: np.ndarray, soll: dict, hidden: np.ndarray, layer: int, busy=False, tolerance=2,
            near: np.ndarray | None = None, light=1.0) -> set[str]:
        """light: brightness against the first picture. In half the light every edge is half as strong, so the limit goes down with it.
        busy: tool change, wipe/purge or pause: the picture is not counted. Returns the parts newly failed.
        near: grow(edges(rgb), tolerance) if the caller has it already (it is the costly step)."""
        if busy or layer <= self.skip_layers:
            return set()
        if near is None:
            near = grow(edges(rgb, 18.0 * min(max(light, 0.5), 1.0)), tolerance)
        new = set()
        for name, (_, line) in soll.items():
            s = outline_score(near, line, hidden)
            if s is None:
                continue
            q = self.scores.setdefault(name, deque(maxlen=self.window))
            q.append(s)
            if len(q) < self.window // 2 + 1:
                continue
            m = float(np.median(q))
            b = self.base.get(name, 0.0)
            if b >= self.seen and m < self.bad / self.good * b:
                self.low[name] = self.low.get(name, 0) + 1
                if self.low[name] >= self.window // 2 and name not in self.failed:
                    self.failed.add(name)
                    new.add(name)
            else:
                self.low[name] = 0
                self.failed.discard(name)
                if len(q) == self.window:
                    self.medians.setdefault(name, []).append(m)
                    self.base[name] = float(np.percentile(self.medians[name], 70))
        return new


# ------------------------------------------------------------------ plate and parts against the empty plate
def ndmin(a: np.ndarray) -> np.ndarray:
    """Smallest value among every pixel and its eight neighbours."""
    for axis in (0, 1):
        b = np.moveaxis(a, axis, 0)
        c = b.copy()
        c[1:] = np.minimum(c[1:], b[:-1])
        c[:-1] = np.minimum(c[:-1], b[1:])
        a = np.moveaxis(c, 0, axis)
    return a


class SceneMonitor:
    """Compares every picture with the picture of the empty plate and remembers per pixel what was seen there.

    foreign: something lies where only the plate belongs (loose filament, a part that has moved).
    gone:    a pixel inside a part that had shown the part shows the bare plate again (the part has left its place).
    A pixel counts after `need` pictures in a row that show it; pictures in which the head hides it neither help nor
    reset it. The first version wanted 6 hits in the last 8 pictures and so lost everything near the head."""

    MARGIN = 8                                            # px around a part where nothing is judged
    FINE_MARGIN = 8                                       # the same for the fine pattern
    CLEAR = 0.7                                           # a part must have stood out from the plate with this share of its pixels
    SAME, APART = 14.0, 40.0                              # brightness steps: up to here the bare plate, from here on surely a part
    LIGHT = (0.25, 3.5)                                   # brightness against the empty plate; beyond it the picture is useless
    ENOUGH = 0.05                                         # share of the plate that must be free and in view to compare the picture with it
    LIKE_PLATE = 0.5                                      # correlation of the free plate with the empty plate
    # fine pattern: brightness steps away from that of the plate, at least so many times the camera noise, and the share
    # of such pixels among 5 x 5 around
    PATTERN, NOISE, DENSE = 4.0, 8.0, 0.4
    # The grid of the plate shows where a part should stand. FIT: share of the fine pattern there that the empty plate
    # explains (1 = the bare plate; good prints up to 0.09, also with noise). LIKE: plain correlation, for a loose part
    # that still lies half on its place; it must have risen by RISE, because an infill can resemble the grid by chance.
    GRID_LOOKS, GRID_FIT, GRID_LIKE, GRID_RISE = 6, 0.5, 0.55, 0.4

    def __init__(self, empty: np.ndarray, empty_hidden: np.ndarray, bed: np.ndarray, need=4, area=100, share=0.25, colour=16.0,
                 brighter=22.0):
        self.need, self.area, self.share, self.colour, self.brighter = need, area, share, colour, brighter
        ys, xs = np.flatnonzero(bed.any(1)), np.flatnonzero(bed.any(0))
        self.box = (slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1))
        self.bed = bed[self.box]
        self.inner = self.bed & ~grow(~self.bed, 9)       # away from the rim of the plate and of the picture
        self.inner[:9] = self.inner[-9:] = self.inner[:, :9] = self.inner[:, -9:] = False
        self.empty = [empty[self.box][..., i].astype(np.float32) for i in range(3)]
        # darkest and brightest neighbour of every pixel: a camera that shakes by one pixel must not see the grid lines as new
        soft = [Image.fromarray(empty[self.box][..., i]) for i in range(3)]
        self.low = [np.array(c.filter(ImageFilter.MinFilter(3)), np.float32) for c in soft]
        self.high = [np.array(c.filter(ImageFilter.MaxFilter(3)), np.float32) for c in soft]
        self.empty_fine = self._fine(empty[self.box])
        self.fine_low, self.fine_high = ndmin(ndmin(self.empty_fine)), -ndmin(ndmin(-self.empty_fine))      # two pixels of shaking
        self.known = ~empty_hidden[self.box]              # where the plate has been seen empty
        self.foreign, self.part, self.bare = (np.zeros(self.bed.shape, np.uint8) for _ in range(3))
        self.usable, self.why, self.full, self.light = False, "noch kein Bild", False, 1.0
        self.foreign_px, self.missing, self.gone = 0, {}, set()
        self.grid: dict[str, list[tuple]] = {}                  # per part: how much its place looks like the bare grid
        self.contrast: dict[str, tuple[int, float, float]] = {}       # per part: looks, running share of pixels that show it, best of that

    @staticmethod
    def _blocks(m: np.ndarray, n=6) -> np.ndarray:
        h, w = m.shape[0] // n, m.shape[1] // n
        return m[:h * n, :w * n].reshape(h, n, w, n)

    @staticmethod
    def _fine(rgb: np.ndarray) -> np.ndarray:
        """Grey picture without light and shadow: only the fine pattern, about 2 to 15 px."""
        g = Image.fromarray(np.dot(rgb.astype(np.float32), (1 / 3, 1 / 3, 1 / 3)).astype(np.uint8))
        return np.array(g.filter(ImageFilter.GaussianBlur(1.2)), np.float32) - np.array(g.filter(ImageFilter.BoxBlur(7)), np.float32)

    def _plate(self, rgb: np.ndarray, free: np.ndarray):
        """-> (picture channels, brightness per channel against the empty plate); sets usable/why."""
        now = [rgb[self.box][..., i].astype(np.float32) for i in range(3)]
        self.usable, self.why = False, "Platte verdeckt"
        f = self._blocks(free).min(axis=(1, 3))           # squares of 6 px that are free: their mean is free of camera noise
        if f.sum() < self.ENOUGH * self._blocks(self.bed).min(axis=(1, 3)).sum():
            return now, None
        a, b = ([self._blocks(c).mean(axis=(1, 3)) for c in q] for q in (now, self.empty))
        # the brightest fifth sets the light: the median would follow a shadow and make the lit rest look too bright
        gain = [float(np.percentile(x[f] / np.maximum(y[f], 8.0), 80)) for x, y in zip(a, b)]
        # the grid of the plate, as steps between neighbouring squares: a soft shadow or a lamp hardly changes them
        x, y = sum(a), sum(b)
        x, y = (np.concatenate([np.diff(q, axis=1)[f[:, 1:] & f[:, :-1]], np.diff(q, axis=0)[f[1:] & f[:-1]]]) for q in (x, y))
        x = np.clip(x, -4 * y.std(), 4 * y.std())         # one big dark thing on the plate must not outweigh the whole grid
        self.like = like = float((x * y).sum() / (np.sqrt((x * x).sum() * (y * y).sum()) + 1e-6))
        burnt = float((np.maximum.reduce(now)[free] >= 252).mean() - (np.maximum.reduce(self.empty)[free] >= 252).mean())
        if burnt > 0.3 or not self.LIGHT[0] < sum(gain) / 3 < self.LIGHT[1]:      # burnt out: the colours say nothing any more
            self.why = "Bild zu dunkel oder zu hell"
        elif like < self.LIKE_PLATE:
            self.why = "Bild zeigt die Platte nicht"
        else:
            self.usable, self.why = True, ""
        return now, gain

    def _differs(self, now: list, gain: list) -> tuple[np.ndarray, np.ndarray]:
        """-> (does not look like the plate, distance to the plate in brightness steps). Another colour, brighter, or
        nearly black; only darker is a shadow and does not count."""
        plate = [b * g for b, g in zip(self.empty, gain)]
        low, high = ([b * g for b, g in zip(q, gain)] for q in (self.low, self.high))
        shade = sum(a * b for a, b in zip(now, plate)) / (sum(b * b for b in plate) + 1.0)
        s = np.maximum(shade, 0.05)
        off = np.maximum.reduce([np.abs(a - s * np.clip(a / s, lo, hi)) for a, lo, hi in zip(now, low, high)])
        rest = [a - np.clip(a, lo, hi) for a, lo, hi in zip(now, low, high)]
        return (off > self.colour) | (sum(rest) > 3 * self.brighter) | (shade < 0.35), np.maximum.reduce([np.abs(r) for r in rest])

    def add(self, rgb: np.ndarray, soll: dict, hidden: np.ndarray, beside: np.ndarray | None = None,
            begun=True) -> tuple[set[str], int]:
        """soll: expected(), nearest part first; beside: mask of what else may lie there (skirt, prime tower).
        begun: every part has some finished layers, so an empty place means a missing part.
        Returns (parts that are gone, foreign pixels if above the limit else 0)."""
        shape = self.bed.shape
        masks = {n: m[self.box] for n, (m, _) in soll.items()}
        union = np.logical_or.reduce(list(masks.values())) if masks else np.zeros(shape, bool)
        visible = ~hidden[self.box] & self.known
        printed = union if beside is None else union | beside[self.box]
        free = visible & self.bed & ~grow(printed, self.MARGIN)
        now, gain = self._plate(rgb, free)
        # a print that fills the plate leaves nothing to compare: that is no failure of the camera
        self.full = not self.usable and gain is None and (self.bed & ~grow(union, self.MARGIN)).sum() < 3 * self.ENOUGH * self.bed.sum()
        if not self.usable:
            return set(), 0
        other, step = self._differs(now, gain)
        self.now, self.other, self.step, self.light = now, other, step, sum(gain) / 3
        hit = grow(shrink(other, 1), 1)                   # single pixels are noise
        # threads in a darker tone of the plate pass as shadow by colour, but a shadow has no fine pattern
        fine, g = self._fine(rgb[self.box]), sum(gain) / 3
        odd = np.maximum(g * self.fine_low - fine, fine - g * self.fine_high)
        sure = free & self.inner                          # a noisy or shaking camera shows itself all over the plate and raises the limit
        odd = odd > max(self.PATTERN, self.NOISE * float(np.percentile(odd[sure], 90))) if sure.any() else sure
        dense = np.array(Image.fromarray((odd & self.inner).astype(np.uint8) * 200).filter(ImageFilter.BoxBlur(2)))
        dense = (dense > 200 * self.DENSE) & self.inner
        if self.FINE_MARGIN > self.MARGIN:                # the edge of a part itself is part of the fine pattern around it
            dense &= ~grow(printed, self.FINE_MARGIN)
        hit = free & (hit | dense)
        self.foreign[visible & ~hit] = 0
        self.foreign[hit] = np.minimum(self.foreign[hit], 250) + 1
        inside = shrink(union, 2) & visible
        # between "clearly not the plate" and "the plate itself" lies a gap: a beige part on a beige plate is neither,
        # instead of changing sides from picture to picture. A shadow cannot hurt here, it only looks like "still there".
        shows, bare = inside & (step > self.APART), inside & (step < self.SAME)
        self.part[shows] = np.minimum(self.part[shows], 250) + 1
        self.bare[shows] = 0
        self.bare[bare] = np.minimum(self.bare[bare], 250) + 1
        self.foreign_px = int((self.foreign >= self.need).sum())
        self.missing, front = {}, np.zeros(shape, bool)
        core = shrink(union, 3) & visible
        for name, m in masks.items():
            mine = m & ~front
            front |= m
            here = mine & inside
            at = mine & core
            if begun and at.sum() >= 150:
                x, y = fine[at], g * self.empty_fine[at]
                yy = float((y * y).sum()) + 1e-6
                self.grid.setdefault(name, []).append((float((x * y).sum() / np.sqrt((x * x).sum() * yy + 1e-6)), 1 - float(((x - y) ** 2).sum()) / yy))
            n = int(here.sum())
            if n >= 60:
                looks, now_, best = self.contrast.get(name, (0, 0.0, 0.0))
                share = float((here & shows).sum()) / n
                now_ = share if not looks else 0.8 * now_ + 0.2 * share
                self.contrast[name] = (looks + 1, now_, max(best, now_) if looks >= 3 else 0.0)
            own = mine & (self.part >= 3)
            n = int(own.sum())
            if n >= 60 and self.contrast.get(name, (0, 0.0, 0.0))[2] >= self.CLEAR:
                self.missing[name] = float((own & (self.bare >= self.need)).sum()) / n
        # a part that never came (first layer not sticking) or has the colour of the plate gives itself away by the grid
        gone = {n for n in masks if self._grid_shows(n)}
        self.gone = gone | {n for n, v in self.missing.items() if v >= self.share}
        return self.gone, self.foreign_px if self.foreign_px >= self.area else 0

    def vouches(self, name: str) -> bool:
        """Against an alarm of the outline alone: the part stands, or its place does not look like the plate at all."""
        q = self.grid.get(name, [])[-self.GRID_LOOKS:]
        return self.stands(name) or (len(q) == self.GRID_LOOKS and float(np.median([v[0] for v in q])) < 0.3)

    def _grid_shows(self, name: str) -> bool:
        q = self.grid.get(name, [])
        if len(q) < self.GRID_LOOKS or self.stands(name):
            return False
        like, fit = np.median(q[-self.GRID_LOOKS:], axis=0)
        before = [v[0] for v in q[:-self.GRID_LOOKS]]
        risen = len(before) >= 2 * self.GRID_LOOKS and like - np.median(before) >= self.GRID_RISE
        return bool(fit >= self.GRID_FIT or (like >= self.GRID_LIKE and fit > -0.6 and risen))

    def accept(self) -> set[str]:
        """After a pause the user went on: what lies there now is known and no longer judged. Returns the parts that are gone."""
        self.known &= ~grow(self.foreign > 0, 6)
        self.foreign[:] = 0
        return set(self.gone)

    def stands(self, name: str) -> bool:
        """The part is plainly there: it stood out from the plate and still does. The outline score alone also drops when
        the head hides the clear edges of a small part and only the soft ones are left (good print 5004 of the bench)."""
        _, now, best = self.contrast.get(name, (0, 0.0, 0.0))
        return best >= self.CLEAR and now >= 0.8 * best


# ------------------------------------------------------------------ is the picture itself sound?
NOISY = 5.0                                  # fine steps against the first picture; good prints stay below 2


def grain(rgb: np.ndarray) -> float:
    """Mean step between neighbouring pixels: noise raises it many times."""
    g = rgb[::4].astype(np.float32).mean(axis=2)
    return float(np.mean(np.abs(np.diff(g, axis=1))))


# ------------------------------------------------------------------ reaction and watchdog
class Guard:
    """Turns findings into an action and reports when the detection itself is out. pause(reason) and warn(reason)
    are given by the caller. judged: the picture could be scored (not missing, not fully hidden).

    Watchdog (requirement 4: no picture / detection dead = warning, then pause): blind time is counted in wall
    seconds AND in print layers, whichever comes first. Layers matter at high playback speed, where 120 s used to be
    dozens of layers without any check; the 30 test prints never got a warning although some had only 5 pictures."""

    def __init__(self, pause, warn, timeout=30.0, pause_after=120.0, warn_layers=2, pause_layers=3):
        self.pause, self.warn, self.timeout, self.pause_after = pause, warn, timeout, pause_after
        self.warn_layers, self.pause_layers = warn_layers, pause_layers
        self.last: float | None = None
        self.last_layer: int | None = None
        self.out = self.stopped = False

    def found(self, parts=(), foreign_px=0, gone=(), more=()):
        """more: findings of the other checks, as text."""
        reasons = [f"Teil {n}: steht nicht mehr an seinem Platz" for n in sorted(gone)]
        reasons += [f"Teil {n}: Umriss weg" for n in sorted(set(parts) - set(gone))]
        if foreign_px:
            reasons.append("Filament, wo keins sein soll")
        reasons += [m for m in more if m not in reasons]
        if reasons and not self.stopped:
            self.stopped = True
            self.pause("; ".join(reasons))

    def tick(self, now: float, judged: bool, printing=True, layer: int | None = None, why=""):
        """Call regularly, also when no picture arrives. layer: current print layer (None = count seconds only).
        why: what is wrong with the pictures, for the message."""
        if not printing or self.last is None or judged:
            self.last = now
            self.last_layer = layer
            self.out = False
            return
        blind_s = now - self.last
        blind_layers = layer - self.last_layer if layer is not None and self.last_layer is not None else 0
        if (blind_s > self.timeout or blind_layers >= self.warn_layers) and not self.out:
            self.out = True
            self.warn(f"Fehlererkennung arbeitet seit {int(blind_s)} s / {blind_layers} Lagen nicht" + (f" ({why})" if why else ""))
        if (blind_s > self.pause_after or blind_layers >= self.pause_layers) and not self.stopped:
            self.stopped = True
            self.pause(f"Fehlererkennung ohne Bild seit {int(blind_s)} s / {blind_layers} Lagen" + (f" ({why})" if why else ""))


def bed_mask(cam: Camera, radius=215.0, z=0.0) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 180)
    q, _ = cam.project(np.stack([radius * np.cos(a), radius * np.sin(a), np.full_like(a, z)], 1))
    im = _blank(cam)
    ImageDraw.Draw(im).polygon([tuple(p) for p in q if np.isfinite(p).all()], fill=255)
    return np.array(im) > 0
