"""D5X-TC v7 - CAD-Zwilling (CadQuery / OCC), einfache Koerper fuer ein leichtes STEP (SolidCraft).  python3 -m v7.cad7 [pose]
Statische Teile im v7-Rahmen; Kinematik-Teile werden im v5-Rahmen gebaut (v5-Module) und um +90 Grad um z gedreht."""
import json, math, os, sys
import numpy as np
import cadquery as cq
from . import machine7 as P
M = P.patch_v5()
from v5 import cad5 as C5
from v5 import study5 as S5
from v5.kin5 import Hexa, Bed3PRS, rot_tilt
if P.TOP: from . import tube10 as T10          # v10: ersetzt holder / parked_tube / active_tube / static_env in v5.study5
box, cyl, sphere, comp, tube, loc = C5.box, C5.cyl, C5.sphere, C5.comp, C5.tube, C5.loc
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(HERE, "out"); os.makedirs(OUT, exist_ok=True)
RZ = np.array([[0, -1.0, 0], [1.0, 0, 0], [0, 0, 1.0]]); L7 = loc(RZ)              # v5 -> v7
HX = Hexa(tow=M.TOW_ANG, center=(0.0, 0.0), L=M.ARM_L, r_car=M.TOW_R - M.C_OFF, p_car=M.P_CAR, h=M.H_FRAME, B=M.EFF_J)
BED = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=M.BED_RS, zs=M.BED_ZS, rr=M.BED_RR, ls=M.BED_LS)
_kin = S5.kin_study(verbose=False)[0]; AXE, AXC = _kin["axE"], _kin["axC"]
if getattr(P, "V12", False):                    # v12: Rundbett D 420 - Kegelachsen ueber die runde Flaeche
    from v12 import kin12 as K12
    _kin = K12.study(); AXE, AXC = _kin["axE"], _kin["axC"]
COL = dict(C5.COL); COL.update(box="#E9E4D4", spool="#3C8DBC", spool2="#D9822B", res="#BBBBBB", hold="#2F5FB3", ptfe="#F5F5F5", door="#CFE6F2", base="#8E949B")
TCOL = C5.TCOL + ["#bcbd22", "#7f7f7f"]

def v5(tcp7): return np.array([tcp7[1], -tcp7[0], tcp7[2]], float)
def obox(c, t, n, ln, dn, z0, z1):
    """Quader: Mitte c (x, y), Laenge ln entlang t, Dicke dn entlang n."""
    if t[0] * n[1] - t[1] * n[0] < 0: t = (-t[0], -t[1])                       # Rechtssystem (keine Spiegelung in der Lage)
    R = np.column_stack([[t[0], t[1], 0], [n[0], n[1], 0], [0, 0, 1.0]])
    return box(-ln / 2, ln / 2, -dn / 2, dn / 2, z0, z1).moved(loc(R, (c[0], c[1], 0.0)))
def prism(poly, z0, z1): return cq.Workplane("XY").polyline([tuple(map(float, p)) for p in poly]).close().extrude(z1 - z0).translate((0, 0, z0)).val()
def fillet3(Pts, r, n=6):
    Pts = [np.asarray(p, float) for p in Pts]; out = [Pts[0]]
    for i in range(1, len(Pts) - 1):
        a, b, c = Pts[i - 1], Pts[i], Pts[i + 1]; u1, u2 = (a - b) / np.linalg.norm(a - b), (c - b) / np.linalg.norm(c - b)
        ang = math.acos(np.clip(u1 @ u2, -1, 1)); t = min(r / math.tan(ang / 2), 0.45 * np.linalg.norm(a - b), 0.45 * np.linalg.norm(c - b))
        p1, p2 = b + u1 * t, b + u2 * t
        for s in np.linspace(0, 1, n): out.append((1 - s) ** 2 * p1 + 2 * s * (1 - s) * b + s ** 2 * p2)
    out.append(Pts[-1]); return out
def plen(Pts): return float(sum(np.linalg.norm(np.asarray(b) - np.asarray(a)) for a, b in zip(Pts[:-1], Pts[1:])))

def tool_shape():
    """INDX-Werkzeug vereinfacht (Kopf-System, Duesenspitze im Ursprung): Koerper 25 x 20 x 101 + Heizblock + Duese."""
    s = cq.Workplane("XY").box(25, 20, 87).translate((-2.5, 0, 28 + 43.5)).union(cq.Workplane("XY").box(18, 16, 14).translate((0, 0, 21)))
    s = s.union(cq.Workplane("XY").circle(4.5).extrude(8).translate((0, 0, 6))).union(cq.Solid.makeCone(0.8, 4.5, 6.0))
    return s.val()
def head_shape():
    """INDX Smart Head vereinfacht (Huellkoerper des Bondtech-Modells, ohne Werkzeug)."""
    s = cq.Workplane("XY").box(50, 62.4, 112.5).translate((37, 0, 40 + 56.25)).union(cq.Workplane("XY").box(24, 44, 26).translate((24, 0, 27)))
    s = s.union(cq.Workplane("YZ").circle(21).extrude(34).translate((62, 0, 110)))
    return s.val()

