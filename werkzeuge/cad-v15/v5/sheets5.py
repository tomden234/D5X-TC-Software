"""D5X-TC v5 - Zeichnungssatz (A3) aus dem CAD-Zwilling.   python3 -m v5.sheets5 [--only 1,2]"""
import argparse, json, math, os
import numpy as np
import matplotlib
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, Circle, Polygon, FancyArrowPatch, FancyBboxPatch
from . import machine5 as M, cad5, rend5, study5 as S5
from .dwg5 import Sheet, View4, PH, DS
from .kin5 import Hexa, rot_tilt

OUT = cad5.OUT
N = 10
RED, BLUE, GRN = "#C00000", "#1F4E79", "#00803C"
HJ = json.load(open(os.path.join(OUT, "hexa5.json")))
_pc = {}
XS, XE = M.XL_OUT, M.EBOX[1]            # aeusserste Kanten links / rechts (mit E-Box)


def P(pose):
    if pose not in _pc: _pc[pose] = cad5.build(pose)
    return _pc[pose]


NOPAN = lambda p: p["grp"] not in ("paneel",)
ISO = rend5.iso(38, 24)


def de(v, n=1):
    return f"{v:.{n}f}".replace(".", ",")


def arrow(s, p0, p1, color="k", lw=0.8, ms=6, ls="-"):
    s.ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=ms, lw=lw, color=color, linestyle=ls, zorder=80))


def head_mass():
    pl = cad5.effector_plate(); ca = cad5.indx_carrier(); bw = cad5.bow_shape()
    mp, mc = pl.Volume() * 2.81e-6, ca.Volume() * 2.81e-6
    mb = 0.010
    return dict(plate=mp, carrier=mc, bow=mb, total=M.M_INDX + mp + mc + mb + M.M_BALLS + M.M_MISC, bb=pl.BoundingBox())


# ------------------------------------------------------------------------------------------------ Blatt 1
def sheet1(pdf):
    s = Sheet("Gesamtzeichnung v5", "D5X5-ZB-01", "1:13 / 1:11", 1, N, "Ansichten aus dem CAD-Zwilling (Pose: Düse z 150, Werkzeug T3); Paneele und Türen nicht dargestellt")
    parts, info = P("ref"); k = 1 / 13
    vf = View4(s, (24 + 690 * k, 124 + 460 * k), k, "front", "Vorderansicht  1:13", (24, 278))
    vf.render(parts, (-690, 610, -460, 1430), NOPAN)
    vl = View4(s, (136 + 460 * k, 124 + 460 * k), k, "right", "Schnitt A–A: Blick auf die Dockseite  1:13", (136, 278))
    vl.render(parts, (-460, 460, -460, 1430), NOPAN, clip=60.0)
    vi = View4(s, (262, 168), 1 / 15, ISO, "Isometrie von vorn rechts", (226, 278))
    vi.render(parts, (-760, 760, -640, 1560), NOPAN)
    kt = 1 / 11
    vt = View4(s, (24 + 690 * kt, 24 + 450 * kt), kt, "top", "Draufsicht unter der Kammerdecke  1:11", (24, 112))
    vt.render(parts, (-690, 610, -450, 450), lambda p: NOPAN(p) and not p["name"].startswith(("Schachtdecke", "Schachtring", "Schachtdeckel")), clip=M.Z_CEIL - 5)
    for v, a, b in ((vf, (-M.PX / 2, 0, 0), (M.PX / 2, 0, M.PZ)), (vl, (0, -M.PY / 2, 0), (0, M.PY / 2, M.PZ))):
        A, B = v.p2(a), v.p2(b)
        s.ax.add_patch(Rectangle((min(A[0], B[0]), min(A[1], B[1])), abs(B[0] - A[0]), abs(B[1] - A[1]), fill=False, ec=RED, lw=0.6, ls=PH, zorder=60))
    A, B = vt.p2((-M.PX / 2, -M.PY / 2, 0)), vt.p2((M.PX / 2, M.PY / 2, 0))
    s.ax.add_patch(Rectangle(A, B[0] - A[0], B[1] - A[1], fill=False, ec=RED, lw=0.6, ls=PH, zorder=60))
    zs = [M.Z_CASTER, M.Z_FLOOR, 0.0, M.Z_CEIL, M.Z_TOP + 3]
    for a, b in zip(zs[:-1], zs[1:]):
        vf.dim((XE, 0, a), (XE, 0, b), 3.5, "v", fs=4.0)
    vf.dim((XE, 0, M.Z_CASTER), (XE, 0, M.Z_TOP + 3), 10, "v", fs=5.2)
    vf.dim((XS, 0, M.Z_CASTER), (XE, 0, M.Z_CASTER), -4, "h", fs=4.6, suffix=" mit E-Box")
    vf.dim((XS, 0, M.Z_TOP + 3), (M.XR_OUT, 0, M.Z_TOP + 3), 3, "h", fs=4.6)
    vf.dim((-M.PX / 2, 0, 0), (-M.PX / 2, 0, M.PZ), -2.5, "v", fs=4.0, color=RED, text="500 über Delta")
    vl.dim((0, M.Y_F, M.Z_CASTER), (0, M.Y_B, M.Z_CASTER), -4, "h", fs=4.6)
    vt.dim((XS, M.Y_F, 0), (M.XR_OUT, M.Y_F, 0), -3, "h", fs=4.4)
    vt.dim((XE, M.Y_F, 0), (XE, M.Y_B, 0), 3, "v", fs=4.4)
    for i, n in enumerate("ABC"):
        u, t = cad5.tw_axes(i)
        vt.label(np.array([M.CX, 0, 0]) + (M.TOW_R - 150) * u, n, fs=6.5, bold=True)
    bl = [(vf, (M.X_ROW - 20, 0, M.Z_TIP + 40), 14, -28, 1), (vf, (M.X_HOLD + 60, 0, 760), -8, 34, 2), (vf, (M.X_CAB + 110, 0, 60), -22, 14, 3),
          (vf, (info["tcp"][0] + 40, 0, info["tcp"][2] + 200), 26, 30, 4), (vf, (M.EBOX[0] + 60, 0, 700), 8, 26, 5), (vf, (M.FILTER[0] + 20, 0, 1150), 22, -12, 6),
          (vf, (300, 0, M.Z_FLOOR + 100), 22, -16, 7), (vf, (100, 0, -60), 26, -8, 8)]
    for v, pt, dx, dy, n in bl: v.balloon(pt, dx, dy, n)
    hm = head_mass(); ch = M.chamber()
    rows = [("Bauart", "Hexapod-Delta (6 Wagen, 6 Arme),\nDreieck symmetrisch, Düse in der Mitte"),
            ("Druckraum", "254 × 235 × 500 mm, Bett zentriert,\nZ komplett über den Delta"),
            ("Kopfneigung", "Mitte 35°, Kern 30°, Rand 20°;\nzur Dockseite am linken Rand begrenzt"),
            ("Bettkippung", "±15° allseitig (Beinhub ±72 mm)"),
            ("Werkzeuge", f"8 × INDX, Docks links, Teilung {M.PITCH:.0f},\nDüse geparkt z {M.Z_TIP:.0f}"),
            ("Filament", f"freie Schlauchbögen {M.TUBE_L:.0f} mm,\nkeine Rollen, kein Tänzer"),
            ("Außenmaß", f"{M.XR_OUT-M.XL_OUT:.0f} × {M.Y_B-M.Y_F:.0f} × {M.HEIGHT:.0f} mm\n(mit E-Box {XE-XS:.0f} breit)"),
            ("Z0 (Band)", f"{-M.Z_CASTER:.0f} mm über Boden"),
            ("Kammer", f"{de(ch['V'], 2)} m³ mit Schlauchschacht, max. 60 °C"),
            ("Kopfmasse", f"ca. {de(hm['total'], 2)} kg")]
    s.table(322, 272, [22, 62], rows, header=("Kenndaten v5", ""), fs=4.1, rh=3.4, bold_first=True)
    ch_rows = [("1", "Docks links, Düsen z 250. Jedes Werkzeug trägt einen Führungsbogen R60, der den Schlauch nach vorn (zur Dockseite) wegführt"),
               ("2", "Schlauchschacht: 8 Gassen, je ein freier Bogen 850 mm vom Halter zum Werkzeug – wie bei Prusa, aber nach vorn weg"),
               ("3", "Trocknerschrank unter dem Schacht (2 × 4 Spulen auf Auszügen), kurze Wege zu den Haltern"),
               ("4", "Dreieck mit Düse in der Mitte; vorn zwei Finger mit 20 mm Spalt, durch den der eigene Bogen läuft. Keine Brücke"),
               ("5", "E-Box flach an der rechten Wand hinten"),
               ("6", "Abluft: Wandausschnitt rechts oben mit Lüfter 140, davor Kassette HEPA + Aktivkohle"),
               ("7", "Heizung im Druckraum: 2 × PTC-Heizlüfter 300 W an der Rückwand unten"),
               ("8", "Bett zentriert unter dem Delta, kippt nur (±15°); Z 500 fährt der Delta")]
    s.table(152, 112, [6, 136], ch_rows, header=("Nr.", "Aufbau v5 (rote Marken in der Vorderansicht)"), fs=4.0, rh=3.9)
    s.note(152, 71, ["Rot gestrichelt: Druckraum. Hellblau: Gürtelringe/Riegel. Rot: Turmanker. Farbige Linien: Filamentschläuche T0–T7.",
                     "Alle Ansichten sind Projektionen des CAD-Zwillings (STEP-Datei D5X-TC_v5_ref.step); die Schlauchformen sind gerechnet (Biegestab)."], fs=4.0, lh=3.3)
    s.save(pdf, os.path.join(OUT, "Blatt_01.png"))


