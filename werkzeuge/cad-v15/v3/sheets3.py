"""D5X-TC v3 - Zeichnung (5 Blaetter A3).   python3 -m v3.sheets3"""
import json, math, os
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, FancyArrowPatch, Polygon
import matplotlib
from . import machine3 as M
from .dwg3 import Sheet, View, PH, DS
from .scene3 import build, bx, tf, tw, tw_axes, eff_outline, head_mass, tube_path, tube_active_max, plen, HX, BED, TCOL, C
from .kin3 import Hexa, rot_tilt

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "out")
N = 5
RED, BLUE = "#C00000", "#1F4E79"
HJ = json.load(open(os.path.join(OUT, "hexa3.json")))
REF, INFO = build()
grp = lambda *g: (lambda it: it["grp"] in g)
notgrp = lambda *g: (lambda it: it["grp"] not in g)


def arrow(s, p0, p1, color="k", lw=0.7, ms=6, ls="-"):
    s.ax.add_patch(FancyArrowPatch(p0, p1, arrowstyle="-|>", mutation_scale=ms, lw=lw, color=color, linestyle=ls, zorder=80))


# ------------------------------------------------------------------------------------------------
def sheet1(pdf):
    s = Sheet("Gesamtzeichnung v3", "D5X3-ZB-01", "1:15 / 1:10", 1, N, "Vorder-, Seiten- und Draufsicht; Paneele und Türen nicht dargestellt")
    k = 1 / 15
    yg = 148.0
    vf = View(s, (88, yg - M.Z_CASTER * k), k, "front", "Vorderansicht  1:15", (24, 278))
    vl = View(s, (193, yg - M.Z_CASTER * k), k, "left", "Seitenansicht von links  1:15", (160, 278))
    vt = View(s, (150, 80), 0.1, "top", "Draufsicht  1:10  (ohne Decke, Kopfring, Antriebe, Schlauchweiche)", (82, 128))
    vf.scene(REF, notgrp("geh"))
    vl.scene(REF, lambda it: it["grp"] not in ("geh",) and not it["name"].endswith("_L") and "Guertel_Y_-" not in it["name"])
    low, _ = build(tcp=(0, 0, 100), bed_z=-400.0)
    vl.scene([i for i in low if i["name"] in ("Bettmodul_Huelle", "Band", "Bettstern")], phantom=True, z0=30)
    vt.scene(REF, lambda it: it["grp"] not in ("geh", "antrieb") and "Kopfring" not in it["name"] and it["grp"] != "weiche")
    for v, w in ((vf, M.PX), (vl, M.PY)):
        v.poly([(-w / 2, -M.Z_BED), (w / 2, -M.Z_BED), (w / 2, M.Z_DELTA), (-w / 2, M.Z_DELTA)], fc="none", ec=RED, lw=0.6, ls=PH, z=60, hull=False)
    vt.poly([(-M.PX / 2, -M.PY / 2), (M.PX / 2, -M.PY / 2), (M.PX / 2, M.PY / 2), (-M.PX / 2, M.PY / 2)], fc="none", ec=RED, lw=0.6, ls=PH, z=60, hull=False)
    xr = -M.X_CON
    zs = [M.Z_CASTER, M.Z_FLOOR, 0.0, M.Z_CEIL, M.Z_TOP + 3]
    for a, b in zip(zs[:-1], zs[1:]):
        vf.dim((xr, a), (xr, b), -4, "v", fs=4.4)
    vf.dim((xr, M.Z_CASTER), (xr, M.Z_TOP + 3), -11, "v", fs=5.6)
    vf.dim((-M.X_CON, M.Z_CASTER), (M.X_CON, M.Z_CASTER), -5, "h", fs=5.0, suffix=" mit Konsolen")
    vf.dim((-M.X_OUT, M.Z_TOP + 3), (M.X_OUT, M.Z_TOP + 3), 4, "h", fs=5.0)
    vf.dim((M.PX / 2, -M.Z_BED), (M.PX / 2, M.Z_DELTA), 3, "v", fs=4.2, color=RED, text="500 Druckhöhe")
    vf.zlevel(0.0, M.X_CON, M.X_CON + 5, "Z0 = Band oben\n745 über Boden", fs=4.0)
    vl.dim((-M.Y_B, M.Z_CASTER), (-M.Y_F, M.Z_CASTER), -5, "h", fs=5.0)
    vl.label((0, -400 - 30), "Bett unten (z −400)", fs=3.8, color="0.35")
    for z, t in ((M.Z_LINTEL, f"Querriegel z {M.Z_LINTEL:.0f}"), (M.RING_Z[2], f"Gürtelring z {M.RING_Z[2]:.0f}"), (M.RING_Z[0], "Gürtelring z −215")):
        vl.zlevel(z, 380, 470, t, fs=3.8)
    vt.dim((-M.X_OUT, M.Y_F), (M.X_OUT, M.Y_F), -4, "h", fs=4.6)
    vt.dim((M.X_CON, M.Y_F), (M.X_CON, M.Y_B), 4, "v", fs=4.6)
    for i, phi in enumerate(M.TOW_ANG):
        u, t = tw_axes(i)
        vt.label((M.TOW_R - 85) * u[:2], "ABC"[i], fs=6.5, bold=True)
    # Aenderungsmarken
    bl = [(vf, (0, INFO["pf"][2] - 15), 30, 16, 1), (vf, (-300, M.RING_Z[2]), -22, 12, 2), (vf, (150, M.Z_LINTEL), 34, -8, 3),
          (vf, (-100, M.Z_TIP + 30), -34, -22, 4), (vf, (60, M.Z_DRIVE), 26, 10, 5), (vl, (250, M.Z_TUBE), 16, 16, 6),
          (vl, (-150, -40), -14, -22, 7), (vf, (-530, 260), -6, 22, 8)]
    for v, P, dx, dy, n in bl:
        v.balloon(P, dx, dy, n)
    hm = head_mass(); ch = M.chamber()
    rows = [("Bauart", "Hexapod-Delta (6 Wagen, 6 Einzelarme) + 3-PRS-Kippbett + Förderband"),
            ("Druckraum", "254 × 235 × 500 mm (Bett 400 + Kopf 100)"),
            ("Kopfneigung", "allseitig ≥ 20° (Ecken), 30–32,5° Kern, 37,5° Mitte (z 0…100)"),
            ("Bettkippung", "±15° allseitig"),
            ("Werkzeuge", "8 × Bondtech INDX, Dockleiste für 12, Teilung 41"),
            ("Außenmaß", f"{2*M.X_OUT:.0f} × {M.Y_B-M.Y_F:.0f} × {M.HEIGHT:.0f} mm (v2: 792 × 780 × 1666)"),
            ("mit Konsolen", f"Breite {2*M.X_CON:.0f} mm"),
            ("Kammer", f"{ch['V']:.2f} m³, max. 60 °C (INDX-Grenze), Verlust 60/20 °C ca. {ch['Q60']:.0f} W"),
            ("Kopfmasse", f"ca. {hm['total']:.2f} kg (Dreieck {hm['size'][0]:.0f} × {hm['size'][1]:.0f}, {hm['m_tri']*1000:.0f} g)"),
            ("Achsen", "6 Delta-Wagen A1…C2 + 3 Bettbeine U V W + Band")]
    y = s.table(242, 280, [24, 138], rows, header=("Kenndaten v3", ""), fs=4.5, rh=4.0, bold_first=True)
    ch_rows = [("1", "Effektor-Dreieck größer: Gelenkpaare 130 statt 80, Gelenkebene 188 statt 178 (Blatt 2)"),
               ("2", "3 Gürtelringe 40×40 (z −215 / 200 / 575) + Turmanker an der Turmrückseite (Blatt 4)"),
               ("3", "Querriegel vorn von z 40 auf z 200: Türteilung neu, untere Tür gibt auch die Docks frei"),
               ("4", "Docks 70 höher (Düse geparkt z 80): frei über der gekippten Bettkante (Blatt 3)"),
               ("5", "Delta-Motoren mit Federdruckbremse (Kopf sinkt stromlos sonst auf das Teil)"),
               ("6", "Schlauchweiche auf dem Querriegel: jeder Schlauch ≥ R34, festes Führungsrohr (Blatt 3)"),
               ("7", "Infinity Bed: 377 × 333 × 91 ist das Paketmaß → nur Hüllraum-Obergrenze, 230-V-Gerät"),
               ("8", "Kühlbetrieb: Abluftlüfter + Zuluftklappe über den Filter (Blatt 4); Speicherrollen Ø76")]
    y = s.table(242, y - 5, [7, 155], ch_rows, header=("Nr.", "Änderung gegen v2 (rote Marken)"), fs=4.4, rh=4.0)
    s.note(242, y - 6, ["Rot gestrichelt: Druckraum. Hellblau: neue Rahmenteile (Gürtelringe, Querriegel). Rot: Turmanker.",
                        "Farbige Linien: Filamentschläuche T0–T7. Bett in Phantomlinie: unterste Stellung.",
                        "Darstellung aus dem Parametermodell v3 (machine3.py) – Hüllkörper, keine Fertigungskonturen.",
                        "Nach Rückmeldung: CAD-Zwilling, Kollisionsprüfung und Fertigungsblätter auf v3 nachziehen."], fs=4.3, lh=3.3)
    s.save(pdf, os.path.join(OUT, "Blatt_01.png"))


