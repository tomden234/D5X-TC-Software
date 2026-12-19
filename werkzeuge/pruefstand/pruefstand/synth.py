"""Synthetische Testteile mit exakter Wahrheit je Dreieck.

Baut CAD-ähnliche Teile per CSG (manifold3d) und merkt sich für jedes Dreieck,
aus welchem Bauteil es stammt. Daraus ergibt sich die Wahrheit:
  Grundkörper: ebene Dreiecke -> FLAECHE, verrundete -> RUNDUNG/KRUEMMUNG
  Bohrungs-Werkzeug -> LOCH, Schrift-Werkzeug -> SCHRIFT, Logo-Werkzeug -> LOGO
Nur zum Erzeugen nötig (pip install manifold3d). Die fertigen Teile (STL + Wahrheit)
liegen im Ordner modelle/synthetisch und brauchen danach nur numpy.
"""
from __future__ import annotations

import json
import math
import os
import sys

import numpy as np

from . import netz
from .erkennung import FLAECHE, RUNDUNG, LOCH, SCHRIFT, LOGO, KRUEMMUNG

R_RUNDUNG_WAHRHEIT = 8.0  # Verrundungen bis zu diesem Radius gelten als RUNDUNG

SCHRIFTART = {
    "A": [[(0, 0), (2, 6), (4, 0)], [(1, 2.5), (3, 2.5)]],
    "B": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(3, 3), (4, 2), (4, 1), (3, 0), (0, 0)]],
    "C": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1)]],
    "D": [[(0, 0), (0, 6), (2.5, 6), (4, 4.5), (4, 1.5), (2.5, 0), (0, 0)]],
    "E": [[(4, 6), (0, 6), (0, 0), (4, 0)], [(0, 3), (3, 3)]],
    "F": [[(4, 6), (0, 6), (0, 0)], [(0, 3), (3, 3)]],
    "G": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 1), (1, 0), (3, 0), (4, 1), (4, 3), (2.5, 3)]],
    "H": [[(0, 0), (0, 6)], [(4, 0), (4, 6)], [(0, 3), (4, 3)]],
    "I": [[(2, 0), (2, 6)], [(1, 0), (3, 0)], [(1, 6), (3, 6)]],
    "K": [[(0, 0), (0, 6)], [(4, 6), (0, 2.5)], [(1.3, 3.6), (4, 0)]],
    "L": [[(0, 6), (0, 0), (4, 0)]],
    "M": [[(0, 0), (0, 6), (2, 3), (4, 6), (4, 0)]],
    "N": [[(0, 0), (0, 6), (4, 0), (4, 6)]],
    "O": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)]],
    "P": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)]],
    "R": [[(0, 0), (0, 6), (3, 6), (4, 5), (4, 4), (3, 3), (0, 3)], [(2, 3), (4, 0)]],
    "S": [[(4, 5), (3, 6), (1, 6), (0, 5), (0, 4), (1, 3), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)]],
    "T": [[(0, 6), (4, 6)], [(2, 6), (2, 0)]],
    "U": [[(0, 6), (0, 1), (1, 0), (3, 0), (4, 1), (4, 6)]],
    "V": [[(0, 6), (2, 0), (4, 6)]],
    "W": [[(0, 6), (1, 0), (2, 4), (3, 0), (4, 6)]],
    "X": [[(0, 0), (4, 6)], [(0, 6), (4, 0)]],
    "Y": [[(0, 6), (2, 3), (4, 6)], [(2, 3), (2, 0)]],
    "Z": [[(0, 6), (4, 6), (0, 0), (4, 0)]],
    "0": [[(1, 0), (0, 1), (0, 5), (1, 6), (3, 6), (4, 5), (4, 1), (3, 0), (1, 0)], [(0.6, 1), (3.4, 5)]],
    "1": [[(1, 5), (2, 6), (2, 0)], [(1, 0), (3, 0)]],
    "2": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (0, 0), (4, 0)]],
    "3": [[(0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (4, 2), (4, 1), (3, 0), (1, 0), (0, 1)], [(1.5, 3), (3, 3)]],
    "4": [[(3, 0), (3, 6), (0, 2), (4, 2)]],
    "5": [[(4, 6), (0, 6), (0, 3.5), (3, 3.5), (4, 2.5), (4, 1), (3, 0), (0, 0)]],
    "7": [[(0, 6), (4, 6), (1.5, 0)]],
    "8": [[(1, 3), (0, 4), (0, 5), (1, 6), (3, 6), (4, 5), (4, 4), (3, 3), (1, 3), (0, 2), (0, 1), (1, 0), (3, 0), (4, 1), (4, 2), (3, 3)]],
}
WOERTER = ["D5X", "TC", "HENDRIK", "TOM", "DELTA", "TECHNIKER", "NBG", "2026", "RDF", "PLA", "PETG",
           "TEST", "BOX", "LID", "TOP", "MAX", "M3", "M4", "V14", "OK", "ABS", "NOZZLE", "HELLO", "KEEP",
           "ZERO", "FLOW", "TPU", "SPOOL", "FAN", "DUCT", "BASE", "GEAR", "MOTOR", "X1", "Z5"]


