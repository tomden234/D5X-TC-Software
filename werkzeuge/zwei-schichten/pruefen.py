#!/usr/bin/env python3
"""Unabhängige Prüfung einer umsortierten Datei gegen das Original.

  python pruefen.py original.gcode neu.gcode

Prüft: (1) je Werkzeug und Schicht gleich viel Material und gleiche Bahnlänge,
(2) beim Drucken eines Punkts fehlt daneben nichts aus tieferen Schichten (1,2 mm; bei mehr Abstand in der Höhe
weiter: 3, 5, 8 mm).
Braucht nur numpy.
"""

import math
import re
import sys

import numpy as np

XYEZ = re.compile(r"([XYZE])(-?\d*\.?\d+)")
ZELLE, SCHRITT = 0.2, 0.2
ABSTAENDE = (1.2, 3.0, 5.0, 8.0)  # mm bei 1, 2, 3, 4+ Schichten Unterschied


def lesen(pfad):
    """Extrusionsstrecken in Druckreihenfolge: (n,5) = x0,y0,x1,y1,e und je Strecke (z, Werkzeug). Dazu Wechselzahl."""
    x = y = z = 0.0
    werkzeug, wechsel, strecken, info = None, 0, [], []
    with open(pfad, encoding="utf-8") as f:
        for zeile in f:
            if zeile.startswith("D5X_PRIME_STATION"):
                t = int(re.search(r"TOOL=(\d+)", zeile).group(1))
                wechsel += werkzeug is not None and t != werkzeug
                werkzeug = t
            elif zeile.startswith("PRINT_END"):
                break
            elif zeile.startswith(("G1 ", "G0 ")):
                w = dict(XYEZ.findall(zeile.split(";")[0]))
                nx, ny = float(w.get("X", x)), float(w.get("Y", y))
                z = float(w.get("Z", z))
                e = float(w.get("E", 0.0))
                if e > 0 and (nx, ny) != (x, y):
                    strecken.append((x, y, nx, ny, e))
                    info.append((round(z, 3), werkzeug))
                x, y = nx, ny
    return np.array(strecken), np.array(info, dtype=float), wechsel


def mengen(s, info):
    laenge = np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1])
    summe = {}
    for (z, t), e, weg in zip(map(tuple, info), s[:, 4], laenge):
        a = summe.setdefault((z, int(t)), [0.0, 0.0])
        a[0] += e
        a[1] += weg
    return summe


def punkte(s, info):
    """Alle SCHRITT mm ein Punkt: (xy, Höhe, laufende Nummer in Druckreihenfolge)."""
    n = (
        np.maximum(
            1, np.ceil(np.hypot(s[:, 2] - s[:, 0], s[:, 3] - s[:, 1]) / SCHRITT)
        ).astype(int)
        + 1
    )
    wo = np.repeat(np.arange(len(s)), n)
    anteil = (np.arange(n.sum()) - np.repeat(np.cumsum(n) - n, n)) / np.repeat(n - 1, n)
    xy = s[wo, :2] + (s[wo, 2:4] - s[wo, :2]) * anteil[:, None]
    return xy, info[wo, 0], wo


def zu_frueh(s, info, fenster):
    """Zahl der Rasterzellen, in denen gedruckt wird, obwohl daneben Tieferes noch fehlt.

    Je größer der geforderte Abstand, desto gröber das Raster (höchstens 0,7 mm, so bleibt es schnell).
    """
    xy, hoehe, nr = punkte(s, info)
    xy = xy - xy.min(0)
    reihe = np.argsort(hoehe, kind="stable")
    stufen, ab = np.unique(hoehe[reihe], return_index=True)
    nach = np.split(reihe, ab[1:])
    schlecht = 0
    for d in range(1, min(fenster, len(nach) - 1) + 1):
        abstand = ABSTAENDE[min(d, len(ABSTAENDE)) - 1]
        kante = min(0.7, max(ZELLE, abstand / 10))
        q = (xy / kante).round().astype(np.int64)
        breit = int(q[:, 1].max()) + 100
        zelle = (q[:, 0] + 50) * breit + q[:, 1] + 50
        r = int(round((abstand - kante) / kante))
        kreis = [
            i * breit + j
            for i in range(-r, r + 1)
            for j in range(-r, r + 1)
            if i * i + j * j <= r * r
        ]

        def je_zelle(punkte_nr, letzte):
            """Zellen einer Schicht (sortiert) mit dem ersten oder letzten Zeitpunkt, zu dem dort gedruckt wird."""
            ordnung = punkte_nr[np.lexsort((nr[punkte_nr], zelle[punkte_nr]))]
            z = zelle[ordnung]
            grenze = z[1:] != z[:-1]
            wahl = np.r_[grenze, True] if letzte else np.r_[True, grenze]
            return z[wahl], nr[ordnung][wahl]

        for j in range(len(nach) - d):
            z, wann = je_zelle(nach[j], True)
            oben, dann = je_zelle(nach[j + d], False)
            zu = np.zeros(len(oben), bool)
            for off in kreis:
                ziel = oben + off
                i = np.minimum(np.searchsorted(z, ziel), len(z) - 1)
                zu |= (z[i] == ziel) & (wann[i] > dann)
            schlecht += int(zu.sum())
    return schlecht


def pruefen(original, neu, fenster=1):
    a, ai, wa = lesen(original)
    b, bi, wb = lesen(neu)
    ma, mb = mengen(a, ai), mengen(b, bi)
    abweichung = [
        k
        for k in set(ma) | set(mb)
        if k not in ma
        or k not in mb
        or not math.isclose(ma[k][0], mb[k][0], abs_tol=0.02)
        or not math.isclose(ma[k][1], mb[k][1], rel_tol=0.001, abs_tol=0.05)
    ]
    return {
        "wechsel_original": wa,
        "wechsel_neu": wb,
        "abweichungen": len(abweichung),
        "zu_frueh": zu_frueh(b, bi, fenster),
        "zu_frueh_original": zu_frueh(a, ai, fenster),
    }


if __name__ == "__main__":
    print(pruefen(sys.argv[1], sys.argv[2]))