# ------------------------------------------------------------------------------------------------ Blatt 2
def sheet2(pdf):
    s = Sheet("Rahmen, Gehäuse, Zuschnitt", "D5X5-ZB-02", "1:13 / 1:9", 2, N, "Bosch Rexroth 40×40L / 40×80L; Gürtelringe und Turmanker; links Trocknerschrank und Schlauchschacht")
    parts, info = P("ref"); k = 1 / 13
    FR = lambda p: p["grp"] in ("rahmen", "ring", "turm", "anker", "rollen")
    vf = View4(s, (24 + 690 * k, 124 + 460 * k), k, "front", "Vorderansicht Rahmen  1:13", (24, 278))
    vf.render(parts, (-690, 610, -460, 1430), FR)
    vr = View4(s, (140 + 460 * k, 124 + 460 * k), k, "right", "Ansicht von rechts  1:13", (140, 278))
    vr.render(parts, (-460, 460, -460, 1430), lambda p: FR(p) or p["grp"] in ("ebox", "abluft"))
    kt = 1 / 9
    vt = View4(s, (226 + 690 * kt, 172 + 460 * kt), kt, "top", f"Schnitt auf Ringhöhe z {M.RING_Z[1]:.0f}  1:9", (226, 278))
    vt.render(parts, (-690, 500, -460, 460), lambda p: p["grp"] in ("ring", "anker") or p["name"].startswith(("Pfosten", "Tuerpfosten")), clip=M.RING_Z[1] + 82)
    for i in range(3):
        vt.poly([cad5.tw_pt(i, a_, b_, 0) for a_, b_ in ((-40, -20), (40, -20), (40, 20), (-40, 20))], fc="#C9CDD2", lw=0.4, hull=False, z=20)
        for sg in (-1, 1):
            vt.poly([cad5.tw_pt(i, sg * 25 + a_, b_, 0) for a_, b_ in ((-7.5, 20), (7.5, 20), (7.5, 30), (-7.5, 30))], fc="#8D939A", lw=0.3, hull=False, z=21)
    zl = M.RING_Z[1]
    vf.dim((XS, 0, M.Z_FLOOR), (XS, 0, M.Z_BAY1 + 60), -4, "v", fs=4.4, suffix=" Pfosten Schrank")
    vf.dim((M.XR_OUT, 0, M.Z_FLOOR), (M.XR_OUT, 0, M.Z_TOP), 4, "v", fs=4.4, suffix=" Pfosten")
    vf.dim((XS, 0, M.Z_CASTER), (M.XR_OUT, 0, M.Z_CASTER), -4, "h", fs=4.6)
    vf.dim((M.X_DOORPOST + 20, 0, M.Z_TOP + 3), (M.XR_IN, 0, M.Z_TOP + 3), 3, "h", fs=4.2, suffix=" Tür")
    vf.dim((M.XL_MAIN, 0, M.Z_TOP + 3), (M.X_DOORPOST - 20, 0, M.Z_TOP + 3), 3, "h", fs=4.2)
    vf.label((180, 0, zl + 360), f"Tür oben\n{zl+20:.0f} … {M.Z_CEIL+M.CEIL_T:.0f}", fs=4.0, color="0.25"); vf.label((180, 0, zl - 430), f"Tür unten\n{M.Z_FLOOR+10:.0f} … {zl-20:.0f}", fs=4.0, color="0.25")
    vf.label((-235, 0, 380), "Service-\nklappe\nDocks", fs=3.8, color="0.25"); vf.label((-235, 0, 880), "festes\nFeld", fs=3.8, color="0.25")
    vf.label((-500, 0, 700), "Schlauch-\nschacht", fs=4.0, color="0.25"); vf.label((-500, 0, -40), "Trockner-\nschrank", fs=4.0, color="0.25")
    vr.dim((0, M.Y_F, M.Z_CASTER), (0, M.Y_B, M.Z_CASTER), -4, "h", fs=4.6)
    vr.leader((M.XR_OUT, 210, 650), 8, -60, "E-Box 360 × 700 × 110\nflach an der Wand", fs=3.9)
    vr.leader((M.XR_OUT, -215, 1155), 2, -36, "Abluft-\nlüfter 140", fs=3.9)
    vt.dim((XS, M.Y_F, 0), (M.XR_OUT, M.Y_F, 0), -3, "h", fs=4.2); vt.dim((M.XR_OUT, M.Y_F, 0), (M.XR_OUT, M.Y_B, 0), 3, "v", fs=4.2)
    vt.dim((M.XL_IN, M.Y_IN, 0), (M.XR_IN, M.Y_IN, 0), 6, "h", fs=4.0, suffix=" innen")
    for i, n in enumerate("ABC"):
        u, t = cad5.tw_axes(i); vt.label(np.array([M.CX, 0, 0]) + (M.TOW_R - 100) * u, n, fs=6.5, bold=True)
    vt.cross((0, 0, 0), 14); vt.label((0, 0, 0), "Delta-Mitte = Bettmitte", fs=3.8, dy=-3.4)
    vt.leader((M.X_DOORPOST, -M.Y_IN - 20, 0), 6, -9, "Türpfosten", fs=3.9)
    vt.leader(cad5.tw_pt(1, 0, -24, 0), 22, -8, "Turmanker B → Front", fs=3.8, color=RED)
    vt.leader(cad5.tw_pt(2, 0, -24, 0), 2, 20, "Turmanker C →\nGürtel rechts", fs=3.8, color=RED)
    vt.label((-500, 0, 0), "Schacht\n(offen zur Kammer)", fs=3.8, color="0.25")
    hT = M.Z_TOP - M.Z_FLOOR; hS = M.Z_BAY1 + 60 - M.Z_FLOOR
    rows = [("Pfosten Kammer", "40×40L", f"{hT:.0f}", "4", "Ecken"), ("Türpfosten", "40×40L", f"{hT:.0f}", "1", f"x {M.X_DOORPOST:.0f}, vorn"),
            ("Pfosten Schrank/Schacht", "40×40L", f"{hS:.0f}", "2", f"x {M.X_CAB-20:.0f}"),
            ("Turm A/B/C", "40×80L", f"{hT-10:.0f}", "3", f"R {M.TOW_R:.0f}, 120°/240°/0°; Wagengelenke R {M.TOW_R-M.C_OFF:.0f}"),
            ("Grundrahmen X", "40×80L hochk.", f"{M.XR_IN-M.XL_IN+80:.0f} + {M.XL_IN-M.X_CAB:.0f}", "3 + 2", "Kammer + Schrank"),
            ("Grundrahmen Y", "40×80L hochk.", f"{2*M.Y_IN:.0f}", "3", ""),
            ("Kopfring X / Y", "40×40L", f"{M.XR_IN-M.XL_IN:.0f} / {2*M.Y_IN:.0f}", "2 / 2", ""),
            ("Gürtel rechts / links", "40×40L", f"{2*M.Y_IN:.0f}", "3 / 2", f"z {M.RING_Z[0]:.0f} / {M.RING_Z[1]:.0f} / {M.RING_Z[2]:.0f}; links ohne z {M.RING_Z[1]:.0f} (Schachtöffnung)"),
            ("Gürtel hinten", "40×40L", f"{M.XR_IN-M.XL_IN:.0f}", "3", "gleiche Höhen"),
            ("Gürtel vorn links", "40×40L", f"{M.X_DOORPOST-20-M.XL_IN:.0f}", "3", "festes Feld, Anker Turm B"),
            ("Querriegel Tür", "40×40L", f"{M.XR_IN-M.X_DOORPOST-20:.0f}", "1", f"z {zl:.0f}, Türteilung"),
            ("Dockriegel", "40×40L", f"{2*M.Y_IN:.0f}", "1", f"links, z {M.BAR_Z:.0f}, trägt Dockleiste und Schachtboden"),
            ("Schachtringe", "40×40L", f"{2*M.Y_IN:.0f} / {M.XL_IN-40-M.X_CAB:.0f}", "3 / 6", f"z {M.Z_BAY0-20:.0f} / 680 / {M.Z_BAY1+40:.0f}"),
            ("Schiene MGN15", "–", f"{M.ZC_MAX+36+212:.0f}", "6", f"je Turm 2, z −212 … {M.ZC_MAX+36:.0f}"),
            ("Turmanker", "CNC 6082", "–", "9", "Keil an der Turm-Rückseite, 36 dick")]
    s.table(24, 112, [36, 24, 26, 12, 78], rows, header=("Profil / Teil", "Typ", "Länge", "Stk", "Bemerkung"), fs=4.0, rh=3.4, align=["left", "left", "right", "right", "left"])
    rows2 = [("Seitenwand rechts / Rückwand", "Alu-Verbund 4 + Isolierung 20", "rechts: Ausschnitt 150 × 150 Abluft"),
             ("Kammerwand links", "Alu-Verbund 4 + Isolierung 20", f"unten bis z {M.Z_BAY0:.0f}, oben ab z {M.Z_BAY1+60:.0f}"),
             ("Schlauchschacht", "Blech innen, Isolierung 80", f"{M.XL_IN-M.X_BAY:.0f} tief, z {M.Z_BAY0:.0f} … {M.Z_BAY1:.0f}"),
             ("Front festes Feld", "PC 2 × 4, Luftspalt 10", "Serviceklappe vor den Docks"),
             ("Tür unten / oben", "PC 2 × 4, Luftspalt 10", "Scharnier rechts"),
             ("Kammerdecke / -boden", "Isolierplatte 20", "Ausschnitte Türme, Versorgung"),
             ("Grundplatte", "Alu 5083, 10 mm", "trägt Türme, BK10, Bettmotoren")]
    s.table(206, 112, [42, 42, 54], rows2, header=("Paneel", "Werkstoff", "Hinweis"), fs=4.0, rh=3.4)
    s.note(206, 80, [f"Rahmen {M.XR_OUT-M.XL_OUT:.0f} × {M.Y_B-M.Y_F:.0f} × {M.HEIGHT:.0f} (v4: 821 × 794 × 1783, mit Regal 1061).",
                     "Tiefer und breiter als v4: Die Türme stehen auf R 400 statt R 350, weil das Dreieck an den",
                     "Enddocks zwischen Turm A und B Platz braucht. Die Wagengelenke bleiben auf R 290.",
                     "Höher: Gelenkebene 200 statt 140 über der Düse, Arme 570 statt 520.",
                     "Turm B steht vorn links hinter dem festen Feld; die Tür liegt rechts davon."], title="Hinweise", fs=4.0, lh=3.2)
    s.save(pdf, os.path.join(OUT, "Blatt_02.png"))


