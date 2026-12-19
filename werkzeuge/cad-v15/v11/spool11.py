"""D5X-TC v11 - Baugruppe 3: Spuleneinheit (8 Spulen in einer Reihe, eingehaust, beheizt) mit Schlauchabgang je Tool.   D5X_VAR=v11 python3 -m v11.spool11 [--step]
Lage (Stand 30.11. mittags): Rueckwand der Einheit = Frontwand der Kammer (y = Y_F), zwischen Traegerholm 805 (OK 825) und Ring 1080 (UK 1060) geklemmt.
Vor der Dockreihe bleibt der Schlauchraum 110 tief bis zur Decke frei (wie v10); Abgaenge = Halter bei y Y_F + 14, z 1050, nach oben gerichtet."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
import cadquery as cq
from . import norm11 as N, frame11 as F
from .norm11 import loc, frame, box, cyl, prism, cut, fuse
from .frame11 import Asm, EZ, hole, COL, OUT
from v7 import machine7 as P7

N_SP, PITCH_SP = 8, 92.0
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
def xs(k): return (k - (N_SP - 1) / 2.0) * PITCH_SP
_c = {}

def wanne():
    """Wanne (Alu 3, gekantet): Frontlippe 80 hoch, Boden, Rueckwand bis 1058 mit 8 Durchfuehrungen D 10,2."""
    f = fuse(box(-XH + T_S, XH - T_S, Y_V, Y_R, Z0, Z0 + T_B), box(-XH + T_S, XH - T_S, Y_V, Y_V + T_B, Z0, Z_LIP), box(-XH + T_S, XH - T_S, Y_R - T_B, Y_R, Z0, Z1 - 2.0))
    for k in range(N_SP): f = f.cut(cyl((xs(k), Y_R - T_B - 1, Z_OUT), (xs(k), Y_R + 1, Z_OUT), 5.1))
    for x in HOLM_X: f = f.cut(hole((x, F.YFP, Z0), EZ, 9.0, 10))
    for x in X_SUP:
        for y in SUP_Y: f = f.cut(hole((x, y, Z0), EZ, 4.5, 10))
    for sx in (-1, 1):
        for (y, z) in EDGE_B: f = f.cut(hole((sx * (XH - T_S), y, z), (1, 0, 0), 4.5, 6)) if False else f
    return f
HOLM_X = (-330.0, -150.0, 150.0, 330.0); SUP_Y = (Y_SP - 40.0, Y_SP + 40.0)
EDGE_B = ()
def seitenwand(sx):
    """Seitenwand Alu 8: traegt die beiden Wellen (M5 stirnseitig), Wanne und Deckstreifen (M4 in die Kanten)."""
    x0, x1 = sorted((sx * (XH - T_S), sx * XH)); f = box(x0, x1, Y_V, Y_R, Z0, Z1 - 3.2)
    f = f.cut(cq.Workplane("YZ").polyline([(Y_V - 1, Z_LIP), (Y_V + 40, Z_LIP + 0.0), (Y_V - 1, Z_LIP)]).close().extrude(1).val()) if False else f
    for dy in (-DY_ROL, DY_ROL): f = f.cut(cyl((x0 - 1, Y_SP + dy, Z_SH), (x1 + 1, Y_SP + dy, Z_SH), 2.75))
    if sx > 0: f = f.cut(cyl((x0 - 1, Y_R - 80, Z1 - 40), (x1 + 1, Y_R - 80, Z1 - 40), 12.5))          # Abluftoeffnung D 25 (rechts)
    return f
def deckstreifen():
    """fester Deckstreifen (Alu 2) unter dem Ring 1080: 4 x M8 in dessen untere Nut; vorn die Scharniere."""
    f = box(-XH, XH, Y_HINGE, Y_R, Z1 - 2.0, Z1)
    for x in HOLM_X: f = f.cut(hole((x, F.YFP, Z1), EZ, 9.0, 10))
    return f
def klappdeckel():
    """Klappdeckel PC klar 3 mm, gekantet: Deckflaeche + Front bis zur Lippe; schwenkt am Deckstreifen nach oben."""
    return fuse(box(-XH, XH, Y_V - T_L, Y_HINGE - 1.0, Z1 - T_L, Z1), box(-XH, XH, Y_V - T_L, Y_V, Z_LIP - 10.0, Z1))
def roller():
    """Laufrolle D 22 x 80 mit Borden D 30 x 2 (gedreht POM oder gedruckt), 2 Lager 688-2Z.  Achse z, Mitte im Ursprung."""
    if "rol" not in _c:
        f = fuse(cyl((0, 0, -42), (0, 0, 42), R_ROL), cyl((0, 0, -42), (0, 0, -40), 15.0), cyl((0, 0, 40), (0, 0, 42), 15.0))
        _c["rol"] = cut(f, cyl((0, 0, -43), (0, 0, 43), 4.6), cyl((0, 0, -43), (0, 0, -37), 8.0), cyl((0, 0, 37), (0, 0, 43), 8.0))
    return _c["rol"]
def spool():
    if "sp" not in _c:
        f = fuse(cyl((0, 0, -SP_W / 2), (0, 0, -SP_W / 2 + 4), SP_D / 2), cyl((0, 0, SP_W / 2 - 4), (0, 0, SP_W / 2), SP_D / 2), cyl((0, 0, -SP_W / 2), (0, 0, SP_W / 2), 88.0))
        _c["sp"] = f.cut(cyl((0, 0, -40), (0, 0, 40), SP_BORE / 2))
    return _c["sp"]
def wellenbock():
    """Wellenbock Alu 6 (zwischen den Rollen): stuetzt beide Wellen, 2 x M4 von unten."""
    f = box(-3, 3, Y_SP - 62, Y_SP + 62, Z0 + T_B, Z_SH + 10)
    for dy in (-DY_ROL, DY_ROL): f = f.cut(cyl((-4, Y_SP + dy, Z_SH), (4, Y_SP + dy, Z_SH), 4.05))
    for y in SUP_Y: f = f.cut(cyl((0, y, Z0 + T_B - 1), (0, y, Z0 + T_B + 10), 1.65))
    return f.cut(box(-4, 4, Y_SP - 30, Y_SP + 30, Z_SH + 2, Z_SH + 11))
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
def fitting():
    """Schott-Steckverschraubung fuer Schlauch 4 mm (M10 x 1, SW 14) - Massbild modelliert.  Lokal: Wandmitte im Ursprung, Achse y."""
    if "fit" not in _c:
        f = fuse(cyl((0, -14, 0), (0, 1.5, 0), 5.0), cq.Workplane("XZ").polygon(6, 16.0).extrude(4.0).translate((0, -1.5, 0)).val() if False else cyl((0, -6, 0), (0, -2.5, 0), 8.0))
        _c["fit"] = f.cut(cyl((0, -15, 0), (0, 2, 0), 2.05))
    return _c["fit"]

def build():
    A = Asm(); zb = Z0 + T_B
    A.add("Wanne", "Gehaeuse", wanne(), col="sheetw", bez="Wanne, Alu 3 gekantet (Lippe 80 / Boden 280 / Rueckwand 233)", mat="EN AW-5754 H22, 3 mm", dim=f"L = {LX - 2 * T_S:.0f}; 8 x D 10,2, 4 x D 9, 6 x D 4,5")
    for sx in (-1, 1):
        sd = "LR"[sx > 0]; A.add(f"Seitenwand_{sd}", "Gehaeuse", seitenwand(sx), col="cnc", bez=f"Seitenwand {'rechts (mit Abluftoeffnung D 25)' if sx > 0 else 'links'}", mat="EN AW-5083, 8 mm", dim="280 x 233 x 8; 2 x D 5,5 (Wellen)")
        for dy in (-DY_ROL, DY_ROL): A.screw(f"Schraube_Welle_{sd}_{dy:.0f}", "M5", 12, (sx * XH, Y_SP + dy, Z_SH), (sx, 0, 0))
    A.add("Deckstreifen", "Gehaeuse", deckstreifen(), col="sheetw", bez="Deckstreifen fest, Alu 2", mat="EN AW-5754 H22, 2 mm", dim=f"{LX:.0f} x {Y_R - Y_HINGE:.1f} x 2; 4 x D 9")
    A.add("Klappdeckel", "Gehaeuse", klappdeckel(), col="pc", alpha=0.35, bez="Klappdeckel, Polycarbonat klar 3 mm, gekantet", mat="PC 3 mm", dim=f"{LX:.0f} x {Y_HINGE - 1 - Y_V + T_L:.0f} (Deck) + {Z1 - Z_LIP + 10:.0f} (Front)")
    for x in HOLM_X:
        A.slot_joint(f"Schraube_Wanne_Holm_{x:.0f}", "M8", 16, (x, F.YFP, Z0), EZ, (1, 0, 0), T_B)
        A.screw(f"Schraube_Deckstreifen_{x:.0f}", "M8", 12, (x, F.YFP, Z1 - 2.0), -EZ); A.tnut(f"Nutenstein_Deckstreifen_{x:.0f}", "M8", (x, F.YFP, Z1), -EZ, (1, 0, 0))
    for sx in (-1, 1):
        for i, x in enumerate((-250.0, 250.0)) if sx > 0 else ():
            hg = fuse(box(x - 20, x + 20, F.YFP - 23.0, F.YFP - 20.0, Z1 + 4, Z1 + 38), cyl((x - 20, Y_HINGE, Z1 + 2.5), (x + 20, Y_HINGE, Z1 + 2.5), 2.5), box(x - 20, x + 20, Y_HINGE - 38, Y_HINGE, Z1, Z1 + 2)).cut(cyl((x, F.YFP - 24.0, Z1 + 20), (x, F.YFP - 19.0, Z1 + 20), 2.75))
            A.add(f"Scharnier_{i}", "Gehaeuse", hg, col="steel", key=("hinge", i), bez="Scharnier 40 x 36, Edelstahl (ein Blatt an der Front des Rings 1080, eines auf dem Deckel)", norm="Katalogteil", src="Massbild modelliert")
            A.slot_joint(f"Schraube_Scharnier_{i}", "M5", 10, (x, F.YFP - 20.0, Z1 + 20), (0, -1, 0), (1, 0, 0), 3.0)
    # ---- Wellen, Rollen, Spulen
    for dy, nm in ((-DY_ROL, "vorn"), (DY_ROL, "hinten")):
        A.at(f"Welle_{nm}", "Rollen", N.pin(8.0, LX - 2 * T_S), (-XH + T_S, Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="steel", bez="Welle 8 h9 x 764, beidseitig M5 x 12", mat="1.4305 / C45, geschliffen", src="Fertigungsteil", dim="L = 764")
        for k in range(N_SP):
            A.at(f"Rolle_{nm}_{k + 1}", "Rollen", roller(), (xs(k), Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="rolle" if "rolle" in COL else "#EEEEEE", key="rol", bez="Laufrolle 22 x 84 mit Borden 30", mat="POM gedreht (oder PA12-CF gedruckt)", dim="Lagersitze 2 x D 16 x 6")
            for s_ in (-1, 1): A.at(f"Lager_Rolle_{nm}_{k + 1}_{s_}", "Rollen", N.bearing(8.0, 16.0, 5.0), (xs(k) + s_ * 39.5 - 2.5, Y_SP + dy, Z_SH), (1, 0, 0), (0, 1, 0), col="rail", bez="Rillenkugellager 688-2Z (8 x 16 x 5)", norm="688-2Z", mat="Waelzlagerstahl", src="Normmass modelliert")
    wb = wellenbock()
    for x in X_SUP:
        A.add(f"Wellenbock_{x:.0f}", "Rollen", wb, t=(x, 0, 0), col="cnc", key="wb", bez="Wellenbock, Alu 6", mat="EN AW-5083, 6 mm", dim="124 x 25 x 6; 2 x D 8,1, 2 x M4")
        for y in SUP_Y: A.screw(f"Schraube_Wellenbock_{x:.0f}_{y:.0f}", "M4", 10, (x, y, Z0), -EZ)
    for k in range(N_SP):
        A.at(f"Spule_{k + 1}", "Spulen", spool(), (xs(k), Y_SP, Z_SP), (1, 0, 0), (0, 1, 0), col="spool" if k < 4 else "spool2", key="sp", alpha=0.9, bez="Filamentspule 1 kg (200 x 67, Bohrung 52) - Referenz", norm="-", src="Referenzkoerper")
    # ---- Abgaenge: Schottverschraubung + Umlenkbogen nach oben (= Schlauchhalter y Y_F + 14, z 1050)
    for k in range(N_SP):
        A.add(f"Schottverschraubung_T{k + 1}", "Abgang", fitting(), t=(xs(k), Y_R - T_B / 2, Z_OUT), col="steel", key="fit", bez="Schott-Steckverschraubung Schlauch 4 mm, M10 x 1", norm="Katalogteil (z. B. PM-4)", mat="Messing vernickelt", src="Massbild modelliert")
        A.add(f"Umlenkbogen_T{k + 1}", "Abgang", umlenkbogen(), t=(xs(k), Y_R, Z_OUT), col="druck", key="ub", bez="Umlenkbogen 90 Grad nach oben (Schlauchhalter)", mat="PA12-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="R 35, Bohrung 4,2; 2 x D 3,4")
    # ---- Heizung, Abluft
    for i, x in enumerate((-230.0, 230.0)):
        A.add(f"Heizluefter_{i + 1}", "Heizung", box(x - 30, x + 30, Y_R - T_B - 44, Y_R - T_B - 4, zb, zb + 60).fuse(cyl((x + 30, Y_R - T_B - 24, zb + 30), (x + 42, Y_R - T_B - 24, zb + 30), 19.0)), col="heat", key=("ht", i), bez="PTC-Heizluefter 24 V / 100 W mit Luefter 40 und Uebertemperaturschutz", norm="Katalogteil", src="Massbild modelliert (Platzhalter 60 x 40 x 60)")
    A.add("Abluftklappe", "Heizung", box(XH, XH + 22, Y_R - 102, Y_R - 58, Z1 - 62, Z1 - 18), col="druck", bez="Abluftklappe mit Servo (gedruckt), an der Seitenwand rechts", mat="PA12-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="44 x 44 x 22, Oeffnung D 25")
    A.add("Sensor_T_rF", "Heizung", box(-8, 8, Y_R - T_B - 6, Y_R - T_B, Z1 - 60, Z1 - 40), col="el" if "el" in COL else "#7FBF8C", bez="Temperatur- / Feuchtesensor (SHT4x) an der Rueckwand", norm="Katalogteil", src="Platzhalter")
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); A = build(); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s; Spulenmitte z", round(Z_SP, 1), "y", Y_SP, "Einheit y", Y_V, Y_R, "z", Z0, Z1)
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v11_BG3_Spuleneinheit.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v11_BG3_Spuleneinheit") / 1e6, 2), "MB")
