"""D5X-TC v12 - Konzept-Nachtrag: Rundbett (groesster Durchmesser) und Kameras.   D5X_VAR=v11 python3 -m v12.sheets_r12
Blatt 8 / 9 des Konzeptsatzes; Erreichbarkeit aus v12/reach12.py (reach12_H185.npz)."""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle, Wedge
from v7 import machine7 as P
from v11 import dwg11 as D

TOT = 9; NR = "D5X-12-K"; HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out")
NEU = "#C05A12"; GR = "#2E8B57"; BL = "#1F77B4"; GY = "0.45"
R_PRINT, R_PLATE, R_BALL, R_SPI, R_TOW = 210.0, 220.0, 270.0, 322.0, 400.0
Y_ROW, Z_TIP, TOOL_H, H_J = -311.5, 520.0, 152.5, 185.0
Z_FL, Z_CE, Y_FRONT, Y_REAR = -290.0, 1343.0, -421.5, 445.0
CAM = dict(K1=(150.0, 428.0, 900.0), K2=(-150.0, 428.0, 900.0)); CAM_PITCH = 45.0; FOV_H, FOV_V = 102.0, 67.0
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Konzept zur Freigabe (Nachtrag Rundbett und Kameras)", status="Konzept – Rechenmodell und Schema, noch keine Fertigungsgeometrie", **k)

class Plan:
    """Schema-Ansicht auf dem Blatt: p -> (cx + k u, cy + k v)."""
    def __init__(self, s, cx, cy, k, kind="top"): self.s, self.ax, self.cx, self.cy, self.k, self.kind = s, s.ax, cx, cy, k, kind
    def p(self, q):
        q = np.asarray(q, float)
        u, v = (q[0], q[1]) if self.kind == "top" else (q[1], q[2])
        return np.array([self.cx + self.k * u, self.cy + self.k * v])
    def line(self, pts, color="k", lw=0.5, ls="-", z=70): q = np.array([self.p(a) for a in pts]); self.ax.plot(q[:, 0], q[:, 1], color=color, lw=lw, ls=ls, zorder=z, solid_capstyle="round")
    def poly(self, pts, fc="none", ec="k", lw=0.5, alpha=1.0, z=65, ls="-", hatch=None): self.ax.add_patch(Polygon([self.p(a) for a in pts], closed=True, fc=fc, ec=ec, lw=lw, alpha=alpha, zorder=z, ls=ls, hatch=hatch))
    def circ(self, c, r, fc="none", ec="k", lw=0.5, ls="-", z=70, alpha=1.0): self.ax.add_patch(Circle(self.p(c), r * self.k, fc=fc, ec=ec, lw=lw, ls=ls, zorder=z, alpha=alpha))
    def text(self, q, t, fs=3.4, color="k", ha="center", va="center", dx=0.0, dy=0.0, rot=0, bold=False):
        a = self.p(q); self.ax.text(a[0] + dx, a[1] + dy, t, fontsize=fs, color=color, ha=ha, va=va, rotation=rot, zorder=96, fontweight="bold" if bold else "normal", linespacing=1.1,
                                    bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.8))
    def leader(self, q, dx, dy, t, fs=3.4, color="k", ha=None):
        a = self.p(q); b = a + np.array([dx, dy]); self.ax.plot([a[0], b[0]], [a[1], b[1]], color=color, lw=0.3, zorder=95); self.ax.plot([a[0]], [a[1]], marker="o", ms=1.1, color=color, zorder=95)
        ha = ha or ("left" if dx >= 0 else "right")
        self.ax.text(b[0] + (0.8 if ha == "left" else -0.8), b[1], t, fontsize=fs, color=color, ha=ha, va="center", zorder=96, linespacing=1.1, bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.85))
    def dim(self, a, b, off, t, fs=3.6, color="k"):
        """Masslinie parallel a-b, um off (Blatt-mm) versetzt."""
        A, B = self.p(a), self.p(b); d = (B - A) / np.linalg.norm(B - A); n = np.array([-d[1], d[0]]); A2, B2 = A + n * off, B + n * off
        for X, X2 in ((A, A2), (B, B2)): self.ax.plot([X[0], X2[0] + n[0] * 1.2 * np.sign(off)], [X[1], X2[1] + n[1] * 1.2 * np.sign(off)], color=color, lw=0.2, zorder=94)
        self.ax.annotate("", xy=A2, xytext=B2, arrowprops=dict(arrowstyle="<|-|>", lw=0.3, color=color, mutation_scale=4, shrinkA=0, shrinkB=0), zorder=94)
        m = (A2 + B2) / 2 + n * 1.6 * np.sign(off if off else 1); rot = math.degrees(math.atan2(d[1], d[0])); rot = rot - 180 if rot > 90 or rot < -90 else rot
        self.ax.text(m[0], m[1], t, fontsize=fs, color=color, ha="center", va="center", rotation=rot, zorder=96, bbox=dict(fc="white", ec="none", pad=0.3, alpha=0.85))