def _m3d():
    import manifold3d as m3
    return m3


def _poly(m3, pts):
    """Polygon gegen den Uhrzeigersinn (sonst leer)."""
    x = np.array([p[0] for p in pts]); y = np.array([p[1] for p in pts])
    if 0.5 * np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y) < 0:
        pts = pts[::-1]
    return m3.CrossSection([list(pts)])


def _kapsel(m3, p, q, r, seg):
    c1 = m3.CrossSection.circle(r, seg).translate(p)
    c2 = m3.CrossSection.circle(r, seg).translate(q)
    return m3.CrossSection.batch_hull([c1, c2])


def text_querschnitt(m3, wort, hoehe, strich, seg=12, block=False):
    s = hoehe / 6.0
    teile = []
    for i, ch in enumerate(wort):
        for linie in SCHRIFTART.get(ch, []):
            for p, q in zip(linie[:-1], linie[1:]):
                pp = (p[0] * s + i * 5.6 * s, p[1] * s)
                qq = (q[0] * s + i * 5.6 * s, q[1] * s)
                if block:
                    # eckige Striche (Schrift wie aus CAD mit Blockschrift)
                    d = np.subtract(qq, pp)
                    l = float(np.hypot(*d)) or 1e-6
                    nrm = (-d[1] / l * strich / 2, d[0] / l * strich / 2)
                    ex = (d[0] / l * strich / 2, d[1] / l * strich / 2)
                    pts = [(pp[0] - ex[0] + nrm[0], pp[1] - ex[1] + nrm[1]),
                           (qq[0] + ex[0] + nrm[0], qq[1] + ex[1] + nrm[1]),
                           (qq[0] + ex[0] - nrm[0], qq[1] + ex[1] - nrm[1]),
                           (pp[0] - ex[0] - nrm[0], pp[1] - ex[1] - nrm[1])]
                    teile.append(_poly(m3, pts))
                else:
                    teile.append(_kapsel(m3, pp, qq, strich / 2, seg))
    cs = m3.CrossSection.batch_boolean(teile, m3.OpType.Add)
    breite = (len(wort) * 5.6 - 1.6) * s
    return cs.translate((-breite / 2, -hoehe / 2)), breite


