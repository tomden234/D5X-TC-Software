"""D5X-TC Entwurf v13 - Bett mit Riementrieb statt Kugelgewindespindel (NUR Entwurf / Machbarkeit, aendert bed12 nicht).
   D5X_VAR=v12 python3 -m v12.rev13_bett [pose] [--step]      Baugruppe Bett mit neuem Antrieb
   D5X_VAR=v12 python3 -m v12.rev13_bett rechnung              Kraefte, Steifigkeit, Eigenfrequenz, Aufloesung -> out/rev13_bett.json
Kinematik unveraendert (3-PRS, Schlitten auf den Turmschienen, Strebe 90, Kreuzgelenk am Bettstern; Hub -120 ... +150, Bett bis 30 Grad).
Neu je Turm (Turm lokal: x tangential, y zur Mitte, z hoch; Profil y -28 ... 12, Bodenplatte OK -290):
 - zwei offene Zahnriemen BRECO AT3 10 mm Stahlcord in den Ebenen x = +-66 (neben dem Turmprofil, unterhalb der Delta-Spannboecke),
   beide Enden an einem Riemenarm des Schlittens geklemmt (Schlitten wird symmetrisch gezogen, kein Kippmoment um die Turmachse);
 - unten eine Querwelle D 8 (y 36, z -266) mit 2 Scheiben AT3 22 Z, je zweischnittig in 2 x 688-2Z (zwei Lagerboecke auf der Bodenplatte);
 - Untersetzung 3 : 1 mit GT2 9 mm (60 Z auf der Welle, 20 Z am Motor), Riemen 220 mm geschlossen durch einen Schlitz in der Bodenplatte;
 - Motor NEMA 17 mit Federkraftbremse 24 V (haelt stromlos) waagerecht UNTER der Bodenplatte (ausserhalb der warmen Kammer);
 - oben je Riemen eine Umlenkrolle AT3 22 Z im Spannbock am Turmprofil (Seitennut, 2 x M8), gespannt von oben mit M5 (Spannung an der Umlenkrolle, nicht am Motor)."""
import math, os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from . import norm12 as N, frame12 as F, bed12 as B
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, tw, tower_frame, hole, COL, OUT

M = C7.M; RZ = C7.RZ
XB, YS, ZD, ZI = 66.0, 36.0, -266.0, 72.0        # Riemenebene x +-66, Scheibenachsen y 36, Querwelle z -266, Umlenkrolle z 72 (Nennlage)
RP = 10.5                                        # Teilkreisradius AT3 22 Z (Teilkreis 21,0)
Y_F, Y_R = YS + RP, YS - RP                      # Teilungslinie vorderes Trum (geklemmt) / hinteres Trum
T_BK, T_TP = 0.55, 1.85                          # Riemenruecken ausserhalb / Zahnspitzen innerhalb der Teilungslinie (AT3, wie Wagen v12)
Y_ARM = Y_F + T_BK                               # Anlageflaeche Riemenarm (Riemenruecken) y 47,05
ZW = 14.0                                        # Riemenarm z -14 ... +14 um das Drehgelenk
CLZ = (-6.75, 6.75)                              # 2 Klemmplatten (unteres / oberes Riemenende)
CL_X = (57.0, 75.0)                              # 2 x M3 je Klemmplatte (Riemen x 61 ... 71)
Z_PL = F.Z_FLOOR + F.T_BP                        # OK Bodenplatte -290
I_RED = 3.0; R_G60, R_G20 = 38.2 / 2, 12.73 / 2  # GT2 60 Z / 20 Z Teilkreisradius
L_G = 220.0                                      # GT2 9 mm geschlossen, 110 Zaehne (Motor 5 unter der Bodenplatte, Platz fuer den Motorwinkel)
def _ad(L=L_G, R=R_G60, r=R_G20):
    """Achsabstand fuer die Riemenlaenge L (offener Trieb, Naeherung 2. Ordnung)."""
    c = (L - math.pi * (R + r)) / 2.0
    for _ in range(30): c = (L - math.pi * (R + r) - (R - r) ** 2 / c) / 2.0
    return c
