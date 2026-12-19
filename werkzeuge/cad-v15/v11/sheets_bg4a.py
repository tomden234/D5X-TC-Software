"""D5X-TC v11 - Zeichnungssatz Baugruppe 4a (Bett mit Kippantrieb).   D5X_VAR=v11 python3 -m v11.sheets_bg4a"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, bed11 as B, norm11 as N, dwg11 as D
from .dwg11 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

EZ = np.array([0, 0, 1.0]); TOT = 3; NR = "D5X-11-BG4a"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Baugruppe 4a: Bett mit 3-PRS-Kippantrieb", **k)
def blatt1(P, PF, PT):
    s = Sheet("Bett mit Kippantrieb – Übersicht und Funktion", NR + "-01", "1 : 5 / 1 : 2", 1, TOT, "Bett kippt ±15° in jede Richtung (3 Schlitten auf den Turmschienen, Hub ±72); Z macht das Delta")
    G = [dict(p, col="#D8DBDF") for p in PF if (p["grp"] in ("Rahmen", "Platten") and "Schraube" not in p["name"] and "Kopf" not in p["name"] and "1080" not in p["name"]) or p["name"] in ("Turm_C", "Schienentraeger_C", "Schiene_C1", "Schiene_C2")]
    V = view(s, 112, 198, 0.2, "right", (0, 20, -150), (-440, 470), (-310, 250), P + G, flt=lambda p: p["shape"].BoundingBox().xmin > -150 or p["grp"] != "Rahmen", clip=1e9, label="Bett eben, Ansicht von rechts (Tür links), 1 : 5")
    for z, t in ((0, "Druckebene 0"), (-20, "Kugelmitten −20"), (-80, "Drehgelenke −80"), (-290, "OK Bodenplatte −290"), (-445, "Boden −445")): V.zlevel(z, -320, 300, t, fs=3.4, side="left")
    V.dim((0, -20), (270, -20), 26, "h", text="R 270 (Kugel und Drehgelenk)")
    V = view(s, 112, 82, 0.2, "right", (0, 20, -150), (-440, 470), (-310, 250), PT + G, flt=lambda p: p["shape"].BoundingBox().xmin > -150 or p["grp"] != "Rahmen", label="Bett 15° nach hinten gekippt (Schlitten C −68, A / B +36)")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; zh = -80.0; c0 = F.tw("C", (0, 0, 0)); q = lambda x, y, z: ex * x + ey * y + c0 + EZ * z
    U = lambda yl: float(np.dot(q(0, yl, 0), -ey))                      # Zeichnungs-u (Welt, entlang -ey) zu einem Turm-y
    fl = lambda p: ("_C" in p["name"] and "Kopf" not in p["name"]) or p["name"] in ("Bodenplatte", "Bettstern")
    V = view(s, 322, 165, 0.5, PM(-ey, EZ), q(0, 90, -170), (-150, 130), (-252, 200), P + PF, flt=fl, label="Antrieb am Turm C von der Seite (Spindelseite), 1 : 2")
    for z, t in ((zh, "Drehgelenk −80"), (-20, "Kugel −20"), (-290, "OK Bodenplatte −290")): V.zlevel(z, U(240), U(100), t, fs=3.4, side="left")
    V.dim((U(B.Y_HNG), zh), (U(B.Y_HNG), -20), -34, "v", text="60 Strebe"); V.dim((U(B.Y_HNG), -200), (U(20), -200), -6, "h", text="110 (Schiene → Gelenk)")
    V.leader((U(B.Y_SCR) - 2, -52), -62, 30, "SFU1204, Mutter in der Konsole\ndes Schlittens", fs=3.6); V.leader((U(B.Y_SCR), -278), -60, 10, "Festlager FK10 auf der Bodenplatte", fs=3.6)
    V.leader((U(B.Y_SCR), -335), -60, -12, "Laterne + Kupplung +\nNEMA 17 mit Bremse", fs=3.6); V.leader((U(B.Y_HNG), -72), -36, -30, "Gelenkauge + Kugelpfanne\n(Winkelgelenk DIN 71802, ±18°)", fs=3.6)
    V.leader((U(28), -45), -34, -47, "2 x MGN15H auf den\nSchienen der Delta-Wagen", fs=3.6)
    s.note(22, 283, ["Funktion: Jede Spindel hebt oder senkt einen Schlitten (Hub ±72 um z −80). Die 60 langen Streben tragen den Bettstern über drei Kugeln auf R 270.",
                     "Das Drehgelenk am Schlitten lässt die Strebe nur radial pendeln (bis 13,3°). Der Kugelzapfen liegt tangential: die große Drehung (bis 28°) läuft um seine",
                     "Achse, quer bleiben ≤ 15°. Drei Hübe → Neigung in zwei Richtungen, die Höhe der Bettmitte bleibt bei z 0. Bremsen halten das Bett stromlos.",
                     "Das Infinity Bed ist nur als Hüllkörper eingesetzt – Lochbild am Stern mit Langlöchern."], fs=3.7, lh=3.2)
    return s
def blatt2(P, PF, PT):
    s = Sheet("Bett – Fertigungsteile", NR + "-02", "1 : 2 / 1 : 4 / 1 : 1", 2, TOT, "Bettschlitten EN AW-7075, Bettstern EN AW-5083, Gelenkauge Stahl, Motorlaterne EN AW-6082")
    Vf, Vt, Vr = part3(s, B.schlitten(1.0), 62, 222, 0.5, "Bettschlitten rechts (1 Stück: Turm B), links gespiegelt (2: A, C), 1 : 2", "#8FB0E0", (-44, 90, -12, 142, -12, 72), gap=12)
    Vf.leader((B.X_SCR, 58), 14, 20, "Mutternsitz Ø 22,4, 4 x M4 auf Lochkreis 32", fs=3.5); Vr.leader((B.Y_HNG, 0), 6, -22, "Gabel 18 breit, Ø 8 H7", fs=3.5); Vf.leader((12.5, 22.5), -22, -28, "8 x Ø 3,4, Senkung Ø 6,5 x 3,5", fs=3.5)
    Vr.dim((20 + 16, -12), (B.Y_HNG, -12), -12, "h", text="94"); Vt.dim((0, 36), (0, 46), -30, "v", text="10")
    st = B.stern(); V = view(s, 300, 205, 0.25, "top", (0, 0, 0), 270, 250, single(st, "#8FB0E0", fine=False), label="Bettstern (1 Stück), Draufsicht im Bett-System (Turm C rechts), 1 : 4")
    V.cross((0, 0), 14); V.dim((0, 0), (282, 0), 62, "h", text="282 (Nase außen)"); V.dim((0, 0), (270, 0), 54, "h", text="270 (Kugel)"); V.dim((-150, -130), (150, -130), -16, "h", text="300 (Langlöcher 6,6 x 24, Annahme)"); V.dim((-150, -130), (-150, 130), -30, "v", text="260")
    V2 = view(s, 300, 128, 0.25, "front", (0, 0, -55), 270, 60, single(st, "#8FB0E0", fine=False)); V2.dim((282, -101.4), (282, -8), 6, "v", text="93,4"); V2.dim((282, -101.4), (282, -91.4), 16, "v", text="10")
    V2.leader((270, -20), -30, -26, "M8 tangential in der Nase, z −20 (Kugelzapfen C13)", fs=3.5)
    Vf, Vt, Vr = part3(s, B.auge(), 52, 70, 1.0, "Gelenkauge (3 Stück), 1 : 1", "#BFC2C7", (-8.8, 8.8, -9, 9, -9, 34), gap=10)
    Vf.dim((8.8, 0), (8.8, 22), 6, "v", text="22"); Vf.dim((8.8, 22), (8.8, 34), 12, "v", text="12 (M8)"); Vr.leader((0, 0), 12, -12, "Ø 8 H7", fs=3.5)
    Vf, Vt, Vr = part3(s, B.laterne(), 160, 92, 0.6, "Motorlaterne (3 Stück), 1 : 1,67", "#8FB0E0", (-28, 28, -28, 28, -40, 0), gap=8)
    Vt.leader((21, 21), 10, 10, "4 x Ø 4,5 (42 x 42)", fs=3.5); Vt.leader((15.5, -15.5), 12, -10, "4 x Ø 3,5 (31 x 31), Ø 22,2", fs=3.5)
    s.note(262, 84, ["Bettschlitten: Platte 10 auf zwei MGN15H (x ±25), Arm zur Gabel bei y 130, Konsole 12 für die Mutter bei x ±68 / y 10.",
                     "Bettstern: Platte 10 unter dem Bett (Auflagen für 4 Langlöcher 300 x 260), 3 Böcke (R 212 … 228, unten außen abgeschrägt) mit Nase neben der Strebe; Kugelzapfen M8 tangential, Kugelmitte R 270 / z −20.",
                     "Bodenplatte (BG 1) erhält je Antrieb Ø 14, 4 x M5 (Lochkreis 42) und 4 x M4 (42 x 42, an A / B um 42,5° gedreht) – Stand C der Platte.",
                     "Motor mit Bremse ragt bis z −418 unter den Grundrahmen (−380); zum Boden bleiben 27 mm."], "Hinweise", fs=3.7, lh=3.2)
    return s
def blatt3(P, PF, PT):
    s = Sheet("Stückliste Baugruppe 4a", NR + "-03", "–", 3, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:76], (k[1] or k[2])[:62], k[3][:36], k[4][:40]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 122, 104, 72, 74), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.6, rh=4.8, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3]
if __name__ == "__main__":
    P = B.build("ref").parts; PT = B.build("bett_hinten").parts; PF = F.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v11_BG4a_Bett_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg4a_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, PT).save(pdf, os.path.join(F.OUT, f"bg4a_blatt{i}.png")); print("Blatt", i)
    print(fn)
