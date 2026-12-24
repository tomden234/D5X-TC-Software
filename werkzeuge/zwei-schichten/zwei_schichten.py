#!/usr/bin/env python3
"""Zwei Schichten pro Werkzeugbesuch (Idee 1): sortiert fertigen G-Code um, damit seltener gewechselt wird.

  python zwei_schichten.py --modus aus|2|inseln datei.gcode [ausgabe.gcode]

Im Slicer als Nachbearbeitungs-Skript eintragen: python <Pfad>/zwei_schichten.py --modus 2
  aus     Datei bleibt Byte für Byte gleich (Vorgabe)
  2       höchstens 2 Schichten gleichzeitig offen
  inseln  bis 1 mm voraus, wo weit und breit nichts Tieferes mehr fehlt
Regel: Neben etwas noch nicht Gedrucktem, das tiefer liegt, wird nie höher gedruckt (Abstand der Düse 1,2 mm).
Braucht nur numpy. Die erste Schicht, Start und Ende bleiben, wie sie sind.
"""

import argparse
import bisect
import math
import re
import sys
from array import array

import numpy as np

ABSTAENDE = (
    1.2,
    3.0,
    5.0,
    8.0,
)  # mm Abstand der Düse zu Höherem bei 1, 2, 3, 4+ Schichten Unterschied (Kegelform)
LINIE = 0.3  # mm: halbe Linienbreite, gemessen wird von Düsenmitte zu Bahnmitte
ZELLE = 0.2  # mm: Raster für die Prüfung
SCHRITT = 0.2  # mm: so fein werden Bahnen abgetastet
BREITE = 256  # so viele Reihenfolgen verfolgt die Suche gleichzeitig
HUB = 0.4  # mm über dem höchsten Gedruckten bei Leerfahrten
F_FAHRT, F_EINZUG, EINZUG = 48000, 1800, 0.8
VORHEIZEN = 37.0  # s: so lange vor dem Wechsel wird das nächste Werkzeug geheizt (wie im Slicer)
WECHSEL_S = 34.1  # s je Werkzeugwechsel, nur für die Restzeit-Anzeige


ERSETZT = (
    ";",
    "G92 E0",
    "M73 ",
)  # diese Zeilen (und Vorheizen) werden weggelassen oder neu erzeugt


class Bahn:
    __slots__ = ("p", "e", "f", "ecke", "werkzeug", "schicht", "zustand", "nr")

    def __init__(self, p, e, f, ecke, werkzeug, schicht, zustand, nr):
        self.p, self.e, self.f, self.ecke = (
            p,
            e,
            f,
            ecke,
        )  # Punkte (n,2), je Schritt E und F, Ecke ja/nein (n)
        self.werkzeug, self.schicht, self.zustand, self.nr = (
            werkzeug,
            schicht,
            zustand,
            nr,
        )