def effector_plate():
    """Gelenkplatte.  v9 (E_OFF > 0): Duese E_OFF vor der Plattenmitte -> kurze Finger (x 24 ... -29), keine Fingertaschen; sonst wie v5."""
    if P.E_OFF == 0: return C5.effector_plate()
    J = M.EFF_J; z0 = M.H_FRAME - 20.0; F0, F1 = C5.FINGER_Y0, C5.FINGER_Y1
    bx0, by0 = (16.0, 30.0) if P.TOP else (-14.0, 31.0)      # v10: Taille bis x 16 (|y| <= 37): daneben stehen beim Andocken die senkrechten Fuehrungsrohre der Nachbarn (y +-50)
    o = C5.hull_xy([((J[0][0], J[0][1]), 14.0), ((J[3][0], J[3][1]), 14.0), ((J[4][0], J[4][1]), 14.0), ((J[5][0], J[5][1]), 14.0), ((bx0, by0), 6.0), ((bx0, -by0), 6.0)])
    p = cq.Workplane("XY").polyline([tuple(q) for q in o]).close().extrude(10.0).translate((0, 0, z0))                          # Koerper bis x -20, dort |y| <= 37 (Nachbarboegen im Dock)
    for s_, fj in ((1, J[1]), (-1, J[2])):
        p = p.union(cq.Workplane("XY").box(bx0 - fj[0], F1 - F0, 10.0).translate(((bx0 + fj[0]) / 2, s_ * (F0 + F1) / 2, z0 + 5)))
        p = p.union(cq.Workplane("XY").circle(13.5).extrude(10.0).translate((fj[0], fj[1], z0)))
    if P.TOP: p = p.cut(cq.Workplane("XY").box(76.0, 2 * F0, 30.0).edges("|Z").fillet(6.0).translate((-28.0, 0, z0 + 5)))      # v10: Schlitz x -66 ... +10 offen, Schlauch geht senkrecht durch die Platte
    else: p = p.cut(cq.Workplane("XY").box(60.0, 2 * F0, 30.0).edges("|Z").fillet(6.0).translate((-36.0, 0, z0 + 5)))          # Spalt x -66 ... -6 offen (Fuehrungsbogen)
    p = p.cut(cq.Workplane("XY").box(40.0 if getattr(P, "V12", False) else 34.0, 28.0, 30.0).edges("|Z").fillet(6.0).translate((36.0, 0.0, z0 + 5)))                 # Fenster (CPAP, Kabel)
    p = p.cut(cq.Workplane("XY").box(40.0, 60.0, 30.0).edges("|Z").fillet(10.0).translate((108.0, 0.0, z0 + 5)))               # Erleichterung hinten
    for j in J: p = p.union(cq.Workplane("XY").circle(8.0).extrude(4.0).translate((j[0], j[1], z0 + 10.0)))
    return p.val()