AD = _ad(); ZM = ZD - AD                         # Motorachse unter der Bodenplatte
X_MF = 19.0                                      # Motorflansch (Welle nach -x, Ritzel bei x 0)
L_MOT, L_BRK = 60.0, 40.0                        # StepperOnline 17BK05-07 (P-Serie 0,72 Nm, Bremse 0,5 Nm): Laenge mit Bremse ANGENOMMEN 100 (Datenblatt pruefen)
LB_X, LB_Y = (55.0, 70.0), (16.0, 56.0); MW_Y = (9.0, 63.0)            # 4 x M5 Lagerbock in die Bodenplatte
Z_SB = (ZI - 12.0, ZI + 40.0); SB_SCR = (ZI + 6.0, ZI + 32.0)      # Spannbock z 60 ... 112, 2 x M8 in die Seitennut
_c = {}
COL.update(belt="#2A2A2A")

# ---------------------------------------------------------------- Kaufteile (Massbild)
def at3_pulley():
    """Zahnscheibe AT3 22 Z, 10 mm, Bohrung 8 H7 mit 2 Gewindestiften M4 (Massbild wie norm12.pulley_at3, Bohrung 8).  Achse z: Nabe 0 ... 7, Riemenmitte 13,75."""
    if "p" not in _c:
        s = fuse(cyl((0, 0, 0), (0, 0, 7.0), 8.0), cyl((0, 0, 7.0), (0, 0, 8.2), 12.5), cyl((0, 0, 8.2), (0, 0, 19.3), 10.25), cyl((0, 0, 19.3), (0, 0, 20.5), 12.5))
        _c["p"] = cut(s, cyl((0, 0, -1), (0, 0, 21.5), 4.0), cyl((0, 8.5, 3.5), (0, 3.0, 3.5), 2.0), cyl((8.5, 0, 3.5), (3.0, 0, 3.5), 2.0))
    return _c["p"]
def at3_idler():
    """Umlenkrolle AT3 22 Z (Zeichnungsteil aus der Scheibe, ohne Nabe) mit 2 x MR105-2Z, Breite 14, Bord D 25.  Achse z, Mitte 0."""
    if "i" not in _c:
        s = fuse(cyl((0, 0, -7), (0, 0, -5.8), 12.5), cyl((0, 0, -5.8), (0, 0, 5.8), 10.25), cyl((0, 0, 5.8), (0, 0, 7), 12.5)); _c["i"] = s.cut(cyl((0, 0, -8), (0, 0, 8), 2.5))
    return _c["i"]
def gt2(z, r_pitch, w=10.0, flange=False, hub=7.0, bore=8.0):
    """GT2-Scheibe (Massbild): Zahnbreite w um z 0, Nabe D 16 auf +z, Bohrung."""
    k = ("g", z, flange, bore)
    if k not in _c:
        ro = r_pitch - 0.25; s = cyl((0, 0, -w / 2), (0, 0, w / 2), ro).fuse(cyl((0, 0, w / 2), (0, 0, w / 2 + hub), min(8.0, ro + 1.5) if z > 30 else 8.0))
        if flange: s = s.fuse(cyl((0, 0, -w / 2 - 1.0), (0, 0, -w / 2), ro + 2.5)).fuse(cyl((0, 0, w / 2), (0, 0, w / 2 + 1.0), ro + 2.5))
        _c[k] = s.clean().cut(cyl((0, 0, -w), (0, 0, w + hub + 1), bore / 2))
    return _c[k]
def ring(d, D, Bw): return cyl((0, 0, -Bw / 2), (0, 0, Bw / 2), D / 2).cut(cyl((0, 0, -Bw), (0, 0, Bw), d / 2))
def motor_brk():
    """NEMA 17 mit Federkraftbremse (StepperOnline 17BK05-07: 0,72 Nm, Bremse 0,5 Nm / 24 V / 5 W, stromlos geschlossen, Welle 5 x 24) - Massbild, Laenge mit Bremse ANGENOMMEN 100.
    Lokal wie norm12.nema17: Flansch z 0, Welle +z, Gehaeuse -z."""
    if "m" not in _c: _c["m"] = N.nema17(L_MOT, 24.0).fuse(cyl((0, 0, -L_MOT - L_BRK), (0, 0, -L_MOT), 19.5)).clean()
    return _c["m"]

