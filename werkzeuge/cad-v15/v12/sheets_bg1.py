"""D5X-TC v12 - Zeichnungssatz Baugruppe 1 (Rahmen und Tuerme).   python3 -m v12.sheets_bg1 [Blattnummern]"""
import os, sys, math
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, norm12 as N, dwg12 as D
from .dwg12 import Sheet, view, PM, single, holes, hole_marks, hole_table, fmt
from v5 import rend5 as R

EZ = np.array([0, 0, 1.0]); TOT = 8; NR = "D5X-12-BG1"
def zin(p, z0, z1):
    b = p["shape"].BoundingBox(); return b.zmax > z0 and b.zmin < z1
def tname(n): return lambda p: (f"_{n}" in p["name"]) and p["grp"] in ("Tuerme", "Antrieb", "Verbinder", "Schrauben") and "Knotenblech" not in p["name"] and "Winkel_" not in p["name"]

def blatt1(P, A):
    s = Sheet("Rahmen und Türme – Übersicht", NR + "-01", "1 : 10", 1, TOT, "Bosch Rexroth 40x40L / 40x80L, Nut 10; gerade Front, Seiten 12,5°; 3 Türme 40x80L auf R 408")
    V = view(s, 72, 140, 0.1, "front", (0, 0, 491), 540, 950, P, label="Ansicht von vorn")
    V.dim((-507, -445), (507, -445), -8, "h"); V.dim((507, -445), (507, 1427), 14, "v"); V.dim((-467, 500), (467, 500), 5, "h", text="934 (Türöffnung)")
    for z, t in ((-445, "Boden"), (-380, "UK Rahmen −380"), (-290, "OK Bodenplatte −290"), (0, "Druckebene z 0"), (500, "Türsturz 500"), (805, "Trägerholm 805"), (1080, "Ring 1080"), (1341, "UK Kopfrahmen 1341"), (1427, "OK Kopfplatte 1427")):
        V.zlevel(z, -530, 545, t, fs=3.6)
    V = view(s, 200, 140, 0.1, "left", (0, 11.75, 491), 500, 950, P, label="Ansicht von links")
    V.dim((463.5, -445), (-487, -445), -8, "h"); V.dim((-487, -380), (-487, 1421), -6, "v", text="Pfosten 1801")
    V.dim((-487, -290), (-487, 1421), -14, "v", text="Türme 1711")
    V = view(s, 330, 222, 0.1, "top", (0, 11.75, 0), 540, 500, P, flt=lambda p: p["name"] != "Kopfplatte" and not p["name"].startswith("Schraube_Kopfplatte") and "oben" not in p["name"], label="Draufsicht ohne Kopfplatte")
    V.dim((-507, -463.5), (507, -463.5), -7, "h"); V.dim((-314, 487), (314, 487), 5, "h"); V.dim((507, -463.5), (507, 487), 22, "v")
    for n in "ABC":
        c = F.tw(n, (0, -F.TOW_SH, 0)); V.label(c[:2] * 0.72, n, fs=6, bold=True, color="#C00000")
    Pm = R.iso(-38, 20); view(s, 345, 104, 1 / 16.0, Pm, (0, 11.75, 491), 780, 1000, P, label="Isometrie")
    s.note(22, 281, ["Koordinaten wie v7 … v10: Ursprung = Mitte Druckfläche, z 0 = Druckebene, Tür bei −y.", "Türme: A 210° (vorn links), B 330° (vorn rechts), C 90° (hinten); Turmprofil auf R 408,",
                     "Anschraubebene der Schienen auf R 380 (unverändert), Wagengelenke auf R 290.", "Alle Profile gerade geschnitten: vorn / hinten Bosch-Winkel 3 842 529 383, Seiten über gedruckte Eckverbinder, dazu Boden- und Kopfplatte."], fs=3.9, lh=3.1)
    return s