class Datei:
    """Kopf (bis zur 2. Schicht), Schichten mit Bahnen, Werkzeugwechsel-Vorlagen und Schluss."""

    def __init__(self, zeilen):
        marken = [i for i, z in enumerate(zeilen) if z.startswith(";LAYER_CHANGE")]
        if len(marken) < 3:
            raise ValueError("Weniger als drei Schichten.")
        if not any(z.startswith("M83") for z in zeilen[: marken[0]]):
            raise ValueError("Nur relative Extrusion (M83).")
        self.kopf = zeilen[: marken[1]]
        self.vorlagen, self.z, self.schichtkopf = {}, [], []
        self.temperatur, self.offenes_objekt = {}, ""
        werkzeug, x, y, f, z_ist = None, 0.0, 0.0, 1500.0, 0.0
        zustand = {
            "accel": "",
            "typ": "",
            "breite": "",
            "hoehe": "",
            "objekt": "",
            "luefter": "",
        }
        block = None
        ende = None
        offen = None  # Schlüssel der laufenden Bahn
        px, py, es, fs, ecke = (
            array("d"),
            array("d"),
            array("d"),
            array("d"),
            bytearray(),
        )
        roh, merkmale = [], {}  # je Bahn: Schicht, Werkzeug, Merkmal, erster Punkt
        for i in range(len(zeilen)):
            zeile = zeilen[i]
            k = len(self.z) - 1
            if i == marken[1]:
                self.offenes_objekt = zustand["objekt"]
            if zeile.startswith(("G1 ", "G0 ")) and block is None:
                nx, ny, e = x, y, 0.0
                for teil in zeile.split(";", 1)[0].split()[1:]:
                    c = teil[0]
                    if c == "X":
                        nx = float(teil[1:])
                    elif c == "Y":
                        ny = float(teil[1:])
                    elif c == "E":
                        e = float(teil[1:])
                    elif c == "F":
                        f = float(teil[1:])
                    elif c == "Z":
                        z_ist = float(teil[1:])
                if e > 0 and (nx != x or ny != y) and k >= 1:
                    if abs(z_ist - self.z[-1]) > 0.001:
                        raise ValueError(
                            "Bahn außerhalb der Schichthöhe (Vasenmodus, eigene Stützschichten): nicht unterstützt."
                        )
                    if offen is None:
                        merkmal = tuple(zustand.values())
                        merkmal = merkmale.setdefault(merkmal, merkmal)
                        offen = True
                        roh.append((k, werkzeug, merkmal, len(px)))
                        px.append(x)
                        py.append(y)
                        es.append(0.0)
                        fs.append(f)
                        ecke.append(1)
                    n = max(1, int(math.ceil(math.hypot(nx - x, ny - y) / SCHRITT)))
                    for t in range(1, n + 1):
                        px.append(x + (nx - x) * t / n)
                        py.append(y + (ny - y) * t / n)
                        es.append(e / n)
                        fs.append(f)
                        ecke.append(t == n)
                elif nx != x or ny != y:
                    offen = None
                x, y = nx, ny
                continue
            if zeile.startswith(";LAYER_CHANGE"):
                self.z.append(None)
                self.schichtkopf.append([zeile])
                offen = None
                continue
            if i >= marken[1] and zeile.startswith("PRINT_END"):
                ende = i
                break
            if self.z and self.z[-1] is None and zeile.startswith(";Z:"):
                self.z[-1] = float(zeile[3:])
            if self.z and zeile.startswith(
                (
                    "SET_PRINT_STATS_INFO",
                    ";Z:",
                    ";HEIGHT:",
                    ";BEFORE_LAYER",
                    ";AFTER_LAYER",
                )
            ):
                if zeile.startswith(";HEIGHT:"):
                    zustand["hoehe"], offen = zeile, None
                self.schichtkopf[-1].append(zeile)
                continue
            if zeile.startswith("; DTC (5X) tool change"):
                block, offen = [zeile], None
                continue
            if block is not None:
                block.append(zeile)
                m = re.match(r"D5X_PRIME_STATION TOOL=(\d+)", zeile)
                if m:
                    werkzeug = int(m.group(1))
                    self.vorlagen[werkzeug] = [
                        z for z in block if not z.startswith(";")
                    ]
                    self.temperatur[werkzeug] = int(
                        re.search(r"TEMP=(\d+)", zeile).group(1)
                    )
                    block = None
                continue
            if zeile.startswith(("G2 ", "G3 ")):
                raise ValueError(
                    "Bögen (G2/G3) werden nicht unterstützt: im Slicer „Bogen-Anpassung“ ausschalten."
                )
            neu = None
            if k >= 1 and zeile.startswith(
                ("M104 ", "M140 ")
            ):  # Temperaturen gehen mit der Schicht, Vorheizen kommt neu
                if "; preheat" not in zeile:
                    self.schichtkopf[-1].append(zeile)
                continue
            if zeile.startswith("SET_VELOCITY_LIMIT"):
                neu = ("accel", zeile)
            elif zeile.startswith(";TYPE:"):
                neu = ("typ", zeile)
            elif zeile.startswith(";WIDTH:"):
                neu = ("breite", zeile)
            elif zeile.startswith("M106"):
                neu = ("luefter", zeile)
            elif zeile.startswith("EXCLUDE_OBJECT_START"):
                neu = ("objekt", zeile.split("NAME=")[1])
            elif zeile.startswith("EXCLUDE_OBJECT_END"):
                neu = ("objekt", "")
            if (
                neu is None
                and k >= 1
                and zeile
                and not zeile.startswith(ERSETZT)
                and not re.match(r"T\d+\b", zeile)
            ):
                raise ValueError(
                    "Unbekannter Befehl zwischen den Bahnen, er ginge verloren: "
                    + zeile
                )
            if neu and zustand[neu[0]] != neu[1]:
                zustand[neu[0]], offen = neu[1], None
        if ende is None:
            raise ValueError("PRINT_END fehlt: kein G-Code aus dem DTC-Profil.")
        self.schluss = zeilen[ende:]
        punkte = np.column_stack([np.frombuffer(px), np.frombuffer(py)])
        e_alle, f_alle = np.frombuffer(es), np.frombuffer(fs)
        ecken = np.frombuffer(ecke, dtype=np.uint8)
        self.bahnen = [[] for _ in self.z]
        for n, (k, w, merkmal, a) in enumerate(roh):
            b = roh[n + 1][3] if n + 1 < len(roh) else len(px)
            self.bahnen[k].append(
                Bahn(
                    punkte[a:b],
                    e_alle[a + 1 : b],
                    f_alle[a + 1 : b],
                    ecken[a:b],
                    w,
                    k,
                    merkmal,
                    len(self.bahnen[k]),
                )
            )
        if any(b.werkzeug not in self.vorlagen for s in self.bahnen for b in s):
            raise ValueError(
                "Kein DTC-Werkzeugwechsel in der Datei (D5X_PRIME_STATION)."
            )
        self.startwerkzeug = self._startwerkzeug(zeilen[: marken[1]])

    @staticmethod
    def _startwerkzeug(kopf):
        t = None
        for z in kopf:
            m = re.match(r"D5X_PRIME_STATION TOOL=(\d+)", z)
            if m:
                t = int(m.group(1))
        return t


