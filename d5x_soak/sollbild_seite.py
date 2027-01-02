# SPDX-License-Identifier: AGPL-3.0-or-later
"""Soll-Bild, zweite Kamera: K3 schaut flach über die Platte und sieht, was K2 von schräg oben nicht sieht.

SideMonitor: Höhe der Teile (wächst nicht weiter = es kommt kein Material mehr), Ecke steht hoch, Fäden, lose Linien.
NozzleMonitor: Klumpen an der Düse. Beide vergleichen mit eigenen früheren Bildern, es gibt kein angelerntes Modell.
Alles nur an gerechneten Bildern erprobt; eine echte Kamera muss dafür auf etwa 1 Bildpunkt genau eingemessen sein.
"""
from __future__ import annotations

import colorsys

import numpy as np

from . import sollbild as sb


def space_mask(cam: sb.Camera, top: float, radius=215.0) -> np.ndarray:
    """Pixels in which something printed can be seen: the plate and the air above it up to `top` mm."""
    a = np.linspace(0, 2 * np.pi, 180, endpoint=False)
    ring = np.stack([radius * np.cos(a), radius * np.sin(a), np.zeros_like(a)], 1)
    ring = ring[(ring - cam.pos) @ cam.R[2] > 40.0]                     # the part of the plate below the camera is out of its view
    q, _ = cam.project(np.concatenate([ring, ring + (0.0, 0.0, top)]))
    im = sb._blank(cam)
    sb.ImageDraw.Draw(im).polygon(sb._hull2d(q[np.isfinite(q).all(1)]), fill=255)
    return np.array(im) > 0


def without_top(cam: sb.Camera, parts: dict[str, sb.Part], layer: int, px: float) -> dict[str, sb.Part]:
    """The parts as they stand after `layer` layers with so much missing at the top as the camera sees as `px` pixels."""
    out = {}
    for name, p in parts.items():
        far = float(np.mean((np.array([(s[0], s[1], s[4]) for s in p.segments]) - cam.pos) @ cam.R[2])) if p.segments else 1.0
        top = max((s[4] for s in p.segments if s[5] <= layer), default=0.0) - px * max(far, 1.0) * cam.tan / (cam.w / 2)
        out[name] = sb.Part(name, [s for s in p.segments if s[4] <= top + 1e-6])
    return out


