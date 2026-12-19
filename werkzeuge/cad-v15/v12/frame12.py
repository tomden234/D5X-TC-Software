"""D5X-TC v12 - Baugruppe 1: Rahmen und Tuerme (fertigungsgenau).   python3 -m v12.frame12 [--step]
Welt = v7-Rahmen (Tuer / Docks bei -y, z = 0 Druckebene).  Turm lokal: x tangential, y zur Maschinenmitte, z; Ursprung auf R 400 (Schienen-Anschraubebene y = 20 = R 380, wie v5 ... v10).
Teil = dict(name, grp, shape, col, bez, norm, mat, src, key ...) - gleiche Koerper teilen sich `mbase` (Instanzen im STEP)."""
import math, os, sys
import numpy as np
import cadquery as cq
from . import norm12 as N
from .norm12 import loc, frame, box, cyl, prism, cut, fuse

# ---------------------------------------------------------------- Parameter (v12, aus v7/machine7.py uebernommen bzw. gerundet)
SA = math.degrees(math.atan2(193.0, 870.5))        # Seitenwand 12,50 Grad gegen y
XF, XB, YFP, YBP = 487.0, 294.0, -443.5, 467.0      # Pfostenmitten vorn (+-XF, YFP) / hinten (+-XB, YBP)
Z_CAST, Z_BASE, Z_FLOOR, Z_TOPP = -445.0, -380.0, -300.0, 1421.0
T_BP, T_TP = 10.0, 6.0                              # Bodenplatte / Kopfplatte
RINGS = (500.0, 1080.0)                             # Ringe 40x40 (Mitte): Tuersturz / oberer Ring
Z_HOLM = 805.0                                      # Traegerholm der Spuleneinheit (nur Front), Oberkante 825
TOW = dict(C=90.0, A=210.0, B=330.0); TOW_R0, TOW_SH = 400.0, 8.0     # Turmprofil 8 weiter aussen als v10: Platz fuer den Schienentraeger
ZC_MIN, ZC_MAX = 425.0, 1299.0                      # Stand 01.12.: Wagen 15 tiefer (Bett bis 30 Grad: tiefste Wagenlage 416) -> Umlenkrolle bei z 365
Z_DRIVE, Z_IDLER = ZC_MAX + 92.0, ZC_MIN - 60.0
RAIL_L, RAIL_Z0, RAIL_X = 1550.0, -212.0, 25.0
AP_Z = (-230.0, 1350.0)                             # Schienentraeger Flach 80 x 8
PUL_X, BELT_Y = 66.0, 0.0                          # Scheibe 66 neben der Turmmitte; Riemenebene y 0 (8 naeher zur Mitte: Luft zur Seitenwand an Turm A / B)
L_SIDE = 875.0                                      # Seitenprofile gerade geschnitten (Nutzer 30.11. 11:05), Anschluss ueber gedruckte Eckverbinder
COL = dict(druck="#F0A85A", prof="#C9CDD2", plate="#AEB7C2", rail="#8D939A", cnc="#6F9BD8", cncr="#E0806F", motor="#3F4046", steel="#BFC2C7", wink="#9AA3AD", belt="#2A2A2A", scr="#55585E", sheet="#D9B36C")
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
U3 = lambda a: np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
EZ = np.array([0, 0, 1.0])

BED_SCR = dict(A=-1.0, B=1.0, C=-1.0); BED_ROT = dict(A=-42.5, B=42.5, C=0.0); Y_SPI = 78.0     # v12: Spindelachse Turm lokal (0, 78)
def bed_drive(n):
    """Spindelachse des Bettantriebs am Turm n (Weltpunkt) und Drehlage von Motorlaterne / Motor (an A und B parallel zur Seitenwand gedreht)."""
    R, _ = tower_frame(n); a = math.radians(BED_ROT[n]); Rz = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1.0]])
    return tw(n, (0.0, Y_SPI, 0.0)), R, R                       # v12: Spindel mittig vor dem Turm (R 322), Laterne nicht gedreht
def tower_frame(n):
    u = U3(TOW[n]); return np.column_stack([np.cross(-u, EZ) * -1.0 if False else np.array([-u[1], u[0], 0.0]), -u, EZ]), TOW_R0 * u
def tw(n, p):
    R, t = tower_frame(n); return R @ np.asarray(p, float) + t
def to_local(n, pw):
    R, t = tower_frame(n); return R.T @ (np.asarray(pw, float) - t)