def tower_xy(ang, r, t=0.0):
    u = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))]); return r * u + t * np.array([-u[1], u[0]])
TOW = dict(C=90.0, A=210.0, B=330.0)

def machine_top(V, docks=True, spind=True):
    V.poly(P.HO, fc="#EEF0F2", ec="0.3", lw=0.4, z=20); V.poly(P.HI, fc="white", ec="0.2", lw=0.6, z=21)
    for n, a in TOW.items():
        u = np.array([math.cos(math.radians(a)), math.sin(math.radians(a))]); t = np.array([-u[1], u[0]]); c = (R_TOW + 8) * u
        V.poly([c + 20 * u + 20 * t, c - 20 * u + 20 * t, c - 20 * u - 20 * t, c + 20 * u - 20 * t], fc="#C9CDD2", ec="0.2", lw=0.4, z=60)
        for sg in (-1, 1):
            r = 372.5 * u + sg * 25 * t; V.poly([r + 7.5 * u + 7.5 * t, r - 7.5 * u + 7.5 * t, r - 7.5 * u - 7.5 * t, r + 7.5 * u - 7.5 * t], fc="#8D939A", ec="0.2", lw=0.3, z=61)
        if spind: V.circ(R_SPI * u, 6.0, fc="#9AA3AD", ec="0.2", lw=0.3, z=62); V.circ(R_BALL * u, 8.0, fc="white", ec="0.2", lw=0.4, z=62)
        V.text((R_TOW + 48) * u, f"Turm {n}", 3.6, bold=True)
    if docks:
        for i in range(8):
            x = (i - 3.5) * 50.0; V.poly([(x - 20, Y_ROW - 18), (x + 20, Y_ROW - 18), (x + 20, Y_ROW + 18), (x - 20, Y_ROW + 18)], fc="#B8BCC2", ec="0.25", lw=0.3, z=62)
        V.poly([(-215, Y_ROW - 85), (215, Y_ROW - 85), (215, Y_ROW - 20), (-215, Y_ROW - 20)], fc="#DADDE1", ec="0.3", lw=0.3, z=61)

def machine_side(V):
    """Schnitt in der Mittelebene (x = 0), Blick von rechts: u = y, v = z."""
    V.poly([(0, Y_FRONT - 44, Z_FL - 30), (0, Y_REAR + 44, Z_FL - 30), (0, Y_REAR + 44, Z_CE + 18), (0, Y_FRONT - 44, Z_CE + 18)], fc="#EEF0F2", ec="0.3", lw=0.4, z=20)
    V.poly([(0, Y_FRONT, Z_FL), (0, Y_REAR, Z_FL), (0, Y_REAR, Z_CE), (0, Y_FRONT, Z_CE)], fc="white", ec="0.2", lw=0.6, z=21)
    V.poly([(0, 388, -212), (0, 428, -212), (0, 428, 1338), (0, 388, 1338)], fc="#C9CDD2", ec="0.2", lw=0.4, z=30)                        # Turm C
    V.poly([(0, 365, -212), (0, 380, -212), (0, 380, 1338), (0, 365, 1338)], fc="#8D939A", ec="0.2", lw=0.3, z=31)                        # Schiene
    V.poly([(0, Y_ROW - 18, Z_TIP), (0, Y_ROW + 18, Z_TIP), (0, Y_ROW + 18, Z_TIP + TOOL_H), (0, Y_ROW - 18, Z_TIP + TOOL_H)], fc="#B8BCC2", ec="0.25", lw=0.3, z=40)   # geparktes Tool
    V.poly([(0, Y_ROW - 85, Z_TIP + 30), (0, Y_ROW - 18, Z_TIP + 30), (0, Y_ROW - 18, Z_TIP + 95), (0, Y_ROW - 85, Z_TIP + 95)], fc="#DADDE1", ec="0.3", lw=0.3, z=39)  # Dock

