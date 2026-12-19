"""D5X-TC v11 - Baugruppe 4c: E-Box, Abluftfilter, Kammerheizer, CPAP, Teilewanne.   D5X_VAR=v11 python3 -m v11.elec11 [--step]
Gehaeuse, Halter und Durchfuehrungen sind konstruiert; elektrische Geraete, Filterelemente, Heizer und Geblaese sind Huellkoerper (Platzreservierung, Typ offen)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
import cadquery as cq
from . import norm11 as N, frame11 as F, chamber11 as K
from .norm11 import loc, frame, box, cyl, prism, cut, fuse
from .frame11 import Asm, EZ, hole, COL, OUT
from v7 import machine7 as P7

W0 = K.T_I + K.WD + K.T_O + 4.0                               # Rueckwand der Anbaugehaeuse: 4 vor dem Aussenblech (Distanzscheiben, frei von den Linsenkoepfen)
EB = (314.0, 714.0, 150.0, 1110.0, 150.0)                      # E-Box an der rechten Wand: u0, u1, z0, z1, Tiefe
FI = (K.U_DUCT - 150.0, K.U_DUCT + 150.0, 1000.0, 1300.0, 140.0)   # Filtergehaeuse an der linken Wand
T_S = 1.5
COL.update(ebox="#7C8794", cover="#59626E", el="#7FBF8C", psu="#B8BCC2", filt="#E9E4D4", coal="#3A3A3A", heat="#C0504D", tray="#C9CDD2")
_c = {}
def shell(u0, u1, z0, z1, d, mounts, duct=None):
    """Gehaeuse Stahlblech 1,5 (Wand lokal): offen nach aussen, Rahmen 14 fuer den Deckel (8 x Kernloch M4), Rueckwand mit Bohrungen D 9."""
    w1 = W0 + d
    f = box(u0, u1, z0, z1, W0, w1).cut(box(u0 + T_S, u1 - T_S, z0 + T_S, z1 - T_S, W0 + T_S, w1 + 1)).fuse(box(u0, u1, z0, z1, w1 - T_S, w1).cut(box(u0 + 14, u1 - 14, z0 + 14, z1 - 14, w1 - 3, w1 + 1))).clean()
    for (u, z) in mounts: f = f.cut(cyl((u, z, W0 - 1), (u, z, W0 + 3), 4.5))
    for (u, z) in cover_holes(u0, u1, z0, z1): f = f.cut(cyl((u, z, w1 - 3), (u, z, w1 + 1), 1.65))
    if duct: f = f.cut(cyl((duct[0], duct[1], W0 - 1), (duct[0], duct[1], W0 + 3), K.D_DUCT / 2))
    return f
def cover_holes(u0, u1, z0, z1): return [(u, z) for u in (u0 + 7, (u0 + u1) / 2, u1 - 7) for z in (z0 + 7, z1 - 7)] + [(u, (z0 + z1) / 2) for u in (u0 + 7, u1 - 7)]
def cover(u0, u1, z0, z1, d, fan=None):
    w1 = W0 + d; f = box(u0 - 2, u1 + 2, z0 - 2, z1 + 2, w1, w1 + T_S)
    for (u, z) in cover_holes(u0, u1, z0, z1): f = f.cut(cyl((u, z, w1 - 1), (u, z, w1 + 3), 2.25))
    if fan:
        f = f.cut(cyl((fan[0], fan[1], w1 - 1), (fan[0], fan[1], w1 + 3), 58.0))
        for du in (-52.5, 52.5):
            for dz in (-52.5, 52.5): f = f.cut(cyl((fan[0] + du, fan[1] + dz, w1 - 1), (fan[0] + du, fan[1] + dz, w1 + 3), 2.25))
    return f
EB_M = [(u, z) for u in K.EB_U for z in F.RINGS]; FI_M = [(u, F.RINGS[1]) for u in K.FI_U]
PL = (EB[0] + 15, EB[1] - 15, EB[2] + 20, EB[3] - 20); PL_W = W0 + T_S + 5.5                 # Montageplatte 2 auf 6 Buchsen 5,5
def pl_holes(): return [(u, z) for u in (PL[0] + 12, PL[1] - 12) for z in (PL[2] + 12, (PL[2] + PL[3]) / 2, PL[3] - 12)]
def montageplatte():
    f = box(PL[0], PL[1], PL[2], PL[3], PL_W, PL_W + 2.0)
    for (u, z) in pl_holes(): f = f.cut(cyl((u, z, PL_W - 1), (u, z, PL_W + 3), 2.75))
    return f
def buchse(): return cyl((0, 0, 0), (0, 0, 5.5), 5.0).cut(cyl((0, 0, -1), (0, 0, 7), 2.1))
def distanz(): return cyl((0, 0, 0), (0, 0, 4.0), 10.0).cut(cyl((0, 0, -1), (0, 0, 5), 4.5))
def stutzen():
    """Abluftstutzen D 80 x 1,5 mit Flansch D 110 auf der Innenseite des Innenblechs (Wand lokal, Achse w), reicht 3 in das Filtergehaeuse."""
    return fuse(cyl((0, 0, -2.0), (0, 0, W0 + T_S + 3.0), 40.0), cyl((0, 0, -2.0), (0, 0, 0.0), 55.0)).cut(cyl((0, 0, -3), (0, 0, W0 + 10), 38.5))
TRAY = (254.0, 50.0, 50.0); TRAY_Y1 = -P7.BED_ENV[1] / 2 - 22.0
def teilewanne():
    tw, td, th = TRAY; y1 = TRAY_Y1; f = box(-tw / 2 - 1.5, tw / 2 + 1.5, y1 - td - 3, y1, K.Z_FL, K.Z_FL + th + 1.5)
    return f.cut(box(-tw / 2, tw / 2, y1 - td - 1.5, y1 - 1.5, K.Z_FL + 1.5, K.Z_FL + th + 5))
U_HEAT = 594.0
def build():
    A = Asm(); R_, L_ = K.WALL["R"], K.WALL["L"]; kr = dict(R=R_["R"], t=R_["o"]); kl = dict(R=L_["R"], t=L_["o"]); HK = "Huellkoerper (Platzreservierung)"
    def wb(k, name, grp, u0, u1, z0, z1, w0, w1, col, bez, norm="", src=HK, **kw): A.add(name, grp, box(u0, u1, z0, z1, w0, w1), col=col, bez=bez, norm=norm, src=src, **(kr if k == "R" else kl), **kw)
    # ---- E-Box (rechts aussen)
    u0, u1, z0, z1, d = EB; w1 = W0 + d
    A.add("EBox_Gehaeuse", "E-Box", shell(u0, u1, z0, z1, d, EB_M), col="ebox", bez="E-Box Gehaeuse 400 x 960 x 150, Stahlblech 1,5 geschweisst, pulverbeschichtet", mat="DC01, 1,5 mm", dim="4 x D 9 (Rueckwand), 8 x M4 (Rahmen), 6 Einpressbuchsen M5", **kr)
    A.add("EBox_Deckel", "E-Box", cover(u0, u1, z0, z1, d), col="cover", bez="E-Box Deckel 404 x 964, Stahlblech 1,5", mat="DC01, 1,5 mm", dim="8 x D 4,5; Dichtung 10 x 2 umlaufend", **kr)
    A.add("EBox_Montageplatte", "E-Box", montageplatte(), col="psu", bez="Montageplatte 370 x 920 x 2, verzinkt", mat="DX51D+Z, 2 mm", dim="6 x D 5,5", **kr)
    for i, (u, z) in enumerate(pl_holes()):
        A.at(f"EBox_Buchse_{i}", "E-Box", buchse(), K.wl("R", u, z, W0 + T_S), R_["n"], EZ, col="steel", key="bu", bez="Einpressbuchse M5 x 5,5", norm="Katalogteil M5, Laenge 5,5", mat="Stahl verzinkt", src="Massbild modelliert")
        A.screw(f"Schraube_Montageplatte_{i}", "M5", 6, K.wl("R", u, z, PL_W + 2.0), R_["n"], "iso7380_1")
    for i, (u, z) in enumerate(EB_M):
        A.at(f"EBox_Distanz_{i}", "E-Box", distanz(), K.wl("R", u, z, W0 - 4.0), R_["n"], EZ, col="steel", key="di", bez="Distanzscheibe D 20 x 4, Bohrung 9", mat="EN AW-6082", dim="D 20 x 4")
        A.slot_joint(f"Schraube_EBox_{i}", "M8", 16, K.wl("R", u, z, K.T_I + K.WD), R_["n"], R_["t"], K.T_O + 4.0 + T_S, typ="iso7380_1")
    for i, (u, z) in enumerate(cover_holes(u0, u1, z0, z1)): A.screw(f"Schraube_EBox_Deckel_{i}", "M4", 8, K.wl("R", u, z, w1 + T_S), R_["n"], "iso7380_1")
    pw = PL_W + 2.0
    for j, z in enumerate((1000.0, 860.0)): wb("R", f"EBox_Hutschiene_{j + 1}", "E-Box", PL[0] + 15, PL[1] - 15, z - 17.5, z + 17.5, pw, pw + 7.5, "steel", "Hutschiene TS 35 x 7,5, L = 340", norm="EN 60715 TH 35-7,5", src="Normmass modelliert", key="ts")
    for nm, bz, a, b, c, e, dp in (("Schutzgeraete", "Schutzgeraete auf Hutschiene 1: FI/LS, 4 LS, 2 Schuetze", PL[0] + 25, PL[0] + 265, 955, 1045, 75), ("Sicherheitsrelais", "Sicherheitsrelais 2-kanalig, 22,5 breit, Tiefe 120", PL[0] + 280, PL[0] + 302.5, 950, 1050, 120),
                               ("Klemmen", "Hutschiene 2: Reihenklemmen, Sicherungsverteiler, Koppelrelais, DC/DC 5 V", PL[0] + 25, PL[1] - 25, 825, 895, 60)):
        wb("R", f"EBox_{nm}", "E-Box", a, b, c, e, pw + 7.5, pw + 7.5 + dp, "el", bz)
    for nm, bz, a, b, c, e, dp in (("Netzteil_24V", "Netzteil 24 V / 750 W, Kontaktkuehlung (Platz 115 x 240 x 41)", PL[0] + 28, PL[0] + 143, 480, 720, 41), ("Netzteil_48V", "Netzteil 48 V / 350 W (Platz 62 x 220 x 31)", PL[0] + 160, PL[0] + 222, 500, 720, 31),
                               ("SSR", "3 Halbleiterrelais auf Kuehlkoerper (Bett, 2 Kammerheizer)", PL[0] + 240, PL[1] - 28, 520, 620, 80), ("Hauptplatine", "Hauptplatine mit 10 Treiberplaetzen (Platz 160 x 100 x 30) auf Abstandsbolzen", PL[0] + 28, PL[0] + 188, 250, 350, 35)):
        wb("R", f"EBox_{nm}", "E-Box", a, b, c, e, pw, pw + dp, "#9FB3C8" if "Netzteil" in nm else "el", bz)
    # ---- Abluftfilter (links aussen)
    u0, u1, z0, z1, d = FI; w1 = W0 + d; fan = (K.U_DUCT, 1150.0)
    A.add("Filter_Gehaeuse", "Abluft", shell(u0, u1, z0, z1, d, FI_M, (K.U_DUCT, K.Z_DUCT)), col="ebox", bez="Filtergehaeuse 300 x 300 x 140, Stahlblech 1,5", mat="DC01, 1,5 mm, pulverbeschichtet", dim="2 x D 9, D 82 (Stutzen), 8 x M4", **kl)
    A.add("Filter_Deckel", "Abluft", cover(u0, u1, z0, z1, d, fan), col="cover", bez="Filterdeckel 304 x 304 mit Luefteroeffnung D 116", mat="DC01, 1,5 mm", dim="8 x D 4,5; 4 x D 4,5 auf 105 x 105", **kl)
    A.at("Abluftstutzen", "Abluft", stutzen(), K.wl("L", K.U_DUCT, K.Z_DUCT, 0), L_["n"], EZ, col="steel", bez="Abluftstutzen D 80 x 1,5 mit Flansch D 110, L 55", mat="1.4301", dim="Flansch innen am Innenblech, 4 Blindniete 4 x 8")
    wb("L", "Filter_HEPA", "Abluft", u0 + 8, u1 - 8, z0 + 8, z1 - 8, W0 + 24, W0 + 64, "filt", "Filterkassette HEPA H13, 284 x 284 x 40 (einsetzbar)")
    wb("L", "Filter_Aktivkohle", "Abluft", u0 + 8, u1 - 8, z0 + 8, z1 - 8, W0 + 66, W0 + 106, "coal", "Filterkassette Aktivkohle, 284 x 284 x 40 (einsetzbar)")
    wb("L", "Abluft_Luefter", "Abluft", fan[0] - 60, fan[0] + 60, fan[1] - 60, fan[1] + 60, w1 - T_S - 26.5, w1 - T_S - 1.0, "motor", "Axialluefter 120 x 120 x 25, 24 V, am Deckel")
    for i, (u, z) in enumerate(FI_M):
        A.at(f"Filter_Distanz_{i}", "Abluft", distanz(), K.wl("L", u, z, W0 - 4.0), L_["n"], EZ, col="steel", key="di", bez="Distanzscheibe D 20 x 4, Bohrung 9", mat="EN AW-6082", dim="D 20 x 4")
        A.slot_joint(f"Schraube_Filter_{i}", "M8", 16, K.wl("L", u, z, K.T_I + K.WD), L_["n"], L_["t"], K.T_O + 4.0 + T_S, typ="iso7380_1")
    for i, (u, z) in enumerate(cover_holes(u0, u1, z0, z1)): A.screw(f"Schraube_Filter_Deckel_{i}", "M4", 8, K.wl("L", u, z, w1 + T_S), L_["n"], "iso7380_1")
    # ---- Kammerheizer, CPAP, Rechner, Teilewanne
    for k, u, sd in (("R", U_HEAT, "rechts"), ("L", L_["L"] - U_HEAT, "links")):
        wb(k, f"Kammerheizer_{sd}", "Heizung", u - 65, u + 65, -250.0, -110.0, -56.0, -6.0, "heat", "PTC-Umluftheizer 230 V / 400 W mit Luefter und Uebertemperaturschutz (Platz 130 x 140 x 50), an der Seitenwand unten", key="heat")
    A.add("CPAP_Geblaese", "Kopfraum", fuse(cyl((-150, 250, 1366), (-150, 250, 1406), 36.0), box(-150, -100, 262, 286, 1374, 1398)), col="motor", bez="Radialgeblaese 24 V (CPAP, Bauart 7040) fuer die Bauteilkuehlung, im Kopfraum ueber der Decke", src=HK)
    A.add("Rechner", "Kopfraum", box(108, 193, 222, 278, 1366, 1392), col="el", bez="Einplatinenrechner 85 x 56 mit Kuehler (Klipper-Host), im Kopfraum", src=HK)
    A.add("Teilewanne", "Kammer", teilewanne(), col="tray", bez="Teilewanne 254 x 50 x 50 innen, Edelstahl 1,5, steht lose auf dem Kammerboden vor dem Bett", mat="1.4301, 1,5 mm", dim="257 x 53 x 51,5 aussen")
    return A
if __name__ == "__main__":
    A = build(); P = A.parts; print(len(P), "Teile")
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v11_BG4c_EBox_Filter_Heizung.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v11_BG4c_EBox_Filter_Heizung") / 1e6, 2), "MB")
