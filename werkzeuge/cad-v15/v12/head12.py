"""D5X-TC v12 - Baugruppe 2: Kopf, Wagen, Arme, Docks (fertigungsgenau).   D5X_VAR=v12 python3 -m v12.head12 [--step] [pose]
Kinematik aus v7/cad7 (v5-Rahmen, +90 Grad um z -> Welt).  Kopf-System k: Ursprung Duesenspitze, x_k weg von den Docks (Welt +y), y_k = Welt -x.
Bondtech INDX: Referenzmodell INDX_simplified_1.19.step (GitHub BondtechAB/INDX): Kopf ohne X-Carriage, Werkzeug, Dock (Geometrie fuer den Druck)."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from v5 import cad5 as C5
from . import norm12 as N, frame12 as F
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, tw, tower_frame, hole, COL, OUT

M = C7.M; P7 = C7.P; RZ = C7.RZ
RS = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])          # INDX-STEP -> Kopf-System (Verschiebung z + 31,5)
RD = np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]])           # INDX-STEP -> Welt fuer geparkte Werkzeuge / Docks (Verschiebung: Duesenspitze + (0, 0, 29,5))
INDX_STEP = "/home/claude/ext/INDX/CAD/INDX_simplified_1.19.step"; CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cache"); os.makedirs(CACHE, exist_ok=True)
I_HEAD = (0, 1, 2, 3, 4, 5, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 33); I_TOOL_HEAD = tuple(range(45, 53)); I_TOOL_DOCK = tuple(range(6, 14)); I_DOCK = tuple(range(34, 44)); I_XC = 32
A_C = np.array([0.0, -math.sin(math.radians(30.0)), math.cos(math.radians(30.0))])      # Bolzenachse am Wagen (Turm lokal), fuer alle 6 gleich (Abweichung vom Bestwert <= 5 Grad)
ARM_L = M.ARM_L; SEAT = 9.0; CUP0, CUP1 = 3.85, 16.0
from . import kreuz12 as KZ
T_PL = 7.0; Z_PT = M.H_FRAME - 14.0; Z_PB = Z_PT - T_PL       # Stand 01.12.: Gelenkplatte CFK 7, Oberseite 14 unter der Gelenkebene (171), Unterseite 164
L_TUBE = ARM_L - 2 * KZ.Z_END                                # CFK-Rohr zwischen den Armzapfen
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

def indx_head12():
    """INDX-Kopf ohne die 40x10-Luefterkanaele (Teile 16 / 17 des Referenzmodells) - v12 kuehlt mit CPAP; die Bondtech-CPAP-Kanaele (Teile 13 / 14 / 15) als eigene Position."""
    if "head12" not in _c:
        S = indx("head").Solids(); _c["head12"] = cq.Compound.makeCompound([q for i, q in enumerate(S) if i not in (13, 14, 15, 16, 17)]); _c["cpap"] = cq.Compound.makeCompound([S[i] for i in (13, 14, 15)])
    return _c["head12"]
HOSE_X0, HOSE_Z0, HOSE_K = 23.7, 147.3, 0.194          # CPAP-Stutzen D 15 des Bondtech-Kanals: Oberkante (x, z) und Neigung dx/dz (11 Grad nach hinten)
def hose_p(z): return np.array([HOSE_X0 + HOSE_K * (z - HOSE_Z0), 0.0, z])
HS_SCR = ((36.0, 21.0), (36.0, -21.0))                   # 2 x M3 in der Gelenkplatte fuer den Schlauchhalter
def hose():
    """CPAP-Schlauch am Kopf: Silikon 15 x 2,5, auf den Stutzen gesteckt, durch das Fenster der Platte bis 60 ueber die Gelenkebene (dort beginnt der freie Bogen zur Decke, BG 5)."""
    if "hose" not in _c: H = M.H_FRAME; _c["hose"] = cyl(hose_p(136.0), hose_p(H + 60.0), 10.0).cut(cyl(hose_p(135.0), hose_p(H + 61.0), 7.5))
    return _c["hose"]
def hose_clip():
    """Schlauchhalter (gedruckt PA-CF): Bruecke ueber dem Fenster der Gelenkplatte, Ring D 20,4 um den CPAP-Schlauch, 2 Fuesse mit D 3,4 (M3 in die Alu-Platte - kein Gewinde im Kunststoff),
    Kabelbinder-Oese fuer das INDX-Kabel hinten.  Kopf-System."""
    if "clip" not in _c:
        H = M.H_FRAME; zp = Z_PT
        f = fuse(cyl(hose_p(zp + 14.0), hose_p(zp + 28.0), 14.0), box(27, 45, 12.5, 31, zp, zp + 6), box(27, 45, -31, -12.5, zp, zp + 6), box(29, 43, 12.5, 18, zp, zp + 22), box(29, 43, -18, -12.5, zp, zp + 22),
                 box(46, 58, -6, 6, zp + 14, zp + 20))
        f = cut(f, cyl(hose_p(zp - 5.0), hose_p(zp + 40.0), 10.2), box(50, 54, -8, 8, zp + 15.5, zp + 18.5))
        for (x, y) in HS_SCR: f = f.cut(cyl((x, y, zp - 1), (x, y, zp + 7), 1.7))
        _c["clip"] = f
    return _c["clip"]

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
    if "tube" not in _c: L = L_TUBE; _c["tube"] = cyl((0, 0, 0), (0, 0, L), 5.0).cut(cyl((0, 0, -1), (0, 0, L + 1), 4.0))
    return _c["tube"]
def carriage(s):
    """Wagen (Turm lokal, Gelenkmitte bei (s 40, 110, 0)): Grundplatte auf dem MGN15H, Ausleger mit schraegem Sitz fuer die Grundgabel des Kreuzgelenks
    (Anlage 13 unter der Gelenkmitte, Zentrierung D 7 H7, M4 von hinten, Stift D 2 legt die Achse 2 tangential), Riemenarm bei x = s 58,9."""
    pc = np.array([s * 40.0, 110.0, 0.0]); a = A_C
    assert (np.array([s * 40.0, 104.0, 16.0]) - pc) @ a > KZ.CE + 3.5
    f = fuse(box(s * 7, s * 58.2, 36, 44, -32, 38), box(s * 30, s * 50, 44, 104, 16, 38), cyl(pc + a * KZ.CE, pc + a * 26.0, 7.0), box(s * 47, s * 54.95, -12, 36, 0, 27))
    f = cut(f, cyl(pc + a * (KZ.CE - 1), pc + a * (KZ.CE + 5.2), 3.5), cyl(pc + a * KZ.CE, pc + a * 39.0, 2.25), cyl(pc + a * 38.0, pc + a * 70.0, 4.0),
            cyl(pc + a * (KZ.CE - 1) + np.array([-s * 7.0, 0, 0]), pc + a * (KZ.CE + 4.0) + np.array([-s * 7.0, 0, 0]), 1.0))        # Zentrierung D 7 H7 x 5, Durchgang M4 von hinten (Senkung D 8), Stift D 2
    for dx in (-12.5, 12.5):
        for dz in (-12.5, 12.5): f = cut(f, cyl((s * 25 + dx, 30, dz), (s * 25 + dx, 50, dz), 1.7), cyl((s * 25 + dx, 40.5, dz), (s * 25 + dx, 50, dz), 3.25))
    for z in CL_Z:
        for y in (-8.5, 8.5): f = cut(f, cyl((s * 48, y, z), (s * 56, y, z), 1.25))           # Gewinde M3 fuer die Klemmplatten (Riemen AT3 bei y -5 ... 5, Riemenruecken an der Armflaeche x = s 54,95)
    return f
CL_Z = (6.75, 20.25)
def clamp(s):
    """Klemmplatte fuer ein Riemenende (AT3-Verzahnung, 4 Zaehne, in der Klemmflaeche), 2 x M3.  Turm lokal, Mitte z = 0."""
    p = box(s * 55.8, s * 59.8, -13, 13, -6.25, 6.25)
    for y in (-8.5, 8.5): p = p.cut(cyl((s * 56, y, 0), (s * 62, y, 0), 1.7))
    return p
def outline():
    """Aussenkontur der Gelenkplatte (Draht in z = 0) - unveraendert aus v7/cad7 (v12)."""
    if "ol" not in _c:
        zt = M.H_FRAME - 10.0; p0 = C7.effector_plate().cut(box(-300, 300, -300, 300, zt + 0.001, zt + 30)).Solids()[0]
        sl = p0.cut(box(-400, 400, -400, 400, zt - 4.0, zt + 60)).cut(box(-400, 400, -400, 400, zt - 60, zt - 6.0))
        f = max([q for q in sl.Faces() if abs(q.normalAt().z) > 0.99], key=lambda q: q.Area()); _c["ol"] = f.outerWire().translate((0, 0, -f.Center().z))
    return _c["ol"]
def feet():
    """6 Gabelfuesse der Kreuzgelenke am Kopf (Kopf-System): [(Koerper, [2 Schraubenpunkte auf der Plattenoberseite])]."""
    if "feet" not in _c:
        W = KZ.axes()["kopf"]; _c["feet"] = [KZ.gabelfuss((M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME), np.asarray(C7.AXE[j], float), np.asarray(W[j]["achse2"], float), Z_PT) for j in range(6)]
    return _c["feet"]
def plate():
    """Gelenkplatte CFK 7 (Vollmaterial, quasiisotrop, gefraest): Umriss wie v12, nur senkrechte Bohrungen - 12 x D 3,2 (Gabelfuesse), 4 x D 4,3 (Traeger), 2 x D 3,2 (Schlauchhalter),
    Fenster 40 x 28 (INDX / CPAP) und 40 x 60 (Erleichterung).  Kein Gewinde im CFK.  Kopf-System, Oberseite Z_PT."""
    if "plate" not in _c:
        p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(outline()), cq.Vector(0, 0, -T_PL)).translate((0, 0, Z_PT)).cut(box(16, 56, -14, 14, Z_PB - 1, Z_PT + 1)).cut(box(88, 128, -30, 30, Z_PB - 1, Z_PT + 1))
        for _, pts in feet():
            for q in pts: p = p.cut(cyl((q[0], q[1], Z_PB - 1), (q[0], q[1], Z_PT + 1), 1.6))
        for (x, y) in FL_SCR: p = p.cut(cyl((x, y, Z_PB - 1), (x, y, Z_PT + 1), 2.15))
        for (x, y) in HS_SCR: p = p.cut(cyl((x, y, Z_PB - 1), (x, y, Z_PT + 1), 1.6))
        assert p.isValid() and len(p.Solids()) == 1, len(p.Solids()); _c["plate"] = p
    return _c["plate"]
FL_SCR = ((38.0, 42.0), (38.0, -42.0), (60.0, 42.0), (60.0, -42.0))
T_FL = 6.0                                                # Flanschplatte des Traegers
def carrier_plates():
    """INDX-Traeger aus 5 gefraesten CFK-Platten, verzapft und mit Strukturklebstoff (2K-Epoxid, z. B. 3M DP490) verklebt.  Kopf-System.
    Anschraubplatte 5 (4 x D 3,4: M3 von hinten in den INDX), 2 Wangen 6, Rueckwand 5, Flanschplatte 6 unter der Gelenkplatte (4 x D 4,3: M4 mit Mutter).
    Zapfen 10 breit: Wangen -> Flansch (je 2), Wangen -> Anschraubplatte (je 2), Rueckwand -> Wangen (je 2).  Innenecken der Schlitze mit Freistich (Fraeserradius)."""
    if "cpl" not in _c:
        zt = Z_PB; zf = zt - T_FL; W = {}
        pad = box(X_PAD, X_PAD + 5, -32, 32, 18.5, 62.0)
        for (y, z) in MNT: pad = pad.cut(cyl((X_PAD - 1, y, z), (X_PAD + 6, y, z), 1.7))
        pad = cut(pad, box(X_PAD - 1, X_PAD + 6, -18.4, 18.4, 54.6, 63), box(X_PAD - 1, X_PAD + 6, -25.5, -18.3, 58.6, 63), box(X_PAD - 1, X_PAD + 6, 18.3, 22.5, 60.8, 63))      # frei fuer den Extrudermotor des INDX (Unterkante z 55, 0,4 Luft)
        fl = cut(box(X_PAD, 72, -50, 50, zf, zt), box(X_PAD - 1, 56, -14, 14, zf - 1, zt + 1))
        for (x, y) in FL_SCR: fl = fl.cut(cyl((x, y, zf - 1), (x, y, zt + 1), 2.15))
        for (x, y) in HS_SCR: fl = fl.cut(cyl((x, y, zf - 1), (x, y, zt + 1), 1.6))
        back = cut(box(63, 68, -26, 26, 66, zf), box(60, 70, -17, 17, 76, zf - 10))
        for sy in (-1, 1):
            y0, y1 = (26, 32) if sy > 0 else (-32, -26)
            w = box(X_PAD + 5, 68, y0, y1, 18.5, zf).cut(box(40, 60, y0 - 1, y1 + 1, 70, zf - 24))
            tf = [box(x0, x0 + 10, y0, y1, zf, zt) for x0 in (36, 56)]; tp = [box(X_PAD, X_PAD + 5, y0, y1, z0, z0 + 10) for z0 in (24, 46)]
            for t in tf: w = w.fuse(t); fl = fl.cut(t)
            for t in tp: w = w.fuse(t); pad = pad.cut(t)
            for z0 in (84, zf - 22):
                t = box(63, 68, y0, y1, z0, z0 + 10); back = back.fuse(t); w = w.cut(t)
            W[sy] = w.clean()
        _c["cpl"] = [("Traeger_Anschraubplatte", pad.clean(), "Kopftraeger: Anschraubplatte CFK 5", "64 x 43,5 x 5; 4 x D 3,4; 4 Schlitze 10 x 6; oben Ausschnitt fuer den Extrudermotor"), ("Traeger_Wange_links", W[-1], "Kopftraeger: Wange CFK 6 (links)", "34,3 x 139,5 x 6; Fenster 20 x 64; 6 Zapfen / Schlitze 10"),
                      ("Traeger_Wange_rechts", W[1], "Kopftraeger: Wange CFK 6 (rechts)", "34,3 x 139,5 x 6; Fenster 20 x 64; 6 Zapfen / Schlitze 10"), ("Traeger_Rueckwand", back.clean(), "Kopftraeger: Rueckwand CFK 5", "64 x 92 x 5; Fenster 34 x 72; 4 Zapfen 10"),
                      ("Traeger_Flansch", fl.clean(), "Kopftraeger: Flanschplatte CFK 6", "43,3 x 100 x 6; 4 x D 4,3, 2 x D 3,2; Ausschnitt 27,3 x 28 nach vorn offen; 4 Schlitze 10 x 6")]
    return _c["cpl"]
def carrier():
    """INDX-Traeger als ein Koerper (fuer Ansichten und Rechnungen) - gefertigt aus den 5 Platten von carrier_plates()."""
    if "car1" not in _c:
        f = None
        for _, sh, _, _ in carrier_plates(): f = sh if f is None else f.fuse(sh)
        _c["car1"] = f.clean()
    return _c["car1"]
def bow():
    """Fuehrungsbogen am Werkzeug (gedruckt PA-CF): Klemme am Werkzeugkopf + Rohr 8 / 4,2 entlang R 60 / 40 Grad / 60 gerade.  Kopf-System (v5-Lage)."""
    if "bow" not in _c:
        from v5 import study5 as S5
        Pts = S5.bow_pts((0, 0, 0))[0]; s = cyl((0, 0, M.TOOL_H - 9.0), (0, 0, M.TOOL_H + 3.0), 5.5)        # v12: Bund D 11 (v11: D 14 stiess am CPAP-Verteiler an - dort war die Paarung nicht geprueft)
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
        A.add(f"Wagen_{nm}", "Wagen", car[s], R, tw(n, (0, 0, zc)), col="cnc", key=("car", s), bez=f"Wagen {'rechts' if s > 0 else 'links'}", mat="EN AW-7075 T6, gefraest", dim="48 x 118 x 70; Sitz der Grundgabel 30 Grad geneigt: D 7 H7 x 5, Durchgang D 4,5 mit Senkung D 8, D 2 H7 fuer den Stift")
        A.add(f"Fuehrungswagen_{nm}", "Wagen", N.block(), R, tw(n, (s * F.RAIL_X, 20, zc)), col="rail", bez="Fuehrungswagen MGN15H, Vorspannung Z0", norm="HIWIN MGN15HZ0HM", mat="Stahl gehaertet", src="Hersteller-STEP")
        for dx in (-12.5, 12.5):
            for dz in (-12.5, 12.5): A.screw(f"Schraube_Wagen_{nm}_{dx:.0f}_{dz:.0f}", "M3", 8, tw(n, (s * F.RAIL_X + dx, 40.5, zc + dz)), ey, wash=False)
        for i, z in enumerate(CL_Z):
            A.add(f"Klemmplatte_{nm}_{i}", "Wagen", cl[s], R, tw(n, (0, 0, zc + z)), col="cncr", key=("cl", s), bez=f"Riemenklemmplatte {'rechts' if s > 0 else 'links'}", mat="EN AW-6082, AT3-Verzahnung gefraest", dim="4 x 26 x 12,5; 2 x D 3,4")
            for y in (-8.5, 8.5): A.screw(f"Schraube_Klemmplatte_{nm}_{i}_{y:.0f}", "M3", 10, tw(n, (s * 59.8, y, zc + z)), s * ex, wash=False)
        AC = R @ A_C; aE = RK @ (np.asarray(C7.AXE[j], float) / np.linalg.norm(C7.AXE[j])); wE = RK @ np.asarray(KZ.axes()["kopf"][j]["achse2"], float)
        _, RkE, RfE, alE, beE = KZ.frames(aE, wE, v); RbC, RkC, RfC, alC, beC = KZ.frames(-AC, s * ex, -v); A.info.setdefault("gelenk", []).append((round(alE, 1), round(beE, 1), round(alC, 1), round(beC, 1)))
        A.add(f"Grundgabel_{nm}", "Arme", KZ.grundgabel(), RbC, pc, col="cnc", key="agg", **KZ.BEZ["gg"])
        A.screw(f"Schraube_Grundgabel_{nm}", "M4", 25, pc + AC * 38.0, AC, wash=False, grp="Arme")
        A.at(f"Stift_Grundgabel_{nm}", "Arme", N.pin(2.0, 6.0), pc + AC * (KZ.CE - 2.0) - 7.0 * s * ex, AC, ex, col="steel", bez="Zylinderstift 2 m6 x 6 (legt die Achse 2 der Grundgabel fest)", norm="ISO 8734 2x6", mat="Stahl gehaertet", src="Normmass modelliert")
        A.add(f"Gabelfuss_{nm}", "Kopf", feet()[j][0], RK, tK, col="cnc", key=("gf", j), bez=f"Gabelfuss Kopfgelenk {nm} (Wangen + Fuss 3 auf der CFK-Platte)", mat="EN AW-7075 T6, 5-Achs-gefraest", dim="2 x D 7 H7 (Achse 2); 2 x M3 im Fuss; mit Epoxid auf die Platte geklebt und von unten verschraubt")
        for i, q in enumerate(feet()[j][1]): A.screw(f"Schraube_Gabelfuss_{nm}_{i}", "M3", 10, K(q - np.array([0, 0, T_PL])), -RK[:, 2], grp="Kopf")
        KZ.place(A, f"{nm}_unten", "Arme", pe, RkE, RfE, ex); KZ.place(A, f"{nm}_oben", "Arme", pc, RkC, RfC, ex)
        w = np.cross(v, EZ); w = w / np.linalg.norm(w)
        A.at(f"Armrohr_{nm}", "Arme", tube_cfk(), pe + v * KZ.Z_END, v, w, col="cfk", key="tube", bez="CFK-Rohr 10 x 8, pultrudiert, auf die Armzapfen geklebt (Epoxid, in der Lehre)", norm=f"Zuschnitt {L_TUBE:.0f} (Gelenkmitte - Gelenkmitte {ARM_L:.0f})", mat="CFK", src="Fertigungsteil")
    # ================================================================ Kopf
    A.add("Gelenkplatte", "Kopf", plate(), RK, tK, col="cfk", bez="Gelenkplatte CFK 7", mat="CFK-Platte 7 mm Vollmaterial, quasiisotrop (0 / 90 / +-45), gefraest", dim="181 x 206 x 7; 14 x D 3,2, 4 x D 4,3; Fenster 40 x 28 und 40 x 60; kein Gewinde")
    for nm_, sh, bz, dm in carrier_plates(): A.add(nm_, "Kopf", sh, RK, tK, col="cfk", bez=bz, mat="CFK-Platte Vollmaterial, quasiisotrop, gefraest; verzapft und verklebt (2K-Epoxid)", dim=dm)
    A.add("INDX_Smart_Head", "Kopf", indx_head12(), RK @ RS, K((0, 0, 31.5)), col="indx", bez="INDX Smart Toolhead (ohne 40x10-Luefterkanaele)", norm="Bondtech THD01IDX41838", mat="-", src="Hersteller-STEP (Referenzmodell 1.19)")
    A.add("CPAP_Kanaele", "Kopf", _c["cpap"], RK @ RS, K((0, 0, 31.5)), col="druck", bez="CPAP-Kanalsatz zum INDX (Verteiler + Kanal links / rechts, Stutzen D 15)", norm="Bondtech-Referenzmodell 1.19, Teile 13 - 15 (Druckteile nach Bondtech)", mat="PA-CF / PET-CF gedruckt", src="Hersteller-STEP (Referenzmodell 1.19)")
    A.add("CPAP_Schlauch_Kopf", "Kopf", hose(), RK, tK, col="#F5F5F5", bez="CPAP-Schlauch Silikon 15 x 2,5 (Abschnitt am Kopf, weiter als freier Bogen zur Decke - BG 5)", norm="Meterware Silikonschlauch 15 x 20, bis 200 Grad C", mat="Silikon", src="Massbild modelliert")
    A.add("Schlauchhalter_Kopf", "Kopf", hose_clip(), RK, tK, col="druck", bez="Schlauchhalter am Kopf (Bruecke mit Ring D 20,4, Kabelbinder-Oese)", mat="PA-CF gedruckt", dim="36 x 62 x 28; 2 x D 3,4 - M3 x 25 durch Halter, CFK-Platte und Traegerflansch, Mutter unten")
    for i, (x, y) in enumerate(HS_SCR): A.screw(f"Schraube_Schlauchhalter_{i}", "M3", 25, K((x, y, Z_PT + 6.0)), RK[:, 2]); A.nut(f"Mutter_Schlauchhalter_{i}", "M3", K((x, y, Z_PB - T_FL)), -RK[:, 2])
    for i, (y, z) in enumerate(MNT): A.screw(f"Schraube_INDX_{i}", "M3", 16, K((X_PAD + 5, y, z)), RK[:, 0], "iso7380_1")
    for i, (x, y) in enumerate(FL_SCR): A.screw(f"Schraube_Traeger_{i}", "M4", 20, K((x, y, Z_PB - T_FL)), -RK[:, 2]); A.nut(f"Mutter_Traeger_{i}", "M4", K((x, y, Z_PT)), RK[:, 2])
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
        fn = os.path.join(OUT, "D5X-TC_v12_BG2_Kopf_Wagen_Docks.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v12_BG2_Kopf_Wagen_Docks") / 1e6, 2), "MB", round(time.time() - t0, 1), "s")
