"""D5X-TC v11 - Baugruppe 2: Kopf, Wagen, Arme, Docks (fertigungsgenau).   D5X_VAR=v11 python3 -m v11.head11 [--step] [pose]
Kinematik aus v7/cad7 (v5-Rahmen, +90 Grad um z -> Welt).  Kopf-System k: Ursprung Duesenspitze, x_k weg von den Docks (Welt +y), y_k = Welt -x.
Bondtech INDX: Referenzmodell INDX_simplified_1.19.step (GitHub BondtechAB/INDX): Kopf ohne X-Carriage, Werkzeug, Dock (Geometrie fuer den Druck)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from v5 import cad5 as C5
from . import norm11 as N, frame11 as F
from .norm11 import loc, frame, box, cyl, prism, cut, fuse
from .frame11 import Asm, EZ, tw, tower_frame, hole, COL, OUT

M = C7.M; P7 = C7.P; RZ = C7.RZ
RS = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])          # INDX-STEP -> Kopf-System (Verschiebung z + 31,5)
RD = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])           # INDX-STEP -> Welt fuer geparkte Werkzeuge / Docks (Verschiebung: Duesenspitze + (0, 0, 29,5))
INDX_STEP = "/home/claude/ext/INDX/CAD/INDX_simplified_1.19.step"; CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"); os.makedirs(CACHE, exist_ok=True)
I_HEAD = (0, 1, 2, 3, 4, 5, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 33); I_TOOL_HEAD = tuple(range(45, 53)); I_TOOL_DOCK = tuple(range(6, 14)); I_DOCK = tuple(range(34, 44)); I_XC = 32
A_C = np.array([0.0, -math.sin(math.radians(28.5)), math.cos(math.radians(28.5))])      # Bolzenachse am Wagen (Turm lokal), fuer alle 6 gleich (Abweichung vom Bestwert <= 5 Grad)
ARM_L = M.ARM_L; SEAT = 9.0; CUP0, CUP1 = 3.85, 16.0
MNT = ((-19.0, 23.5), (-20.0, 56.5), (20.0, 59.0), (19.0, 23.5))    # 4 x M3 des INDX-Kopfes (y_k, z_k), Anschraubebene x_k = 28,7 (aus dem Referenzmodell)
X_PAD = 28.7
COL.update(indx="#5E6067", tool="#B8BCC2", druck="#F0A85A", cfk="#1E1E1E", mag="#7A7F87")
_c = {}
def indx(which):
    if which not in _c:
        fn = os.path.join(CACHE, f"indx_{which}.brep")
        if not os.path.exists(fn):
            S = cq.importers.importStep(INDX_STEP).solids().vals()
            for nm, idx in (("head", I_HEAD), ("toolh", I_TOOL_HEAD), ("toold", I_TOOL_DOCK), ("dock", I_DOCK), ("xc", (I_XC,))):
                cq.Compound.makeCompound([S[i] for i in idx]).exportBrep(os.path.join(CACHE, f"indx_{nm}.brep"))
        _c[which] = cq.Shape.importBrep(fn)
    return _c[which]

# ---------------------------------------------------------------- Einzelteile
def ball(r, c=(0, 0, 0)): return cq.Solid.makeSphere(r, cq.Vector(*map(float, c)), cq.Vector(0, 0, 1), -90, 90, 360)      # volle Kugel (Standard waere eine Halbkugel)
def stud():
    """Kugelbolzen 12,7 (1/2 Zoll), Schaft 6, Anlage 9 von der Kugelmitte, Gewinde M5 x 8.  Lokal: Kugelmitte im Ursprung, Bolzen nach +z."""
    if "stud" not in _c: _c["stud"] = fuse(ball(6.35), cyl((0, 0, 4.0), (0, 0, SEAT), 3.0), cyl((0, 0, SEAT), (0, 0, SEAT + 8.0), 2.5))
    return _c["stud"]
def cup():
    """Magnetpfanne: Koerper 16 x 12,15 mit Sitzkante D 10,1 fuer die Kugel 12,7, Tasche fuer Ringmagnet 10 x 3 x 5, Zapfen 8 x 12 fuer das CFK-Rohr.
    Lokal: Kugelmitte im Ursprung, Arm nach +z."""
    if "cup" not in _c:
        b = fuse(cq.Solid.makeCone(6.6, 8.0, 1.4, cq.Vector(0, 0, CUP0), cq.Vector(0, 0, 1)), cyl((0, 0, CUP0 + 1.4), (0, 0, CUP1), 8.0), cyl((0, 0, CUP1), (0, 0, CUP1 + 12.0), 4.0))      # Fase 1,4 am Rand
        _c["cup"] = cut(b, cyl((0, 0, 0), (0, 0, 11.7), 5.05), ball(6.4))
        _c["mag"] = cyl((0, 0, 6.6), (0, 0, 11.6), 5.0).cut(cyl((0, 0, 6), (0, 0, 12), 1.5))
    return _c["cup"]
def tube_cfk():
    if "tube" not in _c: L = ARM_L - 2 * CUP1; _c["tube"] = cyl((0, 0, 0), (0, 0, L), 5.0).cut(cyl((0, 0, -1), (0, 0, L + 1), 4.0))
    return _c["tube"]
def carriage(s):
    """Wagen (Turm lokal, Kugelmitte bei (s 40, 110, 0)): Grundplatte auf dem MGN15H, Ausleger mit schraegem Bolzensitz, Riemenarm bei x = s 58,9."""
    pc = np.array([s * 40.0, 110.0, 0.0]); a = A_C
    assert (np.array([s * 40.0, 104.0, 16.0]) - pc) @ a > SEAT + 4.0
    f = fuse(box(s * 7, s * 58.2, 36, 44, -32, 38), box(s * 30, s * 50, 44, 104, 16, 38), cyl(pc + a * SEAT, pc + a * 24.0, 7.0), box(s * 47, s * 58.2, -12, 36, 0, 27))
    f = cut(f, cyl(pc + a * (SEAT - 1), pc + a * (SEAT + 10.0), 2.1))
    for dx in (-12.5, 12.5):
        for dz in (-12.5, 12.5): f = cut(f, cyl((s * 25 + dx, 30, dz), (s * 25 + dx, 50, dz), 1.7), cyl((s * 25 + dx, 40.5, dz), (s * 25 + dx, 50, dz), 3.25))
    for z in CL_Z:
        for y in (-8.5, 8.5): f = cut(f, cyl((s * 50, y, z), (s * 60, y, z), 1.25))           # Gewinde M3 fuer die Klemmplatten (Riemen bei y -4,5 ... 4,5)
    return f
CL_Z = (6.75, 20.25)
def clamp(s):
    """Klemmplatte fuer ein Riemenende (GT2-Verzahnung in der Klemmflaeche), 2 x M3.  Turm lokal, Mitte z = 0."""
    p = box(s * 59.7, s * 63.7, -13, 13, -6.25, 6.25)
    for y in (-8.5, 8.5): p = p.cut(cyl((s * 59, y, 0), (s * 66, y, 0), 1.7))
    return p
def plate():
    """Gelenkplatte (7075-T6, 10 mm) aus v7/cad7 + 6 schraege Bolzensitze (Anlage 9 unter der Kugelmitte, Gewinde M5) + 4 x M4 fuer den INDX-Traeger.  Kopf-System."""
    zb = M.H_FRAME - 10.0
    p = C7.effector_plate().cut(box(-300, 300, -300, 300, zb + 0.001, zb + 30)).Solids()[0]      # senkrechte Gelenkaugen aus v10 entfallen (Pfannenrand stiess bei geneigtem Kopf an)
    J = [(np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]), -np.asarray(C7.AXE[j], float)) for j in range(6)]
    for c, d in J:
        r = p.fuse(cyl(c + d * SEAT, c + d * 17.0, 5.6)); p = max(r.Solids(), key=lambda q: q.Volume())      # schraege Bolzenaugen D 11,2: liegen immer hinter der Anlageflaeche
    for c, d in J: p = max(p.cut(cyl(c + d * (SEAT - 1), c + d * (SEAT + 10.0), 2.1)).Solids(), key=lambda q: q.Volume())
    for (x, y) in FL_SCR: p = max(p.cut(cyl((x, y, M.H_FRAME - 22.0), (x, y, M.H_FRAME - 9.0), 1.65)).Solids(), key=lambda q: q.Volume())
    assert p.isValid() and 190000 < p.Volume() < 200000, p.Volume()
    return p
FL_SCR = ((38.0, 42.0), (38.0, -42.0), (60.0, 42.0), (60.0, -42.0))
def carrier():
    """INDX-Traeger (7075, gefraest): Anschraubplatte wie das Bondtech-X-Carriage (4 x M3 von hinten), zwei Wangen neben dem Extrudermotor,
    Rueckwand mit Fenster, Flansch unter der Gelenkplatte (4 x M4).  Kopf-System."""
    H = M.H_FRAME; zt = H - 20.0
    pad = box(X_PAD, X_PAD + 5, -32, 32, 18.5, 62.0)
    f = fuse(pad, box(X_PAD, 68, 26, 32, 18.5, zt), box(X_PAD, 68, -32, -26, 18.5, zt), box(63, 68, -26, 26, 66, zt), box(X_PAD, 72, -50, 50, zt - 8, zt))
    f = cut(f, box(60, 70, -17, 17, 76, zt - 16), box(19, 53, -14, 14, zt - 9, zt + 1))
    for (y, z) in MNT: f = f.cut(cyl((X_PAD - 1, y, z), (X_PAD + 6, y, z), 1.7))
    for (x, y) in FL_SCR: f = f.cut(cyl((x, y, zt - 9), (x, y, zt + 1), 2.25))
    for sy in (-1, 1): f = f.cut(box(40, 60, sy * 25, sy * 33, 70, zt - 30))            # Erleichterung in den Wangen
    return f
def bow():
    """Fuehrungsbogen am Werkzeug (gedruckt PA-CF): Klemme am Werkzeugkopf + Rohr 8 / 4,2 entlang R 60 / 40 Grad / 60 gerade.  Kopf-System (v5-Lage)."""
    if "bow" not in _c:
        from v5 import study5 as S5
        Pts = S5.bow_pts((0, 0, 0))[0]; s = cyl((0, 0, M.TOOL_H - 9.0), (0, 0, M.TOOL_H + 3.0), 7.0)
        for a, b in zip(Pts[:-1], Pts[1:]):
            if np.linalg.norm(np.asarray(b) - np.asarray(a)) > 1e-6: s = s.fuse(cyl(a, b, 4.0))
        for p in Pts[1:-1]: s = s.fuse(ball(4.0, p))
        s = s.clean()
        for a, b in zip(Pts[:-1], Pts[1:]):
            if np.linalg.norm(np.asarray(b) - np.asarray(a)) > 1e-6: s = s.cut(cyl(a, b, 2.1))
        for p in Pts[1:-1]: s = s.cut(ball(2.1, p))
        _c["bow"] = s.cut(cyl((0, 0, M.TOOL_H - 10.0), (0, 0, M.TOOL_H + 1.0), 2.1))
    return _c["bow"]
DK_FL = (-22.3, 23.0, 0.0, 42.0, 48.0, 54.0); DK_SCR = ((14.0, 8.0), (14.0, 34.0))      # Flansch am Dock (INDX-STEP-Koordinaten x, y, z) und 2 x M3
def dock_flange():
    f = box(*DK_FL)
    for (x, y) in DK_SCR: f = f.cut(cyl((x, y, 47), (x, y, 55), 1.7))
    return f
Y_DOCK = P7.Y_ROW - DK_FL[5]                         # Rueckseite des Dockflansches = Anlageflaeche der Dockleiste (Welt y)
BAR = (440.0, 10.0, P7.Z_TIP + 25.0, P7.Z_TIP + 75.0)   # Dockleiste Flach 50 x 10: Laenge, Dicke, z0, z1
X_KON = 150.0
def dock_bar():
    b = box(-BAR[0] / 2, BAR[0] / 2, Y_DOCK - BAR[1], Y_DOCK, BAR[2], BAR[3])
    for k in range(P7.N_SLOTS):
        for (x, y) in DK_SCR: b = b.cut(cyl((P7.xk(k) + x, Y_DOCK - 11, P7.Z_TIP + 29.5 + y), (P7.xk(k) + x, Y_DOCK + 1, P7.Z_TIP + 29.5 + y), 1.25))
    for sg in (-1, 1):
        for z in (BAR[2] + 12, BAR[3] - 12): b = b.cut(cyl((sg * X_KON, Y_DOCK - 11, z), (sg * X_KON, Y_DOCK + 1, z), 1.65))
    return b
def konsole():
    """Dockkonsole (gefraest, Mitte x = 0): Fuss auf dem Tuersturz (1 x M8 in die obere Nut), Steg, Stuetze mit 2 x M4 in die Dockleiste."""
    yb = Y_DOCK - BAR[1]; zl = F.RINGS[0] + 20.0
    f = fuse(box(-15, 15, F.YFP - 20, F.YFP + 20, zl, zl + 10), box(-15, 15, F.YFP + 20, yb, zl, zl + 10), box(-15, 15, yb - 10, yb, zl, BAR[3] - 5))
    for xr in (-12.0, 12.0): f = f.fuse(cq.Workplane("YZ").polyline([(yb - 10, zl + 10), (yb - 40, zl + 10), (yb - 10, zl + 45)]).close().extrude(2.0, both=True).translate((xr, 0, 0)).val())
    f = f.clean()
    f = f.cut(hole((0, F.YFP, zl), EZ, 9.0, 30))
    for z in (BAR[2] + 12, BAR[3] - 12): f = f.cut(cyl((0, yb - 11, z), (0, yb + 1, z), 2.25))
    return f

def build(pose="ref"):
    A = Asm(); sp = C7.POSES[pose]; Rh = C7.rot_tilt(sp["head"][0] - 90.0, sp["head"][1]); tcp5 = C7.v5(sp["tcp"]); hx = C7.HX.ik(tcp5, Rh)
    RK = RZ @ Rh; tK = RZ @ tcp5; tool_on = sp.get("tool", 3)
    K = lambda p: RK @ np.asarray(p, float) + tK
    # ================================================================ Wagen + Arme
    car = {s: carriage(s) for s in (-1, 1)}; cl = {s: clamp(s) for s in (-1, 1)}; cup(); A.info = dict(zc=[float(z) for z in hx["zc"]], pose=pose)
    for j in range(6):
        n = "ABC"[j // 2]; s = -1 if j % 2 == 0 else 1; nm = C7.HX.names[j]; zc = float(hx["zc"][j]); R, _ = tower_frame(n); ex, ey = R[:, 0], R[:, 1]
        pc = RZ @ hx["top"][j]; pe = RZ @ hx["Bw"][j]; v = (pc - pe) / np.linalg.norm(pc - pe)
        assert np.allclose(pc, tw(n, (s * 40, 110, zc)), atol=1e-6)
        A.add(f"Wagen_{nm}", "Wagen", car[s], R, tw(n, (0, 0, zc)), col="cnc", key=("car", s), bez=f"Wagen {'rechts' if s > 0 else 'links'}", mat="EN AW-7075 T6, gefraest", dim="52 x 118 x 70, Bolzensitz 28,5 Grad geneigt, M5")
        A.add(f"Fuehrungswagen_{nm}", "Wagen", N.block(), R, tw(n, (s * F.RAIL_X, 20, zc)), col="rail", bez="Fuehrungswagen MGN15H, Vorspannung Z0", norm="HIWIN MGN15HZ0HM", mat="Stahl gehaertet", src="Hersteller-STEP")
        for dx in (-12.5, 12.5):
            for dz in (-12.5, 12.5): A.screw(f"Schraube_Wagen_{nm}_{dx:.0f}_{dz:.0f}", "M3", 8, tw(n, (s * F.RAIL_X + dx, 40.5, zc + dz)), ey, wash=False)
        for i, z in enumerate(CL_Z):
            A.add(f"Klemmplatte_{nm}_{i}", "Wagen", cl[s], R, tw(n, (0, 0, zc + z)), col="cncr", key=("cl", s), bez=f"Riemenklemmplatte {'rechts' if s > 0 else 'links'}", mat="EN AW-6082, GT2-Verzahnung gefraest", dim="4 x 26 x 12,5; 2 x D 3,4")
            for y in (-8.5, 8.5): A.screw(f"Schraube_Klemmplatte_{nm}_{i}_{y:.0f}", "M3", 10, tw(n, (s * 63.7, y, zc + z)), s * ex, wash=False)
        A.at(f"Kugelbolzen_Wagen_{nm}", "Arme", stud(), pc, R @ A_C, ex, col="steel", key="stud", bez="Kugelbolzen 12,7 mit Gewinde M5 x 8, Anlage 9", norm="Katalogteil (Magnetkugelgelenk 1/2 Zoll)", mat="Stahl gehaertet, verchromt", src="Massbild modelliert")
        A.at(f"Kugelbolzen_Kopf_{nm}", "Kopf", stud(), pe, RK @ (-np.asarray(C7.AXE[j], float)), RK[:, 0], col="steel", key="stud", bez="Kugelbolzen 12,7 mit Gewinde M5 x 8, Anlage 9", norm="Katalogteil (Magnetkugelgelenk 1/2 Zoll)", mat="Stahl gehaertet, verchromt", src="Massbild modelliert")
        w = np.cross(v, EZ); w = w / np.linalg.norm(w)
        for o, d, e in ((pe, v, "unten"), (pc, -v, "oben")):
            A.at(f"Pfanne_{nm}_{e}", "Arme", cup(), o, d, w, col="cnc", key="cup", bez="Magnetpfanne 16 x 24, Sitz D 10,1, Zapfen 8 x 12", mat="EN AW-6082, gedreht", dim="fuer Kugel 12,7 und Ringmagnet 10 x 3 x 5")
            A.at(f"Magnet_{nm}_{e}", "Arme", _c["mag"], o, d, w, col="mag", key="mag", bez="Ringmagnet 10 x 3 x 5, N45SH (150 Grad C)", norm="Katalogteil", mat="NdFeB vernickelt", src="Massbild modelliert")
        A.at(f"Armrohr_{nm}", "Arme", tube_cfk(), pe + v * CUP1, v, w, col="cfk", key="tube", bez="CFK-Rohr 10 x 8, pultrudiert", norm=f"Zuschnitt {ARM_L - 2 * CUP1:.0f} (Kugelmitte - Kugelmitte {ARM_L:.0f})", mat="CFK", src="Fertigungsteil")
    # ================================================================ Kopf
    A.add("Gelenkplatte", "Kopf", plate(), RK, tK, col="cncr", bez="Gelenkplatte 10", mat="EN AW-7075 T6, gefraest", dim="181 x 206 x 10 + 6 schraege Bolzenaugen D 11,2; 6 x M5, 4 x M4")
    A.add("INDX_Traeger", "Kopf", carrier(), RK, tK, col="cnc", bez="INDX-Traeger", mat="EN AW-7075 T6, gefraest", dim="44 x 100 x 162; 4 x D 3,4 (INDX), 4 x D 4,5 (Gelenkplatte)")
    A.add("INDX_Smart_Head", "Kopf", indx("head"), RK @ RS, K((0, 0, 31.5)), col="indx", bez="INDX Smart Toolhead", norm="Bondtech THD01IDX41838", mat="-", src="Hersteller-STEP (Referenzmodell 1.19)")
    for i, (y, z) in enumerate(MNT): A.screw(f"Schraube_INDX_{i}", "M3", 16, K((X_PAD + 5, y, z)), RK[:, 0], "iso7380_1")
    for i, (x, y) in enumerate(FL_SCR): A.screw(f"Schraube_Traeger_{i}", "M4", 16, K((x, y, M.H_FRAME - 28.0)), -RK[:, 2])
    tl = indx("toolh"); td = indx("toold"); dk = indx("dock"); bw = bow(); fl = dock_flange()
    TB = dict(bez="INDX Passive Tool", norm="Bondtech INDX Tool (Steel CHT)", mat="-", src="Hersteller-STEP (Referenzmodell 1.19)")
    BB = dict(bez="Fuehrungsbogen am Werkzeug", mat="PA-CF gedruckt", dim="R 60 / 40 Grad / 60 gerade, Bohrung 4,2")
    if tool_on is not None:
        A.add(f"Werkzeug_T{tool_on + 1}_am_Kopf", "Kopf", tl, RK @ RS, K((0, 0, 31.5)), col="tool", key="toolh", **TB); A.add(f"Fuehrungsbogen_T{tool_on + 1}", "Kopf", bw, RK, tK, col="druck", key="bow", **BB)
    # ================================================================ Docks
    A.add("Dockleiste", "Docks", dock_bar(), col="cncr", bez="Dockleiste Flach 50 x 10 x 440", mat="EN AW-6060 T66 (Flachstange 50 x 10)", dim="16 x M3 (Docks), 4 x M4 (Konsolen)")
    ks = konsole()
    for sg in (-1, 1):
        sd = "LR"[sg > 0]; A.add(f"Dockkonsole_{sd}", "Docks", ks, t=(sg * X_KON, 0, 0), col="cnc", key="kons", bez="Dockkonsole", mat="EN AW-6082 T6, gefraest", dim="30 x 108 x 90")
        A.slot_joint(f"Schraube_Dockkonsole_{sd}", "M8", 20, (sg * X_KON, F.YFP, F.RINGS[0] + 20.0), EZ, (1, 0, 0), 10.0)
        for z in (BAR[2] + 12, BAR[3] - 12): A.screw(f"Schraube_Dockleiste_{sd}_{z:.0f}", "M4", 16, (sg * X_KON, Y_DOCK - BAR[1] - 10, z), (0, -1, 0))
    for k in range(P7.N_TOOLS):
        s_ = C7.slot_of(k); T = np.array([P7.xk(s_), P7.Y_ROW, P7.Z_TIP]); t = T + np.array([0, 0, 29.5])
        A.add(f"Dock_T{k + 1}", "Docks", dk, RD, t, col="druck", key="dock", bez="INDX-Dock (Geometrie Bondtech-Referenz) mit Zubehoersatz", norm="Druckteil + Bondtech ACC01STS41817", mat="PA-CF / PET-CF gedruckt", src="Hersteller-STEP (Referenzmodell 1.19)")
        A.add(f"Dockflansch_T{k + 1}", "Docks", fl, RD, t, col="druck", key="dockfl", bez="Dockflansch 45 x 42 x 6 (mit dem Dock in einem Stueck gedruckt)", mat="PA-CF / PET-CF gedruckt", dim="2 x D 3,4")
        for i, (x, y) in enumerate(DK_SCR): A.screw(f"Schraube_Dock_T{k + 1}_{i}", "M3", 12, T + np.array([x, -DK_FL[4], 29.5 + y]), (0, 1, 0))
        if k != tool_on:
            A.add(f"Werkzeug_T{k + 1}", "Docks", td, RD, t, col="tool", key="toold", **TB); A.add(f"Fuehrungsbogen_T{k + 1}", "Docks", bw, RZ, T, col="druck", key="bow", **BB)
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); pose = next((a for a in sys.argv[1:] if a in C7.POSES), "ref")
    A = build(pose); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s; zc", [round(z) for z in A.info["zc"]])
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        fn = os.path.join(OUT, "D5X-TC_v11_BG2_Kopf_Wagen_Docks.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v11_BG2_Kopf_Wagen_Docks") / 1e6, 2), "MB", round(time.time() - t0, 1), "s")
