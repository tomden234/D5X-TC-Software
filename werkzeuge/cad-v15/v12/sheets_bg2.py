"""D5X-TC v12 - Zeichnungssatz Baugruppe 2 (Kopf, Wagen, Arme, Docks).   D5X_VAR=v12 python3 -m v12.sheets_bg2 [Blattnummern]"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, head12 as Hd, norm12 as N, dwg12 as D, kreuz12 as KZ
from .dwg12 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

EZ = np.array([0, 0, 1.0]); TOT = 7; NR = "D5X-12-BG2"; M = Hd.M; P7 = Hd.P7
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 2: Kopf, Wagen, Arme, Docks", date="2026-12-01", **k)
def grp(*g): return lambda p: p["grp"] in g

def blatt1(P, PF, A):
    s = Sheet("Kopf, Wagen, Arme, Docks – Übersicht", NR + "-01", "1 : 6", 1, TOT, "Stellung „ref“: Düse (0 / 0 / 150), Werkzeug 4 am Kopf; Rahmen und Türme (BG 1) grau")
    G = [dict(p, col="#D8DBDF") for p in PF if p["grp"] in ("Rahmen", "Tuerme", "Platten") and "Schraube" not in p["name"]]; ALL = G + P; k = 1 / 6.0
    V = view(s, 104, 150, k, "front", (0, 0, 480), 540, 620, ALL, label="Ansicht von vorn (ohne Türsturz-Verdeckung: Schnitt y −300)", clip=1e9, flt=lambda p: p["shape"].BoundingBox().ymax > -400 or p["grp"] in ("Docks",))
    for z, t in ((150, "Düse z 150"), (150 + M.H_FRAME, f"Gelenkebene {150 + M.H_FRAME:.0f}"), (520, "Düsen geparkt 520"), (float(np.mean(A.info["zc"])), f"Wagengelenke {float(np.mean(A.info['zc'])):.0f}")): V.zlevel(z, -520, 530, t, fs=3.5)
    V = view(s, 300, 198, k, "top", (0, 0, 0), 540, 480, ALL, flt=lambda p: zin(p, -280, 1000) and p["name"] not in ("Kopfplatte",) and "Kopfrahmen" not in p["name"] and "1080" not in p["name"], clip=1000.0, label="Draufsicht (Schnitt z 1000)")
    V.dim((-175, P7.Y_ROW), (175, P7.Y_ROW), -14, "h", text="7 x 50 = 350 (8 Docks)"); V.cross((0, 0), 10)
    view(s, 318, 86, 1 / 7.0, R.iso(-35, 22), (0, -60, 520), 420, 480, P, label="Isometrie Baugruppe 2")
    s.note(22, 34, ["Wagengelenke R 290 / ±40, Arme 570 (Kugelmitte – Kugelmitte), Düse 60 vor der Plattenmitte. Neu in v12: Gelenkebene 185 über der Düse (INDX 15 höher), CPAP statt Lüfterkanäle.",
                    "Wagenhub über dem Rundbett Ø 420 und beim Andocken: 439 … 1289 (Wagengelenk); Wagen reicht von −32 bis +38 um das Gelenk. Bolzensitz am Wagen jetzt 30° (v11: 28,5°)."], fs=3.8, lh=3.2)
    return s
def blatt2(P, PF, A):
    s = Sheet("Wagen mit Kreuzgelenk und Riemenklemme", NR + "-02", "1 : 1", 2, TOT, "Wagen C2 (rechts) gezeichnet; links spiegelbildlich; Maße im Turmsystem (x tangential, y zur Mitte, z ab Wagengelenk)")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; zc = A.info["zc"][5]; c0 = F.tw("C", (0, 0, zc)); q = lambda x, y, z=0.0: ex * x + ey * y + c0 + EZ * z
    ALL = [p for p in PF if ("_C" in p["name"] and p["grp"] in ("Tuerme", "Antrieb")) ] + [p for p in P if "C2" in p["name"] or "C1" in p["name"]]
    f2 = lambda p: zin(p, zc - 40, zc + 45)
    V = view(s, 118, 190, 1.0, PM(ex, ey), q(20, 50), (-70, 78), (-72, 78), ALL, flt=f2, clip=zc + 45.0, label="Schnitt von oben (über dem Wagen), 1 : 1")
    V.dim(q(0, 110), q(40, 110), 12, "h", text="40"); V.dim(q(-45, 20), q(-45, 110), -8, "v", text="90 (Schiene → Gelenk)"); V.dim(q(-45, 36), q(-45, 44), -22, "v", text="8")
    V.leader(q(25, 30), 52, -8, "MGN15H (4 x M3x8 von vorn)", fs=3.7); V.leader(q(40, 80), 44, 10, "Ausleger 20 x 22", fs=3.7); V.leader(q(40, 110), 40, 24, "Kreuzgelenk: Grundgabel auf dem Sitz,\nAchse 30° aus der Senkrechten", fs=3.7)
    V.leader(q(57.8, 9), 34, 12, "Klemmplatten 2 x (je 2 x M3x10)", fs=3.7); V.leader(q(66, 0), 30, -16, "Riemen AT3-10 (Stahlcord)\nbei x 66 ± 10,5", fs=3.7)
    V = view(s, 268, 200, 1.0, PM(ey, EZ), q(40, 40), (-62, 86), (-45, 55), ALL, flt=lambda p: ("C2" in p["name"]) or p["name"] in ("Turm_C", "Schienentraeger_C", "Schiene_C2"), label="Ansicht von der Seite (x → −x)")
    V.zlevel(zc, -20, 124, "Wagengelenk", fs=3.5); V.leader(q(40, 103.5, 11.3), 12, 22, "Sitz 13 unter der Gelenkmitte", fs=3.7)
    car = Hd.carriage(1)
    P1 = single(car, "#8FB0E0"); k = 0.6; cc = (32.6, 49.5, 3.0); s.text(22, 124, "Wagen rechts (3 Stück, links gespiegelt 3) – EN AW-7075, 1 : 1,67", 5.6, bold=True)
    Vf = view(s, 45, 82, k, "front", cc, 29, 38, P1); Vr = view(s, 128, 82, k, "right", cc, 65, 38, P1); Vt = view(s, 215, 66, k, "top", cc, 29, 65, P1)
    Vf.dim((7, -32), (58.2, -32), -5, "h"); Vf.dim((7, -32), (7, 38), -5, "v"); Vr.dim((-12, -32), (111, -32), -5, "h"); Vt.dim((7, 36), (7, 44), -8, "v", text="8")
    Vr.leader((103.5, 11.3), 4, 30, "Ø 7 H7 x 5, Ø 4,5 durch (M4 von hinten),\nAchse (0 / −0,500 / 0,866) = 30°", fs=3.5)
    Vf.leader((12.5, 12.5), -4, 26, "4 x Ø 3,4, Senkung Ø 6,5 x 3,5 (25 x 25)", fs=3.5); Vf.leader((51, 6.75), 14, -30, "4 x M3 (Klemmplatten),\ny ±8,5, z 6,75 / 20,25", fs=3.5)
    s.note(262, 104, ["Wagen: Grundplatte 8 auf dem MGN15H, Riemenarm bis x 54,95 (Klemmfläche), Ausleger mit Sitz für die Grundgabel.", "Sitz: Planfläche Ø 14 senkrecht zur Achse, 13 von der Gelenkmitte; Zentrierung Ø 7 H7 x 5, Stift Ø 2 bei x ∓7.",
                      "Grundgabel mit M4 x 25 von hinten durch den Ausleger angezogen (Senkung Ø 8 schräg in der Oberseite).", "Gelenkmitte im Turmsystem: (±40 / 110 / 0). Achse 2 des Gelenks liegt tangential (x) – für alle 6 Wagen gleich.",
                      "Klemmplatte: 4 x 26 x 12,5 mit AT3-Verzahnung (Teilung 3) in der Klemmfläche. Hub der Wagen 416 … 1289."], "Hinweise", fs=3.7, lh=3.2)
    return s
def blatt3(P, PF, A):
    s = Sheet("Kopf mit CFK-Platte und Kreuzgelenken", NR + "-03", "1 : 1,5", 3, TOT, "Kopf-System: Ursprung Düsenspitze, x_k zur Rückwand (weg von den Docks), y_k nach links; Stellung „ref“")
    HP = [p for p in P if p["grp"] == "Kopf"] + [p for p in P if p["name"].startswith(("Armgabel", "Kreuzstueck", "Armzapfen", "Armrohr", "Lager_"))]; k = 2 / 3.0; tcp = np.array([0, 0, 150.0])
    V = view(s, 95, 170, k, "right", tcp + (0, 40, 105), (-125, 125), (-112, 120), HP, flt=lambda p: p["shape"].BoundingBox().zmin < 420, clip=1e9, label="Ansicht von rechts (Docks links)")
    V.zlevel(150, -78, 170, "Düse", fs=3.5); V.zlevel(150 + M.H_FRAME, -78, 170, "Gelenkebene +185", fs=3.5); V.zlevel(150 + Hd.Z_PB, -78, 170, "Gelenkplatte CFK 164 … 171", fs=3.5)
    V.dim((0, 150), (60, 150), -8, "h", text="60 (Düse vor Plattenmitte)"); V.leader((33.7, 150 + 40), 46, -16, "Anschraubfläche INDX x_k 28,7:\n4 x M3x16 von hinten", fs=3.6)
    V.leader((50, 150 + 120), 50, 4, "Träger aus 5 CFK-Platten,\nverzapft und verklebt", fs=3.6); V.leader((50, 150 + Hd.Z_PB - 3), 74, -16, "Flansch 6: 4 x M4x20 mit Mutter\ndurch die Gelenkplatte", fs=3.6); V.leader((float(Hd.hose_p(M.H_FRAME + 40)[0]), 150 + M.H_FRAME + 40), 44, 20, "CPAP-Schlauch 15 x 2,5 auf dem\nBondtech-Stutzen, Halter auf der Platte", fs=3.6)
    V = view(s, 262, 170, k, "back", tcp + (0, 40, 105), 118, (-112, 120), HP, flt=lambda p: p["shape"].BoundingBox().zmin < 420, label="Ansicht von hinten (von der Rückwand)")
    V = view(s, 361, 228, 0.4, "top", tcp + (0, 60, 0), 112, 108, HP, flt=lambda p: p["name"] in ("Gelenkplatte",) or p["name"].startswith("Gabelfuss"), label="Gelenkplatte von oben, 1 : 2,5")
    for j in range(6):
        e = M.EFF_J[j]; w = np.array([-e[1], e[0], 150.0 + M.H_FRAME]); V.label(w[:2] + np.array([0, 12 if e[0] > 60 else -12]), Hd.C7.HX.names[j], fs=4.2, bold=True, color="#C00000")
    W = KZ.axes()["kopf"]; f3 = lambda v: " / ".join(f"{x:+.3f}".replace(".", ",") for x in v)
    rows = [(Hd.C7.HX.names[j], fmt(M.EFF_J[j][0]), fmt(M.EFF_J[j][1]), fmt(M.H_FRAME), f3(np.asarray(Hd.C7.AXE[j], float) / np.linalg.norm(Hd.C7.AXE[j])), f3(W[j]["achse2"])) for j in range(6)]
    y = s.table(288, 150, (10, 11, 11, 8, 39, 39), rows, header=("Gelenk", "x_k", "y_k", "z_k", "Mittelachse (zum Arm)", "Achse 2 (Lager im Gabelfuß)"), fs=3.3, rh=4.0, align=("left", "right", "right", "right", "left", "left"))
    s.note(288, y - 5, ["Kreuzgelenke: Gabelfuß (7075) mit 3 mm Fuß auf der CFK-Platte geklebt, 2 x M3 x 10 von unten;", "Wangen in Richtung der Mittelachse geneigt (20 … 31°), 6 Formen (3 + Spiegelbilder), nach STEP.",
                        "Gebraucht: ±51° um Achse 2, ±46° um die Kreuzachse; Anschläge 74° / 60°.", "INDX: Bondtech-Referenzmodell 1.19, ohne X-Carriage – der Träger ersetzt es", "(Lochbild 4 x M3: y_k ∓19 / z_k 23,5; −20 / 56,5; +20 / 59).",
                        "Kühlung: Bondtech-CPAP-Kanäle; INDX-Oberkante 152,5 → 5,5 Luft unter dem Flansch (158)."], fs=3.6, lh=3.2)
    return s
def blatt4(P, PF, A):
    s = Sheet("Fertigungsteile Kopf – CFK-Platten, Gabelfuß", NR + "-04", "1 : 1,5 / 1,5 : 1", 4, TOT, "CFK-Platten gefräst, nur senkrechte Bohrungen, kein Gewinde; Gabelfüße EN AW-7075; Maße im Kopf-System")
    pl = Hd.plate(); b = pl.BoundingBox(); k = 2 / 3.0
    V = view(s, 95, 190, k, "top", ((b.xmin + b.xmax) / 2, 0, 0), b.xlen / 2 + 8, b.ylen / 2 + 8, single(pl, "#4A4A4A")); s.text(22, 272, "Gelenkplatte CFK 7 (1 Stück)", 5.6, bold=True)
    V.dim((b.xmin, b.ymin), (b.xmax, b.ymin), -6, "h"); V.dim((b.xmax, b.ymin), (b.xmax, b.ymax), 6, "v"); V.cross((0, 0), 8); V.label((0, -14), "Düse", fs=3.6); V.cross((60, 0), 6); V.label((60, -12), "Plattenmitte", fs=3.6)
    for j in range(6): V.label(np.array(M.EFF_J[j]) + np.array([0, 10 if M.EFF_J[j][1] > 0 else -10]), Hd.C7.HX.names[j], fs=4.0, bold=True, color="#C00000")
    for (x, y) in Hd.FL_SCR: V.circle((x, y), 3.0, ec="#C00000", lw=0.3)
    V.leader((38, 42), -30, 26, "4 x Ø 4,3 (Träger): x_k 38 / 60, y_k ±42", fs=3.6); V.leader((36, -21), -36, -30, "2 x Ø 3,2 (Schlauchhalter): x_k 36, y_k ±21", fs=3.6); q0 = Hd.feet()[1][1][0]; V.leader((q0[0], q0[1]), 4, 36, "12 x Ø 3,2 (Gabelfüße, je 2)", fs=3.6); V.leader((50, 8), 40, 44, "Fenster 40 x 28 (x_k 16 … 56) für CPAP und Kabel;\nFenster 40 x 60 (x_k 88 … 128) Erleichterung", fs=3.6)
    Vv = view(s, 95, 84, k, "front", ((b.xmin + b.xmax) / 2, 0, Hd.Z_PT - 3.5), b.xlen / 2 + 8, 14, single(pl, "#4A4A4A")); Vv.dim((b.xmax, Hd.Z_PB), (b.xmax, Hd.Z_PT), 6, "v", text="7")
    s.note(22, 60, ["CFK-Platte 7 mm Vollmaterial, quasiisotrop (0 / 90 / ±45), Kontur und Fenster nach STEP (DXF), Fräserradius ≤ 1,5 in den Innenecken.", "Oberseite 14 unter der Gelenkebene (z_k 171). Lage der 12 Fußbohrungen aus dem STEP; Füße mit 2K-Epoxid kleben, dann verschrauben."], fs=3.7, lh=3.2)
    ca = Hd.carrier(); Vf, Vt, Vr = part3(s, ca, 248, 204, 0.55, "Träger aus 5 CFK-Platten (verklebt), 1 : 1,8", "#4A4A4A", (Hd.X_PAD, 72, -50, 50, 18.5, Hd.Z_PB), gap=12, views=("front", "top", "right"))
    Vr.leader((-19, 23.5), -14, -16, "4 x Ø 3,4 (INDX M3)", fs=3.5); Vt.leader((38, 42), 14, 12, "4 x Ø 4,3", fs=3.5); Vf.dim((Hd.X_PAD, 18.5), (Hd.X_PAD + 5, 18.5), -12, "h", text="5")
    s.note(232, 60, ["Träger: Anschraubplatte 5 (oben ausgespart für den Extrudermotor), 2 Wangen 6 bei y_k ±26 … 32, Rückwand 5,", "Flanschplatte 6 unter der Gelenkplatte, nach vorn offen für CPAP / Kabel. Zapfen 10 breit, Schlitze mit Freistich;", "kleben mit 2K-Epoxid (z. B. 3M DP490) im Winkel. Einzelplatten als eigene Körper im STEP."], fs=3.7, lh=3.2)
    gf = single(Hd.feet()[0][0], "#8FB0E0", True); bb = Hd.feet()[0][0].BoundingBox(); cg = ((bb.xmin + bb.xmax) / 2, (bb.ymin + bb.ymax) / 2, (bb.zmin + bb.zmax) / 2)
    view(s, 372, 232, 1.5, "top", cg, bb.xlen / 2 + 2, bb.ylen / 2 + 2, gf); Vg = view(s, 372, 178, 1.5, "front", cg, bb.xlen / 2 + 2, bb.zlen / 2 + 2, gf); s.text(340, 262, "Gabelfuß A1, 1,5 : 1", 5.6, bold=True)
    Vg.dim((bb.xmax, Hd.Z_PT), (bb.xmax, Hd.Z_PT + KZ.T_FOOT), 5, "v", text="3"); s.note(338, 150, ["6 Gabelfüße: A1 / B2, A2 / B1,", "C1 / C2 je spiegelbildlich.", "2 x Ø 7 H7 fluchtend (Achse 2),", "2 x M3 im Fuß, Fuß eben 0,02."], fs=3.4, lh=3.4)
    return s
def blatt5(P, PF, A):
    s = Sheet("Arm mit Kreuzgelenken", NR + "-05", "2 : 1 / 1 : 2", 5, TOT, "6 Arme gleich; Gelenkmitte – Gelenkmitte 570,0 ±0,05 (alle 6 auf einer Lehre verkleben)")
    R = KZ.ring; arm = [dict(name="t", shape=KZ.tube(Hd.L_TUBE).moved(N.loc(t=(0, 0, KZ.Z_END))), col="#2A2A2A", alpha=1.0)]
    one = [("ag", KZ.armgabel(), "#8FB0E0"), ("kr", KZ.kreuz(), "#BFC2C7"), ("az", KZ.armzapfen(), "#9AA0A8"), ("l1", R(5.0, 11.0, 5.0, (0, 0, 21.0)), "#E0B050"), ("l2", R(5.0, 11.0, 5.0, (0, 0, 28.0)), "#E0B050"),
           ("da", R(9.6, 11.0, 2.0, (0, 0, 24.5)), "#7A7F87"), ("di", R(5.0, 6.6, 2.0, (0, 0, 24.5)), "#7A7F87"), ("sr", R(9.2, 11.6, 1.0, (0, 0, 31.05)), "#3A3A3A"), ("gg", KZ.grundgabel(), "#C8D4E8")]
    for sg in (-1, 1): one += [("mx", R(4.0, 7.0, 2.5, (sg * 7.45, 0, 0), (1, 0, 0)), "#E0B050"), ("my", R(4.0, 7.0, 2.5, (0, sg * 5.95, 0), (0, 1, 0)), "#E0B050")]
    for o, flip in ((0.0, False), (Hd.ARM_L, True)):
        Rm = np.diag([1.0, -1.0, -1.0]) if flip else np.eye(3)
        for nm, sh, col in one: arm.append(dict(name=nm, shape=sh.moved(N.loc(Rm, (0, 0, o))), col=col, alpha=1.0))
    V = view(s, 210, 244, 0.5, PM((0, 0, 1), (1, 0, 0)), (0, 0, Hd.ARM_L / 2), 320, 24, arm, label="Arm komplett mit beiden Gelenken, 1 : 2")
    V.dim((0, -12), (Hd.ARM_L, -12), -8, "h", text="570 (Gelenkmitte – Gelenkmitte)"); V.dim((KZ.Z_END, 10), (Hd.ARM_L - KZ.Z_END, 10), 6, "h", text=f"{Hd.L_TUBE:.0f} CFK-Rohr 10 x 8")
    V = view(s, 100, 150, 2.0, PM((0, 0, 1), (1, 0, 0)), (0, 0, 13), (-24, 36), 20, arm, clip=0.0); s.text(22, 200, "Gelenk im Schnitt (Ebene der Achse 2), 2 : 1", 6.2, bold=True)
    V.dim((0, 9), (KZ.Z_END, 9), 16, "h", text="34 (Gelenkmitte → Rohr)"); V.dim((-KZ.CE, -10), (0, -10), -12, "h", text="13 (Anlage)"); V.dim((KZ.Z_END, 6), (KZ.Z_END + 10, 6), 8, "h", text="10 (Zapfen Ø 8, verklebt)")
    V.leader((21, 4.5), -6, -38, "2 x 685-2Z + Distanzringe,\nSicherungsring DIN 472-11", fs=3.7); V.leader((0, 7.4), 36, 20, "4 x MR74-2Z in den Wangen\n(gefügt, Loctite 648)", fs=3.7); V.leader((-15.5, 0), -8, -30, "Zapfen Ø 7 h7,\nM4 von hinten", fs=3.7)
    V.leader((17.2, 0), 44, -40, "M3 x 6 + Scheibe hält den\nArmzapfen (Zug im Arm)", fs=3.7)
    Vf, Vt, Vr = part3(s, KZ.armgabel(), 236, 168, 1.6, "Armgabel (12 Stück), 1,6 : 1", "#8FB0E0", (-7.0, 7.0, -7.5, 7.5, -4.2, 32.0), gap=10)
    Vr.leader((0, 0), 16, -22, "Ø 7 H7", fs=3.5); Vf.leader((0, 28), 14, 12, "Ø 11 H7 x 13,5,\nNut 11,6 x 1,1", fs=3.5)
    Vf, Vt, Vr = part3(s, KZ.grundgabel(), 316, 176, 1.6, "Grundgabel (6 Stück, Wagen)", "#C8D4E8", (-9.0, 9.0, -4.2, 4.2, -18.0, 4.2), gap=10)
    Vf.leader((0, -16), 10, -14, "Ø 7 h7 x 5, M4 x 7", fs=3.5); Vf.leader((-7, -13), -12, -16, "Ø 2 H7 (Stift)", fs=3.5)
    Vf, Vt, Vr = part3(s, KZ.kreuz(), 300, 98, 1.6, "Kreuzstück (12 Stück), 1,6 : 1", "#BFC2C7", (-8.9, 8.9, -7.4, 7.4, -3.5, 3.5), gap=8)
    s.note(22, 92, ["Gelenkprinzip: Kreuzgelenk mit Kugellagern. Achse 2 liegt fest in der Grundgabel (Wagen) bzw. im Gabelfuß (Kopf), Achse 1 im Kreuzstück; der Arm dreht zusätzlich in sich (2 x 685-2Z in der Armgabel).",
                    "Damit ist das Gelenk formschlüssig in Zug und Druck (Armkraft bis 41 N Zug / 35 N Druck bei 10 m/s²); die Magnetkugelgelenke von v12 hielten nur etwa 7 N.",
                    "Gebraucht: Kopf ±51° / ±46°, Wagen ±37° / ±35°; Anschläge 74° (Achse 2) und 60° (Kreuzachse). Kreuzstück aus einem Stück mit 4 Zapfen Ø 4 h6; Lager von außen in die Wangen, dann fügen.",
                    "Zusammenbau Arm: Lager, Distanzringe, Lager, Sicherungsring in die Armgabel; Armzapfen einschieben, von der Gabelseite M3 x 6 + Scheibe (mittelfest sichern); Kreuzstück einschwenken, 4 x MR74 setzen.",
                    "Rohr und Armzapfen mit Epoxid (≥ 120 °C) auf einer Lehre mit zwei Gelenkaufnahmen im Abstand 570,0 verkleben – alle 6 Arme auf derselben Lehre. Je Arm: 2 Armgabeln, 2 Kreuzstücke, 2 Armzapfen, 8 x MR74, 4 x 685."], "Hinweise", fs=3.7, lh=3.3)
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
    s.table(14, 284, (7, 9, 110, 110, 70, 80), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.3, rh=3.9, align=("right", "right", "left", "left", "left", "left"))
    return s

SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7]
if __name__ == "__main__":
    A = Hd.build("ref"); P = A.parts; PF = F.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG2_Kopf_Wagen_Docks_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg2_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, A).save(pdf, os.path.join(F.OUT, f"bg2_blatt{i}.png")); print("Blatt", i)
    print(fn)
