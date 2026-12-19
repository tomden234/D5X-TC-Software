"""D5X-TC v12 - Baugruppe 5: Kabelfuehrung, Fuehler, Bedienelemente, Beleuchtung.   D5X_VAR=v12 python3 -m v12.cable12 [--step]
Zwei Kabelwege vom Schaltschrank (Rueckwand):
  unten: Wanddurchfuehrung z 200 ... 240 -> Kabelschacht innen an der Rueckwand (bis zum Boden) -> Bodenschlitz -> Bettantriebe unter der Bodenplatte;
         in den Schacht muenden der Schutzschlauch des Betts, die beiden Kammerheizer und der Fuehler "Kammer unten".
  oben:  Aussenkanal auf der Rueckwand ueber dem Schrank -> Wanddurchfuehrung z 1285 ... 1335 -> Haube -> Kopfraum; dort Verdrahtungskanaele zu den
         6 Antriebsmotoren, dem CPAP-Geblaese, der Kopfversorgung (Deckendurchfuehrung) und zum Eckkanal vorn rechts (Spuleneinheit, Display, Not-Halt, Tuerkontakte).
Alle Blechteile mit Einnietmuttern (keine Gewinde im Blech), gedruckte Teile gibt es in dieser Baugruppe nicht."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, chamber12 as K
from .norm12 import loc, box, cyl, cut, fuse
from .frame12 import Asm, EZ, OUT

T = 1.5; W_O = K.T_I + K.WD + K.T_O                               # Blechdicke der Kanaele; Aussenflaeche der Wand (44)
ZD = (1366.0, 1406.0)                                             # Verdrahtungskanaele im Kopfraum (zwischen Deckendaemmung 1364 und Kopfplatte 1421)
TRUNK_X = (99.5, 124.5)
C_AL, C_ST, C_DUCT, C_HOSE, C_SENS = "#AEB7C2", "#BFC2C7", "#8C9199", "#2B2B2B", "#C9A227"

def ucover(u0, u1, z0, z1, d, tabs=(), inner=True, closed=""):
    """U-Abdeckung aus Blech T an einer Wand (Wand lokal: x = u, y = z, z = w).  inner: in die Kammer (w 0 ... -d), sonst aussen (w 44 ... 44 + d).
    tabs: Befestigungslaschen (ua, ub, za, zb) in der Wandebene; closed: "b" Boden, "t" Deckel."""
    za = z0 + T if "b" in closed else z0 - 1; zb = z1 - T if "t" in closed else z1 + 1
    if inner: f = box(u0, u1, z0, z1, -d, 0).cut(box(u0 + T, u1 - T, za, zb, -d + T, 1)); tb = [box(a, b, c, e, -T, 0) for (a, b, c, e) in tabs]
    else: f = box(u0, u1, z0, z1, W_O, W_O + d).cut(box(u0 + T, u1 - T, za, zb, W_O - 1, W_O + d - T)); tb = [box(a, b, c, e, W_O, W_O + T) for (a, b, c, e) in tabs]
    return fuse(f, *tb).clean() if tb else f
def tube(pts, r, ri=0.0):
    """Schlauch / Schutzrohr entlang eines Polygonzugs (Zylinder + Kugeln an den Knicken)."""
    P = [np.asarray(p, float) for p in pts]; f = None
    for a, b in zip(P[:-1], P[1:]): c = cyl(a, b, r); f = c if f is None else f.fuse(c)
    for p in P[1:-1]: f = f.fuse(cq.Solid.makeSphere(r, cq.Vector(0, 0, 0)).moved(cq.Location(cq.Vector(*p))))
    return f.clean()
def duct(x0, x1, y0, y1): return box(x0, x1, y0, y1, ZD[0], ZD[1]).cut(box(x0 + 1.5, x1 - 1.5, y0 - 1, y1 + 1, ZD[0] + 1.5, ZD[1] - 1.5))
def probe(L=30.0): return fuse(cyl((0, 0, 0), (0, 0, 3.0), 4.5), cyl((0, 0, -4.0), (0, 0, 0), 2.5), cyl((0, 0, 3.0), (0, 0, 3.0 + L), 2.0))       # Sechskant / Gewinde M5 / Huelse D 4
def rivnut(d, L=11.0): return cyl((0, 0, 0), (0, 0, L), d / 2 + 0.95).cut(cyl((0, 0, -1), (0, 0, L + 1), d / 2 + 0.05))

def build():
    A = Asm(); H = K.WALL["H"]; V = K.WALL["V"]; kh = dict(R=H["R"], t=H["o"]); kv = dict(R=V["R"], t=V["o"]); AL = "EN AW-5754 H22, 1,5 mm"
    def nut(name, d, k, u, z, w, n):                                # Einnietmutter: Koerper von der Blechflaeche (w) in Richtung n
        W = K.WALL[k]; A.at(name, "Einnietmuttern", rivnut(d), K.wl(k, u, z, w), np.asarray(n, float), W["t"], col="steel", key=("rn", d), bez=f"Einnietmutter M{d:.0f}, Senkkopf, Stahl verzinkt (Blech 0,5 ... 3)", norm=f"Einnietmutter M{d:.0f} Senkkopf, geschlossen", src="Massbild modelliert")
    # ================================================================ Weg unten: Kabelschacht an der Rueckwand
    u0, u1, d = K.SHAFT; z0, z1 = K.SH_Z; uc = K.HU - 104.0
    sh = ucover(u0, u1, z0, z1, d, tabs=((u1, u1 + 10, z0, z1), (u0 - 10, u0, z0, z1)), closed="t")
    sh = cut(sh, cyl((uc, -235.0, -d - 1), (uc, -235.0, -d + 3), 10.3), cyl((u0 - 1, -180.0, -15.0), (u0 + 3, -180.0, -15.0), 6.0), box(u1 - 3, u1 + 1, z0 - 1, z0 + 10, -17.0, -2.0),
             cyl((K.HU - 115.0, 100.0, -d - 1), (K.HU - 115.0, 100.0, -d + 3), 2.6), *[cyl((u, z, -3), (u, z, 1), 2.25) for (u, z) in K.SH_SCR])
    A.add("Kabelschacht_unten", "Kabelweg unten", sh, col=C_AL, bez="Kabelschacht unten: U-Abdeckung 36 x 30 mit Laschen, oben geschlossen; Bohrungen fuer Bettschlauch (D 20,6), Heizerleitung (D 12), Fuehler (D 5,2)", mat=AL, dim=f"L = {z1 - z0:.0f}; 6 x D 4,5", **kh)
    for i, (u, z) in enumerate(K.SH_SCR): A.screw(f"Schraube_Schacht_{i}", "M4", 8, K.wl("H", u, z, -T), -H["n"], "iso7380_1"); nut(f"Einnietmutter_Schacht_{i}", 4, "H", u, z, 0.0, H["n"])
    def huelse(name, win, w1, txt):
        a, b, c, e = win; f = box(a + 2.5, b - 2.5, c + 2.5, e - 2.5, 0.0, w1).cut(box(a + 3.5, b - 3.5, c + 3.5, e - 3.5, -1.0, w1 + 1))
        A.add(name, "Wanddurchfuehrungen", f, col=C_ST, bez=f"Wandhuelse {b - a - 5:.0f} x {e - c - 5:.0f}, Edelstahl 1, L {w1:.0f} ({txt}), mit Hochtemperatur-Silikon eingeklebt, Kanten entgratet", mat="1.4301, 1 mm", dim="gekantet und geheftet", **kh)
    huelse("Wandhuelse_unten", K.CABW, W_O + 5.5, "Schaltschrank -> Kabelschacht"); huelse("Wandhuelse_oben", K.UPW, W_O, "Aussenkanal -> Haube")
    # Schutzschlauch des Betts (2 Heizzonen 230 V, Schutzleiter, 2 Temperaturwaechter, PT1000, 2 NTC): von der Nabe des Bettsterns in den Schacht
    A.add("Schutzschlauch_Bett", "Kabelweg unten", tube([(0, 0, -50), (0, 0, -150), (55, 130, -258), (104, 320, -246), (104, 415 - 12, -235)], 10.2), col=C_HOSE,
          bez="Wellschlauch NW 17 (D 21,2 / 16,5), PA 12 hochflexibel bis 150 Grad C, L ca. 700: Leitungen des Betts; haengt als tiefe Schlaufe, folgt Hub -120 ... +150 und Neigung +-30 Grad (Nabe wandert bis 28 mm)", norm="Wellschlauch NW 17, PA 12 (z. B. Murrflex EW-PAE)", src="Verlauf in Grundstellung modelliert")
    A.add("Schlauchverschraubung_Bett", "Kabelweg unten", cyl((104, 415 - 12, -235), (104, 415, -235), 13.0).cut(cyl((104, 415 - 13, -235), (104, 416, -235), 10.3)), col="#3A3A3A", bez="Schlauchverschraubung NW 17 / M20 x 1,5, gerade, mit Gegenmutter (im Kabelschacht)", norm="Katalogteil NW 17 - M20", src="Massbild modelliert")
    A.add("Bodenkanal_Heizer_links", "Kabelweg unten", box(-118, 86, 431.5, 443.0, -288.0, -276.0).cut(box(-119, 87, 432.5, 442.0, -289.0, -277.0)), col=C_AL, bez="Bodenkanal 11,5 x 12 (U-Profil, Alu 1), Leitung des linken Kammerheizers an der Rueckwand entlang in den Kabelschacht; mit Hochtemperatur-Klebeband fixiert", mat="EN AW-6060, U 12 x 12 x 1 (auf 11,5 gefraest oder Kantteil)", dim="L = 204")
    # Bettantriebe (unter der Bodenplatte): je Motor ein Schutzschlauch NW 7,5 zum Bodenschlitz
    for n, (p0, mid, end, zz) in dict(A=((-235, -135), [(-200, 380), (60, 398)], (96.5, 426.0), -360.0), B=((235, -135), [(200, 380), (150, 398)], (111.5, 426.0), -360.0), C=((36, 325), [(104, 385)], (104.0, 434.5), -375.0)).items():
        pts = [(p0[0], p0[1], zz)] + [(q[0], q[1], zz) for q in mid] + [(end[0], end[1], zz), (end[0], end[1], -282.0)]
        A.add(f"Schutzschlauch_Bettmotor_{n}", "Kabelweg unten", tube(pts, 5.0), col=C_HOSE, key=("sm", n), bez="Wellschlauch NW 7,5 (D 10), PA 6: Motor- und Bremsleitung eines Bettantriebs, unter der Bodenplatte mit Schellen am Grundrahmen", norm="Wellschlauch NW 7,5, PA 6", src="Verlauf modelliert")
    # ================================================================ Weg oben: Aussenkanal, Haube, Kopfraum
    a, b, d = K.ODUCT; f = ucover(a, b, 1110.0, 1340.0, d, tabs=((a - 10, a, 1120, 1340), (b, b + 10, 1120, 1340)), inner=False, closed="t")
    f = cut(f, *[cyl((u, z, W_O - 1), (u, z, W_O + 3), 2.75) for (u, z) in K.OD_SCR])
    A.add("Aussenkanal_Rueckwand", "Kabelweg oben", f, col="#6B7480", bez="Aussenkanal 60 x 40 auf der Rueckwand, vom Dach des Schaltschranks zur oberen Wanddurchfuehrung; Stahlblech 1,5, pulverbeschichtet wie der Schrank", mat="DC01, 1,5 mm", dim="L = 230; 4 x D 5,5", **kh)
    for i, (u, z) in enumerate(K.OD_SCR): A.screw(f"Schraube_Aussenkanal_{i}", "M5", 10, K.wl("H", u, z, W_O + T), H["n"], "iso7380_1"); nut(f"Einnietmutter_Aussenkanal_{i}", 5, "H", u, z, W_O, -H["n"])
    a, b, z0, d = K.HOOD; f = ucover(a, b, z0, K.Z_CE, d, tabs=((a - 10, a, 1285, 1320), (b, b + 10, 1285, 1320)), closed="b")
    f = cut(f, cyl((K.HU - 112.0, 1295.0, -d - 1), (K.HU - 112.0, 1295.0, -d + 3), 2.6), *[cyl((u, z, -3), (u, z, 1), 2.25) for (u, z) in K.HOOD_SCR])
    A.add("Haube_oben", "Kabelweg oben", f, col=C_AL, bez="Haube 43 x 30 unter der Decke: fuehrt die Leitungen von der oberen Wanddurchfuehrung durch das Deckenblech in den Kopfraum; unten geschlossen", mat=AL, dim="H = 66; 2 x D 4,5, D 5,2 (Fuehler)", **kh)
    for i, (u, z) in enumerate(K.HOOD_SCR): A.screw(f"Schraube_Haube_{i}", "M4", 8, K.wl("H", u, z, -T), -H["n"], "iso7380_1"); nut(f"Einnietmutter_Haube_{i}", 4, "H", u, z, 0.0, H["n"])
    VK = dict(col=C_DUCT, key=None, norm="Verdrahtungskanal 25 x 40, halogenfrei (PC/ABS), mit Deckel", src="Massbild modelliert")
    for nm, (x0, x1, y0, y1), txt in (("Stamm", (TRUNK_X[0], TRUNK_X[1], -392.0, 405.0), "Stammkanal von der Haube hinten nach vorn"), ("vorn", (TRUNK_X[1], 440.0, -392.0, -367.0), "zum Eckkanal vorn rechts (Spuleneinheit, Display, Not-Halt)"),
                                      ("Mitte_links", (-260.0, TRUNK_X[0], -72.5, -47.5), "zu den Antrieben A1 / A2"), ("Mitte_rechts", (TRUNK_X[1], 260.0, -72.5, -47.5), "zu den Antrieben B1 / B2"),
                                      ("hinten", (-105.0, TRUNK_X[0], 287.5, 312.5), "zu Antrieb C2 und CPAP-Geblaese")):
        L_ = max(x1 - x0, y1 - y0); A.add(f"Verdrahtungskanal_Kopfraum_{nm}", "Kopfraum", duct(x0, x1, y0, y1), bez=f"Verdrahtungskanal 25 x 40 im Kopfraum, L = {L_:.0f}: {txt}; mit 2 Schrauben M4 x 10 von oben durch die Kopfplatte (bei der Montage abbohren)", dim=f"L = {L_:.0f}", **VK)
    # Eckkanal vorn rechts (innen): Fuellfeld (Spuleneinheit, Not-Halt, Tuerkontakte) und Display -> Kopfraum
    a, b = K._cu(K.CORN[0], K.CORN[1]); ta, tb_ = K._cu(K.CORN[0] - 10, K.CORN[0]); z0, d = K.CORN[2], K.CORN[3]; us = K.vx(K.CORN_SCR[0])
    f = ucover(a, b, z0, K.Z_CE, d, tabs=((ta, tb_, 1000, 1045), (ta, tb_, 1110, 1335)), closed="b")
    f = cut(f, cyl((K.vx(432.0), 1200.0, -d - 1), (K.vx(432.0), 1200.0, -d + 3), 2.6), *[cyl((us, z, -3), (us, z, 1), 2.25) for z in K.CORN_SCR[1]])
    A.add("Eckkanal_vorn_rechts", "Kabelweg oben", f, col=C_AL, bez="Eckkanal 36 x 30 vorn rechts in der Kammer: Leitungen aus dem Fuellfeld (Spuleneinheit, Not-Halt, Tuerkontakte) und vom Display in den Kopfraum; unten geschlossen", mat=AL, dim=f"L = {K.Z_CE - z0:.0f}; 3 x D 4,5, D 5,2 (Fuehler)", **kv)
    for i, z in enumerate(K.CORN_SCR[1]): A.screw(f"Schraube_Eckkanal_{i}", "M4", 8, K.wl("V", us, z, -T), -V["n"], "iso7380_1"); nut(f"Einnietmutter_Eckkanal_{i}", 4, "V", us, z, 0.0, V["n"])
    # ================================================================ Kopfversorgung (Nabelschnur) und CPAP-Schlauch
    ux, uy, ur = K.UMB; zt = K.Z_CE + K.T_I
    fl = cut(cyl((ux, uy, zt), (ux, uy, zt + 3.0), 48.0), cyl((ux, uy, zt - 1), (ux, uy, zt + 4), 21.0), *[cyl((ux + ur * math.cos(q), uy + ur * math.sin(q), zt - 1), (ux + ur * math.cos(q), uy + ur * math.sin(q), zt + 4), 2.25) for q in [math.radians(45 + 90 * i) for i in range(4)]])
    A.add("Deckenflansch_Kopfversorgung", "Kopfversorgung", fl, col=C_AL, bez="Deckenflansch D 96 / D 42 x 3, klemmt die Silikonmanschette der Kopfversorgung auf das Deckenblech", mat="EN AW-5754, 3 mm", dim="4 x D 4,5 auf Lochkreis 80")
    A.add("Manschette_Kopfversorgung", "Kopfversorgung", cut(fuse(cyl((ux, uy, zt - 2.0), (ux, uy, zt - 0.01), 29.5), cyl((ux, uy, K.Z_CE - 40.0), (ux, uy, zt - 2.0), 21.5)), cyl((ux, uy, K.Z_CE - 41.0), (ux, uy, zt + 1), 18.2)),
          col="#B5462F", bez="Silikonmanschette D 59 / D 43 x 42, dichtet die Kopfversorgung in der Decke (bis 200 Grad C)", norm="Silikon-Formteil / Zuschnitt aus Silikonschlauch 36 x 3,5", src="Massbild modelliert")
    for i in range(4):
        q = math.radians(45 + 90 * i); p = np.array([ux + ur * math.cos(q), uy + ur * math.sin(q), 0.0])
        A.screw(f"Schraube_Deckenflansch_{i}", "M4", 8, p + EZ * (zt + 3.0), EZ, "iso7380_1"); A.at(f"Einnietmutter_Deckenflansch_{i}", "Einnietmuttern", rivnut(4), p + EZ * K.Z_CE, -EZ, (1, 0, 0), col="steel", key=("rn", 4), bez="Einnietmutter M4, Senkkopf, Stahl verzinkt (Blech 0,5 ... 3)", norm="Einnietmutter M4 Senkkopf, geschlossen", src="Massbild modelliert")
    A.add("Kopfversorgung_Schlauch", "Kopfversorgung", tube([(0, 42.5, 397.0), (0, 58.0, 480.0), (0, 96.0, 900.0), (0, 110.0, 1200.0), (0, 110.0, zt + 8.0)], 18.0), col=C_HOSE,
          bez="Kopfversorgung (Nabelschnur): Silikon-Glasgewebeschlauch D 36, L ca. 1,5 m, darin CPAP-Schlauch 15 x 2,5 (Silikon), INDX-Link-Kabel und Fuehlerleitungen; in der Grundstellung gestreckt dargestellt", norm="Glasgewebeschlauch silikonbeschichtet NW 36 (bis 200 Grad C)", src="Verlauf in Grundstellung modelliert")
    A.add("CPAP_Schlauch_Kopfraum", "Kopfversorgung", tube([(-99.9, 274.0, 1386.0), (-80.0, 274.0, 1386.0), (-52.0, 225.0, 1386.0), (-26.0, 132.0, 1386.0)], 10.0), col="#B5462F", bez="Silikonschlauch 15 x 2,5 vom CPAP-Geblaese zur Deckendurchfuehrung (laeuft in der Kopfversorgung weiter zum Kopf)", norm="Silikonschlauch 15 x 2,5, 60 Shore", src="Verlauf modelliert")
    # ================================================================ Fuehler, Bedienelemente, Beleuchtung
    PT = dict(col=C_SENS, key="pt", norm="PT1000 Kl. B, Einschraubfuehler M5, Huelse 1.4571 D 4 x 30, Silikonleitung 2 m", src="Massbild modelliert")
    A.at("Fuehler_Kammer_oben", "Fuehler", probe(), (112.0, 445.0 - K.HOOD[3], 1295.0), (0, -1, 0), (1, 0, 0), bez="Temperaturfuehler Kammer oben (an der Haube hinten, z 1295): Regelgroesse der Kammerheizung", **PT)
    A.at("Fuehler_Kammer_unten", "Fuehler", probe(), (115.0, 445.0 - K.SHAFT[2], 100.0), (0, -1, 0), (1, 0, 0), bez="Temperaturfuehler Kammer unten (am Kabelschacht, z 100): Schichtung / Bettnaehe", **PT)
    A.at("Fuehler_Kammer_vorn", "Fuehler", probe(), (432.0, K.FR[1] + K.CORN[3], 1200.0), (0, 1, 0), (1, 0, 0), bez="Temperaturfuehler Kammer vorn (am Eckkanal, z 1200): Vergleichswert an der Tuerseite", **PT)
    A.add("Fuehler_Kopfraum", "Fuehler", box(106, 118, 90, 110, ZD[1], ZD[1] + 6.0), col=C_SENS, bez="Temperaturfuehler Kopfraum (NTC 100k, auf dem Stammkanal): ueberwacht die Luft um Antriebe und Geblaese", norm="NTC 100k B3950 im Ringkabelschuh / Gehaeuse 20 x 12 x 6", src="Huellkoerper")
    c0 = F.to_local("C", (87.2, 360.0, 1384.0)); c1 = F.to_local("C", (90.2, 372.0, 1392.0)); lo = np.minimum(c0, c1); hi = np.maximum(c0, c1)
    for n in "CAB":
        R_, t_ = F.tower_frame(n); A.add(f"Fuehler_Motor_{n}1", "Fuehler", box(lo[0], hi[0], lo[1], hi[1], lo[2], hi[2]), R=R_, t=t_, col=C_SENS, key="ntcm", bez=f"Temperaturfuehler Antriebsmotor {n}1 (NTC 100k, mit Waermeleitkleber am Motorgehaeuse)", norm="NTC 100k B3950, Flachgehaeuse 12 x 8 x 3", src="Huellkoerper")
    ex, ez_ = K.ESTOP; yo = K.Y_FF - K.T_O
    A.add("Not_Halt", "Bedienelemente", fuse(cyl((ex, yo, ez_), (ex, yo - 3.0, ez_), 15.0), cyl((ex, yo - 3.0, ez_), (ex, yo - 30.0, ez_), 20.0), cyl((ex, yo + 0.01, ez_), (ex, yo + 21.0, ez_), 11.0), box(ex - 15, ex + 15, yo + 3.0, yo + 21.0, ez_ - 15, ez_ + 15)), col="#C62828",
          bez="Not-Halt-Taster, Pilzkopf D 40, 2 Oeffner (zwangsoeffnend), Einbau D 22,3, Einbautiefe 21: trennt ueber das Schuetz Q1 alle Heizkreise und die 48 V der Antriebe", norm="EAO Serie 84 (flache Bauform; Einbautiefe am Datenblatt pruefen)", src="Massbild modelliert (ANGENOMMEN)")
    for nm, zc in (("Tuer", 80.0), ("Klappe", 650.0)):
        A.add(f"Tuerkontakt_{nm}", "Bedienelemente", box(507.0, 516.0, -462.0, -436.0, zc - 6.5, zc + 6.5).cut(cyl((506.0, -443.5, zc), (517.0, -443.5, zc), 2.75)), col="#3A3A3A", bez=f"Magnetschalter (Reed, Oeffner / Schliesser) {nm}: meldet offene {nm} an die Steuerung (Heizung und Fahrt sperren)", norm="Reedschalter im Gehaeuse 26 x 13 x 9, Leitung 2 m", src="Huellkoerper")
        A.add(f"Tuerkontakt_{nm}_Magnet", "Bedienelemente", box(508.0, 516.0, K.Y_PI + 0.01, K.Y_PI + 3.0, zc - 6.5, zc + 6.5), col="steel", bez="Betaetigungsmagnet 13 x 8 x 3, auf die Scheibeninnenseite geklebt", norm="Zubehoer zum Magnetschalter", src="Huellkoerper")
        A.slot_joint(f"Schraube_Tuerkontakt_{nm}", "M5", 16, (507.0, -443.5, zc), (1, 0, 0), EZ, 9.0, typ="iso7380_1")
    for nm, bb in (("vorn", (-300.0, 300.0, -398.0, -381.0)), ("hinten", (-260.0, -100.0, 420.0, 437.0))):
        A.add(f"LED_Leiste_{nm}", "Beleuchtung", box(bb[0], bb[1], bb[2], bb[3], K.Z_CE - 8.0, K.Z_CE - 0.01), col="#E8E3C8", bez=f"LED-Leiste 24 V im Aluprofil 17 x 8, L = {bb[1] - bb[0]:.0f}, neutralweiss, Ausfuehrung fuer 85 Grad C Umgebung; unter der Decke, mit 2 Blindnieten 3,2 (bei der Montage bohren)", norm="LED-Streifen 24 V, 9,6 W/m, Betriebstemperatur bis 85 Grad C (Typ festlegen) im Profil 17 x 8", src="Huellkoerper")
    # ================================================================ Kamera K2: Flachbandkabel aussen in einer flachen Abdeckung zur Schrankseite
    kk, uc2, zc2, pit = K.CAM["K2"]; m0, m1 = K.member("R"); Wr = K.WALL["R"]
    A.add("Kabelabdeckung_K2_Seite", "Kamera K2", box(uc2 + 45.0, m1 - 16.0, zc2 - 12.0, zc2 + 12.0, W_O, W_O + 6.0).cut(box(uc2 + 44.0, m1 - 15.0, zc2 - 11.0, zc2 + 11.0, W_O - 1, W_O + 5.0)), R=Wr["R"], t=Wr["o"], col="#AEB7C2",
          bez="Kabelabdeckung 24 x 6 (U-Profil Alu 1, pulverbeschichtet wie das Aussenblech): Flachbandkabel der Kamera K2 aussen an der rechten Wand nach hinten; mit Montageklebeband", mat="EN AW-6060, U 24 x 6 x 1", dim=f"L = {m1 - 16.0 - uc2 - 45.0:.0f}")
    A.add("Kabelabdeckung_K2_hinten", "Kamera K2", box(-40.0, K.HU - 200.0, zc2 - 12.0, zc2 + 12.0, W_O, W_O + 6.0).cut(box(-41.0, K.HU - 199.0, zc2 - 11.0, zc2 + 11.0, W_O - 1, W_O + 5.0)), col="#AEB7C2",
          bez="Kabelabdeckung 24 x 6 auf der Rueckwand von der Ecke zur Seitenwand des Schaltschranks (Kabel durch einen Schlitz 20 x 3 mit Kantenschutz in den Schrank)", mat="EN AW-6060, U 24 x 6 x 1", dim=f"L = {K.HU - 160.0:.0f}", **kh)
    return A
if __name__ == "__main__":
    A = build(); P = A.parts; print(len(P), "Teile")
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0][:110]} | {k[1][:50]}")
    if "--step" in sys.argv:
        nm = "D5X-TC_v12_BG5_Kabel_Fuehler_Bedienung"; fn = os.path.join(OUT, nm + ".step"); print("STEP", round(F.to_step(P, fn, nm) / 1e6, 2), "MB")