# ------------------------------------------------------------------------------------------------
def tri_shape(hexa, margin=17.0):
    from scipy.spatial import ConvexHull
    pts = np.array([(b[0] + margin * math.cos(a), b[1] + margin * math.sin(a)) for b in hexa.B for a in np.linspace(0, 2 * math.pi, 24, endpoint=False)])
    return pts[ConvexHull(pts).vertices]


def sheet2(pdf):
    s = Sheet("Kopf und Kinematik v3", "D5X3-ZB-02", "1:2 / 1:10", 2, N, "Effektor-Dreieck mit INDX mittig, Vergleich v2, Neigekarte, Bezug zum Video")
    k = 0.5
    # ---- Draufsicht Effektor
    vt = View(s, (82, 203), k, "top", "Draufsicht Effektor  1:2  (v2-Kontur grau gestrichelt)", (24, 278))
    o3, o2 = tri_shape(HX), tri_shape(Hexa(), 15.0)
    vt.poly(o3, fc="#F6D5CF", ec="k", lw=0.5, hull=False, z=20)
    vt.poly(o2, fc="none", ec="0.45", lw=0.4, ls=DS, hull=False, z=22)
    op = [(-26, -40), (26, -40), (26, 44), (-26, 44)]
    vt.poly(op, fc="white", ec="k", lw=0.4, hull=False, z=23)
    yfr = o3[:, 1].min()
    vt.poly([(-10, yfr - 1), (10, yfr - 1), (10, -39), (-10, -39)], fc="white", ec="white", lw=0.6, hull=False, z=24)
    vt.line([(-10, yfr), (-10, -40)], lw=0.4, z=25); vt.line([(10, yfr), (10, -40)], lw=0.4, z=25)
    vt.poly([(-24, yfr + 30), (24, yfr + 30), (24, yfr + 44), (-24, yfr + 44)], fc="#9DB7DD", ec="k", lw=0.4, hull=False, z=26)
    vt.leader((-20, yfr + 37), -40, -34, "Brücke über den Schlitz,\nverschraubt (Steifigkeit)", fs=3.9)
    b = M.INDX_BOX
    vt.poly([(b[0], b[2]), (b[1], b[2]), (b[1], b[3]), (b[0], b[3])], fc="none", ec=BLUE, lw=0.5, ls=DS, hull=False, z=30)
    vt.label((0, 22), "INDX\n(Hülle)", fs=4.2, color=BLUE)
    vt.circle((0, 0), 3.0, ec=RED, lw=0.5, z=46); vt.cross((0, 0), 7)
    vt.circle((0, 0), M.R_EFF, lw=0.25, ls=DS)
    for j, nm in enumerate(HX.names):
        P = HX.B[j][:2]
        vt.circle(P, 6.35, fc=C["steel"], lw=0.4, z=41); vt.cross(P, 9)
        d = P / np.linalg.norm(P)
        vt.label(P + d * 26, nm, fs=5.0, bold=True)
    for kx in (-82, -41, 41, 82):
        vt.circle((kx, 0), 4.0, fc="none", ec=TCOL[1], lw=0.5, ls=DS, z=42)
    vt.leader((82, 0), 14, -14, "Schläuche der Nachbar-\nwerkzeuge beim Andocken\n(unter dem Dreieck)", fs=3.9, color=TCOL[1])
    A1, A2, C1, C2 = HX.B[0][:2], HX.B[1][:2], HX.B[4][:2], HX.B[5][:2]
    vt.dim(C1, C2, 9, "h", fs=4.6, text=f"{2*M.P_EFF:.0f} (v2: 80)")
    vt.dim((0, 0), (0, M.R_EFF), 0.1, "v", fs=4.2, text="r 65")
    vt.dim((o3[:, 0].min(), yfr), (o3[:, 0].max(), yfr), -7, "h", fs=4.6, text=f"{o3[:,0].max()-o3[:,0].min():.0f}  (v2: 171)")
    vt.dim((o3[:, 0].min(), yfr), (o3[:, 0].min(), o3[:, 1].max()), -6, "v", fs=4.6, text=f"{o3[:,1].max()-yfr:.0f}  (v2: 153)")
    vt.dim((-10, yfr + 52), (10, yfr + 52), 0.1, "h", fs=3.8, text="20")
    vt.label((0, yfr - 22), "vorn: Docks  ↓", fs=4.6, color="0.3")
    # ---- Seitenansicht Kopf
    T0 = np.array([0.0, 0.0, 0.0])
    vs = View(s, (208, 146), k, "left", "Seitenansicht von links  1:2", (150, 278))
    yb0, yb1 = o3[:, 1].min(), o3[:, 1].max()
    H = M.H_FRAME
    vs.poly(bx(-10, 10, b[2], b[3], 0, b[5]), fc="#B9BBC0", lw=0.4)
    vs.poly(bx(-5, 5, -12.5, 12.5, 0, M.TOOL_H), fc="#E3E4E7", lw=0.3, z=21)
    vs.poly(bx(-5, 5, 66, 74, 14, H - 10), fc=C["cnc"], lw=0.3, z=22); vs.poly(bx(-5, 5, 62, 74, 14, 52), fc=C["cnc"], lw=0.3, z=22)
    vs.poly(bx(-5, 5, yb0, yb1, H - 20, H - 10), fc="#F6D5CF", lw=0.5, z=23)
    for P in (HX.B[4], HX.B[1], HX.B[0]):
        vs.circle((0, P[1], H), 6.35, fc=C["steel"], lw=0.4, z=41)
        vs.poly(bx(-3, 3, P[1] - 3, P[1] + 3, H - 10, H - 5), fc=C["steel"], lw=0.3, z=40)
    arc = [(0, -M.TUBE_R + M.TUBE_R * math.cos(a), M.TOOL_H + M.TUBE_R * math.sin(a)) for a in np.linspace(0, math.pi / 2, 16)]
    vs.line(arc + [(0, -150, M.TOOL_H + M.TUBE_R + 8)], color=TCOL[3], lw=1.3, z=44)
    vs.line([(-80, H), (120, H)], lw=0.25, ls=PH, color="0.3")
    vs.cross((0, 0, 0), 5); vs.label((0, 0, -7), "TCP", fs=4.6, bold=True)
    vs.dim((0, -110, 0), (0, -110, H), -3, "v", fs=4.8, text="188 Gelenkebene (v2: 178)")
    vs.dim((0, -92, 0), (0, -92, H - 20), -3, "v", fs=4.2, text="168 Unterkante")
    vs.dim((0, 86, 0), (0, 86, b[5]), -3, "v", fs=4.2, text="152,5 INDX")
    vs.dim((0, 104, 0), (0, 104, M.TOOL_H), -3, "v", fs=4.2, text="115 Einlauf")
    vs.dim((0, b[3], 0), (0, b[2], 0), -9, "h", fs=4.2, text="78,5")
    vs.leader((0, -45, M.TOOL_H + 36), 2, -34, "aktiver\nSchlauch,\nBogen R34", fs=4.0, color=TCOL[3])
    vs.leader((0, 70, 90), -22, -62, "INDX-Hänger\n(Fenster, Ziel 180 g)", fs=4.0)
    vs.leader((0, HX.B[4][1], H), -4, 16, "Kugel 1/2\", Bolzen schräg (Achsen: hexa3.json)", fs=4.0)
    # ---- Neigepose aus dem Modell
    kk = 0.1
    tl, itl = build(tcp=(0, 0, 30), head=(270, 30), bed_z=-60, bed_tilt=(270, 12))
    vk = View(s, (345, 178), kk, "left", "Kopf 30° nach vorn, Bett 12°  1:10", (296, 278), clip=(294, 150, 408, 274))
    vk.scene(tl, lambda it: it["grp"] in ("turm", "hexa", "kopf", "bett", "dock", "anker") and "Motor_Bett" not in it["name"] and it["name"] not in ("Turm_B", "Schiene_BL", "Schiene_BR"))
    zc = itl["zc"]
    s.text(296, 146, "Wagenhöhen A1 A2 B1 B2 C1 C2:  " + "  ".join(f"{z:.0f}" for z in zc), 4.0, color="0.25")
    s.text(296, 142, "Neigung entsteht nur durch Höhenversatz der 6 Wagen (wie im Video).", 4.0, color="0.25")
    # ---- Neigekarte
    tm = HJ["tmap"]
    xs = sorted({float(q.split(",")[0]) for q in tm}); ys = sorted({float(q.split(",")[1]) for q in tm})
    x0, y0, cw, chh = 152, 62, 13.0, 6.2
    s.text(x0, y0 + len(ys) * chh + 9, "Neigung allseitig (Grad), gültig für TCP z 0…100", 6.0, bold=True)
    s.text(x0, y0 + len(ys) * chh + 4.8, "Grenzen: Gelenkkegel Effektor 55° / Wagen 40°, Armwinkel 65°", 4.2, color="0.3")
    cmap = matplotlib.colormaps["Blues"]
    for iy, yv in enumerate(ys):
        for ix, xv in enumerate(xs):
            v_ = tm[f"{xv:.1f},{yv:.1f}"]
            s.ax.add_patch(Rectangle((x0 + ix * cw, y0 + iy * chh), cw, chh, fc=cmap(0.12 + 0.75 * (v_ - 15) / 25), ec="white", lw=0.4, zorder=10))
            s.text(x0 + ix * cw + cw / 2, y0 + iy * chh + chh / 2, f"{v_:.1f}".replace(".", ","), 4.6, ha="center", color="white" if v_ > 29 else "k")
    s.text(x0 + len(xs) * cw / 2, y0 - 2.5, "vorn (Docks)  |  x −127 … +127", 4.2, ha="center")
    s.text(x0 - 2, y0 + len(ys) * chh / 2, "y −117,5 … +117,5", 4.2, ha="right", rot=90)
    s.note(x0, y0 - 8, ["Nach vorn zu den Docks bleibt die Neigung am vorderen Rand zusätzlich begrenzt",
                        "(Dreieck über der Schlauchweiche) – Karte dafür nach dem CAD-Abgleich."], fs=4.0, lh=3.0, color="0.3")
    # ---- Vergleichstabelle
    rows = [("Gelenkpaar-Abstand Effektor", "80", "130"), ("Gelenkebene über Düse", "178", "188"),
            ("Fehler Düse je 1 mm Wagenfehler*", "Median 4,7 / max 7,9", "Median 3,6 / max 4,7"),
            ("Neigefehler je 1 mm Wagenfehler*", "3,1°", "1,7°"),
            ("nötiger Gelenkkegel Effektor / Wagen", "53° / 32°", "54,5° / 33°"),
            ("Wagenhub (Gelenkhöhe)", "415 … 794", "420 … 825"), ("Armwinkel max.", "62°", "64°"),
            ("Schlauchbogen am Werkzeug", "R22", "R34"), ("Dreieck (B × T) / Schlitz vorn", "171 × 153 / 40", "212 × 188 / 20 + Brücke"),
            ("Kopfmasse", "1,17 kg", f"{head_mass()['total']:.2f} kg".replace(".", ","))]
    y = s.table(24, 122, [56, 33, 33], rows, header=("Kennwert", "v2", "v3"), fs=4.5, rh=4.2)
    s.text(24, y - 3, "* ungünstigste Vorzeichen an allen 6 Wagen gleichzeitig; Raster über den Druckraum,", 3.8, color="0.3")
    s.text(24, y - 6, "  eben und 20° geneigt. Gleiche Rechnung für v2 und v3 (v3/study_hexa.py).", 3.8, color="0.3")
    s.note(296, 132, ["Übernommen: 6 Wagen / 6 Einzelarme, Neigen nur über Wagenversatz;",
                        "neu: Vorspannfeder je Armpaar gegen Gelenkspiel (im Video gut zu sehen).",
                        "Nicht übernehmbar: Gelenke tief neben der Düse (im Video ca. 30–40 mm",
                        "über der Düse). Mit Dockreihe (Teilung 41) stünden sie in den Nachbar-",
                        "werkzeugen. Tiefe Gelenke brächten v. a. kleinere Gelenkwinkel (44° statt",
                        "53°), bei der Genauigkeit wenig. Deshalb bleibt das Dreieck über den",
                        "Werkzeugen und bekommt stattdessen die breitere Gelenkbasis.",
                        "Variante B (INDX vorn am tiefen Effektor, Gelenke dahinter) gerechnet:",
                        "Fehler max 12,9, Wagenhub 540, Armwinkel 75° → verworfen."],
           title="Bezug zum Video (6-Achs-Kossel)", fs=4.2, lh=3.3)
    s.save(pdf, os.path.join(OUT, "Blatt_02.png"))