class Asm:
    def __init__(self): self.parts = []; self.holes = {}
    def add(self, name, grp, base, R=None, t=(0, 0, 0), col="prof", bez=None, norm="", mat="", src="Fertigungsteil", dim="", key=None, alpha=1.0):
        R = np.eye(3) if R is None else np.asarray(R, float); t = np.asarray(t, float)
        self.parts.append(dict(name=name, grp=grp, shape=base.moved(loc(R, t)), col=COL.get(col, col), alpha=alpha, mkey=key or id(base), mbase=base, mR=R, mt=t,
                               bez=bez or name, norm=norm, mat=mat, src=src, dim=dim))
    def at(self, name, grp, base, o, ez, ex, **kw): R, t = frame(o, ez, ex); self.add(name, grp, base, R, t, **kw)
    # ---- Verbindungselemente
    def screw(self, name, size, L, o, ez, typ="iso4762", wash=True, grp="Schrauben"):
        """Kopfauflage bei o, Schaft nach -ez.  Mit Scheibe: Scheibe bei o, Kopf darueber."""
        ez = np.asarray(ez, float); ex = np.array([1.0, 0, 0]) if abs(ez[0]) < 0.9 else np.array([0, 1.0, 0]); h = N.WASH_T[size] if (wash and typ == "iso4762") else 0.0
        nm = {"iso4762": "Zylinderschraube ISO 4762", "iso10642": "Senkschraube ISO 10642", "iso7380_1": "Linsenschraube ISO 7380-1"}[typ]
        self.at(name, grp, N.screw(size, L, typ), np.asarray(o, float) + ez * h, ez, ex, col="scr", bez=f"{nm} {size} x {L:g}", norm={"iso4762": "ISO 4762", "iso10642": "ISO 10642", "iso7380_1": "ISO 7380-1"}[typ] + f" {size}x{L:g} 8.8", mat="Stahl verzinkt", src="Norm (cq_warehouse)")
        if h: self.at(name + "_Scheibe", grp, N.washer(size), o, ez, ex, col="steel", bez=f"Scheibe ISO 7089 {size}", norm=f"ISO 7089 {size} 200 HV", mat="Stahl verzinkt", src="Norm (ISO-Mass)")
    def tnut(self, name, size, o, n, along, grp="Schrauben"):
        """Nutenstein in der Nut: o auf der Profilaussenflaeche, n Flaechennormale nach aussen, along = Nutrichtung."""
        self.at(name, grp, N.tnut(size), o, n, along, col="steel", bez=f"Nutenstein Nut 10 {size}", norm=f"Bosch Rexroth Nut 10, {size} (z. B. 3 842 530 28x)", mat="Stahl verzinkt", src="Katalogmass modelliert")
    def nut(self, name, size, o, ez, grp="Schrauben"):
        ez = np.asarray(ez, float); ex = np.array([1.0, 0, 0]) if abs(ez[0]) < 0.9 else np.array([0, 1.0, 0])
        self.at(name, grp, N.nut(size), o, ez, ex, col="steel", bez=f"Sechskantmutter ISO 4032 {size}", norm=f"ISO 4032 {size} 8", mat="Stahl verzinkt", src="Norm (cq_warehouse)")
    def slot_joint(self, name, size, L, o, n, along, thick, wash=True, typ="iso4762"):
        """Schraube durch ein Teil der Dicke thick (liegt auf der Profilflaeche bei o, Normale n) in einen Nutenstein."""
        self.screw(name, size, L, np.asarray(o, float) + np.asarray(n, float) * (thick if typ != "iso10642" else thick), n, typ, wash); self.tnut(name + "_Nutenstein", size, o, n, along)
    def winkel(self, name, o, n_face, to_post):
        """Bosch Winkel 40x40 mit Befestigungssatz: Ecke o, liegt auf der Strebenflaeche mit Normale n_face, Pfostenflaeche in Richtung to_post."""
        ez = np.asarray(n_face, float); ey = np.asarray(to_post, float)
        self.at(name, "Verbinder", N.winkel(), o, ez, np.cross(ey, ez), col="wink", bez="Winkel 40x40 mit Befestigungssatz (2 Hammerschrauben M8, 2 Bundmuttern)", norm="Bosch Rexroth 3 842 529 383", mat="Alu-Druckguss / Stahl verzinkt", src="Hersteller-STEP")

def prof(A, name, kind, p0, p1, up, m=(0.0, 0.0), grp="Rahmen", note=""):
    """Profil von p0 nach p1 (Mittellinie); lokale x-Achse (80er-Richtung) nach up."""
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); L = float(np.linalg.norm(p1 - p0))
    R, t = frame(p0, p1 - p0, up)
    A.add(name, grp, N.profile(kind, L, *m), R, t, col="prof", bez=f"Strebenprofil {kind}", norm=f"Bosch Rexroth {N.PROF[kind][1]} / {L:.1f}", mat="EN AW-6060 T66 eloxiert", src="Hersteller-STEP (Querschnitt), Zuschnitt",
          dim=f"L = {L:.1f}, gerade geschnitten" + (f", Gehrung {abs(m[0]):.1f} Grad beidseitig" if m[0] else "") + (", " + note if note else ""))
    return L

def csk(p, n, d, dk):
    """Senkung 90 Grad: Spitze innen, Flaeche bei p, Normale n nach aussen (Kopfseite)."""
    p = np.asarray(p, float); n = np.asarray(n, float); h = (dk - d) / 2.0
    c = cq.Solid.makeCone(d / 2.0, dk / 2.0 + 0.3, h + 0.3, cq.Vector(*(p - n * h)), cq.Vector(*n))
    return c
def hole(p, n, d, L=60.0):
    p = np.asarray(p, float); n = np.asarray(n, float); return cyl(p - n * L, p + n * L, d / 2.0)
def hull2(pts):
    from scipy.spatial import ConvexHull
    P = np.asarray(pts, float)[:, :2]; return P[ConvexHull(P).vertices]

OUTLINE = [(XF + 20, YFP - 20), (XF + 20, YFP + 20), (XB + 20, YBP - 20), (XB + 20, YBP + 20), (-XB - 20, YBP + 20), (-XB - 20, YBP - 20), (-XF - 20, YFP + 20), (-XF - 20, YFP - 20)]
POSTS = dict(VR=(XF, YFP), VL=(-XF, YFP), HR=(XB, YBP), HL=(-XB, YBP))
def side_line(sg):
    a = np.array([sg * XF, YFP + 20.0, 0.0]); b = np.array([sg * XB, YBP - 20.0, 0.0]); d = (b - a) / np.linalg.norm(b - a); return a, b, d