def head_side(V, y, z, color="0.25", lw=0.5, arms=True):
    """Kopf senkrecht, Duese bei (0, y, z): INDX, Gelenkplatte, C-Arme."""
    V.poly([(0, y - 16.5, z + 6), (0, y, z), (0, y + 20, z + 6), (0, y + 62, z + 30), (0, y + 62, z + TOOL_H), (0, y - 16.5, z + TOOL_H)], fc="#E3E6EA", ec=color, lw=lw, z=50)
    V.poly([(0, y - 40, z + H_J - 4), (0, y + 136, z + H_J - 4), (0, y + 136, z + H_J + 4), (0, y - 40, z + H_J + 4)], fc="#F0A85A", ec=color, lw=lw, z=51)
    if arms:
        d = 290.0 - (y + 125.0); zc = z + H_J + math.sqrt(570.0 ** 2 - d ** 2 - 25.0 ** 2)
        V.line([(0, y + 125, z + H_J), (0, 290, zc)], color="#1E1E1E", lw=0.9, z=52); V.poly([(0, 285, zc - 35), (0, 365, zc - 35), (0, 365, zc + 35), (0, 285, zc + 35)], fc="#6F9BD8", ec="0.2", lw=0.3, z=53)

def blatt8():
    s = Sheet("Rundbett – größter Durchmesser", NR + "-08", "1 : 5 / 1 : 10", 8, TOT, "ersetzt das Bandbett (Blatt 3) und die Teilewanne (Blatt 4, Punkt 5); alle übrigen Maße der Maschine unverändert")
    d = np.load(os.path.join(HERE, "reach12_H185.npz"), allow_pickle=True); G = d["G"]
    xs5 = np.arange(-340.0, 240.1, 10.0); ys5 = np.arange(0.0, 340.1, 10.0)
    free_all = (G == 0).all(0); free_0 = (G[0] == 0); free_lo = (G[:6] == 0).all(0)
    def full(m): return np.concatenate([m[:, :0:-1], m], axis=1).astype(float)          # y5 -340 .. 340
    y5 = np.concatenate([-ys5[:0:-1], ys5]); X7, Y7 = np.meshgrid(-y5, xs5)                 # Welt: x = -y5, y = x5
    V = Plan(s, 118, 170, 0.2, "top"); machine_top(V)
    tx = lambda a: V.cx + V.k * a; ty = lambda a: V.cy + V.k * a
    s.ax.contourf(tx(X7), ty(Y7), full(free_0), levels=[0.5, 1.5], colors=["#DCEBF7"], zorder=30); s.ax.contour(tx(X7), ty(Y7), full(free_0), levels=[0.5], colors=[BL], linewidths=0.4, zorder=33)
    s.ax.contourf(tx(X7), ty(Y7), full(free_all), levels=[0.5, 1.5], colors=["#CFE8D6"], zorder=31); s.ax.contour(tx(X7), ty(Y7), full(free_all), levels=[0.5], colors=[GR], linewidths=0.6, zorder=34)
    V.circ((0, 0), R_PLATE, fc="none", ec="0.2", lw=0.5, z=72); V.circ((0, 0), R_PRINT, fc="none", ec=NEU, lw=1.1, z=73)
    V.circ((0, -10), 220.0, ec=NEU, lw=0.5, ls=(0, (4, 3)), z=72)
    V.poly([(-127, -117.5), (127, -117.5), (127, 117.5), (-127, 117.5)], ec="0.35", lw=0.5, ls="--", z=71)
    V.circ((0, 0), R_BALL, ec="0.55", lw=0.25, ls=":", z=40)
    V.line([(-8, 0), (8, 0)], lw=0.3); V.line([(0, -8), (0, 8)], lw=0.3)
    V.dim((-R_PRINT, 0), (R_PRINT, 0), 0.0, "Druckfläche Ø 420", fs=4.2, color=NEU)
    V.text((0, -60), "bisher 254 x 235", 3.3, color="0.35")
    V.leader((0, 210, 0), 34, 50, "Grenze hinten: Plattengelenke (125 hinter\nder Düse) stehen 8 vor der Schiene von Turm C", fs=3.4)
    V.leader((60, -243, 0), 98, 8, "Grenze vorn ab z ≈ 200:\ngeparkte Werkzeuge", fs=3.4)
    V.leader((-235, 60, 0), -14, 52, "Grenze seitlich:\nschräge Kammerwand,\nArmwinkel 68°", fs=3.4)
    V.leader((R_PLATE * math.cos(math.radians(35)), R_PLATE * math.sin(math.radians(35)), 0), 50, 26, "Bettplatte Ø 440", fs=3.4)
    V.leader((220 * math.cos(math.radians(250)), -10 + 220 * math.sin(math.radians(250)), 0), -40, -37, "Variante: Mitte 10 zur Tür, Ø 440", fs=3.4, color=NEU)
    V.leader(tower_xy(330, R_SPI), 30, -22, "Spindel v12 (R 322)\nKugelgelenk Bett (R 270)", fs=3.3)
    V.text((0, -500), "Tür", 3.8, bold=True); V.text((0, Y_ROW - 55), "Docks (8 Werkzeuge)", 3.1)
    s.text(22, 276, "Draufsicht 1 : 5 – Düse erreichbar bei senkrechtem Kopf", 4.4, bold=True)
    for i, (c, e, t) in enumerate((("#CFE8D6", GR, "in jeder Höhe z 0 … 500 erreichbar"), ("#DCEBF7", BL, "nur dicht über dem Bett (z 0) erreichbar"))):
        s.ax.add_patch(Rectangle((22 + 80 * i, 59.5), 7, 3.2, fc=c, ec=e, lw=0.5, zorder=60)); s.text(31 + 80 * i, 61, t, 3.5)
    # ---- Schnitt
    W = Plan(s, 322, 151, 0.085, "side"); machine_side(W)
    W.poly([(0, -R_PRINT, 0), (0, R_PRINT, 0), (0, R_PRINT, 500), (0, -R_PRINT, 500)], fc="#FBE9DD", ec=NEU, lw=0.7, z=25, ls="--")
    W.poly([(0, -R_PLATE, -12), (0, R_PLATE, -12), (0, R_PLATE, 0), (0, -R_PLATE, 0)], fc="#AEB7C2", ec="0.15", lw=0.5, z=45)
    c15, s15 = math.cos(math.radians(15)), math.sin(math.radians(15))
    W.line([(0, -R_PLATE * c15, R_PLATE * s15), (0, R_PLATE * c15, -R_PLATE * s15)], color="0.3", lw=0.5, ls="--"); W.line([(0, -R_PLATE * c15, -R_PLATE * s15), (0, R_PLATE * c15, R_PLATE * s15)], color="0.3", lw=0.5, ls="--")
    W.poly([(0, -R_BALL, -32), (0, R_BALL, -32), (0, R_BALL, -18), (0, -R_BALL, -18)], fc="#D5D9DE", ec="0.3", lw=0.3, z=44)       # Traegerstern
    W.line([(0, R_BALL, -20), (0, R_BALL, -80)], color="0.2", lw=0.8); W.circ((0, R_BALL, -20), 8, fc="white", lw=0.4); W.circ((0, R_BALL, -80), 5, fc="white", lw=0.4)
    W.line([(0, R_SPI, Z_FL), (0, R_SPI, 55)], color="#6E7780", lw=1.2); W.poly([(0, R_BALL - 8, -92), (0, 365, -92), (0, 365, -68), (0, R_BALL - 8, -68)], fc="#C05A12", ec="0.2", lw=0.3, z=46, alpha=0.8)
    head_side(W, 210.0, 0.0); head_side(W, -210.0, 500.0, color="0.45", arms=False)
    W.dim((0, -R_PRINT, 500), (0, R_PRINT, 500), 5.0, "Ø 420", color=NEU); W.dim((0, -R_PRINT, 0), (0, -R_PRINT, 500), 6.0, "500", color=NEU)
    W.leader((0, -R_PLATE * c15, R_PLATE * s15), -24, 10, "Bett ±15° geneigt:\nRand ±57", fs=3.3); W.leader((0, R_SPI, 40), 26, -14, "Spindel,\nOberkante z +55", fs=3.3)
    W.leader((0, 300, H_J), 24, 16, "Kopf an der\nGrenze hinten\n(Düse y +210)", fs=3.3); W.leader((0, -200, 500 + 100), -30, 40, "Kopf vorn oben\n(Düse y −210, z 500):\n50 Luft zu den\nWerkzeugen", fs=3.3)
    W.leader((0, -100, -26), -34, -16, "Trägerstern, 3 Kugel-\ngelenke R 270, Platte 8\n+ Heizmatte + Dämmung", fs=3.3)
    W.text((0, Y_FRONT - 70, 820), "Tür", 3.6, bold=True, rot=90); W.text((0, 0, 250), "Bauraum\nØ 420 x 500", 4.2, color=NEU, bold=True)
    s.text(252, 276, "Schnitt Mittelebene 1 : 10 (Blick von rechts)", 4.4, bold=True)
    # ---- Tabellen
    rows = [("Druckfläche, Mitte = Maschinenmitte (Empfehlung)", "Ø 420", "Bettplatte Ø 440"), ("Druckfläche, Mitte 10 mm zur Tür versetzt", "Ø 440", "Bett-Kinematik dann unsymmetrisch"),
            ("nur bis Bauhöhe 250, Mitte 40 zur Tür", "Ø 470", "oberhalb davon kleiner"), ("bisher (Bandbett)", "254 x 235", "Fläche jetzt 2,3-fach")]
    s.table(22, 54, (78, 20, 56), rows, header=("Größter Kreis, Kopf senkrecht, z 0 … 500", "Maß", "Bemerkung"), fs=3.5, rh=4.5)
    rows = [("0 … 50", "35°", "35°"), ("90", "30°", "32,5°"), ("130", "27,5°", "27,5°"), ("175", "12,5°", "22,5°"), ("200", "5°", "15°"), ("210 (Rand)", "2,5°", "10°")]
    s.table(240, 114, (34, 44, 34), rows, header=("Abstand von der Mitte", "Kopfneigung in jede Richtung", "… typisch (Median)"), fs=3.5, rh=4.0)
    s.note(240, 80, ["Gerechnet mit dem Kinematikmodell der Maschine (Arme 570, Türme R 400, Gelenkplatte v11,", "INDX 15 höher = H 185): 2065 Düsenlagen je Höhe, 11 Höhen. Bedingungen: Armwinkel ≤ 68°,",
                      "Luft ≥ 8 zu Türmen, Schienen, Riemen, Spannbock, Kammerwänden und geparkten Werkzeugen,", "Wagenhub wie v11 (439 … 1289), Fehlerverstärkung ≤ 8 (erreicht: ≤ 4,4),",
                      "Gelenkkegel Kopf 52,0° (zul. 55°) / Wagen 36,4° (zul. 40°).", "Gegenprobe am exakten v11-Modell (Kopf, Wagen, Arme gegen Rahmen, Kammer, Docks): 24 Randlagen", "auf Ø 420 (12 Richtungen, z 0 und 500) – keine Durchdringung."], "Prüfung", fs=3.3, lh=3.3)
    s.note(182, 54, ["Das Bett selbst begrenzt nicht: bis zu den", "Spindeln wäre Platz für Ø 600 – der Kopf", "kommt aber nur bis Ø 420. Höhe und Neigung", "wie bisher über die 3 Spindeln (Hub ±72,", "Neigung ±15° in jede Richtung). Die Kopf-", "neigung ist am Rand klein (Tabelle rechts);", "dort hilft die Bettneigung."], "Befund", fs=3.3, lh=3.3)
    return s