def blatt2(P, A):
    s = Sheet("Rahmen – Ringebene 500, Zuschnitt", NR + "-02", "1 : 5", 2, TOT, "Schnitt z 570 nach unten: Türsturz / Ring 500, gedruckte Eckverbinder, Turmanker; Ring 1080 gleich")
    V = view(s, 125, 160, 0.2, "top", (0, 11.75, 0), 550, 510, P, flt=lambda p: zin(p, 430, 570), clip=570.0, label="Schnitt A–A (z 570), Blick nach unten")
    V.dim((-487, -443.5), (487, -443.5), -14, "h", text="974 (Pfostenmitten vorn)"); V.dim((-294, 467), (294, 467), 12, "h", text="588 (Pfostenmitten hinten)")
    V.dim((487, -443.5), (487, 467), 16, "v", text="910,5"); V.dim((-467, -423.5), (467, -423.5), 6, "h", text="934"); V.dim((-274, 447), (274, 447), -6, "h", text="548")
    for n in "ABC":
        c = F.tw(n, (0, -F.TOW_SH, 0)); V.line([(0, 0), c[:2]], lw=0.2, ls=D.DS, color="0.4"); V.label(c[:2] * 0.5, f"R 408 / {F.TOW[n]:.0f}°", fs=3.8, color="0.3")
    V.cross((0, 0), 12); V.label((0, -18), "Maschinenmitte (0 / 0)", fs=3.6)
    a, b, d = F.side_line(1.0); m = (a + b) / 2; V.label(m[:2] + np.array([-34, 0]), "875, gerade geschnitten\n(12,5° zur y-Achse)", fs=3.8, rot=90 - 12.5 + 0)
    rows = []; G = {}
    for p in P:
        if p["bez"].startswith("Strebenprofil"): G.setdefault((p["bez"][14:], p["dim"]), []).append(p["name"])
    for i, ((kind, dim), nm) in enumerate(sorted(G.items(), key=lambda kv: (kv[0][0], -float(kv[0][1].split("=")[1].split(",")[0])))):
        use = ", ".join(sorted({n.rsplit("_", 1)[0] if n[-1] in "LRCAB" or n.endswith(("VR", "VL", "HR", "HL")) else n for n in nm}))
        rows.append((i + 1, kind, len(nm), dim.replace("L = ", "").replace(".", ","), use[:74]))
    y = s.table(248, 280, (7, 14, 8, 62, 68), rows, header=("Pos.", "Profil", "Stück", "Länge / Bearbeitung", "Verwendung"), fs=3.6, rh=4.3, align=("right", "left", "right", "left", "left"))
    s.note(248, y - 6, ["Profile: Bosch Rexroth Strebenprofil 40x40L (3 842 993 120) und 40x80L (3 842 993 130), Nut 10.",
                        "Alle Schnitte rechtwinklig (90°), Zuschnitt ±0,2 – keine Gehrungen.",
                        "Stirngewinde M12: Zentralbohrung Ø 10 auf 25 tief schneiden (Pfosten 1 x, Türme 2 x je Stirnseite).",
                        "Vorn / hinten: Winkel 40x40 an den Pfosten (Grundrahmen oben, Ringe und Kopfrahmen unten).",
                        "Seiten (12,5° schräg): gedruckte Eckverbinder füllen den Keil zwischen Pfosten und Profilende (3,5 … 12,2 mm)",
                        "und verschrauben beide mit M8 in den Nuten: Eckverbinder 40 an den Ringen 500 / 1080 (Laschen oben und unten),",
                        "Eckverbinder 80 an Grund- und Kopfrahmen (Außenlasche). Typ A: vorn rechts / hinten links, Typ B gespiegelt.",
                        "Die Winkel der Wände legen Bodenplatte und Kopfplatte fest (je 5 x M8 in die Nut jedes Seitenprofils)."], "Hinweise", fs=3.9, lh=3.3)
    return s