def slot_of(tool): return tool + (P.N_SLOTS - P.N_TOOLS) // 2       # Werkzeug k steht auf Dockplatz slot_of(k)
KV, KH = (22.5, 20.0) if P.V9 else (27.5, 27.5)      # Neigung in den vorderen / hinteren Bettecken laut Neigungskarte
POSES = {   # tcp und Richtungen im v7-Rahmen (Tuer bei -y); head / bed = (Azimut, Neigung)
    "ref": dict(tcp=(0.0, 0.0, 150.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "unten": dict(tcp=(0.0, 0.0, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "oben": dict(tcp=(0.0, 0.0, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "kipp_tuer": dict(tcp=(0.0, -117.5, 400.0), head=(270.0, 30.0), bed=(0.0, 0.0), tool=3),
    "kipp_tuer_unten": dict(tcp=(-127.0, -117.5, 0.3), head=(270.0, KV), bed=(0.0, 0.0), tool=0),
    "kipp_hinten": dict(tcp=(127.0, 117.5, 500.0), head=(30.0, KH), bed=(0.0, 0.0), tool=7),
    "kipp_hl": dict(tcp=(-127.0, 117.5, 250.0), head=(150.0, KH), bed=(0.0, 0.0), tool=0),
    "kipp_vr": dict(tcp=(127.0, -117.5, 250.0), head=(330.0, KV), bed=(0.0, 0.0), tool=7),
    "kipp_mitte": dict(tcp=(0.0, 0.0, 120.0), head=(90.0, 35.0), bed=(270.0, 12.0), tool=4),
    "ecke_vl": dict(tcp=(-127.0, -117.5, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=0),
    "ecke_hr": dict(tcp=(127.0, 117.5, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=7),
    "dock0": dict(tcp=(P.xk(slot_of(0)), P.Y_ROW, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=0),
    "dock3": dict(tcp=(P.xk(slot_of(3)), P.Y_ROW, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "dockN": dict(tcp=(P.xk(slot_of(P.N_TOOLS - 1)), P.Y_ROW, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=P.N_TOOLS - 1),
    "vor_dock3": dict(tcp=(P.xk(slot_of(3)), P.Y_ROW + 26.0, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "leer_vor4": dict(tcp=(P.xk(slot_of(4)), P.Y_ROW + 26.0, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=None),
    "leer_rand": dict(tcp=(P.xk(0), P.Y_ROW, P.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=None),
    "bett_vorn": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(270.0, 15.0), tool=3),
    "bett_hinten": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(90.0, 15.0), tool=3),
    "bett_links": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(180.0, 15.0), tool=3),
    "bett_schraeg": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(315.0, 15.0), tool=3),
}
if getattr(P, "V12", False):               # v12: Rundbett D 420 - Rand- und Kipplagen auf der runden Flaeche (Neigungen nach v12/reach12.py)
    for k_ in ("ecke_vl", "ecke_hr"): POSES.pop(k_)
    POSES.update(
        kipp_tuer=dict(tcp=(0.0, -110.0, 400.0), head=(270.0, 27.5), bed=(0.0, 0.0), tool=3),
        kipp_tuer_unten=dict(tcp=(-100.0, -100.0, 0.3), head=(270.0, 20.0), bed=(0.0, 0.0), tool=0),
        kipp_hinten=dict(tcp=(100.0, 100.0, 500.0), head=(30.0, 20.0), bed=(0.0, 0.0), tool=7),
        kipp_hl=dict(tcp=(-100.0, 100.0, 250.0), head=(150.0, 20.0), bed=(0.0, 0.0), tool=0),
        kipp_vr=dict(tcp=(100.0, -100.0, 250.0), head=(330.0, 20.0), bed=(0.0, 0.0), tool=7),
        rand_vl=dict(tcp=(-148.5, -148.5, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=0),
        rand_hr=dict(tcp=(148.5, 148.5, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=7),
        rand_h=dict(tcp=(0.0, 210.0, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
        rand_v=dict(tcp=(0.0, -210.0, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
        rand_l=dict(tcp=(-210.0, 0.0, 250.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=1),
        rand_r=dict(tcp=(210.0, 0.0, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=6))
    def _bp(az, tilt, r, phi, h):
        """Punkt (r, phi im Bett-System v7, h ueber dem Bett) bei geneigtem Bett -> Welt v7."""
        bd = BED.solve(az - 90.0, tilt, 0.0); q = np.array([r * math.cos(math.radians(phi - 90.0)), r * math.sin(math.radians(phi - 90.0)), h]); p = RZ @ (bd["p"] + bd["R"] @ q)
        return (float(p[0]), float(p[1]), float(p[2]))
    POSES.update(                                  # v12 (01.12.): Bett bis 30 Grad geneigt (v12/bett30_12.py) - Bettmitte, Rand oben, Rand unten, seitlich
        bett30_vorn=dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(270.0, 30.0), tool=3),
        bett30_hinten=dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(90.0, 30.0), tool=3),
        bett30_links=dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(180.0, 30.0), tool=3),
        bett30_schraeg=dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(315.0, 30.0), tool=3),
        bett30_rand_h=dict(tcp=_bp(90.0, 30.0, 205.0, 90.0, 30.0), head=(0.0, 0.0), bed=(90.0, 30.0), tool=3),
        bett30_rand_v=dict(tcp=_bp(90.0, 30.0, 205.0, 270.0, 30.0), head=(0.0, 0.0), bed=(90.0, 30.0), tool=3),
        bett30_rand_l=dict(tcp=_bp(270.0, 30.0, 190.0, 180.0, 30.0), head=(0.0, 0.0), bed=(270.0, 30.0), tool=1),
        bett30_rand_r=dict(tcp=_bp(210.0, 30.0, 205.0, 30.0, 30.0), head=(0.0, 0.0), bed=(210.0, 30.0), tool=6))
_tc = {}
def tube_fixed(k):
    """fester Schlauch Trockenbox -> Halter (v7-Rahmen); Werkzeuge der linken Haelfte aus der linken Box."""
    s = slot_of(k); x = P.xk(s); left = k < P.N_TOOLS / 2; sg = -1.0 if left else 1.0
    if P.TOP:       # v10: vom Halter an der schraegen Wand senkrecht hinunter bis auf Spulenhoehe, dort durch die Wand in die Box (aeusseres Tool = unterste Spule)
        h = P.holder7(s); n = P.U(P.FACES[3 if left else 5][0]); zs = P.spool_z(k if left else P.N_TOOLS - 1 - k); w = P.H_IN + P.WALL + 34.0
        return fillet3([(h[0], h[1], P.Z_H - 6), (h[0], h[1], zs + 48), (h[0] + n[0] * 26, h[1] + n[1] * 26, zs + 8), (h[0] + n[0] * w, h[1] + n[1] * w, zs + 8)], 24.0)
    bx = P.BOX_L if left else P.BOX_R; q = (bx[3] if left else bx[0]); c = bx.mean(axis=0)
    e = q + (c - q) / np.linalg.norm(c - q) * 34.0                         # Sammler in der Box, vordere innere Ecke
    i = (k if left else P.N_TOOLS - 1 - k); zs = P.spool_z(i); zc = 486.0 + 3.2 * i
    t = P.face_frame(3 if left else 5)[2] * (-1.0 if left else 1.0)          # entlang der Wand von der Tuer weg
    pts = [(x, P.Y_HOLD, P.Z_HOLD - 6), (x, P.Y_HOLD, zc), (x, P.Y_F + 10 + 2.5 * i, zc), (sg * (P.HI[4][0] + 8), P.Y_F + 10 + 2.5 * i, zc), (e[0], e[1], zc)]
    if abs(zc - zs) > 90: pts += [(e[0], e[1], zs + 8), (e[0] + t[0] * 46, e[1] + t[1] * 46, zs + 8)]
    else: pts += [(e[0] + t[0] * 46, e[1] + t[1] * 46, zc)]
    return fillet3(pts, 60.0)

def build(pose="ref", full=True):
    """-> (Teileliste, info).  Teil = dict(name, grp, shape, col[, alpha])."""
    sp = POSES[pose] if isinstance(pose, str) else pose
    Rh = rot_tilt(sp["head"][0] - 90.0, sp["head"][1]); tcp = v5(sp["tcp"])
    hx = HX.ik(tcp, Rh); bd = BED.solve(sp["bed"][0] - 90.0, sp["bed"][1], 0.0)
    tool_on = sp.get("tool", 3)
    parts = []
    def add(name, grp, shape, col, alpha=1.0, kin=False, **kw):
        if isinstance(shape, cq.Workplane): shape = shape.val()
        if kin: shape = shape.moved(L7)
        parts.append(dict(name=name, grp=grp, shape=shape, col=COL.get(col, col), alpha=alpha, **kw))
    def addk(name, grp, shape, col, alpha=1.0, **kw): add(name, grp, shape, col, alpha, kin=True, **kw)
    zf, zt, zc_ = P.Z_FLOOR, P.Z_TOP, P.Z_CEIL
    FN = ["hinten_rechts", "hinten", "hinten_links", "vorn_links", "Front", "vorn_rechts"]
    # ------------------------------------------------------------------ Rahmen: Sechseck, Bosch 40x40
    Hm = P.hexagon(22.0)
    for i in range(6):
        b = Hm[i] / np.linalg.norm(Hm[i]); t = np.array([-b[1], b[0]])
        add(f"Pfosten_{i+1}_40x40", "rahmen", obox(Hm[i], t, b, 40, 40, zf, zt), "prof")
        add(f"Rolle_{i+1}", "rollen", comp([obox(Hm[i] * 0.97, t, b, 60, 60, P.Z_BASE - 6, P.Z_BASE), cyl((Hm[i][0] * 0.97 - 11 * t[0], Hm[i][1] * 0.97 - 11 * t[1], P.Z_CAST + 25), (Hm[i][0] * 0.97 + 11 * t[0], Hm[i][1] * 0.97 + 11 * t[1], P.Z_CAST + 25), 25.0)]), "motor")
    for i in range(6):
        c, n, t, ln = P.face_frame(i, 22.0); ln -= 56.0
        if ln < 30: continue                    # v11: schraege Seiten entfallen
        add(f"Grundrahmen_{FN[i]}_40x80", "rahmen", obox(c, t, n, ln, 40, P.Z_BASE, zf), "base")
        add(f"Kopfring_{FN[i]}", "rahmen", obox(c, t, n, ln, 40, zt - 40, zt), "prof")
        for z in P.RING_Z + ((1000.0,) if i != 4 else ()):
            nm = "Tuersturz" if (i == 4 and z == 500.0) else f"Ring_{FN[i]}_{int(z)}"
            add(nm, "ring", obox(c, t, n, ln, 40, z - 20, z + 20), "ring")
    add("Bodenplatte", "rahmen", prism(P.HO, zf, zf + 10), "steel")
    add("Kammerboden_isoliert", "kammer", prism(P.HI, zf + 10, zf + 30), "iso")
    add("Kammerdecke_isoliert", "kammer", prism(P.HI, zc_, zc_ + P.CEIL_T), "iso")
    if P.TRI: add("Kopfplatte_Alu_6", "rahmen", prism(P.hexagon(40.0), zt, zt + 6), "steel")       # v8: Scheibe, verbindet Kopfring und die 3 Turmkoepfe
    else: add("Deckel", "paneel", prism(P.HO, zt, zt + 3), "pan", 0.5)
    # ------------------------------------------------------------------ Tuerme (v5-Rahmen)
    z_r0, z_r1 = -80 - M.Q_MAX - 20 - 40, M.ZC_MAX + 36
    SS = (-1, 1, -1); cd = math.cos(math.radians(P.DIAG_ANG - 330.0)); dwall = {0: P.D_DIAG / cd - 4, 1: P.D_DIAG / cd - 4, 2: P.R_C}
    if P.V11: dwall[0] = dwall[1] = P.D_S / math.cos(math.radians(30.0 + P.SIDE_ANG)) - 4      # v11: Tuerme A / B haengen an den Seitenwaenden
    for i in range(3):
        n = "ABC"[i]; L = C5.tw_loc(i)
        addk(f"Turm_{n}_40x80", "turm", box(-40, 40, -20, 20, zf + 10, zt).moved(L), "prof")
        for z in (P.RING_Z[0], 500.0, 1000.0, P.RING_Z[2]):
            addk(f"Turmanker_{n}_{int(z)}", "anker", box(-40, 40, -(dwall[i] - M.TOW_R), -20, z - 18, z + 18).moved(L), "anker")
        for s in (-1, 1):
            sd = "LR"[s > 0]
            addk(f"Schiene_{n}{sd}_MGN15", "turm", box(s * M.RAIL_T - 7.5, s * M.RAIL_T + 7.5, 20, 30, z_r0, z_r1).moved(L), "rail")
            addk(f"Antriebsbock_{n}{sd}", "antrieb", box(s * 40, s * 79, -14, 46, M.Z_DRIVE - 22, M.Z_DRIVE + 22).cut(box(s * 46, s * 73, -8, 40, M.Z_DRIVE - 30, M.Z_DRIVE + 30)).moved(L), "cnc")
            addk(f"Scheibe_20Z_{n}{sd}", "antrieb", cyl((s * 58, -5.5, M.Z_DRIVE), (s * 58, 5.5, M.Z_DRIVE), 6.4).moved(L), "steel")
            addk(f"Motor_Delta_{n}{sd}", "antrieb", box(s * 58 - 21.15, s * 58 + 21.15, 46, 94, M.Z_DRIVE - 21.15, M.Z_DRIVE + 21.15).fuse(cyl((s * 58, 94, M.Z_DRIVE), (s * 58, 122, M.Z_DRIVE), 18.0)).moved(L), "motor")
            addk(f"Spannrolle_{n}{sd}", "antrieb", box(s * 40, s * 72, -12, 12, M.Z_IDLER - 22, M.Z_IDLER + 16).cut(box(s * 46, s * 80, -7, 7, M.Z_IDLER - 16, M.Z_IDLER + 30)).fuse(cyl((s * 58, -7, M.Z_IDLER), (s * 58, 7, M.Z_IDLER), 6.4)).moved(L), "cnc")
            addk(f"Riemen_{n}{sd}_GT2_9", "antrieb", comp([box(s * 52 - 0.7, s * 52 + 0.7, -4.5, 4.5, M.Z_IDLER, M.Z_DRIVE), box(s * 64.4 - 0.7, s * 64.4 + 0.7, -4.5, 4.5, M.Z_IDLER, M.Z_DRIVE)]).moved(L), "belt")
    # ------------------------------------------------------------------ Hexapod (v5-Rahmen)
    for j in range(6):
        i, s = j // 2, (-1 if j % 2 == 0 else 1); n = HX.names[j]; zc = hx["zc"][j]; L = C5.tw_loc(i)
        addk(f"Wagen_{n}", "hexa", box(s * 6, s * 58, 36, 46, zc - 35, zc + 35).fuse(box(s * 28, s * 52, 46, M.C_OFF - 16, zc - 30, zc - 8)).fuse(box(s * 36, s * 44, 46, M.C_OFF - 30, zc - 8, zc + 26)).moved(L), "cnc")
        addk(f"Fuehrungswagen_{n}_MGN15H", "hexa", box(s * M.RAIL_T - 17, s * M.RAIL_T + 17, 22, 36, zc - 29.4, zc + 29.4).moved(L), "rail")
        a = np.asarray(AXC[j]); pc = hx["top"][j]
        addk(f"Kugel_Wagen_{n}", "hexa", sphere(pc, 6.35).fuse(cyl(pc, pc + a * 20.0, 3.0)), "steel")
        pe = hx["Bw"][j]; v = (pc - pe) / np.linalg.norm(pc - pe)
        addk(f"Arm_{n}_CFK_10x8", "hexa", cyl(pe + v * 18, pc - v * 18, 5.0), "cfk")
        addk(f"Pfannen_{n}", "hexa", comp([cyl(pe + v * 4, pe + v * 18, 8.0), cyl(pc - v * 18, pc - v * 4, 8.0)]), "steel")
        ae = Rh @ (-np.asarray(AXE[j]))
        addk(f"Kugel_Effektor_{n}", "kopf", sphere(pe, 6.35).fuse(cyl(pe, pe + ae * (10.0 / max(abs((Rh.T @ ae)[2]), 0.3) + 2.0), 3.0)), "steel")
    Lk = loc(Rh, tcp)
    addk("Effektor_Dreieck", "kopf", effector_plate().moved(Lk), "cncr")
    addk("INDX_Traeger", "kopf", C5.indx_carrier().moved(Lk), "cnc")
    addk("INDX_Smart_Head_vereinfacht", "kopf", head_shape().moved(Lk), "indx")
    tl = tool_shape(); BN = "Fuehrungsbogen"
    bow = C5.bow_shape()
    if tool_on is not None:
        addk(f"Werkzeug_T{tool_on+1}_am_Kopf", "kopf", tl.moved(Lk), "steel"); addk(f"{BN}_T{tool_on+1}", "kopf", bow.moved(Lk), "bow")
    um0 = tcp + Rh @ np.array([86.0, 0.0, M.H_FRAME - 16.0]); um1 = np.array([110.0, 0.0, M.Z_CEIL])
    addk("Versorgung_Link_CPAP", "versorgung", tube([um0, um0 + Rh @ np.array([16.0, 0, 70.0]), um1 - np.array([0, 0, 150.0]), um1], 10.0), "hose")
    # ------------------------------------------------------------------ Bett (v5-Rahmen, kippt nur)
    Rb, pb = bd["R"], bd["p"]; Lb = loc(Rb, pb); ex, ey, eh = M.BED_ENV
    if P.V9: ex, ey = ey, ex                    # v9: Huellraum 377,4 in Bandrichtung (y_v7 = x_v5); in v7 / v8 lag er um 90 Grad verdreht
    addk("Infinity_Bed_Huellraum", "bett", box(-ex / 2, ex / 2, -ey / 2, ey / 2, -eh, -4).moved(Lb), "bed")
    if P.V9: addk("Foerderband_PEI", "bett", box(-ex / 2 + 2, ex / 2 - 2, -M.PY / 2, M.PY / 2, -4, 0).moved(Lb), "pei")
    else: addk("Foerderband_PEI", "bett", box(-M.PX / 2, M.PX / 2, -ey / 2 + 2, ey / 2 - 2, -4, 0).moved(Lb), "pei")
    sx_, sy_ = (170, 150) if P.V9 else (150, 170)
    star = [box(-sx_, sx_, -sy_, sy_, -eh - 12, -eh)]
    if P.TRAY and not P.TOP:                    # kleine Teilewanne am Bett (kippt mit): direkt unter der Bandkante vorn, innen Breite x Tiefe x Hoehe
        tw, td, th = P.TRAY; x1 = -ex / 2 - 2.0; x0 = x1 - td - 4.0
        addk(f"Teilewanne_{tw:.0f}x{td:.0f}x{th:.0f}", "bett", box(x0, x1, -tw / 2 - 2, tw / 2 + 2, -12.0 - th - 2, -12.0).cut(box(x0 + 2, x1 - 2, -tw / 2, tw / 2, -12.0 - th, 0.0)).fuse(box(x1, x1 + 14.0, -60, 60, -12.0 - th - 2, -12.0 - th + 1)).moved(Lb), "steel")
    for i in range(3):
        u, t = C5.tw_axes(i); S = M.BED_RS * u + np.array([0, 0, M.BED_ZS])
        foot = np.array([np.clip(S[0] * 0.55, -sx_ + 10, sx_ - 10), np.clip(S[1] * 0.6, -sy_ + 10, sy_ - 10), -eh - 6.0])
        star.append(cyl(foot, S, 12.0)); star.append(sphere(S, 14.0))
    addk("Bettstern", "bett", comp(star).moved(Lb), "cnc")
    for i in range(3):
        n = "ABC"[i]; u, t = C5.tw_axes(i); zh = bd["zh"][i]; L = C5.tw_loc(i)
        ph = M.BED_RR * u + np.array([0, 0, zh]); S = bd["S"][i]; de = M.TOW_R - M.BED_RR
        addk(f"Strebe_{n}", "bett", comp([cyl(ph, S, 8.0), sphere(S, 7.94), cyl(ph - t * 9, ph + t * 9, 11.0)]), "cnc")
        addk(f"Bettschlitten_{n}", "bett", box(-50, 50, 36, 48, zh - 20, zh + 75).fuse(box(-19, 19, 48, de + 12, zh - 14, zh + 14)).fuse(box(min(SS[i] * 44, SS[i] * 88), max(SS[i] * 44, SS[i] * 88), -4, 48, zh + 52, zh + 62)).moved(L), "cnc")
        for s in (-1, 1):
            addk(f"Fuehrungswagen_Bett_{n}{'LR'[s > 0]}", "bett", box(s * M.RAIL_T - 17, s * M.RAIL_T + 17, 22, 36, zh + 5.6, zh + 64.4).moved(L), "rail")
        ts = SS[i] * M.SCREW_T
        addk(f"Spindel_{n}_SFU1204", "bett", cyl((ts, M.SCREW_D, zf + 10), (ts, M.SCREW_D, 80.0), 6.0).moved(L), "steel")
        addk(f"Mutter_{n}", "bett", cyl((ts, M.SCREW_D, zh + 24), (ts, M.SCREW_D, zh + 62), 11.0).moved(L), "steel")
        addk(f"BK10_{n}", "bett", box(ts - 30, ts + 30, M.SCREW_D - 12.5, M.SCREW_D + 12.5, zf + 10, zf + 44).moved(L), "cnc")
        addk(f"Motor_Bett_{n}_Bremse", "bett", box(ts - 21.15, ts + 21.15, M.SCREW_D - 21.15, M.SCREW_D + 21.15, zf - 76, zf - 4).moved(L), "motor")
    # ------------------------------------------------------------------ Docks vorn (v7-Rahmen), Gassen, Halter, Schlaeuche
    half = P.LANE_HALF + 15.0; nd = P.U(P.DIAG_ANG); xw = (P.D_DIAG - nd[1] * P.Y_BAR) / nd[0]
    add("Dockleiste_15x15", "dock", box(-half, half, P.Y_BAR - 7.5, P.Y_BAR + 7.5, P.Z_BAR - 7.5, P.Z_BAR + 7.5), "prof")
    for sg in (-1, 1):
        if P.TOP: add(f"Dockkonsole_{'LR'[sg > 0]}", "dock", box(sg * 150 - 10, sg * 150 + 10, P.Y_F - 20, P.Y_BAR + 7.5, 520, P.Z_BAR - 7.5), "cnc")      # v10: Leiste auf 2 Konsolen am Tuersturz, Waende bleiben frei fuer die Schlaeuche
        else: add(f"Dockhalter_{'LR'[sg > 0]}", "dock", box(sg * half, sg * (xw - 1), P.Y_BAR - 7.5, P.Y_BAR + 7.5, P.Z_BAR - 20, P.Z_BAR + 7.5), "cnc")
    info_t = []
    for s_ in range(P.N_SLOTS):
        x = P.xk(s_)
        add(f"Dock_Platz{s_+1}", "dock", box(x - 14.25, x + 14.25, P.Y_ROW - 50.7, P.Y_ROW - 16.1, P.Z_TIP + 11.6, P.Z_TIP + 80.9), "druck")
    for k in range(P.N_TOOLS):
        s_ = slot_of(k); x = P.xk(s_); c = TCOL[k]; s5 = P.N_SLOTS - 1 - s_; sh = np.array([0, M.tool_y(s5) - M.tool_y(0), 0])     # v5-Platzindex laeuft gespiegelt (x7 = -y5)
        if k != tool_on:
            add(f"Werkzeug_T{k+1}", "dock", tl.moved(loc(RZ, (x, P.Y_ROW, P.Z_TIP))), "steel")
            add(f"{BN}_T{k+1}", "bogen", bow.moved(loc(RZ, (x, P.Y_ROW, P.Z_TIP))), "bow")
            if P.TOP: _p = S5.parked_tube(s5); X, ti = _p[1], _p[2]
            else:
                if "park" not in _tc: _tc["park"] = S5.parked_tube(0)
                X = _tc["park"][1] + sh; ti = _tc["park"][2]
            addk(f"Schlauch_frei_T{k+1}", "tube", tube(X[::2], 2.0), c)
        else:
            key = (pose if isinstance(pose, str) else str(sp), k)
            if key not in _tc: _tc[key] = S5.active_tube(tcp, Rh, s5)
            X, ti = _tc[key][1], _tc[key][2]
            addk(f"Schlauch_frei_T{k+1}", "tube_aktiv", tube(X[::2], 2.0), c)
        F = tube_fixed(k)
        add(f"Schlauch_fest_T{k+1}", "tube_fest", tube(F[::2] + [F[-1]], 2.0), c)
        hx_, hy_, hz_ = (P.holder7(s_) if P.TOP else (x, P.Y_HOLD, P.Z_HOLD))
        add(f"Halter_T{k+1}", "halter", box(hx_ - 8, hx_ + 8, hy_ - 8, hy_ + 8, hz_ - 28, hz_ - 8).fuse(cyl((hx_, hy_, hz_ - 8), (hx_, hy_, hz_ + 4), 5.0)), "hold")
        info_t.append(dict(k=k, rmin=float(ti["rmin"]), apex=float(X[:, 2].max()), fest=plen(F)))
    if P.TOP:
        for nm_, fi_, i0, i1 in (() if P.V11 else (("L", 3, 3, 2), ("R", 5, 4, 5))):
            a_, b_ = P.HI[i0], P.HI[i1]; t_ = (b_ - a_) / np.linalg.norm(b_ - a_); n_ = P.U(P.FACES[fi_][0]); c_ = a_ + t_ * (P.H_A0 + 1.5 * P.H_PITCH) - n_ * 4.0
            add(f"Halterleiste_{nm_}", "halter", obox(c_, t_, n_, 3 * P.H_PITCH + 40, 8, P.Z_H - 40, P.Z_H - 28), "cnc")
        tw, td, th = P.TRAY; y1 = -P.BED_ENV[1] / 2 - 22.0       # v10: Teilewanne steht auf dem Kammerboden vor dem Bett
        add(f"Teilewanne_{tw:.0f}x{td:.0f}x{th:.0f}", "kammer", box(-tw / 2 - 2, tw / 2 + 2, y1 - td - 4, y1, zf + 30, zf + 32 + th).cut(box(-tw / 2, tw / 2, y1 - td - 2, y1 - 2, zf + 32, zf + 200)), "steel")
    else: add("Halterleiste", "halter", box(-half, half, P.Y_F, P.Y_F + 34, 480, 494), "cnc")
    for j in (range(P.N_SLOTS + 1) if P.GASSEN else ()):
        x = (j - P.N_SLOTS / 2) * P.PITCH
        poly = [(P.Y_LANE_LOW, P.Z_L0), (P.Y_LANE_LOW, P.Z_LS), (P.Y_LANE, P.Z_LS), (P.Y_LANE, P.Z_L1), (P.Y_F + 1, P.Z_L1), (P.Y_F + 1, P.Z_L0)]
        add(f"Trennblech_{j+1}", "gasse", cq.Workplane("YZ").polyline(poly).close().extrude(2.0).translate((x - 1.0, 0, 0)), "steel", 0.55)
    if P.GASSEN: add("Gassen_Deckblech", "gasse", box(-half, half, P.Y_LANE, P.Y_F + 1, P.Z_L1, P.Z_L1 + 2), "steel", 0.55)
    if not P.TRAY: add("Teilewanne", "kammer", box(-190, 190, P.Y_F + 12, -P.BED_ENV[1] / 2 - 20, zf + 32, zf + 110).cut(box(-186, 186, P.Y_F + 16, -P.BED_ENV[1] / 2 - 24, zf + 36, zf + 200)), "steel")
    # ------------------------------------------------------------------ Trockenboxen (Eigenbau), E-Box, Filter, Heizer
    for side, fi, sg in (() if P.V11 else (("L", 3, 1.0), ("R", 5, -1.0))):
        c0, n, t, ln = P.face_frame(fi, P.WALL); c = c0 + t * (P.BOX_SHIFT * sg); z0, z1 = P.BOX_Z0, P.BOX_Z0 + P.BOX_H
        shell = obox(c + n * P.BOX_DEP / 2, t, n, P.BOX_W, P.BOX_DEP, z0, z1).cut(obox(c + n * (P.BOX_DEP / 2 + 6), t, n, P.BOX_W - 12, P.BOX_DEP, z0 + 6, z1 - 6))
        add(f"Trockenbox_{side}_Gehaeuse", "box", shell, "box")
        add(f"Trockenbox_{side}_Tuer", "box_tuer", obox(c + n * (P.BOX_DEP + 3), t, n, P.BOX_W, 6, z0, z1), "door", 0.35)
        add(f"Trockenbox_{side}_Heizmodul", "box", obox(c + n * 60, t, n, 160, 90, z0 + 14, z0 + 14 + 110), "heat")
        for i in range(P.BOX_N):
            zs = P.spool_z(i); a = np.array([c[0] + n[0] * 22, c[1] + n[1] * 22, zs]); b = a + np.array([n[0], n[1], 0]) * P.SPOOL_W
            sp_ = cyl(a, b, P.SPOOL_D / 2).cut(cyl(a - (b - a) * 0.1, b + (b - a) * 0.1, 26.0))
            if i < P.BOX_USED: add(f"Spule_{side}{i+1}", "spule", sp_, "spool" if side == "L" else "spool2")
            else: add(f"Spulenplatz_{side}{i+1}_Reserve", "spule_res", sp_, "res", 0.3)
            add(f"Spulenachse_{side}{i+1}", "box", cyl(np.array([c[0] + n[0] * 6, c[1] + n[1] * 6, zs]), b + np.array([n[0], n[1], 0]) * 6, 12.0), "steel")
    c0, n, t, ln = P.face_frame(0, P.WALL); c = c0 + t * P.EBOX_SHIFT
    add("E_Box_Gehaeuse", "ebox", obox(c + n * P.EBOX[1] / 2, t, n, P.EBOX[0], P.EBOX[1], P.EBOX[2], P.EBOX[3]), "el")
    c0, n, t, ln = P.face_frame(2, P.WALL); c = c0 + t * P.FILT_SHIFT
    add("Abluftfilter_HEPA_Aktivkohle", "abluft", obox(c + n * P.FILT[1] / 2, t, n, P.FILT[0], P.FILT[1], P.FILT[2], P.FILT[3]), "filt")
    add("Abluft_Luefter_120", "abluft", obox(c + n * (P.FILT[1] / 2), t, n, 120, P.FILT[1] + 30, P.FILT[2] - 130, P.FILT[2] - 10), "motor")
    for fi, nm in ((0, "R"), (2, "L")):
        c0, n, t, ln = P.face_frame(fi, -32.0)
        add(f"Umluftheizer_{nm}", "heizung", obox(c0 + t * (150 if fi == 0 else -150), t, n, 130, 50, zf + 40, zf + 180), "heat")
    if P.V8:
        bx_ = 22.0 if (P.V9 and not P.TOP) else 0.0             # v9: neben die Teilewanne geschoben
        add("Abstreifer_Buerste", "kammer", box(125 + bx_, 175 + bx_, -258, -228, -14, 2), "druck"); add("Abfallschacht", "kammer", box(128 + bx_, 172 + bx_, -262, -224, zf + 110, -14).cut(box(131 + bx_, 169 + bx_, -259, -227, zf + 100, 0)), "steel")
        add("Offset_Sensor_Duese", "kammer", box(-170 - bx_, -130 - bx_, -258, -228, -22, -2), "el")
        c0, n, t, ln = P.face_frame(2, -42.0); add("Umluftfilter_Aktivkohle", "abluft", obox(c0 + t * 110, t, n, 160, 70, zf + 40, zf + 240), "filt")
    add("CPAP_Geblaese", "haube", box(-200, -100, 120, 220, zc_ + 22, zc_ + 80), "motor")
    add("Raspberry_Pi_Display", "haube", box(100, 200, 120, 190, zc_ + 22, zc_ + 52), "el")
    # ------------------------------------------------------------------ Paneele, Tueren
    if full:
        for i in (0, 1, 2, 3, 5):
            c, n, t, ln = P.face_frame(i, P.WALL - 2.0)
            if ln < 30: continue
            add(f"Paneel_{FN[i]}", "paneel", obox(c, t, n, ln - 4, 4, zf, zt), "pan", 0.3)
        c, n, t, ln = P.face_frame(4, 22.0); w = P.HI[4][0] - P.HI[3][0]
        add("Tuer_unten_Glas", "tuer", obox(c, t, n, w, 24, P.Z_DOOR[0], P.Z_DOOR[1]), "door", 0.3)
        add("Servicetuer_oben_Glas", "tuer", obox(c, t, n, w, 24, P.Z_DOOR[2], P.Z_DOOR[3]), "door", 0.3)
        add("Blende_Haube_Front", "paneel", obox(c, t, n, w, 24, P.Z_DOOR[3], zt - 40), "pan", 0.5)
    info = dict(pose=pose, tcp7=[float(v) for v in sp["tcp"]], zc=[float(z) for z in hx["zc"]], theta=[float(a) for a in hx["theta"]], q=[float(q) for q in bd["q"]], tool=tool_on, tubes=info_t)
    return parts, info

GRP = dict(rahmen="Rahmen", ring="Rahmen", rollen="Rahmen", turm="Tuerme_Antrieb", antrieb="Tuerme_Antrieb", anker="Tuerme_Antrieb", hexa="Hexapod", kopf="Kopf", versorgung="Kopf", bett="Bett",
           dock="Docks", bogen="Docks", halter="Docks", gasse="Docks", tube="Schlaeuche", tube_aktiv="Schlaeuche", tube_fest="Schlaeuche", box="Trockenboxen", box_tuer="Trockenboxen", spule="Trockenboxen",
           spule_res="Trockenboxen", ebox="Elektrik_Kammer", abluft="Elektrik_Kammer", heizung="Elektrik_Kammer", haube="Elektrik_Kammer", kammer="Elektrik_Kammer", paneel="Verkleidung", tuer="Verkleidung")
def one_solid(s):
    """Verbund ueberlappender Koerper -> ein Volumenkoerper, wenn moeglich."""
    sol = s.Solids() if hasattr(s, "Solids") else [s]
    if len(sol) <= 1: return sol[0] if sol else s
    try:
        f = sol[0]
        for o in sol[1:]: f = f.fuse(o)
        f = f.clean(); ss = f.Solids()
        return ss[0] if len(ss) == 1 else f
    except Exception: return s
def to_step(parts, fn, groups=None, tubes=True):
    asm = cq.Assembly(name=os.path.splitext(os.path.basename(fn))[0]); sub = {}; n = 0
    for p in parts:
        g = GRP.get(p["grp"], "Sonstiges")
        if groups and g not in groups: continue
        if g == "Schlaeuche" and not tubes: continue
        if g not in sub: sub[g] = cq.Assembly(name=g)
        c = C5.rend4.hexrgb(p["col"]) if hasattr(C5, "rend4") else None
        r, gg, b = [int(p["col"][i:i + 2], 16) / 255 for i in (1, 3, 5)]
        sub[g].add(one_solid(p["shape"]), name=p["name"], color=cq.Color(r, gg, b, p.get("alpha", 1.0))); n += 1
    for g, a in sub.items(): asm.add(a, name=g)
    asm.save(fn, "STEP")
    return n, os.path.getsize(fn)

if __name__ == "__main__":
    pose = sys.argv[1] if len(sys.argv) > 1 else "ref"
    parts, info = build(pose)
    print(P.VAR, pose, len(parts), "Teile; zc", [round(z) for z in info["zc"]], "theta", round(max(info["theta"]), 1), "q", [round(q, 1) for q in info["q"]])
    print("Schlauch fest", [round(t["fest"]) for t in info["tubes"]], "Rmin frei", [round(t["rmin"]) for t in info["tubes"]])
    if "--step" in sys.argv:
        fn = os.path.join(OUT, f"D5X-TC_{P.VAR}.step"); n, sz = to_step(parts, fn, tubes=False); print("STEP", fn, n, "Teile", round(sz / 1e6, 2), "MB")
