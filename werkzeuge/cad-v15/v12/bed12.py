"""D5X-TC v12 - Baugruppe 4a: Rundbett D 440 (Druckflaeche D 420, 120 Grad C) mit 3-PRS-Kippantrieb.   D5X_VAR=v12 python3 -m v12.bed12 [--step] [pose]
Bett: Federstahlblech PEI auf 60 eingelassenen SmCo-Magneten, Gussplatte 8, Silikon-Heizmatte 230 V mit 2 Zonen (innen 400 W / Ring 800 W) + Daemmung, auf 3 Distanzhuelsen auf dem Bettstern (Y-Form) mit 3 Kugelboecken.
Antrieb je Turm: Bettschlitten auf den Turmschienen (2 x MGN15H), Kugelgewindetrieb SFU1204 MITTIG VOR DEM TURM (Turm lokal 0 / 78 = R 322), Mutter im Schlittenarm
(Flansch unten -> Spindelende unter der Druckebene), Festlager FK10 auf der Bodenplatte, Bremsmotor darunter; Strebe 90 (Drehgelenk am Schlitten, Kreuzgelenk mit Kugellagern am Bettstern, Drehlager in der Strebe).
Stand 01.12.: Bett bis 30 Grad geneigt - Hub -120 ... +150, Spindelgewinde 316 (endet 53 ueber der Druckebene), Mutternsitz und Fuehrungswagen im Schlitten angehoben (v12/bett30_12.py)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from . import norm12 as N, frame12 as F
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, tw, tower_frame, hole, COL, OUT

M = C7.M; RZ = C7.RZ
Y_SCR = F.Y_SPI                                  # Spindelachse im Turmsystem: (0, 78) -> R 322
Y_HNG = F.TOW_R0 - M.BED_RR                      # Drehgelenk des Schlittens: y = 130 (R 270)
LS = M.BED_LS
Z_PL = F.Z_FLOOR + F.T_BP                        # OK Bodenplatte -290
R_PLATE, R_PRINT, R_HEAT = 220.0, 210.0, 200.0   # Bettplatte / Druckflaeche / Heizmatte
T_SH, T_PLT, T_HEAT, T_INS, L_HU = 0.8, 8.0, 1.5, 6.0, 24.0
Z_P0 = -T_SH; Z_P1 = Z_P0 - T_PLT                # Gussplatte -0,8 ... -8,8 (Magnete in der Oberseite eingelassen - keine Magnetfolie: 120 Grad C Dauerbetrieb)
ES, T_ST = -Z_P1 + L_HU, 10.0                    # Oberkante Bettstern 32,8 unter der Druckebene, Dicke
R_ZONE = (108.0, 112.0)                          # Heizmatte mit 2 Zonen: innen D 216 (kleine Teile), aussen Ring D 224 ... 400
MAG = ((60.0, 6, 30.0), (120.0, 12, 15.0), (170.0, 18, 10.0), (205.0, 24, 7.5))      # Magnetringe: Radius, Anzahl, Startwinkel
R_TS = (60.0, 155.0)                             # Temperaturwaechter je Heizzone (Bett-System, auf dem Strahl A_SENS)
R_SUP = 150.0                                    # 3 Distanzhuelsen (0,68 R: kleinste Durchbiegung der Platte), auf den Armen des Sterns
R_POST = (232.0, 248.0)                          # Kugelbock am Stern (radial); Nase daneben bis R 282, Kugelzapfen tangential, Kugelmitte R 270
A_SENS = 60.0                                    # Winkel (Bett-System) fuer Fuehlerbohrung und Thermoschalter: zwischen zwei Armen
ZN = -18.0                                       # Unterkante Mutterngehaeuse am Schlitten (Flanschauflage der SFU-Mutter), relativ zum Drehgelenk
L_SCR = 316.0                                    # Gewindelaenge der Spindel: Ende bei z +53 (Mutter oben bei Hub +150: z +49,5)
WM = 50.0                                        # Mitte der Fuehrungswagen ueber dem Drehgelenk (Schienenende z -212, tiefstes Drehgelenk -229,5)
R_ARM = 236.0                                    # Ende der Sternarme (Gabelbock sitzt obenauf); Gelenkmitte R 270 -> 34 frei fuer die schwenkende Strebengabel (Radius 30)
COL.update(bed="#55585E", pei="#E2C36B", heat="#C65D3B", ins="#E3D9A6", mag="#3A3A3A")
_c = {}
def ball(r, c=(0, 0, 0)): return cq.Solid.makeSphere(r, cq.Vector(*map(float, c)), cq.Vector(0, 0, 1), -90, 90, 360)


def schlitten():
    """Bettschlitten v12 / 30 Grad (7075, Turm lokal, z = 0 in Hoehe des Drehgelenks): Platte auf 2 MGN15H (Mitte z = WM), Arm mit Gabel fuer das Drehgelenk (y = 138),
    Mutterngehaeuse 46 x 46 im Arm bei y = 78 (SFU1204: Koerper D 22 von unten eingesteckt, Flansch unten bei z = ZN - 8 ... ZN, 4 x M4 auf Lochkreis 32), Rippe zur Platte.
    Tiefster Punkt: Schraubenkoepfe der Mutter 30 unter dem Drehgelenk -> 3 Luft zum Festlager bei Hub -120."""
    if "schl" not in _c:
        Y = Y_SCR
        f = fuse(box(-44, 44, 36, 46, -12, WM + 37), box(-12, 12, 46, Y_HNG - 11, -12, 12), box(-23, 23, Y - 23, Y + 23, ZN, 12), box(-4, 4, 46, Y - 23, 12, 60),
                 box(-16, 16, Y_HNG - 16, Y_HNG - 11, -12, 12), box(-16, -9, Y_HNG - 11, Y_HNG + 9, -12, 12), box(9, 16, Y_HNG - 11, Y_HNG + 9, -12, 12))
        f = cut(f, cyl((-20, Y_HNG, 0), (20, Y_HNG, 0), 4.0), cyl((0, Y, ZN - 1), (0, Y, 13), 11.2))
        for a in (45, 135, 225, 315): f = f.cut(cyl((16 * math.cos(math.radians(a)), Y + 16 * math.sin(math.radians(a)), ZN - 1), (16 * math.cos(math.radians(a)), Y + 16 * math.sin(math.radians(a)), ZN + 11), 1.65))
        for sx in (-25, 25):
            for dx in (-12.5, 12.5):
                for z in (WM - 12.5, WM + 12.5): f = cut(f, cyl((sx + dx, 30, z), (sx + dx, 50, z), 1.7), cyl((sx + dx, 42.5, z), (sx + dx, 50, z), 3.25))
        for sx in (-30, 30): f = f.cut(cyl((sx, 30, 5.0), (sx, 50, 5.0), 2.1))            # 2 x Gewinde M5 fuer Kabelschelle / Endschalterfahne (BG 5)
        _c["schl"] = f
    return _c["schl"]
# ---- Kreuzgelenk am Bettstern (4 x 686-2Z) und Strebe mit Drehlager (2 x 688-2Z) -----------------------------------------------------
# Gelenk-System: Ursprung = Gelenkmitte, x = feste Achse (tangential am Stern), Strebe nach -z.  Kreuzstueck aus einem Stueck mit 4 Zapfen D 6 (wie ein Kardan-Kreuz):
# Lager von aussen durch die Wangenbohrung D 13 H7 auf die Zapfen, Sicherungsring DIN 472 aussen.  KX = 21: die Strebengabel (Breite +-9, Bruecke bis z -24) bleibt bei +-33 Grad
# Querwinkel innerhalb der Sterngabel -> um die feste Achse dreht das Gelenk frei, bis die Strebe an den Sternarm kommt.
KX, KY, T_W = 21.0, 10.5, 7.0                    # Innenmass der Wangen: Sterngabel x +-21 ... 28, Strebengabel y +-10,5 ... 17,5
FOOT = ((-7.0, -18.0), (-7.0, 18.0), (-19.0, -18.0), (-19.0, 18.0))      # 4 x M5 Gabelbock (dx zum Armende, y)
def ring(d, D, B, c=(0, 0, 0), ax=(0, 0, 1)):
    a = np.asarray(ax, float); c = np.asarray(c, float); return cyl(c - a * B / 2, c + a * B / 2, D / 2).cut(cyl(c - a * (B / 2 + 1), c + a * (B / 2 + 1), d / 2))
def _xz(pts, y0, y1):
    """Prisma mit Profil in (x, z) und Dicke laengs y von y0 ... y1."""
    return prism(pts, -y1, -y0).moved(loc(np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])))
def kreuz():
    """Kreuzstueck (42CrMo4 verguetet, aus einem Stueck gedreht / gefraest): Mitte 16 x 16 x 12, 4 Zapfen D 6 h6 mit Bund D 8 (Anlage der Lagerinnenringe)."""
    if "kr" not in _c:
        _c["kr"] = fuse(box(-8, 8, -8, 8, -6, 6), cyl((-KX - 0.5, 0, 0), (KX + 0.5, 0, 0), 4.0), cyl((-KX - 6.0, 0, 0), (KX + 6.0, 0, 0), 3.0), cyl((0, -KY - 0.5, 0), (0, KY + 0.5, 0), 4.0), cyl((0, -KY - 6.0, 0), (0, KY + 6.0, 0), 3.0)).clean()
    return _c["kr"]
def gabelbock():
    """Gabelbock am Sternarm (7075), im ARM-System des Sterns (x radial, y tangential, Bett-z): Fuss 26 x 56 x 20,8 auf dem Armende (Oberkante 3,2 unter der Bettplatte) (4 x M5 von unten, Nase am Armende = Anschlag radial),
    2 Wangen 7 mit Lagerbohrung D 13 H7 und Nut fuer Sicherungsring DIN 472 - 13.  Gelenkmitte R 270, z = BED_ZS."""
    if "gb" not in _c:
        zs = M.BED_ZS; z1 = -ES; xc = M.BED_RS
        f = fuse(box(R_ARM - 24, R_ARM + 2, -KX - T_W, KX + T_W, z1, zs + 8), box(R_ARM, R_ARM + 2, -KX - T_W, KX + T_W, z1 - 4, z1))
        for sg in (-1, 1):
            y0, y1 = (KX, KX + T_W) if sg > 0 else (-KX - T_W, -KX)
            f = fuse(f, _xz([(R_ARM + 1, zs - 5), (xc - 6, zs - 9), (xc, zs - 9), (xc, zs + 9), (R_ARM + 1, zs + 8)], y0, y1), cyl((xc, y0, zs), (xc, y1, zs), 9.0))
        f = f.clean().cut(cyl((xc, -KX - T_W - 1, zs), (xc, KX + T_W + 1, zs), 6.5))
        for sg in (-1, 1): f = f.cut(ring(13.0, 13.7, 1.1, (xc, sg * (KX + 6.05), zs), (0, 1, 0)))
        f = f.cut(box(R_ARM - 25, R_ARM + 3, -KX + 3, KX - 3, zs - 2, zs + 13))                # Fuss zwischen den Wangen ausgespart (leichter, Sicht auf das Kreuz)
        for q in FOOT: f = f.cut(cyl((R_ARM + q[0], q[1], z1 - 1), (R_ARM + q[0], q[1], z1 + 11), 2.1))
        _c["gb"] = f
    return _c["gb"]
def strebengabel():
    """Strebengabel (1.4305, Gelenk-System): 2 Wangen 7 (y +-10,5 ... 17,5) mit Lagerbohrung D 13 H7 + Nut DIN 472 - 13, Bruecke z -18 ... -24, Bund D 10,4, Zapfen D 8 h6 x 19 fuer das Drehlager, M4 im Zapfenende."""
    if "sg" not in _c:
        f = box(-6.5, 6.5, -KY - T_W, KY + T_W, -24, -18)
        for sg in (-1, 1):
            y0, y1 = (KY, KY + T_W) if sg > 0 else (-KY - T_W, -KY)
            f = fuse(f, box(-6.5, 6.5, y0, y1, -18, 0), cyl((0, y0, 0), (0, y1, 0), 9.0))
        f = fuse(f, cyl((0, 0, -26.5), (0, 0, -24), 5.2), cyl((0, 0, -45.5), (0, 0, -26.5), 4.0)).clean().cut(cyl((0, -KY - T_W - 1, 0), (0, KY + T_W + 1, 0), 6.5))
        for sg in (-1, 1): f = f.cut(ring(13.0, 13.7, 1.1, (0, sg * (KY + 6.05), 0), (0, 1, 0)))
        _c["sg"] = f.cut(cyl((0, 0, -46.5), (0, 0, -37), 1.65))
    return _c["sg"]
def strebe():
    """Strebenkoerper (7075, Gelenk-System, LS = 90 von der Gelenkmitte zum Drehgelenk): Lagergehaeuse D 24 (z -24,5 ... -56) mit Bohrung 16 H7 x 20 (2 x 688-2Z + Distanzringe, Sicherungsring
    DIN 472 - 16 oben), Tasche D 13 fuer Scheibe + Schraube am Zapfenende, Schaft 16 x 14, Auge 18 breit mit Bohrung 8 H7 quer (Drehachse x) bei z = -LS."""
    if "sb" not in _c:
        f = fuse(cyl((0, 0, -56), (0, 0, -24.5), 12.0), box(-8, 8, -7, 7, -LS, -54), cyl((-9, 0, -LS), (9, 0, -LS), 9.0))
        f = cut(f, cyl((0, 0, -44.5), (0, 0, -24), 8.0), cyl((0, 0, -53), (0, 0, -44), 6.5), cyl((-10, 0, -LS), (10, 0, -LS), 4.0), ring(16.0, 16.8, 1.1, (0, 0, -26.0)))
        _c["sb"] = f
    return _c["sb"]
def gelenk_frames(Rb, S, ph, tb, ex):
    """Lage von Kreuzstueck, Strebengabel und Strebenkoerper (Spalten = Achsen x, y, z des Gelenk-Systems in Welt): feste Achse = tb (tangential am Stern), Strebe von S (Gelenkmitte) nach ph
    (Drehgelenk, Achse ex).  alpha: Drehung um die feste Achse (Strebe gegen die Bettnormale, + = nach aussen), beta: Drehung um die zweite Achse (Querwinkel)."""
    e = (S - ph) / np.linalg.norm(S - ph); x = tb / np.linalg.norm(tb); y2 = np.cross(e, x); y2 /= np.linalg.norm(y2)      # zweite Achse: senkrecht zur festen Achse und zur Strebe
    Rk = np.column_stack([x, y2, np.cross(x, y2)]); Rs = np.column_stack([np.cross(y2, e), y2, e]); Rst = np.column_stack([ex, np.cross(e, ex), e])
    nb = Rb[:, 2]; ub = np.cross(x, nb); al = math.degrees(math.atan2(-e @ ub, e @ nb)); be = math.degrees(math.asin(max(-1.0, min(1.0, -e @ x))))
    return Rk, Rs, Rst, al, be
def u3(phi): return np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0])
def stern():
    """Bettstern (EN AW-5083, 10 dick, Y-Form) im Bett-System (v5-Lage: Turm C bei +x): Nabe R 75, 3 Arme 56 breit bis zu den Kugelboecken,
    je Arm ein radiales Langloch 5,5 x 9 bei R 150 fuer die Distanzhuelse (Waermedehnung der Platte: 0,35 mm bei 120 Grad C), Armende R 236 mit 4 x D 5,5 fuer den Gabelbock des Kreuzgelenks (Stand 01.12., vorher Kugelbock mit Nase)."""
    if "st" not in _c:
        zs = M.BED_ZS; z0, z1 = -ES - T_ST, -ES; f = cyl((0, 0, z0), (0, 0, z1), 75.0)
        for phi in M.TOW_ANG:
            R = np.column_stack([u3(phi), np.cross(EZ, u3(phi)), EZ])
            arm = box(0, R_ARM, -28, 28, z0, z1)
            for q in FOOT: arm = arm.cut(cyl((R_ARM + q[0], q[1], z0 - 1), (R_ARM + q[0], q[1], z1 + 1), 2.75))
            arm = cut(arm, box(R_SUP - 4.5, R_SUP + 4.5, -2.75, 2.75, z0 - 1, z1 + 1), cyl((108, 0, z0 - 1), (108, 0, z1 + 1), 17.0),
                      cyl((196, 0, z0 - 1), (196, 0, z1 + 1), 12.0))
            f = f.fuse(arm.moved(loc(R)))
        f = f.clean().cut(cyl((0, 0, z0 - 1), (0, 0, z1 + 1), 32.0))                      # Nabe offen: Kabel von Heizmatte / Fuehlern nach unten
        for a in (30, 150, 270):                                                         # 3 x M4 fuer die Kabelschelle unter der Nabe (BG 5)
            f = f.cut(cyl((52 * math.cos(math.radians(a)), 52 * math.sin(math.radians(a)), z0 - 1), (52 * math.cos(math.radians(a)), 52 * math.sin(math.radians(a)), z1 + 1), 1.65))
        _c["st"] = f
    return _c["st"]
def sup_pts(): return [R_SUP * u3(phi) for phi in M.TOW_ANG]
def sens_pt(r): return r * u3(A_SENS)
def mag_pts(): return [r * u3(a0 + 360.0 * i / n) for r, n, a0 in MAG for i in range(n)]
def platte():
    """Bettplatte: Aluminium-Gussplatte D 440 x 8, feingefraest.  Oben 60 Taschen D 10,1 x 3,1 fuer Magnete D 10 x 3 (eingeklebt, buendig), 3 x Senkung M5 (ISO 10642) bei R 150,
    Fuehlerbohrung D 3,1 x 40 radial vom Rand, unten 2 x 2 Gewinde M3 x 4,5 (Temperaturwaechter) und 1 x M3 x 4,5 (Schutzleiter)."""
    if "pl" not in _c:
        f = cyl((0, 0, Z_P1), (0, 0, Z_P0), R_PLATE)
        for p in sup_pts(): f = cut(f, cyl(p + [0, 0, Z_P1 - 1], p + [0, 0, Z_P0 + 1], 2.75), cq.Solid.makeCone(2.75, 5.6, 2.85, cq.Vector(p[0], p[1], Z_P0 - 2.85), cq.Vector(0, 0, 1)))
        e = u3(A_SENS); t = np.cross(EZ, e); f = f.cut(cyl(e * (R_PLATE - 40.0) + [0, 0, Z_P1 + 2.2], e * (R_PLATE + 1.0) + [0, 0, Z_P1 + 2.2], 1.55))
        for q in [sens_pt(r) + sg * 12 * t for r in R_TS for sg in (-1, 1)] + [sens_pt(100.0)]: f = f.cut(cyl(q + [0, 0, Z_P1 - 1], q + [0, 0, Z_P1 + 4.5], 1.25))
        for p in mag_pts(): f = f.cut(cyl(p + [0, 0, Z_P0 - 3.1], p + [0, 0, Z_P0 + 1], 5.05))
        _c["pl"] = f
    return _c["pl"]
def _lagen_cut(f, z0, z1):
    for p in sup_pts(): f = f.cut(cyl(p + [0, 0, z0 - 1], p + [0, 0, z1 + 1], 8.0))
    e = u3(A_SENS); R = np.column_stack([e, np.cross(EZ, e), EZ])
    for r in R_TS: f = f.cut(box(r - 12, r + 12, -19, 19, z0 - 1, z1 + 1).moved(loc(R)))
    return f.cut(cyl(sens_pt(100.0) + [0, 0, z0 - 1], sens_pt(100.0) + [0, 0, z1 + 1], 5.0))
def heizmatte(zone):
    """Silikon-Heizmatte 230 V, selbstklebend, 2 getrennte Heizkreise mit je einem NTC 100k: Zone 1 innen D 216 / 400 W, Zone 2 Ring D 224 ... 400 / 800 W.
    Aussparungen: 3 x D 16 (Huelsen), 2 Fenster 24 x 38 (Temperaturwaechter), D 10 (Schutzleiter)."""
    if ("hm", zone) not in _c:
        z0, z1 = Z_P1 - T_HEAT, Z_P1
        f = cyl((0, 0, z0), (0, 0, z1), R_ZONE[0]) if zone == 1 else cyl((0, 0, z0), (0, 0, z1), R_HEAT).cut(cyl((0, 0, z0 - 1), (0, 0, z1 + 1), R_ZONE[1]))
        _c[("hm", zone)] = _lagen_cut(f, z0, z1)
    return _c[("hm", zone)]
def daemmung():
    if "dm" not in _c: _c["dm"] = _lagen_cut(cyl((0, 0, Z_P1 - T_HEAT - T_INS), (0, 0, Z_P1 - T_HEAT), R_HEAT), Z_P1 - T_HEAT - T_INS, Z_P1 - T_HEAT)
    return _c["dm"]
def blech():
    """Federstahlblech D 440 x 0,8 mit PEI, Grifflasche 30 x 12 bei 300 Grad (vorn rechts, zwischen Turm B und der Tuer)."""
    if "bl" not in _c:
        R = np.column_stack([u3(300.0), np.cross(EZ, u3(300.0)), EZ]); _c["bl"] = cyl((0, 0, -T_SH), (0, 0, 0), R_PLATE).fuse(box(R_PLATE - 3, R_PLATE + 12, -15, 15, -T_SH, 0).moved(loc(R))).clean()
    return _c["bl"]
def huelse():
    if "hu" not in _c: _c["hu"] = cyl((0, 0, -ES), (0, 0, Z_P1), 5.0).cut(cyl((0, 0, -ES - 1), (0, 0, Z_P1 + 1), 2.65))
    return _c["hu"]
def thermoschalter():
    """Temperaturwaechter (Bimetall, Oeffner 150 Grad C, Bauform KSD301 mit Flansch, Lochabstand 24) - Massbild modelliert.  Lokal: Auflage z = 0, nach -z."""
    if "ts" not in _c: _c["ts"] = fuse(box(-16, 16, -5, 5, -0.8, 0), cyl((0, 0, -11.5), (0, 0, 0), 8.0), box(-3, 3, -9, 9, -15.5, -11.5)).cut(cyl((-12, 0, -2), (-12, 0, 1), 1.7)).cut(cyl((12, 0, -2), (12, 0, 1), 1.7))
    return _c["ts"]
def spindel():
    """Kugelgewindespindel SFU1204 (D 12, Steigung 4), Gewinde 245, Lagerzapfen D 10 x 39 mit M10 x 1, Antriebszapfen D 8 x 15.  Lokal: OK Bodenplatte z = 0, Spindel nach +z."""
    if "sp" not in _c: _c["sp"] = fuse(cyl((0, 0, 27), (0, 0, 27 + L_SCR), 6.0), cyl((0, 0, -12), (0, 0, 27), 5.0), cyl((0, 0, -22), (0, 0, -12), 4.0))
    return _c["sp"]
def sfu_nut():
    """Kugelgewindemutter SFU1204-3 (D 22, Flansch 42 x 8 mit Abflachung 30, Lochkreis 32, L 35) - Datenblattmasse.  Lokal: Flanschauflage z = 0, Koerper nach -z, Flansch nach +z."""
    if "nut" not in _c:
        f = fuse(cyl((0, 0, -27), (0, 0, 8), 11.0), cyl((0, 0, 0), (0, 0, 8), 21.0)).cut(cyl((0, 0, -28), (0, 0, 9), 5.0))
        for a in (45, 135, 225, 315): f = f.cut(cyl((16 * math.cos(math.radians(a)), 16 * math.sin(math.radians(a)), -1), (16 * math.cos(math.radians(a)), 16 * math.sin(math.radians(a)), 9), 2.25))
        _c["nut"] = f.cut(box(15, 30, -30, 30, -1, 9)).cut(box(-30, -15, -30, 30, -1, 9))
    return _c["nut"]
def fk10():
    """Festlagereinheit FK10 (Flansch 52 x 10, Lochkreis 42, 4 x D 5,5; Gehaeuse D 34) - Datenblattmasse.  Lokal: Auflage z = 0 (auf der Bodenplatte), nach +z."""
    if "fk" not in _c:
        f = fuse(cyl((0, 0, 0), (0, 0, 10), 26.0), cyl((0, 0, 10), (0, 0, 27), 16.0)).cut(cyl((0, 0, -1), (0, 0, 28), 5.0))
        for a in (45, 135, 225, 315): f = f.cut(cyl((21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), -1), (21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), 11), 2.75))
        _c["fk"] = f
    return _c["fk"]
def laterne():
    """Motorlaterne (lokal: UK Bodenplatte z = 0, nach -z): Flansch 56 x 56 x 6 an der Platte (4 x M4 von unten, 42 x 42), 4 Stege in den Seitenmitten, Boden 5 mit NEMA-17-Bild."""
    if "lat" not in _c:
        f = fuse(box(-28, 28, -28, 28, -6, 0), box(-25, 25, -25, 25, -40, -35), box(-6, 6, 22, 28, -36, -5), box(-6, 6, -28, -22, -36, -5), box(22, 28, -6, 6, -36, -5), box(-28, -22, -6, 6, -36, -5))
        f = cut(f, cyl((0, 0, -41), (0, 0, -30), 11.1), cyl((0, 0, -7), (0, 0, 1), 12.0))
        for dx in (-15.5, 15.5):
            for dy in (-15.5, 15.5): f = f.cut(cyl((dx, dy, -41), (dx, dy, -34), 1.75))
        for dx in (-21.0, 21.0):
            for dy in (-21.0, 21.0): f = f.cut(cyl((dx, dy, -7), (dx, dy, 1), 2.25))
        _c["lat"] = f
    return _c["lat"]
def build(pose="ref"):
    A = Asm(); sp = C7.POSES[pose]; bd = C7.BED.solve(sp["bed"][0] - 90.0, sp["bed"][1], 0.0); Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]
    A.info = dict(zh=[float(z) for z in bd["zh"]], q=[float(q) for q in bd["q"]], pose=pose); B = lambda p: Rb @ np.asarray(p, float) + pb
    A.add("Federstahlblech_PEI", "Bett", blech(), Rb, pb, col="pei", bez="Federstahlblech D 440 x 0,8, PEI strukturiert, mit Grifflasche (haftet auf den 60 Magneten)", norm="Kaufteil (Sondermass D 440)", mat="Federstahl 1.1274 + PEI", src="Massbild modelliert", dim="Druckflaeche D 420")
    A.add("Bettplatte", "Bett", platte(), Rb, pb, col="plate", bez="Bettplatte D 440 x 8 mit 60 Magnettaschen", mat="EN AW-5083 Gussplatte, beidseitig feingefraest", dim="60 x D 10,1 x 3,1 (oben); 3 x Senkung M5 auf R 150; Fuehlerbohrung D 3,1 x 40 radial; 5 x M3 x 4,5 von unten")
    mg = cyl((0, 0, Z_P0 - 3.0), (0, 0, Z_P0), 5.0)
    for i, p in enumerate(mag_pts()): A.add(f"Bettmagnet_{i:02d}", "Bett", mg, Rb, B(p), col="mag", key="bmag", bez="Scheibenmagnet D 10 x 3, SmCo (bis 250 Grad C), mit Hochtemperatur-Epoxid eingeklebt", norm="Kaufteil SmCo5 / Sm2Co17 D10x3, axial", mat="SmCo vernickelt", src="Massbild modelliert")
    A.add("Heizmatte_Zone_1", "Bett", heizmatte(1), Rb, pb, col="heat", bez="Silikon-Heizmatte Zone 1 (innen) D 216 x 1,5; 230 V / 400 W, mit NTC 100k", norm="Kaufteil - Sonderanfertigung nach Zeichnung (2-Zonen-Matte D 400)", mat="Silikon / Glasgewebe, selbstklebend", src="Massbild modelliert")
    A.add("Heizmatte_Zone_2", "Bett", heizmatte(2), Rb, pb, col="#D9822B", bez="Silikon-Heizmatte Zone 2 (Ring) D 224 ... 400 x 1,5; 230 V / 800 W, mit NTC 100k", norm="Kaufteil - Sonderanfertigung nach Zeichnung (2-Zonen-Matte D 400)", mat="Silikon / Glasgewebe, selbstklebend", src="Massbild modelliert")
    A.add("Bettdaemmung", "Bett", daemmung(), Rb, pb, col="ins", bez="Daemmplatte D 400 x 6, Silikonschaum selbstklebend (bis 200 Grad C)", mat="Silikonschaum", dim="Aussparungen wie Heizmatte")
    A.add("Bettstern", "Bett", stern(), Rb, pb, col="cnc", bez="Bettstern 10, Y-Form, Arme bis R 236", mat="EN AW-5083, gefraest", dim="Nabe R 75, Arme 56 breit; 3 Langloecher 5,5 x 9 auf R 150; je Arm 4 x D 5,5 fuer den Gabelbock")
    hu = huelse()
    for i, p in enumerate(sup_pts()):
        A.add(f"Distanzhuelse_{i}", "Bett", hu, Rb, B(p), col="steel", key="hu", bez="Distanzhuelse D 10 x 5,3 x 24", mat="1.4301 (schlechter Waermeleiter)", dim="planparallel 0,02")
        A.screw(f"Schraube_Bettplatte_{i}", "M5", 50, B(p + [0, 0, Z_P0]), Rb[:, 2], "iso10642", grp="Bett")
        A.at(f"Scheibe_Bettstern_{i}", "Bett", N.washer("M5"), B(p + [0, 0, -ES - T_ST]), -Rb[:, 2], Rb[:, 0], col="steel", bez="Scheibe ISO 7089 M5", norm="ISO 7089 M5 200 HV", mat="Stahl verzinkt", src="Norm (ISO-Mass)")
        A.nut(f"Mutter_Bettplatte_{i}", "M5", B(p + [0, 0, -ES - T_ST - N.WASH_T["M5"]]), -Rb[:, 2], grp="Bett")
    e = u3(A_SENS); t = np.cross(EZ, e)
    for zn, r in enumerate(R_TS):
        A.at(f"Temperaturwaechter_Zone_{zn + 1}", "Bett", thermoschalter(), B(sens_pt(r) + [0, 0, Z_P1]), Rb[:, 2], Rb @ t, col="mag", key="ts", bez="Temperaturwaechter Bimetall, Oeffner 150 Grad C, 250 V / 10 A, Flansch (Bauform KSD301), in Reihe zur Heizzone", norm="Kaufteil KSD301 150 Grad C NC", src="Massbild modelliert")
        for sg in (-1, 1): A.screw(f"Schraube_Temperaturwaechter_{zn + 1}_{sg}", "M3", 5, B(sens_pt(r) + sg * 12 * t + [0, 0, Z_P1 - 0.8]), -Rb[:, 2], "iso7380_1", grp="Bett")
    A.at("Temperaturfuehler_Bettplatte", "Bett", cyl((0, 0, 0), (0, 0, 30.0), 1.5), B(e * (R_PLATE - 38.0) + [0, 0, Z_P1 + 2.2]), Rb @ e, Rb[:, 2], col="steel", bez="Temperaturfuehler PT1000, Huelse D 3 x 30, Leitung PTFE 1 m (zweiter, unabhaengiger Fuehler in der Platte)", norm="Kaufteil PT1000 Klasse B, D 3 x 30", src="Massbild modelliert")
    A.at("Ringkabelschuh_Schutzleiter_Bett", "Bett", cyl((0, 0, -0.8), (0, 0, 0), 3.5).cut(cyl((0, 0, -1), (0, 0, 1), 1.6)), B(sens_pt(100.0) + [0, 0, Z_P1]), Rb[:, 2], Rb[:, 0], col="steel", bez="Ringkabelschuh M3, 1,5 mm2 (Schutzleiter der Bettplatte)", norm="DIN 46237 M3", mat="Cu verzinnt", src="Massbild modelliert")
    A.screw("Schraube_Schutzleiter_Bett", "M3", 5, B(sens_pt(100.0) + [0, 0, Z_P1 - 0.8]), -Rb[:, 2], "iso7380_1", grp="Bett")
    sc = schlitten()
    for i, n in enumerate("ABC"):
        R, _ = tower_frame(n); ex, ey = R[:, 0], R[:, 1]; zh = float(bd["zh"][i]); S = RZ @ bd["S"][i]; ph = tw(n, (0, Y_HNG, zh)); e_ = (S - ph) / np.linalg.norm(S - ph)
        assert abs(np.linalg.norm(S - ph) - LS) < 1e-6
        A.add(f"Bettschlitten_{n}", "Bettantrieb", sc, R, tw(n, (0, 0, zh)), col="cnc", key="bs", bez="Bettschlitten v12 (30 Grad): Mutternsitz und Wagen angehoben", mat="EN AW-7075 T6, gefraest", dim="88 x 111 x 105; Gabel 18 / D 8 H7, Mutternsitz D 22,4 mit 4 x M4 auf Lochkreis 32")
        for sx in (-25, 25):
            A.add(f"Fuehrungswagen_Bett_{n}_{sx}", "Bettantrieb", N.block(), R, tw(n, (sx, 20, zh + WM)), col="rail", bez="Fuehrungswagen MGN15H, Vorspannung Z0", norm="HIWIN MGN15HZ0HM", mat="Stahl gehaertet", src="Hersteller-STEP")
            for dx in (-12.5, 12.5):
                for z in (WM - 12.5, WM + 12.5): A.screw(f"Schraube_Bettschlitten_{n}_{sx}_{dx:.0f}_{z:.0f}", "M3", 8, tw(n, (sx + dx, 42.5, zh + z)), ey, wash=False)
        tb = Rb @ (np.array([-math.sin(math.radians(M.TOW_ANG[i])), math.cos(math.radians(M.TOW_ANG[i])), 0.0]))          # Tangente im Bett-System -> Welt
        Ra = Rb @ np.column_stack([u3(M.TOW_ANG[i]), np.cross(EZ, u3(M.TOW_ANG[i])), EZ]); Rk, Rs, Rst, al, be = gelenk_frames(Rb, S, ph, tb, ex); A.info.setdefault("gelenk", []).append((round(al, 1), round(be, 1)))
        A.add(f"Gabelbock_{n}", "Bett", gabelbock(), Ra, pb, col="cnc", key="gb", bez="Gabelbock des Bett-Kreuzgelenks", mat="EN AW-7075 T6, gefraest", dim="26 x 56 x 25 (Oberkante 12 unter der Druckebene), 2 Wangen 7 mit D 13 H7 + Nut 13,7 x 1,1; 4 x M5 x 10 von unten")
        for q in FOOT: A.screw(f"Schraube_Gabelbock_{n}_{q[0]:.0f}_{q[1]:.0f}", "M5", 16, pb + Ra @ np.array([R_ARM + q[0], q[1], -ES - T_ST]), -Rb[:, 2], grp="Bett")
        A.add(f"Kreuzstueck_{n}", "Bettantrieb", kreuz(), Rk, S, col="steel", key="kr", bez="Kreuzstueck des Bett-Kreuzgelenks, 4 Zapfen D 6 h6", mat="42CrMo4 verguetet, gedreht / gefraest, Zapfen geschliffen", dim="Mitte 16 x 16 x 12; Zapfen x 2 x 27, y 2 x 16,5; Bund D 8")
        for nm_, axv, d in (("x", Rk[:, 0], KX), ("y", Rk[:, 1], KY)):
            for sg in (-1, 1):
                A.at(f"Lager_686_{n}_{nm_}{sg}", "Bettantrieb", ring(6.0, 13.0, 5.0), S + sg * (d + 3.0) * axv, axv, e_, col="rail", key="b686", bez="Rillenkugellager 686-2Z (6 x 13 x 5)", norm="DIN 625 686-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
                A.at(f"Sicherungsring_13_{n}_{nm_}{sg}", "Bettantrieb", ring(11.2, 13.7, 1.0), S + sg * (d + 6.05) * axv, axv, e_, col="steel", key="sr13", bez="Sicherungsring fuer Bohrung 13 x 1", norm="DIN 472 13x1", mat="Federstahl", src="Normmass modelliert")
        A.add(f"Strebengabel_{n}", "Bettantrieb", strebengabel(), Rs, S, col="steel", key="sg", bez="Strebengabel mit Drehzapfen D 8 h6", mat="1.4305, gefraest / gedreht", dim="18 x 35 x 45,5; 2 x D 13 H7 + Nut; Zapfen D 8 h6 x 19, M4 x 8")
        A.add(f"Strebe_{n}", "Bettantrieb", strebe(), Rst, S, col="cnc", key="sb", bez="Strebe 90 mit Lagergehaeuse und Gelenkauge", mat="EN AW-7075 T6, gedreht / gefraest", dim="D 24 x 31,5 + Schaft 16 x 14; Bohrung 16 H7 x 20 + Nut 16,8 x 1,1; Auge 18 breit, D 8 H7")
        for k_, z in enumerate((-29.0, -42.0)): A.at(f"Lager_688_{n}_{k_}", "Bettantrieb", ring(8.0, 16.0, 5.0), S + z * e_, e_, ex, col="rail", key="b688", bez="Rillenkugellager 688-2Z (8 x 16 x 5), Drehlager der Strebe", norm="DIN 625 688-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
        A.at(f"Distanzring_aussen_{n}", "Bettantrieb", ring(14.0, 16.0, 8.0), S - 35.5 * e_, e_, ex, col="steel", key="dra", bez="Distanzring 16 / 14 x 8 (zwischen den Aussenringen)", mat="1.4305, gedreht", dim="planparallel 0,02")
        A.at(f"Distanzring_innen_{n}", "Bettantrieb", ring(8.0, 10.4, 8.0), S - 35.5 * e_, e_, ex, col="steel", key="dri", bez="Distanzring 10,4 / 8 x 8 (zwischen den Innenringen)", mat="1.4305, gedreht", dim="planparallel 0,02")
        A.at(f"Sicherungsring_16_{n}", "Bettantrieb", ring(14.0, 16.8, 1.0), S - 26.0 * e_, e_, ex, col="steel", key="sr16", bez="Sicherungsring fuer Bohrung 16 x 1", norm="DIN 472 16x1", mat="Federstahl", src="Normmass modelliert")
        A.screw(f"Schraube_Drehzapfen_{n}", "M4", 8, S - (45.5 + N.WASH_T["M4"]) * e_, -e_, grp="Bettantrieb")
        A.at(f"Gelenkstift_{n}", "Bettantrieb", N.pin(8.0, 32.0), tw(n, (-16, Y_HNG, zh)), ex, ey, col="steel", bez="Zylinderstift 8 m6 x 32, gehaertet (Presssitz in der Gabel, Auge laeuft auf dem Stift)", norm="ISO 8734 8x32", mat="Stahl gehaertet", src="Normmass modelliert")
        c = tw(n, (0, Y_SCR, 0))[:2]; pz = lambda z: np.array([c[0], c[1], z])
        A.add(f"Spindel_{n}", "Bettantrieb", spindel(), R, pz(Z_PL), col="steel", key="spi", bez=f"Kugelgewindespindel SFU1204, Gewinde {L_SCR:.0f}, Zapfen fuer FK10 / Kupplung", norm="SFU1204 C7, Endenbearbeitung FK10", mat="Waelzlagerstahl", src="Datenblattmasse modelliert")
        A.at(f"Mutter_SFU_{n}", "Bettantrieb", sfu_nut(), pz(zh + ZN), -EZ, ex, col="steel", key="sfun", bez="Kugelgewindemutter SFU1204-3 (Flansch unten)", norm="SFU1204-3", mat="Waelzlagerstahl", src="Datenblattmasse modelliert")
        for a in (45, 135, 225, 315): A.screw(f"Schraube_Mutter_{n}_{a}", "M4", 16, pz(zh + ZN - 8.0) + R @ np.array([16 * math.cos(math.radians(a)), -16 * math.sin(math.radians(a)), 0]), -EZ, wash=False)
        A.add(f"Festlager_FK10_{n}", "Bettantrieb", fk10(), R, pz(Z_PL), col="rail", key="fk", bez="Festlagereinheit FK10 (Flanschbauform)", norm="FK10", mat="Stahl bruniert", src="Datenblattmasse modelliert")
        for a in (45, 135, 225, 315): A.screw(f"Schraube_FK10_{n}_{a}", "M5", 16, pz(Z_PL + 10.0) + R @ np.array([21 * math.cos(math.radians(a)), 21 * math.sin(math.radians(a)), 0]), EZ, wash=False)
        zm = F.Z_FLOOR - 40.0
        A.add(f"Kupplung_{n}", "Bettantrieb", cyl((0, 0, -27), (0, 0, -2), 9.5).cut(cyl((0, 0, -28), (0, 0, -14), 2.5)).cut(cyl((0, 0, -14), (0, 0, -1), 4.0)), R, pz(F.Z_FLOOR), col="cncr", key="kup", bez="Klemmkupplung 5 / 8, D 19 x 25, spielfrei", norm="Katalogteil", mat="Alu", src="Massbild modelliert")
        _, _, Rl = F.bed_drive(n)
        A.at(f"Motor_Bett_{n}", "Bettantrieb", N.nema17(48.0, 24.0).fuse(cyl((0, 0, -78), (0, 0, -48), 20.0)), pz(zm), EZ, Rl[:, 0], col="motor", key="mbr", bez="Schrittmotor NEMA 17, 48 mm, mit Federkraftbremse 24 V (haelt das Bett stromlos)", norm="NEMA 17 mit Bremse", src="Datenblattmasse modelliert")
        A.add(f"Motorlaterne_{n}", "Bettantrieb", laterne(), Rl, pz(F.Z_FLOOR), col="cnc", key="lat", bez="Motorlaterne 56 x 56 x 40", mat="EN AW-6082 T6, gefraest", dim="Flansch 6 mit 4 x D 4,5 (42 x 42), Boden 5 mit D 22,2 und 4 x D 3,5 (31 x 31)")
        for dx in (-15.5, 15.5):
            for dy in (-15.5, 15.5): A.screw(f"Schraube_Motor_Bett_{n}_{dx:.0f}_{dy:.0f}", "M3", 10, pz(zm + 5.0) + Rl @ np.array([dx, dy, 0.0]), EZ)
        for dx in (-21.0, 21.0):
            for dy in (-21.0, 21.0): A.screw(f"Schraube_Laterne_{n}_{dx:.0f}_{dy:.0f}", "M4", 12, pz(F.Z_FLOOR - 6.0) + Rl @ np.array([dx, dy, 0.0]), -EZ)
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); pose = next((a for a in sys.argv[1:] if a in C7.POSES), "ref")
    A = build(pose); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s; zh", [round(z, 1) for z in A.info["zh"]])
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0][:80]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v12_BG4a_Bett.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v12_BG4a_Bett") / 1e6, 2), "MB")