# ------------------------------------------------------------------------------------------------
def sheet3(pdf):
    s = Sheet("Docks, Kippbett, Filamentwege T0–T7", "D5X3-ZB-03", "1:3 / 1:7", 3, N, "Schnitt durch T0 beim Andocken; Schlauchweg je Werkzeug vom Trockner bis zum Einlauf")
    k = 1 / 3
    vs = View(s, (74, 150), k, "left", "Schnitt durch T0 (Seitenansicht von links)  1:3", (24, 278), clip=(22, 106, 196, 274))
    X = M.tool_x(0)
    yf = M.Y_FRONT_IN - 20
    S_ = lambda P, **kw: vs.poly(P, **kw)
    # Bett waagerecht + gekippt
    ex, ey, eh = M.BED_ENV
    S_(bx(-10, 10, -ey / 2, ey / 2, -eh, -1.5), fc="#8A8D93", lw=0.4, z=12)
    S_(bx(-10, 10, -M.PY / 2, M.PY / 2, -1.5, 0), fc=C["pei"], lw=0.3, z=13)
    bk = BED.solve(90, 15, 0.0)
    for (pts, col) in ((bx(-ex / 2, ex / 2, -ey / 2, ey / 2, -eh, 0), "0.35"),):
        Q = tf(pts, bk["R"], bk["p"])
        vs.poly(Q, fc="none", ec=RED, lw=0.5, ls=PH, z=50)
    top = max(tf(bx(-ex / 2, ex / 2, -ey / 2, -ey / 2, 0, 0), bk["R"], bk["p"]), key=lambda p: p[2])
    # Rahmen vorn
    S_(bx(-10, 10, yf - 20, yf + 20, M.Z_LINTEL - 20, M.Z_LINTEL + 20), fc="#BFD7EA", lw=0.5, z=15)
    S_(bx(-10, 10, M.Y_F, M.Y_F + 6, M.Z_LINTEL + 20, 380), fc="#DCEEF7", lw=0.3, z=14)
    S_(bx(-10, 10, M.Y_F, M.Y_F + 6, -120, M.Z_LINTEL - 20), fc="#DCEEF7", lw=0.3, z=14)
    S_(bx(-10, 10, yf - 20, M.Y_EXIT - 2, M.Z_TUBE - 6, M.Z_TUBE + 8), fc="#FBE3BF", lw=0.4, z=16)
    S_(bx(-10, 10, M.BAR_Y - 7.5, M.BAR_Y + 7.5, M.BAR_Z - 7.5, M.BAR_Z + 7.5), fc=C["prof"], lw=0.4, z=17)
    S_(bx(-10, 10, M.BAR_Y - 5, yf + 20, M.BAR_Z + 7.5, M.Z_LINTEL - 20), fc=C["cnc"], lw=0.3, z=16)
    S_(bx(-10, 10, M.Y_TOOL - 50.7, M.Y_TOOL - 16.1, M.Z_TIP + 11.6, M.Z_TIP + 80.9), fc=C["druck"], lw=0.4, z=18)
    # Kopf am Dock
    zt = M.Z_TIP - 2.0
    b = M.INDX_BOX
    o3 = tri_shape(HX)
    def head(y0, phantom=False):
        kw = dict(fc="none", ec="0.4", ls=PH, lw=0.35) if phantom else dict(lw=0.4)
        f = (lambda c: "none") if phantom else (lambda c: c)
        vs.poly(bx(-10, 10, y0 + b[2], y0 + b[3], zt, zt + b[5]), **{**kw, "fc": f("#B9BBC0")}, z=20)
        vs.poly(bx(-10, 10, y0 + o3[:, 1].min(), y0 + o3[:, 1].max(), zt + M.H_FRAME - 20, zt + M.H_FRAME - 10), **{**kw, "fc": f("#F6D5CF")}, z=22)
        if not phantom:
            vs.poly(bx(-5, 5, y0 + 66, y0 + 74, zt + 14, zt + M.H_FRAME - 10), fc=C["cnc"], lw=0.3, z=21)
            vs.poly(bx(-5, 5, y0 - 12.5, y0 + 12.5, zt, zt + M.TOOL_H), fc="#E3E4E7", lw=0.3, z=21)
            for P in (HX.B[4], HX.B[1], HX.B[0]):
                vs.circle((0, y0 + P[1], zt + M.H_FRAME), 6.35, fc=C["steel"], lw=0.4, z=41)
    head(M.Y_TOOL); head(M.Y_TOOL + M.PRE_Y, True)
    tp = tube_path(0)
    vs.line(tp["arc1"] + tp["st1"], color=TCOL[0], lw=1.4, z=45)
    for z, t in ((zt + M.H_FRAME - 20, f"z {zt + M.H_FRAME - 20:.0f}  Dreieck-Unterkante beim Andocken"), (M.Z_TUBE, f"z {M.Z_TUBE:.0f}  Schlauchebene (Weiche z {M.Z_TUBE-6:.0f}–{M.Z_TUBE+8:.0f})"),
                 (M.Z_LINTEL, f"z {M.Z_LINTEL-20:.0f}–{M.Z_LINTEL+20:.0f}  Querriegel"), (M.BAR_Z, f"z {M.BAR_Z:.0f}  Dockleiste"), (M.Z_TIP, f"z {M.Z_TIP:.0f}  Düsen geparkt (v2: z 10)")):
        vs.line([(0, 150, z), (0, -140, z)], color="0.45", lw=0.2, ls=PH, z=64)
        vs.label((0, 150, z), t, fs=4.0, ha="left", va="bottom", color="0.25", dy=0.3)
    vs.label((0, 150, 0), "z 0  Band, Bett oben", fs=4.0, ha="left", va="bottom", color="0.25", dy=0.6)
    vs.dim((0, M.Y_TOOL, zt), (0, M.Y_TOOL + M.PRE_Y, zt), -5, "h", fs=4.0, text="26")
    vs.dim((0, -262, M.Z_TUBE + 8), (0, -262, zt + M.H_FRAME - 20), 0.1, "v", fs=4.0, text="9")
    vs.circle((0, top[1], top[2]), 2.5, fc=RED, ec=RED, z=75)
    vs.leader((0, top[1], top[2]), -56, 14, f"Bett oben, 15° nach hinten gekippt\n(rot, Hüllraum Paketmaß): Vorderkante\nsteigt bis z +{top[2]:.0f}, schräg gekippt bis z +65", fs=4.0, color=RED)
    vs.leader((0, M.Y_TOOL - 34, M.Z_TIP + 30), 10, -34, "Dock T0", fs=4.0)
    vs.leader((0, M.Y_TOOL - 26, M.Z_TIP + M.TOOL_H + 27), -30, 40, "Schlauchbogen R34,\nAnschlagring am Austritt", fs=4.0, color=TCOL[0])
    vs.leader((0, -325, M.Z_LINTEL - 20), -6, -26, "Querriegel", fs=4.0)
    vs.leader((0, M.Y_F + 3, 330), -10, 6, "Tür oben", fs=4.0); vs.leader((0, M.Y_F + 3, -70), -10, -8, "Tür unten", fs=4.0)
    vs.leader((0, M.Y_TOOL + M.PRE_Y + 40, zt + 90), -30, 34, "Kopf auf Vorposition\n(Phantom)", fs=4.0)
    vs.label((0, 0, -50), "Infinity Bed – Hüllraum max. (Paketmaß 377,4 × 332,9 × 91,4)", fs=4.0, color="white")
    # ---- Draufsicht Filamentwege
    k7 = 1 / 7
    vt = View(s, (306, 214 - 39 * k7), k7, "top", "Draufsicht Filamentwege  1:7", (206, 278))
    vt.scene(REF, lambda it: it["grp"] in ("rahmen", "turm", "schrank", "trockner", "dock", "weiche") and "Kopfring" not in it["name"]
             and "Grundrahmen" not in it["name"] and it["name"] != "Grundplatte" and not it["name"].startswith("Schrank"), mono="#F3F4F5", lw=0.2)
    vt.poly([(-M.PX / 2, -M.PY / 2), (M.PX / 2, -M.PY / 2), (M.PX / 2, M.PY / 2), (-M.PX / 2, M.PY / 2)], fc="none", ec=RED, lw=0.5, ls=PH, z=60, hull=False)
    rows = []
    for kx in range(M.N_TOOLS):
        p = tube_path(kx); c = TCOL[kx]
        pts = [q[:2] for q in p["arc1"] + p["st1"] + p["arc2"] + p["st2"]] + [p["buf"][1][:2], p["buf"][3][:2], p["dry"][2][:2], p["dry"][3][:2]]
        if kx == 3:
            pts = [(0, 0), (p["x"], M.Y_EXIT)] + pts[len(p["arc1"]):]
        vt.line(pts, color=c, lw=0.9, z=70)
        vt.circle(p["dry"][3][:2], 9, fc=c, lw=0.3, z=71)
        vt.label(p["dry"][3][:2], f"T{kx}", fs=4.2, dy=3.2, color=c, bold=True)
        La = tube_active_max(kx)
        rows.append((f"T{kx}", ("links " if kx < 4 else "rechts ") + str(p["j"] + 1), f"{p['x']:+.1f}".replace(".", ","), f"{p['ly']:.0f}", f"{plen(p['dry']):.0f}",
                     f"{plen(p['buf'][1:]):.0f}", f"{plen(p['st1']) + plen(p['arc2']) + plen(p['st2']) + plen(p['buf'][:2]):.0f}", f"{plen(p['arc1']):.0f}", f"{La:.0f}", f"{La - plen(p['arc1']):.0f}"))
    vt.label((-536, 180), "Trockner links\n(Platz 240 × 480 × 330)", fs=3.8)
    vt.label((536, 180), "Trockner rechts", fs=3.8)
    vt.leader((465, -300), 6, -8, "Schlauchspeicher R", fs=4.0)
    vt.leader((-250, -292), -6, -12, "Schlauchweiche: 4 Bahnen je Seite", fs=4.0)
    vt.leader((0, 0), 18, 14, "T3 aktiv auf dem Kopf", fs=4.0)
    y = s.table(204, 144, [9, 15, 13, 12, 17, 17, 22, 15, 15, 18], rows,
                header=("Wz.", "Trockner", "Dock x", "Bahn y", "Tr.→Sp.", "im Speicher", "Führung fest", "geparkt", "aktiv max", "aus Speicher"),
                fs=4.1, rh=3.6, align=["left", "left", "right", "right", "right", "right", "right", "right", "right", "right"])
    mx = max(float(r[-1]) for r in rows)
    s.note(204, y - 4, ["Längen in mm (Mittellinie); Speicherschlaufe nicht eingerechnet. Vorrat je Weg 500 (Hub 250),",
                        f"größter Bedarf {mx:.0f}. Kleinster Radius im ganzen Weg R34 (v2: R22 am Werkzeug, R15 an den Speicherrollen).",
                        "Aufbau je Weg: Trockner → PTFE 4×2 → Speicher (Pendelrolle Ø76, Konstantkraftfeder) → festes Führungsrohr",
                        "PTFE 8×6 durch die Seitenwand in die Schlauchweiche bis zum Austritt über dem Dock; der 4×2-Schlauch",
                        "gleitet darin. Kein PC4-Schott im Gleitweg (klemmt). Anschlagring am Schlauch hält geparkt den Bogen R34.",
                        "Offen: Zugkraft des Speichers am Kopf (Ziel < 1,5 N) → erst Funktionsmuster mit einem Weg bauen."], fs=4.1, lh=3.1)
    s.note(24, 100, ["• Docks 70 höher: Düse geparkt z 80, Andocken auf z 78. Die Bettkante steigt bei 15° Kippung",
                     "  höchstens auf z +65 – parkende Werkzeuge und der andockende Kopf bleiben in jeder Bettstellung frei.",
                     "  In v2 (Düse z 10, Kopf z 8) lag die gekippte Bettkante im Kopf; die Pose fehlte in der Prüfung.",
                     "• Das Dreieck fährt 9 mm über der Schlauchweiche an; die Schläuche der Nachbarwerkzeuge liegen",
                     "  darunter. Der aktive Schlauch läuft unter dem Dreieck nach vorn zum Austritt über seinem Dock.",
                     "• Untere Tür (bis z 180) gibt Bett, Auswurfbehälter und Docks frei; obere Tür den Kopfraum.",
                     "• Beim Drucken am vorderen Rand bleibt die Vorneigung des Kopfs begrenzt (Dreieck gegen",
                     "  Schlauchweiche) – die Grenzkarte dafür kommt mit dem CAD-Abgleich.",
                     "• Maße des Infinity Bed sind weiter offen: 377,4 × 332,9 × 91,4 ist laut Handbuch das Paketmaß.",
                     "  Bettstern (CNC-07) erst nach dem Vermessen des Geräts freigeben."], title="Hinweise zum Schnitt", fs=4.2, lh=3.2)
    s.save(pdf, os.path.join(OUT, "Blatt_03.png"))


