"""D5X-TC v12 - Zeichnungssatz Baugruppe 4b (Kammer, Tuer, Klappe).   D5X_VAR=v12 python3 -m v12.sheets_bg4b"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, chamber12 as K, spool12 as S, norm12 as N, dwg12 as D
from .dwg12 import view, PM, single
from .sheets_bg1 import part3

TOT = 5; VARN = "A" if K.SIDE_CLEAR else "B"; VART = "Variante A – Seiten unten klar (Doppelscheibe)" if K.SIDE_CLEAR else "Variante B – Seiten unten Blech, gedämmt"; NR = "D5X-12-BG4b-" + VARN; CI, CO = "#C9D3E0", "#AEB7C2"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 4b: Kammer, Tür, Klappe  |  " + VART, **k)
def zr(p): b = p["shape"].BoundingBox(); return b.zmin, b.zmax
def f1(v): return f"{v:.1f}".replace(".", ",")
def blatt1(P, G):
    s = Sheet("Kammer – Übersicht und Wandaufbau", NR + "-01", "1 : 10 / 1 : 8 / 1 : 1", 1, TOT, "Wand 44: Innenblech 2 – Profil / Steinwolle 40 – Außenblech 2; Tür und Klappe: PC 6 auf Silikondichtung")
    V = view(s, 78, 152, 0.1, "front", (0, 0, 490), 570, (-950, 950), P + G, label="Ansicht von vorn, 1 : 10")
    for z, t in ((K.Z_FL, "OK Boden −290"), (480, "Türsturz 480 / 520"), (785, "Holm 785 / 825"), (1060, "Ring 1060 / 1100"), (K.Z_CE, "UK Decke 1343")): V.zlevel(z, -560, 560, t, fs=3.3)
    V.dim((K.PX0, -325), (K.PX1, -325), -16, "h", text="Scheiben 1031"); V.dim((-469, 100), (469, 100), 4, "h", text="lichte Öffnung 934")
    V.leader((K.X_GR, 100), -30, -22, "Bügelgriff 96", fs=3.4); V.leader((-509, 350), -8, 30, "4 Scharniere am\nlinken Pfosten", fs=3.4); V.leader((K.X_MG, 420), 4, 34, "4 Magnethalter am\nrechten Pfosten", fs=3.4)
    V.leader((430, 940), 16, 20, "Füllfeld neben der\nSpuleneinheit", fs=3.4); V.leader((-330, 1300), 20, 26, "festes Feld über Ring 1080", fs=3.4); V.leader((100, K.DISP[3]), 60, 30, "Display 13,3 Zoll\noben mittig", fs=3.4); V.leader((300, 650), 32, -6, "Zugriffsklappe (Tools)", fs=3.4)
    cut = [p for p in P + G if zr(p)[0] < 200 < zr(p)[1] and not p["name"].startswith(("Scheibe", "Dichtung"))]
    V = view(s, 262, 212, 0.125, "top", (0, 15, 0), 560, (-520, 500), cut, label="Schnitt z = 200 von oben, 1 : 8")
    V.dim((-K.FR[0], K.FR[1]), (K.FR[0], K.FR[1]), -10, "h", text=f"innen {f1(2 * K.FR[0])}"); V.dim((-K.RR[0], K.RR[1]), (K.RR[0], K.RR[1]), 8, "h", text=f"innen {f1(2 * K.RR[0])}")
    V.dim((540, K.FR[1]), (540, K.RR[1]), 6, "v", text=f"innen {f1(K.RR[1] - K.FR[1])}")
    V.leader((60, K.RR[1] + 22), 40, 12, "Rückwand: Innenblech 2 /\nSteinwolle 40 / Außenblech 2", fs=3.4); V.leader((390, 0), 14, -30, "Seitenwand 12,5°\n(gleicher Aufbau)", fs=3.4)
    V.leader((0, 408), -46, -16, "Turm C", fs=3.4); V.leader((104, K.RR[1] - 15), 10, -30, "Kabelschacht 36 x 30\n(BG 5)", fs=3.4)
    V.leader((-430, 0), -16, -30, ("Seitenfeld klar: PC 4 / Luft 31 / PC 5" if K.SIDE_CLEAR else "Seitenfeld: Blech 2 /\nSteinwolle 40 / Blech 2"), fs=3.4)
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
    V = fl(78, K.innenblech("R"), CI, 480, 870, (L / 2, zc, 0), "Innenblech rechts")
    V.dim((0.5, K.Z_FL), (L - 8, K.Z_FL), -8, "h", text=f1(L - 8.5)); V.dim((0.5, K.Z_FL), (0.5, K.Z_IT), -8, "v", text=f1(K.Z_IT - K.Z_FL))
    for z in (F.RINGS[0], F.RINGS[1], K.Z_TS): V.dim((L - 8, K.Z_FL), (L - 8, z), 6 + 5 * (z > 600) + 5 * (z > 1200), "v", text=f1(z - K.Z_FL))
    V.dim((0.5, K.Z_IT), (us[0], K.Z_IT), 4, "h", text=f1(us[0] - 0.5)); V.leader((K.anchor_u("R"), F.RINGS[0] + 26), 10, -26, "Schlitz 144 x 14\n(Turmankerplatte)", fs=3.3)
    V.leader((L - 20, F.RINGS[1]), -14, 24, "Ausschnitt 28 x 124\n(Eckverbinder)", fs=3.3); V.leader((us[1], F.RINGS[0]), -6, -40, "12 x Ø 5,5", fs=3.3)
    Lh = K.WALL["H"]["L"]; uh = K.wall_u("H")
    V = fl(173, K.innenblech("H"), CI, 300, 870, (Lh / 2, zc, 0), "Innenblech hinten")
    V.dim((3, K.Z_FL), (Lh - 3, K.Z_FL), -8, "h", text=f1(Lh - 6)); V.dim((3, K.Z_IT), (min(uh), K.Z_IT), 4, "h", text=f1(min(uh) - 3)); V.leader((Lh / 2, F.RINGS[0] + 23), 8, -24, "Schlitz 84 x 8\n(Turmanker C)", fs=3.3)
    zo = (K.Z_BS - 15 + K.Z_IT + 1) / 2
    V = fl(257, K.aussenblech("R"), CO, 480, 890, ((m0 + m1) / 2, zo, 0), "Außenblech rechts")
    V.dim((m0 + 16, K.Z_BS - 15), (m1 - 16, K.Z_BS - 15), -8, "h", text=f1(m1 - m0 - 32)); V.dim((m0 + 16, K.Z_BS - 15), (m0 + 16, K.Z_IT + 1), -8, "v", text=f1(K.Z_IT + 16 - K.Z_BS))
    for z in (K.Z_BS, F.RINGS[0], F.RINGS[1], K.Z_TS): V.dim((m1 - 16, K.Z_BS - 15), (m1 - 16, z), 4 + 5 * (z > 0) + 5 * (z > 600) + 5 * (z > 1200), "v", text=f1(z - K.Z_BS + 15))
    V.leader((m0 + 40, F.Z_FLOOR - 10), 12, 20, "4 Eckausschnitte 40 x 37\n(Laschen der Eckverbinder 80)", fs=3.3)
    V = fl(349, K.aussenblech("H"), CO, 330, 890, (Lh / 2, zo, 0), "Außenblech hinten")
    V.dim((-40, K.Z_BS - 15), (Lh + 40, K.Z_BS - 15), -8, "h", text=f1(Lh + 80)); V.leader((uh[1], F.RINGS[1]), 8, 30, "16 x Ø 5,5", fs=3.3)
    V = view(s, 388, 222, 0.1, "top", (K.vx(430), 930, 0), 50, 150, single(K.fuell_innen(1), CI, fine=False), label="Füllblech innen"); V.dim((K.vx(K.X_UNIT), 787), (K.vx(K.XI), 787), -6, "h", text="71"); V.dim((K.vx(K.XI), 787), (K.vx(K.XI), 1061), 5, "v", text="274")
    V = view(s, 388, 160, 0.1, "top", (K.vx(450), 950, 0), 70, 150, single(K.fuell_aussen(1), CO, fine=False), label="Füllblech außen"); V.dim((K.vx(K.X_UNIT), 806), (K.vx(505), 806), -6, "h", text="113"); V.dim((K.vx(505), 806), (K.vx(505), 1100), 5, "v", text="294")
    V = view(s, 300, 272, 0.05, "top", (K.vx(0), 1218, 0), 520, 170, single(K.front_innen(), CI, fine=False), label="Innenblech vorn oben, 1 : 20"); V.dim((K.vx(-K.XI), 1062), (K.vx(K.XI), 1062), -6, "h", text="926 x 313")
    V = view(s, 368, 272, 0.05, "top", (K.vx(0), 1239, 0), 520, 150, single(K.front_aussen(), CO, fine=False), label="Außenblech vorn oben, 1 : 20"); V.dim((K.vx(-505), 1102), (K.vx(505), 1102), -6, "h", text="1010 x 274")
    s.note(22, 52, [f"Schrauben-Raster entlang der Wand (ab Blechkante, mm) – Innenblech rechts: {', '.join(f1(u - 0.5) for u in us)};  hinten: {', '.join(f1(u - 3) for u in sorted(uh))};  Außenblech rechts: {', '.join(f1(u - m0 - 16) for u in us)};  hinten: {', '.join(f1(u + 40) for u in sorted(uh))}.",
                    f"Höhen der Lochreihen ab Unterkante – innen: {', '.join(f1(z - K.Z_FL) for z in (F.RINGS[0], F.RINGS[1], K.Z_TS))};  außen: {', '.join(f1(z - K.Z_BS + 15) for z in (K.Z_BS, F.RINGS[0], F.RINGS[1], K.Z_TS))}.  Bodenlasche 15 nach innen gekantet, Ø 4,5 für M4 (Gewinde in der Bodenplatte, Stand C).",
                    f"Rückwand (innen und außen): Abluft Ø {K.D_DUCT:.0f} bei {f1(K.U_DUCT - 3)} ab Blechkante innen, {f1(K.Z_DUCT - K.Z_FL)} über Unterkante; Kabelfenster 36 x 36 (außen 40 x 40) bei {f1(K.CABW[0] + 2 - 3)}, {f1(K.CABW[2] + 2 - K.Z_FL)} über Unterkante; Fenster Kamera K1 63 x 42,5 (außen 62 x 62); je Kammerheizer 4 x Ø 4,5 (110 x 110).",
                    "Außenblech hinten zusätzlich 4 x Ø 9 für den Schaltschrank (±170 um die Mitte, Höhe der Ringe 500 / 1080).  Rechte Seitenwand: Fenster Kamera K2 in Bettmitte (y = 0), z 650.",
                    "Für die Kabelwege (BG 5): obere Wanddurchführung 40 x 50 in der Rückwand (z 1285 … 1335), Ø 6 / Ø 7 für Einnietmuttern M4 / M5, Durchbrüche 24 x 40 in den Innenblechen vorn rechts, Ø 22,3 (Not-Halt) im Füllblech außen rechts.",
                    ("Variante A: Innen- und Außenblech der Seitenwände im unteren Feld mit Fenster (Ecken R 20), dahinter die eingeklebten Scheiben – siehe Blatt 4." if K.SIDE_CLEAR else "Variante B: Seitenwände ohne Fenster, unteres Feld mit Dämmplatte Steinwolle 40 wie die oberen Felder.")], fs=3.5, lh=3.4)
    return s
def blatt3(P, G):
    s = Sheet("Tür, Klappe, Scharnier, Decke", NR + "-03", "1 : 8 / 1 : 1 / 1 : 10", 3, TOT, "Scheiben PC 6 klar; Scharnier und Magnethalter EN AW-6082 gefräst; Deckenblech EN AW-5754, 2 mm")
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
    import cadquery as cq
    box = K.box
    s = Sheet("Kameras, Display, Seitenfelder", NR + "-04", "1 : 1 / 1 : 5 / 1 : 2,5", 4, TOT, "Kamerataschen K1 (Rückwand, Übersicht) und K2 (rechte Wand, Detail Bett); Display 13,3 Zoll; Seitenfeld unten")
    SIDE = D.PM((0, 0, 1), (0, 1, 0)); half = box(0, 80, -80, 80, -80, 80)
    def tasche(x, y, pit, nm, deckel):
        T = K.kamera_teile(pit); pp = []
        wand = [(box(-60, 60, -62, 62, 0, K.T_I).cut(box(-31.5, 31.5, -11, 31.5, -1, 3)), CI), (box(-60, 60, -62, 62, K.T_I + 0.5, K.T_I + K.WD - 0.5).cut(box(-44, 44, -44, 44, 0, 50)), "#E3D7A8"),
                (box(-60, 60, -62, 62, K.T_I + K.WD, K.T_I + K.WD + K.T_O).cut(box(-31, 31, -31, 31, 40, 50)), CO)]
        if deckel: wand.append((box(-45, 45, -45, 45, 44, 46), "#8D97A5"))
        for sh, col in wand + [(T["erker"], "#9FB4CC"), (T["glas"], "#BFE3F0"), (T["rohr"], "#B5B8BD"), (T["hal"], "#3A3A3A"), (T["cam"], "#2E7D4F")]:
            try: pp += single(sh.intersect(half), col)
            except Exception: pass
        V = view(s, x, y, 1.0, SIDE, (0, 0, 0), (-34, 54), (-66, 66), pp, label=f"Kameratasche {nm}, Schnitt in Wandmitte, 1 : 1")
        V.leader((-14, -3), -14, -24, "Sichtscheibe\nBorosilikat 30 x 30 x 2", fs=3.2); V.leader((-24, 20), -12, 26, "Erker Alu 1,5\n24 in die Kammer", fs=3.2)
        V.leader((20, -29), 34, -14, "Taschenrohr\n60 x 60 x 1,5", fs=3.2); V.leader((-6, 27), 64, 26, "Halter PA-CF,\nEinschmelzgewinde\n4 x M2 + 2 x M3", fs=3.2)
        V.dim((0, -62), (K.T_I + K.WD + K.T_O, -62), -6, "h", text="Wand 44"); V.dim((-24, 62), (0, 62), 4, "h", text="24")
        if deckel: V.leader((46, 0), 14, 4, "Deckel 90 x 90\n(4 x M3)", fs=3.2)
        else: V.leader((44, 10), 8, 20, "offen in den\nSchaltschrank", fs=3.2)
        return V
    tasche(66, 196, K.CAM["K1"][3], "K1 (45° nach unten)", False); tasche(196, 196, K.CAM["K2"][3], "K2 (60° nach unten)", True)
    T = K.kamera_teile(45.0); V = view(s, 66, 78, 1.0, "top", (0, 10, 0), 48, 36, single(T["erker"], "#9FB4CC") + single(T["glas"], "#BFE3F0"), label="Erker von der Wandseite, 1 : 1")
    V.dim((-42, -20), (42, -20), -5, "h", text="Flansch 84"); V.dim((-42, -20), (-42, 40), -5, "v", text="60"); V.leader((38, 36), 10, 6, "4 Blindniete 3,2\n(durch Flansch + Innenblech)", fs=3.2)
    dw, dh, dt, dz = K.DISP; um = K.vx(0); w0 = K.T_I + K.WD + K.T_O
    disp = [p for p in P if p["grp"] == "Display" or p["name"] == "Aussenblech_vorn_oben"]
    V = view(s, 318, 205, 0.2, "front", (0, 0, dz), 230, 140, disp, label="Display 13,3 Zoll von vorn, 1 : 5")
    V.dim((-dw / 2, dz - dh / 2), (dw / 2, dz - dh / 2), -10, "h", text=f"Display {dw:.0f} (ANNAHME)"); V.dim((dw / 2, dz - dh / 2), (dw / 2, dz + dh / 2), 12, "v", text=f"{dh:.0f}")
    V.leader((dw / 2 + 9, dz + dh / 2 + 9), 12, 12, "4 x M4 x 8 in\nEinnietmuttern", fs=3.2); V.leader((0, dz), -30, -46, "VESA 100 x 100, 4 x M4 x 6\nvon hinten in das Display", fs=3.2)
    loc_parts = single(K.front_aussen().intersect(box(um, um + 400, 1000, 1500, 0, 100)), CO) + single(K.display_traeger().intersect(box(um, um + 400, 1000, 1500, 0, 100)), "#8D97A5") + single(box(um, um + dw / 2, dz - dh / 2, dz + dh / 2, w0 - 13.0, w0 + 2.0), "#1E1E1E")
    V = view(s, 388, 196, 0.4, SIDE, (um, dz, 30), (-20, 30), 140, loc_parts); s.text(366, 258, "Schnitt 1 : 2,5", 5.6, bold=True)
    V.leader((w0 - 6, dz - 85), -30, -6, "Display 15 tief", fs=3.2); V.leader((w0 + 1, dz - dh / 2 - 12), -30, -22, "Blendrahmen 16\nvor dem Außenblech", fs=3.2); V.leader((w0 - 14, dz - 95), -30, -16, "Trägerwanne Alu 2", fs=3.2)
    if K.SIDE_CLEAR:
        a, b = K.win_u("R"); uc = (a + b) / 2; zc = K.WIN_Z[0]; cutb = box(uc, uc + 100, zc - 60, zc + 60, -10, 60)
        pp = single(K.innenblech("R").intersect(cutb), CI) + single(K.aussenblech("R").intersect(cutb), CO) + single(K.scheibe_seite("R", True).intersect(cutb), "#BFE3F0") + single(K.scheibe_seite("R", False).intersect(cutb), "#BFE3F0")
        V = view(s, 190, 78, 1.0, SIDE, (uc, zc, 0), (-12, 56), (-40, 40), pp, label="Seitenfeld Variante A, Schnitt Fensterunterkante, 1 : 1")
        V.leader((4, zc + 20), -8, 16, "PC 4 innen,\neingeklebt", fs=3.2); V.leader((39.5, zc + 20), 12, 16, "PC 5 außen,\neingeklebt", fs=3.2); V.dim((6, zc + 34), (37, zc + 34), 4, "h", text="Luft 31"); V.dim((44, zc - 15), (44, zc), 6, "v", text="15")
        s.note(262, 112, [f"Fenster je Seitenwand {b - a:.0f} x {K.WIN_Z[1] - K.WIN_Z[0]:.0f} (Ecken R 20), z {K.WIN_Z[0]:.0f} … {K.WIN_Z[1]:.0f}.", f"Scheiben {b - a + 30:.0f} x {K.WIN_Z[1] - K.WIN_Z[0] + 30:.0f}, 15 Überdeckung, mit Hochtemperatur-Silikon",
                         "hinter die Bleche geklebt; innen PC 4 (bis 115 °C), außen PC 5.", "Die Doppelscheibe dämmt schlechter als 40 Steinwolle – für", "hohe Kammertemperaturen (ab etwa 70 °C) ist Variante B günstiger."], "Seitenfeld Variante A", fs=3.3, lh=3.3)
    else:
        s.note(196, 96, ["Variante B: Seitenwände im unteren Feld wie oben – Innenblech 2, Steinwolle 40, Außenblech 2,", "ohne Fenster. Einblick nur durch Tür und Klappe (PC 6 klar) und über die beiden Kameras."], "Seitenfeld Variante B", fs=3.3, lh=3.3)
    s.note(22, 30, ["Kamera K1: Raspberry Pi Camera Module 3 Wide an der Rückwand (x +150, z 900) – Übersicht über Bett, Kopf und Docks; Flachbandkabel direkt in den Schaltschrank zum Pi.",
                    "Kamera K2: Camera Module 3 (Standard) in der rechten Seitenwand (y 0, z 650), 60° nach unten – Detailbild der Druckfläche für die Fehlererkennung; Flachbandkabel 1 m außen in einer flachen Abdeckung 24 x 6 zum Schaltschrank (BG 5).",
                    "Beide Kameras sitzen außerhalb der heißen Kammer hinter Glas (Kamera bis 50 °C zugelassen) und werden von der Schrank- bzw. Raumluft gekühlt."], "Hinweise", fs=3.4, lh=3.3)
    return s
def blatt5(P, G):
    s = Sheet("Stückliste Baugruppe 4b", NR + "-05", "–", 5, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:78], (k[1] or k[2])[:60], k[3][:46], k[4][:34]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 124, 100, 82, 66), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.5, rh=4.7, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5]
if __name__ == "__main__":
    P = K.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    G = [dict(p, col="#D8DBDF") for p in F.build().parts + S.build().parts] if 1 in sel else []
    fn = os.path.join(F.OUT, f"D5X-TC_v12_BG4b_Kammer_Variante_{VARN}_Zeichnungen.pdf" if len(sel) == TOT else f"bg4b{VARN}_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, G).save(pdf, os.path.join(F.OUT, f"bg4b{VARN}_blatt{i}.png")); print("Blatt", i)
    print(fn)
