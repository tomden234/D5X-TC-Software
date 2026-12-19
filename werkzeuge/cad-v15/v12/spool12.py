"""D5X-TC v12 - Baugruppe 3: Filamentbox - 4 getrennte Abteile zu je 2 Spulen, je Abteil Heizung + Luefter + Silikagel-Schublade + Sensor + eigener Deckel, je Spule ein motorisierter Einzug.   D5X_VAR=v12 python3 -m v12.spool12 [--step]
Lage (Stand 30.11. mittags): Rueckwand der Einheit = Frontwand der Kammer (y = Y_F), zwischen Traegerholm 805 (OK 825) und Ring 1080 (UK 1060) geklemmt.
Vor der Dockreihe bleibt der Schlauchraum 110 tief bis zur Decke frei (wie v10); Abgaenge = Halter bei y Y_F + 14, z 1050, nach oben gerichtet."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, hole, COL, OUT
from v7 import machine7 as P7

N_SP = 8
CH_W, PART_T, SP_DX = 160.0, 12.0, (42.5, 117.5)      # lichte Abteilbreite, Trennwand (Blech 2 / Daemmung 8 / Blech 2), Spulenmitten im Abteil (Teilung 75)
CH_X0 = [-(2 * CH_W + 1.5 * PART_T) + i * (CH_W + PART_T) for i in range(4)]      # linke Innenkante der Abteile: -338 / -166 / 6 / 178
SP_X = [x0 + d for x0 in CH_X0 for d in SP_DX]                                     # +-48,5 / +-123,5 / +-220,5 / +-295,5
PART_X = [CH_X0[0] - PART_T] + [CH_X0[i] - PART_T for i in (1, 2, 3)] + [CH_X0[3] + CH_W]     # linke Kante der 5 Trennwaende
LX = 780.0; XH = LX / 2                      # Laenge aussen
Y_R = P7.Y_F                                  # Rueckwand, kammerseitige Flaeche (-421,5)
DEP = 280.0; Y_V = Y_R - DEP                  # Vorderkante aussen
Z0, Z1 = F.Z_HOLM + 20.0, F.RINGS[1] - 20.0   # 825 ... 1060
T_W, T_B, T_S, T_L = 2.0, 3.0, 8.0, 3.0       # Wanne Rueckwand / Boden, Seitenwand, Klappdeckel
SP_D, SP_W, SP_BORE = 200.0, 67.0, 52.0
Y_SP = Y_V + 126.5                            # Spulenmitte (y)
R_ROL, DY_ROL = 11.0, 50.0
Z_SH = Z0 + T_B + 15.0                        # Wellenmitte
Z_SP = Z_SH + math.sqrt((SP_D / 2 + R_ROL) ** 2 - DY_ROL ** 2)
Y_HINGE = F.YFP - 20.0 - 4.5                  # Scharnierlinie des Klappdeckels (4,5 vor der Rahmenfront)
Z_LIP = Z0 + 80.0
H_IN, Z_H = P7.H_IN, P7.Z_H                   # Halter: 14 vor der Wand, z 1050
Z_OUT = Z_H - 35.0                            # Wanddurchfuehrung (Umlenkbogen R 35 nach oben)
X_SUP = (-184.0, 0.0, 184.0)
COL.update(spool="#3C8DBC", spool2="#D9822B", pc="#CFE6F2", heat="#C0504D", ptfe="#F5F5F5", sheetw="#C9CDD2")
def xs(k): return SP_X[k]
DR_W, DR_D, DR_H = 150.0, 52.0, 40.0          # Silikagel-Schublade (aussen)
L_ROL = 72.0
_c = {}


HOLM_X = (-310.0, -140.0, 140.0, 310.0)
def wanne():
    """Wanne (Alu 3, gekantet): Frontlippe 80 hoch mit 4 Fenstern 152 x 42 fuer die Silikagel-Schubladen, Boden, Rueckwand bis 1058 mit 8 Durchgaengen D 8 (PTFE-Schlauch)
    und je 2 x D 3,4 (gemeinsame Schrauben Umlenkbogen / Einzug), 4 x D 12,5 fuer die Kabel der Abteile (Tuelle), Bohrungen fuer Trennwaende und Heizmodule."""
    zb = Z0 + T_B
    f = fuse(box(-XH + T_S, XH - T_S, Y_V, Y_R, Z0, zb), box(-XH + T_S, XH - T_S, Y_V, Y_V + T_B, Z0, Z_LIP), box(-XH + T_S, XH - T_S, Y_R - T_B, Y_R, Z0, Z1 - 2.0))
    for k in range(N_SP):
        f = f.cut(cyl((xs(k), Y_R - T_B - 1, Z_OUT), (xs(k), Y_R + 1, Z_OUT), 4.0))
        for sx in (-8, 8): f = f.cut(cyl((xs(k) + sx, Y_R - T_B - 1, Z_OUT), (xs(k) + sx, Y_R + 1, Z_OUT), 1.7))
    for x0 in CH_X0:
        xc = x0 + CH_W / 2; f = f.cut(box(xc - DR_W / 2 - 1, xc + DR_W / 2 + 1, Y_V - 1, Y_V + T_B + 1, zb, zb + DR_H + 2))
        f = f.cut(cyl((xc, Y_R - T_B - 1, Z0 + 150), (xc, Y_R + 1, Z0 + 150), 6.25))
        for dx in HT_SCR: f = f.cut(cyl((xc + dx, Y_R - T_B - 1, zb + 30), (xc + dx, Y_R + 1, zb + 30), 1.7))
    for x in HOLM_X: f = f.cut(hole((x, F.YFP, Z0), EZ, 9.0, 10))
    for x in PART_X:
        for dx in (-6.0, PART_T + 6.0):
            for y in PT_Y: f = f.cut(hole((x + dx, y, Z0), EZ, 4.3, 10))
    return f
PT_Y = (Y_V + 125.0, Y_V + 222.0); HT_SCR = (-20.0, 20.0)      # Schrauben der Trennwaende: zwischen den Rollen und hinter der hinteren Rolle
def seitenwand(sx):
    """Seitenwand Alu 8: traegt die beiden Wellen (M5 stirnseitig) und schliesst das Endfach; rechts D 20,5 fuer die Kabelverschraubung M20 (Leitungen zum Schaltschrank)."""
    x0, x1 = sorted((sx * (XH - T_S), sx * XH)); f = box(x0, x1, Y_V, Y_R, Z0, Z1 - 3.2)
    for dy in (-DY_ROL, DY_ROL): f = f.cut(cyl((x0 - 1, Y_SP + dy, Z_SH), (x1 + 1, Y_SP + dy, Z_SH), 2.75))
    if sx > 0:
        for z in (Z0 + 60, Z0 + 110): f = f.cut(cyl((x0 - 1, Y_R - 22, z), (x1 + 1, Y_R - 22, z), 10.25))
    return f
def trennblech(side):
    """Blech einer Trennwand (Edelstahl 2, schlechter Waermeleiter): 2 Bodenlaschen 12 nach aussen (zwischen und hinter den Rollen, frei von der Schublade) mit je 1 x D 4,3, 2 Bohrungen D 8,5 fuer die Wellen, Kabelkerbe hinten oben.
    Lokal: x = 0 Aussenflaeche der Trennwand auf dieser Seite, Wand nach +x (side = +1) bzw. -x."""
    zb = Z0 + T_B; sg = side
    f = fuse(box(min(0, sg * 2), max(0, sg * 2), Y_V + T_B + 0.5, Y_R - T_B - 0.5, zb, Z1 - 5.0), *[box(min(sg * 2, sg * 14), max(sg * 2, sg * 14), y0, y1, zb, zb + 2.0) for y0, y1 in ((Y_V + 100.0, Y_V + 150.0), (Y_V + 205.0, Y_R - T_B - 0.5))])
    for dy in (-DY_ROL, DY_ROL): f = f.cut(cyl((-3, Y_SP + dy, Z_SH), (3, Y_SP + dy, Z_SH), 4.25))
    for y in PT_Y: f = f.cut(cyl((sg * 8.0, y, zb - 1), (sg * 8.0, y, zb + 3), 2.15))
    return f.cut(box(-3, 3, Y_R - T_B - 12, Y_R - T_B, Z1 - 17.0, Z1 - 4.0))
def trenndaemm():
    f = box(2, PART_T - 2, Y_V + T_B + 0.5, Y_R - T_B - 0.5, Z0 + T_B + 2.0, Z1 - 5.0)
    for dy in (-DY_ROL, DY_ROL): f = f.cut(cyl((1, Y_SP + dy, Z_SH), (PART_T, Y_SP + dy, Z_SH), 6.0))
    return f.cut(box(1, PART_T, Y_R - T_B - 12, Y_R - T_B, Z1 - 17.0, Z1 - 4.0))
def deckstreifen():
    """fester Deckstreifen (Alu 2) unter dem Ring 1080: 4 x M8 in dessen untere Nut; vorn die Scharniere der 4 Deckel."""
    f = box(-XH, XH, Y_HINGE, Y_R, Z1 - 2.0, Z1)
    for x in HOLM_X: f = f.cut(hole((x, F.YFP, Z1), EZ, 9.0, 10))
    return f
def lid_x(i): return CH_X0[i] - PART_T / 2 + 1.0, CH_X0[i] + CH_W + PART_T / 2 - 1.0
def klappdeckel(i):
    """Deckel eines Abteils: Polycarbonat klar 3 mm, gekantet (Deckflaeche + Front bis zur Lippe), Silikonprofil auf Wanne und Trennwaenden; schwenkt am Deckstreifen nach oben."""
    x0, x1 = lid_x(i); return fuse(box(x0, x1, Y_V - T_L, Y_HINGE - 1.0, Z1 - T_L, Z1), box(x0, x1, Y_V - T_L, Y_V, Z_LIP - 10.0, Z1))
def enddeckel(sx):
    """Abdeckung des Endfachs (Alu 2, gekantet), 2 x M4 in die Seitenwand."""
    x0, x1 = sorted((sx * (CH_X0[3] + CH_W + PART_T / 2 + 1.0), sx * XH))
    return fuse(box(x0, x1, Y_V - 2.0, Y_HINGE - 1.0, Z1 - 2.0, Z1), box(x0, x1, Y_V - 2.0, Y_V, Z_LIP - 10.0, Z1))
def roller():
    """Laufrolle D 22 x 72 mit Borden D 30 x 2 (POM gedreht), 2 Lager 688-2Z.  Achse z, Mitte im Ursprung."""
    if "rol" not in _c:
        h = L_ROL / 2; f = fuse(cyl((0, 0, -h), (0, 0, h), R_ROL), cyl((0, 0, -h), (0, 0, -h + 2), 15.0), cyl((0, 0, h - 2), (0, 0, h), 15.0))
        _c["rol"] = cut(f, cyl((0, 0, -h - 1), (0, 0, h + 1), 4.6), cyl((0, 0, -h - 1), (0, 0, -h + 5), 8.0), cyl((0, 0, h - 5), (0, 0, h + 1), 8.0))
    return _c["rol"]
def spool():
    if "sp" not in _c:
        f = fuse(cyl((0, 0, -SP_W / 2), (0, 0, -SP_W / 2 + 4), SP_D / 2), cyl((0, 0, SP_W / 2 - 4), (0, 0, SP_W / 2), SP_D / 2), cyl((0, 0, -SP_W / 2), (0, 0, SP_W / 2), 88.0))
        _c["sp"] = f.cut(cyl((0, 0, -40), (0, 0, 40), SP_BORE / 2))
    return _c["sp"]
def umlenkbogen():
    """Umlenkbogen (gedruckt): fuehrt den PTFE-Schlauch 4 x 2 von der Wanddurchfuehrung mit R 35 nach oben; Flansch mit 2 x M3 an der Rueckwand.
    Lokal: Wandflaeche y = 0 (Kammerseite +y), Durchfuehrung bei z = 0."""
    if "ub" not in _c:
        pts = [(0.0, 0.0, 0.0)] + [(35.0 * math.sin(a), 0.0, 35.0 * (1 - math.cos(a))) for a in np.radians(np.linspace(0, 90, 10))]
        pts = [(0.0, 0.0, 0.0)] + [(p[0] * 0 + (14.0 if False else p[0] * 14.0 / 35.0), 0.0, p[2]) for p in pts[1:]]
        P3 = [np.array([0.0, p[0], p[2]]) for p in pts]; P3 = [P3[0]] + [q for q0, q in zip(P3[:-1], P3[1:]) if np.linalg.norm(q - q0) > 1e-6]; s = box(-12, 12, 0, 4, -9, 9)
        for a, b in zip(P3[:-1], P3[1:]): s = s.fuse(cyl(a, b, 4.5)).fuse(cq.Solid.makeSphere(4.5, cq.Vector(*map(float, b)), cq.Vector(0, 0, 1), -90, 90, 360))
        s = s.clean()
        for a, b in zip(P3[:-1], P3[1:]): s = s.cut(cyl(a, b, 2.1)).cut(cq.Solid.makeSphere(2.1, cq.Vector(*map(float, b)), cq.Vector(0, 0, 1), -90, 90, 360))
        for sx in (-8, 8): s = s.cut(cyl((sx, -1, 0), (sx, 6, 0), 1.7))
        _c["ub"] = s.cut(box(-20, 20, -20, 0, -20, 60))          # buendig mit der Wandflaeche
    return _c["ub"]

def schublade():
    """Silikagel-Schublade (gedruckt, PA-CF): Kasten 150 x 52 x 40 mit Gitterboden-Einsatz, Frontblende 158 x 48 x 4 mit Griffleiste, 2 Taschen D 6,1 x 3,2 fuer Haltemagnete.
    Lokal: x = Abteilmitte, y = 0 Aussenflaeche der Wannenfront (Schublade nach +y), z = 0 Wannenboden innen."""
    if "dr" not in _c:
        f = fuse(box(-DR_W / 2, DR_W / 2, 0, DR_D, 0.5, DR_H), box(-DR_W / 2 - 4, DR_W / 2 + 4, -4, 0, -2.5, DR_H + 5.5), box(-30, 30, -14, -4, 14, 20))
        f = cut(f, box(-DR_W / 2 + 2, DR_W / 2 - 2, 2, DR_D - 2, 2.5, DR_H + 1))
        for sx in (-1, 1): f = f.cut(cyl((sx * (DR_W / 2 + 0.5), -3.2, DR_H + 2.5), (sx * (DR_W / 2 + 0.5), 0.1, DR_H + 2.5), 3.05))
        _c["dr"] = f
    return _c["dr"]
def heizmodul():
    """PTC-Heizmodul 24 V / 100 W mit Luefter 40 x 10 und Befestigungswinkel (Massbild modelliert): Heizkoerper 60 x 40 x 40, Luefter an der Stirnseite, bläst entlang x.
    Lokal: x = Abteilmitte, y = 0 Innenflaeche der Rueckwand (Modul nach -y), z = 0 Wannenboden innen."""
    if "ht" not in _c:
        f = fuse(box(-30, 30, -44, -4, 10, 50), box(30, 40, -44, -4, 10, 50), box(-26, 26, -4, 0, 22, 38))
        _c["ht"] = cut(f, cyl((29, -24, 30), (41, -24, 30), 18.0), box(-28, 28, -42, -6, 12, 48).cut(box(-28, 28, -42, -6, 20, 22)).cut(box(-28, 28, -42, -6, 30, 32)).cut(box(-28, 28, -42, -6, 40, 42)), *[cyl((dx, -5, 30), (dx, 1, 30), 1.25) for dx in HT_SCR])
    return _c["ht"]
FD = (30.0, 44.0, 44.0)                      # Einzug: Gehaeuse Breite x Tiefe x Hoehe
def einzug_gehaeuse():
    """Einzugsgehaeuse (gedruckt, PPS-CF / PA-CF): Filamentkanal D 2,2 mit Einlauftrichter, Tasche fuer den Doppelrad-Satz, Sitz des PTFE-Schlauchs D 4,1 x 20 am Auslass.
    Einschmelzgewinde: 2 x M3 (Bohrung 4,0 x 6) in der Rueckseite (Schrauben von der Kammerseite durch Umlenkbogen und Wand), 3 x M3 (4,0 x 6) fuer den Deckel, 2 x M2 (3,2 x 4) fuer den Sensor.
    Lokal: Ursprung = Auslass auf der Innenflaeche der Rueckwand, Gehaeuse nach -y, x quer, z hoch."""
    if "fg" not in _c:
        w, d, h = FD; f = fuse(box(-w / 2, w / 2, -d, 0, -h / 2, h / 2), box(-8, 8, -d - 12, -d, -8, 8))
        f = cut(f, cyl((0, -d - 13, 0), (0, 1, 0), 1.1), cyl((0, -20, 0), (0, 1, 0), 2.05), cq.Solid.makeCone(3.5, 1.1, 6.0, cq.Vector(0, -d - 12, 0), cq.Vector(0, 1, 0)),
                box(-w / 2 - 1, 6, -34, -12, -15, 15), cyl((5, -23, -4.5), (w / 2 + 1, -23, -4.5), 11.2))
        for sx in (-8, 8): f = f.cut(cyl((sx, -6, 0), (sx, 1, 0), 2.0))
        for (y, z) in FD_COV: f = f.cut(cyl((-w / 2 - 1, y, z), (-w / 2 + 6, y, z), 2.0))
        for sx in (-3.25, 3.25): f = f.cut(cyl((sx, -d - 0.1, 11.25), (sx, -d + 4.0, 11.25), 1.6))
        _c["fg"] = f
    return _c["fg"]
FD_COV = ((-6.0, 17.0), (-40.0, 17.0), (-40.0, -17.0))
def einzug_deckel():
    if "fc" not in _c:
        w, d, h = FD; f = box(-w / 2 - 3, -w / 2, -d, 0, -h / 2, h / 2)
        for (y, z) in FD_COV: f = f.cut(cyl((-w / 2 - 4, y, z), (-w / 2 + 1, y, z), 1.7))
        _c["fc"] = f
    return _c["fc"]
def einzug_raeder():
    """Doppelrad-Satz (Bondtech BMG: Antriebsrad mit Zahnrad + Mitlaufrad auf Nadellagern, Welle 5) - Massbild modelliert.  Lokal wie das Gehaeuse."""
    if "fr" not in _c: _c["fr"] = fuse(cyl((-12, -23, -4.5), (4, -23, -4.5), 4.0), cyl((-12, -23, 4.5), (4, -23, 4.5), 4.0), cyl((-14, -23, -4.5), (4.9, -23, -4.5), 2.5))
    return _c["fr"]
def einzug_motor():
    """Schrittmotor NEMA 14 rund, flach (D 36 x 20, Welle 5), Wicklung Klasse H (180 Grad C) - Massbild modelliert.  Lokal wie das Gehaeuse."""
    if "fm" not in _c: w = FD[0]; _c["fm"] = fuse(cyl((w / 2, -23, -4.5), (w / 2 + 20, -23, -4.5), 18.0), cyl((5, -23, -4.5), (w / 2, -23, -4.5), 11.0))
    return _c["fm"]
def build():
    A = Asm(); zb = Z0 + T_B
    A.add("Wanne", "Gehaeuse", wanne(), col="sheetw", bez="Wanne, Alu 3 gekantet (Lippe 80 mit 4 Schubladenfenstern / Boden 280 / Rueckwand 233)", mat="EN AW-5754 H22, 3 mm", dim=f"L = {LX - 2 * T_S:.0f}; 8 x D 8, 24 x D 3,4, 4 x D 12,5, 4 x D 9, 20 x D 4,3")
    for sx in (-1, 1):
        sd = "LR"[sx > 0]; A.add(f"Seitenwand_{sd}", "Gehaeuse", seitenwand(sx), col="cnc", bez=f"Seitenwand {'rechts (2 x D 20,5 fuer Kabelverschraubungen M20)' if sx > 0 else 'links'}", mat="EN AW-5083, 8 mm", dim="280 x 233 x 8; 2 x D 5,5 (Wellen)")
        for dy in (-DY_ROL, DY_ROL): A.screw(f"Schraube_Welle_{sd}_{dy:.0f}", "M5", 12, (sx * XH, Y_SP + dy, Z_SH), (sx, 0, 0))
        A.add(f"Enddeckel_{sd}", "Gehaeuse", enddeckel(sx), col="sheetw", bez="Abdeckung Endfach, Alu 2 gekantet", mat="EN AW-5754 H22, 2 mm", dim="33 x 262 (Deck) + 165 (Front)")
    for z in (Z0 + 60, Z0 + 110): A.at(f"Kabelverschraubung_M20_{z - Z0:.0f}", "Elektrik", fuse(cyl((0, 0, -8), (0, 0, 0), 9.9), cyl((0, 0, 0), (0, 0, 5), 12.0), cyl((0, 0, 5), (0, 0, 24), 11.0)).cut(cyl((0, 0, -9), (0, 0, 25), 5.5)), (XH, Y_R - 22, z), (1, 0, 0), (0, 1, 0), col="mag" if "mag" in COL else "#3A3A3A", key="kv", bez="Kabelverschraubung M20 x 1,5 mit Gegenmutter (Leitungsbuendel zum Schaltschrank)", norm="Katalogteil, PA, IP68, Klemmbereich 6 - 12", src="Massbild modelliert")
    A.add("Deckstreifen", "Gehaeuse", deckstreifen(), col="sheetw", bez="Deckstreifen fest, Alu 2", mat="EN AW-5754 H22, 2 mm", dim=f"{LX:.0f} x {Y_R - Y_HINGE:.1f} x 2; 4 x D 9")
    for x in HOLM_X:
        A.slot_joint(f"Schraube_Wanne_Holm_{x:.0f}", "M8", 16, (x, F.YFP, Z0), EZ, (1, 0, 0), T_B)
        A.screw(f"Schraube_Deckstreifen_{x:.0f}", "M8", 12, (x, F.YFP, Z1 - 2.0), -EZ); A.tnut(f"Nutenstein_Deckstreifen_{x:.0f}", "M8", (x, F.YFP, Z1), -EZ, (1, 0, 0))
    # ---- Trennwaende (5): Blech / Daemmung / Blech
    tb = {sg: trennblech(sg) for sg in (1, -1)}; td = trenndaemm()
    for j, x in enumerate(PART_X):
        A.add(f"Trennblech_{j}_links", "Trennwaende", tb[-1], t=(x + 2.0, 0, 0), col="steel", key=("tb", -1), bez="Trennblech (Bodenflansch nach links)", mat="1.4301, 2 mm, gekantet", dim="274 x 227 + Flansch 12; 2 x D 8,5, 2 x D 4,3")
        A.add(f"Trennblech_{j}_rechts", "Trennwaende", tb[1], t=(x + PART_T - 2.0, 0, 0), col="steel", key=("tb", 1), bez="Trennblech (Bodenflansch nach rechts)", mat="1.4301, 2 mm, gekantet", dim="274 x 227 + Flansch 12; 2 x D 8,5, 2 x D 4,3")
        A.add(f"Trennwand_Daemmung_{j}", "Trennwaende", td, t=(x, 0, 0), col="wool" if "wool" in COL else "#E3D9A6", key="td", bez="Daemmplatte 8 zwischen den Trennblechen (Silikonschaum / Aerogelmatte)", mat="Silikonschaum 8 mm", dim="274 x 225 x 8")
        for sg, dx in ((-1, 2 - 8.0), (1, PART_T - 2 + 8.0)):
            for y in PT_Y:
                A.screw(f"Schraube_Trennwand_{j}_{sg}_{y:.0f}", "M4", 12, (x + dx, y, Z0), -EZ, "iso7380_1"); A.nut(f"Mutter_Trennwand_{j}_{sg}_{y:.0f}", "M4", (x + dx, y, zb + 2.0), EZ)
    # ---- Wellen, Rollen, Spulen
    for dy, nm in ((-DY_ROL, "vorn"), (DY_ROL, "hinten")):
        A.at(f"Welle_{nm}", "Rollen", N.pin(8.0, LX - 2 * T_S), (-XH + T_S, Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="steel", bez="Welle 8 h9 x 764, beidseitig M5 x 12 (laeuft durch die 5 Trennwaende)", mat="1.4305 / C45, geschliffen", src="Fertigungsteil", dim="L = 764")
        for k in range(N_SP):
            A.at(f"Rolle_{nm}_{k + 1}", "Rollen", roller(), (xs(k), Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="#EEEEEE", key="rol", bez="Laufrolle 22 x 72 mit Borden 30", mat="POM gedreht", dim="Lagersitze 2 x D 16 x 6")
            for s_ in (-1, 1): A.at(f"Lager_Rolle_{nm}_{k + 1}_{s_}", "Rollen", N.bearing(8.0, 16.0, 5.0), (xs(k) + s_ * (L_ROL / 2 - 2.5) - 2.5, Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="rail", bez="Rillenkugellager 688-2Z (8 x 16 x 5)", norm="688-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
    for k in range(N_SP):
        A.at(f"Spule_{k + 1}", "Spulen", spool(), (xs(k), Y_SP, Z_SP), (1, 0, 0), (0, 1, 0), col="spool" if k < 4 else "spool2", key="sp", alpha=0.9, bez="Filamentspule 1 kg (200 x 67, Bohrung 52) - Referenz", norm="-", src="Referenzkoerper")
    # ---- je Abteil: Deckel, Scharniere, Schublade, Heizmodul, Sensoren
    dr = schublade(); ht = heizmodul()
    for i, x0 in enumerate(CH_X0):
        xc = x0 + CH_W / 2
        A.add(f"Deckel_Abteil_{i + 1}", "Deckel", klappdeckel(i), col="pc", alpha=0.35, bez="Deckel eines Abteils, Polycarbonat klar 3 mm, gekantet, mit Silikon-Dichtprofil", mat="PC 3 mm", dim=f"170 x {Y_HINGE - 1 - Y_V + T_L:.0f} (Deck) + {Z1 - Z_LIP + 10:.0f} (Front)")
        for j, x in enumerate((xc - 50.0, xc + 50.0)):
            hg = fuse(box(x - 15, x + 15, F.YFP - 23.0, F.YFP - 20.0, Z1 + 4, Z1 + 38), cyl((x - 15, Y_HINGE, Z1 + 2.5), (x + 15, Y_HINGE, Z1 + 2.5), 2.5), box(x - 15, x + 15, Y_HINGE - 38, Y_HINGE, Z1, Z1 + 2)).cut(cyl((x, F.YFP - 24.0, Z1 + 20), (x, F.YFP - 19.0, Z1 + 20), 2.75))
            A.add(f"Scharnier_{i + 1}_{j}", "Deckel", hg, col="steel", key=("hinge", i, j), bez="Scharnier 30 x 36, Edelstahl (ein Blatt an der Front des Rings 1080, eines auf dem Deckel)", norm="Katalogteil", src="Massbild modelliert")
            A.slot_joint(f"Schraube_Scharnier_{i + 1}_{j}", "M5", 10, (x, F.YFP - 20.0, Z1 + 20), (0, -1, 0), (1, 0, 0), 3.0)
        A.add(f"Silikagel_Schublade_{i + 1}", "Trocknung", dr, t=(xc, Y_V, zb), col="druck", key="dr", bez="Silikagel-Schublade 150 x 52 x 40 mit Frontblende und Griff (ca. 200 g Silikagel-Perlen)", mat="PA-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="keine Verschraubung; 2 Magnettaschen D 6,1 x 3,2")
        for sx in (-1, 1): A.at(f"Magnet_Schublade_{i + 1}_{sx}", "Trocknung", cyl((0, 0, 0), (0, 3.0, 0), 3.0), (xc + sx * (DR_W / 2 + 0.5), Y_V - 3.1, zb + DR_H + 2.5), EZ, (1, 0, 0), col="mag" if "mag" in COL else "#3A3A3A", key="drm", bez="Scheibenmagnet D 6 x 3, SmCo (haelt die Schublade an der Stahl-Gegenplatte der Lippe)", norm="Kaufteil D6x3", mat="SmCo", src="Massbild modelliert")
        A.add(f"Heizmodul_{i + 1}", "Heizung", ht, t=(xc, Y_R - T_B, zb), col="heat", key="ht", bez="PTC-Heizmodul 24 V / 100 W mit Luefter 40 x 10 und Temperaturbegrenzer", norm="Kaufteil (Massbild 70 x 40 x 40 pruefen)", src="Massbild modelliert")
        for dx in HT_SCR: A.screw(f"Schraube_Heizmodul_{i + 1}_{dx:.0f}", "M3", 8, (xc + dx, Y_R, zb + 30), (0, 1, 0), "iso7380_1")
        A.add(f"Sensor_T_rF_{i + 1}", "Sensoren", box(xc - 8, xc + 8, Y_R - T_B - 6, Y_R - T_B, Z0 + 100, Z0 + 120), col="#7FBF8C", bez="Temperatur- / Feuchtesensor SHT31 (I2C, Adresse 0x44 / 0x45) im Abteil, an der Rueckwand", norm="Kaufteil (Sensirion SHT31-D auf Traegerplatine)", src="Platzhalter 16 x 20 x 6")
        A.add(f"Temperaturfuehler_Abteil_{i + 1}", "Sensoren", cyl((xc + 44, Y_R - T_B - 30, zb + 30), (xc + 44, Y_R - T_B - 30, zb + 55), 1.5), col="steel", key=("ntc", i), bez="Temperaturfuehler NTC 100k (Glasperle in Huelse D 3 x 25) im Luftstrom des Heizmoduls - Regelung des Abteils", norm="Kaufteil NTC 100k B3950, D 3 x 25", src="Massbild modelliert")
        A.at(f"Kabeltuelle_Abteil_{i + 1}", "Elektrik", fuse(cyl((0, -2, 0), (0, 0, 0), 8.0), cyl((0, 0, 0), (0, 3, 0), 6.2), cyl((0, 3, 0), (0, 5, 0), 8.0)).cut(cyl((0, -3, 0), (0, 6, 0), 4.0)), (xc, Y_R - T_B, Z0 + 150), EZ, (1, 0, 0), col="#1E1E1E", key="tue", bez="Kabeltuelle D 12,5 (Silikon), Leitungen des Abteils in den Kabelkanal an der Rueckwand", norm="Katalogteil", src="Massbild modelliert")
    # ---- je Spule: Einzug innen an der Rueckwand, Umlenkbogen aussen (Kammerseite); gemeinsame Schrauben M3 x 16 in Einschmelzgewinde des Einzugsgehaeuses
    fg, fc, fr, fm = einzug_gehaeuse(), einzug_deckel(), einzug_raeder(), einzug_motor()
    fsw = cut(box(-6.4, 6.4, -FD[1] - 5.8, -FD[1], 8.0, 14.5), *[cyl((sx, -FD[1] - 6, 11.25), (sx, -FD[1] + 1, 11.25), 1.1) for sx in (-3.25, 3.25)])
    for k in range(N_SP):
        o = np.array([xs(k), Y_R - T_B, Z_OUT])
        A.add(f"Einzug_Gehaeuse_T{k + 1}", "Einzug", fg, t=o, col="druck", key="fg", bez="Einzugsgehaeuse mit Einlauftrichter", mat="PPS-CF / PA-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="30 x 56 x 44; Einschmelzgewinde 5 x M3 (Bohrung 4,0 x 6), 2 x M2 (Bohrung 3,2 x 4)")
        A.add(f"Einzug_Deckel_T{k + 1}", "Einzug", fc, t=o, col="druck", key="fc", bez="Deckel des Einzugs", mat="PPS-CF / PA-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="44 x 44 x 3; 3 x D 3,4")
        A.add(f"Einzug_Radsatz_T{k + 1}", "Einzug", fr, t=o, col="steel", key="fr", bez="Doppelrad-Satz gehaertet (Antriebsrad, Mitlaufrad, Nadellager, Welle)", norm="Bondtech BMG Drive Gear Kit 1,75", src="Massbild modelliert")
        A.add(f"Einzug_Motor_T{k + 1}", "Einzug", fm, t=o, col="motor", key="fm", bez="Schrittmotor NEMA 14 rund, 20 mm, 1 A, Klasse H (180 Grad C)", norm="LDO-36STH20-1004AHG", src="Massbild modelliert")
        A.add(f"Filamentsensor_T{k + 1}", "Einzug", fsw, t=o, col="#1E1E1E", key="fsw", bez="Filamentsensor: Mikroschalter mit Rolle am Einlauf (erkennt Filamentende / Filament geladen)", norm="Omron D2F-L (12,8 x 5,8 x 6,5)", src="Massbild modelliert")
        for sx in (-3.25, 3.25): A.screw(f"Schraube_Sensor_T{k + 1}_{sx:.0f}", "M2", 8, o + np.array([sx, -FD[1] - 5.8, 11.25]), (0, -1, 0), wash=False)
        for j, (y, z) in enumerate(FD_COV): A.screw(f"Schraube_Einzugdeckel_T{k + 1}_{j}", "M3", 8, o + np.array([-FD[0] / 2 - 3, y, z]), (-1, 0, 0), "iso7380_1")
        A.add(f"Umlenkbogen_T{k + 1}", "Abgang", umlenkbogen(), t=(xs(k), Y_R, Z_OUT), col="druck", key="ub", bez="Umlenkbogen 90 Grad nach oben (Schlauchhalter)", mat="PA12-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="R 35, Bohrung 4,2; 2 x D 3,4 (Schrauben in das Einzugsgehaeuse)")
        for sx in (-8, 8): A.screw(f"Schraube_Umlenkbogen_T{k + 1}_{sx}", "M3", 12, (xs(k) + sx, Y_R + 4.0, Z_OUT), (0, 1, 0), "iso7380_1")
    # ---- Endfach rechts: Uebergabeklemmen
    xk = CH_X0[3] + CH_W + PART_T + 2.0
    A.add("Tragschiene_Endfach", "Elektrik", box(xk, xk + 7.5, Y_V + 60, Y_R - 40, Z0 + 150, Z0 + 185), col="steel", bez="Tragschiene TS 35 x 7,5, L = 175 (am Trennblech, 2 x M4)", norm="EN 60715 TS 35/7,5", mat="Stahl verzinkt", src="Normmass modelliert")
    A.add("Klemmenleiste_X20", "Elektrik", box(xk + 7.5, xk + 26, Y_V + 70, Y_V + 70 + 26 * 5.2, Z0 + 140, Z0 + 195), col="#9AA3AD", bez="Klemmenleiste X20: 26 Durchgangsklemmen 2,5 mm2 (8 Motoren ueber Steckverbinder direkt; hier Heizungen, Luefter, Fuehler, Sensoren, Schirm)", norm="WAGO TOPJOB S 2002-1201 (26 x) + Endplatte + 2 Endhalter", src="Huellkoerper nach Datenblattmass 5,2 x 48,5 x 32,9")
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); A = build(); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s; Spulenmitte z", round(Z_SP, 1), "y", Y_SP, "Einheit y", Y_V, Y_R, "z", Z0, Z1)
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v12_BG3_Filamentbox.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v12_BG3_Filamentbox") / 1e6, 2), "MB")