def blatt3(P, A):
    s = Sheet("Rahmen – Eckverbinder und Turmanker", NR + "-03", "1 : 2", 3, TOT, "Details an Ring 500 (Ring 1080 gleich), Grundrahmen und Kopfrahmen; Eckverbinder gedruckt (PA12-CF)")
    f5 = lambda p: zin(p, 430, 570)
    V = view(s, 75, 222, 0.5, "top", (430, -400, 0), 105, 95, P, flt=f5, clip=570.0, label="Detail A – Ecke vorn rechts, Ring 500 (Draufsicht)")
    V.leader((486, -395), -50, 26, "Eckverbinder 40 Typ A: Lasche auf dem Profil,\nM8x16 + Nutenstein in die obere Nut", fs=3.6); V.leader((487, -421), -52, -30, "Lasche am Pfosten, M8x16 in die Pfostennut\n(oben und unten)", fs=3.6)
    V = view(s, 205, 222, 0.5, "top", (250, 420, 0), 105, 95, P, flt=f5, clip=570.0, label="Detail B – Ecke hinten rechts, Ring 500")
    V.leader((300, 420), -40, -34, "Eckverbinder 40 Typ B", fs=3.8); V.leader((320, 340), -46, -10, "Ring Seite 875, gerade geschnitten", fs=3.8)
    V = view(s, 335, 222, 0.5, "top", F.tw("B", (30, -60, 0)), 105, 95, P, flt=f5, clip=570.0, label="Detail C – Turmanker B auf dem Seitenring (A gespiegelt)")
    V.leader(F.tw("B", (0, -45, 0)), -28, 26, "Winkel 40x40x5, 2 x M8 in die Turmnuten,\n2 x M6x20 + Mutter durch die Ankerplatte", fs=3.6)
    V.leader(F.tw("B", (85.6, -42.2, 0)), 4, -28, "Ankerplatte 6, 2 x M8x16 in die Ringnut", fs=3.6)
    V = view(s, 62, 100, 0.5, "front", (440, -443.5, -330), 95, (-120, 70), P, flt=lambda p: zin(p, -450, -250) and p["shape"].BoundingBox().ymin < -400, label="Detail D – Grundrahmen vorn rechts (von vorn)")
    V.leader((440, -295), -30, 18, "Winkel 40x40 im Fenster der Bodenplatte", fs=3.6); V.leader((510, -340), -30, -76, "Eckverbinder 80: Außenlasche 5,\n2 x M8 Pfosten, 2 x M8 Seitenprofil", fs=3.6)
    V.zlevel(-300, 350, 520, "−300", fs=3.6); V.zlevel(-380, 350, 520, "−380", fs=3.6)
    V = view(s, 168, 100, 0.5, "right", (487, -400, 500), (-70, 70), (-75, 75), P, flt=lambda p: zin(p, 420, 580) and p["shape"].BoundingBox().xmin > 440 and p["shape"].BoundingBox().ymax < -330, label="Detail E – Eckverbinder 40 von außen (Ring 500)")
    V.leader((487, -421, 543), 20, 14, "M8 Pfosten", fs=3.6); V.leader((487, -385, 524), 22, -4, "M8 Profilnut oben", fs=3.6); V.leader((487, -418, 500), 26, -30, "Keil 3,5 … 12,2", fs=3.6)
    V = view(s, 250, 100, 0.5, "front", (440, -443.5, 1380), 80, (-70, 60), P, flt=lambda p: zin(p, 1290, 1440) and p["shape"].BoundingBox().ymin < -400, label="Detail F – Kopfrahmen vorn rechts")
    V.leader((487, 1432), -40, 6, "M12x25 in die Pfostenstirn", fs=3.6)
    V = view(s, 345, 124, 0.5, "top", F.tw("C", (0, -45, 0)), 80, 62, P, flt=f5, clip=570.0, label="Detail G – Turmanker C am Ring hinten")
    V.leader(F.tw("C", (20, -67, 0)), 20, 10, "Winkel 60x40x5: 2 x M8 Ringnut,\n2 x M8 Turmnuten", fs=3.6)
    return s