# ------------------------------------------------------------------------------------------------ Blatt 3
def tilt_map():
    fn = os.path.join(OUT, "tiltmap5.json")
    if os.path.exists(fn): return json.load(open(fn))
    hx = cad5.HX; cones = (np.array(HJ["axE"]), np.array(HJ["axC"]))
    xs = np.linspace(-M.PX / 2, M.PX / 2, 7); ys = np.linspace(-M.PY / 2, M.PY / 2, 5); out = dict(frei={}, dock_unten={}, dock_oben={})
    for y in ys:
        for x in xs:
            key = f"{x:.1f},{y:.1f}"
            out["frei"][key] = min(S5.tilt_limit(hx, x, y, z, az, cones, tmax=40.0) for z in (0.0, 250.0, 500.0) for az in (0, 30, 60, 90, 270, 300, 330))
            out["dock_unten"][key] = min(S5.tilt_limit(hx, x, y, z, az, cones, tmax=40.0) for z in (0.0, 100.0, 200.0, 280.0) for az in (120, 150, 180, 210, 240))
            out["dock_oben"][key] = min(S5.tilt_limit(hx, x, y, z, az, cones, tmax=40.0) for z in (320.0, 400.0, 500.0) for az in (120, 150, 180, 210, 240))
    json.dump(out, open(fn, "w")); return out