# ------------------------------------------------------------------------------------------------
def sheet4(pdf):
    s = Sheet("Rahmen mit Turmankern, Kammerluft", "D5X3-ZB-04", "1:15 / 1:6", 4, N, "Gürtelringe und Turmanker neu; Umluft-Heizen und Abluft-Kühlen über einen Filter")
    k = 1 / 15
    vf = View(s, (84, 150 - M.Z_CASTER * k), k, "front", "Vorderansicht Rahmen mit Luftführung  1:15", (24, 278))
    vf.scene(REF, lambda it: it["grp"] in ("rahmen", "ring", "turm", "anker", "rollen", "schrank", "geh") and it["name"] != "Auswurfbehaelter", lw=0.2)
    def zone(x0, z0, x1, z1, fc, a=0.35):
        p0, p1 = vf.p2((x0, 0, z0)), vf.p2((x1, 0, z1))
        s.ax.add_patch(Rectangle(p0, p1[0] - p0[0], p1[1] - p0[1], fc=fc, ec="none", alpha=a, zorder=55))
    zone(-M.X_IN, M.Z_FLOOR + 30, M.X_IN, M.Z_CEIL, "#F4B183", 0.25)
    zone(-M.X_IN - 40, M.Z_CEIL + 20, M.X_IN + 40, M.Z_TOP, "#BDD7EE", 0.5)
    zone(-M.X_CON, M.Z_BASE_BOT, -M.X_OUT, -12, "#C5E0B4", 0.5); zone(M.X_OUT, M.Z_BASE_BOT, M.X_CON, -12, "#D9D9D9", 0.6)
    A = lambda a, b, c=RED, ls="-": arrow(s, vf.p2((a[0], 0, a[1])), vf.p2((b[0], 0, b[1])), color=c, lw=0.9, ms=6, ls=ls)
    A((-530, -470), (-530, -180)); A((-480, -120), (-300, -120)); A((-250, -100), (-250, 330)); A((250, 380), (250, -330), BLUE)
    A((200, -480), (-300, -520), BLUE); A((-300, -540), (-480, -540), BLUE)
    A((-590, -250), (-720, -250), "#00803C"); A((720, -430), (420, -430), "#00803C", (0, (3, 1.5)))
    vf.label((-250, -90), "Zuluft warm", fs=3.9, color=RED, dy=-2); vf.label((-380, -562), "Rückluft", fs=3.9, color=BLUE)
    vf.label((-715, -225), "Abluft\n(Kühlen)", fs=3.9, color="#00803C"); vf.label((640, -405), "Zuluft Klappe", fs=3.9, color="#00803C")
    vf.label((0, 420), "Kammer ≤ 60 °C", fs=5.0, bold=True, color="#843C0C")
    vf.label((0, M.Z_CEIL + 48), "Antriebsraum (Raumluft)", fs=3.9, color=BLUE)
    vf.label((-536, -330), "Filter\nHeizung\nGebläse", fs=3.8); vf.label((536, -330), "Elektronik", fs=3.8)
    for z in M.RING_Z:
        vf.zlevel(z, M.X_CON + 5, M.X_CON + 20, f"z {z:.0f}", fs=4.0)
    vf.zlevel(M.Z_CEIL, M.X_CON + 5, M.X_CON + 20, f"z {M.Z_CEIL:.0f}", fs=4.0)
    vf.dim((-M.X_OUT, M.Z_FLOOR), (-M.X_OUT, M.Z_TOP), -34, "v", fs=4.6, suffix=" Pfosten")
    vf.dim((-M.X_OUT, M.Z_CASTER), (M.X_OUT, M.Z_CASTER), -5, "h", fs=4.6)
    vf.label((0, M.Z_LINTEL + 45), "Tür oben 220 … 894", fs=3.9, color="0.3"); vf.label((0, M.Z_LINTEL - 45), "Tür unten −590 … 180", fs=3.9, color="0.3")
    # ---- Schnitt auf Ringhoehe
    k8 = 1 / 6
    vt = View(s, (216, 196 - 39 * k8), k8, "top", "Schnitt auf Ringhöhe z 200 (Draufsicht)  1:6", (150, 278))
    vt.scene(REF, lambda it: (it["grp"] in ("rahmen", "turm") and "Kopfring" not in it["name"] and "Grundrahmen" not in it["name"] and it["name"] != "Grundplatte")
             or (it["grp"] in ("ring", "anker") and it["name"].endswith(f"_{int(M.RING_Z[1])}")) or it["name"] == "Querriegel_vorn", lw=0.3)
    for i in range(3):
        u, t = tw_axes(i)
        for sg in (-1, 1):
            vt.circle(tw(i, [(sg * 58.4, 6, 0)])[0][:2], 6.4, fc="0.3", lw=0.2, z=62)
        ss = (-1, 1, -1)[i]
        vt.circle(tw(i, [(ss * 64, 10, 0)])[0][:2], 6, fc=C["steel"], lw=0.3, z=62)
        vt.label((M.TOW_R - 78) * u[:2], "ABC"[i], fs=6, bold=True)
    vt.poly([(-M.PX / 2, -M.PY / 2), (M.PX / 2, -M.PY / 2), (M.PX / 2, M.PY / 2), (-M.PX / 2, M.PY / 2)], fc="none", ec=RED, lw=0.4, ls=PH, z=60, hull=False)
    vt.leader((-330, -185), 16, 62, "Turmanker (CNC, Keil 30°):\nTurm-Rückseite → Gürtelring", fs=4.0, color=RED)
    vt.leader((20, 378), 26, -22, "Turm C: Platte direkt\nan den Ring hinten", fs=4.0, color=RED)
    vt.leader((-372, 100), 14, 10, "Gürtel 40×40", fs=4.0)
    vt.leader((150, -325), 10, 12, "Querriegel vorn (z 180–220)", fs=4.0)
    vt.leader(tw(1, [(58.4, 6, 0)])[0][:2], -30, 34, "Riemen (seitlich am Turm)", fs=3.8)
    vt.leader(tw(1, [(64, 10, 0)])[0][:2], -64, 16, "Bettspindel (endet bei z 104)", fs=3.8)
    vt.dim((-M.X_OUT, M.Y_F), (M.X_OUT, M.Y_F), -4, "h", fs=4.4); vt.dim((M.X_OUT, M.Y_F), (M.X_OUT, M.Y_B), 4, "v", fs=4.4)
    vt.dim((0, 0), (0, M.TOW_R), 0.1, "v", fs=4.0, text="R350")
    ch = M.chamber()
    rows = [("Gürtel seitlich", "40×40L", f"{M.Y_BACK_IN - M.Y_FRONT_IN:.0f}", "6", "z −215 / 200 / 575"),
            ("Gürtel hinten", "40×40L", f"{2*M.X_IN:.0f}", "3", "gleiche Höhen"),
            ("Querriegel vorn", "40×40L", f"{2*M.X_IN:.0f}", "1", "von z 40 auf z 200 verlegt"),
            ("Turmanker A/B", "CNC 6082", "–", "6", "Keil 30°, 80 × 40, an Turm-Rückseite"),
            ("Turmanker C", "CNC 6082", "–", "3", "Platte 80 × 40 × 15"),
            ("Pfosten", "40×40L", f"{M.Z_TOP - M.Z_FLOOR:.0f}", "4", "v2: 1518"),
            ("Turm A/B/C", "40×80L", f"{M.Z_TOP - M.Z_FLOOR - 10:.0f}", "3", "v2: 1508"),
            ("Schiene MGN15", "–", f"{M.ZC_MAX + 35 - (-80 + M.Q_MIN - 58):.0f}", "6", "v2: 1383")]
    y = s.table(290, 270, [24, 17, 11, 7, 55], rows, header=("Teil", "Typ", "Länge", "Stk", "Bemerkung"), fs=4.2, rh=3.7,
                align=["left", "left", "right", "right", "left"])
    rows2 = [("Turm frei 1508 (v2)", "ca. 30 … 70 Hz"), ("mit 3 Ankern, Feld ≤ 415 (v3)", "> 200 Hz"),
             ("Annahme", "40×80L quer I ≈ 13,5 cm⁴ + 2 Schienen;\nKatalogwert prüfen")]
    y = s.table(290, y - 5, [44, 70], rows2, header=("Biege-Eigenfrequenz Turm, radial (Abschätzung)", ""), fs=4.2, rh=3.7)
    UA = ch["UA"]
    rows3 = [("Verlust 60 °C innen /\n20 °C außen", f"{ch['Q60']:.0f} W  (Heizung 2 × 300 W)"),
             ("Eigenwärme Bett + INDX,\nca. 310 W", f"Kammer läuft ohne Heizung\nauf ca. {20 + 310 / UA:.0f} °C"),
             ("Kühlen auf 35 °C (PLA/PETG)", "Abluft ca. 60–90 m³/h →\nLüfter 120 mm + Klappen"),
             ("Infinity Bed", "eigenes 230-V-Gerät, 200–1000 W,\nBetrieb 10–70 °C")]
    y = s.table(290, y - 5, [44, 70], rows3, header=("Wärme (Abschätzung wie v2, Kammer 0,70 m³)", ""), fs=4.2, rh=3.7)
    s.note(24, 112, ["• Die Türme standen in v2 nur unten auf der Grundplatte und oben an den Turmkonsolen – dazwischen",
                      "  1,5 m frei. Arme drücken radial genau in die weiche Richtung (40 mm) des Profils.",
                      "• Die Anker greifen an der Turm-Rückseite an: Wagen, Riemen und Bettspindel bleiben frei.",
                      "• Seiten- und Rückwand werden zusätzlich auf die Gürtel geschraubt (Schubfeld).",
                      "• Vorn kein Gürtel bei z −215 und 575 (Türöffnungen); dort wirkt der Querriegel z 200.",
                      "• Kühlen: Kammerluft → Filter (HEPA H13 + Aktivkohle) → Abluftklappe nach außen; Zuluft durch",
                      "  eine gefilterte Klappe rechts unten. Heizen: gleicher Filter, Umluft über die PTC-Heizer."],
           title="Hinweise", fs=4.2, lh=3.2)
    s.save(pdf, os.path.join(OUT, "Blatt_04.png"))