# ---------------------------------------------------------------- Fertigungsteile (Turm lokal)
def schlitten13():
    """Bettschlitten v13 (7075, Turm lokal, z 0 = Drehgelenk): Platte auf 2 x MGN15H wie v12, OHNE Mutterngehaeuse; Arm mit Gabel fuer das Drehgelenk wie v12, Knotenblech 8 zur Platte;
    beidseitig ein Riemenarm (Steg x 40 ... 53,5, Arm x 53,5 ... 80, Anlage des Riemenrueckens y 47,05) mit 2 x 2 M3 fuer die Klemmplatten."""
    if "s" not in _c:
        Yh = B.Y_HNG; WM = B.WM
        f = fuse(box(-44, 44, 36, 46, -12, WM + 37), box(-12, 12, 46, Yh - 11, -12, 12),
                 box(-16, 16, Yh - 16, Yh - 11, -12, 12), box(-16, -9, Yh - 11, Yh + 9, -12, 12), box(9, 16, Yh - 11, Yh + 9, -12, 12))
        gus = cq.Workplane("YZ").polyline([(46, 12), (46, 62), (58, 62), (Yh - 22, 12)]).close().extrude(4.0, both=True).val()        # Knotenblech 8: Platte -> Arm
        f = f.fuse(gus)
        for s in (-1, 1): f = f.fuse(box(s * 40, s * 53.5, 36, Y_ARM + 6.0, -ZW, ZW)).fuse(box(s * 53.5, s * 80, Y_ARM, Y_ARM + 6.0, -ZW, ZW))
        f = f.clean().cut(cyl((-20, Yh, 0), (20, Yh, 0), 4.0))
        for sx in (-25, 25):
            for dx in (-12.5, 12.5):
                for z in (WM - 12.5, WM + 12.5): f = cut(f, cyl((sx + dx, 30, z), (sx + dx, 50, z), 1.7), cyl((sx + dx, 42.5, z), (sx + dx, 50, z), 3.25))
        for sx in (-30, 30): f = f.cut(cyl((sx, 30, 5.0), (sx, 50, 5.0), 2.1))
        for s in (-1, 1):
            for z in CLZ:
                for x in CL_X: f = f.cut(cyl((s * x, Y_ARM - 1, z), (s * x, Y_ARM + 7, z), 1.25))           # M3 x 6 (Kernloch 2,5) im Riemenarm
        _c["s"] = f
    return _c["s"]
def klemme(s):
    """Klemmplatte AT3 (EN AW-6082, Verzahnung 4 Zaehne in der Klemmflaeche), 24 x 4 x 12,5, 2 x D 3,4.  Turm lokal, Mitte z 0."""
    y1 = Y_F - T_TP; p = box(s * 54, s * 78, y1 - 4.0, y1, -6.25, 6.25)
    for x in CL_X: p = p.cut(cyl((s * x, y1 - 5, 0), (s * x, y1 + 1, 0), 1.7))
    return p
def lagerbock(s):
    """Lagerbock unten (EN AW-6082 T6, gefraest), Turm lokal: Fuss 8 auf der Bodenplatte (4 x M5), zwei Wangen 6 mit Lagersitz 16 H7 x 5 (688-2Z) und Durchgang D 11,
    zwischen den Wangen die Scheibe AT3 (zweischnittig).  Wellenmitte (y 36, z -266)."""
    k = ("lb", s)
    if k not in _c:
        z0 = Z_PL; f = box(s * 44, s * 80, 10, 62, z0, z0 + 8)
        for x0, x1 in ((45.5, 51.5), (73.5, 79.5)):
            f = f.fuse(box(s * x0, s * x1, 22, 50, z0, ZD)).fuse(cyl((s * x0, YS, ZD), (s * x1, YS, ZD), 14.0))
        f = f.clean()
        for x0, x1 in ((45.5, 51.5), (73.5, 79.5)):
            inner = x0 < 60; xs = s * (x1 if inner else x0); xe = s * (x1 - 5.0 if inner else x0 + 5.0)
            f = cut(f, cyl((s * (x0 - 1), YS, ZD), (s * (x1 + 1), YS, ZD), 5.5), cyl((xs + s * (0.01 if inner else -0.01), YS, ZD), (xe, YS, ZD), 8.0))
        for x in LB_X:
            for y in LB_Y: f = f.cut(cyl((s * x, y, z0 - 1), (s * x, y, z0 + 9), 2.75))
        _c[k] = f
    return _c[k]