def blatt4(P, A):
    s = Sheet("Bodenplatte 10 / Kopfplatte 6", NR + "-04", "1 : 6", 4, TOT, "EN AW-5083 / EN AW-5754; Kontur und Bohrbild aus dem STEP (Laser / Wasserstrahl), Bezug = Maschinenmitte")
    k = 1 / 6.0
    for i, (nm, sh, cx) in enumerate((("Bodenplatte 10 (liegt auf dem Grundrahmen, z −300 … −290)", A.holes["Bodenplatte"], 107), ("Kopfplatte 6 (z 1421 … 1427)", A.holes["Kopfplatte"], 307))):
        V = view(s, cx, 190, k, "top", (0, 11.75, 0), 530, 495, single(sh, "#C8D2DC", fine=False), label=nm)
        H3 = holes(sh, 2); hole_marks(V, H3, lambda a, b: (a, b, 0), fs=3.0)
        hole_table(s, cx - 92, 98, H3, cols=4, fs=3.2, rh=2.7, note=lambda d: " (M12)" if d > 12 else " (M8)")
        V.dim((-507, -463.5), (507, -463.5), -5, "h"); V.dim((507, -463.5), (507, 487), 5, "v"); V.cross((0, 0), 15)
    s.note(22, 44, ["Kontur: 8 Ecken (±507 / −463,5), (±507 / −423,5), (±314 / 447), (±314 / 487). Bodenplatte zusätzlich: 4 Pfostenausschnitte 41 x 41 und 4 Fenster 41 x 41 für die Winkel",
                    "(innen neben den Pfosten). Ø 9: Schrauben M8 in die Nuten der Rahmenprofile; Ø 13: M12 in die Stirngewinde von Pfosten (nur Kopfplatte) und Türmen. Ebenheit der Turmauflagen 0,1.",
                    "Neu in v12 (Bodenplatte): je Bettantrieb Ø 14 + Lochbilder direkt vor dem Turm (Turm lokal 0 / 78), Gewinde M4 für die Bodenlaschen der Innenbleche, Kabelschlitz 28 x 20 (Ecken R ≤ 3) bei x 90 … 118 / y 420 … 440 unter dem Kabelschacht."], fs=3.8, lh=3.2)
    return s
def blatt5(P, A):
    s = Sheet("Turm mit Schienen und Riementrieb", NR + "-05", "1 : 1 / 1 : 8", 5, TOT, "Turm C gezeichnet, A und B gleich; Motor fest und doppelt gelagert, Spannen unten am Spannschlitten")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; fl = tname("C"); c0 = F.tw("C", (0, 0, 0))
    V = view(s, 36, 150, 0.125, PM(-ex, EZ), c0 + EZ * 560, 115, (-880, 880), P, flt=fl, label="Turm C von innen")
    for z, t in ((-290, "−290 Bodenplatte"), (-230, "−230 Träger"), (-212, "−212 Schiene"), (380, "380 Umlenkrolle"), (1338, "1338 Schiene"), (1350, "1350 Träger"), (1391, "1391 Motor"), (1421, "1421")):
        V.zlevel(z, -100, 100, t, fs=3.3)
    V = view(s, 100, 150, 0.125, PM(ey, EZ), c0 + EZ * 560, (-70, 110), (-880, 880), P, flt=fl, label="von der Seite")
    V = view(s, 222, 196, 1.0, PM(ex, ey), c0, 98, (-98, 68), P, flt=lambda p: fl(p) and zin(p, 300, 600), clip=600.0, label="Schnitt B–B (z 600), Blick nach unten, Maßstab 1 : 1")
    q = lambda x, y: (ex * x + ey * y + c0)
    V.dim(q(-40, 12), q(40, 12), 30, "h", text="80"); V.dim(q(-25, 30), q(25, 30), 22, "h", text="50 (Schienen ±25)"); V.dim(q(-66, 4), q(66, 4), 44, "h", text="132 (Riemen ±66)")
    V.dim(q(40, -28), q(40, 12), 62, "v", text="40"); V.dim(q(40, 12), q(40, 20), 50, "v", text="8"); V.dim(q(40, 20), q(40, 30), 40, "v", text="10")
    V.leader(q(0, -8), -62, -52, "Turmprofil 40x80L, Mitte R 408", fs=3.8); V.leader(q(10, 16), -70, 44, "Schienenträger Flach 80 x 8,\nM6 Senkschrauben in die Turmnuten", fs=3.8)
    V.leader(q(25, 27), 34, 32, "MGNR15, M3x12 (Teilung 40)", fs=3.8); V.leader(q(-66, 0), -18, -46, "Umlenkrolle im Spannschlitten,\nStift 5 x 22", fs=3.8); V.leader(q(-50, 13.4), -40, 30, "Spannbock: Führungswangen", fs=3.8); V.leader(q(20, -40), 46, -34, "Turmanker (Ring 500 / 1080)", fs=3.8)
    V.label(q(0, 60), "Anschraubebene der Schienen = R 380 (Maschinenmitte in dieser Richtung)", fs=3.6, color="0.3")
    V = view(s, 205, 66, 2 / 3.0, PM(-ex, EZ), c0 + EZ * 1385, 112, (-40, 46), P, flt=fl, label="Antrieb oben von innen, 1 : 1,5")
    V.zlevel(1391, -105, 105, "1391", fs=3.4); V.leader(q(-66, 30) + EZ * 1391, 14, -30, "NEMA 17, 60 mm, fest an der Motorplatte (4 x M3),\nlange Welle 5 x 35", fs=3.6)
    V = view(s, 360, 232, 2 / 3.0, PM(ey, EZ), c0 + EZ * 1385, (-45, 80), (-66, 40), P, flt=lambda p: fl(p) and ("C2" in p["name"] or p["name"] in ("Turm_C", "Schienentraeger_C")), label="Antrieb, Seitenansicht")
    V.leader(q(66, -8) + EZ * 1391, 10, 26, "Scheibe AT3 22 Z zwischen Motorplatte und Lagerwange,\nWellenende im Lager MR105", fs=3.6)
    V = view(s, 360, 146, 2 / 3.0, PM(ey, EZ), c0 + EZ * F.Z_IDLER, (-45, 75), (-66, 50), P, flt=lambda p: fl(p) and ("C2" in p["name"] or p["name"] in ("Turm_C", "Schienentraeger_C", "Schiene_C2")), label="Spanner unten, Seitenansicht")
    V = view(s, 330, 68, 0.5, PM(-ex, EZ), c0 + EZ * F.Z_IDLER, (-105, -25), (-62, 46), P, flt=fl, label="Spanner von innen, 1 : 2")
    V.leader(q(66, 0) + EZ * (F.Z_IDLER - 41), 14, 4, "Spannmutter M5: anziehen = Schlitten\nnach unten = Riemen spannen (Weg +4 / −8)", fs=3.6)
    V.zlevel(380, -100, -30, "380", fs=3.4)
    return s