def tower_holes(n): return [tw(n, (sx * 20.0, -TOW_SH, 0.0))[:2] for sx in (-1, 1)]
def plate_holes():
    """(Punkt, Art) fuer Boden- und Kopfplatte: Schrauben M8 in die Nuten der Ringprofile."""
    H = [((x, YFP), "F") for x in (-300, -150, 0, 150, 300)] + [((x, YBP), "B") for x in (-150, 0, 150)]
    for sg in (-1, 1):
        a, b, d = side_line(sg); L = np.linalg.norm(b - a); H += [(tuple((a + d * s)[:2]), "S") for s in np.linspace(120.0, L - 120.0, 5)]
    return H

def motor_bracket(s):
    """Antriebsbock (Turm lokal, Scheibenmitte bei x = s 66, y = BELT_Y, z = 0): geschlossenes U - Motorplatte innen, Lagerwange aussen (MR105 auf dem Wellenende),
    Deckrippe; Flansch an der Turmseite mit 2 x M8 unterhalb der Wange.  Motor fest (kein Spannen am Motor)."""
    xs = s * PUL_X; yb = BELT_Y; yp0, yp1 = yb + 14.25, yb + 20.25; yc0, yc1 = yb - 12.75, yb - 7.25
    rib = cq.Workplane("XY").polyline([(s * 40, yc0), (s * 74.5, yc0), (s * 90, yp0), (s * 90, yp1), (s * 40, yp1)]).close().extrude(4.0).translate((0, 0, 25.0)).val()
    f = fuse(box(s * 40, s * 46, -28, yp1, -62, 29), box(s * 40, s * 90, yp0, yp1, -30, 29), box(s * 46, s * 74.5, yc0, yc1, -12, 29), rib)
    f = cut(f, cyl((xs, yp0 - 1, 0), (xs, yp1 + 1, 0), 11.1), cyl((xs, yc0 - 1, 0), (xs, yc1 + 1, 0), 3.5), cyl((xs, yc1 - 4.0, 0), (xs, yc1 + 1, 0), 5.0))
    for dx in (-15.5, 15.5):
        for dz in (-15.5, 15.5): f = f.cut(cyl((xs + dx, yp0 - 1, dz), (xs + dx, yp1 + 1, dz), 1.7))
    for dz in (-15.5, 15.5): f = f.cut(cyl((xs - s * 15.5, yc0 - 1, dz), (xs - s * 15.5, yc1 + 1, dz), 3.5))         # Durchgriff fuer die inneren Motorschrauben
    for z in DRV_SCR: f = f.cut(hole((s * 46, -TOW_SH, z), (s, 0, 0), 9.0, 10))
    return f
DRV_SCR = (-28.0, -52.0); TEN_SCR = (36.0, -52.0)
def tension_block(s):
    """Spannbock (Turm lokal, Rollenmitte nominal bei x = s 66, y = BELT_Y, z = 0): Flansch an der Turmseite, zwei Fuehrungswangen, Bruecke mit Durchgang fuer den Spannbolzen."""
    yb = BELT_Y
    f = fuse(box(s * 40, s * 46, -28, yb + 15.4, -62, 46), box(s * 46, s * 58, yb + 11.4, yb + 15.4, -40, 22), box(s * 46, s * 58, yb - 15.4, yb - 11.4, -40, 22),
             box(s * 46, s * 58, yb - 15.4, yb + 15.4, -40, -32), box(s * 58, s * 76, yb - 11.2, yb + 11.2, -40, -32))
    f = f.cut(cyl((s * PUL_X, yb, -45), (s * PUL_X, yb, -25), 2.75))
    for z in TEN_SCR: f = f.cut(hole((s * 46, -TOW_SH, z), (s, 0, 0), 9.0, 10))
    return f
def tension_yoke(s):
    """Spannschlitten: Gabel um die Umlenkrolle (Stift 5 x 22), gleitet zwischen den Fuehrungswangen, Gewinde M5 im Steg fuer den Spannbolzen.  Spannweg +4 / -8."""
    yb = BELT_Y
    f = fuse(box(s * 46.3, s * 76, yb + 7.2, yb + 11.2, -24, 10), box(s * 46.3, s * 76, yb - 11.2, yb - 7.2, -24, 10), box(s * 46.3, s * 76, yb - 11.2, yb + 11.2, -24, -17))
    return cut(f, cyl((s * PUL_X, yb - 12, 0), (s * PUL_X, yb + 12, 0), 2.5), cyl((s * PUL_X, yb, -25), (s * PUL_X, yb, -16), 2.1))
def _poly(pts, z0, z1): return prism([p[:2] for p in pts], z0, z1)
def eck40(k):
    """Eckverbinder 40 (gedruckt): Keil zwischen Pfostenflaeche und gerade geschnittenem Seitenprofil, Laschen ueber und unter dem Profil (je 1 x M8 in die Profilnut),
    Laschen am Pfosten (je 1 x M8 in die Pfostennut), Rippen.  Welt-Koordinaten, z = 0 in Profilmitte."""
    x, y = POSTS[k]; sg = 1.0 if x > 0 else -1.0; front = y < 0; a, b, d = side_line(sg); e = (np.linalg.norm(b - a) - L_SIDE) / 2
    A_ = (a if front else b); dd = (d if front else -d); w = np.array([dd[1], -dd[0], 0.0]); E = A_ + dd * e; yf = A_[1]; sy = 1.0 if front else -1.0
    q = [np.array([x - 20, yf, 0]), np.array([x + 20, yf, 0])]
    f = prism(hull2(q + [E + 20 * w, E - 20 * w]), -20, 20)
    for z0, z1, zt in ((20, 26, 1.0), (-26, -20, -1.0)):
        f = f.fuse(prism(hull2(q + [E + 20 * w + 50 * dd, E - 20 * w + 50 * dd]), z0, z1)).fuse(box(x - 20, x + 20, yf, yf + sy * 6, min(zt * 20, zt * 60), max(zt * 20, zt * 60)))
        for xr in (-15.0, 15.0): f = f.fuse(cq.Workplane("YZ").polyline([(yf + sy * 6, zt * 26), (yf + sy * 6, zt * 56), (yf + sy * 24, zt * 26)]).close().extrude(2.5, both=True).translate((x + xr, 0, 0)).val())
    f = f.clean(); hp = E + dd * 32
    f = cut(f, hole((hp[0], hp[1], 0), EZ, 9.0, 40).cut(box(-2000, 2000, -2000, 2000, -19.9, 19.9)), hole((x, yf, 43), (0, 1, 0), 9.0, 12), hole((x, yf, -43), (0, 1, 0), 9.0, 12))
    return f, hp, dd, yf, sy