def motorwinkel():
    """Motorwinkel unter der Bodenplatte (EN AW-6082 T6): Kopfplatte 8 an der Bodenplatte (2 x M5 von unten, Langloecher), Motorplatte 6 (x 13 ... 19) mit Zentrierung D 22,5 als
    Langloch und 4 Langloechern 3,4 x 6 (senkrecht) fuer das Nachstellen, 2 Rippen.  Turm lokal; Motorachse (y 36, z ZM)."""
    if "mw" not in _c:
        zt = F.Z_FLOOR; f = fuse(box(13, 50, 4, 68, zt - 8, zt), box(13, 19, 4, 68, ZM - 26, zt))
        for y in (4.0, 66.0): f = f.fuse(cq.Workplane("XZ").polyline([(19, zt - 8), (46, zt - 8), (19, ZM + 8)]).close().extrude(-2.0).val().translate((0, y, 0)))
        f = f.clean()
        f = f.cut(box(12, 20, YS - 11.25, YS + 11.25, ZM - 14.25, ZM + 14.25))
        for dy in (-15.5, 15.5):
            for dz in (-15.5, 15.5): f = cut(f, box(12, 20, YS + dy - 1.7, YS + dy + 1.7, ZM + dz - 3.0, ZM + dz + 3.0))
        for y in MW_Y: f = f.cut(box(36, 44, y - 2.75, y + 2.75, zt - 9, zt + 1))        # Langloch 5,5 x 8 (x) fuer M5
        _c["mw"] = f
    return _c["mw"]
def spannbock(s):
    """Spannbock oben (EN AW-6082 T6, gefraest), Turm lokal: Flansch 6 an der Seitenflaeche des Turmprofils (2 x M8 in die Seitennut y -8), Rueckwand, zwei Wangen 4 mit
    senkrechtem Langloch 5,2 x 16 fuer die Achse der Umlenkrolle, Kopfsteg mit Durchgang D 5,5 fuer die Spannschraube M5.  Rollenmitte nominal (s 66, 36, 72)."""
    k = ("sb", s)
    if k not in _c:
        z0, z1 = Z_SB
        f = fuse(box(s * 40, s * 46, -28, 12, z0, z1), box(s * 46, s * 81, 0, 6, z0, z1), box(s * 51, s * 55, 0, 52, z0, z1), box(s * 77, s * 81, 0, 52, z0, z1),
                 box(s * 51, s * 81, 20, 52, z1 - 6, z1))
        f = f.cut(box(s * 50, s * 82, 33.4, 38.6, ZI - 6.0, ZI + 10.0)).cut(cyl((s * 66, YS, z1 - 7), (s * 66, YS, z1 + 1), 2.75))
        for z in SB_SCR: f = f.cut(hole((s * 46, -8.0, z), (s, 0, 0), 9.0, 10))
        _c[k] = f
    return _c[k]
def spannschlitten(s):
    """Spannschlitten (EN AW-6082): 2 Laschen 3 neben der Rolle (x 55,4 ... 58,4 / 73,6 ... 76,6) mit D 5 fuer die Achse, Steg oben mit Gewinde M5 fuer die Spannschraube.
    Lokal: Rollenmitte im Ursprung (Turm lokal verschoben)."""
    k = ("ss", s)
    if k not in _c:
        f = fuse(box(s * 55.4, s * 58.4, YS - 9, YS + 9, ZI - 6, ZI + 20), box(s * 73.6, s * 76.6, YS - 9, YS + 9, ZI - 6, ZI + 20), box(s * 55.4, s * 76.6, YS - 9, YS + 9, ZI + 14, ZI + 20))
        _c[k] = cut(f, cyl((s * 55, YS, ZI), (s * 77, YS, ZI), 2.5), cyl((s * 66, YS, ZI + 13), (s * 66, YS, ZI + 21), 2.1))
    return _c[k]
def riemen(s, zh):
    """Offener Riemen AT3 10 je Seite (Turm lokal) fuer die Drehgelenkhoehe zh: vorderes Trum vom Arm nach oben / unten, Bogen oben (Rolle) und unten (Scheibe), hinteres Trum."""
    x0, x1 = s * (XB - 5), s * (XB + 5); xa, xb = min(x0, x1), max(x0, x1); t = T_BK + T_TP
    yf0, yf1 = Y_F - T_TP, Y_F + T_BK; yr0, yr1 = Y_R - T_BK, Y_R + T_TP
    P = [box(xa, xb, yf0, yf1, zh + ZW, ZI), box(xa, xb, yf0, yf1, ZD, zh - ZW), box(xa, xb, yr0, yr1, ZD, ZI)]
    for zc, sg in ((ZI, 1), (ZD, -1)):
        a = cq.Solid.makeCylinder(RP + T_BK, xb - xa, cq.Vector(xa, YS, zc), cq.Vector(1, 0, 0)).cut(cq.Solid.makeCylinder(10.3, xb - xa + 2, cq.Vector(xa - 1, YS, zc), cq.Vector(1, 0, 0)))      # im Bogen nur Ruecken (Zaehne in den Luecken der Scheibe)
        P.append(a.cut(box(xa - 1, xb + 1, -100, 200, zc - sg * 50, zc)))
    r = P[0]
    for q in P[1:]: r = r.fuse(q)
    return r.clean()