def logo_querschnitt(m3, art, groesse, rng):
    r = groesse / 2
    if art == "stern":
        k = int(rng.integers(5, 9))
        ri = r * rng.uniform(0.35, 0.55)
        pts = [((r if i % 2 == 0 else ri) * math.cos(math.pi * i / k + math.pi / 2),
                (r if i % 2 == 0 else ri) * math.sin(math.pi * i / k + math.pi / 2)) for i in range(2 * k)]
        return _poly(m3, pts)
    if art == "zahnrad":
        k = int(rng.integers(8, 16))
        pts = []
        for i in range(k):
            for t, rr in ((0.0, r * 0.78), (0.15, r), (0.45, r), (0.6, r * 0.78)):
                w = 2 * math.pi * (i + t) / k
                pts.append((rr * math.cos(w), rr * math.sin(w)))
        cs = _poly(m3, pts)
        return cs - m3.CrossSection.circle(r * 0.3, 32)
    if art == "blitz":
        pts = [(0.15, 1), (-0.45, -0.05), (-0.02, -0.05), (-0.2, -1), (0.45, 0.15), (0.02, 0.15), (0.3, 1)]
        return _poly(m3, [(x * r, y * r) for x, y in pts])
    if art == "ring":
        cs = m3.CrossSection.circle(r, 48) - m3.CrossSection.circle(r * 0.6, 48)
        for i in range(int(rng.integers(3, 6))):
            w = 2 * math.pi * i / 5
            sl = m3.CrossSection.square((r * 0.3, r * 0.15), True).rotate(math.degrees(w)).translate(
                (1.0 * r * math.cos(w), 1.0 * r * math.sin(w)))
            cs = cs - sl
        return cs + m3.CrossSection.circle(r * 0.25, 24)
    if art == "flocke":
        teile = []
        for i in range(6):
            w = math.pi * i / 3
            p = (0, 0)
            q = (r * math.cos(w), r * math.sin(w))
            teile.append(_kapsel(m3, p, q, r * 0.08, 10))
            m = (0.6 * q[0], 0.6 * q[1])
            for s in (-1, 1):
                q2 = (m[0] + 0.3 * r * math.cos(w + s * 0.7), m[1] + 0.3 * r * math.sin(w + s * 0.7))
                teile.append(_kapsel(m3, m, q2, r * 0.07, 10))
        return m3.CrossSection.batch_boolean(teile, m3.OpType.Add)
    if art == "baum":
        pts = [(0, 1), (0.5, 0.35), (0.25, 0.35), (0.65, -0.3), (0.12, -0.3), (0.12, -1), (-0.12, -1),
               (-0.12, -0.3), (-0.65, -0.3), (-0.25, 0.35), (-0.5, 0.35)]
        return _poly(m3, [(x * r, y * r) for x, y in pts])
    raise ValueError(art)


LOGO_ARTEN = ["stern", "zahnrad", "blitz", "ring", "flocke", "baum"]