def part3(s, sh, x, y, k, name, col, ext, gap=14.0, views=("front", "top", "right"), fine=True):
    """Dreitafelbild eines Teils im eigenen System; ext = (x0, x1, y0, y1, z0, z1).  -> Views"""
    x0, x1, y0, y1, z0, z1 = ext; P1 = single(sh, col, fine); c = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2); hx, hy, hz = (x1 - x0) / 2 + 3, (y1 - y0) / 2 + 3, (z1 - z0) / 2 + 3
    Vf = view(s, x, y, k, "front", c, hx, hz, P1); Vt = view(s, x, y - (hz + hy) * k - gap, k, "top", c, hx, hy, P1); Vr = view(s, x + (hx + hy) * k + gap, y, k, "right", c, hy, hz, P1)
    s.text(x - hx * k, y + hz * k + 5, name, 5.6, bold=True)
    Vf.dim((x0, z0), (x1, z0), -5, "h"); Vf.dim((x0, z0), (x0, z1), -5, "v"); Vt.dim((x0, y0), (x0, y1), -5, "v")
    return Vf, Vt, Vr
def blatt6(P, A):
    s = Sheet("Fertigungsteile 1 – Antrieb, Spanner, Schienenträger", NR + "-06", "1 : 1,25 / 1 : 2", 6, TOT, "EN AW-6082 T6 gefräst; rechts gezeichnet, links spiegelbildlich; Maße im Turmsystem (x tangential, y zur Mitte)")
    k = 0.8; yb = F.BELT_Y
    Vf, Vt, Vr = part3(s, F.motor_bracket(1), 52, 222, k, "Antriebsbock rechts (3 + 3 gespiegelt)", "#8FB0E0", (40, 90, -28, 20.25, -62, 29), gap=12)
    Vf.leader((81.5, 15.5), 10, 14, "Ø 22,2 (Zentrierbund),\n4 x Ø 3,4 auf 31 x 31", fs=3.5); Vr.leader((yb - 10, 0), 34, 12, "Lagersitz Ø 10 H7 x 4,\ndurchgehend Ø 7", fs=3.5)
    Vr.leader((-8, -28), 8, -22, "2 x Ø 9 (M8 Turmnut), z −28 / −52", fs=3.5); Vt.dim((40, yb - 12.75), (40, yb - 7.25), -5, "v", text="5,5"); Vt.dim((40, yb + 14.25), (40, yb + 20.25), -12, "v", text="6")
    Vf, Vt, Vr = part3(s, F.tension_block(1), 196, 222, k, "Spannbock rechts (3 + 3 gespiegelt)", "#8FB0E0", (40, 76, -28, 15.4, -62, 46), gap=12)
    Vt.dim((46, yb - 11.4), (46, yb + 11.4), 34, "v", text="22,8"); Vr.leader((-8, 36), 26, 6, "2 x Ø 9,\nz +36 / −52", fs=3.5); Vt.leader((66, yb), 14, -14, "Ø 5,5 (Spannbolzen)", fs=3.5)
    Vf, Vt, Vr = part3(s, F.tension_yoke(1), 322, 246, k, "Spannschlitten rechts (3 + 3)", "#E8A090", (46.3, 76, -11.2, 11.2, -24, 10), gap=12)
    Vf.leader((66, 0), -14, -30, "Ø 5 H7 (Stift 5 x 22)", fs=3.5); Vt.leader((66, yb), 10, -12, "M5 (Spannbolzen)", fs=3.5); Vr.dim((-7.2, 10), (7.2, 10), 6, "h", text="14,4")
    car = F.rail_carrier(); k = 0.5
    for i, (zc, tx) in enumerate(((F.AP_Z[0] + 90, "unteres Ende"), (F.AP_Z[1] - 90, "oberes Ende"))):
        V = view(s, 60 + i * 110, 60, k, PM((1, 0, 0), (0, 0, 1)), (0, 16, zc), 46, 94, single(car, "#E8A090", fine=False))
        hz = [z for z in [F.RAIL_Z0 + h for h in N.rail_holes(F.RAIL_L)] if abs(z - zc) < 92]; e = F.AP_Z[i]
        V.dim((-25, e), (-25, hz[0] if i == 0 else hz[-1]), -12, "v")
        az = [z for z in F.AP_SCREWS if abs(z - zc) < 92]; V.dim((20, e), (20, az[0] if i == 0 else az[-1]), 16, "v")
        if i == 0: V.dim((-25, e - 2), (25, e - 2), -4, "h", text="50"); V.dim((-25, hz[0]), (-25, hz[1]), -12, "v", text="40")
        s.text(60 + i * 110 + 26, 60 + 40, tx, 4.2, bold=True)
    s.text(22, 114, "Schienenträger Flach 80 x 8 x 1580 (3 Stück), 1 : 2", 5.6, bold=True)
    s.note(250, 118, ["Antrieb: Motor fest, Scheibe AT3 22 Z (Riemen 10 mm, Stahlcord, 66 mm je Umdrehung) zwischen Motorplatte und Lagerwange;", "das Wellenende läuft im MR105-2Z – Motor mit Welle 5 x 35 (mindestens 32 ab Flansch).",
                      "Spannen: Mutter M5 unter der Brücke des Spannbocks zieht den Spannschlitten nach unten.", "Schlitten in den Wangen 0,2 Spiel, Flächen fein gefräst.",
                      "Schienenträger: 2 x 39 Gewinde M3 bei x ±25 (erste 33 vom unteren Ende, Teilung 40);", "2 x 10 Ø 6,6 mit Senkung 90° Ø 12,6 bei x ±20 (erste 53, Teilung 160).",
                      "Alle nicht bemaßten Geometrien nach STEP; ISO 2768-mK, Kanten 0,3 x 45°."], "Hinweise", fs=3.7, lh=3.2)
    return s