def gt2_riemen():
    """GT2 9 mm geschlossen 200 (Massbild): Schleife 60 Z (oben, Querwelle) - 20 Z (unten, Motor) in der Ebene x 0."""
    if "g2" not in _c:
        def loop(r1, r2, t):
            pts = []; d = AD; a = math.asin((r1 - r2) / d)
            for th in np.linspace(-math.pi / 2 - a, math.pi / 2 + a, 24): pts.append((r1 * math.cos(th) * -1 if False else (r1 + t) * math.sin(th), (r1 + t) * math.cos(th)))
            for th in np.linspace(math.pi / 2 + a, 3 * math.pi / 2 - a, 16): pts.append(((r2 + t) * math.sin(th), -d + (r2 + t) * math.cos(th)))
            return pts
        o = cq.Workplane("YZ").polyline(loop(R_G60, R_G20, 1.6)).close().extrude(4.5, both=True).val(); i = cq.Workplane("YZ").polyline(loop(R_G60, R_G20, 0.3)).close().extrude(6.0, both=True).val()
        _c["g2"] = o.cut(i).translate((0, YS, ZD))
    return _c["g2"]
def welle():
    """Querwelle D 8 h6 x 168 (1.4305 / C45 geschliffen), 2 Nuten fuer Sicherungsringe DIN 471-8 aussen, Abflachungen fuer die Gewindestifte.  Achse x."""
    if "w" not in _c: _c["w"] = cyl((-84, YS, ZD), (84, YS, ZD), 4.0)
    return _c["w"]
def achse():
    """Achse der Umlenkrolle: Zylinderschraube M5 x 30 als Achse (Schaft geschliffen) + Mutter - hier als Stift D 5 x 30."""
    if "a" not in _c: _c["a"] = cyl((0, 0, -15), (0, 0, 15), 2.5)
    return _c["a"]

