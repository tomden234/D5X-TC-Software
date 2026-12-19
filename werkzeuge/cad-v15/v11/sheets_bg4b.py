"""D5X-TC v11 - Zeichnungssatz Baugruppe 4b (Kammer, Tuer, Klappe).   D5X_VAR=v11 python3 -m v11.sheets_bg4b"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, chamber11 as K, spool11 as S, norm11 as N, dwg11 as D
from .dwg11 import view, PM, single
from .sheets_bg1 import part3

TOT = 4; NR = "D5X-11-BG4b"; CI, CO = "#C9D3E0", "#AEB7C2"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Baugruppe 4b: Kammer, Tür und Zugriffsklappe", **k)
def zr(p): b = p["shape"].BoundingBox(); return b.zmin, b.zmax
def f1(v): return f"{v:.1f}".replace(".", ",")
def blatt1(P, G):
    s = Sheet("Kammer – Übersicht und Wandaufbau", NR + "-01", "1 : 10 / 1 : 8 / 1 : 1", 1, TOT, "Wand 44: Innenblech 2 – Profil / Steinwolle 40 – Außenblech 2; Tür und Klappe: PC 6 auf Silikondichtung")
    V = view(s, 78, 152, 0.1, "front", (0, 0, 490), 570, (-950, 950), P + G, label="Ansicht von vorn, 1 : 10")
    for z, t in ((K.Z_FL, "OK Boden −290"), (480, "Türsturz 480 / 520"), (785, "Holm 785 / 825"), (1060, "Ring 1060 / 1100"), (K.Z_CE, "UK Decke 1343")): V.zlevel(z, -560, 560, t, fs=3.3)
    V.dim((K.PX0, -325), (K.PX1, -325), -16, "h", text="Scheiben 1031"); V.dim((-469, 100), (469, 100), 4, "h", text="lichte Öffnung 934")
    V.leader((K.X_GR, 100), -30, -22, "Bügelgriff 96", fs=3.4); V.leader((-509, 350), -8, 30, "4 Scharniere am\nlinken Pfosten", fs=3.4); V.leader((K.X_MG, 420), 4, 34, "4 Magnethalter am\nrechten Pfosten", fs=3.4)
    V.leader((430, 940), 16, 20, "Füllfeld neben der\nSpuleneinheit", fs=3.4); V.leader((0, 1240), 40, 26, "festes Feld über Ring 1080", fs=3.4); V.leader((0, 650), -40, -18, "Zugriffsklappe (Tools)", fs=3.4)
    cut = [p for p in P + G if zr(p)[0] < 200 < zr(p)[1] and not p["name"].startswith(("Scheibe", "Dichtung"))]
    V = view(s, 262, 212, 0.125, "top", (0, 15, 0), 560, (-520, 500), cut, label="Schnitt z = 200 von oben, 1 : 8")
    V.dim((-K.FR[0], K.FR[1]), (K.FR[0], K.FR[1]), -10, "h", text=f"innen {f1(2 * K.FR[0])}"); V.dim((-K.RR[0], K.RR[1]), (K.RR[0], K.RR[1]), 8, "h", text=f"innen {f1(2 * K.RR[0])}")
    V.dim((540, K.FR[1]), (540, K.RR[1]), 6, "v", text=f"innen {f1(K.RR[1] - K.FR[1])}")
    V.leader((60, K.RR[1] + 22), 40, 12, "Rückwand: Innenblech 2 /\nSteinwolle 40 / Außenblech 2", fs=3.4); V.leader((390, 0), 14, -30, "Seitenwand 12,5°\n(gleicher Aufbau)", fs=3.4)
    V.leader((0, 408), -46, -16, "Turm C", fs=3.4)
    hz = K.LEAF["Tuer"][2][1]; det = lambda z: [p for p in P + G if zr(p)[0] < z < zr(p)[1]]
    V = view(s, 232, 82, 1.0, "top", (-492, -452, 0), (-30, 38), (-32, 36), det(hz + 10), label="Scharnier (Schnitt über der Achsmitte), 1 : 1")
    V.dim((-507, K.Y_FF), (-467, K.Y_FF), 34, "h", text="Pfosten 40"); V.dim((-467, K.Y_PO), (-467, K.Y_PI), 14, "v", text="PC 6"); V.dim((-467, K.Y_PI), (-467, K.Y_FF), 24, "v", text="2")
    V.leader((K.XH, K.YH), -6, -16, "Achse Ø 4", fs=3.4); V.leader((-490, K.Y_PO - 3), 16, -12, "M5 x 12 von innen\n(gesenkt)", fs=3.4); V.leader((-509, -443.5), -8, 14, "2 x M8\nin die Nut", fs=3.4)
    mz = K.LEAF["Tuer"][4][1]
    V = view(s, 340, 82, 1.0, "top", (500, -452, 0), (-36, 32), (-32, 36), det(mz + 1), label="Magnethalter, 1 : 1")
    V.leader((K.X_MG, K.Y_FF + 2), 6, -18, "Topfmagnet Ø 16 /\nHaftscheibe an der Scheibe", fs=3.4); V.leader((509, -443.5), 8, 16, "M8 in die Nut", fs=3.4)
    s.note(22, 284, ["Innenbleche sitzen auf den Innenflächen der Profile (M5 in Nutensteine der Ringe 500 / 1080 und des Kopfrahmens), unten mit Lasche auf der Bodenplatte (M4).",
                     "Die Ecken an den Pfosten (Eckverbinder) bleiben ohne Dämmplatte. Tür und Klappe öffnen nach links, 4 Topfmagnete halten sie auf der Dichtung."], fs=3.6, lh=3.2)
    return s
def blatt2(P, G):
    s = Sheet("Kammer – Blechteile Wände", NR + "-02", "1 : 10 / 1 : 20", 2, TOT, "EN AW-5754 H22, 2 mm, Laserteile; Maße ab Blechkante; links = rechts gespiegelt")
    def fl(x, base, col, hu, hv, ref, lab):
        return view(s, x - 12, 160, 0.1, "top", ref, hu, hv, single(base, col, fine=False), label=lab)
    L = K.WALL["R"]["L"]; m0, m1 = K.member("R"); us = K.wall_u("R"); zc = (K.Z_FL + K.Z_IT) / 2
    V = fl(68, K.innenblech("R"), CI, 480, 870, (L / 2, zc, 0), "Innenblech rechts")
    V.dim((0.5, K.Z_FL), (L - 8, K.Z_FL), -8, "h", text=f1(L - 8.5)); V.dim((0.5, K.Z_FL), (0.5, K.Z_IT), -8, "v", text=f1(K.Z_IT - K.Z_FL))
    for z in (F.RINGS[0], F.RINGS[1], K.Z_TS): V.dim((L - 8, K.Z_FL), (L - 8, z), 6 + 5 * (z > 600) + 5 * (z > 1200), "v", text=f1(z - K.Z_FL))
    V.dim((0.5, K.Z_IT), (us[0], K.Z_IT), 4, "h", text=f1(us[0] - 0.5)); V.leader((K.anchor_u("R"), F.RINGS[0] + 26), 10, -26, "Schlitz 144 x 14\n(Turmankerplatte)", fs=3.3)
    V.leader((L - 20, F.RINGS[1]), -14, 24, "Ausschnitt 28 x 124\n(Eckverbinder)", fs=3.3); V.leader((us[1], F.RINGS[0]), -6, -40, "12 x Ø 5,5", fs=3.3)
    Lh = K.WALL["H"]["L"]; uh = K.wall_u("H")
    V = fl(160, K.innenblech("H"), CI, 300, 870, (Lh / 2, zc, 0), "Innenblech hinten")
    V.dim((3, K.Z_FL), (Lh - 3, K.Z_FL), -8, "h", text=f1(Lh - 6)); V.dim((3, K.Z_IT), (min(uh), K.Z_IT), 4, "h", text=f1(min(uh) - 3)); V.leader((Lh / 2, F.RINGS[0] + 23), 8, -24, "Schlitz 84 x 8\n(Turmanker C)", fs=3.3)
    zo = (K.Z_BS - 15 + K.Z_IT + 1) / 2
    V = fl(248, K.aussenblech("R"), CO, 480, 890, ((m0 + m1) / 2, zo, 0), "Außenblech rechts")
    V.dim((m0 + 16, K.Z_BS - 15), (m1 - 16, K.Z_BS - 15), -8, "h", text=f1(m1 - m0 - 32)); V.dim((m0 + 16, K.Z_BS - 15), (m0 + 16, K.Z_IT + 1), -8, "v", text=f1(K.Z_IT + 16 - K.Z_BS))
    for z in (K.Z_BS, F.RINGS[0], F.RINGS[1], K.Z_TS): V.dim((m1 - 16, K.Z_BS - 15), (m1 - 16, z), 4 + 5 * (z > 0) + 5 * (z > 600) + 5 * (z > 1200), "v", text=f1(z - K.Z_BS + 15))
    V.leader((m0 + 40, F.Z_FLOOR - 10), 12, 20, "4 Eckausschnitte 40 x 37\n(Laschen der Eckverbinder 80)", fs=3.3)
    V = fl(338, K.aussenblech("H"), CO, 330, 890, (Lh / 2, zo, 0), "Außenblech hinten")
    V.dim((-40, K.Z_BS - 15), (Lh + 40, K.Z_BS - 15), -8, "h", text=f1(Lh + 80)); V.leader((uh[1], F.RINGS[1]), 8, 30, "16 x Ø 5,5", fs=3.3)
    V = view(s, 376, 236, 0.1, "top", (K.vx(430), 930, 0), 50, 150, single(K.fuell_innen(1), CI, fine=False), label="Füllblech innen"); V.dim((K.vx(K.X_UNIT), 787), (K.vx(K.XI), 787), -6, "h", text="71"); V.dim((K.vx(K.XI), 787), (K.vx(K.XI), 1061), 5, "v", text="274")
    V = view(s, 376, 180, 0.1, "top", (K.vx(450), 950, 0), 70, 150, single(K.fuell_aussen(1), CO, fine=False), label="Füllblech außen"); V.dim((K.vx(K.X_UNIT), 806), (K.vx(505), 806), -6, "h", text="113"); V.dim((K.vx(505), 806), (K.vx(505), 1100), 5, "v", text="294")
    V = view(s, 376, 118, 0.05, "top", (K.vx(0), 1218, 0), 520, 170, single(K.front_innen(), CI, fine=False), label="Innenblech vorn oben, 1 : 20"); V.dim((K.vx(-K.XI), 1062), (K.vx(K.XI), 1062), -6, "h", text="926 x 313")
    V = view(s, 376, 82, 0.05, "top", (K.vx(0), 1239, 0), 520, 150, single(K.front_aussen(), CO, fine=False), label="Außenblech vorn oben, 1 : 20"); V.dim((K.vx(-505), 1102), (K.vx(505), 1102), -6, "h", text="1010 x 274")
    s.note(22, 52, [f"Schrauben-Raster entlang der Wand (ab Blechkante, mm) – Innenblech rechts: {', '.join(f1(u - 0.5) for u in us)};  hinten: {', '.join(f1(u - 3) for u in sorted(uh))};  Außenblech rechts: {', '.join(f1(u - m0 - 16) for u in us)};  hinten: {', '.join(f1(u + 40) for u in sorted(uh))}.",
                    f"Höhen der Lochreihen ab Unterkante – innen: {', '.join(f1(z - K.Z_FL) for z in (F.RINGS[0], F.RINGS[1], K.Z_TS))};  außen: {', '.join(f1(z - K.Z_BS + 15) for z in (K.Z_BS, F.RINGS[0], F.RINGS[1], K.Z_TS))}.  Bodenlasche 15 nach innen gekantet, Ø 4,5 für M4 (Gewinde in der Bodenplatte, Stand C).",
                    f"Innenblech links zusätzlich Ø {K.D_DUCT:.0f} für die Abluft: {K.U_DUCT:.0f} ab Hinterkante der Wand, {f1(K.Z_DUCT - K.Z_FL)} über Unterkante (ebenso im Außenblech links).",
                    "Außenblech rechts zusätzlich 4 x Ø 9 für die E-Box (360 / 668 ab Wandanfang, Höhe der Ringe 500 / 1080), Außenblech links 2 x Ø 9 für den Filter (190 / 410 ab Hinterkante, Ring 1080)."], fs=3.5, lh=3.4)
    return s
def blatt3(P, G):
    s = Sheet("Tür, Klappe, Scharnier, Decke", NR + "-03", "1 : 8 / 1 : 1 / 1 : 10", 3, TOT, "Scheiben PC 6 klar; Scharnier und Magnethalter EN AW-6082 (oder PA12-CF gedruckt); Deckenblech EN AW-5754, 2 mm")
    z0, z1, zh, zg, zm = K.LEAF["Tuer"]
    V = view(s, 86, 206, 0.125, "front", ((K.PX0 + K.PX1) / 2, 0, (z0 + z1) / 2), 530, 425, single(K.scheibe("Tuer"), "#BFE3F0", fine=False), label="Scheibe Tür, von außen, 1 : 8")
    V.dim((K.PX0, z0), (K.PX1, z0), -7, "h", text=f1(K.PX1 - K.PX0)); V.dim((K.PX0, z0), (K.PX0, z1), -7, "v", text=f1(z1 - z0)); V.dim((K.PX0, z0), (-490, z0), -14, "h", text="15")
    for z in zh: V.dim((K.PX1, z0), (K.PX1, z), 5 + 6 * (z > 0), "v", text=f1(z - z0))
    V.dim((K.X_GR, z1), (K.PX1, z1), 4, "h", text=f1(K.PX1 - K.X_GR)); V.leader((-490, zh[0] + 18), 20, 14, "4 x Ø 5,5, innen gesenkt 90° auf Ø 10,4\n(je Scharnier 2, Abstand 36)", fs=3.3); V.leader((K.X_GR, zg + 48), -24, 14, "2 x Ø 4,5, innen gesenkt auf Ø 8,4\n(Griff, Abstand 96)", fs=3.3)
    z0, z1, zh, zg, zm = K.LEAF["Klappe"]
    V = view(s, 86, 112, 0.125, "front", ((K.PX0 + K.PX1) / 2, 0, (z0 + z1) / 2), 530, 160, single(K.scheibe("Klappe"), "#BFE3F0", fine=False), label="Scheibe Klappe, 1 : 8")
    V.dim((K.PX0, z0), (K.PX0, z1), -7, "v", text=f1(z1 - z0))
    for z in zh: V.dim((K.PX1, z0), (K.PX1, z), 5 + 6 * (z > 600), "v", text=f1(z - z0))
    Vf, Vt, Vr = part3(s, K.scharnier_a(), 196, 236, 1.0, "Scharnierhälfte Pfosten (4), 1 : 1", "#8FB0E0", (-5, 5, -5, 47, -30, 30), gap=10)
    Vr.leader((27, 15), 10, 12, "2 x Ø 9", fs=3.3); Vt.leader((0, 0), -8, -8, "Ø 4 H7", fs=3.3)
    Vf, Vt, Vr = part3(s, K.scharnier_b(), 204, 92, 1.0, "Scharnierhälfte Scheibe (4), 1 : 1", "#8FB0E0", (-5, 38, -7, 5, -30, 30), gap=10)
    Vf.leader((22, 18), 8, 14, "2 x M5", fs=3.3)
    Vf, Vt, Vr = part3(s, K.magnethalter(), 300, 240, 1.0, "Magnethalter (4), 1 : 1", "#8FB0E0", (-9, 10, 0, 35.5, -12, 12), gap=10)
    Vr.leader((15.5, 0), 8, 14, "Ø 9", fs=3.3); Vf.leader((0, 0), 10, -12, "M3", fs=3.3)
    V = view(s, 346, 112, 0.1, "top", (0, 12, 0), 480, (-450, 450), single(K.decke(), CI, fine=False)); s.text(292, 166, "Deckenblech (Wanne), Draufsicht, 1 : 10", 6.2, bold=True)
    V.dim((-K.FR[0], K.FR[1]), (K.FR[0], K.FR[1]), -7, "h", text=f1(2 * K.FR[0])); V.dim((-K.RR[0], K.RR[1]), (K.RR[0], K.RR[1]), 5, "h", text=f1(2 * K.RR[0])); V.dim((K.FR[0], K.FR[1]), (K.FR[0], K.RR[1]), 6, "v", text=f1(K.RR[1] - K.FR[1]))
    V.leader((0, 400), -50, -14, "Turmdurchbruch 116 x 53\n+ 2 Riemenfenster 20 x 16\n(Maße im Turmsystem)", fs=3.3)
    s.note(22, 52, ["Tür und Klappe: Scheibe liegt außen auf der Dichtung (Silikonschaum 10 x 3, auf den Profilflächen), Scharnierachse 5 vor der Scheibeninnenseite und 5 neben dem Pfosten.",
                    "Deckenblech: Boden auf z 1343, Ränder 30 nach oben gekantet, 16 x Ø 5,5 im Rand (gemeinsam mit den Wandblechen in die Nut 1361). Einbau von oben, bevor Antriebsböcke und Kopfplatte montiert werden.",
                    "Dämmung Decke und Boden: Elastomerschaum 19 selbstklebend; Zuschnitt nach STEP."], "Hinweise", fs=3.5, lh=3.3)
    return s
def blatt4(P, G):
    s = Sheet("Stückliste Baugruppe 4b", NR + "-04", "–", 4, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:78], (k[1] or k[2])[:60], k[3][:46], k[4][:34]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 124, 100, 82, 66), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.5, rh=4.7, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4]
if __name__ == "__main__":
    P = K.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    G = [dict(p, col="#D8DBDF") for p in F.build().parts + S.build().parts] if 1 in sel else []
    fn = os.path.join(F.OUT, "D5X-TC_v11_BG4b_Kammer_Zeichnungen.pdf" if len(sel) == TOT else "bg4b_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, G).save(pdf, os.path.join(F.OUT, f"bg4b_blatt{i}.png")); print("Blatt", i)
    print(fn)