class SideMonitor(sb.SceneMonitor):
    """The comparison with the empty picture, for the flat view: closer to the parts, and with their height."""

    MARGIN, FINE_MARGIN = 3, 14
    HEIGHT = 4.0                                          # px that must be missing at the top of a part (about 2 mm)
    BARE = 0.6                                            # share of that strip that shows what is behind the part
    LOOKS = 4                                             # pictures in a row
    ABOVE, RISE = 14, 3                                   # px looked at above the edge of a part, px that it stands over (after the first one)
    WIDTH, WIDTH_STEEP = 5, 10                            # columns next to each other; from above the edge is the plate, not the air
    FLAT = 3                                              # finished layers from which a part has an edge that can be judged
    SLIGHT, SLIGHT_LOOKS = 3, 6                           # a narrow rise at the top counts when it is seen in this many pictures
    SIDEWAYS = 7                                          # the same for the left and right edge
    OFTEN = 0.5                                           # a part whose top stands out in fewer looks than this is not judged by its wall
    TORN = 25                                             # px of a part that had shown it and now show what is behind it

    def __init__(self, cam: sb.Camera, empty: np.ndarray, hidden: np.ndarray, top: float, **kw):
        super().__init__(empty, hidden, space_mask(cam, top + 15.0), **{"area": 60, **kw})
        self.cam = cam
        self.width = self.WIDTH if abs(cam.R[2][2]) < 0.2 else self.WIDTH_STEEP
        self.tone: dict[str, tuple[int, np.ndarray]] = {}              # per part: looks that showed its top, colour of it
        self.asked: dict[str, int] = {}                                  # looks at the top of a part, whether it stood out or not
        self.short: dict[str, int] = {}                                  # pictures in a row in which the top is missing
        self.stopped: set[str] = set()                                   # parts that no longer grow
        self.torn: dict[str, int] = {}
        self.wall = np.zeros(self.bed.shape, np.uint16)                  # how often a pixel has shown the wall of a part
        self.edge: dict[tuple, np.ndarray] = {}                          # per part, side and column: how far it stood over its edge, last pictures
        self.raised: dict[tuple, int] = {}                               # per part and side: columns next to each other that stand over
        self.shifted: set[str] = set()                                   # parts whose upper layers lie beside the lower ones
        self.lifted: set[str] = set()                                    # parts that bend up at a corner
        self.slight: dict[str, int] = {}                                 # per part: pictures that showed a narrow rise

    def _profile(self, name: str, turn: int, m: np.ndarray, union: np.ndarray, free: np.ndarray, other: np.ndarray):
        """How far the part stands over its expected edge, column by column. turn: which side is up (np.rot90: 0 top, 1 right,
        3 left). The middle of all columns is the error of the camera position; a bent corner stands out from it."""
        m, union, free, other = (np.rot90(a, turn) for a in (m, union, free, other))
        cols = np.flatnonzero(m.any(0))
        if len(cols) < 2 * self.width:
            return
        top = m[:, cols].argmax(0)
        rows = top - np.arange(1, self.ABOVE + 1)[:, None]
        inside = rows >= 0
        rows = np.maximum(rows, 0)
        clear = (inside & free[rows, cols] & ~union[rows, cols]).all(0)
        high = other[rows, cols].sum(0).astype(float)
        last = self.edge.setdefault((name, turn), np.full((self.LOOKS, m.shape[1]), np.nan))
        at = cols[clear]
        last[:, at] = np.roll(last[:, at], 1, axis=0)
        last[0, at] = high[clear]
        seen = ~np.isnan(last).any(0)
        if seen.sum() < 2 * self.width:
            return
        rise = last.min(0)
        over = np.zeros(m.shape[1])
        over[seen] = rise[seen] - min(float(np.median(rise[seen])), self.RISE) >= self.RISE
        self.raised[name, turn] = int(np.convolve(over, np.ones(self.width + self.width // 2)).max())

    def _stands_out(self, colour: np.ndarray) -> np.ndarray:
        """Per pixel: how far this colour is from everything the empty picture shows there and right beside it (brightness steps)."""
        return np.maximum.reduce([np.abs(t - np.clip(t, lo, hi)) for t, lo, hi in zip(colour, self.low, self.high)])

    def heights(self, soll: dict, lower: dict, hidden: np.ndarray, beside: np.ndarray | None = None, layers: int = 99) -> set[str]:
        """layers: finished ones. soll, lower: expected() now and with the uppermost HEIGHT pixels left out (without_top). After add() of the same picture."""
        if not self.usable:
            return self.stopped
        free = ~hidden[self.box] & self.known & self.bed
        front = np.zeros(self.bed.shape, bool)
        union = np.logical_or.reduce([m[self.box] for m, _ in soll.values()]) if soll else front
        if beside is not None:
            union = union | beside[self.box]
        for name, (m, _) in soll.items():
            m = m[self.box]
            mine = sb.shrink(sb.grow(m, 4), 4) & ~front                  # between the lines of a sparse filling lie gaps
            over = self.other & ~sb.grow(mine, 1)                      # one pixel is blur; along a flat slope it would count many times
            # from above the edges run at a slant, one pixel of error becomes many sideways: there "foreign" finds what stands out
            for turn in () if layers < self.FLAT else (0, 1, 3) if self.width == self.WIDTH else (0,):
                self._profile(name, turn, mine, union, free, over)
            strip = sb.shrink(m, 2) & ~lower[name][0][self.box] & ~sb.grow(front, 2) & free
            front_before = front
            front = front | m
            # only the wall below the top: a pixel of the top looks different as soon as the wall has reached it
            wall = lower[name][0][self.box] & ~front_before
            self.wall[wall & free & (self.step > self.APART)] += 1
            open_px = (self.wall >= 3) & (self.bare >= self.need) & wall
            # a white wall in front of a white line of the plate tells nothing, and a beige part hardly anywhere anything
            shown = self.tone.get(name, (0,))[0]
            open_px &= self._stands_out(self.tone[name][1]) > 1.2 * self.APART if shown >= 3 and shown >= self.OFTEN * self.asked[name] else False
            around = np.array(sb.Image.fromarray(open_px.astype(np.uint8) * 90).filter(sb.ImageFilter.BoxBlur(1)))
            self.torn[name] = int((open_px & (around >= 60)).sum())        # single pixels and thin edges do not count
            self.slight[name] = self.slight.get(name, 0) + (self.raised.get((name, 0), 0) >= self.SLIGHT)
            up = self.torn[name] >= self.TORN or self.raised.get((name, 0), 0) >= self.width
            up |= self.width == self.WIDTH and self.slight[name] >= self.SLIGHT_LOOKS       # only in the flat view
            (self.lifted.add if up else self.lifted.discard)(name)
            beside_it = max(self.raised.get((name, 1), 0), self.raised.get((name, 3), 0)) >= self.SIDEWAYS
            (self.shifted.add if beside_it else self.shifted.discard)(name)
            n = int(strip.sum())
            if n < 25:
                continue
            bare, shows = float((self.step[strip] < self.SAME).mean()), float((self.step[strip] > self.APART).mean())
            # would the part stand out here? White in front of the plate does, white in front of the grey wall does not,
            # and at the far edge of the plate, where wall and plate meet, hardly any colour does
            here = np.stack([c[strip] for c in self.now], 1) / self.light
            looks, colour = self.tone.get(name, (0, here.mean(0)))
            self.asked[name] = self.asked.get(name, 0) + 1
            clear = looks >= 3 and float((self._stands_out(colour)[strip] > self.APART).mean()) >= self.CLEAR
            if shows >= self.CLEAR:
                self.tone[name] = looks + 1, 0.8 * colour + 0.2 * here.mean(0)
            self.short[name] = self.short.get(name, 0) + 1 if clear and bare >= self.BARE else 0
            if self.short[name] >= self.LOOKS:
                self.stopped.add(name)
            elif not self.short[name]:
                self.stopped.discard(name)
        return self.stopped

    def accept(self) -> set[str]:
        out = super().accept() | self.stopped | self.lifted | self.shifted
        self.stopped, self.lifted, self.shifted = set(), set(), set()
        self.short.clear()
        self.edge.clear()
        self.raised.clear()
        self.slight.clear()
        self.wall[:] = 0
        return out


def alike_hue(a, b, degrees=15.0) -> bool:
    """Two colours of the same hue, neither of them grey."""
    (ha, sa, _), (hb, sb_, _) = colorsys.rgb_to_hsv(*(np.asarray(a, float) / 255.0)), colorsys.rgb_to_hsv(*(np.asarray(b, float) / 255.0))
    return min(sa, sb_) > 0.3 and abs((ha - hb + 0.5) % 1.0 - 0.5) * 360.0 < degrees


class NozzleMonitor:
    """Watches the tip of the nozzle: a clot covers the metal in another colour, or (brown on brass) is wider than the metal."""

    STEP = 1 / 3                                          # mm between two samples
    WIDE, LOW, HIGH = 6.0, 0.4, 7.0                       # mm to both sides, and above the tip
    LEARN = 6                                             # pictures per tool that show the clean nozzle
    APART, COVERED, LOOKS = 25.0, 0.45, 5                 # brightness steps, share of the metal, pictures in a row
    WIDER = 0.4                                           # share of the samples beside the metal that have its colour
    ENOUGH = 150                                          # lowest samples of the metal that count; higher ones only thin out a clot
    ALWAYS, LEAST = 0.99, 12                              # share of the learning pictures in which a sample is not the background; samples needed

    def __init__(self, cam: sb.Camera):
        self.cam = cam
        x = np.arange(-self.WIDE, self.WIDE + 1e-6, self.STEP)
        z = np.arange(self.HIGH, self.LOW - 1e-6, -self.STEP)
        self.x, self.z = np.meshgrid(x, z)
        self.cone = np.abs(self.x) <= 0.3 + 0.55 * self.z                # where metal can be; which samples are metal is learned
        self.metal: dict[int, np.ndarray] = {}
        self.next_to = (np.abs(self.x) > 1.3 + 0.55 * self.z) & (np.abs(self.x) < 3.2)
        self.first: dict[int, list] = {}
        self.clean: dict[int, np.ndarray] = {}
        self.there: dict[int, list] = {}                 # per tool: where the learning pictures differ from the empty one
        self.row: dict[int, int] = {}                     # per tool: pictures in a row that show a clot
        self.score = None
        self.empty: np.ndarray | None = None              # picture before the print: what stands behind the nozzle

    def look(self, rgb: np.ndarray, tcp) -> np.ndarray | None:
        """The surroundings of the tip in fixed scale (rows from above, columns from left), None outside of the picture."""
        side, tip = self.cam.R[0], np.asarray(tcp, float)
        p = tip + self.x[..., None] * side + self.z[..., None] * np.array([0.0, 0.0, 1.0])
        q, depth = self.cam.project(p)
        if depth.min() < 40 or not np.isfinite(q).all() or q.min() < 1 or q[:, 0].max() > self.cam.w - 2 or q[:, 1].max() > self.cam.h - 2:
            return None
        u, v = q[:, 0] - 0.5, q[:, 1] - 0.5
        i, j = v.astype(int), u.astype(int)
        a, b = (v - i)[:, None], (u - j)[:, None]
        out = (rgb[i, j] * (1 - a) + rgb[i + 1, j] * a) * (1 - b) + (rgb[i, j + 1] * (1 - a) + rgb[i + 1, j + 1] * a) * b
        return out.reshape(*self.x.shape, 3)

    def forget(self):
        """Learn the nozzle again: the user has looked at it, or changed it."""
        self.first.clear()
        self.there.clear()
        self.metal.clear()
        self.clean.clear()
        self.row.clear()

    @property
    def clot(self) -> bool:
        return any(n >= self.LOOKS for n in self.row.values())

    def over_print(self, tcp, rgb: np.ndarray, printed, metal: np.ndarray, reach=2) -> np.ndarray:
        """Samples beside the nozzle where the camera sees a brass coloured part, or does `reach` pixels away (it blurs that
        far). Such a part behind or before the tip passed as a clot wider than the nozzle (good print 54024). Parts of any
        other colour stay in: a clot on the brass is wider than the metal there too. printed: a mask for every part."""
        out = np.zeros(self.x.shape, bool)
        brass = [m for m in printed if m.any() and alike_hue(np.median(rgb[m][::7], axis=0), metal)]
        if not brass:
            return out
        brass = np.logical_or.reduce(brass)
        p = np.asarray(tcp, float) + self.x[..., None] * self.cam.R[0] + self.z[..., None] * np.array([0.0, 0.0, 1.0])
        q = np.nan_to_num(self.cam.project(p[self.next_to])[0]).astype(int)
        hit = np.zeros(len(q), bool)
        for dy in range(-reach, reach + 1):
            for dx in range(-reach, reach + 1):
                hit |= brass[np.clip(q[:, 1] + dy, 0, self.cam.h - 1), np.clip(q[:, 0] + dx, 0, self.cam.w - 1)]
        out[self.next_to] = hit
        return out

    def hidden_by(self, tcp, segments: np.ndarray) -> np.ndarray:
        """Samples of the cone that lie behind printed lines standing nearer to the camera (above the camera's own height
        the parts in front cover the tip). segments: (x0, y0, x1, y1, z) of the uppermost finished layers."""
        out = np.zeros(self.x.shape, bool)
        tip = np.asarray(tcp, float)
        if not len(segments) or tip[2] < self.cam.pos[2]:
            return out
        side, ahead = self.cam.R[0], self.cam.R[2]
        depth = (tip - self.cam.pos) @ ahead
        n = 9                                             # points along every line
        t = np.linspace(0, 1, n)[:, None, None]
        pts = np.concatenate([segments[None, :, 0:2] * (1 - t) + segments[None, :, 2:4] * t, np.repeat(segments[None, :, 4:5], n, 0)], 2).reshape(-1, 3)
        d = (pts - self.cam.pos) @ ahead
        pts, d = pts[(d > 20) & (d < depth - 2.0)], d[(d > 20) & (d < depth - 2.0)]
        if not len(pts):
            return out
        at = self.cam.pos + (pts - self.cam.pos) * (depth / d)[:, None]          # seen from the camera, moved into the plane of the nozzle
        x, z = (at - tip) @ side, at[:, 2] - tip[2]
        wide = 1.5                                        # mm around every point: closes the gaps between them
        for i, x_col in enumerate(self.x[0]):
            near = np.abs(x - x_col) < wide
            if near.any():
                out[:, i] = self.z[:, i] <= z[near].max() + 0.3
        return out

    def add(self, rgb: np.ndarray, tcp, tool: int, light: float = 1.0, segments: np.ndarray = np.zeros((0, 5)),
            printed=()) -> bool:
        """One picture taken while the head prints. light: brightness against the first picture. -> is there a clot at the nozzle?"""
        self.score = None
        c = self.look(rgb, tcp)
        if c is None:
            return self.clot
        covered = self.hidden_by(tcp, segments)
        back = None if self.empty is None else self.look(self.empty, tcp)
        c = c / max(light, 0.05)
        cone = self.metal.get(tool, self.cone)
        seen, beside = cone & ~covered, self.next_to & ~covered
        if seen.sum() < 0.5 * cone.sum():
            return self.clot
        first = self.first.setdefault(tool, [])
        if len(first) < self.LEARN:
            c[self.cone & ~seen] = np.nan
            first.append(c)
            there = self.there.setdefault(tool, [])
            there.append(np.ones(self.x.shape, bool) if back is None else np.abs(c - back).max(2) > self.APART)
            if len(first) == self.LEARN:
                q = np.array(first)
                q[:, np.isnan(q).all(0)] = 0.0             # never seen: outside of the metal
                self.clean[tool] = np.nanmedian(q, axis=0)
                # the tip is slender: what shows the background in any picture is not metal and would change with the print behind it
                metal = self.cone & (np.mean(there, axis=0) >= self.ALWAYS)
                metal = metal if metal.sum() >= self.LEAST else self.cone
                if metal.sum() > self.ENOUGH:              # the rows are stored from above: keep the lowest
                    metal = metal & (self.z <= np.sort(self.z[metal])[self.ENOUGH - 1] + 1e-6)
                self.metal[tool] = metal
            return self.clot
        wide = 0.0
        raw = c * max(light, 0.05)
        beside = beside & ~self.over_print(tcp, rgb, printed, np.median(raw[seen], axis=0))
        if beside.sum() >= 0.5 * self.next_to.sum():
            alike = np.abs(raw[beside] - np.median(raw[seen], axis=0)).max(1) < self.APART
            if back is not None:                          # a dark cupboard far behind the nozzle is no clot
                alike &= np.abs(c[beside] - back[beside]).max(1) > self.APART
            wide = float(alike.mean())
        away = np.abs(c - self.clean[tool]).max(2)[seen]
        self.score = float((away > self.APART).mean())
        self.row[tool] = self.row.get(tool, 0) + 1 if self.score >= self.COVERED or wide >= self.WIDER else 0
        return self.clot


class Side:
    """One camera with the checks of this file, over one print."""

    def __init__(self, cid: str, cam: sb.Camera, hull, hexapod, nozzle=False):
        self.cid, self.cam, self.hull, self.hexa, self.with_nozzle = cid, cam, hull, hexapod, nozzle
        self.reset({}, sb.Part("DRUCK"))

    def reset(self, parts: dict[str, sb.Part], loose: sb.Part):
        self.parts, self.loose = parts, loose
        self.seen, self.scene, self.layer, self.why = -1, None, None, "kein Kamerabild"
        self.judged, self.told = 0, False                                 # last print layer with a usable picture
        self.nozzle = NozzleMonitor(self.cam) if self.with_nozzle else None
        lines = [s for p in [*parts.values(), loose] for s in p.segments]
        self.lines = np.array(lines, float).reshape(-1, 6)
        self.z = {}                                                       # height of every layer
        for s in lines:
            self.z[s[5]] = max(self.z.get(s[5], 0.0), s[4])

    def accept(self) -> set[str]:
        """The user went on after a pause: what is there now is known."""
        if self.nozzle:
            self.nozzle.forget()
        return self.scene.accept() if self.scene else set()

    def picture(self, rgb: np.ndarray, tcp, layer: int, tool: int, printing: bool, skip: set[str]) -> list[str]:
        """-> findings as text."""
        k = self.hexa.ik(tcp)
        hidden = sb.head_mask(self.cam, self.hull, tcp, arms=list(zip(k.Bw, k.top)))
        if self.scene is None:
            if layer > 1:
                self.why = "kein Bild der leeren Platte"
            else:
                self.scene = SideMonitor(self.cam, rgb, hidden, max(self.z.values(), default=0.0))
                if self.nozzle:
                    self.nozzle.empty = rgb
            return []
        if not printing or layer < 1:
            return []
        done = max(layer - 1, 1)                                          # the layer being printed is not complete yet
        if done != self.layer:
            self.layer = done
            self.soll = sb.expected(self.cam, self.parts, done)
            self.lower = sb.expected(self.cam, without_top(self.cam, self.parts, done, SideMonitor.HEIGHT), done)
            self.beside = sb.part_mask(self.cam, self.loose, done)
            self.upper = self.lines[(self.lines[:, 5] <= done) & (self.lines[:, 5] > done - 2)][:, :5]
            self.printed = [self.beside, *(m for m, _ in self.soll.values())]
        scene = self.scene
        _, px = scene.add(rgb, self.soll, hidden, self.beside, begun=False)
        scene.heights(self.soll, self.lower, hidden, self.beside, layer - 1)
        self.why = scene.why
        if scene.usable or scene.full:
            self.judged = layer
        found = ["Filament, wo keins sein soll"] if px else []
        found += [f"Teil {n}: wächst nicht weiter, es kommt kein Material" for n in sorted(scene.stopped - skip)]
        found += [f"Teil {n}: ragt über seine Höhe hinaus (Ecke hoch oder Material obenauf)" for n in sorted(scene.lifted - skip)]
        found += [f"Teil {n}: steht seitlich über, Schichten versetzt" for n in sorted(scene.shifted - skip)]
        if self.nozzle and tool >= 0 and abs(tcp[2] - self.z.get(layer, -9.0)) < 0.5:
            if self.nozzle.add(rgb, tcp, tool, scene.light if scene.usable else 1.0, self.upper, self.printed):
                found.append("Düse sieht anders aus als sonst: Klumpen, oder sie steht nicht, wo sie soll")
        return found