def erzeuge(seed: int):
    """Erzeugt ein Teil. Gibt V, F, wahrheit (je Dreieck), meta zurück."""
    m3 = _m3d()
    rng = np.random.default_rng(seed)
    klassen = {}  # original_id -> Regel

    def markiere(man, regel):
        man = man.as_original()
        klassen[man.original_id()] = regel
        return man

    typ = rng.choice(["platte", "platte_rund", "scheibe", "winkel", "noppen", "gehaeuse", "rippen", "zylinder"],
                     p=[0.17, 0.19, 0.12, 0.12, 0.07, 0.12, 0.07, 0.14])
    seg = int(rng.choice([16, 24, 32, 48, 64, 96]))
    meta = {"seed": seed, "typ": str(typ), "loecher": 0, "schrift": False, "logo": False, "rundungen": False}
    bx, by = rng.uniform(40, 130), rng.uniform(30, 90)
    t = rng.uniform(3, 12)
    oben = t  # Höhe der Oberseite
    feld = (bx * 0.8, by * 0.5)  # freie Fläche oben für Schrift/Logo

    if typ == "platte":
        rv = rng.uniform(0.5, 8)
        cs = m3.CrossSection.square((bx - 2 * rv, by - 2 * rv), True).offset(rv, m3.JoinType.Round, 2.0, seg)
        koerper = markiere(m3.Manifold.extrude(cs, t), "achsen")
        meta["rundungen"] = rv <= R_RUNDUNG_WAHRHEIT
    elif typ == "platte_rund":
        r = rng.uniform(0.6, min(5, t / 2.2))
        kugeln = [m3.Manifold.sphere(r, seg).translate((sx * (bx / 2 - r), sy * (by / 2 - r), z))
                  for sx in (-1, 1) for sy in (-1, 1) for z in (r, t - r)]
        koerper = markiere(m3.Manifold.batch_hull(kugeln), "achsen")
        feld = ((bx - 2 * r) * 0.8, (by - 2 * r) * 0.5)
        meta["rundungen"] = True
    elif typ == "scheibe":
        rr = rng.uniform(18, 45)
        bx = by = 2 * rr
        koerper = markiere(m3.Manifold.cylinder(t, rr, rr, max(seg, 48)), "achsen_kruemmung")
        feld = (rr * 1.2, rr * 0.6)
    elif typ == "winkel":
        b2 = rng.uniform(15, 40)
        h2 = rng.uniform(15, 50)
        a1 = m3.Manifold.cube((bx, by, t), True).translate((0, 0, t / 2))
        a2 = m3.Manifold.cube((t, by, h2), True).translate((-bx / 2 + t / 2, 0, h2 / 2))
        koerper = markiere(a1 + a2, "achsen")
        rk = rng.uniform(1, 6)
        if rng.random() < 0.8:
            klotz = m3.Manifold.cube((rk, by, rk)).translate((-bx / 2 + t, -by / 2, t))
            zyl = markiere(m3.Manifold.cylinder(by + 2, rk, rk, seg).rotate((90, 0, 0)).translate(
                (-bx / 2 + t + rk, by / 2 + 1, t + rk)), "fix:%d" % RUNDUNG)
            koerper = koerper + markiere(klotz, "achsen") - zyl
            meta["rundungen"] = True
        feld = ((bx - t) * 0.6, by * 0.5)
    elif typ == "noppen":
        koerper = markiere(m3.Manifold.cube((bx, by, t), True).translate((0, 0, t / 2)), "achsen")
        rn = rng.uniform(1.5, 3)
        ab = rn * rng.uniform(2.6, 4)
        hn = rng.uniform(1, 2.5)
        nx, ny = int((bx - ab) // ab), int((by - ab) // ab)
        noppen = [m3.Manifold.cylinder(hn + 0.05, rn, rn, seg).translate(
            (-bx / 2 + ab * (i + 1), -by / 2 + ab * (j + 1), t - 0.05)) for i in range(nx) for j in range(ny)]
        if noppen:
            koerper = koerper + markiere(m3.Manifold.batch_boolean(noppen, m3.OpType.Add), "achsen_kruemmung")
        feld = None
    elif typ == "gehaeuse":
        h = rng.uniform(15, 40)
        koerper = markiere(m3.Manifold.cube((bx, by, h), True).translate((0, 0, h / 2)), "achsen")
        w = rng.uniform(1.6, 4)
        r = rng.uniform(0.8, 6)
        ix, iy, iz = bx / 2 - w - r, by / 2 - w - r, h
        kugeln = [m3.Manifold.sphere(r, seg).translate((sx * ix, sy * iy, z))
                  for sx in (-1, 1) for sy in (-1, 1) for z in (w + r, h + r + 5)]
        tasche = markiere(m3.Manifold.batch_hull(kugeln), "achsen")
        koerper = koerper - tasche
        meta["rundungen"] = True
        # Schrift/Logo auf eine Seitenwand: wir drehen später; hier auf Boden außen
        oben = 0.0
        feld = (bx * 0.7, by * 0.5)
    elif typ == "zylinder":
        rz = rng.uniform(10, 35)
        hz = rng.uniform(20, 60)
        zseg = int(rng.choice([48, 64, 96, 128, 180]))
        koerper = markiere(m3.Manifold.cylinder(hz, rz, rz, zseg), "achsen_kruemmung")
        bx = by = 2 * rz
        t = hz
        # Schrift/Logo um den Mantel gewickelt
        wahl = rng.choice(["schrift", "logo", "beides"], p=[0.55, 0.25, 0.2])
        erhaben = rng.random() < 0.55
        rh = rng.uniform(0.4, 1.6)
        def wickel(cs, regel, dx):
            nonlocal koerper
            if erhaben:
                w = m3.Manifold.extrude(cs, rh + 0.4).translate((dx, 0, -0.4))
            else:
                w = m3.Manifold.extrude(cs, rh + 1.0).translate((dx, 0, -rh))
            w = markiere(w.refine_to_length(0.6), regel)
            def f(p, rz=rz, hz=hz):
                p = np.asarray(p)
                th = p[:, 0] / rz
                r = rz + p[:, 2]
                return np.stack([r * np.cos(th), r * np.sin(th), p[:, 1] + hz / 2], 1)
            w = w.warp_batch(f)
            klassen[w.original_id()] = regel
            koerper = koerper + w if erhaben else koerper - w
        umfang = 2 * math.pi * rz
        if wahl in ("schrift", "beides"):
            wort = str(rng.choice(WOERTER))
            hoehe = float(np.clip(min(hz * 0.5, umfang * 0.6 / (len(wort) * 5.6 / 6)), 3.5, 14))
            strich = max(0.5, hoehe * rng.uniform(0.1, 0.18))
            cs, breite = text_querschnitt(m3, wort, hoehe, strich, seg=int(rng.choice([8, 12, 16])),
                                          block=rng.random() < 0.4)
            wickel(cs, "fix:%d" % SCHRIFT, 0.0)
            meta["schrift"] = len(wort) >= 2
            meta["wort"] = wort
        if wahl in ("logo", "beides"):
            gr = float(np.clip(min(hz * 0.6, umfang * 0.25), 6, 30))
            cs = logo_querschnitt(m3, str(rng.choice(LOGO_ARTEN)), gr, rng)
            wickel(cs, "fix:%d" % LOGO, -umfang * 0.3 if wahl == "beides" else umfang * 0.5)
            meta["logo"] = True
        meta["gewoelbt"] = True
        feld = None
    else:  # rippen
        koerper = markiere(m3.Manifold.cube((bx, by, t), True).translate((0, 0, t / 2)), "achsen")
        k = int(rng.integers(2, 6))
        rb, rh = rng.uniform(1.5, 4), rng.uniform(1, 5)
        rippen = [m3.Manifold.cube((bx * 0.9, rb, rh + 0.05), True).translate(
            (0, -by / 2 + by * (i + 1) / (k + 1), t + rh / 2 - 0.02)) for i in range(k)]
        koerper = koerper + markiere(m3.Manifold.batch_boolean(rippen, m3.OpType.Add), "achsen")
        feld = None

    # ---- Bohrungen (Ecken)
    zmax = koerper.bounding_box()[5]
    n_loch = int(rng.choice([0, 1, 2, 4], p=[0.2, 0.2, 0.2, 0.4]))
    if typ == "scheibe":
        n_loch = int(rng.choice([0, 1, 3, 5]))
    if typ == "zylinder":
        n_loch = int(rng.choice([0, 1]))
    werkzeuge = []
    for i in range(n_loch):
        d = rng.uniform(1.6, 9)
        lseg = int(rng.choice([12, 16, 24, 32, 48, 64, 96]))
        if typ in ("scheibe", "zylinder"):
            if i == 0:
                x = y = 0.0
            else:
                w = 2 * math.pi * i / max(n_loch - 1, 1)
                x, y = 0.65 * bx / 2 * math.cos(w), 0.65 * bx / 2 * math.sin(w)
            d = min(d, bx * 0.12)
        else:
            x = (-1 if i % 2 == 0 else 1) * (bx / 2 - max(6, d))
            y = (-1 if i < 2 else 1) * (by / 2 - max(6, d))
            if typ == "winkel" and x < 0:
                x = -bx / 2 + t + max(8, d + 4)
        tief = rng.random() < 0.3 and typ not in ("gehaeuse",)
        z0 = -1 if not tief else t * rng.uniform(0.3, 0.6)
        hoehe = (t if typ not in ("gehaeuse",) else 10) + 2 - (z0 if tief else 0) - (0 if tief else -1)
        if typ == "gehaeuse":
            z0, hoehe = -1, 10
        werkzeug = m3.Manifold.cylinder(hoehe, d / 2, d / 2, lseg).translate((x, y, z0))
        if rng.random() < 0.25 and not tief and typ != "gehaeuse":
            senk = m3.Manifold.cylinder(d * 0.5 + 0.01, d / 2, d, lseg).translate((x, y, t - d * 0.5))
            werkzeug = werkzeug + senk
        werkzeuge.append(werkzeug)
    if werkzeuge:
        koerper = koerper - markiere(m3.Manifold.batch_boolean(werkzeuge, m3.OpType.Add), "fix:%d" % LOCH)
        meta["loecher"] = n_loch

    # ---- Schrift oder Logo
    if feld is not None:
        wahl = rng.choice(["schrift", "logo", "beides", "nichts"], p=[0.38, 0.27, 0.15, 0.2])
        erhaben = rng.random() < 0.55
        rh = rng.uniform(0.4, 2.0)
        fx, fy = feld
        z_ober = oben

        def setze(cs, regel, dx=0.0):
            nonlocal koerper
            if oben == 0.0:  # Gehäuseboden: unten (Normale -z)
                if erhaben:
                    w = m3.Manifold.extrude(cs, rh + 0.05).translate((dx, 0, -rh))
                    koerper = koerper + markiere(w, regel)
                else:
                    w = m3.Manifold.extrude(cs, rh + 1).translate((dx, 0, -1))
                    koerper = koerper - markiere(w, regel)
            else:
                if erhaben:
                    w = m3.Manifold.extrude(cs, rh + 0.05).translate((dx, 0, z_ober - 0.05))
                    koerper = koerper + markiere(w, regel)
                else:
                    w = m3.Manifold.extrude(cs, rh + 1).translate((dx, 0, z_ober - rh))
                    koerper = koerper - markiere(w, regel)

        if wahl in ("schrift", "beides"):
            wort = str(rng.choice(WOERTER))
            breite_ziel = fx * (0.55 if wahl == "beides" else 0.95)
            hoehe = min(fy, breite_ziel / (len(wort) * 5.6 / 6))
            hoehe = float(np.clip(hoehe, 3.5, 16))
            strich = hoehe * rng.uniform(0.1, 0.18)
            if strich < 0.5:
                strich = 0.5
            cs, breite = text_querschnitt(m3, wort, hoehe, strich, seg=int(rng.choice([8, 12, 16])),
                                          block=rng.random() < 0.4)
            dx = -fx * 0.2 if wahl == "beides" else 0.0
            setze(cs, "fix:%d" % SCHRIFT, dx)
            meta["schrift"] = len(wort) >= 2
            meta["wort"] = wort
        if wahl in ("logo", "beides"):
            gr = float(np.clip(min(fy, fx * 0.4) * rng.uniform(0.7, 1.0), 6, 40))
            cs = logo_querschnitt(m3, str(rng.choice(LOGO_ARTEN)), gr, rng)
            dx = fx * 0.32 if wahl == "beides" else 0.0
            setze(cs, "fix:%d" % LOGO, dx)
            meta["logo"] = True

    mesh = koerper.to_mesh()
    V = np.asarray(mesh.vert_properties)[:, :3].astype(np.float64)
    F = np.asarray(mesh.tri_verts).astype(np.int64)
    run_idx = np.asarray(mesh.run_index).astype(np.int64)
    run_id = np.asarray(mesh.run_original_id).astype(np.int64)
    oid = np.zeros(len(F), np.int64)
    for k in range(len(run_id)):
        oid[run_idx[k] // 3: run_idx[k + 1] // 3] = run_id[k]
    tri = V[F]
    nn = np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0])
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-20)
    achse = np.abs(nn).max(1) > math.cos(math.radians(0.3))
    wahr = np.zeros(len(F), np.uint8)
    for i_d, regel in klassen.items():
        sel = oid == i_d
        if regel.startswith("fix:"):
            wahr[sel] = int(regel[4:])
        elif regel == "achsen":
            wahr[sel & achse] = FLAECHE
            wahr[sel & ~achse] = RUNDUNG
        elif regel == "achsen_kruemmung":
            wahr[sel & achse] = FLAECHE
            wahr[sel & ~achse] = KRUEMMUNG
    # Rundungen mit großem Radius (Platten-Ecken > R) sind Krümmung
    if typ == "platte" and not meta["rundungen"]:
        wahr[wahr == RUNDUNG] = KRUEMMUNG

    # zufällige Lage im Raum
    if rng.random() < 0.5:
        q = rng.normal(size=4)
        q /= np.linalg.norm(q)
        w_, x_, y_, z_ = q
        Rm = np.array([[1 - 2 * (y_ * y_ + z_ * z_), 2 * (x_ * y_ - z_ * w_), 2 * (x_ * z_ + y_ * w_)],
                       [2 * (x_ * y_ + z_ * w_), 1 - 2 * (x_ * x_ + z_ * z_), 2 * (y_ * z_ - x_ * w_)],
                       [2 * (x_ * z_ - y_ * w_), 2 * (y_ * z_ + x_ * w_), 1 - 2 * (x_ * x_ + y_ * y_)]])
        V = V @ Rm.T
        meta["gedreht"] = True
    meta["dreiecke"] = int(len(F))
    meta["anteile"] = {str(k): round(float((wahr == k).mean()), 4) for k in range(7)}
    return V, F, wahr, meta


def erzeuge_satz(ordner: str, anzahl: int, start: int = 0):
    os.makedirs(ordner, exist_ok=True)
    for s in range(start, start + anzahl):
        name = f"syn_{s:05d}"
        if os.path.exists(os.path.join(ordner, name + ".stl")):
            continue
        try:
            V, F, wahr, meta = erzeuge(s)
        except Exception as e:  # einzelne Fehlschläge überspringen
            print("Fehler", s, e, file=sys.stderr)
            continue
        netz.speichere_stl(os.path.join(ordner, name + ".stl"), V, F)
        np.savez_compressed(os.path.join(ordner, name + ".wahrheit.npz"), labels=wahr)
        with open(os.path.join(ordner, name + ".json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, ensure_ascii=False)


if __name__ == "__main__":
    erzeuge_satz(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0)
