"""D5X-TC v11 - Zeichnungssatz Baugruppe 3 (Spuleneinheit).   D5X_VAR=v11 python3 -m v11.sheets_bg3"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, head11 as Hd, spool11 as S, norm11 as N, dwg11 as D
from .dwg11 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

TOT = 3; NR = "D5X-11-BG3"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Baugruppe 3: Spuleneinheit", **k)
def blatt1(P, PF, PH):
    s = Sheet("Spuleneinheit – Einbau und Schnitt", NR + "-01", "1 : 2,5 / 1 : 6", 1, TOT, "8 Spulen in einer Reihe, eingehaust und beheizt; Rückwand = Frontwand der Kammer; Schlauchabgang je Tool nach oben")
    G = [dict(p, col="#D8DBDF") for p in PF if p["grp"] in ("Rahmen",) and "Schraube" not in p["name"]]; DK = [p for p in PH if p["grp"] == "Docks"]
    fx = lambda p: (p["shape"].BoundingBox().xmin > 10 and p["shape"].BoundingBox().xmax < 85) or p["name"] in ("Wanne", "Deckstreifen", "Klappdeckel", "Traegerholm_Spuleneinheit_805", "Ring_vorn_1080", "Tuersturz_500", "Dockleiste", "Welle_vorn", "Welle_hinten")
    V = view(s, 118, 158, 0.4, "right", (46, -520, 800), (-210, 240), (-300, 285), P + G + DK, flt=fx, clip=60.0, label="Schnitt bei Spule 5 (x 46), Blick nach links, 1 : 2,5")
    for z, t in ((825, "OK Trägerholm 825"), (1060, "UK Ring 1080"), (S.Z_SP, f"Spulenmitte {S.Z_SP:.0f}"), (S.Z_SH, f"Wellen {S.Z_SH:.0f}"), (S.Z_H, "Schlauchhalter 1050"), (520, "Düsen geparkt 520")): V.zlevel(z, -730, -270, t, fs=3.5)
    V.dim((S.Y_V, 800), (S.Y_R, 800), -6, "h", text="280"); V.dim((S.Y_V, 825), (F.YFP - 20, 825), -16, "h", text="238 vor der Rahmenfront"); V.dim((S.Y_R, 760), (Hd.P7.Y_ROW, 760), -6, "h", text="110 Schlauchraum")
    V.leader((S.Y_SP, S.Z_SP + 60), -40, -30, "Spule 200 x 67 auf 2 Laufrollen", fs=3.7); V.leader((S.Y_R + 10, S.Z_H - 12), 40, -16, "Umlenkbogen R 35:\nSchlauch 4 x 2 geht nach oben ab", fs=3.7)
    V.leader((S.Y_R - 26, 860), 44, -50, "PTC-Heizlüfter (2 x, bei x ±230)", fs=3.7); V.leader((S.Y_HINGE, 1063), -60, 6, "Scharnier, Klappdeckel PC 3", fs=3.7); V.leader((F.YFP, 823), -40, -46, "4 x M8 in die Nut des Holms,\n4 x M8 in die Nut des Rings", fs=3.7)
    V = view(s, 318, 222, 1 / 6.0, "front", (0, S.Y_V, 940), 500, (-150, 150), P + G, flt=lambda p: p["grp"] != "Rahmen" or "Pfosten" in p["name"] or p["name"] in ("Traegerholm_Spuleneinheit_805", "Ring_vorn_1080"), label="Ansicht von vorn, 1 : 6")
    V.dim((-390, 825), (390, 825), -10, "h", text="780"); V.dim((S.xs(0), 1075), (S.xs(7), 1075), 4, "h", text="7 x 92 = 644")
    for k in range(8): V.label((S.xs(k), S.Z_SP), f"S{k + 1}→T{k + 1}", fs=3.6, bold=True, color="#C00000")
    V = view(s, 318, 118, 1 / 6.0, "top", (0, -540, 0), 500, (-190, 250), P + G + DK, flt=lambda p: p["name"] not in ("Klappdeckel", "Deckstreifen", "Ring_vorn_1080") and "1080" not in p["name"] and "Kopfrahmen" not in p["name"] and zin(p, 500, 1100), clip=1100.0, label="Draufsicht ohne Deckel, 1 : 6")
    V.dim((507, S.Y_V), (507, F.YFP - 20), 6, "v", text="238")
    s.note(22, 46, ["Funktion: Jede Spule liegt auf zwei kugelgelagerten Laufrollen und dreht frei; das Filament läuft oben von der Spule zur Wanddurchführung (z 1015) und im PTFE-Schlauch 4 x 2",
                    "über den Umlenkbogen nach oben in den Schlauchraum vor der Dockreihe. Spule k versorgt Tool k. Zwei PTC-Heizlüfter halten 45 … 65 °C, Abluftklappe rechts, Sensor an der Rückwand.",
                    "Befestigung: Wanne mit 4 x M8 auf dem Trägerholm 805, Deckstreifen mit 4 x M8 unter dem Ring 1080 – die Einheit ist zwischen beiden geklemmt und dichtet die Frontöffnung ab."], fs=3.7, lh=3.2)
    return s
def blatt2(P, PF, PH):
    s = Sheet("Spuleneinheit – Fertigungsteile", NR + "-02", "1 : 5 / 1 : 2 / 1 : 1", 2, TOT, "Blechteile EN AW-5754, Seitenwände und Wellenböcke EN AW-5083, Rollen POM, Umlenkbogen gedruckt")
    w = S.wanne(); V = view(s, 110, 232, 0.2, PM((1, 0, 0), (0, 0, 1)), (0, S.Y_R, 942), 400, 125, single(w, "#C9CDD2", fine=False), label="Wanne – Rückwand von der Kammer gesehen (gespiegelt: x nach rechts), 1 : 5")
    V.dim((-382, 825), (382, 825), -6, "h"); V.dim((382, 825), (382, 1058), 6, "v"); V.dim((S.xs(0), S.Z_OUT), (S.xs(1), S.Z_OUT), 6, "h", text="92"); V.dim((-382, 825), (-382, S.Z_OUT), -6, "v", text=fmt(S.Z_OUT - 825))
    V = view(s, 110, 160, 0.2, "top", (0, (S.Y_V + S.Y_R) / 2, 0), 400, 150, single(w, "#C9CDD2", fine=False), label="Wanne – Boden von oben")
    H3 = [(a, b - S.Y_V, d) for a, b, d in holes(w, 2)]; hole_marks(V, H3, lambda a, b: (a, b + S.Y_V, 0), fs=3.0); hole_table(s, 210, 262, H3, cols=1, names=("x", "y ab Vorderkante"), fs=3.3, rh=3.0)
    V.dim((-382, S.Y_V), (-382, S.Y_R), -6, "v", text="280")
    sw = S.seitenwand(1); V = view(s, 300, 160, 0.4, "right", (386, (S.Y_V + S.Y_R) / 2, 941), 146, 122, single(sw, "#8FB0E0", fine=False), label="Seitenwand rechts (links ohne Ø 25), 1 : 2,5")
    V.dim((S.Y_V, 825), (S.Y_R, 825), -6, "h"); V.dim((S.Y_R, 825), (S.Y_R, 1056.8), 6, "v"); V.dim((S.Y_SP - 50, S.Z_SH), (S.Y_SP + 50, S.Z_SH), 10, "h", text="100"); V.dim((S.Y_V, 825), (S.Y_V, S.Z_SH), -6, "v", text=fmt(S.Z_SH - 825)); V.dim((S.Y_V, S.Z_SH - 12), (S.Y_SP - 50, S.Z_SH - 12), -4, "h", text=fmt(S.Y_SP - 50 - S.Y_V))
    Vf, Vt, Vr = part3(s, S.wellenbock(), 50, 80, 0.8, "Wellenbock (3 Stück), 1 : 1,25", "#8FB0E0", (-3, 3, S.Y_SP - 62, S.Y_SP + 62, 828, S.Z_SH + 10), gap=10)
    Vr.dim((S.Y_SP - 50, S.Z_SH), (S.Y_SP + 50, S.Z_SH), 12, "h", text="100"); Vr.leader((S.Y_SP - 50, S.Z_SH), -10, 16, "2 x Ø 8,1", fs=3.5)
    rl = [dict(name="r", shape=S.roller(), col="#EEEEEE", alpha=1.0)] + [dict(name="b", shape=N.bearing(8, 16, 5).moved(N.loc(t=(0, 0, z))), col="#8D939A", alpha=1.0) for z in (-42, 37)]
    V = view(s, 248, 76, 1.0, PM((0, 0, 1), (1, 0, 0)), (0, 0, 0), 50, 20, rl, clip=0.0); s.text(196, 104, "Laufrolle mit 2 Lagern 688-2Z, Schnitt, 1 : 1", 5.4, bold=True)
    V.dim((-42, -15), (42, -15), -5, "h", text="84"); V.dim((-40, 11), (40, 11), 8, "h", text="80 (Spulenbreite bis 76)"); V.dim((42, -11), (42, 11), 6, "v", text="Ø 22"); V.dim((-42, -15), (-42, 15), -6, "v", text="Ø 30")
    Vf, Vt, Vr = part3(s, S.umlenkbogen(), 350, 82, 1.0, "Umlenkbogen (8 Stück), 1 : 1", "#F0B878", (-12, 12, 0, 18.5, -9, 39.5), gap=10)
    Vr.leader((14, 35), 8, 12, "Schlauchende = Halter\n(14 vor der Wand, 35 über der Durchführung)", fs=3.4)
    return s
def blatt3(P, PF, PH):
    s = Sheet("Stückliste Baugruppe 3", NR + "-03", "–", 3, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:74], (k[1] or k[2])[:64], k[3][:36], k[4][:40]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 118, 106, 72, 76), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.6, rh=4.8, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3]
if __name__ == "__main__":
    P = S.build().parts; PF = F.build().parts; PH = Hd.build("ref").parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v11_BG3_Spuleneinheit_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg3_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, PH).save(pdf, os.path.join(F.OUT, f"bg3_blatt{i}.png")); print("Blatt", i)
    print(fn)