def blatt7(P, A):
    s = Sheet("Fertigungsteile 2 – Eckverbinder, Turmanker", NR + "-07", "1 : 1,5 / 1 : 2", 7, TOT, "Eckverbinder gedruckt (PA12-CF oder PC-CF, liegend ohne Stütze unter den Laschen); Typ B jeweils spiegelbildlich")
    kb = {p["name"]: p for p in P}; k = 2 / 3.0
    for key, nm, cx in (("Eckverbinder40_VR_500", "Eckverbinder 40 Typ A (4 Stück, Typ B gespiegelt 4)", 50), ("Eckverbinder80_VR_Grundrahmen", "Eckverbinder 80 Typ A (4 Stück, Typ B gespiegelt 4)", 200)):
        sh = kb[key]["mbase"]; b = sh.BoundingBox(); Vf, Vt, Vr = part3(s, sh, cx, 218, k, nm, "#F0B878", (b.xmin, b.xmax, b.ymin, b.ymax, b.zmin, b.zmax), gap=12)
        Vt.dim((b.xmin, b.ymin), (b.xmax, b.ymin), -5, "h")
    s.note(24, 96, ["Eckverbinder 40: Keil zwischen Pfostenfläche und Profilende (3,5 … 12,2), darüber und darunter je eine Lasche 6 auf dem Profil (Ø 9, 40,3 vom Pfosten)",
                    "und eine Lasche 6 x 40 x 40 am Pfosten (Ø 9, 23 über / unter dem Profil), je 2 Rippen. Eckverbinder 80: Keil 80 hoch + Außenlasche 5 um die Ecke,",
                    "2 x Ø 9 in der Pfostennut außen (z ±20), 2 x Ø 9 in den beiden Außennuten des 40x80 (z ±20). Geometrie nach STEP drucken; Schraubstellen 100 % gefüllt,",
                    "Wand ≥ 5 Lagen. Das Maß der Wände halten Boden- und Kopfplatte; die Verbinder nehmen Zug / Druck und Querkraft an den Ringen auf."], fs=3.7, lh=3.2)
    sh = kb["Turmankerplatte_B_500"]["mbase"]; b = sh.BoundingBox(); c = ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, 0)
    V = view(s, 340, 232, 0.5, "top", c, b.xlen / 2 + 6, b.ylen / 2 + 6, single(sh, "#E2C58A")); s.text(292, 276, "Turmankerplatte B (2), A gespiegelt (2), 1 : 2", 5.2, bold=True)
    H3 = holes(sh, 2); hole_marks(V, H3, lambda a, bb: (a, bb, 0)); hole_table(s, 318, 190, H3, names=("x", "y")); V.dim((b.xmin, b.ymin), (b.xmax, b.ymin), -5, "h"); V.dim((b.xmax, b.ymin), (b.xmax, b.ymax), 5, "v")
    s.note(300, 170, ["x / y im Turmsystem (Ursprung auf R 400);", "Laserteil EN AW-5754, 6 mm."], fs=3.7, lh=3.2)
    Vf, Vt, Vr = part3(s, kb["Turmanker_C_500"]["mbase"], 262, 126, 0.5, "Turmanker C – L 60 x 40 x 5, 76 lang (2), 1 : 2", "#E2C58A", (-38, 38, -88, -28, 0, 40), gap=10)
    Vf.dim((-20, 24), (20, 24), 8, "h", text="40"); Vr.dim((-67, 0), (-28, 0), -5, "h", text="39"); Vr.leader((-67, 5), -6, 14, "4 x Ø 9", fs=3.5)
    Vf, Vt, Vr = part3(s, kb["Turmanker_A_500"]["mbase"], 352, 126, 0.5, "Turmanker A / B – L 40 x 40 x 5, 76 lang (4)", "#E2C58A", (-38, 38, -68, -28, 6, 46), gap=10)
    Vf.dim((-20, 30), (20, 30), 8, "h", text="40"); Vr.dim((-52, 6), (-28, 6), -5, "h", text="24"); Vr.leader((-52, 11), -4, 14, "2 x Ø 6,6 / 2 x Ø 9", fs=3.5)
    return s
def blatt8(P, A):
    s = Sheet("Stückliste Baugruppe 1", NR + "-08", "–", 8, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    B = F.bom(P); rows = []
    for i, (k, v) in enumerate(B): rows.append((i + 1, len(v), k[0][:70], (k[1] or k[2])[:64], k[3][:34], k[4][:40]))
    half = (len(rows) + 1) // 2
    for j, part in enumerate((rows[:half], rows[half:])):
        s.table(14 + j * 198, 282, (6, 8, 68, 54, 28, 32), part, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.3, rh=4.4, align=("right", "right", "left", "left", "left", "left"))
    return s

SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7, blatt8]
if __name__ == "__main__":
    A = F.build(); P = A.parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG1_Rahmen_Tuerme_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg1_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, A).save(pdf, os.path.join(F.OUT, f"bg1_blatt{i}.png")); print("Blatt", i)
    print(fn)