def sheet3(pdf):
    s = Sheet("Kinematik: Dreieck zentriert, Z über den Delta", "D5X5-ZB-03", "1:6 / 1:15", 3, N, "6 Wagen fahren 500 mm Z und neigen den Kopf; das Bett liegt mittig darunter und kippt nur")
    hx = cad5.HX; k = 1 / 6
    vt = View4(s, (24 + 540 * k, 200), k, "top", "Schema Draufsicht  1:6", (24, 278))
    ref = hx.ik((0, 0, 150))
    parts, info = P("ref")
    vt.render(parts, (-130, 130, -130, 130), lambda p: p["name"] == "Effektor_Dreieck")
    vt.poly([(-M.PX / 2, -M.PY / 2), (M.PX / 2, -M.PY / 2), (M.PX / 2, M.PY / 2), (-M.PX / 2, M.PY / 2)], fc="none", ec=RED, lw=0.6, ls=PH, hull=False, z=12)
    for i, n in enumerate("ABC"):
        u, t = cad5.tw_axes(i); c = M.TOW_R * u
        vt.poly([c + a * 20 * u + b * 40 * t for a, b in ((1, 1), (1, -1), (-1, -1), (-1, 1))], fc="0.85", lw=0.5, hull=False, z=14)
        vt.label(c - 44 * u + 52 * t, n, fs=8, bold=True)
        vt.line([(0, 0, 0), c], color="0.5", lw=0.3, ls=PH)
    for kk in range(M.N_TOOLS):
        y = M.tool_y(kk)
        vt.poly([(M.X_ROW - 15, y - 10), (M.X_ROW + 10, y - 10), (M.X_ROW + 10, y + 10), (M.X_ROW - 15, y + 10)], fc="0.7", lw=0.3, hull=False, z=13)
        vt.line([(M.X_ROW, y), (M.X_ROW - 89, y)], color=cad5.TCOL[kk], lw=1.2, z=16)
    hb = (M.N_TOOLS * M.PITCH) / 2
    vt.poly([(M.X_BAY, -hb), (M.XL_IN, -hb), (M.XL_IN, hb), (M.X_BAY, hb)], fc="#FBF3D5", ec="0.4", lw=0.3, hull=False, z=9)
    vt.label(((M.X_BAY + M.XL_IN) / 2, 0), "Schlauchschacht\n8 Gassen", fs=4.2, rot=90)
    for j in range(6):
        pc, pe = hx.P[j], ref["Bw"][j]
        vt.line([pe, pc], color="k", lw=1.1, z=20)
        vt.circle(pc, 5, fc="#2F5D8A", lw=0.3, z=21); vt.circle(pe, 5, fc="#A84F0C", lw=0.3, z=21)
        d = (pc - pe)[:2]; d /= np.linalg.norm(d); nrm = np.array([-d[1], d[0]])
        vt.label(pc[:2] + nrm * 18 * (1 if j % 2 else -1) + d * 8, hx.names[j], fs=4.6, color="#2F5D8A")
    vt.cross((0, 0), 12); vt.label((34, -14), "Düse = Bettmitte\n= Delta-Mitte", fs=3.9)
    vt.circle((0, 0), M.TOW_R - M.C_OFF, lw=0.25, ls=DS, ec="#2F5D8A")
    vt.dim((0, -330), (M.TOW_R, -330), -4, "h", fs=4.2, text=f"R{M.TOW_R:.0f} Turm / R{M.TOW_R-M.C_OFF:.0f} Wagengelenke")
    vt.dim((M.X_ROW, -260), (0, -260), -4, "h", fs=4.2, text=f"{-M.X_ROW:.0f} Dockreihe")
    vt.dim((M.X_ROW + 30, M.tool_y(0)), (M.X_ROW + 30, M.tool_y(7)), 4, "v", fs=4.0, text=f"{7*M.PITCH:.0f} = 7 × {M.PITCH:.0f}")
    s.text(24, 122, "blau: Wagengelenk, braun: Effektorgelenk. Die Gelenke sind dreizählig symmetrisch um die Düse; A2 und B1 sind die beiden vorderen Finger.", 3.9, color="0.3")
    FL = lambda p: p["grp"] in ("turm", "hexa", "kopf", "bett", "dock", "tube", "tube_aktiv", "bogen", "anker", "gasse") or p["name"].startswith(("Halterleiste",))
    for i, (pose, title) in enumerate((("unten", "Düse z 0"), ("oben", "Düse z 500"), ("kipp", "Kopf 30°, Bett 12°"))):
        parts, info = P(pose)
        kk = 1 / 15
        v = View4(s, (196 + i * 74 + 545 * kk, 152 + 330 * kk), kk, "front", title + "  1:15", (196 + i * 74, 278))
        v.render(parts, (-545, 470, -330, 1420), FL)
        zc = info["zc"]
        s.text(196 + i * 74, 147, f"Wagen A {zc[0]:.0f}/{zc[1]:.0f}  B {zc[2]:.0f}/{zc[3]:.0f}\nC {zc[4]:.0f}/{zc[5]:.0f}", 3.8, color="0.25")
    tm = tilt_map()
    cmap = matplotlib.colormaps["Blues"]
    def grid(x0, y0, data, title, sub):
        xs = sorted({float(q.split(",")[0]) for q in data}); ys = sorted({float(q.split(",")[1]) for q in data}); cw, chh = 8.6, 5.0
        s.text(x0, y0 + len(ys) * chh + 6.6, title, 5.0, bold=True); s.text(x0, y0 + len(ys) * chh + 2.6, sub, 3.8, color="0.3")
        for iy, yv in enumerate(ys):
            for ix, xv in enumerate(xs):
                v_ = data[f"{xv:.1f},{yv:.1f}"]
                fc = "#F4B6A6" if v_ < 9.9 else cmap(0.12 + 0.75 * max(v_ - 10, 0) / 30)
                s.ax.add_patch(Rectangle((x0 + ix * cw, y0 + iy * chh), cw, chh, fc=fc, ec="white", lw=0.4, zorder=10))
                s.text(x0 + ix * cw + cw / 2, y0 + iy * chh + chh / 2, de(v_), 4.0, ha="center", color="white" if v_ > 29 else "k")
        s.text(x0 + len(xs) * cw / 2, y0 - 2.4, "← Docks (x −127)      x +127 →", 3.8, ha="center")
    grid(24, 78, tm["frei"], "Neigung quer und weg von den Docks", "Grad, z 0…500, alle Richtungen außer zur Dockseite")
    grid(92, 78, tm["dock_unten"], "Neigung zur Dockseite, z 0…280", "Grad; rot: unter 10°")
    grid(160, 78, tm["dock_oben"], "Neigung zur Dockseite, z 320…500", "Grad")
    s.note(24, 68, ["Grenzen: Gelenkkegel Effektor 55° / Wagen 40°, Armwinkel 68°, 8 mm Luft zu Docks, geparkten Werkzeugen, Bögen und Schläuchen.",
                    "Im linken Streifen (ca. 60 mm) kann der Kopf unter z 300 kaum zu den Docks hin neigen – er stünde in den geparkten Werkzeugen.",
                    "Dort übernimmt das Bett die Neigung (±15°); die Karte gehört als Regel in den PentaSlicer."], fs=3.9, lh=3.1, color="0.3")
    rows = [("Z-Hub über Delta", "100", "500", "500"), ("Wagenhub (Gelenkhöhe)", "420 … 825", "347 … 1205", f"{HJ['zc'][0]:.0f} … {HJ['zc'][1]:.0f}"),
            ("Armlänge / Armwinkel max.", "520 / 64°", "520 / 64°", f"{M.ARM_L:.0f} / {HJ['theta']:.0f}°"),
            ("Gelenkkegel Effektor / Wagen", "54,5° / 33°", "52° / 33°", f"{HJ['coneE']:.0f}° / {HJ['coneC']:.0f}°"),
            ("Fehler Düse je 1 mm Wagenfehler*", "3,6 / 4,7", "4,5 / 7,3", f"{de(HJ['amp_med'])} / {de(HJ['amp_max'])}"),
            ("Neigefehler je 1 mm Wagenfehler*", "1,7°", "1,9°", f"{de(HJ['tilt_err'])}°"),
            ("Gelenkebene über Düse", "188", "140", f"{M.H_FRAME:.0f}"), ("Düse zur Mitte der Gelenke", "0", "102 davor", "0"),
            ("Bett zur Delta-Mitte", "0", "58 versetzt", "0")]
    y = s.table(232, 138, [48, 24, 24, 26], rows, header=("Kennwert", "v3", "v4 (U)", "v5"), fs=4.1, rh=3.6)
    s.text(232, y - 3, "* Median / ungünstigster Fall, alle 6 Wagen mit ungünstigstem Vorzeichen (v5/study5.py)", 3.6, color="0.3")
    s.note(232, y - 10, ["• Düse, Bett und Delta haben wieder eine gemeinsame Mitte; der Schwerpunkt des Kopfs",
                         "  liegt ca. 20 mm hinter der Düse (INDX-Körper), nicht mehr 100 mm davor.",
                         "• Genauer als das U von v4 (5,9 statt 7,3 im ungünstigsten Fall), etwas schlechter",
                         "  als v3, weil die Gelenkebene für den Führungsbogen 200 statt 188 hoch liegt",
                         "  und der Delta jetzt 500 statt 100 mm Z fährt.",
                         "• Der G-Code bleibt gleich: Düsenspitze + Richtung; die Umrechnung auf sechs",
                         "  Wagen (kin5.Hexa.ik) rechnet mit beliebigen Gelenkpunkten."], title="Einordnung", fs=4.0, lh=3.15)
    s.save(pdf, os.path.join(OUT, "Blatt_03.png"))