def cam_rays(cam, pitch=CAM_PITCH):
    """Achse und Bildecken einer Kamera, die zur Bettmitte gedreht und um pitch nach unten geneigt ist."""
    c = np.array(cam); h = -c[:2] / np.linalg.norm(c[:2]); pr = math.radians(pitch)
    ax = np.array([h[0] * math.cos(pr), h[1] * math.cos(pr), -math.sin(pr)]); right = np.array([-h[1], h[0], 0.0]); up = np.cross(right, ax)
    return ax, right, up

def in_view(cam, q):
    ax, right, up = cam_rays(cam); v = np.asarray(q, float) - np.array(cam); d = v @ ax
    return d > 0 and abs(math.degrees(math.atan2(v @ right, d))) <= FOV_H / 2 and abs(math.degrees(math.atan2(v @ up, d))) <= FOV_V / 2

def blatt9():
    s = Sheet("Kameras – Bett und Werkzeughalter", NR + "-09", "1 : 5,3 / 1 : 10", 9, TOT, "zwei gleiche Kameras an der Rückwand, Bild für die KI-Fehlererkennung (Obico) und zur Kontrolle der Docks")
    V = Plan(s, 112, 178, 0.19, "top"); machine_top(V, spind=False)
    clipp = Polygon([V.p(a) for a in P.HI], closed=True, fc="none", ec="none"); s.ax.add_patch(clipp)
    V.circ((0, 0), R_PLATE, fc="#E9ECEF", ec="0.2", lw=0.5, z=40); V.circ((0, 0), R_PRINT, ec=NEU, lw=0.6, z=41)
    for nm, col in (("K1", BL), ("K2", GR)):
        c = np.array(CAM[nm]); h = -c[:2] / np.linalg.norm(c[:2]); a0 = math.degrees(math.atan2(h[1], h[0])); p = V.p(c); t = np.array([-h[1], h[0]])
        w = Wedge(p, 1300 * V.k, a0 - FOV_H / 2, a0 + FOV_H / 2, fc=col, ec=col, lw=0.5, alpha=0.10, zorder=50); s.ax.add_patch(w); w.set_clip_path(clipp)
        for da in (-FOV_H / 2, FOV_H / 2):
            e = p + 1300 * V.k * np.array([math.cos(math.radians(a0 + da)), math.sin(math.radians(a0 + da))]); ln, = s.ax.plot([p[0], e[0]], [p[1], e[1]], color=col, lw=0.45, zorder=74); ln.set_clip_path(clipp)
        V.line([c[:2], c[:2] + 420 * h], color=col, lw=0.4, ls="-.", z=74)
        V.poly([c[:2] + 14 * t + 16 * -h, c[:2] - 14 * t + 16 * -h, c[:2] - 14 * t, c[:2] + 14 * t], fc=col, ec="k", lw=0.3, z=80)
        V.text((c[0] + (42 if c[0] > 0 else -42), c[1] + 46), nm, 4.8, color=col, bold=True)
    V.dim((0, Y_REAR), (150, Y_REAR), 12.0, "150"); V.dim((-150, Y_REAR), (0, Y_REAR), 12.0, "150")
    V.leader((-60, -150, 0), -40, -16, "Bett Ø 440", fs=3.4); V.text((0, -500), "Tür", 3.8, bold=True)
    V.leader((45, 330, 0), 100, 26, "Wagen und Arme von Turm C\nverdecken je nach Stellung\neinen Streifen – immer nur bei\neiner der beiden Kameras", fs=3.3)
    V.leader((175, Y_ROW + 10, 0), 50, 44, "alle 8 Docks von vorn\n(Abstand ca. 760)", fs=3.3)
    s.text(22, 276, "Draufsicht 1 : 5,3 – Bildwinkel waagerecht 102°", 4.4, bold=True)
    # ---- Schnitt durch die Kameraebene (auf die Mittelebene gezeichnet)
    W = Plan(s, 322, 151, 0.085, "side"); machine_side(W)
    W.poly([(0, -R_PRINT, 0), (0, R_PRINT, 0), (0, R_PRINT, 500), (0, -R_PRINT, 500)], fc="none", ec=NEU, lw=0.5, z=25, ls="--")
    W.poly([(0, -R_PLATE, -12), (0, R_PLATE, -12), (0, R_PLATE, 0), (0, -R_PLATE, 0)], fc="#AEB7C2", ec="0.15", lw=0.5, z=45)
    cy, cz = CAM["K1"][1], CAM["K1"][2]
    for a, ls in ((CAM_PITCH - FOV_V / 2, "-"), (CAM_PITCH + FOV_V / 2, "-"), (CAM_PITCH, "-.")):
        ar = math.radians(a); t = min((cy - Y_FRONT) / math.cos(ar), (cz - Z_FL) / math.sin(ar))
        W.line([(0, cy, cz), (0, cy - t * math.cos(ar), cz - t * math.sin(ar))], color=BL, lw=0.5, ls=ls, z=74)
    a0, a1 = math.radians(CAM_PITCH - FOV_V / 2), math.radians(CAM_PITCH + FOV_V / 2); pts = [(0, cy, cz)]
    for a in np.linspace(a0, a1, 30):
        t = min((cy - Y_FRONT) / math.cos(a), (cz - Z_FL) / math.sin(a)); pts.append((0, cy - t * math.cos(a), cz - t * math.sin(a)))
    W.poly(pts, fc=BL, ec="none", alpha=0.10, z=50)
    W.poly([(0, cy - 12, cz - 20), (0, cy + 17, cz - 20), (0, cy + 17, cz + 20), (0, cy - 12, cz + 20)], fc=BL, ec="k", lw=0.3, z=80)
    W.poly([(0, Y_REAR + 44, 150), (0, Y_REAR + 194, 150), (0, Y_REAR + 194, 1110), (0, Y_REAR + 44, 1110)], fc="#F3E3D3", ec=NEU, lw=0.5, z=30)
    W.text((0, Y_REAR + 119, 500), "E-Box (v12, hinten)", 3.3, color=NEU, rot=90)
    head_side(W, 0.0, 150.0, color="0.45")
    W.dim((0, Y_REAR + 194, 0), (0, Y_REAR + 194, cz), -7.0, "900 über dem Bett")
    W.leader((0, Y_ROW + 20, Z_TIP + 80), -34, 34, "Werkzeuge in den Docks:\n17 … 27° unter der\nWaagerechten", fs=3.3)
    W.leader((0, 60, 0), 34, -44, "Bett: 54 … 77° unter der Waagerechten", fs=3.3)
    W.leader((0, cy - 12, cz + 10), -34, 26, "K1 / K2: 45° nach unten,\nBildwinkel senkrecht 67°", fs=3.3, color=BL)
    W.text((0, Y_FRONT - 70, 300), "Tür", 3.6, bold=True, rot=90)
    s.text(252, 276, "Schnitt 1 : 10 (Blick von rechts)", 4.4, bold=True)
    # ---- Detail Kameratasche 1 : 1: Ursprung = Innenflaeche der Rueckwand in Kamerahoehe, +x zur E-Box
    X0, Y0 = 262.0, 76.0; ax = s.ax; dp = lambda x, v: (X0 + x, Y0 + v)
    PG = lambda pts, **kw: ax.add_patch(Polygon([dp(*q) for q in pts], closed=True, **kw))
    for v0, v1 in ((26.0, 40.0), (-30.0, -8.0)):
        PG([(0, v0), (2, v0), (2, v1), (0, v1)], fc="#9AA3AD", ec="k", lw=0.3, zorder=60); PG([(2, v0), (42, v0), (42, v1), (2, v1)], fc="#F4E7B5", ec="0.4", lw=0.3, zorder=59, hatch="....")
        PG([(42, v0), (44, v0), (44, v1), (42, v1)], fc="#9AA3AD", ec="k", lw=0.3, zorder=60)
    ax.plot([X0, X0 + 44], [Y0 + 26, Y0 + 26], color="k", lw=0.5, zorder=61); ax.plot([X0, X0 + 44], [Y0 - 8, Y0 - 8], color="k", lw=0.5, zorder=61)          # Auskleidung des Durchbruchs
    a = np.array([-math.cos(math.radians(45)), -math.sin(math.radians(45))]); n = np.array([-a[1], a[0]]); L = np.array([-6.0, 4.0]); G = L + a * 3.0
    g0, g1 = G - n * 15.0, G + n * 15.0
    PG([(0, 26), (g0[0], 26), tuple(g0), tuple(g1), (0, g1[1])], fc="white", ec="k", lw=0.6, zorder=62)                                                   # Erker
    ax.plot([X0 + g0[0], X0 + g1[0]], [Y0 + g0[1], Y0 + g1[1]], color="#3A8FB7", lw=1.6, zorder=63)                                                      # Glas
    B = L - a * 9.5; PG([tuple(B + n * 12.5), tuple(B - n * 12.5), tuple(B - n * 12.5 - a * 1.2), tuple(B + n * 12.5 - a * 1.2)], fc="#2E7D32", ec="k", lw=0.3, zorder=66)
    PG([tuple(L + n * 4.2), tuple(L - n * 4.2), tuple(B - n * 4.2), tuple(B + n * 4.2)], fc="#333333", ec="k", lw=0.3, zorder=65)
    for da in (-FOV_V / 2, FOV_V / 2):
        r = math.radians(225 + da); ax.plot([X0 + L[0], X0 + L[0] + 34 * math.cos(r)], [Y0 + L[1], Y0 + L[1] + 34 * math.sin(r)], color=BL, lw=0.35, zorder=64)
    ax.plot([X0 + B[0] + 4, X0 + 20, X0 + 52], [Y0 + B[1] + 4, Y0 + 20, Y0 + 20], color="#C8A24A", lw=1.0, zorder=64)                                    # Flachbandkabel
    T = lambda x, v, t, **kw: ax.text(X0 + x, Y0 + v, t, fontsize=3.3, zorder=96, va="center", linespacing=1.1, **kw)
    T(-30, 34, "Kammer (bis 60 °C)", ha="right", fontweight="bold"); T(50, 34, "E-Box (kühl)", fontweight="bold")
    T(50, 8, "Tasche zur E-Box offen: Kamera\nvon hinten zugänglich, liegt in\nder kühlen Luft der E-Box;\nFlachbandkabel zum Pi")
    T(-30, 16, "Erker aus Alublech", ha="right"); T(-30, -6, "Sichtfenster Borosilikat\n30 x 30, 45° geneigt", ha="right"); T(-30, -22, "Bildwinkel 67°", ha="right", color=BL); T(4, -34, "Rückwand 44 (Blech 2 / Dämmung 40 / Blech 2)")
    ax.plot([X0 - 29, X0 - 14], [Y0 + 16, Y0 + 26], color="k", lw=0.25, zorder=95); ax.plot([X0 - 29, X0 + G[0]], [Y0 - 6, Y0 + G[1]], color="k", lw=0.25, zorder=95)
    s.text(212, 122, "Kameratasche in der Rückwand 1 : 1", 4.2, bold=True)
    # ---- Tabellen und Text
    rows = [("K1, K2", "Raspberry Pi Camera Module 3 Wide", "12 MP (Sony IMX708), Autofokus, 102° x 67°", "25 x 24 x 12,4", "CSI; Betrieb 0 … 50 °C"),
            ("Rechner", "Raspberry Pi 5 (in der E-Box)", "2 MIPI-Anschlüsse für K1 und K2, Display 13,3\" über HDMI", "", "Kabel K1 / K2 je ca. 0,3 m")]
    s.table(22, 68, (14, 48, 78, 22, 32), rows, header=("Pos.", "Modell", "Daten", "Maße", "Anschluss / Grenze"), fs=3.4, rh=4.4)
    s.note(22, 50, ["Fehlererkennung: Obico (moonraker-obico für Klipper) wertet das Bild der ersten eingetragenen Kamera aus (K1), K2 läuft als zweites Bild mit;",
                    "    Auswertung in der Obico-Cloud oder auf einem eigenen Rechner im Netz.",
                    "Werkzeughalter: beide Kameras sehen alle 8 Docks. Die Prüfung „Werkzeug im Dock / am Kopf“ ist keine Obico-Funktion –",
                    "    die schreibe ich später als eigenes Klipper-Makro mit Bildvergleich.",
                    "Display: gewählt ist 13,3\" HDMI oben mittig (Blatt 6, Ort A) – damit bleiben beide MIPI-Anschlüsse des Pi 5 für K1 und K2 frei.",
                    "Offen: Obico ist auf übliche Drucker trainiert; ob die Erkennung bei geneigtem Bett / Kopf zuverlässig bleibt, zeigt erst der Betrieb.",
                    "    Beleuchtung (LED-Leiste oben) und genaue Lage der Taschen (Kabel, Riemen von Turm C) kommen in der CAD-Version."], "Auswertung und Anschluss", fs=3.4, lh=3.5)
    return s

if __name__ == "__main__":
    fn = os.path.join(OUT, "k12_nachtrag.pdf")
    for nm, c in CAM.items():
        pts = [(R_PLATE * math.cos(a), R_PLATE * math.sin(a), 0.0) for a in np.linspace(0, 2 * math.pi, 37)] + [((i - 3.5) * 50.0, Y_ROW, z) for i in range(8) for z in (Z_TIP, Z_TIP + TOOL_H)] + [(R_PRINT * math.cos(a), R_PRINT * math.sin(a), 500.0) for a in np.linspace(0, 2 * math.pi, 13)]
        print(nm, "sieht", sum(in_view(c, q) for q in pts), "von", len(pts), "Pruefpunkten (Bettrand, Docks unten / oben, Bauraum oben)")
    with PdfPages(fn) as pdf:
        for i, f in ((8, blatt8), (9, blatt9)):
            if len(sys.argv) > 1 and str(i) not in sys.argv[1:]: continue
            f().save(pdf, os.path.join(OUT, f"k12_blatt{i}.png")); print("Blatt", i, flush=True)
    print(fn)