DROP = ("Spindel_", "Mutter_SFU_", "Schraube_Mutter_", "Festlager_FK10_", "Schraube_FK10_", "Kupplung_", "Motor_Bett_", "Motorlaterne_", "Schraube_Motor_Bett_", "Schraube_Laterne_", "Bettschlitten_")
def build(pose="ref"):
    A = B.build(pose); A.parts = [p for p in A.parts if not p["name"].startswith(DROP)]
    sc = schlitten13(); ex_ = np.array([1.0, 0, 0])
    for i, n in enumerate("ABC"):
        R, _ = tower_frame(n); zh = float(A.info["zh"][i]); T = lambda p: tw(n, p)
        A.add(f"Bettschlitten_{n}", "Bettantrieb", sc, R, T((0, 0, zh)), col="cnc", key="bs13", bez="Bettschlitten v13 (Riemen): 2 Riemenarme, ohne Mutterngehaeuse", mat="EN AW-7075 T6, gefraest", dim="160 x 111 x 115; Gabel D 8 H7; 2 x 2 M3 x 6 fuer Klemmplatten")
        for s in (-1, 1):
            sd = "R" if s > 0 else "L"
            for k_, z in enumerate(CLZ):
                A.add(f"Klemmplatte_Bett_{n}{sd}_{k_}", "Bettantrieb", klemme(s), R, T((0, 0, zh + z)), col="cncr", key=("kl13", s), bez="Klemmplatte AT3 fuer Riemenende", mat="EN AW-6082, AT3-Verzahnung gefraest", dim="24 x 4 x 12,5; 2 x D 3,4")
                for x in CL_X: A.screw(f"Schraube_Klemme_Bett_{n}{sd}_{k_}_{x:.0f}", "M3", 12, T((s * x, Y_F - T_TP - 4.0, zh + z)), -R[:, 1], wash=False, grp="Bettantrieb")
            A.add(f"Riemen_Bett_{n}{sd}", "Bettantrieb", riemen(s, zh), R, F.tower_frame(n)[1], col="belt", bez="Zahnriemen BRECO AT3 10 mm Stahlcord, offen, Zuschnitt 800", norm="BRECO AT3 / 10 ST (Meterware)", mat="PU / Stahlcord", src="Massbild modelliert")
            A.add(f"Lagerbock_unten_{n}{sd}", "Bettantrieb", lagerbock(s), R, F.tower_frame(n)[1], col="cnc", key=("lb13", s), bez="Lagerbock unten (zweischnittig)", mat="EN AW-6082 T6, gefraest", dim="36 x 52 x 38; 2 x D 16 H7 x 5; 4 x D 5,5")
            for x in LB_X:
                for y in LB_Y: A.screw(f"Schraube_Lagerbock_{n}{sd}_{x:.0f}_{y:.0f}", "M5", 16, T((s * x, y, Z_PL + 8.0)), R[:, 2], grp="Bettantrieb")
            for x in (48.5, 76.5): A.at(f"Lager_688_Welle_{n}{sd}_{x:.0f}", "Bettantrieb", ring(8.0, 16.0, 5.0), T((s * (x + (1.0 if x < 60 else -1.0) * 0.5), YS, ZD)), R[:, 0], R[:, 1], col="rail", key="b688w", bez="Rillenkugellager 688-2Z (8 x 16 x 5)", norm="DIN 625 688-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
            A.at(f"Scheibe_AT3_unten_{n}{sd}", "Bettantrieb", at3_pulley(), T((s * (XB - 13.75), YS, ZD)), s * R[:, 0], R[:, 1], col="steel", key=("p13", s), bez="Zahnscheibe AT3 22 Z fuer 10 mm, Bohrung 8, 2 x M4", norm="z. B. Maedler / BRECO AT3 22-10 (Bohrung 8 H7 nacharbeiten)", mat="Alu / Stahl", src="Massbild modelliert")
            A.add(f"Spannbock_{n}{sd}", "Bettantrieb", spannbock(s), R, F.tower_frame(n)[1], col="cnc", key=("sb13", s), bez="Spannbock oben fuer die Umlenkrolle", mat="EN AW-6082 T6, gefraest", dim="41 x 80 x 52; 2 x D 9 (M8 Seitennut), Langloch 5,2 x 16, D 5,5")
            for k_, z in enumerate(SB_SCR): A.slot_joint(f"Schraube_Spannbock_{n}{sd}_{k_}", "M8", 16, T((s * 40.0, -8.0, z)), s * R[:, 0], R[:, 2], 6.0)
            A.add(f"Spannschlitten_{n}{sd}", "Bettantrieb", spannschlitten(s), R, F.tower_frame(n)[1], col="cncr", key=("ss13", s), bez="Spannschlitten der Umlenkrolle", mat="EN AW-6082", dim="19,4 x 18 x 26; D 5, M5")
            A.at(f"Umlenkrolle_Bett_{n}{sd}", "Bettantrieb", at3_idler(), T((s * XB, YS, ZI)), R[:, 0], R[:, 1], col="steel", key="i13", bez="Umlenkrolle AT3 22 Z mit 2 x MR105-2Z (Zeichnungsteil aus der Scheibe)", mat="EN AW-6082 / Waelzlager", src="Fertigungsteil")
            A.at(f"Achse_Umlenkrolle_{n}{sd}", "Bettantrieb", achse(), T((s * XB, YS, ZI)), R[:, 0], R[:, 1], col="steel", key="a13", bez="Achse D 5 (Passschraube ISO 7379 5 x 30 o. ae.) mit Mutter", norm="ISO 7379 / ISO 4032", mat="Stahl", src="Normmass modelliert")
            A.screw(f"Schraube_Spannen_{n}{sd}", "M5", 25, T((s * XB, YS, Z_SB[1])), R[:, 2], grp="Bettantrieb")
        A.add(f"Querwelle_{n}", "Bettantrieb", welle(), R, F.tower_frame(n)[1], col="steel", key="w13", bez="Querwelle D 8 h6 x 168 mit 2 Nuten DIN 471", mat="1.4305 / C45, geschliffen", src="Fertigungsteil")
        A.at(f"Scheibe_GT2_60_{n}", "Bettantrieb", gt2(60, R_G60, 10.0, False, 8.0, 8.0), T((0, YS, ZD)), R[:, 0], R[:, 1], col="steel", key="g60", bez="Zahnscheibe GT2 60 Z, 10 mm, Bohrung 8", norm="Katalogteil GT2-60T-B8", mat="Alu", src="Massbild modelliert")
        A.add(f"Riemen_GT2_{n}", "Bettantrieb", gt2_riemen(), R, F.tower_frame(n)[1], col="belt", key="g2r", bez="Zahnriemen GT2 9 mm geschlossen 220 (110 Z)", norm="Gates 2GT-220-9 (Glasfaser)", mat="Neopren / Glasfaser", src="Massbild modelliert")
        A.at(f"Ritzel_GT2_20_{n}", "Bettantrieb", gt2(20, R_G20, 10.0, True, 7.0, 5.0), T((0, YS, ZM)), R[:, 0], R[:, 1], col="steel", key="g20", bez="Zahnscheibe GT2 20 Z, 10 mm, Bohrung 5, mit Bord", norm="Katalogteil GT2-20T-B5", mat="Alu", src="Massbild modelliert")
        A.at(f"Motor_Bett_{n}", "Bettantrieb", motor_brk(), T((X_MF, YS, ZM)), -R[:, 0], R[:, 1], col="motor", key="mbr13", bez="Schrittmotor NEMA 17 mit Federkraftbremse 24 V (0,72 Nm, Bremse 0,5 Nm)", norm="StepperOnline 17BK05-07", src="Massbild modelliert (Laenge mit Bremse angenommen 100)")
        A.add(f"Motorwinkel_{n}", "Bettantrieb", motorwinkel(), R, F.tower_frame(n)[1], col="cnc", key="mw13", bez="Motorwinkel unter der Bodenplatte", mat="EN AW-6082 T6, gefraest", dim="37 x 64 x 59; Langloecher 3,4 x 6 / 5,5 x 8")
        for dy in (-15.5, 15.5):
            for dz in (-15.5, 15.5): A.screw(f"Schraube_Motor_Bett_{n}_{dy:.0f}_{dz:.0f}", "M3", 10, T((13.0, YS + dy, ZM + dz)), -R[:, 0], grp="Bettantrieb")
        for y in MW_Y: A.screw(f"Schraube_Motorwinkel_{n}_{y:.0f}", "M5", 16, T((40.0, y, F.Z_FLOOR - 8.0)), -R[:, 2], grp="Bettantrieb")
    return A

# ---------------------------------------------------------------- Rechnung
G = 9.81
def rechnung():
    """Kraefte je Turm (Bett 9,3 kg mit 3 kg Druckteil, +1 m/s2), Motor / Bremse, Steifigkeit, Eigenfrequenz, Aufloesung, Geschwindigkeit."""
    from . import kraft12 as KR
    o = {}; M7 = C7.M; mb = 9.3; m_s = schlitten13().Volume() * 2.81e-6 + 2 * 0.012 + 0.03          # Schlitten + Klemmen + Wagen anteilig (kg)
    Fz = []; Fs = []; rows = []
    for tilt in (0.0, 10.0, 15.0, 20.0, 25.0, 30.0):
        fz_t = []
        for az in (range(0, 360, 10) if tilt else (0,)):
            bd = C7.BED.solve(float(az), tilt, 0.0); Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; E = []; S_ = []; T = []
            for i, n in enumerate("ABC"):
                R, _ = F.tower_frame(n); zh = float(bd["zh"][i]); S = RZ @ bd["S"][i]; ph = tw(n, (0, B.Y_HNG, zh)); e = (S - ph) / np.linalg.norm(S - ph); E.append(e); S_.append(S); T.append(R[:, 0])
            c = pb + Rb @ np.array([0, 0, -40.0]); A6 = np.zeros((6, 6))
            for i in range(3): A6[:3, i] = E[i]; A6[3:, i] = np.cross(S_[i] - c, E[i]); A6[:3, 3 + i] = T[i]; A6[3:, 3 + i] = np.cross(S_[i] - c, T[i])
            x = np.linalg.solve(A6, np.r_[0, 0, mb * (G + 1.0), 0, 0, 0])
            for i in range(3):
                fz = x[i] * E[i][2] + m_s * (G + 1.0); fz_t.append(fz); Fs.append(x[i])        # Strebe drueckt den Schlitten nach unten: Riemen traegt fz
        Fz += fz_t; rows.append((tilt, round(min(fz_t), 1), round(max(fz_t), 1)))
    Fmax = max(Fz); o["kraefte"] = dict(bettmasse_kg=mb, schlitten_kg=round(m_s, 3), riemenkraft_je_turm_N=rows, max_N=round(Fmax, 1), strebe_N=(round(min(Fs), 1), round(max(Fs), 1)))
    T_hold, T_brk, eta = 0.72, 0.50, 0.9
    T_need = Fmax * RP * 1e-3 / (I_RED * eta); o["motor"] = dict(typ="StepperOnline 17BK05-07 (P-Serie, Bremse 0,5 Nm)", haltemoment_Nm=T_hold, bremsmoment_Nm=T_brk, untersetzung=I_RED, weg_je_umdrehung_mm=round(2 * math.pi * RP / I_RED, 2),
        noetiges_moment_Nm=round(T_need, 3), sicherheit_motor=round(T_hold * 0.5 / T_need, 1), haltekraft_bremse_N=round(T_brk * I_RED / (RP * 1e-3), 0), sicherheit_bremse=round(T_brk * I_RED / (RP * 1e-3) / Fmax, 1),
        hinweis="Sicherheit Motor mit 50 % des Haltemoments (Drehzahl, Mikroschritt)")
    o["aufloesung"] = dict(mm_je_vollschritt=round(2 * math.pi * RP / I_RED / 200, 4), mm_je_mikroschritt_16=round(2 * math.pi * RP / I_RED / 3200, 5), spindel_v12_mm_je_mikroschritt=round(4.0 / 3200, 5),
                           v_bei_600_U_min_mm_s=round(2 * math.pi * RP / I_RED * 10, 0), spindel_v12_v_bei_600_U_min_mm_s=40.0)
    EA = 100000.0; EA_g = 12600.0; kth = 2 * math.pi / (4 * math.radians(1.8)) * T_hold
    k_mot = kth * I_RED ** 2 / (RP * 1e-3) ** 2 / 1e3; k_g2 = 2 * EA_g / AD * (R_G60 * 1e-3) ** 2 / (RP * 1e-3) ** 2           # N/mm am Riemen AT3
    res = []
    for zh in (-229.5, -109.6, 40.5):
        L1 = (zh - ZW) - ZD; L2 = (ZI - (zh + ZW)) + math.pi * RP + (ZI - ZD)
        kb = 2 * (EA / L1 + EA / L2); k = 1 / (1 / kb + 1 / k_mot + 1 / k_g2); f = 1 / (2 * math.pi) * math.sqrt(3 * k * 1e3 / mb)
        res.append(dict(drehgelenk_z=zh, k_riemen_N_mm=round(kb, 0), k_turm_N_mm=round(k, 0), f_bett_senkrecht_Hz=round(f, 1), durchsenkung_um_je_N_an_der_Duese=round(1e3 / (3 * k), 2)))
    o["steifigkeit"] = dict(EA_AT3_N=EA, EA_GT2_N=EA_g, k_motor_N_mm=round(k_mot, 0), k_gt2_N_mm=round(k_g2, 0), lagen=res, hinweis="Bett starr, Streben / Gelenke starr; Motor als magnetische Feder (Haltemoment, 4 Vollschritte Periode)")
    o["riemen"] = dict(F_Tzul_N=400, vorspannung_N=80, max_trumkraft_N=round(Fmax / 2 + 80, 0), sicherheit=round(400 / (Fmax / 2 + 80), 1), laenge_mm=round(2 * (ZI - ZD) + 2 * math.pi * RP - 2 * ZW + 2 * 25.0, 0),
                       gt2_achsabstand_mm=round(AD, 2), gt2_kraft_N=round(Fmax * RP / R_G60, 1))
    Fw = 2 * 80.0 + Fmax / 2; o["welle"] = dict(lagerkraft_N=round(Fw / 2 + 40, 0), C0_688_N=1080, durchbiegung_um=round(Fw / 2 * 13.5 ** 2 * 11.0 / (3 * 210000.0 * math.pi * 8 ** 4 / 64) * 1e3, 2))
    json.dump(o, open(os.path.join(OUT, "rev13_bett.json"), "w"), ensure_ascii=False, indent=1); return o

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "rechnung": print(json.dumps(rechnung(), indent=1, ensure_ascii=False)); sys.exit()
    import time; t0 = time.time(); pose = next((a for a in sys.argv[1:] if a in C7.POSES), "ref")
    A = build(pose); P = A.parts; print(len(P), "Teile;", round(time.time() - t0, 1), "s; zh", [round(z, 1) for z in A.info["zh"]])
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0][:80]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v13_Bett_Riementrieb.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v13_Bett_Riementrieb") / 1e6, 2), "MB")