# ------------------------------------------------------------------------------------------------ Blatt 4
def sheet4(pdf):
    s = Sheet("Kopf: Dreieck mit INDX, Führungsbogen, CPAP", "D5X5-ZB-04", "1:2", 4, N, "Düse in der Mitte; der Schlauch läuft über einen Bogen R60 nach vorn durch den Spalt zwischen den vorderen Gelenken")
    parts, info = P("dock3"); k = 0.5
    y3 = M.tool_y(3)
    T = np.array([M.X_ROW, y3, M.Z_TIP - 2.0])
    HD = lambda p: p["grp"] in ("kopf", "dock", "tube", "tube_aktiv", "bogen") or p["name"].startswith(("Pfannen_",))
    NV = lambda p: "Versorgung" not in p["name"]
    vt = View4(s, (24 + (-M.X_ROW + 125) * k, 196 - y3 * k), k, "top", "Draufsicht beim Andocken an T3  1:2", (24, 278))
    vt.render(parts, (M.X_ROW - 125, M.X_ROW + 125, y3 - 150, y3 + 150), lambda p: HD(p) and NV(p), clip=M.Z_TIP + 235)
    vs = View4(s, (158 + (-M.X_ROW + 130) * k, 156 - 240 * k), k, "front", "Schnitt in Gasse T3 (Blick von vorn), Kopf am Dock  1:2", (158, 278))
    vs.render(parts, (M.X_ROW - 130, M.X_ROW + 150, 240, 468), lambda p: (HD(p) or p["name"].startswith(("Arm_", "Dockriegel"))) and NV(p), clip=-(y3 - 26))
    vb = View4(s, (158 + (-y3 + 140) * k, 30 - 240 * k), k, "right", "Ansicht aus dem Druckraum auf die Dockreihe  1:2", (158, 150))
    vb.render(parts, (y3 - 140, y3 + 140, 240, 468), lambda p: HD(p) and NV(p))
    names = cad5.HX.names
    for j, n in enumerate(names):
        pt = T + np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME])
        vt.label(pt, n, fs=4.8, bold=True, dx=(7 if M.EFF_J[j][0] > 0 else -1), dy=(6 if M.EFF_J[j][1] > 0 else -6))
    vt.dim(T + (M.EFF_J[1][0], -128, 0), T + (0, -128, 0), -4, "h", fs=4.0, text="88,8")
    vt.dim(T + (0, -128, 0), T + (M.EFF_J[4][0], -128, 0), -4, "h", fs=4.0, text="65")
    vt.dim(T + (110, M.EFF_J[3][1], 0), T + (110, M.EFF_J[0][1], 0), 4, "v", fs=4.0, text="177,6")
    vt.dim(T + (M.EFF_J[1][0], -10, 0), T + (M.EFF_J[1][0], 10, 0), -16, "v", fs=4.0, text="Spalt 20")
    vt.dim(T + (60, 0, 0), T + (60, M.PITCH, 0), 16, "v", fs=4.0, text=f"{M.PITCH:.0f}")
    vt.leader(T + (-70, M.PITCH, 0), -6, 11, "Bogen des Nachbarwerkzeugs:\nläuft unter den Armen durch", fs=3.9, color="#8A6A00")
    vt.leader(T + (-34, -2 * M.PITCH, 0), 22, -22, "Dock", fs=3.9)
    vs.dim(T + (140, 0, 0), T + (140, 0, M.H_FRAME), 7, "v", fs=4.2, text=f"{M.H_FRAME:.0f} Gelenkebene")
    vs.dim(T + (130, 0, 0), T + (130, 0, M.TOOL_H), 2, "v", fs=4.0, text="115")
    vs.dim(T + (0, 0, 0), T + (M.PRE_X, 0, 0), -5, "h", fs=4.0, text="26 Vorposition")
    be, bd = M.bow_end()
    vs.leader(T + (-be[0] + 20, 0, be[1] - 10), -8, -36, f"Führungsbogen R60 / 65°\n+ 60 gerade (PA-CF, 10 g);\nEnde {be[0]:.0f} vor der Düse,\ndanach freier Schlauch", fs=3.9, color="#8A6A00")
    vs.leader(T + (-40, 0, 50), -14, -18, "Dock T3", fs=3.9)
    vs.leader(T + (70, 0, 70), 26, -16, "INDX-Träger (CNC-11)", fs=3.9); vs.leader(T + (60, 0, 185), 26, 12, "Dreieck 10 mm\n(CNC-10)", fs=3.9)
    vs.label(T + (0, 0, -6), "TCP", fs=4.4, bold=True)
    vb.leader(T + (0, 0, 190), 50, 16, "Spalt 20:\neigener Bogen", fs=3.9, color="#8A6A00")
    hm = head_mass()
    rows = [("INDX Smart Head + 1 Werkzeug", "345 g", "Bondtech"), ("Dreieck 7075, 10 mm, Fenster", f"{hm['plate']*1000:.0f} g", "CAD-Volumen"),
            ("INDX-Träger 7075", f"{hm['carrier']*1000:.0f} g", "CAD-Volumen"), ("Führungsbogen PA-CF", "10 g", "je Werkzeug"), ("6 Kugeln 1/2\" + Bolzen", "63 g", ""),
            ("Kabel-/Schlauchanteil", "80 g", "Schätzung"), ("Summe Kopf", f"{hm['total']*1000:.0f} g", "v4: 1176 g")]
    y = s.table(308, 270, [48, 18, 28], rows, header=("Masse", "", ""), fs=4.1, rh=3.6, align=["left", "right", "left"])
    y = s.note(308, y - 6, ["• Jedes Werkzeug trägt seinen Bogen. Er führt den Schlauch unter", "  der Gelenkebene nach vorn; erst hinter den vorderen Gelenken",
                            "  beginnt der freie Schlauch. So kreuzt kein Arm einen Schlauch.",
                            "• Beim Greifen fährt der Kopf gerade in −x: der Bogen des", "  gegriffenen Werkzeugs läuft in den 20-mm-Spalt, die Bögen",
                            "  der Nachbarn liegen 9 mm neben den Fingern.",
                            "• Die Finger sind unten verrippt; an der Wurzel sind sie über", "  einen 54 mm breiten Steg verbunden. Keine Brücke an der Spitze.",
                            "• Kugelbolzen stehen schräg in der optimalen Achse", f"  (hexa5.json); nötig ±{HJ['coneE']:.0f}° am Effektor, ±{HJ['coneC']:.0f}° am Wagen.",
                            "• Offen: Klemmung des Bogens am Werkzeugkopf (Bondtech-", "  Geometrie am Teil prüfen), Kraft auf die Werkzeugaufnahme."], title="Hinweise", fs=4.0, lh=3.1)
    s.note(308, y - 5, ["Bondtech liefert für den INDX ein CPAP-Kanalset (linker und", "rechter Kanal + Verteiler oben); Gebläse, Schlauch und", "Führung sind frei wählbar.",
                        "Geplant wie in v4: Gebläse WS7040 24 V mit Treiber über", "der Kammerdecke, weicher Schlauch ID 15 im Versorgungs-",
                        "strang zur Kopfrückseite, zusammen mit dem Link-Kabel.", "Der Strang läuft hinter dem Kopf zwischen den beiden",
                        "C-Armen nach oben – auf der den Schläuchen abgewandten Seite."], title="CPAP-Bauteilkühlung", fs=4.0, lh=3.1)
    s.save(pdf, os.path.join(OUT, "Blatt_04.png"))