def paare(a, b):
    """Verschiedene Paare (a[i], b[i])."""
    return np.unique(a.astype(np.int64) << 32 | b.astype(np.int64))


def vergroebern(zellen, grob, hoehe):
    """(Zelle, Fleck)-Paare auf ein grob-fach gröberes Raster umrechnen, doppelfrei und nach Zelle sortiert."""
    zelle, fleck = zellen
    u = paare((zelle // hoehe // grob) * hoehe + (zelle % hoehe) // grob, fleck)
    return u >> 32, u & 0xFFFFFFFF


def inseln(datei, fenster):
    """Zusammenhängende Flecken je Schicht und Werkzeug, und worauf jeder warten muss.

    Rückgabe: je Schicht eine Liste (Werkzeug, Bahnen, {Schichtabstand: Bitmaske der Flecken darunter}).
    """
    alle = np.concatenate([b.p for s in datei.bahnen for b in s])
    unten = alle.min(0) - 10
    breite, hoehe = (((alle.max(0) + 10 - unten) // ZELLE).astype(int) + 1).tolist()
    del alle

    def scheibe(radius, grob=1):
        """Zellenversatz (auf einem grob-fach gröberen Raster) aller Zellen, die näher als radius liegen könnten."""
        kante = ZELLE * grob
        r = int(radius / kante) + 1
        return [
            i * hoehe + j
            for i in range(-r, r + 1)
            for j in range(-r, r + 1)
            if math.hypot(max(abs(i) - 1, 0), max(abs(j) - 1, 0)) * kante < radius
        ]

    nah = scheibe(0.3)  # so nah = derselbe Fleck
    weit = {}
    for d in range(
        1, fenster
    ):  # große Abstände auf gröberem Raster (eher zu vorsichtig, dafür schnell)
        radius = ABSTAENDE[min(d, len(ABSTAENDE)) - 1] + LINIE
        grob = max(1, round(radius / 10 / ZELLE))
        weit[d] = (grob, scheibe(radius, grob))
    gitter = np.full(breite * hoehe, -1, np.int32)
    schichten, zellen = [], []  # zellen: je Schicht (Zelle, Fleck) doppelfrei
    for k, bahnen in enumerate(datei.bahnen):
        if not bahnen:
            schichten.append([])
            zellen.append((np.zeros(0, np.int64), np.zeros(0, np.int64)))
            continue
        q = ((np.concatenate([b.p for b in bahnen]) - unten) // ZELLE).astype(np.int64)
        zelle = q[:, 0] * hoehe + q[:, 1]
        nr = np.repeat(np.arange(len(bahnen)), [len(b.p) for b in bahnen])
        wkz = np.array([b.werkzeug for b in bahnen])
        chef = list(range(len(bahnen)))

        def wurzel(i):
            while chef[i] != i:
                chef[i] = chef[chef[i]]
                i = chef[i]
            return i

        for t in np.unique(wkz):
            m = wkz[nr] == t
            z, n = zelle[m], nr[m]
            gitter[z] = n
            for off in nah:
                nachbar = gitter[z + off]
                treffer = nachbar >= 0
                for paar in paare(n[treffer], nachbar[treffer]).tolist():
                    a, b = wurzel(paar >> 32), wurzel(paar & 0xFFFFFFFF)
                    if a != b:
                        chef[max(a, b)] = min(a, b)
            gitter[z] = -1
        fleck_von = {}
        liste = []
        ziel = np.empty(len(bahnen), np.int64)
        for i, b in enumerate(bahnen):
            w = wurzel(i)
            if w not in fleck_von:
                fleck_von[w] = len(liste)
                liste.append((b.werkzeug, [], {}))
            liste[fleck_von[w]][1].append(b)
            ziel[i] = fleck_von[w]
        schichten.append(liste)
        u = paare(zelle, ziel[nr])
        zellen.append((u >> 32, u & 0xFFFFFFFF))
    for k, liste in enumerate(schichten):
        for d in range(1, fenster):
            if k < d or not liste or not schichten[k - d]:
                continue
            grob, versatz = weit[d]
            oben_z, oben_f = vergroebern(zellen[k], grob, hoehe)
            unten_z, unten_f = vergroebern(zellen[k - d], grob, hoehe)
            rang = np.arange(len(unten_z)) - np.searchsorted(unten_z, unten_z)
            gefunden = set()
            for n in range(
                int(rang.max()) + 1
            ):  # je Zelle nur ein Fleck auf einmal ins Gitter
                m = rang == n
                gitter[unten_z[m]] = unten_f[m]
                for off in versatz:
                    nachbar = gitter[oben_z + off]
                    treffer = nachbar >= 0
                    if treffer.any():
                        gefunden.update(
                            paare(oben_f[treffer], nachbar[treffer]).tolist()
                        )
                gitter[unten_z[m]] = -1
            for paar in gefunden:
                maske = liste[paar >> 32][2]
                maske[d] = maske.get(d, 0) | 1 << (paar & 0xFFFFFFFF)
    return schichten


def suchen(schichten, fenster, start, breite=BREITE):
    """Strahlsuche über die Werkzeugfolge. Ein Schritt = ein Besuch: alles drucken, was mit dem Werkzeug frei ist."""
    n = len(schichten)
    voll = [(1 << len(s)) - 1 for s in schichten]
    je_werkzeug, gewicht = [], []
    for liste in schichten:
        jw = {}
        for i, (t, _, maske) in enumerate(liste):
            jw.setdefault(t, []).append((1 << i, tuple(maske.items())))
        je_werkzeug.append(jw)
        gewicht.append({t: 1.0 / len(v) for t, v in jw.items()})
    werkzeuge = sorted({t for jw in je_werkzeug for t in jw})

    def besuch(tief, fertig, t):
        """fertig: je Schicht ab tief die gedruckten Flecken. Neuer Stand und Gewinn."""
        fertig, gewinn = list(fertig), 0.0
        while True:
            neu = False
            for i in range(len(fertig)):
                k = tief + i
                stand = fertig[i]
                for bit, maske in je_werkzeug[k].get(t, ()):
                    if stand & bit:
                        continue
                    if all(d > i or not m & ~fertig[i - d] for d, m in maske):
                        stand |= bit
                        gewinn += gewicht[k][t]
                if stand != fertig[i]:
                    fertig[i], neu = stand, True
            while fertig and fertig[0] == voll[tief]:
                fertig.pop(0)
                tief += 1
                if tief + len(fertig) < n:
                    fertig.append(0)
                    neu = True
            if not neu or not fertig:
                return tief, tuple(fertig), gewinn

    tief = 0
    while tief < n and not voll[tief]:
        tief += 1
    strahl = [
        (0.0, tief, tuple([0] * min(fenster, n - tief)), start, None)
    ]  # Wert, tief, fertig, Werkzeug, Weg
    while True:
        naechste = {}
        for wert, tief, fertig, zuletzt, weg in strahl:
            for t in werkzeuge:
                if t == zuletzt and weg is not None:
                    continue
                t2, f2, gewinn = besuch(tief, fertig, t)
                if not gewinn:
                    continue
                if not f2:
                    return reihe(schichten, fenster, (t, weg), besuch, voll, n)
                schluessel = (t2, f2, t)
                if (
                    schluessel not in naechste
                    or naechste[schluessel][0] < wert + gewinn
                ):
                    naechste[schluessel] = (wert + gewinn, t2, f2, t, (t, weg))
        if not naechste:
            raise RuntimeError("Planung steckt fest")
        strahl = sorted(naechste.values(), key=lambda x: (-x[0], x[3]))[:breite]


def reihe(schichten, fenster, weg, besuch, voll, n):
    """Aus der Werkzeugfolge wieder die Liste (Werkzeug, Bahnen in Druckreihenfolge) machen."""
    folge = []
    while weg:
        folge.append(weg[0])
        weg = weg[1]
    tief = 0
    while tief < n and not voll[tief]:
        tief += 1
    fertig = tuple([0] * min(fenster, n - tief))
    besuche = []
    for t in reversed(folge):
        vorher = {tief + i: m for i, m in enumerate(fertig)}
        tief2, fertig2, _ = besuch(tief, fertig, t)
        bahnen = []
        for k in range(tief, min(n, tief2 + len(fertig2))):
            stand = voll[k] if k < tief2 else fertig2[k - tief2]
            frisch = stand & ~vorher.get(k, 0)
            gruppe = [
                b
                for i, (_, bs, _) in enumerate(schichten[k])
                if frisch >> i & 1
                for b in bs
            ]
            bahnen += sorted(gruppe, key=lambda b: b.nr)
        besuche.append((t, bahnen))
        tief, fertig = tief2, fertig2
    return besuche


def schreiben(datei, besuche):
    aus = list(datei.kopf)
    if datei.offenes_objekt:
        aus.append("EXCLUDE_OBJECT_END NAME=" + datei.offenes_objekt)
    aktuell = datei.startwerkzeug
    x = y = z_alt = None
    zustand = [""] * 6
    hoechste, schicht_da, t_s = datei.z[0], 0, 0.0
    ende_von = {t: i for i, (t, _) in enumerate(besuche)}
    wechsel = []  # (Zeile im Ergebnis, Werkzeug, Zeit)
    zeiten = [(len(aus), 0.0)]

    def objekt_zu():
        if zustand[4]:
            aus.append("EXCLUDE_OBJECT_END NAME=" + zustand[4])
            zustand[4] = ""

    for i, (t, bahnen) in enumerate(besuche):
        eingezogen = False
        if t != aktuell:
            objekt_zu()
            aus.append("G1 E-%s F%d" % (EINZUG, F_EINZUG))
            aus.append("G1 Z%.3f F%d" % (hoechste + HUB, F_FAHRT))
            wechsel.append((len(aus), t, t_s))
            aus.append("; DTC (5X) Werkzeugwechsel auf T%d" % t)
            aus += datei.vorlagen[t]
            aus.append("G1 E-%s F%d" % (EINZUG, F_EINZUG))
            aktuell, x, zustand, eingezogen = t, None, [""] * 6, True
            t_s += WECHSEL_S
        for b in bahnen:
            z = datei.z[b.schicht]
            while schicht_da < b.schicht:  # Fortschritt: höchste begonnene Schicht
                schicht_da += 1
                aus += datei.schichtkopf[schicht_da]
            sx, sy = float(b.p[0][0]), float(b.p[0][1])
            accel, typ, breite, hoehe, objekt, luefter = b.zustand
            if x is None or z_alt != z or abs(sx - x) > 0.001 or abs(sy - y) > 0.001:
                weit = x is None or z_alt != z or math.hypot(sx - x, sy - y) > 1.0
                if objekt != zustand[4]:
                    objekt_zu()
                if weit and not eingezogen:
                    aus.append("G1 E-%s F%d" % (EINZUG, F_EINZUG))
                    eingezogen = True
                if weit:
                    aus.append("G1 Z%.3f F%d" % (max(hoechste, z) + HUB, F_FAHRT))
                aus.append("G1 X%.3f Y%.3f F%d" % (sx, sy, F_FAHRT))
                if weit:
                    aus.append("G1 Z%.3f F%d" % (z, F_FAHRT))
                    t_s += 0.08
            if eingezogen:
                aus.append("G1 E%s F%d" % (EINZUG, F_EINZUG))
                eingezogen = False
            if objekt != zustand[4]:
                objekt_zu()
                if objekt:
                    aus.append("EXCLUDE_OBJECT_START NAME=" + objekt)
            for j, zeile in (
                (0, accel),
                (1, typ),
                (2, breite),
                (3, hoehe),
                (5, luefter),
            ):
                if zeile and zeile != zustand[j]:
                    aus.append(zeile)
            zustand = [accel, typ, breite, hoehe, objekt, luefter]
            summe, f_alt, ex, ey = 0.0, None, sx, sy
            for s in range(len(b.e)):
                summe += float(b.e[s])
                if b.ecke[s + 1] or b.f[s + 1] != b.f[s]:
                    nx, ny = float(b.p[s + 1][0]), float(b.p[s + 1][1])
                    f = float(b.f[s])
                    if f != f_alt:
                        aus.append("G1 F%.3f" % f)
                        f_alt = f
                    aus.append("G1 X%.3f Y%.3f E%.5f" % (nx, ny, summe))
                    t_s += math.hypot(nx - ex, ny - ey) / (f / 60.0)
                    ex, ey, summe = nx, ny, 0.0
            x, y, z_alt = ex, ey, z
            hoechste = max(hoechste, z)
            zeiten.append((len(aus), t_s))
        if ende_von[t] == i:
            aus.append("M104 S0 T%d ; fertig" % t)
    objekt_zu()
    aus.append("G1 E-%s F%d" % (EINZUG, F_EINZUG))
    aus.append("G1 Z%.3f F%d" % (hoechste + HUB, F_FAHRT))
    return einschieben(datei, aus, wechsel, zeiten, t_s) + datei.schluss


def einschieben(datei, aus, wechsel, zeiten, gesamt):
    """Vorheizen (VORHEIZEN s vor jedem Wechsel) und Fortschritt (M73) an die passenden Stellen setzen."""
    orte, sekunden = [o for o, _ in zeiten], [s for _, s in zeiten]
    extra = {}
    for ort, t, wann in wechsel:
        i = max(0, bisect.bisect_right(sekunden, wann - VORHEIZEN) - 1)
        extra.setdefault(min(orte[i], ort), []).append(
            "M104 S%d T%d ; vorheizen" % (datei.temperatur[t], t)
        )
    for p in range(1, 100):
        i = min(len(orte) - 1, bisect.bisect_left(sekunden, gesamt * p / 100))
        extra.setdefault(orte[i], []).append(
            "M73 P%d R%d" % (p, round((gesamt - sekunden[i]) / 60))
        )
    ergebnis, alt = [], 0
    for ort in sorted(extra):
        ergebnis += aus[alt:ort]
        ergebnis += extra[ort]
        alt = ort
    return ergebnis + aus[alt:]


def umsortieren(text, modus):
    """(neuer Text, Zahlen). Wird dadurch nicht seltener gewechselt, bleibt alles wie es war."""
    if modus == "aus":
        return text, {"modus": "aus"}
    datei = Datei(text.split("\n"))
    hoehe = datei.z[1] - datei.z[0]
    fenster = 2 if modus == "2" else max(2, int(round(1.0 / hoehe)) + 1)  # 1 mm voraus
    besuche = suchen(inseln(datei, fenster), fenster, datei.startwerkzeug)
    neu = sum(
        1
        for (a, _), (b, _) in zip([(datei.startwerkzeug, None)] + besuche, besuche)
        if a != b
    )
    alt, t = 0, datei.startwerkzeug
    for schicht in datei.bahnen:
        for b in schicht:
            alt, t = alt + (b.werkzeug != t), b.werkzeug
    info = {
        "modus": modus,
        "wechsel_vorher": alt,
        "wechsel_nachher": neu,
        "schichten_offen": fenster,
    }
    if neu >= alt:
        return text, info
    return "\n".join(schreiben(datei, besuche)), info


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--modus", choices=("aus", "2", "inseln"), default="aus")
    ap.add_argument("datei")
    ap.add_argument("ausgabe", nargs="?")
    a = ap.parse_args()
    if a.modus == "aus" and not a.ausgabe:
        return
    with open(a.datei, encoding="utf-8", newline="") as f:
        text = f.read()
    try:
        neu, info = umsortieren(text.replace("\r\n", "\n"), a.modus)
    except ValueError as e:
        sys.exit("Nicht umsortiert: %s" % e)
    with open(a.ausgabe or a.datei, "w", encoding="utf-8", newline="") as f:
        f.write(text if a.modus == "aus" else neu)
    print(info)


if __name__ == "__main__":
    main()
