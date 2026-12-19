"""D5X-TC v12 - Zeichnungssatz Baugruppe 4a (Bett mit Kippantrieb).   D5X_VAR=v12 python3 -m v12.sheets_bg4a"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, bed12 as B, norm12 as N, dwg12 as D
from .dwg12 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

EZ = np.array([0, 0, 1.0]); TOT = 4; NR = "D5X-12-BG4a"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 4a: Rundbett mit 3-PRS-Kippantrieb", date="2026-12-01", **k)
def blatt1(P, PF, PT):
    s = Sheet("Rundbett mit Kippantrieb – Übersicht und Funktion", NR + "-01", "1 : 5 / 1 : 2,2", 1, TOT, "Platte Ø 440, Druckfläche Ø 420, 120 °C; kippt ±30°, Hub −120 … +150; Spindeln vor den Türmen")
    G = [dict(p, col="#D8DBDF") for p in PF if (p["grp"] in ("Rahmen", "Platten") and "Schraube" not in p["name"] and "Kopf" not in p["name"] and "1080" not in p["name"]) or p["name"] in ("Turm_C", "Schienentraeger_C", "Schiene_C1", "Schiene_C2")]
    V = view(s, 112, 198, 0.2, "right", (0, 20, -150), (-440, 470), (-310, 250), P + G, flt=lambda p: p["shape"].BoundingBox().xmin > -150 or p["grp"] != "Rahmen", clip=1e9, label="Bett eben, Ansicht von rechts (Tür links), 1 : 5")
    for z, t in ((0, "Druckebene 0"), (-20, "Gelenkmitten −20"), (-110, "Drehgelenke −110"), (-290, "OK Bodenplatte −290"), (-445, "Boden −445")): V.zlevel(z, -320, 300, t, fs=3.4, side="left")
    V.dim((0, -20), (270, -20), 26, "h", text="R 270 (Kreuzgelenk)"); V.dim((-B.R_PLATE, 0), (B.R_PLATE, 0), 10, "h", text="Ø 440")
    V = view(s, 112, 82, 0.2, "right", (0, 20, -150), (-440, 470), (-310, 250), PT + G, flt=lambda p: p["shape"].BoundingBox().xmin > -150 or p["grp"] != "Rahmen", label="Bett 30° nach hinten gekippt (Schlitten C −120, A / B +70), Plattenrand ±110")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; zh = float(B.build("ref").info["zh"][2]) if False else -109.6; c0 = F.tw("C", (0, 0, 0)); q = lambda x, y, z: ex * x + ey * y + c0 + EZ * z
    U = lambda yl: float(np.dot(q(0, yl, 0), -ey))                      # Zeichnungs-u (Welt, entlang -ey) zu einem Turm-y
    fl = lambda p: ("_C" in p["name"] and "Kopf" not in p["name"]) or p["name"] in ("Bodenplatte", "Bettstern", "Bettplatte", "Heizmatte_Zone_1", "Heizmatte_Zone_2", "Bettdaemmung", "Federstahlblech_PEI")
    V = view(s, 318, 165, 0.45, PM(-ey, EZ), q(0, 90, -150), (-190, 130), (-272, 215), P + PF, flt=fl, label="Antrieb am Turm C von der Seite, 1 : 2,2")
    for z, t in ((zh, "Drehgelenk −110"), (-20, "Kreuzgelenk −20"), (-290, "OK Bodenplatte −290"), (53, "Spindelende +53")): V.zlevel(z, U(280), U(150), t, fs=3.4, side="left")
    V.dim((U(B.Y_HNG), zh), (U(B.Y_HNG), -20), -24, "v", text="90 Strebe"); V.dim((U(B.Y_HNG), -215), (U(20), -215), -6, "h", text="118 (Schiene → Gelenk)"); V.dim((U(B.Y_SCR), -235), (U(20), -235), -6, "h", text="58 (Schiene → Spindel)")
    V.leader((U(B.Y_SCR) + 14, zh + B.ZN - 4), 44, -30, "SFU1204: Mutter von unten im Arm,\nFlansch unten (4 x M4), Sitz 18 unter\ndem Drehgelenk", fs=3.6); V.leader((U(B.Y_SCR), -278), 50, -4, "Festlager FK10 auf der Bodenplatte", fs=3.6)
    V.leader((U(B.Y_SCR), -335), 50, -12, "Laterne + Kupplung +\nNEMA 17 mit Bremse", fs=3.6); V.leader((U(B.Y_HNG) + 4, -62), -40, -52, "Strebe 90 mit Drehlager (2 x 688),\noben Kreuzgelenk (4 x 686) – Blatt 3", fs=3.6)
    V.leader((U(28), zh + B.WM), 40, 10, "2 x MGN15H auf den\nSchienen der Delta-Wagen", fs=3.6); V.leader((U(B.Y_SCR), 50), 50, 8, "Gewinde 316 – Ende 53 über der\nDruckebene, außerhalb der Platte", fs=3.6)
    s.note(22, 283, ["Funktion: Jede Spindel hebt oder senkt einen Schlitten (Hub −120 … +150 um z −110). Die 90 langen Streben tragen den Bettstern über drei Kreuzgelenke auf R 270.",
                     "Das Drehgelenk am Schlitten (R 262) lässt die Strebe nur radial pendeln (−31° … +17°). Das Kreuzgelenk dreht um die tangentiale Achse −22° … +61° und quer ±29°, die Strebe dreht in sich.",
                     "Drei Hübe → Neigung bis 30° in jede Richtung und Höhe der Bettmitte; die Mitte wandert dabei bis 28 mm. Bremsen halten das Bett stromlos. Bauhöhe der Maschine unverändert."], fs=3.7, lh=3.2)
    return s
def blatt2(P, PF, PT):
    s = Sheet("Rundbett – Fertigungsteile und Aufbau", NR + "-02", "1 : 2 / 1 : 4 / 2 : 1", 2, TOT, "Schlitten EN AW-7075, Stern und Platte EN AW-5083, Laterne EN AW-6082; Kreuzgelenk: Blatt 3")
    Vf, Vt, Vr = part3(s, B.schlitten(), 58, 218, 0.5, "Bettschlitten v12 / 30° (3 Stück, alle gleich), 1 : 2", "#8FB0E0", (-44, 44, 36, 147, -18, 87), gap=12)
    Vf.leader((12.5, B.WM - 12.5), -22, -34, "8 x Ø 3,4, Senkung Ø 6,5 x 3,5", fs=3.5); Vr.leader((B.Y_HNG, 0), 4, 26, "Gabel 18 breit, Ø 8 H7", fs=3.5); Vr.leader((B.Y_SCR, B.ZN), 10, -16, "Mutternsitz Ø 22,4;\n4 x M4 x 10 auf Lochkreis 32", fs=3.5)
    Vt.dim((-44, 36), (-44, B.Y_SCR), -12, "v", text="42"); Vt.dim((-44, 36), (-44, B.Y_HNG), -20, "v", text="102"); Vf.leader((30, 5), 16, -14, "2 x M5 (Kabelschelle)", fs=3.5)
    st = B.stern(); V = view(s, 300, 214, 0.25, "top", (0, 0, 0), 300, 270, single(st, "#8FB0E0", fine=False), label="Bettstern (1 Stück), Draufsicht im Bett-System (Turm C rechts), 1 : 4")
    V.cross((0, 0), 14); V.dim((0, 0), (270, 0), 70, "h", text="270 (Gelenkmitte, im Gabelbock)"); V.dim((0, 0), (B.R_ARM, 0), 62, "h", text="236 (Armende)"); V.dim((0, 0), (B.R_SUP, 0), -14, "h", text="150 (Langloch 5,5 x 9)")
    V.leader((0, 32), -40, 34, "Nabe Ø 150, Durchgang Ø 64 (Kabel),\n3 x M4 auf Ø 104", fs=3.5); V.leader((108, 0), 20, -38, "Erleichterung Ø 34 / Ø 24", fs=3.5)
    V2 = view(s, 300, 140, 0.25, "front", (0, 0, -30), 300, 34, single(st, "#8FB0E0", fine=False)); V2.dim((B.R_ARM, -42.8), (B.R_ARM, -32.8), 6, "v", text="10"); V2.dim((-75, -42.8), (-75, -32.8), -8, "v", text="10")
    V2.leader((B.R_ARM - 13, -38), -70, 16, "je Arm 4 x Ø 5,5 für den Gabelbock (M5 von unten)", fs=3.5)
    pl = B.platte(); V = view(s, 66, 60, 0.2, "top", (0, 0, 0), 226, 226, single(pl, "#C9CDD2", fine=False), label="Bettplatte Ø 440 x 8 von oben, 1 : 5")
    V.leader((B.R_SUP, 0), 26, -30, "3 x Senkung M5 (R 150)", fs=3.5); V.leader((120 * math.cos(math.radians(15)), 120 * math.sin(math.radians(15))), 34, -6, "60 Magnettaschen Ø 10,1 x 3,1\nauf R 60 / 120 / 170 / 205", fs=3.5)
    s.note(128, 150, ["Aufbau von oben (Maße ab Druckebene), ausgelegt für 120 °C Dauerbetrieb:", "  0 … −0,8   Federstahlblech PEI Ø 440, Grifflasche vorn rechts", "  −0,8 … −8,8   Gussplatte EN AW-5083 Ø 440 x 8, oben 60 SmCo-Magnete Ø 10 x 3",
                      "       eingeklebt (keine Magnetfolie – die verliert ab ~100 °C ihre Kraft)", "  −8,8 … −10,3   Silikon-Heizmatte Ø 400, 230 V, 2 Zonen mit je eigenem NTC:",
                      "       Zone 1 innen Ø 216 / 400 W, Zone 2 Ring Ø 224 … 400 / 800 W", "  −10,3 … −16,3   Dämmung Silikonschaum Ø 400", "  −8,8 … −32,8   3 Distanzhülsen 1.4301 Ø 10 x 24 auf R 150", "  −32,8 … −42,8   Bettstern 10",
                      "Platte: 3 x Senkschraube M5 x 50 von oben (Kopf bündig unter dem Blech), unten", "Scheibe + Mutter im radialen Langloch des Sterns → die Platte dehnt sich bei", "120 °C um 0,35 mm, ohne sich zu verspannen.",
                      "Temperatur: je Zone NTC in der Matte (Regelung) und Bimetall-Wächter 150 °C in", "Reihe zur Heizung (wirkt ohne Software); PT1000 Ø 3 x 30 im Plattenrand (Kontrolle).",
                      "Kleine Teile: nur Zone 1 heizen (Ø 216). Dann wölbt sich die Platte leicht –", "für maßhaltige Teile beide Zonen nutzen."], "Bettaufbau", fs=3.4, lh=3.5)
    Vf, Vt, Vr = part3(s, B.laterne(), 322, 100, 0.6, "Motorlaterne (3 Stück), 1 : 1,67", "#8FB0E0", (-28, 28, -28, 28, -40, 0), gap=8)
    Vt.leader((21, 21), 10, 10, "4 x Ø 4,5 (42 x 42)", fs=3.5); Vt.leader((15.5, -15.5), 12, -10, "4 x Ø 3,5 (31 x 31), Ø 22,2", fs=3.5)
    return s
def blatt3(P, PF, PT):
    s = Sheet("Kreuzgelenk am Bettstern und Strebe", NR + "-03", "1 : 1 / 1 : 2,5", 3, TOT, "ersetzt das Winkelgelenk DIN 71802 (dort nur 15° quer): 4 x 686-2Z im Kreuz, 2 x 688-2Z als Drehlager der Strebe")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; c0 = F.tw("C", (0, 0, 0)); q = lambda x, y, z: ex * x + ey * y + c0 + EZ * z
    U = lambda yl: float(np.dot(q(0, yl, 0), -ey))
    fl = lambda p: ("_C" in p["name"] and "Kopf" not in p["name"] and "Motor" not in p["name"] and "Laterne" not in p["name"]) or p["name"] in ("Bettstern", "Bettplatte", "Heizmatte_Zone_2", "Bettdaemmung", "Federstahlblech_PEI")
    V = view(s, 80, 206, 1.0, PM(-ey, EZ), q(0, 128, -62), (-64, 60), (-66, 62), P, flt=fl, label="Turm C, Bett eben, Schnittlage von der Seite, 1 : 1")
    V.leader((U(130), -20), 30, 34, "Gelenkmitte R 270, z −20:\nKreuzstück mit 4 Zapfen Ø 6", fs=3.5); V.leader((U(168), -28), 8, -46, "Gabelbock auf dem\nArmende (4 x M5)", fs=3.5)
    V.leader((U(133) , -36), 40, 4, "Strebengabel, Zapfen Ø 8", fs=3.5); V.leader((U(134), -50), 40, -6, "Drehlager 2 x 688-2Z,\nSicherungsring DIN 472-16", fs=3.5)
    V.leader((U(B.Y_HNG), -109.6), 40, -8, "Drehgelenk am Schlitten:\nStift 8 m6, Auge Ø 8 H7", fs=3.5); V.dim((U(B.Y_HNG) - 16, -109.6), (U(B.Y_HNG) - 16, -20), -10, "v", text="89,6 (Strebe 90)")
    PU = B.build("bett30_vorn").parts
    view(s, 196, 212, 0.4, PM(-ey, EZ), q(0, 120, -160), (-110, 90), (-140, 130), PT, flt=fl, label="Bett 30° zum Turm C abgesenkt (Hub −120)")
    view(s, 284, 212, 0.4, PM(-ey, EZ), q(0, 120, 30), (-110, 90), (-150, 120), PU, flt=fl, label="Bett 30° am Turm C angehoben (Hub +150)")
    k = 0.8; Vf, Vt, Vr = part3(s, B.gabelbock(), 50, 98, k, "Gabelbock (3 Stück), 1 : 1,25", "#8FB0E0", (212, 279, -28, 28, -36.8, -11), gap=10)
    Vf.leader((270, -20), 14, 16, "Ø 13 H7, Nut 13,7 x 1,1", fs=3.4); Vt.leader((229, 18), -14, -32, "4 x M5 x 10 von unten", fs=3.4); Vt.dim((279, -21), (279, 21), 6, "v", text="42")
    Vf, Vt, Vr = part3(s, B.kreuz(), 186, 104, 1.0, "Kreuzstück (3 Stück), 1 : 1", "#BFC2C7", (-27, 27, -16.5, 16.5, -6, 6), gap=9)
    Vt.leader((24, 0), 14, 22, "4 Zapfen Ø 6 h6,\nBund Ø 8", fs=3.4)
    P2 = single(B.strebengabel(), "#BFC2C7", True); c2 = (0, 0, -18.25)
    Vf = view(s, 292, 96, 1.0, "front", c2, 12, 30, P2); Vr = view(s, 338, 96, 1.0, "right", c2, 20, 30, P2); s.text(276, 132, "Strebengabel (3 Stück), 1 : 1", 5.6, bold=True)
    Vf.dim((-9, 9), (-9, -45.5), -6, "v", text="54,5"); Vr.dim((-17.5, -24), (17.5, -24), -26, "h", text="35"); Vr.dim((-10.5, 9), (10.5, 9), 4, "h", text="21"); Vr.leader((0, -36), 22, -4, "Zapfen Ø 8 h6 x 19,\nM4 x 8 im Ende", fs=3.4)
    Vf.leader((0, 0), -20, -30, "Ø 13 H7,\nNut 13,7 x 1,1", fs=3.4)
    P1 = single(B.strebe(), "#8FB0E0", True); c = (0, 0, -61.5)
    Vs = view(s, 356, 210, 1.0, "front", c, 15, 41, P1); Vq = view(s, 390, 210, 1.0, "right", c, 15, 41, P1); s.text(338, 258, "Strebe (3 Stück), 1 : 1", 5.6, bold=True)
    Vs.dim((-12, -24.5), (-12, -90), -6, "v", text="65,5"); Vq.leader((0, -90), -8, -14, "Ø 8 H7", fs=3.4); Vs.leader((8, -34), 4, 22, "Ø 16 H7 x 20,\nNut 16,8 x 1,1", fs=3.4)
    s.note(150, 156, ["Zusammenbau wie ein Kardan-Kreuz: Kreuzstück mit einem Zapfen weit durch die Wangenbohrung Ø 13 stecken, einschwenken, mittig setzen; dann die Lager 686-2Z von außen",
                      "auf die Zapfen und in die Bohrungen schieben (Bund Ø 8 = Anlage der Innenringe) und mit Sicherungsringen DIN 472-13 sichern. Erst die Strebengabel, dann den Gabelbock.",
                      "Strebe: Lager 688-2Z, Distanzringe innen / außen, Lager, Sicherungsring DIN 472-16; Zapfen der Gabel einschieben, von unten Scheibe + M4 x 8 (Schraubensicherung mittelfest).",
                      "Je Gelenk: 4 x 686-2Z, 4 x DIN 472-13, 2 x 688-2Z, 1 x DIN 472-16, 2 Distanzringe, 1 x M4 x 8 + Scheibe, 4 x M5 x 16.  Lagersitze H7, Zapfen h6 – leichter Schiebesitz, bei Spiel fügen mit Loctite 641.",
                      "Winkel bei 30° Bettneigung: um die feste Achse −22° … +61°, quer ±29°. Kleinste Luft in allen Lagen: Strebe und Strebengabel – Gabelbock 5 mm, – Sternarm 8 mm (geprüft mit den Körpern, 24 Richtungen)."], "Montage und Prüfung", fs=3.3, lh=3.4)
    return s
def blatt4(P, PF, PT):
    s = Sheet("Stückliste Baugruppe 4a", NR + "-04", "–", 4, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:76], (k[1] or k[2])[:62], k[3][:36], k[4][:40]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 122, 104, 72, 74), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.6, rh=4.8, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4]
if __name__ == "__main__":
    P = B.build("ref").parts; PT = B.build("bett30_hinten").parts; PF = F.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG4a_Bett_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg4a_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, PT).save(pdf, os.path.join(F.OUT, f"bg4a_blatt{i}.png")); print("Blatt", i)
    print(fn)
