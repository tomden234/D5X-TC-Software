#!/usr/bin/env python3
# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""DTC (5X) / D5X-TC - Stromlaufplan v24 (Erzeuger).

Aufruf:  python3 stromlaufplan_v24.py [Zielordner]
Erzeugt: DTC5X_v24_Stromlaufplan.pdf (A3 quer), DTC5X_v24_Kabelliste_Klemmenplan.xlsx
Aufbau:  1) Zeichenhilfen (Blatt, Symbole)  2) Daten (Geraete, Kabel, Klemmen, Annahmen)
         3) Blaetter (je eine Funktion)     4) Excel-Ausgabe
Koordinaten in mm, Ursprung oben links, A3 quer 420 x 297.  Sternchen * = Annahme.
"""
import os, sys, textwrap
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, Circle, Polygon, Arc

from daten_v24 import *          # Geraeteliste, Kabelliste, Klemmen, Annahmen (eigene Datei, leichter zu pflegen)

W, H = 420.0, 297.0
MM = 1 / 25.4
STAND = "23.12.2026"
PROJ = "DTC (5X) / D5X-TC  Delta-Toolchanger"
COL = dict(L="#7B3F00", N="#2E86DE", PE="#2E9E2E", P24="#D62828", P24S="#F08000", GND="#1B2A6B", SIG="#7D3C98",
           USB="#008B8B", SEN="#1E8449", MOT="#444444", K="#111111", ROT="#C0392B", GR="#777777")
LW = dict(L=1.1, N=1.1, PE=1.1, P24=1.0, P24S=1.0, GND=1.0, SIG=0.7, USB=0.9, SEN=0.7, MOT=1.2, K=0.7, ROT=0.8, GR=0.6)
FS = 6.5
REG, TITEL = {}, {}            # Querverweise und Blatt-Titel (im ersten Durchlauf gesammelt)
NGES = [0]


def sp(x):
    return int(max(0, min(7, (x - 10) // 50))) + 1


def rf(key):
    return REG.get(key, "?")


def umbr(s, breite_mm, fs=FS):
    """Text auf Spaltenbreite umbrechen (mittlere Zeichenbreite 0,52 em)."""
    n = max(4, int(breite_mm / (fs * 0.3528 * 0.52)))
    out = []
    for teil in str(s).split("\n"):
        out += textwrap.wrap(teil, n, break_long_words=True) or [""]
    return out


class Blatt:
    def __init__(s, pdf, nr, titel, netz=False, klein=None):
        s.nr, s.titel = nr, titel
        TITEL[nr] = titel
        s.fig = plt.figure(figsize=(W * MM, H * MM))
        s.ax = s.fig.add_axes([0, 0, 1, 1]); s.ax.set_xlim(0, W); s.ax.set_ylim(H, 0); s.ax.axis("off")
        s.pdf = pdf
        a = s.ax
        a.add_patch(Rectangle((10, 10), 400, 277, fill=False, lw=1.2, ec="#0F4C5C"))
        for i in range(8):                                   # Spaltenraster fuer Querverweise Blatt/Spalte
            x = 10 + 50 * i
            if i: a.plot([x, x], [10, 14], color="#0F4C5C", lw=0.5)
            a.text(x + 25, 12.2, str(i + 1), fontsize=6, ha="center", va="center", color="#0F4C5C")
        a.plot([10, 410], [14, 14], color="#0F4C5C", lw=0.5)
        # Schriftfeld
        y0 = 269
        a.add_patch(Rectangle((10, y0), 400, 18, fill=False, lw=0.9, ec="#0F4C5C"))
        for x in (120, 262, 340, 385): a.plot([x, x], [y0, 287], color="#0F4C5C", lw=0.5)
        a.plot([10, 120], [y0 + 9, y0 + 9], color="#0F4C5C", lw=0.4); a.plot([262, 410], [y0 + 9, y0 + 9], color="#0F4C5C", lw=0.4)
        s.t(12, y0 + 4.5, PROJ, 7.5, w="bold", c="#0F4C5C")
        s.t(12, y0 + 13.5, os.environ.get("DTC_TITELFELD", "Technikerprojekt"), 6)
        s.t(123, y0 + 5.5, "Stromlaufplan v24", 7, c="#0F4C5C")
        s.t(123, y0 + 12.5, titel, 10, w="bold")
        s.t(264, y0 + 4.5, f"Stand {STAND} · Hardware v24", 6.5)
        s.t(264, y0 + 13.5, "ersetzt Stromlaufplan v23 vom 22.12.2026", 6)
        s.t(342, y0 + 4.5, "Entwurf, ungeprüft,", 6.5, c=COL["ROT"], w="bold")
        s.t(342, y0 + 13.5, "nicht zur Ausführung", 6.5, c=COL["ROT"], w="bold")
        s.t(397.5, y0 + 4.5, "Blatt", 6.5, ha="center")
        s.t(397.5, y0 + 13.5, f"{nr} / {NGES[0] or '?'}", 9, ha="center", w="bold")
        if netz:
            a.add_patch(Rectangle((10, 14), 400, 5.5, fc="#FDEDEC", ec=COL["ROT"], lw=0.6))
            s.t(210, 16.8, "230 V AC – Lebensgefahr. Arbeiten nur durch Elektrofachkraft, spannungsfrei, Prüfung nach DIN VDE 0100-600 vor der ersten Inbetriebnahme.",
                6.5, ha="center", c=COL["ROT"], w="bold")

    # ---------- Grundelemente
    def t(s, x, y, txt, fs=FS, ha="left", va="center", w="normal", c="black", bg=None, rot=0, st="normal"):
        kw = {}
        if bg: kw["bbox"] = dict(fc=bg, ec="none", pad=0.6)
        s.ax.text(x, y, txt, fontsize=fs, ha=ha, va=va, fontweight=w, color=c, rotation=rot, fontstyle=st, zorder=8, linespacing=1.15, **kw)

    def ln(s, pts, k="K", lw=None, ls="-", z=3):
        xs, ys = zip(*pts)
        s.ax.plot(xs, ys, color=COL.get(k, k), lw=lw or LW.get(k, 0.7), ls=ls, zorder=z, solid_capstyle="butt", solid_joinstyle="miter")

    def pe(s, pts, z=3):
        s.ln(pts, "PE", ls=(0, (4, 1.6)), z=z)

    def dot(s, x, y, k="K"):
        s.ax.add_patch(Circle((x, y), 0.8, color=COL.get(k, k), zorder=6))

    def kl(s, x, y, name=None, pos="r", fs=6):
        """Klemme (offener Kreis) mit Nummer"""
        s.ax.add_patch(Circle((x, y), 1.0, fc="white", ec="black", lw=0.6, zorder=7))
        if name:
            dx, dy, ha, va = {"r": (1.8, 0, "left", "center"), "l": (-1.8, 0, "right", "center"), "o": (0, -2.4, "center", "center"), "u": (0, 2.6, "center", "center")}[pos]
            s.t(x + dx, y + dy, name, fs, ha=ha, va=va)

    def box(s, x, y, w, h, fc="white", ec="black", lw=0.8, ls="-", z=2):
        s.ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z))

    def rahmen(s, x, y, w, h, titel=None, c="#555555", fs=6.5):
        s.ax.add_patch(Rectangle((x, y), w, h, fill=False, ec=c, lw=0.8, ls=(0, (6, 2, 1, 2)), zorder=1))
        if titel: s.t(x + 1.5, y + 2.6, titel, fs, c=c, w="bold", bg="white")

    def geraet(s, x, y, w, h, bmk, zeilen=(), fc="#F7F9FA", ec="black", fs=6.2, bfs=7.5):
        s.box(x, y, w, h, fc=fc, ec=ec)
        s.t(x + w / 2, y + 3.4, bmk, bfs, ha="center", w="bold")
        for i, z in enumerate(zeilen): s.t(x + w / 2, y + 7.6 + i * 3.0, z, fs, ha="center", c="#333333")

    def xref(s, x, y, txt, ri="r", k="K", fs=6):
        """Abbruchstelle mit Querverweis: Pfeilspitze + Text"""
        d = 1.6 if ri == "r" else -1.6
        s.ax.add_patch(Polygon([(x, y - 1.2), (x + d, y), (x, y + 1.2)], fc=COL.get(k, k), ec="none", zorder=6))
        s.t(x + d * 1.5, y, txt, fs, ha="left" if ri == "r" else "right", c="#0F4C5C", st="italic")

    def xrefv(s, x, y, txt, ri="u", k="K", fs=6, ha="center"):
        d = 1.6 if ri == "u" else -1.6
        s.ax.add_patch(Polygon([(x - 1.2, y), (x, y + d), (x + 1.2, y)], fc=COL.get(k, k), ec="none", zorder=6))
        for i, z in enumerate(txt.split("\n")):
            s.t(x, y + (2.8 + i * 2.8 if ri == "u" else -2.8 - (len(txt.split(chr(10))) - 1 - i) * 2.8), z, fs, ha=ha, c="#0F4C5C", st="italic")

    # ---------- Symbole senkrecht (Strom von oben nach unten), Mitte (x, y), Anschluesse bei y-5 / y+5
    def schl(s, x, y, k="K"):
        s.ln([(x, y - 5), (x, y - 2.5)], k); s.ln([(x, y + 2.5), (x, y + 5)], k); s.ln([(x, y + 2.5), (x - 2.4, y - 2.3)], "K", 0.9)

    def oeff(s, x, y, k="K"):
        s.ln([(x, y - 5), (x, y - 2.5), (x + 2.2, y - 2.5)], k); s.ln([(x, y + 2.5), (x, y + 5)], k); s.ln([(x, y + 2.5), (x + 1.5, y - 3.4)], "K", 0.9)

    def schl_h(s, x, y, k="K"):
        s.ln([(x - 5, y), (x - 2.5, y)], k); s.ln([(x + 2.5, y), (x + 5, y)], k); s.ln([(x - 2.5, y), (x + 2.3, y - 2.4)], "K", 0.9)

    def ls_h(s, x, y, k="K"):
        s.schl_h(x, y, k); s.ln([(x + 1.7, y - 0.8), (x + 3.3, y + 0.8)], "K", 0.7); s.ln([(x + 1.7, y + 0.8), (x + 3.3, y - 0.8)], "K", 0.7)

    def sich(s, x, y, k="K"):
        s.ln([(x, y - 5), (x, y + 5)], k); s.box(x - 1.4, y - 3.5, 2.8, 7, fc="white", z=4); s.ln([(x, y - 3.5), (x, y + 3.5)], k, 0.6, z=5)

    def sich_h(s, x, y, k="K"):
        s.ln([(x - 5, y), (x + 5, y)], k); s.box(x - 3.5, y - 1.4, 7, 2.8, fc="white", z=4); s.ln([(x - 3.5, y), (x + 3.5, y)], k, 0.6, z=5)

    def spule(s, x, y, k="K"):
        s.ln([(x, y - 5), (x, y - 2.3)], k); s.ln([(x, y + 2.3), (x, y + 5)], k); s.box(x - 4, y - 2.3, 8, 4.6, fc="white", z=4)

    def heiz(s, x, y, k="K"):
        s.ln([(x, y - 8), (x, y - 6)], k); s.ln([(x, y + 6), (x, y + 8)], k); s.box(x - 2.5, y - 6, 5, 12, fc="white", z=4)
        for d in (-3, 0, 3): s.ln([(x - 2.5, y + d), (x + 2.5, y + d)], "K", 0.5, z=5)

    def ntc(s, x, y, k="K", h=False):
        if h:
            s.box(x - 3.5, y - 1.4, 7, 2.8, fc="white", z=4); s.ln([(x - 4.5, y + 3), (x - 2.5, y + 3), (x + 3.5, y - 3)], "K", 0.6, z=5); s.t(x + 4.6, y - 3.2, "ϑ", 6)
        else:
            s.box(x - 1.4, y - 3.5, 2.8, 7, fc="white", z=4); s.ln([(x - 3, y + 4.5), (x - 3, y + 2.5), (x + 3, y - 3.5)], "K", 0.6, z=5); s.t(x + 3.4, y - 4, "ϑ", 6)

    def diode(s, x, y, auf=True):
        """Diode senkrecht; auf=True: Kathode oben (Freilauf an Plus oben)"""
        d = -1 if auf else 1
        s.ax.add_patch(Polygon([(x - 1.6, y - d * 1.5), (x + 1.6, y - d * 1.5), (x, y + d * 1.5)], fc="black", ec="black", zorder=5))
        s.ln([(x - 1.6, y + d * 1.5), (x + 1.6, y + d * 1.5)], "K", 0.9, z=5)

    def motor(s, x, y, r=6, txt="M", sub=None):
        s.ax.add_patch(Circle((x, y), r, fc="white", ec="black", lw=0.9, zorder=4))
        s.t(x, y - (1.2 if sub else 0), txt, 8, ha="center", w="bold")
        if sub: s.t(x, y + 2.6, sub, 6, ha="center")

    def lampe(s, x, y, r=3):
        s.ax.add_patch(Circle((x, y), r, fc="white", ec="black", lw=0.8, zorder=4))
        q = r * 0.7071; s.ln([(x - q, y - q), (x + q, y + q)], "K", 0.6, z=5); s.ln([(x - q, y + q), (x + q, y - q)], "K", 0.6, z=5)

    def erde(s, x, y, k="PE"):
        s.ln([(x, y), (x, y + 2.5)], k, ls="-")
        for i, b in enumerate((2.6, 1.7, 0.8)): s.ln([(x - b, y + 2.5 + i * 1.1), (x + b, y + 2.5 + i * 1.1)], k, 0.9)

    def masse(s, x, y):
        """Gehaeuse / Koerperanschluss"""
        s.ln([(x, y), (x, y + 2.5)], "PE"); s.ln([(x - 2.6, y + 2.5), (x + 2.6, y + 2.5)], "PE", 0.9)
        for d in (-2.2, -0.4, 1.4): s.ln([(x + d + 0.9, y + 2.5), (x + d, y + 4.3)], "PE", 0.7)

    def steck(s, x, y, nr=None, pos="r"):
        """Steckverbinder-Kontakt senkrecht: Stift oben (gefuellt) in Buchse (Bogen)"""
        s.ax.add_patch(Rectangle((x - 0.7, y - 2.2), 1.4, 2.6, fc="black", ec="black", zorder=6))
        s.ax.add_patch(Arc((x, y + 0.2), 4.2, 4.2, theta1=180, theta2=360, lw=0.8, color="black", zorder=6))
        if nr: s.t(x + (2.9 if pos == "r" else -2.9), y, nr, 6, ha="left" if pos == "r" else "right")

    def betaet(s, x, y, art):
        """Betaetigung links am senkrechten Kontakt: 'taster', 'pilz', 'temp', 'magnet'"""
        s.ln([(x - 1.2, y), (x - 6.5, y)], "K", 0.6, ls=(0, (2, 1)))
        if art == "taster": s.ln([(x - 6.5, y - 2), (x - 7.5, y - 2), (x - 7.5, y + 2), (x - 6.5, y + 2)], "K", 0.8)
        if art == "pilz":
            s.ax.add_patch(Arc((x - 6.5, y), 4.4, 5.2, theta1=90, theta2=270, lw=0.9, color="black", zorder=6)); s.ln([(x - 6.5, y - 2.6), (x - 6.5, y + 2.6)], "K", 0.8)
            s.ln([(x - 4.4, y), (x - 3.9, y - 1.2), (x - 3.4, y)], "K", 0.6)          # Raste
        if art == "temp": s.box(x - 9.5, y - 1.8, 3.2, 3.6, fc="white", z=5); s.t(x - 7.9, y, "ϑ", 6, ha="center")
        if art == "magnet": s.box(x - 9.5, y - 1.8, 3.2, 3.6, fc="white", z=5); s.t(x - 7.9, y, "◊", 6, ha="center")

    # ---------- Tabelle
    def tab(s, x, y, colw, kopf, zeilen, fs=6.5, lh=2.85, kopf_fc="#0F4C5C", ymax=264, zebra=True, fett0=True):
        """Zeichnet Tabelle; gibt (y_ende, rest_zeilen) zurueck (rest, wenn Blatt voll)."""
        xs = [x]
        for c in colw: xs.append(xs[-1] + c)
        hl = max(len(umbr(k, c - 2, fs)) for k, c in zip(kopf, colw))
        hh = hl * lh + 1.8
        s.box(x, y, sum(colw), hh, fc=kopf_fc, ec=kopf_fc, z=2)
        for k, c, xx in zip(kopf, colw, xs):
            for i, z in enumerate(umbr(k, c - 2, fs)): s.t(xx + 1, y + 0.9 + lh / 2 + i * lh, z, fs, c="white", w="bold")
        y += hh
        for n, zl in enumerate(zeilen):
            um = [umbr(v, c - 2, fs) for v, c in zip(zl, colw)]
            rh = max(len(u) for u in um) * lh + 1.6
            if y + rh > ymax: return y, zeilen[n:]
            fc = "#FFF6DD" if any("*" in str(v) for v in zl) else ("#F2F5F7" if (zebra and n % 2) else "white")
            s.box(x, y, sum(colw), rh, fc=fc, ec="#9AA5AD", lw=0.3, z=2)
            for j, (u, xx) in enumerate(zip(um, xs)):
                for i, z in enumerate(u): s.t(xx + 1, y + 0.8 + lh / 2 + i * lh, z, fs, w="bold" if (j == 0 and fett0) else "normal")
            for xx in xs[1:-1]: s.ln([(xx, y), (xx, y + rh)], "#9AA5AD", 0.3, z=3)
            y += rh
        return y, []

    # ---------- Ergaenzungen (2. Anlauf)
    def reg(s, key, x):
        REG[key] = f"{s.nr}.{sp(x)}"

    def kontakt(s, x, y, art, bmk, n1, n2, txt=None, bet=None, k="K", rechts=True):
        (s.schl if art == "S" else s.oeff)(x, y, k)
        s.t(x - 1.2, y - 4.3, n1, 6, ha="right"); s.t(x - 1.2, y + 4.3, n2, 6, ha="right")
        if bet: s.betaet(x, y, bet)
        if bmk:
            s.t(x + 3.2, y - 1.6, bmk, 6.8, w="bold")
            if txt:
                for i, z in enumerate(txt.split("\n")): s.t(x + 3.2, y + 1.7 + i * 2.7, z, 6)

    def bus(s, y, x1, x2, k, label=None, lx=None, ref=None):
        s.ln([(x1, y), (x2, y)], k)
        if label: s.t(lx if lx is not None else x1 + 1, y - 1.9, label, 6.3, c=COL.get(k, k), w="bold", bg="white")
        if ref: s.xref(x2, y, ref, k=k)

    def note(s, x, y, w, zeilen, fs=6.3, titel=None, fc="#FFFBEA", ec="#C9A227"):
        um = []
        for z in zeilen: um += umbr(z, w - 3, fs)
        h = (len(um) + (1.3 if titel else 0)) * 2.75 + 2.5
        s.box(x, y, w, h, fc=fc, ec=ec, lw=0.6)
        yy = y + 2.6
        if titel: s.t(x + 1.5, yy, titel, fs + 0.4, w="bold"); yy += 3.5
        for z in um: s.t(x + 1.5, yy, z, fs); yy += 2.75
        return y + h

    def offen(s, x, y, txt, fs=6.2, ha="left"):
        s.t(x, y, txt, fs, ha=ha, c=COL["ROT"], w="bold")

    def gnd(s, x, y, txt="0 V", k="GND"):
        s.ln([(x, y), (x, y + 2)], k); s.ln([(x - 2.2, y + 2), (x + 2.2, y + 2)], k, 1.0)
        if txt: s.t(x + 2.8, y + 2.2, txt, 6, c=COL[k])

    def fertig(s):
        if s.pdf is not None: s.pdf.savefig(s.fig)
        plt.close(s.fig)


# =====================================================================================
# 3) BLAETTER
# =====================================================================================
LEG_FARBEN = [("L", "L 230 V AC, BK (Einzelader) / BN (Mantelleitung)"), ("N", "N, BU (hellblau)"), ("PE", "PE / Potentialausgleich, GNYE"),
              ("P24", "+24 V Dauer (über -F3), RD*"), ("P24S", "+24V-S geschaltet (-F4, -K1 5-6), OG*"), ("GND", "0 V, BU dunkel*"),
              ("SIG", "Steuer-/Signalleitung 3,3 / 5 / 24 V"), ("USB", "USB / Daten"), ("SEN", "Fühler / Meldung"), ("MOT", "Motorphasen, Geber")]


def blatt_deckblatt(pdf):
    b = Blatt(pdf, 1, "Deckblatt, Änderungen, Blattverzeichnis, Legende")
    b.t(15, 27, "DTC (5X) / D5X-TC", 20, w="bold", c="#0F4C5C")
    b.t(15, 36, "Stromlaufplan Hardware-Stand v24 (Plan 1: 3 Türme, 3 × NEMA 23 Closed Loop mit Haltebremse, festes Bett)", 9.5, w="bold")
    b.t(15, 45.2, "Belegung (Tom, dauerhaft): " + BELEGUNG, 6.6, w="bold")
    b.t(15, 41, f"Stand {STAND} · ersetzt den Stromlaufplan v23 vom 22.12.2026.", 7)
    # Sicherheitshinweis
    b.box(15, 48, 190, 34, fc="#FDEDEC", ec=COL["ROT"], lw=1.0)
    b.t(18, 52.5, "⚠  Sicherheitshinweis", 9, w="bold", c=COL["ROT"])
    for i, z in enumerate([
        "Die Anlage arbeitet mit 230 V AC. Lebensgefahr durch elektrischen Schlag.",
        "Errichten, Ändern und Prüfen nur durch eine Elektrofachkraft, nur im spannungsfreien Zustand (5 Sicherheitsregeln).",
        "Vor der ersten Inbetriebnahme: Erstprüfung nach DIN VDE 0100-600 (Besichtigen, Erproben, Messen: Schutzleiter,",
        "Isolationswiderstand, Auslösung FI/LS) mit Protokoll; Prüfliste 8, Abschnitt 6. Maschine: EN 60204-1 beachten.",
        "Dieser Plan ist ein ENTWURF aus den Projektunterlagen, ungeprüft und nicht zur Ausführung freigegeben.",
        "Mit * gekennzeichnete Angaben sind Annahmen (Liste am Ende), rot „offen“ = Widerspruch in den Quellen, nicht entschieden."]):
        b.t(18, 58 + i * 3.9, z, 6.8, w="bold" if i in (0, 4) else "normal")
    # Aenderungsvermerk
    b.t(15, 87, "Änderungen v24 gegenüber dem Plan v23 vom 22.12.2026", 8.5, w="bold", c="#0F4C5C")
    b.tab(15, 90, [10, 158, 22], ["Nr.", "Änderung", "Blatt"],
          AENDERUNGEN_V, fs=6.5, ymax=266)
    # Blattverzeichnis
    b.t(215, 27, "Blattverzeichnis", 8.5, w="bold", c="#0F4C5C")
    zeilen = [(str(k), v) for k, v in sorted(TITEL.items())]
    y, rest = b.tab(215, 30, [14, 176], ["Blatt", "Inhalt"], zeilen, fs=6.5, lh=2.7, ymax=150)
    # Legende
    y0 = max(y, 0) + 5
    b.t(215, y0, "Legende Leitungen (Aderfarben IEC 60757: BK schwarz, BN braun, BU blau, GNYE grün-gelb, RD rot, OG orange, WH weiß)", 6.5, w="bold", c="#0F4C5C")
    for i, (k, txt) in enumerate(LEG_FARBEN):
        xx, yy = 215 + (i % 2) * 96, y0 + 5 + (i // 2) * 4.2
        if k == "PE": b.pe([(xx, yy), (xx + 12, yy)])
        else: b.ln([(xx, yy), (xx + 12, yy)], k)
        b.t(xx + 14, yy, txt, 6.3)
    ys = y0 + 5 + 5 * 4.2 + 3
    b.t(215, ys, "Symbole (IEC 60617-artig), Strompfade senkrecht, Querverweis „Blatt.Spalte“", 6.5, w="bold", c="#0F4C5C")
    sy = [("schl", "Schließer"), ("oeff", "Öffner"), ("pilz", "Not-Halt, rastend"), ("taster", "Taster"), ("sich", "Sicherung"),
          ("spule", "Spule Schütz / Relais"), ("heiz", "Heizwiderstand"), ("ntc", "NTC-Fühler"), ("diode", "Diode (Freilauf)"),
          ("motor", "Motor / Lüfter"), ("kl", "Klemme"), ("steck", "Steckverbinder"), ("masse", "Körper / Gehäuse an PE"), ("xref", "Abbruch mit Verweis")]
    for i, (sym, txt) in enumerate(sy):
        xx, yy = 222 + (i % 4) * 47, ys + 12 + (i // 4) * 20
        if sym == "schl": b.schl(xx, yy)
        elif sym == "oeff": b.oeff(xx, yy)
        elif sym == "pilz": b.oeff(xx, yy); b.betaet(xx, yy, "pilz")
        elif sym == "taster": b.schl(xx, yy); b.betaet(xx, yy, "taster")
        elif sym == "sich": b.sich(xx, yy)
        elif sym == "spule": b.spule(xx, yy)
        elif sym == "heiz": b.heiz(xx, yy)
        elif sym == "ntc": b.ln([(xx, yy - 5), (xx, yy + 5)]); b.ntc(xx, yy)
        elif sym == "diode": b.ln([(xx, yy - 5), (xx, yy + 5)]); b.diode(xx, yy)
        elif sym == "motor": b.motor(xx, yy, r=4.5)
        elif sym == "kl": b.ln([(xx, yy - 5), (xx, yy + 5)]); b.kl(xx, yy)
        elif sym == "steck": b.ln([(xx, yy - 5), (xx, yy - 2)]); b.ln([(xx, yy + 0.5), (xx, yy + 5)]); b.steck(xx, yy)
        elif sym == "masse": b.ln([(xx, yy - 5), (xx, yy - 1)], "PE"); b.masse(xx, yy - 1)
        elif sym == "xref": b.ln([(xx - 8, yy), (xx - 1, yy)]); b.xref(xx - 1, yy, "5.2")
        b.t(xx + 6, yy, txt, 6.2)
    b.t(215, 258, "BMK nach IEC 81346: -F Schutz, -K Schalten, -T Netzteil, -A Baugruppe, -G Treiber, -M Motor, -Y Bremse,", 6.2)
    b.t(215, 261.5, "-B Sensor, -R Fühler, -E Heizung/Licht, -X Klemme/Stecker, -W Leitung, -S Bedienung, -U Wandler, -V Diode.", 6.2)
    b.note(15, 226, 190, [
        "CAD v24 und masse_v24.md (23.12.2026), Auslegung_Heizmatte_230V.pdf (23.12.2026); Stromlaufplan v23 (22.12.2026) und E-Plan „DTC_E-Plan_Plan1_NEMA23.pdf“ (08.12.2026) als Grundlage;",
        "Plan „DTC_Stromlaufplaene.pdf“ 08.12.2026; Klipper printer.cfg (09.12.), d5x_duesen_xy.cfg, ANSCHLUSS.md (10.12.); Prüfliste 8; BOM; BOARD_ANSCHLUSS.md.",
        "Software (Klipper, Toms Bereich) wurde nicht verändert, nur gelesen. Details, Annahmen und Widersprüche: letzte Blätter und Kabelliste (xlsx)."],
        titel="Quellen", fs=6.4, fc="#F4F6F7", ec="#9AA5AD")
    b.fertig()


def blatt_block(pdf):
    b = Blatt(pdf, 2, "Blockschaltbild und Werkzeugplätze")
    b.reg("bl_block", 200)
    def bk(x, y, w, h, bmk, z, fc):
        b.geraet(x, y, w, h, bmk, z, fc=fc, fs=6.0, bfs=7)
    R, G_, B_, W_ = "#FBEEE6", "#EAF2F8", "#E8F6F3", "#FDEDEC"
    b.rahmen(14, 24, 258, 176, "Schaltschrank 592 × 606 × 90,5 (Aluminium), Rückwand Mitte", c="#0F4C5C")
    b.rahmen(282, 24, 124, 176, "Maschine (Dach, Kammer, Sockel)", c="#0F4C5C")
    b.rahmen(14, 206, 120, 56, None, c=COL["ROT"]); b.t(40, 208.6, "mobiles Bedienteil, Leitung -W40 5 m", 6.5, c=COL["ROT"], w="bold")
    b.rahmen(140, 206, 132, 56, "lose / WLAN", c="#555555")
    # Reihe 1: 230 V
    bk(18, 34, 24, 16, "-X0", ["C20 16 A"], R)
    bk(50, 34, 26, 16, "-F1", ["FI/LS B16", "30 mA"], R)
    bk(84, 34, 28, 16, "-T1", ["24 V / 27 A"], R)
    bk(120, 34, 28, 16, "-X2.1…2.3", ["Steckdosen", "PC, ACE"], R)
    bk(158, 34, 24, 16, "-K1", ["Schütz 4 S"], R)
    bk(194, 34, 26, 16, "-F9, -K2", ["FF 6,3 A", "SSR 25 A"], R)
    bk(194, 56, 26, 12, "-F6", ["T 2 A"], R)
    b.ln([(42, 42), (50, 42)], "L")
    b.ln([(63, 34), (63, 29.5), (170, 29.5), (170, 34)], "L"); b.ln([(98, 29.5), (98, 34)], "L"); b.ln([(134, 29.5), (134, 34)], "L")
    b.dot(98, 29.5, "L"); b.dot(134, 29.5, "L")
    b.ln([(182, 42), (194, 42)], "L"); b.ln([(220, 42), (288, 42)], "L")
    b.ln([(176, 50), (176, 62), (194, 62)], "L"); b.ln([(220, 62), (374, 62), (374, 50)], "L")
    b.ln([(140, 50), (140, 80), (288, 80)], "L")
    # Reihe 2: 24 V
    bk(80, 56, 16, 12, "-F3", ["T 5 A"], W_)
    bk(100, 56, 16, 12, "-F4", ["B20"], W_)
    b.ln([(98, 50), (98, 53), (88, 53), (88, 56)], "P24"); b.ln([(98, 53), (108, 53), (108, 56)], "P24"); b.dot(98, 53, "P24")
    b.ln([(88, 68), (88, 96)], "P24"); b.t(89.5, 88, "+24 V", 6, c=COL["P24"])
    b.ln([(108, 68), (108, 72), (164, 72), (164, 50)], "P24")
    b.ln([(170, 50), (170, 96)], "P24S"); b.t(171.5, 90, "+24V-S", 6, c=COL["P24S"])
    b.ln([(170, 88), (156, 88), (156, 150), (160, 150)], "P24S"); b.dot(170, 88, "P24S")
    # Reihe 3
    bk(60, 96, 50, 24, "-A3", ["BTT Octopus Pro V1.1", "Klipper-MCU"], G_)
    bk(124, 100, 26, 14, "-U1", ["3,3 → 5 V"], G_)
    bk(160, 96, 44, 24, "-G1…-G3", ["Closed-Loop-Treiber", "3 × CL57T-V41"], G_)
    bk(214, 106, 50, 18, "-A8*", ["AUX-MCU RP2040", "(USB über -A2.2)"], B_)
    b.ln([(110, 107), (124, 107)], "SIG"); b.ln([(150, 107), (160, 107)], "SIG")
    b.ln([(204, 100), (288, 100)], "MOT")
    # Not-Halt
    bk(18, 126, 34, 16, "-X4, -K1 A1", ["Not-Halt-Kreis", "Selbsthaltung"], W_)
    bk(18, 164, 34, 14, "-X10", ["M12-Einbaubuchse"], W_)
    b.ln([(35, 142), (35, 164)], "ROT"); b.ln([(35, 178), (35, 214)], "ROT")
    b.t(19, 122, f"Spule -K1 ({rf('K1A1')})", 6, c=COL["ROT"])
    # Reihe 4
    bk(60, 140, 40, 18, "-A1", ["Mini-PC EQ14", "230 V aus -X2.1"], B_)
    bk(108, 140, 38, 18, "-A2", ["USB-Hub 4-fach", "+ -A2.2"], B_)
    bk(160, 140, 40, 18, "-A4", ["INDX Link Board", "+ -A2.3*, Dach"], B_)
    b.ln([(80, 120), (80, 140)], "USB"); b.ln([(100, 149), (108, 149)], "USB")
    b.ln([(80, 158), (80, 162), (180, 162), (180, 158)], "USB"); b.t(120, 165, "USB 4", 6, c=COL["USB"])
    b.ln([(127, 140), (127, 130), (288, 130)], "USB"); b.ln([(200, 149), (288, 149)], "USB"); b.t(222, 147, "Link-Kabel 178 cm", 6, c=COL["USB"])
    b.t(60, 180, "Feld (Fühler, Endschalter, Türkontakte, Lüfter, Licht) an -A3 über -X5 / direkt,", 6)
    b.t(60, 184, f"Blatt {REG.get('bl_sen', '?').split('.')[0]}; 4 Kameras über -A2 / -A2.2, Blatt {REG.get('bl_usb', '?').split('.')[0]}.", 6)
    # Maschine
    bk(288, 34, 54, 16, "-E1 Bett", ["Heizmatte 230 V, 850 W", "-F5 152 °C, -F7 130 °C"], R)
    bk(348, 34, 54, 16, "-E2 Kammer", ["Panda Breath", "300 W"], R)
    bk(288, 72, 114, 14, "-A6, -A7 (Dach)", ["2 × ACE 2 Pro, je 330 W, USB"], R)
    bk(288, 92, 114, 24, "-M1…-M3 Turm A / B / C", ["NEMA 23 Closed Loop 2,0 Nm", "Geber, Haltebremse -Y1…-Y3 24 V", "Endschalter -B1…-B3"], G_)
    bk(288, 122, 114, 14, "-B5, -B6, -B9*, -B10*", ["Kameras K1…K4 USB 2.0"], B_)
    bk(288, 142, 114, 14, "-A5 INDX Smart Head", ["Heizung, Extruder, Kühlung, Sonde"], B_)
    bk(288, 162, 114, 32, "Feld", ["Fühler -R1…-R9, Türkontakte -B7 + -B8", "Lichtschranke -B4, Kontakt-Pin -S3", "Lüfter -M4…-M10, CPAP -M7, Servo -M9", "LED -E3…-E7"], "#E9F7EF")
    # mobil / lose
    bk(20, 214, 108, 20, "-S1 Not-Halt, -S2 Start", ["Eaton M22-PV/K11, M22-D-G + M22-AK10", "Gehäuse M22-I2, Leitung -W40 M12 8-polig A-kodiert"], W_)
    b.t(20, 240, "kein Brückenstecker: ohne Bedienteil kein Start", 6.3, c=COL["ROT"], w="bold")
    b.t(20, 244.5, "-K1 trennt Bett, Kammerheizer und +24V-S", 6.3)
    bk(146, 214, 56, 16, "-A9 Tablet", ["Galaxy Tab A8, WLAN"], "#F4F6F7")
    bk(208, 214, 58, 16, "WLAN", ["Mini-PC ↔ Tablet, Panda"], "#F4F6F7")
    # Werkzeugplaetze
    b.t(282, 207, "Werkzeugplätze (8 Docks, Teilung 42, von vorn von links)", 6.8, w="bold", c="#0F4C5C")
    pl = ["T0", "T1", "T2", "T3", "T6", "T7", "T8", "T9"]
    sub = ["0,25", "0,5", "0,5", "0,5", "0,5", "0,5", "0,5", "1,0"]
    for i, (p_, u) in enumerate(zip(pl, sub)):
        xx = 282 + i * 12.3
        b.box(xx, 211, 11.5, 13, fc="#E8F6F3" if p_ in ("T4", "T5") else "#F7F9FA", lw=0.6)
        b.t(xx + 5.75, 215, p_, 7, ha="center", w="bold"); b.t(xx + 5.75, 220.5, u, 5.8, ha="center")
    b.t(282, 228.5, "Belegung (Tom, dauerhaft), Düse mm. Plätze x −147 … +147. ACE 1 → T0–T3, ACE 2 → T6–T9.", 6.2)
    b.t(282, 232.5, "T4 (leer) und T5 (Stift) haben in v24 keinen Platz. Werkzeuge ohne eigene Verdrahtung.", 6.2)
    b.t(282, 236.5, "Dock-Positionen in Klipper: Toms Bereich, nur gemeldet.", 6.2)
    b.t(282, 242, f"Hülle Alublech, Tür oben Alu → PE Blatt {REG.get('bl_pe', '?').split('.')[0]}.", 6.2)
    b.fertig()


def blatt_einspeisung(pdf):
    b = Blatt(pdf, 3, "Einspeisung 230 V, Schutz, PE-Konzept", netz=True)
    b.reg("bl_pe", 300)
    xL, xN, xP = 40, 52, 64
    b.t(20, 27, "Netz 230 V / 50 Hz, Steckdose 16 A (bauseits)", 6.8, w="bold")
    b.t(20, 31, "-W01 3G1,5 mm², Kupplung C19*, Länge nach Aufstellort", 6.3)
    for x, k, n in ((xL, "L", "L"), (xN, "N", "N"), (xP, "PE", "PE")):
        b.t(x, 36, n, 6.5, ha="center", c=COL[k], w="bold")
    b.ln([(xL, 39), (xL, 50)], "L"); b.ln([(xN, 39), (xN, 50)], "N"); b.pe([(xP, 39), (xP, 50)])
    for x in (xL, xN, xP): b.steck(x, 52)
    b.box(xL - 5, 49, 2 * (xP - xL) / 2 + 10 + 12, 8, fc="none", ec="#555555", lw=0.6, ls="--")
    b.t(xP + 9, 52.5, "-X0  Gerätestecker C20 16 A (Schrankboden)", 6.5, w="bold")
    b.ln([(xL, 55), (xL, 72)], "L"); b.ln([(xN, 55), (xN, 72)], "N"); b.pe([(xP, 55), (xP, 128)])
    b.t(xL - 2, 63, "-W02 2,5 mm² BK", 6, ha="right", c=COL["L"]); b.t(xL - 2, 67, "BU / GNYE", 6, ha="right")
    # F1 FI/LS
    b.box(xL - 8, 72, 30, 30, fc="none", ec="black", lw=0.6, ls="--")
    b.schl(xL, 82, "L"); b.schl(xN, 82, "N")
    b.ln([(xL - 2.4, 79.7), (xN - 2.4, 79.7)], "K", 0.5, ls=(0, (2, 1)))
    b.ln([(xL, 87), (xL, 97)], "L"); b.ln([(xN, 87), (xN, 97)], "N")
    b.ax.add_patch(__import__("matplotlib").patches.Ellipse(((xL + xN) / 2, 92.5), 18, 4, fill=False, ec="black", lw=0.7, zorder=5))
    b.t(xL - 6.5, 89, "IΔ", 6.5)
    b.t(xL - 1.2, 75.5, "1", 6, ha="right"); b.t(xL - 1.2, 99.3, "2", 6, ha="right"); b.t(xN + 1.2, 75.5, "N", 6); b.t(xN + 1.2, 99.3, "N", 6)
    b.t(xP + 9, 78, "-F1  FI/LS-Schalter B16, IΔn 30 mA, Typ A, 1P+N", 6.5, w="bold")
    b.t(xP + 9, 82, "Hager ADS916D, 2 TE, zugleich Hauptschalter", 6.3)
    b.t(xP + 9, 86, "Trenneigenschaft / abschließbar: prüfen (E-Fachkraft)", 6.3, c=COL["ROT"])
    b.t(xP + 9, 90, "nicht über Not-Halt (Netz bleibt an)", 6.3)
    b.ln([(xL, 102), (xL, 112), (190, 112)], "L"); b.ln([(xN, 102), (xN, 118), (190, 118)], "N")
    b.dot(xL, 112, "L")
    b.reg("F1_3", xL); b.xref(190, 112, f"L nach -F1:2  → {rf('L_4')}", k="L"); b.xref(190, 118, f"N  → {rf('N_4')}", k="N")
    b.t(80, 110, "L-Verteilung ab -F1:2 (keine L-Klemme)*", 6.1, c=COL["L"], bg="white")
    b.t(80, 116, "N über -X1:N1…N3", 6.1, c=COL["N"], bg="white")
    # X1 PE Klemmen
    b.t(68, 134, "-X1  Schutzleiterklemmen UT 4-PE (4 Stück) und Erdungsbolzen M6", 6.8, w="bold")
    xs = [30 + i * 21 for i in range(8)]
    b.pe([(xP, 128), (xP, 142), (xs[0], 142), (xs[-1], 142)])
    b.dot(xP, 142, "PE")
    zi = [("PE1", "-X0 PE\nNetz"), ("PE2", "-T1 PE\nNetzteil"), ("PE3", "Bettplatte\n-E1 (Alu)"), ("PE4", "ZEP\nRahmen →"),
          ("Bolzen", "-X2.1…2.3\nSteckdosen"), ("Bolzen", "-E2 PE*\nPanda B."), ("Bolzen", "Schrank,\nDeckel"), ("Bolzen", "Schirm-\nschiene*")]
    for x, (n, t_) in zip(xs, zi):
        if x not in (xs[0], xs[-1]): b.dot(x, 142, "PE")
        b.pe([(x, 142), (x, 156)]); b.kl(x, 150)
        if n == "PE4": b.reg("PE4", x); b.t(x + 1.6, 147.2, n, 6, w="bold")
        b.masse(x, 156)
        for i, z in enumerate(t_.split("\n")): b.t(x, 164 + i * 2.8, z, 6, ha="center")
    b.t(20, 174, "Querschnitte Schutzleiter (DIN VDE 0100-540): im Netzkabel wie Außenleiter (1,5 mm²);", 6.3)
    b.t(20, 178, "Schutz-/Potentialausgleichsleiter einzeln verlegt ≥ 2,5 mm² mit mech. Schutz, sonst ≥ 4 mm² Cu*.", 6.3)
    b.note(18, 184, 182, [
        "Fehlerschutz durch automatische Abschaltung: -F1 (B16 + 30 mA). Alle leitfähigen, berührbaren Teile, die im Fehlerfall Spannung annehmen können, sind mit PE verbunden.",
        "Alu-Profile (eloxiert) und Alu-Bleche: Eloxal / Pulver isoliert. Kontakt über Kontaktscheiben / Zahnscheiben oder geschraubte Erdungslaschen auf blanker Stelle*.",
        "Türen: Erdungsband (Cu-Flachlitze, ≥ 4 mm²*) über die Scharnierseite; Scharnierstifte gelten nicht als Schutzleiter.",
        "Messung: Schutzleiterwiderstand je Punkt gegen -X1:PE1 (Richtwert ≤ 0,3 Ω), Prüfliste 6.1.",
        "PELV*: 0 V der 24-V-Seite an einer Stelle (-X3:14 → -X1) mit PE verbunden – Entscheidung der Elektrofachkraft (Annahme A12)."],
        titel="PE-Konzept (Annahme A10, A11)")
    # rechte Haelfte: Potentialausgleich
    b.t(212, 27, "Potentialausgleich Rahmen und Hülle v24 (Alublech)", 7.5, w="bold", c="#0F4C5C")
    b.t(212, 31.5, "ausgehend von -X1:PE4 → zentraler Erdungspunkt ZEP am Rahmen (Grundrahmen hinten rechts*, nahe Schrank)", 6.3)
    b.t(212, 44.5, f"von -X1:PE4 ({rf('PE4')})", 6, c="#0F4C5C", st="italic")
    tx = 232
    b.pe([(212, 40), (tx, 40), (tx, 50 + 12 * 14.4)])
    b.ax.add_patch(Rectangle((tx - 3, 38), 6, 4, fc=COL["PE"], ec="none", zorder=6)); b.t(tx + 4, 36.5, "ZEP*", 6.5, w="bold", c=COL["PE"])
    zw = [
        ("Rahmen Strebenprofil 40×40 (eloxiert), 3 Türme 40×80, Mittelring, Dachring", "Kontaktscheiben an Stoßstellen* (Verbinder PA-CF isolieren!)"),
        ("Seitenwände oben links / rechts, Alublech 2", "je Blech 1 Erdungslasche M5* an Profil"),
        ("Rückwand unten und oben, Alublech 2", "je Blech 1 Erdungslasche M5*"),
        ("Dachblech hinten, Alublech 2 (CPAP, Federzug, Motoren darunter)", "Erdungslasche* + Motorgehäuse über Laterne"),
        ("Trägerblech vorn unter den ACE, Alublech 3 (neu)", "Erdungslasche M5*"),
        ("Bodenblech, Alublech 2", "Erdungslasche*"),
        ("Grundplatte der Stationen, Konsole Panda Breath, Alu", "über Schrauben am Bodenblech*"),
        ("Tür oben, Alublech 2", "Erdungsband über Scharnierseite → Frontpfosten"),
        ("Tür unten: PC 6 (Isolierstoff); Griff, Verschlüsse, Scharniere metallisch", "Erdungsband nur bei berührbaren Metallteilen*"),
        ("Filterkasten Alu 1,5 (Lüfter -M8, Servo -M9)", "über Schrauben an der Rückwand + Leiter zum Bolzen*"),
        ("Schaltschrank Alu 2, Rückwand blank, + Deckel 1,5", "Erdungsbolzen M6; Deckel mit Erdungsband*"),
        ("Bettplatte Alu-Guss Ø 440 (Heizmatte 230 V darunter)", "direkt -X1:PE3 über -W04, eigene Schraube M5"),
        ("Motoren -M1…-M3 / Linearführungen / Riemenscheiben", "über Rahmen; Motorschirm einseitig Schrank"),
        ("Seitenscheiben unten PC 5, Tür unten PC, ACE-Gehäuse", "Isolierstoff, kein PE"),
    ]
    for i, (a, c) in enumerate(zw):
        yy = 50 + i * 14.4
        last = i == len(zw) - 1
        if not last:
            b.pe([(tx, yy), (tx + 14, yy)]); b.dot(tx, yy, "PE"); b.masse(tx + 14, yy)
        else:
            pass
        b.t(tx + 20, yy - 1.5, a, 6.3, w="bold" if "NEU" in a else "normal")
        b.t(tx + 20, yy + 2.2, "→ " + c, 6.1, c="#555555")
    b.fertig()


def blatt_leistung(pdf):
    b = Blatt(pdf, 4, "Leistung 230 V: Netzteil, Steckdosen, Bettheizung, Kammerheizer", netz=True)
    yL, yN, yP = 30, 222, 229
    b.reg("L_4", 20); b.reg("N_4", 20); b.reg("bl_230", 240)
    b.bus(yL, 18, 405, "L", "L (nach -F1:2)", lx=20); b.xrefv(18, yL, "", "u", k="L")
    b.t(18, yL + 4.5, f"von {rf('F1_3')}", 6, c="#0F4C5C", st="italic")
    b.bus(yN, 18, 405, "N", "N (-X1:N1…N3)", lx=20)
    b.pe([(18, yP), (405, yP)]); b.t(20, yP - 1.9, "PE (-X1)", 6.3, c=COL["PE"], w="bold", bg="white")
    # --- T1
    x = 30
    b.ln([(x, yL), (x, 62)], "L"); b.dot(x, yL, "L")
    b.ln([(x + 8, yN), (x + 8, 92)], "N"); b.dot(x + 8, yN, "N"); b.kl(x + 8, 150, "-X1:N1", "r")
    b.pe([(x + 16, yP), (x + 16, 92)]); b.dot(x + 16, yP, "PE"); b.kl(x + 16, 180, "-X1:PE2", "r")
    b.geraet(x - 6, 62, 30, 30, "-T1", ["Mean Well", "HRPG-600-24", "24 V / 648 W", "PFC", "L    N    PE"], fc="#FBEEE6", fs=5.9)
    b.ln([(x + 24, 70), (x + 30, 70)], "P24"); b.xref(x + 30, 70, f"+V {rf('T1_5')}", k="P24")
    b.ln([(x + 24, 84), (x + 30, 84)], "GND"); b.xref(x + 30, 84, f"−V {rf('T1_5')}", k="GND")
    b.reg("T1_4", x)
    # --- Steckdosen
    for i, (bmk, wer, wo) in enumerate([("-X2.1", "-A1 Mini-PC", "Netzteil im PC"), ("-X2.2", "-A6 ACE 1", "330 W"), ("-X2.3", "-A7 ACE 2", "330 W")]):
        x = 80 + i * 36
        b.ln([(x, yL), (x, 62)], "L"); b.dot(x, yL, "L")
        b.ln([(x + 7, yN), (x + 7, 92)], "N"); b.dot(x + 7, yN, "N")
        b.pe([(x + 14, yP), (x + 14, 92)]); b.dot(x + 14, yP, "PE")
        b.geraet(x - 5, 62, 26, 30, bmk, ["Steckdose 16 A", "→ Stecker", wer, wo], fc="#FBEEE6", bfs=6.8, fs=5.9)
    b.kl(87, 150, "-X1:N2", "r"); b.kl(94, 180, "PE-Bolzen", "r")
    # --- Bett: -K1 1-2 -> -F9 -> -K2 -> -F5 -> -E1
    x = 222
    b.ln([(x, yL), (x, 42)], "L"); b.dot(x, yL, "L")
    b.kontakt(x, 47, "S", "-K1", "1", "2", f"Schütz, Spule {rf('K1A1')}")
    b.reg("K1_12", x)
    b.ln([(x, 52), (x, 56)], "L"); b.sich(x, 61, "L"); b.t(x + 3.2, 59.5, "-F9  FF 6,3 A", 6.8, w="bold"); b.t(x + 3.2, 63, "UK 5-HESI, schützt -K2", 6)
    b.ln([(x, 66), (x, 79)], "L")
    b.box(x - 6, 72, 12, 24, fc="#FBEEE6"); b.schl(x, 84, "L"); b.ln([(x, 89), (x, 101)], "L")
    b.t(x - 1.4, 75, "1/L1", 6, ha="right"); b.t(x - 1.4, 94, "2/T1", 6, ha="right")
    b.t(x + 8, 77, "-K2", 6.8, w="bold"); b.t(x + 8, 80.5, "Carlo Gavazzi RS1A23D25", 6); b.t(x + 8, 83.8, "25 A, Nullpunkt, 3–32 V DC", 6); b.t(x + 8, 87.1, "flach auf der Schrankrückwand", 6)
    b.ln([(x - 6, 84), (x - 22, 84)], "SIG"); b.t(x - 22, 81.8, "A1+ / A2−", 6, c=COL["SIG"])
    b.xref(x - 22, 84, f"-A3 HB PA1 {rf('HB')}", ri="l", k="SIG")
    b.t(x + 8, 97, "-W04 SiHF-J 3G1,5 mm², durch die", 6.1); b.t(x + 8, 100.3, "Tülle in der Rückwand zum Bett", 6.1)
    b.rahmen(x - 14, 104, 70, 46, "Bettplatte Ø 440", c="#555555", fs=6)
    b.ln([(x, 101), (x, 109)], "L"); b.sich(x, 114, "L"); b.ln([(x, 119), (x, 124)], "L")
    b.box(x - 9.5, 112.2, 3.2, 3.6, fc="white", z=5); b.t(x - 7.9, 114, "ϑ", 6, ha="center"); b.ln([(x - 6.3, 114), (x - 1.4, 114)], "K", 0.6, ls=(0, (2, 1)))
    b.t(x + 5, 111, "-F5  Thermosicherung 152 °C", 6.8, w="bold"); b.t(x + 5, 114.4, "einmalig, letzte Stufe (EN 60691)", 6)
    b.heiz(x, 132, "L"); b.ln([(x, 138), (x, 140)], "N")
    b.t(x + 5, 126, "-E1  Heizmatte Ø 400", 6.8, w="bold"); b.t(x + 5, 129.5, "230 V, 850 W, 3,7 A, 62 Ω", 6); b.t(x + 5, 132.8, "ein Heizkreis, Fühler -R1", 6)
    b.t(x + 5, 136.1, f"-F7 130 °C → {rf('F7')}", 6, c="#0F4C5C", st="italic")
    b.ln([(x, 140), (x, yN)], "N"); b.dot(x, yN, "N"); b.kl(x, 165, "-X1:N3", "r")
    b.pe([(x + 40, yP), (x + 40, 150)]); b.dot(x + 40, yP, "PE"); b.masse(x + 40, 145.5)
    b.kl(x + 40, 180, "-X1:PE3", "r"); b.t(x + 42, 156, "Bettplatte (Alu)", 6, c=COL["PE"])
    # --- Kammerheizer
    x = 340
    b.ln([(x, yL), (x, 47)], "L"); b.dot(x, yL, "L")
    b.kontakt(x, 52, "S", "-K1", "3", "4", f"Spule {rf('K1A1')}")
    b.reg("K1_34", x)
    b.ln([(x, 57), (x, 72)], "L"); b.sich(x, 77, "L"); b.t(x + 3.2, 75.5, "-F6", 6.8, w="bold"); b.t(x + 3.2, 79, "UK 5-HESI, T 2 A", 6)
    b.ln([(x, 82), (x, 98)], "L"); b.steck(x, 100); b.ln([(x, 102), (x, 119)], "L")
    b.t(x + 3.2, 92, "-W05 Netzleitung am Gerät", 6); b.t(x + 3.2, 95.5, "3 × 0,75, 1,1 m; C7/C8?", 6)
    b.box(x - 8, 112, 50, 30, fc="#FBEEE6")
    b.heiz(x, 127, "L"); b.motor(x + 20, 127, r=4.5)
    b.t(x + 28, 116, "-E2", 7, w="bold"); b.t(x + 4, 139.5, "Panda Breath: PTC, 2 Lüfter, WLAN", 5.9)
    b.t(x + 2, 145, "300 W (Betrieb 330 W), Leitung 1,1 m reicht", 6)
    b.ln([(x, 135), (x, yN)], "N"); b.dot(x, yN, "N"); b.kl(x, 170, "-X1:N3", "r")
    b.pe([(x + 36, yP), (x + 36, 142)]); b.dot(x + 36, yP, "PE"); b.kl(x + 36, 180, "PE-Bolzen", "l")
    b.t(x + 38, 160, "PE*:", 6, c=COL["ROT"]); b.t(x + 38, 163.5, "Schutz-", 6, c=COL["ROT"]); b.t(x + 38, 167, "klasse?", 6, c=COL["ROT"])
    # K1-Hinweis
    b.note(271, 188, 64, [f"-K1 5-6 schaltet +24V-S ({rf('K1_56')}), 7-8 Selbsthaltung* ({rf('K1_78')}), Spule A1-A2 im Sicherheitskreis ({rf('K1A1')}). Ohne Bedienteil an -X10 zieht -K1 nicht an."], titel="Kontakte -K1 (Finder 22.34, 4 S, 25 A)")
    b.note(18, 236, 387, [
        "Leistungsbilanz (E13): Bett 850 W + Kammerheizer 330 W + -T1 736 W Aufnahme bei Volllast + 2 × ACE 330 W + Mini-PC 36 W = 2612 W = 11,4 A an -F1 B16, nur beim Aufheizen, danach höchstens rund 2040 W. Zuleitung 3G1,5 mm².",
        "Querschnitte 230 V: 2,5 mm² H07V2-K von -X0 bis -T1, -X2, -F9 und -F6 (A27); 1,5 mm² erst hinter -F9, Panda-Leitung 0,75 mm² nur hinter -F6 T 2 A. Übertemperatur Bett: -F7 (130 °C) schaltet -K1 ab, -F5 (152 °C) trennt den Heizkreis, beides ohne Software. Leiterzahl je Klemme an -F1:2 / -K1 prüfen (E7).",
        "-T1 (-W03) und die Steckdosen -X2.1…2.3 (-W06: Mini-PC, ACE 1, ACE 2) hängen NICHT am Not-Halt (Plan 08.12., Prüfliste 1.8): Klipper bleibt erreichbar."],
        fc="#F4F6F7", ec="#9AA5AD")
    b.fertig()


def blatt_24v(pdf):
    b = Blatt(pdf, 5, "Kleinspannung 24 V DC: Netzteil, Absicherung, Verteilung -X3")
    b.reg("T1_5", 30); b.reg("bl_24", 200)
    b.geraet(18, 56, 34, 36, "-T1", ["HRPG-600-24", "24 V / 27 A", f"(230 V {rf('T1_4')})", "", "+V  +V  −V"], fc="#FBEEE6")
    yR, yO, yB = 116, 100, 140
    # F3 -> +24 V
    b.ln([(52, 76), (82, 76), (82, yR)], "P24"); b.sich_h(64, 76, "P24")
    b.t(58, 72.3, "-F3  T 5 A", 6.5, w="bold"); b.t(58, 80.5, "UK 5-HESI", 6)
    # F4 -> K1 5-6 -> +24V-S
    b.ln([(52, 64), (69, 64)], "P24"); b.ls_h(74, 64, "P24"); b.ln([(79, 64), (100, 64), (100, 79)], "P24")
    b.t(66, 60.3, "-F4  B20", 6.5, w="bold"); b.t(83, 67.5, "MBN120", 6)
    b.kontakt(100, 84, "S", "-K1", "5", "6", f"Spule {rf('K1A1')}")
    b.reg("K1_56", 100)
    b.ln([(100, 89), (100, yO)], "P24S")
    b.ln([(52, 86), (60, 86), (60, yB)], "GND")
    b.bus(yO, 100, 400, "P24S", None); b.t(102, yO - 1.9, "+24V-S", 6.3, c=COL["P24S"], w="bold")
    b.bus(yR, 82, 400, "P24", None); b.t(84, yR - 1.9, "+24 V", 6.3, c=COL["P24"], w="bold")
    b.bus(yB, 60, 400, "GND", None); b.t(84, yB - 1.9, "0 V", 6.3, c=COL["GND"], w="bold")
    for i, (k, z) in enumerate([("P24", "+24 V Dauer: -T1 → -F3 T 5 A → -X3:1…4, 1,5 mm² RD*; bleibt bei Not-Halt an (Board, Lüfter, Licht, Not-Halt-Kreis)."),
                               ("P24S", "+24V-S geschaltet: -T1 → -F4 B20 → -K1 5-6 → -X3:5…8, 4 mm² OG*; AUS bei Not-Halt oder ohne Bedienteil (Treiber, INDX, Bremsen*)."),
                               ("GND", "0 V: -T1 −V → -X3:9…14, 4 mm² BU dunkel*; gemeinsamer Bezug aller 24-V-Kreise.")]):
        b.ln([(120, 30 + i * 5), (132, 30 + i * 5)], k); b.t(134, 30 + i * 5, z, 6.4)
    b.t(120, 24.5, "Potentiale der Kleinspannung (PELV*, Netzteil mit sicherer Trennung)", 7, w="bold", c="#0F4C5C")
    b.t(18, 50, "-T1 Ausgang: 3 × +V, 3 × −V", 6)
    ab = [  # Klemme, Bus, Ziel, Querschnitt, Ref
        ("1", "P24", "-A3 POWER +\n(Logik, Lüfter,\nHE-Ausgänge)", "W11 1,0", "POW"),
        ("2", "P24", "-X4:7\nNot-Halt-\nKreis", "W10 0,5", "X41"),
        ("3", "P24", "-M8 Lüfter\nFilterkasten", "W37 0,25", "bl_sen"),
        ("4", "P24", "Reserve", "–", "K4"),
        ("5", "P24S", "-G1 +VDC\nTreiber A", "W26 1,5", "G1"),
        ("6", "P24S", "-G2 +VDC\n-A4 INDX\n+24 V", "W26 1,5\nW12 1,5", "G2"),
        ("7", "P24S", "-G3 +VDC\n-A3 BED-IN +*", "W26 1,5", "G3"),
        ("8", "P24S", "-K4 Brems.\n-F8 T 4 A →\n-M7 CPAP +", "0,5 / 0,75", "K4"),
        ("9", "GND", "-A3 POWER −\nBED-IN −", "W11 1,0", "POW"),
        ("10", "GND", "-G1 GND\n-A4 GND", "W26 1,5", "G1"),
        ("11", "GND", "-G2 GND", "W26 1,5", "G2"),
        ("12", "GND", "-G3 GND", "W26 1,5", "G3"),
        ("13", "GND", "-Y1…3 −*\n-M7 −*\n-X5:18", "0,5*", "K4"),
        ("14", "GND", "-K1:A2\n-X4:6\nPELV-Punkt*", "W10 0,5", "X41"),
    ]
    for i, (n, k, ziel, q, r) in enumerate(ab):
        x = 118 + i * 20.5
        y0 = {"P24": yR, "P24S": yO, "GND": yB}[k]
        b.dot(x, y0, k); b.ln([(x, y0), (x, 170)], k); b.kl(x, 160)
        if n == "2": b.reg("X3_2", x)
        b.t(x + 1.5, 156.3, f"-X3:{n}", 6, w="bold")
        b.box(x - 9.5, 170, 19, 22, fc="#F7F9FA", lw=0.5)
        for j, z in enumerate(ziel.split("\n")): b.t(x, 173.5 + j * 2.9, z, 5.9, ha="center")
        for j, z in enumerate(q.split("\n")): b.t(x, 196 + j * 2.9, z, 5.9, ha="center", c="#555555")
        b.t(x, 204 + (2.9 if "\n" in q else 0), rf(r), 6, ha="center", c="#0F4C5C", st="italic")
    b.t(108, 160, "-X3*", 7, ha="right", w="bold")
    b.t(108, 196, "mm²", 6, ha="right", c="#555555")
    # PELV
    b.ln([(60, yB), (60, 200)], "GND"); b.dot(60, yB, "GND")
    b.pe([(60, 206), (60, 214)]); b.t(62, 203, "PELV-Brücke* (A12)", 6, c=COL["ROT"])
    b.ln([(58, 200), (62, 200)], "K", 0.6); b.ln([(58, 206), (62, 206)], "K", 0.6); b.t(64, 208, "lösbar, nur nach Entscheidung", 6)
    b.t(64, 214, f"→ -X1:PE ({rf('PE4')})", 6, c="#0F4C5C", st="italic")
    b.note(18, 222, 387, [
        "Antriebe 24 V gezeichnet (einziges Netzteil -T1). Entschieden: Antriebe bleiben bei 24 V.",
        "-F4 B20 (Hager MBN120, laut Shop DC bis 60 V): DC-Eignung und Auslösung am HRPG-600 (Kurzschlussstrom begrenzt, ca. 27 A + Reserve) prüfen (E5). -K1 5-6: laut Händler 25 A bei 30 V DC, Einschaltstrom prüfen (E4).",
        "Reihenfolge -F4 → -K1 5-6 nach Kabelliste W08 vom 08.12. (A3). -A3 MOTOR-POWER bleibt frei (Treiber extern, A9). Aderfarben RD/OG/BU nach Klemmenfarben CAD (A19)."],
        fc="#F4F6F7", ec="#9AA5AD")
    b.fertig()


def blatt_sicherheit(pdf):
    b = Blatt(pdf, 6, "Sicherheitskreis: Not-Halt mobil (M12), Start, Selbsthaltung -K1, Meldungen")
    b.reg("bl_si", 100)
    yP, y0 = 30, 255
    b.ln([(20, yP), (60, yP)], "P24"); b.reg("X41", 45); b.t(22, yP - 2, f"+24 V Dauer von -X3:2 ({rf('X3_2')})", 6.3, c=COL["P24"], w="bold")
    b.bus(y0, 20, 300, "GND", None); b.t(22, y0 - 2, f"0 V von -X3:14 ({rf('X3_2')})", 6.3, c=COL["GND"], w="bold")
    xa, xb, xc, xd = 45, 95, 140, 185
    # Pfad a: S1 Oeffner
    b.dot(20, yP, "P24"); b.ln([(20, yP), (20, 45)], "P24"); b.kl(20, 36, "-X4:7", "r")
    b.kontakt(20, 50, "O", "-F7", "", "", "Bett 130 °C\n-W46", bet=None, k="P24"); b.reg("F7", 20)
    b.box(13, 48.2, 3.2, 3.6, fc="white", z=5); b.t(14.6, 50, "ϑ", 6, ha="center"); b.ln([(16.2, 50), (18.8, 50)], "K", 0.6, ls=(0, (2, 1)))
    b.ln([(20, 55), (20, 66), (34, 66), (34, 40), (xa, 40), (xa, 52)], "P24"); b.kl(20, 61, "-X4:8", "r"); b.kl(xa, 46, "-X4:1", "r")
    b.steck(xa, 54, "-X10:1  WH*", "r"); b.ln([(xa, 56.5), (xa, 75)], "P24")
    b.rahmen(xa - 14, 69, 54, 40, "Bedienteil", c=COL["ROT"], fs=6)
    b.kontakt(xa, 80, "O", "-S1", "11", "12", "Not-Halt, Öffner\nM22-PV/K11\nPilz 38, rastend", bet="pilz", k="P24")
    b.ln([(xa, 85), (xa, 111.8)], "P24"); b.steck(xa, 114, "-X10:2  BN*", "r"); b.ln([(xa, 116.5), (xa, 136)], "P24"); b.kl(xa, 126, "-X4:2", "r")
    b.ln([(xa, 136), (xc, 136)], "P24"); b.dot(xa, 136, "P24"); b.dot(xb, 136, "P24")
    # Pfad b: S2 Start
    b.ln([(xb, 136), (xb, 151.8)], "P24"); b.kl(xb, 144, "-X4:3", "r")
    b.steck(xb, 154, "-X10:5  GY*", "r"); b.ln([(xb, 156.5), (xb, 175)], "P24")
    b.rahmen(xb - 20, 160, 42, 46, "Bedienteil", c=COL["ROT"], fs=6)
    b.kontakt(xb, 180, "S", "-S2", "13", "14", "Start grün\nM22-D-G\n+ M22-AK10", bet="taster", k="P24")
    b.ln([(xb, 185), (xb, 209.8)], "P24"); b.steck(xb, 212, "-X10:6  PK*", "r"); b.ln([(xb, 214.5), (xb, 230)], "P24"); b.kl(xb, 222, "-X4:4", "r")
    b.ln([(xb, 230), (xd, 230)], "P24"); b.dot(xb, 230, "P24"); b.dot(xc, 230, "P24")
    # Pfad c: Selbsthaltung
    b.ln([(xc, 136), (xc, 175)], "P24"); b.kontakt(xc, 180, "S", "-K1", "7*", "8*", "Selbst-\nhaltung (A2)", k="P24"); b.ln([(xc, 185), (xc, 230)], "P24")
    b.reg("K1_78", xc)
    # Pfad d: Spule
    b.ln([(xd, 230), (xd, 235)], "P24"); b.spule(xd, 240); b.ln([(xd, 245), (xd, y0)], "GND"); b.dot(xd, y0, "GND")
    b.t(xd - 5, 236, "A1", 6, ha="right"); b.t(xd - 5, 244, "A2", 6, ha="right"); b.t(xd + 5, 240, "-K1", 7, w="bold")
    b.reg("K1A1", xd)
    sp_ = [("1-2", "Bett -E1", rf("K1_12")), ("3-4", "Kammerheizer -E2", rf("K1_34")), ("5-6", "+24V-S", rf("K1_56")), ("7-8*", "Selbsthaltung", rf("K1_78"))]
    b.t(196, 226, "Kontaktspiegel -K1", 6, w="bold")
    for i, (n, w_, r) in enumerate(sp_):
        b.t(198, 230 + i * 3.2, n, 6); b.t(207, 230 + i * 3.2, w_, 6); b.t(236, 230 + i * 3.2, r, 6, c="#0F4C5C", st="italic")
        b.ln([(206, 228.6 + i * 3.2), (210, 228.6 + i * 3.2), (208, 231.4 + i * 3.2)], "K", 0.5) if False else None
    b.note(18, 236, 150, [f"-F7 am Bett öffnet bei 130 °C ± 5: -K1 fällt ab und bleibt aus, bis die Platte unter rund 110 °C ist und jemand Start drückt. Zweite Stufe -F5 im Laststromkreis ({rf('K1_12')}). Kammerheizer: geräteeigener Schutz*. Treiber-Alarm und Tür: nur Meldung an Klipper."], fs=6)
    # Pfad e: Meldung
    xe = 255
    b.t(xe - 12, 34, f"-A8 gpio8* (Pull-up) {rf('MELD')}", 6, c=COL["ROT"])
    b.ln([(xe, 38), (xe, 52)], "SEN"); b.kl(xe, 46, "-X4:5", "r"); b.steck(xe, 54, "-X10:3  GN*", "r"); b.ln([(xe, 56.5), (xe, 80)], "SEN")
    b.rahmen(xe - 20, 62, 44, 46, "Bedienteil", c=COL["ROT"], fs=6)
    b.kontakt(xe, 85, "S", "-S1", "23", "24", "Meldung\nSchließer", bet="pilz", k="SEN")
    b.ln([(xe, 90), (xe, 111.8)], "SEN"); b.steck(xe, 114, "-X10:4  YE*", "r"); b.ln([(xe, 116.5), (xe, y0)], "GND"); b.kl(xe, 126, "-X4:6", "r"); b.dot(xe, y0, "GND")
    b.t(xe + 4, 136, "-X10:7 BU*, :8 RD*", 6); b.t(xe + 4, 139.5, "frei (isoliert)", 6)
    b.t(xe + 4, 143.5, "kein Brückenstecker", 6, c=COL["ROT"], w="bold")
    b.note(xe + 4, 148, 44, ["Abgezogenes Bedienteil: Kontakt 23-24 offen wie „nicht betätigt“ – Klipper erkennt das Abziehen über diesen Kontakt nicht (K1 fällt aber ab). Prüfen (E3)."], fs=6)
    # Pfad f: Tuerkontakte
    xf = 318
    b.t(xf - 6, 34, f"-A3 STOP6 PG14 ^ {rf('PG14')}", 6, c="#0F4C5C")
    b.ln([(xf, 38), (xf, 75)], "SEN"); b.kl(xf, 46, "-X5:15", "r")
    b.kontakt(xf, 80, "S", "-B7", "", "", "Türkontakt unten\nReed, Magnet", bet="magnet", k="SEN")
    b.ln([(xf, 85), (xf, 115)], "SEN"); b.t(xf + 3, 100, "-W31 2 × 0,25", 6)
    b.kontakt(xf, 120, "S", "-B8", "", "", "Türkontakt oben\nin Reihe", bet="magnet", k="SEN")
    b.ln([(xf, 125), (xf, 150)], "SEN"); b.kl(xf, 140, "-X5:16", "r"); b.gnd(xf, 150, "GND -A3")
    b.t(xf - 6, 160, "gezeichnet: Tür geschlossen", 6); b.t(xf - 6, 163.5, "= Kontakt geschlossen*", 6)
    b.t(xf - 6, 167, "nur Meldung / Pause", 6, c=COL["ROT"])
    # Pfad g: Treiber-Alarm
    for i, (g, pin, st) in enumerate([("-G1", "PG11", "STOP3"), ("-G2", "PG12", "STOP4"), ("-G3", "PG13", "STOP5")]):
        x = 352 + i * 19
        b.t(x - 2, 34 + (i % 2) * 0, "", 6)
        b.t(x, 38 + i * 4.5 if False else 38, pin, 6, ha="center", c="#0F4C5C", w="bold")
        b.ln([(x, 41), (x, 75)], "SEN"); b.kontakt(x, 80, "S", g, "ALM+", "ALM−", None, k="SEN")
        b.ln([(x, 85), (x, 100)], "SEN"); b.gnd(x, 100, None)
    b.t(352, 112, "Treiber-Alarm (Optokoppler-", 6); b.t(352, 115.5, "Ausgang), ^!PG11…13, -W25.1…3", 6)
    b.t(352, 119, f"STOP3…5, Treiber {rf('G1')}", 6, c="#0F4C5C", st="italic")
    b.t(352, 122.5, "nie 24 V an MCU-Pin (ANS)", 6, c=COL["ROT"])
    b.note(300, 180, 105, [
        "Not-Halt einkanalig, Stopp-Kategorie 0 über -K1 (Installationsschütz, kein Sicherheitsrelais, keine Rückführung). Bewertung nach EN ISO 13849-1 / EN ISO 13850 durch die Elektrofachkraft (E3).",
        "M12-Aderfarben WH, BN, GN, YE, GY, PK, BU, RD nach üblicher Belegung (A14), Kontaktnummern Eaton am Gerät prüfen (A4)."], fs=6)
    b.fertig()


def blatt_wirkung(pdf):
    b = Blatt(pdf, 7, "Sicherheitskreis: Was schaltet was ab")
    b.reg("bl_wirk", 200)
    kopf = ["Auslöser", "-K1", "Bett -E1", "Kammer-heizer -E2", "+24V-S: Treiber -G, INDX -A4, Bremsen*", "+24 V Dauer: Board -A3, Lüfter, Licht", "Steckdosen -X2: Mini-PC, ACE", "Meldung an Klipper", "Bemerkung / Quelle"]
    AUS, AN = "AUS", "an"
    z = [
        ("Not-Halt -S1 gedrückt", "fällt ab", AUS, AUS, "AUS, Bremsen fallen ein*", AN, AN, "-S1 23-24 → -A8 gpio8*", "Faktenblatt Nr. 5; PL 1.x"),
        ("Bedienteil abgezogen (-X10 offen)", "fällt ab / zieht nicht an", AUS, AUS, AUS, AN, AN, "keine (23-24 offen)", "kein Brückenstecker; Abziehen = wie Not-Halt"),
        ("Start -S2 (S1 entriegelt, Bedienteil gesteckt)", "zieht an, hält über 7-8*", "frei (SSR)", "frei", "an", AN, AN, "–", "Selbsthaltung; Wiederanlauf nur mit Start"),
        ("Netzausfall und Wiederkehr", "fällt ab, bleibt aus", AUS, AUS, AUS, "Neustart", "Neustart", "Neustart Klipper", "kein selbsttätiger Wiederanlauf"),
        ("-F1 FI/LS löst aus", "fällt ab", AUS, AUS, AUS, AUS, AUS, "–", "alles spannungslos"),
        ("-F3 T 5 A löst aus", "fällt ab (Kreis ohne 24 V)", AUS, AUS, AUS, AUS, AN, "MCU weg (Klipper-Fehler)", "Not-Halt-Kreis hängt an -F3"),
        ("-F4 B20 löst aus", "bleibt an", "an*", "an", AUS, AN, AN, "ALM / INDX-Fehler*", "BED-IN aus +24V-S* → SSR-Steuerung aus (A8)"),
        ("-F6 T 2 A löst aus", "bleibt an", "an", AUS, "an", AN, AN, "keine (Panda WLAN)", "Kammertemperatur sinkt"),
        ("-F7 Bett über 130 °C (Stufe 1)", "fällt ab, bleibt aus", AUS, AUS, "AUS, Bremsen fallen ein*", AN, AN, "ALM, Heizfehler", "neu; wieder an nur mit Start nach dem Abkühlen"),
        ("-F5 Bett über 152 °C (Stufe 2)", "bleibt an", AUS, "an", "an", AN, AN, "Heizfehler (verify_heater)", "einmalig, wirkt auch bei verklebtem -K1"),
        ("-F9 FF 6,3 A löst aus", "bleibt an", AUS, "an", "an", AN, AN, "Heizfehler (verify_heater)", "Kurzschluss an Bett oder Leitung"),
        ("Tür unten -B7 oder Tür oben -B8 offen", "bleibt an", "an", "an", "an", AN, AN, "PG14 → Pause", "nur Meldung, keine Hardware-Abschaltung"),
        ("Treiber-Alarm ALM -G1…-G3", "bleibt an", "an", "an", "an", AN, AN, "PG11…13 → Pause", "Prüfliste 3.6"),
        ("Klipper-Shutdown / MCU-Fehler", "bleibt an", "SSR aus (HB low)", "an (eigene Regelung)", "an, ENA* / Haltemoment", AN, AN, "–", "Software; Hardware unverändert"),
    ]
    y, rest = b.tab(15, 26, [52, 30, 28, 28, 46, 40, 36, 44, 86], kopf, z, fs=6.7, lh=2.8, ymax=200)
    b.note(15, y + 5, 390, [
        "Lesart: „AUS“ = spannungslos durch Hardware. Alles andere wird von Klipper (Software) behandelt und ist kein Sicherheitskreis.",
        "Not-Halt wirkt über -K1 auf: Bett (-K1 1-2), Kammerheizer (-K1 3-4) und +24V-S (-K1 5-6: Treiber, INDX Link Board / Smart Head, Bremsen*, CPAP*). Board, Lüfter, Licht, Mini-PC und ACE bleiben an, damit Klipper den Zustand melden kann (Plan 08.12., Prüfliste 1.8).",
        "Haltebremsen (Federkraft) fallen bei Spannungsausfall ein: die Türme halten den Kopf (kein Absacken, JETZT3). Ansteuerung -K4* ist Annahme (A6).",
        "Thermoschutz Bett: -F7 über -K1, -F5 im Laststromkreis, beide unabhängig von der Software; Panda Breath mit geräteeigenem Schutz (Herstellerangabe prüfen*); Kammer ≤ 60 °C über Klipper."], fs=6.8, titel="Hinweise")
    m12_bild(b, 60, 226)
    b.t(110, 205, "Belegung M12 8-polig A-kodiert (-X10 Schrank ↔ -W40 ↔ Bedienteil)", 7.5, w="bold", c="#0F4C5C")
    b.tab(110, 208, [14, 18, 90, 50, 40], ["Stift", "Ader*", "Funktion", "Bedienteil", "Schrank"], M12, fs=6.8, ymax=268)
    b.fertig()


def m12_bild(b, cx, cy, r=18):
    """Steckgesicht M12 8-polig A-kodiert (Buchse -X10, Blick auf die Steckseite): 7 Kontakte im Kreis, 8 in der Mitte."""
    import math
    b.ax.add_patch(Circle((cx, cy), r, fc="#F4F6F7", ec="black", lw=0.9, zorder=3))
    b.ax.add_patch(Rectangle((cx - 1.6, cy - r - 1.2), 3.2, 3.2, fc="white", ec="black", lw=0.7, zorder=4))
    fkt = {1: "NH", 2: "NH", 3: "M", 4: "M", 5: "St", 6: "St", 7: "–", 8: "–"}
    for n in range(1, 8):
        a = math.radians(-90 - (n - 1) * (360 / 7) + 360 / 14)
        x, y = cx + 0.62 * r * math.cos(a), cy + 0.62 * r * math.sin(a)
        b.ax.add_patch(Circle((x, y), 2.4, fc="white", ec="black", lw=0.7, zorder=5)); b.t(x, y, str(n), 6.5, ha="center", w="bold")
    b.ax.add_patch(Circle((cx, cy), 2.4, fc="white", ec="black", lw=0.7, zorder=5)); b.t(cx, cy, "8", 6.5, ha="center", w="bold")
    b.t(cx, cy + r + 4, "Steckgesicht -X10 (Buchse), schematisch*", 6.2, ha="center")
    b.t(cx, cy + r + 7.5, "Lage der Stifte nach IEC 61076-2-101 prüfen", 6.2, ha="center", c="#555555")
    b.t(cx - r - 4, cy - r + 2, "NH = Not-Halt-Kreis (1-2)", 6.2, ha="right"); b.t(cx - r - 4, cy - r + 5.5, "M = Meldung (3-4)", 6.2, ha="right")
    b.t(cx - r - 4, cy - r + 9, "St = Start (5-6)", 6.2, ha="right"); b.t(cx - r - 4, cy - r + 12.5, "7, 8 frei", 6.2, ha="right")


def blatt_antriebe(pdf):
    b = Blatt(pdf, 8, "Antriebe: Treiber, NEMA 23, Geber, Bremse, Endschalter")
    b.reg("bl_an", 200)
    yO, yB = 26, 32
    b.bus(yO, 14, 405, "P24S", None); b.t(16, yO - 2, f"+24V-S ({rf('bl_24')}), 24 V", 6.2, c=COL["P24S"], w="bold")
    b.bus(yB, 14, 405, "GND", None); b.t(16, yB + 2.4, "0 V", 6.2, c=COL["GND"], w="bold")
    T = [("A", "-G1", "-M1", "-Y1", "-B1", "MOTOR0", "PF13", "PF12", "!PF14", "PG11", "STOP3", "PG6", "STOP0", "5", "10", "1", "2"),
         ("B", "-G2", "-M2", "-Y2", "-B2", "MOTOR1", "PG0", "PG1", "!PF15", "PG12", "STOP4", "PG9", "STOP1", "6", "11", "3", "4"),
         ("C", "-G3", "-M3", "-Y3", "-B3", "MOTOR2", "PF11", "PG3", "!PG5", "PG13", "STOP5", "PG10", "STOP2", "7", "12", "5", "6")]
    for i, (tu, g, m, y_, bb, mo, stp, dr, en, alm, almst, es, esst, xp, xg, k1, k2) in enumerate(T):
        x0 = 12 + i * 132
        b.reg(f"G{i+1}", x0 + 60)
        gx, gy, gw, gh = x0 + 46, 48, 44, 100
        b.box(gx, gy, gw, gh, fc="#EAF2F8")
        b.t(gx + gw / 2, gy + 25, g, 8, ha="center", w="bold"); b.t(gx + gw / 2, gy + 29, f"Turm {tu}", 6.2, ha="center")
        b.t(gx + gw / 2, gy + 33, "CL57T-V41", 6, ha="center"); b.t(gx + gw / 2, gy + 36.5, "8 A Spitze", 6, ha="center")
        b.t(gx + gw / 2, gy + 41, "DIP S3 = 5 V", 6, ha="center")
        # Versorgung
        for xx, k, yb, lab, pos in ((gx + 8, "P24S", yO, f"-X3:{xp}", "l"), (gx + 22, "GND", yB, f"-X3:{xg}", "r")):
            b.dot(xx, yb, k); b.ln([(xx, yb), (xx, gy)], k); b.kl(xx, 40, lab, pos)
        b.t(gx + 9, gy + 3, "+VDC", 5.8); b.t(gx + 23, gy + 3, "GND", 5.8)
        # Signale links
        sig = [("PUL+", f"-U1 STEP {tu} 5 V ({stp})", "SIG"), ("PUL−", "0 V (-U1 GND)", "GND"), ("DIR+", f"-U1 DIR {tu} 5 V ({dr})", "SIG"),
               ("DIR−", "0 V", "GND"), ("ENA+", f"-U1 EN {tu} ({en})*", "SIG"), ("ENA−", "0 V", "GND"),
               ("ALM+", f"-A3 {almst} {alm} (^!)", "SEN"), ("ALM−", "0 V (-A3 GND)", "GND")]
        for j, (n, src, k) in enumerate(sig):
            yy = gy + 8 + j * 7.5 if j < 6 else gy + 58 + (j - 6) * 7.5
            b.ln([(x0 + 4, yy), (gx, yy)], k); b.ax.add_patch(Rectangle((gx - 0.9, yy - 0.9), 1.8, 1.8, fc="white", ec="black", lw=0.5, zorder=7))
            b.t(gx + 2, yy, n, 5.8); b.t(x0 + 5, yy - 1.7, src, 5.8, c=COL.get(k, "black"))
        b.t(x0 + 5, gy + 48.6, "-W24 0,25 mm² verdr., geschirmt", 5.8, c="#555555")
        b.t(x0 + 5, gy + 52.4, f"-W25.{'ABC'.index(tu) + 1} 2 × 0,25, 0,4 m", 5.8, c="#555555")
        # Motor rechts
        mx, my = x0 + 116, 74
        for j, n in enumerate(["A+", "A−", "B+", "B−"]):
            yy = 64 + j * 5
            b.ln([(gx + gw, yy), (mx - 9, yy)], "MOT"); b.t(gx + gw - 1.5, yy, n, 5.8, ha="right")
        b.motor(mx, my, r=9.5, txt="M", sub="3~ / 2 Ph")
        b.ax.add_patch(__import__("matplotlib").patches.Ellipse((gx + gw + 8, 71.5), 4, 22, fill=False, ec="#555555", lw=0.6, ls="--", zorder=5))
        b.pe([(gx + gw + 8, 82.5), (gx + gw + 8, 88)]); b.masse(gx + gw + 8, 88)
        b.t(gx + gw + 11, 90, "Schirm am", 5.8); b.t(gx + gw + 11, 93, "Schrank-PE", 5.8)
        b.t(gx + gw + 2, 56, f"-W27 4 × 0,75 geschirmt", 5.8, c="#555555")
        b.t(mx - 18, 42.5, f"{m} NEMA 23 Closed Loop", 6.2, w="bold"); b.t(mx - 18, 46, "2,0 Nm, 4,5 A eingestellt", 6)
        b.t(mx - 18, 49.5, "23HS30-5004D-E1000-B280", 5.8)
        # Geber unten
        enc = ["EA+", "EA−", "EB+", "EB−", "VCC", "EGND"]
        for j, n in enumerate(enc):
            xx = gx + 3.5 + j * 7.4
            b.ln([(xx, gy + gh), (xx, 166)], "MOT"); b.t(xx, gy + gh - 2.5, n, 5.6, ha="center", rot=0)
        b.box(gx, 166, gw, 11, fc="#F7F9FA"); b.t(gx + gw / 2, 169.5, "Geber 1000 PPR im Motor", 5.9, ha="center"); b.t(gx + gw / 2, 173.5, "-W28 Kit-Kabel*", 5.9, ha="center")
        b.t(gx, 181, "Geberbelegung nach CL57T-Handbuch* (A15)", 5.6, c="#555555") if i == 0 else None
        b.ln([(gx + gw, 171.5), (mx, 171.5)], "GR", ls=(0, (3, 2))); b.ln([(mx, my + 9.5), (mx, 190)], "GR", ls=(0, (3, 2)))
        b.t(mx + 1.5, 186, f"→ {y_} unten", 5.8, c="#555555")
        # Endschalter
        ex = x0 + 18
        b.t(ex - 6, 121, f"-A3 {esst} {es} ^", 6, c="#0F4C5C")
        b.ln([(ex, 124), (ex, 147)], "SEN"); b.kl(ex, 131, f"-X5:{k1}", "r")
        b.kontakt(ex, 152, "O", bb, "", "", "D2F-01F\nÖffner", k="SEN")
        b.ln([(ex, 157), (ex, 172)], "SEN"); b.kl(ex, 166, f"-X5:{k2}", "r"); b.gnd(ex, 172, "GND -A3")
    # Bremsen
    b.t(14, 196, "Haltebremsen -Y1…-Y3 (Federkraft, hält stromlos, 2,8 Nm / 24 V) – Ansteuerung ANNAHME* (A6, Forderung aus JETZT3)", 6.8, w="bold", c=COL["ROT"])
    b.ln([(14, 193.5), (405, 193.5)], "GR", 0.4)
    xk = 64
    b.t(xk - 6, 202, "+24V-S -X3:8*", 6, c=COL["P24S"]); b.ln([(xk, 205), (xk, 216)], "P24S")
    b.kontakt(xk, 221, "S", "-K4*", "11", "14", "Koppelrelais 6 A", k="P24S")
    b.ln([(xk, 226), (xk, 232), (390, 232)], "P24S"); b.dot(xk, 232, "P24S")
    yb0 = 254
    b.ln([(90, yb0), (405, yb0)], "GND"); b.t(92, yb0 + 2.5, "0 V (-X3:13*)", 6, c=COL["GND"])
    xc = 30
    b.t(xc - 6, 202, "+24 V -A3 HE2 +", 6, c=COL["P24"]); b.ln([(xc, 205), (xc, 238)], "P24")
    b.spule(xc, 243); b.t(xc + 15, 239, "-K4*", 6.8, w="bold"); b.t(xc + 15, 242.5, "Spule A1+/A2−", 6)
    b.ln([(xc, 248), (xc, 251)], "SIG"); b.xrefv(xc, 251, "", "u", k="SIG")
    b.reg("K4", xc); b.t(xc + 3, 258.5, f"-A3 HE2 PB0* (low-side)", 6, c=COL["ROT"])
    pass
    for i, (y_, v) in enumerate([("-Y1", "-V1*"), ("-Y2", "-V2*"), ("-Y3", "-V3*")]):
        x = 12 + i * 132 + 116
        b.dot(x, 232, "P24S"); b.ln([(x, 232), (x, 238)], "P24S"); b.spule(x, 243); b.ln([(x, 248), (x, yb0)], "GND"); b.dot(x, yb0, "GND")
        b.ln([(x, 235), (x + 10, 235), (x + 10, 251), (x, 251)], "K", 0.6); b.dot(x, 235); b.dot(x, 251)
        b.diode(x + 10, 243); b.t(x + 12.5, 243, v, 6)
        b.t(x - 5, 241, y_, 6.8, ha="right", w="bold"); b.t(x - 5, 244.5, "Bremse", 6, ha="right")
    b.t(110, 202, "Freilaufdioden an jeder Bremse (Typ n. f.*). Diode verlängert die Einfallzeit der Bremse – Bremsverzug prüfen (E9).", 6)
    b.t(110, 206, "BK+ / BK− am Motorstecker, Strom je Bremse laut Datenblatt (n. f.). Leitung 2 × 0,5 mm²* (W34*) über -X5:11/12*.", 6)
    b.t(110, 210, "Klipper: Bremse lüften erst nach ENA / Haltemoment, Makros mit Tom abstimmen. Bei +24V-S AUS fällt jede Bremse sofort ein.", 6)
    b.fertig()


def blatt_steuerung(pdf):
    b = Blatt(pdf, 9, "Steuerung: BTT Octopus Pro V1.1 (-A3), Pinbelegung, Pegelwandler -U1")
    b.reg("bl_st", 200); b.reg("POW", 100); b.reg("MELD", 300); b.reg("HB", 100)
    bx, bw = 150, 112
    b.box(bx, 24, bw, 230, fc="#F4F8FB", lw=1.0)
    b.t(bx + bw / 2, 120, "-A3", 11, ha="center", w="bold")
    for i, z in enumerate(["BTT Octopus Pro V1.1", "STM32H723, Klipper-MCU", "USB an -A1", "", "im Schrank v24", "Rückwand unten,", "auf 4 Abstandsbolzen", "M3 × 8", "", "Pins nach printer.cfg", "(09.12.), ANSCHLUSS.md,", "d5x_duesen_xy.cfg"]):
        b.t(bx + bw / 2, 127 + i * 3.4, z, 6.4, ha="center", c="black")
    L = [("POWER +", "-X3:1 +24 V Dauer, -W11 1,0 mm²", "P24"), ("POWER −", "-X3:9 0 V", "GND"),
         ("BED-IN +", "-X3:7 +24V-S* (A8)", "P24S"), ("BED-IN −", "-X3:9 0 V", "GND"),
         ("MOTOR-PWR", "frei (Treiber extern, A9)", "GR"),
         ("HB  PA1", f"-K2 A1+/A2− SSR Heizbett, -W17 2 × 0,5 ({rf('K1_12')})", "SIG"),
         ("HE0  PA0", "-E4, -E5 LED Mittelring (light_cam_k1/k2*, W11)", "P24"),
         ("HE1  PA3", "frei (Toms cfg: Kammerheizer, W28)", "GR"),
         ("HE2  PB0", "-K4 Haltebremsen, -W43* (Vorschlag)", "GR"),
         ("HE3  PB11", "-E6, -E7 LED Decke (light_chamber*)", "P24"),
         ("FAN0  PA8", "-M7 CPAP-Regler PWM (Speisung A7*)", "P24"),
         ("FAN1  PE5", "-M4 Motorlüfter Turm A", "P24"), ("FAN2  PD12", "-M5 Motorlüfter Turm B", "P24"),
         ("FAN3  PD13", "-M6 Motorlüfter Turm C", "P24"), ("FAN4  PD14", "-M10 Filterlüfter Schrank", "P24"),
         ("FAN5  PD15", "-E3 LED Dock (light_station*)", "P24"), ("SERVO  PB6", "-M9 Servo Umschaltklappe (5 V, GND)", "SIG"),
         ("PT1000", "-R9 Fühler Filterkasten (MAX31865-Eingang)*", "SEN"), ("USB-C", "-A1 Mini-PC USB 1, -W15", "USB")]
    for i, (pin, ziel, k) in enumerate(L):
        y = 30 + i * 11.8
        b.ln([(104, y), (bx, y)], k, ls=(0, (3, 2)) if k == "GR" else "-")
        b.ax.add_patch(Rectangle((bx - 0.9, y - 0.9), 1.8, 1.8, fc="white", ec="black", lw=0.5, zorder=7))
        b.t(bx + 2, y, pin, 6.4, w="bold")
        for j, zz in enumerate(umbr(ziel, 84, 6.2)[:2]): b.t(102, y - 1.6 + j * 3.1 - (1.5 if len(umbr(ziel, 84, 6.2)) > 1 else 0), zz, 6.2, ha="right", c=COL["ROT"] if "offen" in zz or "prüfen" in zz else "black")
    R = [("MOTOR0 STEP PF13", "A"), ("MOTOR0 DIR PF12", "A"), ("MOTOR0 EN !PF14", "A"),
         ("MOTOR1 STEP PG0", "B"), ("MOTOR1 DIR PG1", "B"), ("MOTOR1 EN !PF15", "B"),
         ("MOTOR2 STEP PF11", "C"), ("MOTOR2 DIR PG3", "C"), ("MOTOR2 EN !PG5", "C")]
    for i, (pin, tu) in enumerate(R):
        y = 30 + i * 6.5
        b.ln([(bx + bw, y), (300, y)], "SIG"); b.ax.add_patch(Rectangle((bx + bw - 0.9, y - 0.9), 1.8, 1.8, fc="white", ec="black", lw=0.5, zorder=7))
        b.t(bx + bw - 2, y, pin, 6.2, ha="right", w="bold")
    b.box(300, 25, 34, 59, fc="#EAF2F8"); b.t(317, 30, "-U1", 7.5, ha="center", w="bold")
    for i, z in enumerate(["Pegelwandler", "3,3 → 5 V", "2 × SN74HCT245N", "(-U1.1 A/B,", "-U1.2 C)", "5 V aus Octopus", "Klemmen 16-pol.", "-W23 ein / -W24 aus"]):
        b.t(317, 35 + i * 3.4, z, 6, ha="center")
    for i, tu in enumerate("ABC"):
        y = 36.5 + i * 19.5
        b.ln([(334, y), (348, y)], "SIG"); b.xref(348, y, f"-G{i+1} PUL/DIR/ENA ({rf('G1')})", k="SIG")
    b.t(338, 92, "ENA: Software empfiehlt", 6); b.t(338, 95.4, "nicht anschließen (A16)", 6)
    R2 = [("STOP0  PG6", "-X5:1 -B1 Endschalter A, ^", "SEN"), ("STOP1  PG9", "-X5:3 -B2 Endschalter B, ^", "SEN"),
          ("STOP2  PG10", "-X5:5 -B3 Endschalter C, ^", "SEN"), ("STOP3  PG11", "-G1 ALM+, ^! (-W25.1)", "SEN"),
          ("STOP4  PG12", "-G2 ALM+, ^! (-W25.2)", "SEN"), ("STOP5  PG13", "-G3 ALM+, ^! (-W25.3)", "SEN"),
          ("STOP6  PG14", "-X5:15 Türkontakte -B7 + -B8 in Reihe, ^", "SEN"), ("STOP7  PG15", "-X5:19 -B4 Lichtschranke, ^", "SEN"),
          ("PROBE  PB7", "-X5:13 -S3 Kontakt-Pin Düsen-XY, ^", "SEN"), ("TB  PF3", "-R1 NTC Heizbett (-X5:7*)", "SEN"),
          ("T0  PF4", "frei", "GR"), ("T1  PF5", "-R2 NTC Kammer oben (-X5:9*)", "SEN"),
          ("T2  PF6", "-R3 NTC Dockholm", "SEN"), ("T3  PF7", "-R4 NTC Kammer unten", "SEN"),
          ("CAN PD0/PD1", "frei", "GR")]
    for i, (pin, ziel, k) in enumerate(R2):
        y = 104 + i * 10.4
        b.ln([(bx + bw, y), (300, y)], k, ls=(0, (3, 2)) if k == "GR" else "-")
        b.ax.add_patch(Rectangle((bx + bw - 0.9, y - 0.9), 1.8, 1.8, fc="white", ec="black", lw=0.5, zorder=7))
        b.t(bx + bw - 2, y, pin, 6.4, ha="right", w="bold")
        b.t(302, y, ziel, 6.2, c=COL["ROT"] if ("offen" in ziel or "n. f." in pin) else "black")
        if pin.startswith("STOP6"): b.reg("PG14", 300)
    b.t(18, 259.5, "^ = Pull-up, ! = invertiert (Klipper). FAN/HE-Ausgänge schalten den Minuspol (low-side), Plus = POWER/BED-IN. Signale der Endschalter/Fühler gegen GND des Boards.", 6.2)
    b.fertig()


def blatt_rechner(pdf):
    b = Blatt(pdf, 10, "Rechner, USB, Kameras, INDX, ACE, Zusatz-MCUs")
    b.reg("bl_usb", 200)
    b.geraet(18, 60, 50, 70, "-A1", ["Mini-PC Beelink EQ14", "Intel N150 / 500 GB", "Klipper (Kalico), Moonraker,", "Crowsnest, Obico", "230 V über -X2.1", f"({rf('bl_230')})", "", "WLAN: Tablet -A9,", "Panda Breath -E2"], fc="#E8F6F3")
    ports = [("USB 1", 70), ("USB 2", 118), ("USB 3", 102), ("USB 4", 86)]
    for n, y in ports:
        b.t(66, y, n, 6.2, ha="right", w="bold"); b.ln([(68, y), (110, y)], "USB")
    # USB1 -> Octopus
    b.xref(110, 70, f"-A3 Octopus USB-C, -W15 1 m ({rf('bl_st')})", k="USB")
    # USB4 -> Hub A2.3 -> INDX
    b.t(72, 84, "-W47 2 m*", 6, c=COL["USB"]); b.geraet(110, 78, 38, 20, "-A2.3*", ["USB-Hub, Dach", "neben -A4"], fc="#E8F6F3")
    b.ln([(148, 88), (170, 88)], "USB"); b.t(149, 86, "-W14 0,15 m", 6, c=COL["USB"]); b.geraet(170, 78, 42, 20, "-A4", ["INDX Link Board, Dach", "Schalter USB, int. 4 A"], fc="#E8F6F3")
    b.ln([(191, 78), (191, 62)], "P24S"); b.t(193, 62, f"+24V-S -X3:6 / 0 V -X3:10, 1,5 mm² ({rf('bl_24')})", 6, c=COL["P24S"])
    b.ln([(212, 88), (254, 88)], "USB"); b.t(214, 86, "-W13 Link-Kabel, 178 cm", 6, c=COL["USB"])
    b.geraet(254, 76, 60, 22, "-A5", ["INDX Smart Head (Kopf)", "MCU SAME51, Induktionsheizung,", "Extruder TMC2240, Bauteilkühlung"], fc="#E8F6F3")
    b.t(130, 121, "Bondtech: -W14 + -W13 zusammen höchstens 2 m (hier 1,93 m), mit Klipper nur USB. Hub noch bei Bondtech anfragen (E15).", 6, c=COL["ROT"])
    # USB4 -> Hub A2
    b.ln([(110, 118), (124, 118), (124, 140)], "USB")
    b.geraet(100, 140, 50, 18, "-A2", ["Hama 200121 USB 2.0 1:4", "passiv, ohne Netzteil"], fc="#E8F6F3")
    hub = [("-B5", "Kamera K1 Arducam B0201 120°"), ("-B6", "Kamera K2 Arducam B0200"), ("-A6", "ACE 2 Pro 1 (USB-Seriell)"), ("-A7", "ACE 2 Pro 2 (USB-Seriell)")]
    for i, (bmk, t_) in enumerate(hub):
        x = 106 + i * 11
        b.ln([(x, 158), (x, 172 + i * 9), (160, 172 + i * 9)], "USB")
        b.t(162, 172 + i * 9, f"{bmk}  {t_}", 6.4, w="normal")
    b.t(162, 208, "Kameras: USB 2.0 geschirmt, Verlängerung 2 m; ACE: Universal ACE USB Cable", 6, c="#555555")
    # USB3 -> Hub A2.2
    b.ln([(110, 102), (300, 102), (300, 140)], "USB")
    b.geraet(276, 140, 50, 18, "-A2.2", ["Hama 200121 USB 2.0 1:4", "passiv, ohne Netzteil"], fc="#E8F6F3")
    hub2 = [("-B9*", "Kamera K3 Arducam B0201 (hinter dem Bett)"), ("-B10*", "Kamera K4 Arducam B0201"), ("-A8*", "AUX-MCU RP2040 (Fühler -R5…-R8)"), ("Reserve", "ADXL345 / Eddy, nur zur Kalibrierung")]
    for i, (bmk, t_) in enumerate(hub2):
        x = 282 + i * 11
        b.ln([(x, 158), (x, 172 + i * 9), (336, 172 + i * 9)], "USB")
        b.t(338, 172 + i * 9, bmk, 6.4, w="bold"); b.t(338, 175.3 + i * 9, t_, 5.9)
    b.t(276, 212, "zwei passive Hubs mit je 4 Plätzen, je 2 Kameras (W25)", 6)
    b.note(18, 226, 387, [
        "Netzwerk: Mini-PC per WLAN (Tablet -A9 Galaxy Tab A8, lose; Panda Breath -E2 eigene Regelung über WLAN). Kein HDMI-Display gezeichnet (W14).",
        "Kameras K1…K4: USB 2.0 UVC, -20…+70 °C (Stückliste v23); Kammer bis 60 °C. Leitungen: K1, K2 und K4 über den Leitungsstamm im Dach, K3 durch die Tülle in der Rückwand (CAD v24).",
        "Alle USB-Geräte sind Datenverbindungen ohne eigene Absicherung; Speisung aus dem USB-Port, außer den ACE (230 V) und dem INDX Link Board (24 V). -A2.3* speist nur die USB-Seite des Link Boards."], fc="#F4F6F7", ec="#9AA5AD")
    b.fertig()


def blatt_sensoren(pdf):
    b = Blatt(pdf, 11, "Sensoren und Kleinverbraucher: Fühler, Lüfter, CPAP, Licht, Stationen")
    b.reg("bl_sen", 200); b.reg("B4", 300)
    b.t(14, 25, "Temperaturfühler NTC 100k (Beta 3950), -R9 PT1000; 2 × 0,25 mm²*", 7, w="bold", c="#0F4C5C")
    F = [("-R1", "TB PF3", "Heizbett", "in Heizmatte", "X5:7*/8*"), ("-R2", "T1 PF5", "Kammer oben", "oben hinten", "X5:9*/10*"),
         ("-R3", "T2 PF6", "Dockholm", "≤ 55 °C INDX", "direkt*"), ("-R4", "T3 PF7", "Kammer unten", "neben dem Bett", "direkt*"),
         ("-R5", "aux gpio26", "Motor A", "4,7 kΩ Pull-up", "direkt*"), ("-R6", "aux gpio27", "Motor B", "", "direkt*"),
         ("-R7", "aux gpio28", "Motor C", "", "direkt*"), ("-R8", "aux gpio29", "Schrank", "regelt -M10", "direkt*"),
         ("-R9", "PT1000*", "Filterkasten", "MAX31865 -A3", "direkt*")]
    for i, (bmk, pin, wo, z2, kl) in enumerate(F):
        x = 24 + i * 25
        b.t(x, 31, pin, 6.2, ha="center", w="bold", c=COL["ROT"] if pin == "n. f." else "#0F4C5C")
        b.ln([(x, 34), (x, 46)], "SEN"); b.ntc(x, 51); b.ln([(x, 56), (x, 64)], "SEN"); b.gnd(x, 64, None)
        b.t(x + 4.5, 53.5, bmk, 6.6, w="bold")
        b.t(x, 72, wo, 6, ha="center"); b.t(x, 75.3, z2, 5.8, ha="center", c="#555555"); b.t(x, 78.6, kl, 5.8, ha="center", c=COL["ROT"] if kl == "offen" else "#555555")
    # Stationen
    b.t(250, 25, "Stationen und Sensoren Feld (ANSCHLUSS.md)", 7, w="bold", c="#0F4C5C")
    x = 262
    b.t(x, 31, "PROBE PB7 ^", 6.2, ha="center", w="bold", c="#0F4C5C"); b.ln([(x, 34), (x, 45)], "SEN"); b.kl(x, 40, "-X5:13", "r")
    b.kontakt(x, 50, "O", "-S3", "", "", "Kontakt-Pin", k="SEN"); b.ln([(x, 55), (x, 64)], "SEN"); b.kl(x, 60, "-X5:14", "r"); b.gnd(x, 64, None)
    b.t(x - 10, 72, "Düsen-XY-Station, LiYY 2 × 0,25", 6); b.t(x - 10, 75.3, "1,5 m, JST-XH 2-pol.", 6)
    x = 330
    b.t(x, 31, "STOP7 PG15 ^", 6.2, ha="center", w="bold", c="#0F4C5C")
    b.geraet(x + 6, 38, 34, 22, "-B4", ["IR-Lichtschranke 3 mm", "Fallschacht", "5 V, offener Kollektor"], fc="#E9F7EF")
    b.ln([(x, 34), (x, 49), (x + 6, 49)], "SEN"); b.t(x + 1, 46.5, "Signal", 5.8)
    b.ln([(x + 23, 60), (x + 23, 66)], "P24"); b.t(x + 25, 65, "5 V -X5:17 / GND -X5:18", 5.8)
    b.t(x - 6, 72, "5 V vom Board, nie 24 V (Sensor bis 5,5 V)", 6, c=COL["ROT"]); b.t(x - 6, 75.3, "-W32 3 × 0,25, 1,4 m", 6)
    # Kleinverbraucher
    b.ln([(14, 88), (405, 88)], "GR", 0.4)
    b.t(14, 93, "Lüfter, Gebläse, Licht, Servo (FAN/HE: +24 V fest, Minus geschaltet über MOSFET des Boards; Querschnitte 0,25 / 0,75 mm²*)", 7, w="bold", c="#0F4C5C")
    V = [("-M4", "FAN1 PE5", "Motorlüfter A", "60×60, bis 70 °C", "M"), ("-M5", "FAN2 PD12", "Motorlüfter B", "", "M"), ("-M6", "FAN3 PD13", "Motorlüfter C", "", "M"),
         ("-M10", "FAN4 PD14", "Filterlüfter", "Schrank 120 mm", "M"), ("-M7", "FAN0 PA8", "CPAP WM7040", "PWM an Regler", "C"),
         ("-M8", "-A8 gpio6*", "Lüfter Filter", "Noctua 140 PWM", "M"), ("-M9", "PB6", "Servo Klappe", "5 V, MG90S", "S"),
         ("-E3", "FAN5 PD15", "LED Dock 336", "10 W/m → 3,4 W", "L"), ("-E4/-E5", "HE0 PA0", "LED Mittelring", "2 × 190, 10 W/m", "L"),
         ("-E6/-E7", "HE3 PB11", "LED Decke", "2 × 220, 20 W/m", "L")]
    for i, (bmk, pin, wo, z2, art) in enumerate(V):
        x = 28 + i * 38
        top, bot = 104, 150
        b.t(x, 100, f"+24 V ({'5 V' if art == 'S' else 'POWER'})", 6, ha="center", c=COL["P24"])
        b.ln([(x, top), (x, 118)], "P24")
        if art in ("M", "C", "S"): b.motor(x, 124, r=5.5, txt="M" if art != "S" else "S", sub=None)
        else:
            b.lampe(x, 124, r=4)
        b.ln([(x, 130 if art != "L" else 128), (x, 142)], "SIG"); b.t(x + 2, 140, pin, 6.2, w="bold", c=COL["ROT"] if pin == "n. f." else "#0F4C5C")
        b.ln([(x, 142), (x, 146)], "SIG"); b.xrefv(x, 146, "", "u", k="SIG")
        b.t(x + 7, 119, bmk, 6.8, w="bold"); b.t(x + 7, 123, wo, 6); b.t(x + 7, 126.5, z2, 5.8, c="#555555")
        b.t(x - 3, 152, "→ -A8*" if "A8" in pin else "→ -A3", 6, c="#0F4C5C" if pin != "n. f." else COL["ROT"])
    b.offen(180, 160, "LED-Pins sind in Toms d5x_lights.cfg noch Platzhalter (W11)")
    b.note(14, 168, 190, [
        "CPAP -M7 (24 V bürstenlos mit Regler, max. 3 A): Speisung aus +24V-S (-X3:8) über eigene Sicherung -F8 T 4 A, 0 V -X3:13. Ansaugung außerhalb der Kammer mit Schalldämpfer auf dem Dach.",
        "Servo -M9: 5 V und GND vom Servo-Anschluss des Boards (PB6). Lüfter -M8: +24 V fest von -X3:3, PWM und Tacho an -A8 gpio6/7*. Fühler -R9 am PT1000-Eingang*.",
        "Licht: 3 Kanäle (Dock, Ring, Decke), Toms Software kennt 4 (W11), Leitungen 2 × 0,75 Silikon (Stückliste v23). Plan 08.12.: ein Kanal (W10)."], fc="#F4F6F7", ec="#9AA5AD")
    b.note(210, 168, 195, [
        "Fühler -R1/-R2 über Feldklemmen -X5:7…10* (CAD nennt R1/R2 an -X5), -R3/-R4 und die AUX-Fühler direkt an die Steckplätze* (24 Feldklemmen reichen nicht, E11).",
        "AUX-MCU -A8* (RP2040, USB, printer.cfg [mcu aux]) liest -R5…-R8 mit 4,7 kΩ Pull-up und übernimmt -M8, Not-Halt-Meldung und Schubladenschalter*.",
        "Heizbett mit einem Kreis: -R1 an TB PF3. -X5:20…24 sind frei."], fc="#F4F6F7", ec="#9AA5AD")
    b.t(14, 196, "Leitungsdurchführungen Schaltschrank und Hülle (CAD v24)", 7, w="bold", c="#0F4C5C")
    b.tab(14, 199, [80, 120, 191], ["Durchführung", "Ort", "Leitungen"], DURCHF, fs=6.5, ymax=266)
    b.fertig()


def bl_neu(txt):
    """Blattangaben aus daten_v21 (Planung 1. Anlauf) auf die endgültige Nummerierung umsetzen."""
    kl = REG.get("bl_kl", "12").split(".")[0]
    m = {"7": "8", "8": "9", "9": "10", "10": "11", "11": kl, "12": kl}
    out = []
    for t in str(txt).replace(" ", "").split(","):
        out.append(m.get(t, t))
    return ", ".join(dict.fromkeys(out))


NR = [12]


def tabellen_blaetter(pdf, key, titel, colw, kopf, rows, fs=6.6):
    rest, n = list(rows), 0
    while rest or n == 0:
        b = Blatt(pdf, NR[0], titel + (f" (Forts. {n + 1})" if n else ""))
        if n == 0: b.reg(key, 200)
        NR[0] += 1
        y, rest = b.tab(14, 24, colw, kopf, rest, fs=fs, lh=2.85, ymax=264)
        b.t(14, 266, "Zeilen mit * oder gelb hinterlegt: Annahme / nicht belegt. Quellen-Kürzel: CAD = CAD-Schrank und Stückliste, CAD22 = CAD v22, CAD24 = CAD v24, AUSL = Auslegung Heizmatte, GEO = aus CAD-Geometrie gerechnet, H22 = Entscheidung 22.12., P0812 = Plan 08.12., CFG = printer.cfg, ANS = ANSCHLUSS.md, PL = Prüfliste 8, F21 = Faktenblatt v21, J3 = JETZT3, E15 = elek15.", 6)
        b.fertig(); n += 1


def klemmen_blaetter(pdf):
    teile = [(k, v) for k, v in KLEMMEN.items()] + [("-X5*  Feldklemmen (Schiene A rechts: 24 × UT 2,5 grau)", None)]
    kopf = ["Klemme", "intern (Schrank)", "extern / Ziel", "Leitung", "Blatt", "Bemerkung"]
    colw = [26, 80, 130, 34, 20, 100]
    b = Blatt(pdf, NR[0], "Klemmenpläne -X1, -X3, -X4, -X5"); b.reg("bl_kl", 200); NR[0] += 1
    y = 24
    for titel, rows in teile:
        if rows is None:
            rows = [(k, i, e, l, bl_neu(bl), q) for k, i, e, l, bl, q in X5]
        else:
            rows = [r[:4] + (bl_neu(r[4]),) + r[5:] for r in rows]
        rest = list(rows)
        while rest:
            if y > 240:
                b.fertig(); b = Blatt(pdf, NR[0], "Klemmenpläne (Forts.)"); NR[0] += 1; y = 24
            b.t(14, y + 2, titel, 7.2, w="bold", c="#0F4C5C")
            y, rest = b.tab(14, y + 4.5, colw, kopf, rest, fs=6.5, lh=2.8, ymax=264)
            y += 4
            if rest: y = 999
    b.t(14, 266, "Klemmennummern -X1, -X3, -X4, -X5:7…12 neu vergeben (A1).", 6)
    b.fertig()


# =====================================================================================
BLAETTER = [blatt_deckblatt, blatt_block, blatt_einspeisung, blatt_leistung, blatt_24v, blatt_sicherheit, blatt_wirkung, blatt_antriebe, blatt_steuerung, blatt_rechner, blatt_sensoren]
AENDERUNGEN_V = []


def main_bau(ziel):
    """ziel None: Durchlauf 1 (Querverweise sammeln); sonst PDF schreiben."""
    global AENDERUNGEN_V
    def bl(*k): return ", ".join(REG.get(x, "?").split(".")[0] for x in k)
    AENDERUNGEN_V = [(n, t_, bl(k)) for n, t_, k in AENDERUNGEN]
    NR[0] = 12
    pdf = PdfPages(ziel) if ziel else None
    nr = [0]
    for f in BLAETTER:
        f(pdf)
    for key, titel, colw, kopf, rows in [
            ("bl_kl", "Klemmenpläne -X1, -X3, -X4, -X5", None, None, None),
            ("bl_kab", "Kabelliste", [13, 44, 50, 30, 62, 34, 20, 137], ["Nr.", "von", "nach", "Signal", "Leitung / Querschnitt", "Aderfarbe", "Länge", "Hinweis / Quelle"], KABEL),
            ("bl_ger", "Geräteliste", [22, 98, 72, 40, 48, 16, 94], ["BMK", "Benennung", "Typ / Hersteller", "Bestell-Nr. / Bezug", "Ort", "Blatt", "Quelle"], [g[:5] + (bl_neu(g[5]),) + g[6:] for g in GERAETE]),
            ("bl_lb", "Leistungsbilanz 24 V", [120, 60, 20, 20, 170], ["Verbraucher", "Abzweig", "Strom A", "Leistung W", "Quelle / Bemerkung"], LEISTUNG),
            ("bl_cfg", "Abgleich mit printer.cfg (Stand 10. und 23.12.)", [50, 100, 120, 120], ["Funktion", "printer.cfg", "E-Plan v24", "Bewertung"], CFG_ABGLEICH),
            ("bl_ann", "Annahmen (* im Plan)", [14, 376], ["Nr.", "Annahme"], ANNAHMEN),
            ("bl_wid", "Widersprüche in den Quellen", [14, 200, 176], ["Nr.", "Widerspruch", "Darstellung im Plan"], WIDERSPRUECHE),
            ("bl_off", "Offene Punkte für die Elektrofachkraft", [14, 376], ["Nr.", "zu prüfen / zu entscheiden"], OFFEN)]:
        if key == "bl_kl": klemmen_blaetter(pdf)
        else: tabellen_blaetter(pdf, key, titel, colw, kopf, rows)
    if pdf: pdf.close()
    NGES[0] = max(TITEL)


# =====================================================================================
# 4) EXCEL
# =====================================================================================
def excel(ziel):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
    wb = Workbook(); wb.remove(wb.active)
    kopf_f = PatternFill("solid", fgColor="0F4C5C"); ann_f = PatternFill("solid", fgColor="FFF6DD")
    dünn = Side(style="thin", color="9AA5AD")

    def blatt(name, kopf, rows, breiten):
        ws = wb.create_sheet(name)
        ws.append(list(kopf))
        for c in ws[1]:
            c.font = Font(bold=True, color="FFFFFF"); c.fill = kopf_f; c.alignment = Alignment(wrap_text=True, vertical="top")
        for r in rows:
            ws.append([str(v) for v in r])
            if any("*" in str(v) for v in r):
                for c in ws[ws.max_row]: c.fill = ann_f
        for row in ws.iter_rows(min_row=1, max_row=ws.max_row):
            for c in row:
                c.border = Border(top=dünn, bottom=dünn, left=dünn, right=dünn)
                if c.row > 1: c.alignment = Alignment(wrap_text=True, vertical="top")
        for i, w in enumerate(breiten): ws.column_dimensions[chr(65 + i)].width = w
        ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
        return ws

    blatt("Kabelliste", ["Nr.", "von", "nach", "Signal", "Leitung / Querschnitt", "Aderfarbe", "Länge", "Hinweis / Quelle"], KABEL, [8, 34, 38, 22, 40, 24, 14, 60])
    kl = []
    for name, rows in KLEMMEN.items():
        for r in rows: kl.append((name.split()[0],) + r[:4] + (bl_neu(r[4]),) + r[5:])
    for r in X5: kl.append(("-X5*",) + r[:4] + (bl_neu(r[4]),) + r[5:])
    blatt("Klemmenplan", ["Leiste", "Klemme", "intern (Schrank)", "extern / Ziel", "Leitung", "Blatt", "Bemerkung / Quelle"], kl, [9, 12, 36, 50, 14, 9, 40])
    blatt("M12 -X10", ["Stift", "Ader*", "Funktion", "Bedienteil", "Schrank"], M12, [7, 9, 36, 22, 14])
    blatt("Durchführungen", ["Durchführung", "Ort", "Leitungen"], DURCHF, [36, 50, 70])
    blatt("Geräteliste", ["BMK", "Benennung", "Typ / Hersteller", "Bestell-Nr. / Bezug", "Ort", "Blatt", "Quelle"],
          [g[:5] + (bl_neu(g[5]),) + g[6:] for g in GERAETE], [12, 50, 36, 22, 26, 9, 22])
    blatt("Leistungsbilanz 24 V", ["Verbraucher", "Abzweig", "Strom A", "Leistung W", "Quelle / Bemerkung"], LEISTUNG, [60, 30, 10, 12, 70])
    blatt("Abgleich printer.cfg", ["Funktion", "printer.cfg (10.12.)", "E-Plan v24", "Bewertung"], CFG_ABGLEICH, [24, 40, 50, 60])
    blatt("Annahmen", ["Nr.", "Annahme"], ANNAHMEN, [7, 140])
    blatt("Widersprüche", ["Nr.", "Widerspruch", "Darstellung im Plan"], WIDERSPRUECHE, [7, 80, 60])
    blatt("Offen E-Fachkraft", ["Nr.", "zu prüfen / zu entscheiden"], OFFEN, [7, 140])
    ws = wb.create_sheet("Info", 0)
    for z in [f"DTC (5X) / D5X-TC – Kabelliste und Klemmenplan, Hardware-Stand v24, Stand {STAND} ",
              "Werkzeug-/Düsenbelegung (Tom, dauerhaft): " + BELEGUNG,
              "Gehört zu DTC5X_v24_Stromlaufplan.pdf. Entwurf, ungeprüft, nicht zur Ausführung.",
              "Gelb hinterlegt bzw. * = Annahme (siehe Blatt Annahmen). Arbeiten an 230 V nur durch Elektrofachkraft, Prüfung nach DIN VDE 0100-600.",
              "Erzeugt mit stromlaufplan_v24.py aus daten_v24.py."]:
        ws.append([z])
    ws.column_dimensions["A"].width = 130
    wb.save(ziel)


if __name__ == "__main__":
    ziel = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    main_bau(None)                                   # Durchlauf 1: Querverweise, Blattzahl
    main_bau(os.path.join(ziel, "DTC5X_v24_Stromlaufplan.pdf"))
    excel(os.path.join(ziel, "DTC5X_v24_Kabelliste_Klemmenplan.xlsx"))
    print("fertig:", NGES[0], "Blätter")