def eck80(k):
    """Eckverbinder 80 (gedruckt) fuer Grund- und Kopfrahmen 40x80: Keil + Aussenlasche um die Ecke (2 x M8 in die Pfostennut aussen, 2 x M8 in die beiden Aussennuten des Seitenprofils)."""
    x, y = POSTS[k]; sg = 1.0 if x > 0 else -1.0; front = y < 0; a, b, d = side_line(sg); e = (np.linalg.norm(b - a) - L_SIDE) / 2
    A_ = (a if front else b); dd = (d if front else -d); w = np.array([dd[1], -dd[0], 0.0]) * (1.0 if (np.array([dd[1], -dd[0]]) @ np.array([sg, 0.0])) > 0 else -1.0)      # w nach aussen
    E = A_ + dd * e; yf = A_[1]; sy = 1.0 if front else -1.0; xo = x + sg * 20
    q = [np.array([x - 20, yf, 0]), np.array([x + 20, yf, 0])]
    f = prism(hull2(q + [E + 20 * w, E - 20 * w]), -40, 40)
    t = (xo + sg * 5 - (E + 25 * w)[0]) / dd[0]; c = E + 25 * w + dd * t                    # Knick der Aussenlasche
    pts = [np.array([xo, yf - sy * 40, 0]), np.array([xo + sg * 5, yf - sy * 40, 0]), c, E + 25 * w + 50 * dd, E + 20 * w + 50 * dd, E + 20 * w, np.array([xo, yf, 0])]
    f = f.fuse(prism([p[:2] for p in (pts if (sg * sy) > 0 else pts[::-1])], -40, 40)).clean(); hp = E + dd * 32
    for z in (-20, 20): f = cut(f, hole((xo, yf - sy * 20, z), (1, 0, 0), 9.0, 12), hole((hp[0] + 20 * w[0], hp[1] + 20 * w[1], z), w, 9.0, 12))
    return f, hp, w, xo, yf - sy * 20
def rail_carrier():
    """Schienentraeger Flach 80 x 8 (Turm lokal): Gewinde M3 fuer 2 Schienen (x +-25, Teilung 40), Senkungen M6 (x +-20, Teilung 160) in die Turmnuten."""
    p = box(-40, 40, 12, 20, AP_Z[0], AP_Z[1])
    for sx in (-1, 1):
        for z in N.rail_holes(RAIL_L): p = p.cut(cyl((sx * RAIL_X, 10, RAIL_Z0 + z), (sx * RAIL_X, 22, RAIL_Z0 + z), 1.25))
        for z in AP_SCREWS: p = cut(p, cyl((sx * 20, 10, z), (sx * 20, 22, z), 3.3), csk((sx * 20, 20, z), (0, 1, 0), 6.6, 12.6))
    return p
AP_SCREWS = [RAIL_Z0 + 35.0 + 160.0 * j for j in range(10)]