# ------------------------------------------------------------------------------------------------
def sheet5(pdf):
    s = Sheet("Prüfbericht v2 → v3", "D5X3-ZB-05", "–", 5, N, "Kritische Durchsicht aller Projektdateien: Befund, Zahl, Maßnahme in v3, Stand")
    G, Y, R_ = "#E2F0D9", "#FFF2CC", "#F8D7D2"
    rows = [
        ("1", "Infinity Bed:\nMaße", "377,4 × 332,9 × 91,4 ist laut Handbuch (FCC-Unterlage) das Paketmaß,\nPaketgewicht 3,5 kg. v2 hat damit Bett, Bettstern und Docks ausgelegt.", "Nur noch Hüllraum-Obergrenze. Bettstern mit Langlöchern, CNC-07 erst\nnach dem Vermessen freigeben.", "offen:\nGerät messen"),
        ("2", "Infinity Bed:\nElektrik", "Eigenes Netzgerät 110–240 V, 200–1000 W, eigener Regler mit WLAN/LAN,\nkoppelt an Bambu-Drucker. v2 nahm Direktanschluss an Klipper an.", "Als 230-V-Gerät über Schütz K1. Band zuerst per Relais an der\nClean-Taste auslösen; Klipper-Regelung erst nach Öffnen des Geräts.", "Risiko: Gerät\nzuerst kaufen"),
        ("3", "Kopf:\nGenauigkeit", "1 mm Wagenfehler → Düse im Median 4,7 mm, max 7,9 mm (ungünstigste\nVorzeichen); Neigefehler 3,1°/mm. Ursache: Gelenkpaare nur 80 breit.", "Gelenkpaare 130: Median 3,6 / max 4,7; Neigefehler 1,7°/mm.\nDreieck 212 × 188, Masse durch Taschen etwa gleich.", "erledigt\n(Blatt 2)"),
        ("4", "Filament:\nBiegeradien", "Bogen R22 am Werkzeug, Speicherrollen 608 mit ca. R15 –\nmachine2.py nennt selbst R30 als Minimum.", "Überall ≥ R34: Gelenkebene 188, Speicherrollen Ø76.", "erledigt\n(Blatt 3)"),
        ("5", "Filament:\nGleitweg", "Schlauch soll 424 mm durch ein PC4-Wandschott gleiten – PC4 klemmt den\nSchlauch. Geparkt würde der Speicher den Schlauch am Einlauf knicken.", "Festes Führungsrohr 8×6 vom Speicher bis über das Dock, 4×2 gleitet\ndarin; Anschlagring hält den Bogen. Zugkraft am Kopf noch unbekannt.", "Muster\nbauen"),
        ("6", "Bett gegen\nDocks", "Bett oben und 15° gekippt: Vorderkante steigt auf z +49 bis +65 bei y −180. Düsen parkten auf z 10,\nder Kopf dockte auf z 8 an – die gekippte Bettkante läge im Kopf.", "Docks 70 höher (Düse z 80, Andocken z 78): frei in jeder Bettstellung.\nPose in die Kollisionsprüfung aufnehmen.", "erledigt\n(Blatt 3)"),
        ("7", "Rahmen:\nTürme", "Türme 1508 frei zwischen Grundplatte und Kopf: Eigenfrequenz radial\ngeschätzt 30–70 Hz. Das Video zeigt genau diesen Effekt („new frame“).", "3 Gürtelringe + 9 Turmanker an der Turm-Rückseite, Feld ≤ 415:\n> 200 Hz.", "erledigt\n(Blatt 4)"),
        ("8", "Stromausfall", "Gewichtskraft je Delta-Wagen ca. 4,0 N, Rastmoment NEMA17 hält ca. 3,1 N:\nder Kopf sinkt auf das Teil. v2 führte Bremsen nur als Option.", "Federdruckbremse an allen 6 Delta-Motoren serienmäßig.", "erledigt"),
        ("9", "Kammer:\nKühlung", "Gefordert sind Heizung und Kühlung. v2 hat nur Umluft-Heizung; Bett und\nINDX heizen die isolierte Kammer allein auf ca. 48 °C → PLA nicht druckbar.", "Abluftbetrieb über denselben Filter, Lüfter 120 mm (60–90 m³/h),\nZuluftklappe.", "erledigt\n(Blatt 4)"),
        ("10", "Steuerung", "Gelenkraum-G-Code mit 9 Achsen ist machbar, aber die Bondtech-Makros\nfahren kartesisch X/Y. INDX ist nur für XY-Kopf-Kinematiken freigegeben.", "Werkzeugwechsel als eigene Gelenkraum-Folgen aus dem PentaSlicer;\nINDX-Modul nur für Verriegeln, Heizen, Wägezelle. Am Tisch testen.", "offen:\nTestaufbau"),
        ("11", "Kugelgelenke", "Am Effektor sind ±54,5° Schwenkwinkel nötig; übliche Magnetpfannen\nschaffen ±30–35°. Haltekraft bei 60 °C Kammer ungeprüft.", "Vorspannfeder je Armpaar wie im Video; Sonderpfanne mit schlankem\nKugelhals als Muster prüfen, sonst Neigung auf 25–30° begrenzen.", "offen:\nMuster"),
        ("12", "Türteilung", "Querriegel z 20–60 lag vor den Docks; Docks nur durch die obere Tür\nerreichbar.", "Querriegel auf z 180–220: trägt Docks und Schlauchweiche, untere Tür\ngibt Bett, Behälter und Docks frei.", "erledigt"),
        ("13", "Kalibrierung", "Hexapod hat über 40 Geometrieparameter (Gelenkpunkte, Armlängen,\nEndschalter). v2/Klipper-Plan enthält dafür noch kein Verfahren.", "Vorschlag: Antasten mit der INDX-Wägezelle auf Messplatte in ebenen\nund geneigten Posen, Ausgleichsrechnung im PentaSlicer (calib).", "offen:\nKonzept"),
        ("14", "Stand der\nDateien", "Klipper, PentaSlicer, Stückliste und Präsentation sind noch v1\n(3-Wagen-Delta + Neigekopf, 2,26 m hoch) und passen nicht zu v2/v3.", "Nach Rückmeldung zur Zeichnung: CAD-Zwilling und Kollisionsprüfung v3,\ndann Stückliste, Klipper, Slicer.", "nächster\nSchritt"),
    ]
    fills = [Y, R_, G, G, Y, G, G, G, G, Y, Y, G, Y, "white"]
    y = s.table(18, 281, [8, 26, 158, 160, 32], rows, header=("Nr.", "Thema", "Befund in v2 (mit Zahl)", "Maßnahme in v3", "Stand"), fs=5.5, rh=4.65, bold_first=False, fills=fills)
    s.note(18, y - 6, ["Geprüft und in Ordnung: INDX-Grenzen (60 °C Umgebung, USB + Link-Kabel zusammen ≤ 2 m → Pi im Antriebsraum), Dock-Teilung 41 mm mit Bondtech-Kühlung,",
                       "Vorposition 26 mm, Reichweite bis zu den Docks T0/T7 (Armwinkel 64° < 65°), Beinhub des Betts −468 … +72 mm für ±15° über 400 mm Absenkung, Wärmebilanz der Kammer.",
                       "Quellen der neuen Zahlen: Handbuch Infinity Bed in der FCC-Unterlage 2BAS6-INFINITYBED, Bondtech-INDX-Repository (README), eigene Rechnung in d5x/v3/ (kin3.py, study_*.py)."],
           title="Bestätigt", fs=5.2, lh=4.0)
    s.save(pdf, os.path.join(OUT, "Blatt_05.png"))


def main():
    fn = os.path.join(OUT, "D5X-TC_v3_Zeichnung.pdf")
    with PdfPages(fn) as pdf:
        for f in (sheet1, sheet2, sheet3, sheet4, sheet5):
            f(pdf); print(f.__name__, "fertig", flush=True)
        pdf.infodict()["Title"] = "D5X-TC v3 Zeichnung"
    print(fn)


if __name__ == "__main__":
    main()
