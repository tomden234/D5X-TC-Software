"""D5X-TC v11 - Zeichnungssatz Baugruppe 2 (Kopf, Wagen, Arme, Docks).   D5X_VAR=v11 python3 -m v11.sheets_bg2 [Blattnummern]"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, head11 as Hd, norm11 as N, dwg11 as D
from .dwg11 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

EZ = np.array([0, 0, 1.0]); TOT = 7; NR = "D5X-11-BG2"; M = Hd.M; P7 = Hd.P7
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Baugruppe 2: Kopf, Wagen, Arme, Docks", **k)
def grp(*g): return lambda p: p["grp"] in g

def blatt1(P, PF, A):
    s = Sheet("Kopf, Wagen, Arme, Docks – Übersicht", NR + "-01", "1 : 6", 1, TOT, "Stellung „ref“: Düse (0 / 0 / 150), Werkzeug 4 am Kopf; Rahmen und Türme (BG 1) grau")
    G = [dict(p, col="#D8DBDF") for p in PF if p["grp"] in ("Rahmen", "Tuerme", "Platten") and "Schraube" not in p["name"]]; ALL = G + P; k = 1 / 6.0
    V = view(s, 100, 150, k, "front", (0, 0, 480), 540, 620, ALL, label="Ansicht von vorn (ohne Türsturz-Verdeckung: Schnitt y −300)", clip=1e9, flt=lambda p: p["shape"].BoundingBox().ymax > -400 or p["grp"] in ("Docks",))
    for z, t in ((150, "Düse z 150"), (350, "Gelenkebene 350"), (520, "Düsen geparkt 520"), (float(np.mean(A.info["zc"])), "Wagengelenke ~870")): V.zlevel(z, -520, 530, t, fs=3.5)
    V = view(s, 300, 205, k, "top", (0, 0, 0), 540, 480, ALL, flt=lambda p: zin(p, -280, 1000) and p["name"] not in ("Kopfplatte",) and "Kopfrahmen" not in p["name"] and "1080" not in p["name"], clip=1000.0, label="Draufsicht (Schnitt z 1000)")
    V.dim((-175, P7.Y_ROW), (175, P7.Y_ROW), -14, "h", text="7 x 50 = 350 (8 Docks)"); V.cross((0, 0), 10)
    view(s, 318, 86, 1 / 7.0, R.iso(-35, 22), (0, -60, 520), 420, 480, P, label="Isometrie Baugruppe 2")
    s.note(22, 34, ["Kinematik unverändert: Wagengelenke R 290 / ±40, Arme 570 (Kugelmitte – Kugelmitte), Gelenkplatte 200 über der Düse, Düse 60 vor der Plattenmitte.",
                    "Wagenhub laut Studie 445 … 1294 (Wagengelenk); Wagen reicht von −32 bis +38 um das Gelenk."], fs=3.8, lh=3.2)
    return s
def blatt2(P, PF, A):
    s = Sheet("Wagen mit Gelenk und Riemenklemme", NR + "-02", "1 : 1", 2, TOT, "Wagen C2 (rechts) gezeichnet; links spiegelbildlich; Maße im Turmsystem (x tangential, y zur Mitte, z ab Wagengelenk)")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; zc = A.info["zc"][5]; c0 = F.tw("C", (0, 0, zc)); q = lambda x, y, z=0.0: ex * x + ey * y + c0 + EZ * z
    ALL = [p for p in PF if ("_C" in p["name"] and p["grp"] in ("Tuerme", "Antrieb")) ] + [p for p in P if "C2" in p["name"] or "C1" in p["name"]]
    f2 = lambda p: zin(p, zc - 40, zc + 45)
    V = view(s, 118, 190, 1.0, PM(ex, ey), q(20, 50), (-70, 78), (-72, 78), ALL, flt=f2, clip=zc + 45.0, label="Schnitt von oben (über dem Wagen), 1 : 1")
    V.dim(q(0, 110), q(40, 110), 12, "h", text="40"); V.dim(q(-45, 20), q(-45, 110), -8, "v", text="90 (Schiene → Gelenk)"); V.dim(q(-45, 36), q(-45, 44), -22, "v", text="8")
    V.leader(q(25, 30), 52, -8, "MGN15H (4 x M3x8 von vorn)", fs=3.7); V.leader(q(40, 80), 44, 10, "Ausleger 20 x 22", fs=3.7); V.leader(q(40, 110), 40, 24, "Kugelbolzen 12,7 / M5,\nAchse 28,5° aus der Senkrechten", fs=3.7)
    V.leader(q(61.7, 9), 34, 12, "Klemmplatten 2 x (je 2 x M3x10)", fs=3.7); V.leader(q(66, 0), 30, -16, "Riemen GT2-9 bei x 66 ± 6,4", fs=3.7)
    V = view(s, 268, 200, 1.0, PM(ey, EZ), q(40, 40), (-62, 86), (-45, 55), ALL, flt=lambda p: ("C2" in p["name"]) or p["name"] in ("Turm_C", "Schienentraeger_C", "Schiene_C2"), label="Ansicht von der Seite (x → −x)")
    V.zlevel(zc, -20, 124, "Wagengelenk", fs=3.5); V.leader(q(40, 104.3, 10.3), 12, 22, "Sitz 9 unter der Kugelmitte", fs=3.7)
    car = Hd.carriage(1)
    P1 = single(car, "#8FB0E0"); k = 0.6; cc = (32.6, 49.5, 3.0); s.text(22, 124, "Wagen rechts (3 Stück, links gespiegelt 3) – EN AW-7075, 1 : 1,67", 5.6, bold=True)
    Vf = view(s, 45, 82, k, "front", cc, 29, 38, P1); Vr = view(s, 128, 82, k, "right", cc, 65, 38, P1); Vt = view(s, 215, 66, k, "top", cc, 29, 65, P1)
    Vf.dim((7, -32), (58.2, -32), -5, "h"); Vf.dim((7, -32), (7, 38), -5, "v"); Vr.dim((-12, -32), (111, -32), -5, "h"); Vt.dim((7, 36), (7, 44), -8, "v", text="8")
    Vr.leader((104.3, 10.3), 4, 30, "M5, Achse (0 / −0,477 / 0,879)", fs=3.5)
    Vf.leader((12.5, 12.5), -4, 26, "4 x Ø 3,4, Senkung Ø 6,5 x 3,5 (25 x 25)", fs=3.5); Vf.leader((52, 6.75), 14, -30, "4 x M3 (Klemmplatten),\ny ±8,5, z 6,75 / 20,25", fs=3.5)
    s.note(262, 104, ["Wagen: Grundplatte 8 auf dem MGN15H, Riemenarm bis x 58,2 (Klemmfläche), Ausleger mit Bolzenauge.", "Bolzensitz: Planfläche Ø 14 senkrecht zur Bolzenachse, 9 von der Kugelmitte; Gewinde M5 x 10.",
                      "Kugelmitte im Turmsystem: (±40 / 110 / 0). Riemenklemme oberhalb der Wagenmitte: frei von Spannbock (unten)", "und Antriebsbock (oben) über den ganzen Hub 445 … 1294.",
                      "Klemmplatte: 4 x 26 x 12,5 mit GT2-Verzahnung (Teilung 2) in der Klemmfläche."], "Hinweise", fs=3.7, lh=3.2)
    return s
def blatt3(P, PF, A):
    s = Sheet("Kopf – Gelenkplatte, INDX-Träger, INDX", NR + "-03", "1 : 1,5", 3, TOT, "Kopf-System: Ursprung Düsenspitze, x_k zur Rückwand (weg von den Docks), y_k nach links; Stellung „ref“")
    HP = [p for p in P if p["grp"] == "Kopf"] + [p for p in P if p["name"].startswith(("Pfanne", "Magnet", "Armrohr"))]; k = 2 / 3.0; tcp = np.array([0, 0, 150.0])
    V = view(s, 95, 170, k, "right", tcp + (0, 40, 105), (-125, 125), (-112, 120), HP, flt=lambda p: p["shape"].BoundingBox().zmin < 420, clip=1e9, label="Ansicht von rechts (Docks links)")
    V.zlevel(150, -120, 170, "Düse", fs=3.5); V.zlevel(350, -120, 170, "Gelenkebene +200", fs=3.5); V.zlevel(330, -120, 170, "Gelenkplatte 180 … 190", fs=3.5)
    V.dim((0, 150), (60, 150), -8, "h", text="60 (Düse vor Plattenmitte)"); V.leader((33.7, 150 + 40), 46, -16, "Anschraubfläche INDX x_k 28,7:\n4 x M3x16 von hinten", fs=3.6)
    V.leader((50, 150 + 120), 50, 4, "INDX-Träger: 2 Wangen + Rückwand", fs=3.6); V.leader((50, 150 + 176), 52, 16, "Flansch, 4 x M4x16 in die Gelenkplatte", fs=3.6)
    V = view(s, 262, 170, k, "back", tcp + (0, 40, 105), 118, (-112, 120), HP, flt=lambda p: p["shape"].BoundingBox().zmin < 420, label="Ansicht von hinten (von der Rückwand)")
    V = view(s, 368, 228, 0.4, "top", tcp + (0, 60, 0), 112, 108, HP, flt=lambda p: p["name"] in ("Gelenkplatte",) or p["name"].startswith("Kugelbolzen_Kopf"), label="Gelenkplatte von oben, 1 : 2,5")
    for j in range(6):
        e = M.EFF_J[j]; w = np.array([-e[1], e[0], 350.0]); V.label(w[:2] + np.array([0, 12 if e[0] > 60 else -12]), Hd.C7.HX.names[j], fs=4.2, bold=True, color="#C00000")
    rows = [(Hd.C7.HX.names[j], fmt(M.EFF_J[j][0]), fmt(M.EFF_J[j][1]), "200", " / ".join(f"{v:+.3f}".replace(".", ",") for v in -np.asarray(Hd.C7.AXE[j]))) for j in range(6)]
    y = s.table(300, 150, (12, 14, 14, 10, 52), rows, header=("Gelenk", "x_k", "y_k", "z_k", "Bolzenachse (x_k / y_k / z_k), zeigt in die Platte"), fs=3.6, rh=4.0, align=("left", "right", "right", "right", "left"))
    s.note(300, y - 5, ["Bolzenaugen Ø 11,2 in Achsrichtung, Stirnfläche = Anlage, 9 von der Kugelmitte;", "Gewinde M5 x 10 in Achsrichtung (5-Achs-Bearbeitung oder Schrägvorrichtung).",
                        "INDX: Bondtech-Referenzmodell 1.19, ohne X-Carriage – der Träger ersetzt es", "(gleiches Lochbild der 4 x M3: y_k ∓19 / z_k 23,5; −20 / 56,5; +20 / 59)."], fs=3.7, lh=3.2)
    return s
def blatt4(P, PF, A):
    s = Sheet("Fertigungsteile Kopf – Gelenkplatte, INDX-Träger", NR + "-04", "1 : 1,5", 4, TOT, "EN AW-7075 T6 gefräst; Maße im Kopf-System")
    pl = Hd.plate(); b = pl.BoundingBox(); k = 2 / 3.0
    V = view(s, 95, 190, k, "top", ((b.xmin + b.xmax) / 2, 0, 0), b.xlen / 2 + 8, b.ylen / 2 + 8, single(pl, "#E8A090")); s.text(22, 272, "Gelenkplatte 10 (1 Stück)", 5.6, bold=True)
    V.dim((b.xmin, b.ymin), (b.xmax, b.ymin), -6, "h"); V.dim((b.xmax, b.ymin), (b.xmax, b.ymax), 6, "v"); V.cross((0, 0), 8); V.label((0, -14), "Düse", fs=3.6); V.cross((60, 0), 6); V.label((60, -12), "Plattenmitte", fs=3.6)
    for j in range(6): V.label(np.array(M.EFF_J[j]) + np.array([0, 10 if M.EFF_J[j][1] > 0 else -10]), Hd.C7.HX.names[j], fs=4.0, bold=True, color="#C00000")
    for (x, y) in Hd.FL_SCR: V.circle((x, y), 3.0, ec="#C00000", lw=0.3)
    V.leader((38, 42), -30, 26, "4 x M4 (Träger): x_k 38 / 60, y_k ±42", fs=3.6)
    Vv = view(s, 95, 84, k, "front", ((b.xmin + b.xmax) / 2, 0, 187), b.xlen / 2 + 8, 14, single(pl, "#E8A090")); Vv.dim((b.xmax, 180), (b.xmax, 190), 6, "v", text="10")
    s.note(22, 60, ["Kontur, Fenster und Schlitz (Schlauch senkrecht durch die Platte) nach STEP; 6 schräge Bolzenaugen Ø 11,2 in Achsrichtung (Stirn = Anlagefläche).", "Gelenkkoordinaten und Bolzenachsen: Tabelle auf Blatt 3. Ebenheit 0,05; Bolzensitze in einer Aufspannung."], fs=3.7, lh=3.2)
    ca = Hd.carrier(); Vf, Vt, Vr = part3(s, ca, 248, 204, 0.55, "INDX-Träger (1 Stück), 1 : 1,8", "#8FB0E0", (Hd.X_PAD, 72, -50, 50, 18.5, 180), gap=12, views=("front", "top", "right"))
    Vr.leader((-19, 23.5), -14, -16, "4 x Ø 3,4 (INDX M3)", fs=3.5); Vt.leader((38, 42), 14, 12, "4 x Ø 4,5", fs=3.5); Vf.dim((Hd.X_PAD, 18.5), (Hd.X_PAD + 5, 18.5), -12, "h", text="5")
    s.note(232, 60, ["Träger: Anschraubplatte 5 (x_k 28,7 … 33,7), Wangen 6 bei y_k ±26 … 32 (neben dem Extrudermotor),", "Rückwand 5 mit Fenster, Flansch 8 unter der Gelenkplatte mit Durchbruch für CPAP / Kabel.", "Alle Innenkanten R 3; nicht bemaßte Geometrie nach STEP."], fs=3.7, lh=3.2)
    return s
def blatt5(P, PF, A):
    s = Sheet("Arm mit Magnetkugelgelenken", NR + "-05", "2 : 1 / 1 : 2", 5, TOT, "6 Arme gleich; Kugelmitte – Kugelmitte 570,0 ±0,05 (alle 6 auf einer Lehre verkleben)")
    arm = [dict(name="t", shape=Hd.tube_cfk().moved(N.loc(t=(0, 0, Hd.CUP1))), col="#2A2A2A", alpha=1.0)]
    for o, flip in ((0.0, False), (Hd.ARM_L, True)):
        Rm = np.diag([1.0, -1.0, -1.0]) if flip else np.eye(3)
        for nm, sh, col in (("c", Hd.cup(), "#8FB0E0"), ("m", Hd._c["mag"], "#7A7F87"), ("s", Hd.stud().moved(N.loc(np.diag([1.0, -1.0, -1.0]))), "#BFC2C7")):
            arm.append(dict(name=nm, shape=sh.moved(N.loc(Rm, (0, 0, o))), col=col, alpha=1.0))
    V = view(s, 210, 240, 0.5, PM((0, 0, 1), (1, 0, 0)), (0, 0, Hd.ARM_L / 2), 320, 24, arm, label="Arm komplett, 1 : 2")
    V.dim((0, -12), (Hd.ARM_L, -12), -8, "h", text="570 (Kugelmitte – Kugelmitte)"); V.dim((Hd.CUP1, 10), (Hd.ARM_L - Hd.CUP1, 10), 6, "h", text="538 CFK-Rohr 10 x 8")
    V = view(s, 110, 150, 2.0, PM((0, 0, 1), (1, 0, 0)), (0, 0, 8), (-28, 40), 20, arm, clip=0.0); s.text(22, 196, "Gelenk im Schnitt, 2 : 1", 6.2, bold=True)
    V.dim((Hd.CUP0, 8), (Hd.CUP1, 8), 14, "h", text="12,15"); V.dim((Hd.CUP1, 8), (Hd.CUP1 + 12, 8), 14, "h", text="12 (Zapfen Ø 8, verklebt)"); V.dim((-Hd.SEAT, -8), (0, -8), -14, "h", text="9 (Anlage)")
    V.leader((9, 3), 26, -34, "Ringmagnet 10 x 3 x 5, eingeklebt", fs=3.8); V.leader((4, 5.1), -20, 34, "Sitzkante Ø 10,1: Kugel liegt auf dem Rand", fs=3.8); V.leader((-13, 0), -22, -26, "M5 x 8", fs=3.8); V.leader((0, -6.35), 6, -30, "Kugel Ø 12,7", fs=3.8)
    Vf, Vt, Vr = part3(s, Hd.cup(), 290, 160, 2.0, "Magnetpfanne (12 Stück) – EN AW-6082 gedreht, 2 : 1", "#8FB0E0", (-8, 8, -8, 8, Hd.CUP0, Hd.CUP1 + 12), gap=12)
    Vf.dim((8, Hd.CUP0), (8, Hd.CUP1), 8, "v", text="12,15"); Vf.dim((-4, Hd.CUP1 + 12), (4, Hd.CUP1 + 12), 6, "h", text="Ø 8")
    s.note(22, 86, ["Gelenkprinzip: gehärtete Kugel Ø 12,7 auf dem Bolzen, Pfanne aus Aluminium mit Ringmagnet dahinter (Luftspalt 0,25). Die Kugel sitzt auf der Kante Ø 10,1 der Magnettasche;",
                    "Schwenkwinkel im Betrieb höchstens 41° (Wagen) / 52° (Kopf) um die Bolzenachse, mechanisch frei bis rund 95°. Magnet N45SH (bis 150 °C) wegen der beheizten Kammer.",
                    "Pfannen und Rohr mit Epoxid (temperaturfest ≥ 120 °C) auf einer Lehre mit zwei Kugeln im Abstand 570,0 verkleben – alle 6 Arme auf derselben Lehre.",
                    "Kugelbolzen: Schaft Ø 6, Anlagefläche 9 unter der Kugelmitte, Gewinde M5 x 8; mit mittelfester Schraubensicherung."], "Hinweise", fs=3.8, lh=3.3)
    return s
def blatt6(P, PF, A):
    s = Sheet("Docks – Dockleiste, Konsolen, INDX-Docks", NR + "-06", "1 : 3 / 1 : 1,5", 6, TOT, "8 Docks, Teilung 50; Düsen geparkt bei y −311,5 / z 520; Dock = Bondtech-Geometrie + angedruckter Flansch")
    DP = [p for p in P if p["grp"] == "Docks"] + [p for p in PF if p["name"] in ("Tuersturz_500", "Pfosten_VR", "Pfosten_VL")]
    V = view(s, 150, 228, 1 / 3.0, "back", (0, -360, 560), 290, (-90, 100), DP, label="Dockreihe von innen (Blick zur Tür), 1 : 3")
    V.dim((-P7.xk(0), 470), (-P7.xk(7), 470), -6, "h", text="7 x 50 = 350"); V.dim((-220, 545), (220, 545), -34, "h", text="440 Dockleiste")
    for k_ in range(8): V.label((-P7.xk(k_), 655), f"T{k_ + 1}", fs=4.2, bold=True, color="#C00000")
    V.zlevel(520, -280, 285, "Düsen 520 = OK Türsturz", fs=3.5); V.zlevel(545, -280, 285, "UK Leiste 545", fs=3.5); V.zlevel(595, -280, 285, "OK Leiste 595", fs=3.5)
    flt = lambda p: (p["shape"].BoundingBox().xmin > 120 and p["shape"].BoundingBox().xmax < 200) or p["name"] in ("Tuersturz_500", "Dockleiste")
    V = view(s, 330, 205, 2 / 3.0, "right", (150, -390, 560), (-85, 100), (-80, 95), DP, flt=flt, label="Schnitt bei x 150 (Konsole R, Dock T7), 1 : 1,5")
    V.dim((Hd.Y_DOCK, 520), (P7.Y_ROW, 520), -40, "h", text=fmt(P7.Y_ROW - Hd.Y_DOCK)); V.dim((Hd.Y_DOCK - 10, 600), (Hd.Y_DOCK, 600), 8, "h", text="10")
    V.leader((Hd.Y_DOCK - 5, 583), -36, 22, "Dockleiste 50 x 10", fs=3.6); V.leader((F.YFP, 525), -30, -34, "Konsole: 1 x M8 in die obere Nut\ndes Türsturzes", fs=3.6); V.leader((Hd.Y_DOCK + 3, 575), 30, 28, "Dockflansch 6, 2 x M3x12\nin die Leiste", fs=3.6)
    Vf, Vt, Vr = part3(s, Hd.konsole(), 60, 96, 0.55, "Dockkonsole (2 Stück) – EN AW-6082, 1 : 1,8", "#8FB0E0", (-15, 15, F.YFP - 20, Hd.Y_DOCK - 10, 520, 590), gap=12)
    Vr.leader((F.YFP, 525), 0, 24, "Ø 9", fs=3.5); Vr.leader((Hd.Y_DOCK - 15, 557), 22, 10, "2 x Ø 4,5", fs=3.5)
    bar = Hd.dock_bar(); V = view(s, 268, 96, 0.4, PM((1, 0, 0), (0, 0, 1)), (0, Hd.Y_DOCK, 570), 228, 32, single(bar, "#E8A090", fine=False), label="Dockleiste Flach 50 x 10 x 440 (von innen), 1 : 2,5")
    V.dim((-220, 545), (220, 545), -6, "h"); V.dim((220, 545), (220, 595), 6, "v"); V.dim((P7.xk(0) + 14, 557.5), (P7.xk(1) + 14, 557.5), 10, "h", text="50")
    s.note(150, 52, ["Dockleiste: je Dock 2 x M3 (Kernloch 2,5 durchgehend) bei x = Dockmitte + 14, z 557,5 und 583,5; 4 x M4 für die Konsolen bei x ±150, z 557 / 583.",
                     "Dock: Bondtech-Referenzgeometrie (Magnete 5 x 8,47 und 2 x 3 x 8, Feder, Vierkantmutter M3, Schraube M3x10 aus dem Zubehörsatz) mit Flansch 45 x 42 x 6 in einem Stück drucken.",
                     "Die Lage der Docks zur geparkten Düse ist aus dem Referenzmodell übernommen (Werkzeug im Dock 2 mm höher als am Kopf)."], fs=3.7, lh=3.2)
    return s
def blatt7(P, PF, A):
    s = Sheet("Stückliste Baugruppe 2", NR + "-07", "–", 7, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:70], (k[1] or k[2])[:64], k[3][:34], k[4][:40]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 110, 110, 70, 80), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.6, rh=4.6, align=("right", "right", "left", "left", "left", "left"))
    return s

SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7]
if __name__ == "__main__":
    A = Hd.build("ref"); P = A.parts; PF = F.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v11_BG2_Kopf_Wagen_Docks_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg2_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, A).save(pdf, os.path.join(F.OUT, f"bg2_blatt{i}.png")); print("Blatt", i)
    print(fn)
