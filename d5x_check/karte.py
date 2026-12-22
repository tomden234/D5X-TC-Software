# SPDX-License-Identifier: AGPL-3.0-or-later
"""Height map of what is already printed; the head is checked against it whenever it works below the top of the part.

Printing layer by layer never goes below the highest point, so this costs nothing for most files. It matters when
objects are printed one after the other, or when a height in the file is wrong."""
from __future__ import annotations

import numpy as np
from scipy.spatial import ConvexHull, Delaunay

from . import grenzen as g

ZELLE = 2.0             # mm, height map
GROB = 4.0              # mm, head hull against the map
RAND = 224.0            # half width of the map


class Karte:
    def __init__(self, maschine):
        self.m = maschine
        n = int(2 * RAND / ZELLE)
        self.h = np.zeros((n, n), np.float32)
        self.oben = 0.0
        self.lokal = 0.0                                   # highest point printed since then
        self.stand = None                                  # (map, head map) at the moment the head went down
        self.gemeldet = set()
        # lower side of the head hull: height above the nozzle tip for every offset
        p = maschine.huelle
        c = ConvexHull(p)
        eq = c.equations[c.equations[:, 2] < -1e-9]
        k = np.arange(np.floor(p[:, 0].min() / GROB), np.ceil(p[:, 0].max() / GROB) + 1) * GROB
        l = np.arange(np.floor(p[:, 1].min() / GROB), np.ceil(p[:, 1].max() / GROB) + 1) * GROB
        xy = np.array([(a, b) for a in k for b in l])
        xy = xy[Delaunay(p[c.vertices][:, :2]).find_simplex(xy) >= 0]
        z = (-(xy @ eq[:, :2].T + eq[:, 3]) / eq[:, 2]).max(axis=1)
        self.unten = np.column_stack((np.round(xy / GROB).astype(int), z))

    @staticmethod
    def _proben(a, b, weite):
        """Points along the moves a -> b, at most `weite` apart; the start is left out."""
        n = np.maximum(1, np.ceil(np.hypot(b[:, 0] - a[:, 0], b[:, 1] - a[:, 1]) / weite)).astype(int)
        i = np.repeat(np.arange(len(n)), n)
        k = np.arange(len(i)) - np.repeat(np.cumsum(n) - n, n) + 1
        s = (k / n[i])[:, None]
        return a[i] + (b[i] - a[i]) * s, i

    @staticmethod
    def _zelle(p, weite):
        n = int(2 * RAND / weite)
        return tuple(np.clip(((p[:, :2].T + RAND) / weite).astype(int), 0, n - 1))

    def _lege(self, vor, ort, druck):
        if druck.any():
            p, _ = self._proben(vor[druck], ort[druck], ZELLE)
            i, j = self._zelle(p, ZELLE)
            np.maximum.at(self.h, (i, j), p[:, 2].astype(np.float32))

    def fahre(self, vor, ort, bewegt, druck):
        """[(row, kind, text)] of the first collisions."""
        z = ort[:, 2]
        top = np.maximum.accumulate(np.concatenate(([self.oben], np.where(druck, z, 0.0))))
        tief = bewegt & (z < top[:-1] - g.SCHICHT_SPRUNG)
        # rows without a move belong to the run before them
        gilt = np.where(bewegt, np.arange(len(z)), -1)
        gilt = np.maximum.accumulate(gilt)
        tief = np.where(gilt >= 0, tief[np.maximum(gilt, 0)], self.stand is not None)
        kante = np.concatenate(([0], np.flatnonzero(np.diff(tief)) + 1, [len(z)]))
        out = []
        for i, j in zip(kante[:-1], kante[1:]):
            if not tief[i]:
                self.stand = None
                self._lege(vor[i:j], ort[i:j], druck[i:j])
                continue
            while i < j:                                   # the map stands still until the head goes down once more
                if self.stand is None:
                    self.stand, self.lokal = (self.h.copy(), None), 0.0
                t = np.maximum.accumulate(np.concatenate(([self.lokal], np.where(druck[i:j], z[i:j], 0.0))))
                ab = np.flatnonzero(bewegt[i:j] & (np.maximum(z[i:j], 0) < t[:-1] - g.SCHICHT_SPRUNG))
                k = i + int(ab[0]) if len(ab) else j
                if k > i:
                    out += [(i + n, art, x) for n, art, x in self._teste(vor[i:k], ort[i:k], bewegt[i:k])]
                    self._lege(vor[i:k], ort[i:k], druck[i:k])
                self.lokal = float(t[k - i])
                if k < j:
                    self.stand = None
                i = k
        self.oben = float(top[-1])
        return out

    @staticmethod
    def _grob(h):
        n, k = int(2 * RAND / GROB), int(GROB / ZELLE)
        return h.reshape(n, k, n, k).max(axis=(1, 3))

    def _kopfkarte(self, h):
        grob = self._grob(h)
        n = len(grob)
        aus = np.full((n, n), -np.inf, np.float32)
        for dx, dy, b in self.unten:                       # head over (x, y) touches what stands at (x + dx, y + dy)
            dx, dy = int(dx), int(dy)
            zi, qi = slice(max(0, -dx), min(n, n - dx)), slice(max(0, dx), min(n, n + dx))
            zj, qj = slice(max(0, -dy), min(n, n - dy)), slice(max(0, dy), min(n, n + dy))
            t = grob[qi, qj]
            np.maximum(aus[zi, zj], np.where(t > 0, t - b, -np.inf), out=aus[zi, zj])
        return aus

    def _teste(self, vor, ort, bewegt):
        if "duese" in self.gemeldet or not bewegt.any():
            return []
        h, kopf = self.stand
        if kopf is None:
            kopf = self._kopfkarte(h)
            self.stand = (h, kopf)
        nr = np.flatnonzero(bewegt)
        p, i = self._proben(vor[nr], ort[nr], ZELLE)
        out = []
        hier = h[self._zelle(p, ZELLE)]
        for art, grenze, text in (("duese", hier - 0.05, "die Düse fährt durch schon Gedrucktes"),
                                  ("kopf", kopf[self._zelle(p, GROB)], "der Kopf stößt an schon Gedrucktes")):
            k = np.flatnonzero(p[:, 2] < grenze)
            if art in self.gemeldet or not len(k):
                continue
            self.gemeldet.add(art)
            q, r = p[k[0]], nr[i[k[0]]]
            mehr = f", dort steht das Teil schon {hier[k[0]]:.1f} mm hoch" if art == "duese" else ""
            out.append((r, art, f"{text} bei X{q[0]:.1f} Y{q[1]:.1f} Z{q[2]:.2f}{mehr}"))
        if not out and h.max() > 150:
            out += self._arme(p, nr[i], h)
        return out

    def _arme(self, p, reihe, h):
        """The six arms (tube D 10) against tall finished parts."""
        if "arm" in self.gemeldet:
            return []
        o = np.argsort(p[:, 2], kind="stable")
        i, j = self._zelle(p[o], 8.0)
        _, e = np.unique(i * 1000 + j, return_index=True)  # lowest position in every 8 mm cell
        o = o[np.sort(e)]
        q, m = p[o], self.m.m
        s, h = np.linspace(0, 1, 140)[None, :, None], self._grob(h)
        for a in range(6):
            fuss = q + m.B[a] + (0, 0, m.h)
            d = np.hypot(*(m.P[a, :2] - fuss[:, :2]).T)
            kopf = np.column_stack((np.broadcast_to(m.P[a, :2], (len(q), 2)), fuss[:, 2] + np.sqrt(np.maximum(m.L ** 2 - d ** 2, 0))))
            arm = fuss[:, None] + (kopf - fuss)[:, None] * s
            innen = np.abs(arm[..., :2]).max(axis=2) < RAND
            t = np.zeros(arm.shape[:2])
            t[innen] = h[self._zelle(arm[innen], GROB)]
            treffer = np.flatnonzero((arm[..., 2] - 7 < t).any(axis=1))
            if len(treffer):
                self.gemeldet.add("arm")
                k = treffer[np.argmin(reihe[o[treffer]])]
                return [(int(reihe[o[k]]), "arm", f"ein Arm stößt an ein fertiges Teil bei X{q[k, 0]:.1f} Y{q[k, 1]:.1f} Z{q[k, 2]:.2f}")]
        return []