def build():
    A = Asm(); zb, zt = Z_BASE, Z_TOPP
    # ================================================================ Pfosten + Rollen
    for k, (x, y) in POSTS.items():
        prof(A, f"Pfosten_{k}", "40x40L", (x, y, zb), (x, y, zt), (1, 0, 0), note="beide Stirnseiten Gewinde M12 x 25 in die Zentralbohrung")
        A.at(f"Lenkrolle_{k}", "Rahmen", N.caster(), (x, y, zb), EZ, (0, 1, 0) if x > 0 else (0, -1, 0), col="motor", bez="Lenkrolle 50 mit Feststeller, Gewindezapfen M12 x 20, Bauhoehe 65", norm="Katalogteil (Bauhoehe 65, Zapfen M12)", mat="PA / Stahl", src="Massbild modelliert")
        A.screw(f"Schraube_Kopfplatte_Pfosten_{k}", "M12", 25, (x, y, zt + T_TP), EZ)
    # ================================================================ Rahmen vorn / hinten (rechtwinklig, Bosch-Winkel)
    def cross(name, kind, y, xh, zc, wtop, wbot):
        up = EZ if kind == "40x80L" else EZ; hz = 40.0 if kind == "40x80L" else 20.0
        prof(A, name, kind, (-xh + 20, y, zc), (xh - 20, y, zc), up)
        for sg in (-1, 1):
            if wtop: A.winkel(f"Winkel_{name}_{'LR'[sg > 0]}_oben", (sg * (xh - 20), y, zc + hz), EZ, (sg, 0, 0))
            if wbot: A.winkel(f"Winkel_{name}_{'LR'[sg > 0]}_unten", (sg * (xh - 20), y, zc - hz), -EZ, (sg, 0, 0))
    for nm, y, xh in (("vorn", YFP, XF), ("hinten", YBP, XB)):
        cross(f"Grundrahmen_{nm}", "40x80L", y, xh, zb + 40, True, False)
        cross(f"Kopfrahmen_{nm}", "40x80L", y, xh, zt - 40, False, True)
        cross(f"Ring_{nm}_500" if nm == "hinten" else "Tuersturz_500", "40x40L", y, xh, RINGS[0], False, True)
        cross(f"Ring_{nm}_1080", "40x40L", y, xh, RINGS[1], False, True)
    cross("Traegerholm_Spuleneinheit_805", "40x40L", YFP, XF, Z_HOLM, False, True)
    # ================================================================ Seiten: gerade geschnitten (875), gedruckte Eckverbinder an den Pfosten
    DR = dict(bez=None, mat="PA12-CF gedruckt (oder PC-CF), 100 % Fuellung an den Schraubstellen", src="Fertigungsteil (3D-Druck)")
    for sg in (-1, 1):
        a, b, d = side_line(sg); sd = "LR"[sg > 0]; e = (np.linalg.norm(b - a) - L_SIDE) / 2
        for nm, kind, zc in (("Grundrahmen", "40x80L", zb + 40), ("Kopfrahmen", "40x80L", zt - 40), ("Ring_500", "40x40L", RINGS[0]), ("Ring_1080", "40x40L", RINGS[1])):
            prof(A, f"{nm}_Seite_{sd}", kind, a + d * e + EZ * zc, b - d * e + EZ * zc, EZ)
    for k, (x, y) in POSTS.items():
        sg = 1.0 if x > 0 else -1.0; typ = "A" if (sg > 0) == (y < 0) else "B"
        g, hp, dd, yf, sy = eck40(k)
        for zr in RINGS:
            A.add(f"Eckverbinder40_{k}_{zr:.0f}", "Verbinder", g, t=(0, 0, zr), col="druck", key=("e40", k), bez=f"Eckverbinder 40, Typ {typ} (12,5 Grad)", mat=DR["mat"], src=DR["src"], dim="Keil + 4 Laschen, 4 x D 9")
            for zt_ in (1.0, -1.0):
                A.slot_joint(f"Schraube_Eck40_{k}_{zr:.0f}_Profil_{zt_:.0f}", "M8", 16, (hp[0], hp[1], zr + zt_ * 20), zt_ * EZ, dd, 6.0)
                A.slot_joint(f"Schraube_Eck40_{k}_{zr:.0f}_Pfosten_{zt_:.0f}", "M8", 16, (x, yf, zr + zt_ * 43), (0, sy, 0), EZ, 6.0)
        g, hp, w, xo, ys = eck80(k)
        for nm, zc in (("Grundrahmen", zb + 40), ("Kopfrahmen", zt - 40)):
            A.add(f"Eckverbinder80_{k}_{nm}", "Verbinder", g, t=(0, 0, zc), col="druck", key=("e80", k), bez=f"Eckverbinder 80, Typ {typ} (12,5 Grad)", mat=DR["mat"], src=DR["src"], dim="Keil + Aussenlasche 5, 4 x D 9")
            for z in (-20, 20):
                A.slot_joint(f"Schraube_Eck80_{k}_{nm}_Pfosten_{z}", "M8", 16, (xo, ys, zc + z), (sg, 0, 0), EZ, 5.0)
                A.slot_joint(f"Schraube_Eck80_{k}_{nm}_Profil_{z}", "M8", 16, (hp[0] + 20 * w[0], hp[1] + 20 * w[1], zc + z), w, dd if False else side_line(sg)[2], 5.0)
    # ================================================================ Bodenplatte / Kopfplatte
    bp = prism(OUTLINE, Z_FLOOR, Z_FLOOR + T_BP); tp = prism(OUTLINE, zt, zt + T_TP)
    for k, (x, y) in POSTS.items():
        bp = bp.cut(box(x - 20.5, x + 20.5, y - 20.5, y + 20.5, -400, 0)); sg = 1.0 if x > 0 else -1.0
        bp = bp.cut(box(x - sg * 20, x - sg * 61, y - 20.5, y + 20.5, -400, 0))              # Fenster fuer den Winkel auf dem Grundrahmen
        tp = tp.cut(hole((x, y, zt), EZ, 13.0))
    for (p, kind) in plate_holes():
        for pl, z0, th, nmp in ((0, Z_FLOOR, T_BP, "Bodenplatte"), (1, zt, T_TP, "Kopfplatte")):
            along = (1, 0, 0) if kind in "FB" else side_line(1.0 if p[0] > 0 else -1.0)[2]
            A.slot_joint(f"Schraube_{nmp}_{kind}_{p[0]:.0f}_{p[1]:.0f}", "M8", 20 if pl == 0 else 16, (p[0], p[1], z0), EZ, along, th)
        bp = bp.cut(hole((p[0], p[1], 0), EZ, 9.0, 2000)); tp = tp.cut(hole((p[0], p[1], 0), EZ, 9.0, 2000))
    for n in TOW:
        for q in tower_holes(n):
            bp = bp.cut(hole((q[0], q[1], 0), EZ, 13.0, 2000)); tp = tp.cut(hole((q[0], q[1], 0), EZ, 13.0, 2000))
            A.screw(f"Schraube_Turm_{n}_unten_{q[0]:.0f}", "M12", 30, (q[0], q[1], Z_FLOOR), -EZ); A.screw(f"Schraube_Turm_{n}_oben_{q[0]:.0f}", "M12", 25, (q[0], q[1], zt + T_TP), EZ)
    for n in BED_SCR:                                   # Spindelantriebe des Betts (BG 4a): D 14, 4 x M5 auf Lochkreis 42 (FK10), 4 x M4 auf 42 x 42 (Motorlaterne, gedreht)
        c, Rn, Rl = bed_drive(n); bp = bp.cut(hole((c[0], c[1], 0), EZ, 14.0, 2000))
        for a_ in (45, 135, 225, 315):
            q = c + Rn @ np.array([21 * math.cos(math.radians(a_)), 21 * math.sin(math.radians(a_)), 0]); bp = bp.cut(hole((q[0], q[1], 0), EZ, 4.2, 2000))
        for dx in (-21.0, 21.0):
            for dy in (-21.0, 21.0): q = c + Rl @ np.array([dx, dy, 0]); bp = bp.cut(hole((q[0], q[1], 0), EZ, 3.3, 2000))
    from . import chamber12 as K                    # Gewinde M4 fuer die Bodenlaschen der Kammer-Innenbleche (BG 4b)
    for q in K.floor_holes(): bp = bp.cut(hole((q[0], q[1], 0), EZ, 3.3, 2000))
    bp = bp.cut(box(K.FSLOT[0], K.FSLOT[1], K.FSLOT[2], K.FSLOT[3], Z_FLOOR - 5, Z_FLOOR + T_BP + 5)) if hasattr(K, "FSLOT") else bp      # v12: Kabelschlitz unter dem Schacht
    A.add("Bodenplatte", "Platten", bp, col="plate", bez="Bodenplatte 10", mat="EN AW-5083 (Gussplatte, plan gefraest)", dim="1014 x 951 x 10, Kontur + Bohrbild nach Zeichnung / STEP (Laser oder Wasserstrahl)")
    A.add("Kopfplatte", "Platten", tp, col="plate", bez="Kopfplatte 6", mat="EN AW-5754 H22", dim="1014 x 951 x 6, Kontur + Bohrbild nach Zeichnung / STEP")
    A.holes.update(Bodenplatte=bp, Kopfplatte=tp)
    # ================================================================ Tuerme
    car = rail_carrier(); mb = {s: motor_bracket(s) for s in (-1, 1)}; ib = {s: tension_block(s) for s in (-1, 1)}; yk = {s: tension_yoke(s) for s in (-1, 1)}
    z0t = Z_FLOOR + T_BP
    for n in TOW:
        R, t = tower_frame(n); ex, ey = R[:, 0], R[:, 1]
        prof(A, f"Turm_{n}", "40x80L", tw(n, (0, -TOW_SH, z0t)), tw(n, (0, -TOW_SH, zt)), ex, grp="Tuerme", note="beide Stirnseiten 2 x Gewinde M12 x 25")
        A.add(f"Schienentraeger_{n}", "Tuerme", car, R, t, col="cncr", key="car", bez="Schienentraeger Flach 80 x 8", mat="EN AW-6060 T66 (Flachstange 80 x 8), Auflage plan", dim=f"L = {AP_Z[1] - AP_Z[0]:.0f}; 78 x M3 durchgehend, 20 x Senkung DIN 74 A M6")
        for sx in (-1, 1):
            for j, z in enumerate(AP_SCREWS):
                A.screw(f"Schraube_Schienentraeger_{n}_{sx}_{j}", "M6", 16, tw(n, (sx * 20, 20, z)), ey, "iso10642"); A.tnut(f"Nutenstein_Schienentraeger_{n}_{sx}_{j}", "M6", tw(n, (sx * 20, 12, z)), ey, EZ)
        for s in (-1, 1):
            sd = "12"[s > 0]
            A.add(f"Schiene_{n}{sd}", "Tuerme", N.rail(RAIL_L), R, tw(n, (s * RAIL_X, 20, RAIL_Z0)), col="rail", bez="Profilschiene MGNR15, L = 1550 (E 15 / 15)", norm="HIWIN MGNR15R1550HM", mat="Stahl gehaertet", src="Hersteller-STEP (Querschnitt), Bohrbild nach Katalog")
            for j, z in enumerate(N.rail_holes(RAIL_L)): A.screw(f"Schraube_Schiene_{n}{sd}_{j}", "M3", 12, tw(n, (s * RAIL_X, 25.5, RAIL_Z0 + z)), ey, wash=False)
            # Antrieb oben: Motor fest, Welle im Lager der Aussenwange (doppelt gelagert)
            yb = BELT_Y
            A.add(f"Antriebsbock_{n}{sd}", "Antrieb", mb[s], R, tw(n, (0, 0, Z_DRIVE)), col="cnc", key=("mb", s), bez=f"Antriebsbock {'rechts' if s > 0 else 'links'} (U, Lagersitz MR105)", mat="EN AW-6082 T6, gefraest", dim="50 x 48 x 91; Lagersitz D 10 H7 x 4")
            A.at(f"Motor_{n}{sd}", "Antrieb", N.nema17(60.0), tw(n, (s * PUL_X, yb + 20.25, Z_DRIVE)), -ey, ex, col="motor", bez="Schrittmotor NEMA 17, 60 mm, 2 A, 83 Ncm, lange Welle 5 x 35 (mind. 32)", norm="NEMA 17 mit Sonderwelle 5 x 35", src="Datenblattmasse modelliert")
            A.at(f"Scheibe_22Z_{n}{sd}", "Antrieb", N.pulley_at3(), tw(n, (s * PUL_X, yb + 13.75, Z_DRIVE)), -ey, ex, col="steel", bez="Zahnriemenscheibe AT3, 22 Zaehne, fuer Riemen 10, Bohrung 5 H7, Nabe mit 2 x M4, Laenge 20,5", norm="Zahnscheibe AT3, z = 22, Riemenbreite 10, 2 Bordscheiben; Bohrung 5 H7 (Bestellbezeichnung und Lieferbarkeit beim Lieferanten klaeren, sonst Zeichnungsteil)", mat="Aluminium", src="Massbild modelliert")
            A.at(f"Lager_Motorwelle_{n}{sd}", "Antrieb", N.bearing(), tw(n, (s * PUL_X, yb - 7.25, Z_DRIVE)), -ey, ex, col="rail", bez="Rillenkugellager MR105-2Z (5 x 10 x 4)", norm="MR105-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
            for dx in (-15.5, 15.5):
                for dz in (-15.5, 15.5): A.screw(f"Schraube_Motor_{n}{sd}_{dx:.0f}_{dz:.0f}", "M3", 10, tw(n, (s * PUL_X + dx, yb + 14.25, Z_DRIVE + dz)), -ey)
            for z in DRV_SCR: A.screw(f"Schraube_Antriebsbock_{n}{sd}_{z:.0f}", "M8", 16, tw(n, (s * 46, -TOW_SH, Z_DRIVE + z)), s * ex, "iso7380_1", wash=False); A.tnut(f"Nutenstein_Antriebsbock_{n}{sd}_{z:.0f}", "M8", tw(n, (s * 40, -TOW_SH, Z_DRIVE + z)), s * ex, EZ)
            # Umlenkung unten mit Spannschlitten
            A.add(f"Spannbock_{n}{sd}", "Antrieb", ib[s], R, tw(n, (0, 0, Z_IDLER)), col="cnc", key=("ib", s), bez=f"Spannbock {'rechts' if s > 0 else 'links'}", mat="EN AW-6082 T6, gefraest", dim="36 x 43 x 108, Fuehrung 22,8")
            A.add(f"Spannschlitten_{n}{sd}", "Antrieb", yk[s], R, tw(n, (0, 0, Z_IDLER)), col="cncr", key=("yk", s), bez=f"Spannschlitten {'rechts' if s > 0 else 'links'}", mat="EN AW-6082 T6, gefraest", dim="30 x 22,4 x 34; D 5 H7, M5")
            A.at(f"Umlenkrolle_{n}{sd}", "Antrieb", N.idler_at3(), tw(n, (s * PUL_X, yb, Z_IDLER)), ey, ex, col="steel", bez="Umlenkrolle: Zahnscheibe AT3, 22 Zaehne, Breite 14, mit 2 Kugellagern MR105-2Z, Bohrung 5", norm="Zahnscheibe AT3, z = 22, Riemenbreite 10, ohne Nabe, ausgedreht D 10 H7 fuer 2 x MR105-2Z (Zeichnungsteil aus der Katalogscheibe)", mat="Aluminium", src="Massbild modelliert")
            A.at(f"Achsstift_{n}{sd}", "Antrieb", N.pin(5.0, 22.0), tw(n, (s * PUL_X, yb - 11.0, Z_IDLER)), ey, ex, col="steel", bez="Zylinderstift 5 m6 x 22, gehaertet", norm="ISO 8734 5x22", mat="Stahl gehaertet", src="Normmass modelliert")
            A.at(f"Spannbolzen_{n}{sd}", "Antrieb", N.pin(5.0, 35.0), tw(n, (s * PUL_X, yb, Z_IDLER - 52.0)), EZ, ex, col="scr", bez="Gewindestift M5 x 35 (in den Spannschlitten eingeklebt)", norm="ISO 4026 M5x35 45H", mat="Stahl", src="Normmass modelliert")
            A.at(f"Scheibe_Spannbolzen_{n}{sd}", "Antrieb", N.washer("M5"), tw(n, (s * PUL_X, yb, Z_IDLER - 40.0)), -EZ, ex, col="steel", bez="Scheibe ISO 7089 M5", norm="ISO 7089 M5 200 HV", mat="Stahl verzinkt", src="Norm (ISO-Mass)")
            A.nut(f"Spannmutter_{n}{sd}", "M5", tw(n, (s * PUL_X, yb, Z_IDLER - 41.0)), -EZ)
            for z in TEN_SCR: A.screw(f"Schraube_Spannbock_{n}{sd}_{z:.0f}", "M8", 16, tw(n, (s * 46, -TOW_SH, Z_IDLER + z)), s * ex, "iso7380_1", wash=False); A.tnut(f"Nutenstein_Spannbock_{n}{sd}_{z:.0f}", "M8", tw(n, (s * 40, -TOW_SH, Z_IDLER + z)), s * ex, EZ)
            A.add(f"Zahnriemen_{n}{sd}", "Antrieb", N.belt_loop(Z_DRIVE - Z_IDLER, 10.25, 10.0, 0.8), R, tw(n, (s * PUL_X, yb, Z_IDLER)), col="belt", bez="Zahnriemen AT3, 10 mm breit, Stahlcord, offen (Meterware), Zuschnitt 2200", norm="BRECO M 10 AT3 (PU, Stahlcord-Zugtraeger)", mat="Polyurethan / Stahlcord", src="Massbild modelliert")
        # ---- Turmanker auf den Ringen 500 / 1080
        for zr in RINGS:
            ztp = zr + 20.0
            if n == "C":
                a = fuse(box(-38, 38, -87, -28, 0, 5), box(-38, 38, -33, -28, 0, 40))        # Schenkel 59: buendig mit der Ringaussenflaeche (Aussenblech)
                for sx in (-1, 1): a = cut(a, hole((sx * 20, -67, 0), EZ, 9.0, 20), hole((sx * 20, -28, 24), (0, 1, 0), 9.0, 20))
                A.add(f"Turmanker_C_{zr:.0f}", "Verbinder", a, R, tw(n, (0, 0, ztp)), col="sheet", key="ankC", bez="Turmanker C, Winkel 60 x 40 x 5, 76 lang, langer Schenkel auf 59 gekuerzt", mat="EN AW-6060 T66 (L-Profil 60 x 40 x 5)", dim="4 x D 9")
                for sx in (-1, 1):
                    A.slot_joint(f"Schraube_Turmanker_C_{zr:.0f}_Ring_{sx}", "M8", 16, tw(n, (sx * 20, -67, ztp)), EZ, ex, 5.0); A.slot_joint(f"Schraube_Turmanker_C_{zr:.0f}_Turm_{sx}", "M8", 16, tw(n, (sx * 20, -28, ztp + 24)), -ey, EZ, 5.0)
            else:
                sg = 1.0 if n == "B" else -1.0; a_, b_, d_ = side_line(sg); pc = tw(n, (0, -TOW_SH, 0)); f = a_ + d_ * ((pc - a_) @ d_); nrm = np.array([d_[1], -d_[0], 0.0]) * sg
                ring = [to_local(n, f + d_ * u + nrm * v) for u in (-65, 65) for v in (-20, 20)]
                fl = to_local(n, f); sa = 1.0 if fl[0] > 0 else -1.0
                pl = prism(hull2(ring + [(-38, -28, 0), (38, -28, 0), (-38, -70, 0), (38, -70, 0)]), 0, 6.0).cut(box(-sa * 100, sa * 80, -30, 60, -1, 7))      # frei von Turm und Riemen
                hr = [to_local(n, f + d_ * u) for u in (-40, 40)]
                for h in hr: pl = pl.cut(hole((h[0], h[1], 0), EZ, 9.0, 20))
                for sx in (-1, 1): pl = pl.cut(hole((sx * 20, -52, 0), EZ, 6.6, 20))
                edge = min(float((f - tw(n, (sx * 20, -52, 0))) @ nrm) for sx in (-1, 1)) - 20.0          # Abstand der Winkelschrauben zur Ringinnenkante
                assert edge > 8.0, edge
                an = fuse(box(-38, 38, -68, -28, 6, 11), box(-38, 38, -33, -28, 6, 46))
                for sx in (-1, 1): an = cut(an, hole((sx * 20, -52, 6), EZ, 6.6, 20), hole((sx * 20, -28, 30), (0, 1, 0), 9.0, 20))
                A.add(f"Turmankerplatte_{n}_{zr:.0f}", "Verbinder", pl, R, tw(n, (0, 0, ztp)), col="sheet", key=("ankP", n), bez=f"Turmankerplatte {n}", mat="EN AW-5754 H22, 6 mm", dim="Laserteil, 2 x D 9, 2 x D 6,6")
                A.add(f"Turmanker_{n}_{zr:.0f}", "Verbinder", an, R, tw(n, (0, 0, ztp)), col="sheet", key="ankAB", bez="Turmanker A / B, Winkel 40 x 40 x 5, 76 lang", mat="EN AW-6060 T66 (L-Profil 40 x 40 x 5)", dim="2 x D 9, 2 x D 6,6")
                for i, h in enumerate(hr): A.slot_joint(f"Schraube_Turmankerplatte_{n}_{zr:.0f}_{i}", "M8", 16, tw(n, (h[0], h[1], ztp)), EZ, d_, 6.0)
                for sx in (-1, 1):
                    A.screw(f"Schraube_Turmanker_{n}_{zr:.0f}_Platte_{sx}", "M6", 20, tw(n, (sx * 20, -52, ztp + 11)), EZ); A.nut(f"Mutter_Turmanker_{n}_{zr:.0f}_{sx}", "M6", tw(n, (sx * 20, -52, ztp)), -EZ)
                    A.slot_joint(f"Schraube_Turmanker_{n}_{zr:.0f}_Turm_{sx}", "M8", 16, tw(n, (sx * 20, -28, ztp + 30)), -ey, EZ, 5.0)
    return A

def bom(parts):
    B = {}
    for p in parts:
        k = (p["bez"], p["norm"], p["dim"], p["mat"], p["src"]); B.setdefault(k, []).append(p["name"])
    return sorted(((k, v) for k, v in B.items()), key=lambda kv: (kv[0][4] != "Fertigungsteil", kv[0][0], kv[0][1]))

def to_step(parts, fn, name):
    asm = cq.Assembly(name=name); sub = {}
    for p in parts:
        g = p["grp"]
        if g not in sub: sub[g] = cq.Assembly(name=g)
        r, gg, b = [int(p["col"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
        sub[g].add(p["mbase"], name=p["name"], loc=loc(p["mR"], p["mt"]), color=cq.Color(r, gg, b, p.get("alpha", 1.0)))
    for g, a in sub.items(): asm.add(a, name=g)
    asm.save(fn, "STEP"); return os.path.getsize(fn)

if __name__ == "__main__":
    import time; t0 = time.time()
    A = build(); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s")
    for (k, v) in bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v12_BG1_Rahmen_Tuerme.step"); print("STEP", fn, round(to_step(P, fn, "D5X-TC_v12_BG1_Rahmen_Tuerme") / 1e6, 2), "MB", round(time.time() - t0, 1), "s")