# ------------------------------------------------------------------------------------------------ Blatt 5
def sheet5(pdf):
    s = Sheet("Docks und Filamentwege T0–T7", "D5X5-ZB-05", "1:8 / 1:4", 5, N, "Trockner → Halter im Schlauchschacht → freier Bogen → Führungsbogen → Werkzeug; keine Rollen, kein Tänzer")
    parts, info = P("ref"); k = 1 / 8
    FS = lambda p: p["grp"] in ("dock", "tube", "tube_aktiv", "bogen", "schacht", "gasse", "regal", "zufuhr", "kopf", "bett") or p["name"].startswith(("Dockriegel", "Arm_", "Pfannen_", "Schachtring_Y", "Pfosten_Schrank_h"))
    vf = View4(s, (24 + 660 * k, 30 + 440 * k), k, "front", "Schnitt in Gasse T3 (Blick von vorn), Düse z 150  1:8", (24, 278))
    vf.render(parts, (-660, 200, -440, 1100), FS, clip=-(M.tool_y(3) - 24))
    for z, t in ((M.Z_LANE1, f"z {M.Z_LANE1:.0f}\nGassen oben"), (M.Z_HOLD, f"z {M.Z_HOLD:.0f}\nHalter"), (M.Z_TIP, f"z {M.Z_TIP:.0f}\nDüsen geparkt")):
        vf.line([(-662, 0, z), (-600, 0, z)], color="0.45", lw=0.2, ls=PH, z=64); vf.label((-664, 0, z), t, fs=3.6, ha="right", color="0.25")
    for pt, dx, dy, n in (((M.X_HOLD, 0, M.Z_HOLD), -14, -12, 1), ((M.X_HOLD + 60, 0, 780), 30, 18, 2), ((M.X_ROW - 60, 0, M.Z_TIP + 185), 24, 22, 3),
                          ((M.X_ROW - 34, 0, M.Z_TIP + 45), 22, -20, 4), ((-150, 0, 560), 24, 14, 5), ((M.X_CAB + 110, 0, 70), 30, -6, 6), ((M.X_HOLD - 20, 0, 290), -14, 4, 7)):
        vf.balloon(pt, dx, dy, n)
    vf.dim((M.X_BAY, 0, M.Z_BAY1 + 30), (M.XL_IN, 0, M.Z_BAY1 + 30), 3, "h", fs=4.0, text=f"{M.XL_IN-M.X_BAY:.0f} Schacht")
    # Schlauchformen (gerechnet) in drei Lagen
    kq = 1 / 8
    vq = View4(s, (150 + 560 * kq, 138), kq, "front", "Gerechnete Schlauchformen: geparkt, Düse z 0 / 250 / 500 (Werkzeug T3, x = −127 / 0 / +127)  1:8", (150, 278))
    vq.poly([(M.X_BAY, 0, M.Z_BAY0), (M.XL_IN, 0, M.Z_BAY0), (M.XL_IN, 0, M.Z_BAY1), (M.X_BAY, 0, M.Z_BAY1)], fc="#FBF3D5", ec="0.4", lw=0.3, hull=False, z=9)
    vq.poly([(M.X_BAY, 0, M.Z_LANE_STEP), (M.X_LANE, 0, M.Z_LANE_STEP), (M.X_LANE, 0, M.Z_LANE1), (M.X_BAY, 0, M.Z_LANE1)], fc="#EFE2B0", ec="0.5", lw=0.2, hull=False, z=10)
    vq.poly([(-M.PX / 2, 0, 0), (M.PX / 2, 0, 0), (M.PX / 2, 0, M.PZ), (-M.PX / 2, 0, M.PZ)], fc="none", ec=RED, lw=0.5, ls=PH, hull=False, z=11)
    vq.line([(-166, 0, 0), (166, 0, 0)], color="0.3", lw=1.0, z=12)
    vq.poly([(M.X_ROW - 15, 0, M.Z_TIP), (M.X_ROW + 10, 0, M.Z_TIP), (M.X_ROW + 10, 0, M.Z_TIP + 113), (M.X_ROW - 15, 0, M.Z_TIP + 113)], fc="0.75", lw=0.3, hull=False, z=13)
    Pb, X0, i0 = S5.parked_tube(3)
    vq.line(Pb, color="#B58B00", lw=1.4, z=30); vq.line(X0, color="0.35", lw=0.8, z=30)
    vq.circle((M.X_HOLD, 0, M.Z_HOLD), 5, fc="k", z=31)
    rmin = []
    for (x, z, c) in ((-127.0, 0.0, "#1f77b4"), (0.0, 250.0, "#2ca02c"), (127.0, 500.0, "#d62728"), (127.0, 0.0, "#9467bd"), (-127.0, 500.0, "#ff7f0e")):
        Pa, Xa, ia = S5.active_tube((x, M.tool_y(3), z), np.eye(3), 3)
        vq.line(Pa, color="#B58B00", lw=1.4, z=32); vq.line(Xa, color=c, lw=0.9, z=32)
        vq.poly([(x - 15, 0, z), (x + 10, 0, z), (x + 10, 0, z + 113), (x - 15, 0, z + 113)], fc="0.6", lw=0.3, hull=False, z=14)
        vq.line([(x - 100, 0, z + M.H_FRAME), (x + 80, 0, z + M.H_FRAME)], color="#A84F0C", lw=1.6, z=15)
        rmin.append(ia["rmin"])
    vq.label((M.X_HOLD, 0, M.Z_HOLD - 40), "Halter", fs=3.8); vq.label((M.X_ROW, 0, M.Z_TIP - 30), "Dock", fs=3.8)
    vq.label((0, 0, -30), "Bett", fs=3.8); vq.label((-430, 0, 960), "Schacht", fs=3.8)
    vq.dim((M.X_HOLD, 0, M.Z_BAY0 - 30), (M.X_ROW, 0, M.Z_BAY0 - 30), -3, "h", fs=3.8, text=f"{M.X_ROW-M.X_HOLD:.0f}")
    s.text(150, 128, "grau: geparkt  |  blau: x −127, z 0  |  grün: x 0, z 250  |  rot: x +127, z 500  |  violett: x +127, z 0  |  orange: x −127, z 500  |  gelb: Führungsbogen", 3.8, color="0.25")
    pd, idk = P("dock3"); k4 = 1 / 4
    vt = View4(s, (300 + (-M.X_BAY + 10) * k4, 190), k4, "top", "Draufsicht Dockreihe und Gassen, Kopf an T3  1:4", (300, 278))
    vt.render(pd, (M.X_BAY - 10, M.X_ROW + 140, -230, 230), lambda p: p["grp"] in ("dock", "tube", "tube_aktiv", "bogen", "gasse", "kopf", "hexa") and "Versorgung" not in p["name"] or p["name"].startswith("Halterleiste"), clip=M.Z_TIP + 640)
    for kk in range(M.N_TOOLS):
        vt.label((M.X_BAY - 22, M.tool_y(kk), 0), f"T{kk}", fs=4.4, bold=True, color=cad5.TCOL[kk])
    vt.dim((M.X_ROW + 60, M.tool_y(0), 0), (M.X_ROW + 60, M.tool_y(7), 0), 26, "v", fs=4.0, text=f"{7*M.PITCH:.0f} = 7 × {M.PITCH:.0f}")
    tj = HJ["tube"]
    rows = [("Schlauch", "PTFE 4 × 2, ein Stück vom Trockner bis ins Werkzeug"),
            ("freie Länge", f"{M.TUBE_L:.0f} mm zwischen Halter und Bogenende, für alle 8 gleich"),
            ("Führungsbogen", f"R{M.BOW_R:.0f} über {M.BOW_ANG:.0f}° + {M.BOW_STRAIGHT:.0f} gerade, am Werkzeug geklemmt"),
            ("geparkt", f"Schlaufe in der Gasse, Scheitel z {tj['park']['apex']:.0f}, kleinster Radius {tj['park']['rmin']:.0f}"),
            ("aktiv, Kopf senkrecht", "kleinster Radius 60 (linker Rand oben, fernstes Werkzeug), sonst ≥ 85"),
            ("aktiv, alle zulässigen Posen", f"Luft zum Arm ≥ {tj['act_arm'][0]:.0f} mm, zu geparkten Schläuchen ≥ {tj['act_tube'][0]:.0f} mm"),
            ("Andocken", f"Arme / Pfannen gegen Nachbarbögen und -schläuche ≥ {tj['dock'][0]:.0f} mm"),
            ("Z-Hub 500", "steckt in der Form des Bogens: bei z 500 steigt er bis z ≈ 930, bei z 0 liegt er flach")]
    y = s.table(150, 112, [34, 110], rows, header=("Schlauch (gerechnet als Biegestab, v5/tube5.py)", ""), fs=4.0, rh=3.5, bold_first=True)
    leg = [("1", "Schlauchhalter (PC4-Kupplung, fest) auf der Halterleiste, zeigt nach oben"), ("2", "Gasse: Trennbleche halten jeden Schlauch in seiner Bahn"),
           ("3", "Führungsbogen am Werkzeug"), ("4", "Dock (Bondtech) an der Dockleiste, Dockriegel z 320"),
           ("5", "aktiver Schlauch: freier Bogen aus der Gasse zum Kopf"), ("6", "Trockner, 2 × 4 Spulen, auf Auszügen nach vorn"), ("7", "Zufuhr vom Trockner durch den Schachtboden")]
    s.table(300, 112, [6, 100], leg, header=("Pos.", "Benennung"), fs=4.0, rh=3.5)
    s.note(150, 70, ["• Prinzip wie beim Prusa CORE One mit INDX und beim XL: feste Halter, gleich lange Schläuche, freie Bögen. Unterschied: die Schläuche gehen",
                     "  nach vorn zur Dockseite weg und nicht über den Kopf nach hinten – sie kreuzen deshalb kein Bewegungssystem.",
                     "• Die Trennbleche sind die einzige Führung. Ohne sie legt sich der aktive Schlauch im Schacht quer über die Nachbarschlaufen (gerechnet).",
                     "• Am linken Rand oben mit 20° Neigung zur Dockseite wird der Radius für das fernste Werkzeug klein (28 mm) → dort auf 10° begrenzen.",
                     "• Offen: Schlauchformen am Muster prüfen (eine Gasse, ein Werkzeug); Steifigkeit des Schlauchs bei 60 °C; Schlauchreserve für die Auszüge."],
           title="Hinweise", fs=4.0, lh=3.15)
    s.save(pdf, os.path.join(OUT, "Blatt_05.png"))


SHEETS = {1: sheet1, 2: sheet2, 3: sheet3, 4: sheet4, 5: sheet5}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--only", default=""); a = ap.parse_args()
    only = [int(x) for x in a.only.split(",") if x]
    try:
        from . import sheets5b
        SHEETS.update(sheets5b.SHEETS)
    except ImportError:
        pass
    fn = os.path.join(OUT, "D5X-TC_v5_Zeichnungssatz.pdf" if not only else "D5X-TC_v5_teil.pdf")
    with PdfPages(fn) as pdf:
        for no, f in sorted(SHEETS.items()):
            if only and no not in only: continue
            f(pdf); print("Blatt", no, "fertig", flush=True)
        pdf.infodict()["Title"] = "D5X-TC v5 Zeichnungssatz"
    print(fn, os.path.getsize(fn) // 1024, "kB")


if __name__ == "__main__":
    main()
