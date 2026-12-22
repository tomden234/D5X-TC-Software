# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fehlererkennung per Soll-Bild: Kamerabild gegen das aus dem G-Code berechnete Bild (nur CPU, numpy + Pillow).

Idee nach kdmukAI-bot/3d-print-monitor (MIT), nur das Verfahren, kein Code übernommen.
Die Kamera ist genau das Modell der simulierten Twin-Kameras (phantom_view.html: Lochkamera + Tonnenverzeichnung).
Eine echte Kamera braucht eine eigene Kalibrierung, die gibt es hier noch nicht.

Bausteine: parse_gcode -> expected (Soll-Masken/-Umrisse je Teil) -> head_mask (Kopf und Arme) ->
outline_score + PartMonitor (Umriss steht noch?) und foreign_mask + ForeignMonitor (Filament, wo keins sein soll).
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
    """Extruding moves per part (EXCLUDE_OBJECT_START/END). Moves outside a part (purge, prime tower) are left out;
    a file without parts is one part 'DRUCK'. G2/G3 are taken as straight lines."""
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
    return parts or ({"DRUCK": loose} if loose.segments else {})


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
        return float(np.linalg.norm(xy.mean(0) - cam.pos[:2]))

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


def head_mask(cam: Camera, hull_points, tcp, arms=(), arm_width=14.0, margin=8) -> np.ndarray:
    """What head and arms hide at tool position tcp. hull_points: head hull relative to the nozzle (mm);
    arms: list of (start, end) world points. Everything in front of the camera is masked, near or far."""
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
    """Scores of one camera over time. A part is judged against its own best median, so that weak contrast
    (grey on grey) does not raise an alarm by itself; such a part never reaches `seen` and stays unjudged."""

    def __init__(self, window=WINDOW, good=GOOD, bad=BAD, seen=0.45, skip_layers=SKIP_LAYERS):
        self.window, self.good, self.bad, self.seen, self.skip_layers = window, good, bad, seen, skip_layers
        self.scores: dict[str, deque] = {}
        self.base: dict[str, float] = {}
        self.failed: set[str] = set()

    def add(self, rgb: np.ndarray, soll: dict, hidden: np.ndarray, layer: int, busy=False, tolerance=2,
            near: np.ndarray | None = None) -> set[str]:
        """busy: tool change, wipe/purge or pause: the picture is not counted. Returns the parts newly failed.
        near: grow(edges(rgb), tolerance) if the caller has it already (it is the costly step)."""
        if busy or layer <= self.skip_layers:
            return set()
        if near is None:
            near = grow(edges(rgb), tolerance)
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
                if name not in self.failed:
                    self.failed.add(name)
                    new.add(name)
            elif len(q) == self.window:
                self.base[name] = max(b, m)
        return new


# ------------------------------------------------------------------ foreign filament
def foreign_mask(rgb: np.ndarray, empty: np.ndarray, allowed: np.ndarray, hidden: np.ndarray, bed: np.ndarray,
                 brighter=22.0, colour=30.0) -> np.ndarray:
    """Pixels on the plate that differ from the empty plate although nothing belongs there. Darker alone does not
    count (shadows); grey or black filament is therefore found badly (open point of the draft)."""
    hit = np.zeros(bed.shape, bool)
    ys, xs = np.flatnonzero(bed.any(1)), np.flatnonzero(bed.any(0))
    if not len(ys):
        return hit
    box = (slice(ys[0], ys[-1] + 1), slice(xs[0], xs[-1] + 1))                   # the rest of the picture is never counted
    d = [rgb[box][..., i].astype(np.float32) - empty[box][..., i] for i in range(3)]
    lift = (d[0] + d[1] + d[2]) / 3
    chroma = np.maximum(np.maximum(np.abs(d[0] - lift), np.abs(d[1] - lift)), np.abs(d[2] - lift))
    hit[box] = ((lift > brighter) | (chroma > colour)) & bed[box] & ~allowed[box] & ~hidden[box]
    return grow(shrink(hit, 1), 1)                           # single pixels are noise


class ForeignMonitor:
    """Alarm when foreign pixels stay: at least `votes` of the last `window` pictures, at least `area` pixels."""

    def __init__(self, window=WINDOW, votes=6, area=150):
        self.window, self.votes, self.area = window, votes, area
        self.hits: deque = deque(maxlen=window)

    def add(self, hit: np.ndarray, hidden: np.ndarray, busy=False) -> int:
        """Returns the number of persistent foreign pixels if above the area limit, else 0."""
        if busy:
            return 0
        self.hits.append((hit, hidden))
        if len(self.hits) < self.votes:
            return 0
        count = sum(h.astype(np.uint8) for h, _ in self.hits)
        n = int((count >= self.votes).sum())
        return n if n >= self.area else 0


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

    def found(self, parts=(), foreign_px=0):
        reasons = [f"Teil {n}: Umriss weg" for n in sorted(parts)]
        if foreign_px:
            reasons.append("Filament, wo keins sein soll")
        if reasons and not self.stopped:
            self.stopped = True
            self.pause("; ".join(reasons))

    def tick(self, now: float, judged: bool, printing=True, layer: int | None = None):
        """Call regularly, also when no picture arrives. layer: current print layer (None = count seconds only)."""
        if not printing or self.last is None or judged:
            self.last = now
            self.last_layer = layer
            self.out = False
            return
        blind_s = now - self.last
        blind_layers = layer - self.last_layer if layer is not None and self.last_layer is not None else 0
        if (blind_s > self.timeout or blind_layers >= self.warn_layers) and not self.out:
            self.out = True
            self.warn(f"Fehlererkennung arbeitet seit {int(blind_s)} s / {blind_layers} Lagen nicht")
        if (blind_s > self.pause_after or blind_layers >= self.pause_layers) and not self.stopped:
            self.stopped = True
            self.pause(f"Fehlererkennung ohne Bild seit {int(blind_s)} s / {blind_layers} Lagen")


def bed_mask(cam: Camera, radius=215.0, z=0.0) -> np.ndarray:
    a = np.linspace(0, 2 * np.pi, 180)
    q, _ = cam.project(np.stack([radius * np.cos(a), radius * np.sin(a), np.full_like(a, z)], 1))
    im = _blank(cam)
    ImageDraw.Draw(im).polygon([tuple(p) for p in q if np.isfinite(p).all()], fill=255)
    return np.array(im) > 0
