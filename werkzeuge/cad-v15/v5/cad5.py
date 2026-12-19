"""
D5X-TC v5 - Digitaler Zwilling (CadQuery).  Baugruppe in waehlbarer Pose, STEP-Export.
  python3 -m v5.cad5 --pose ref --step
"""
import argparse, json, math, os, pickle
import numpy as np
import cadquery as cq
from OCP.gp import gp_Trsf
from OCP.TopLoc import TopLoc_Location
from . import machine5 as M
from .kin5 import Hexa, Bed3PRS, rot_tilt
from . import study5 as S5

HERE = os.path.dirname(__file__)
OUT = os.path.join(HERE, "out"); CACHE = os.path.join(os.path.dirname(HERE), "v4", "cache")
os.makedirs(OUT, exist_ok=True); os.makedirs(CACHE, exist_ok=True)
INDX_STEP = "/home/claude/ext/INDX/CAD/INDX_simplified_1.19.step"

HX = Hexa(tow=M.TOW_ANG, center=(M.CX, 0.0), L=M.ARM_L, r_car=M.TOW_R - M.C_OFF, p_car=M.P_CAR, h=M.H_FRAME, B=M.EFF_J)
BED = Bed3PRS(tow=M.TOW_ANG, center=(M.CX, 0.0), rs=M.BED_RS, zs=M.BED_ZS, rr=M.BED_RR, ls=M.BED_LS)
TCOL = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#17becf"]
COL = dict(prof="#C9CDD2", ring="#9FC3E3", rail="#8D939A", cnc="#6F9BD8", cncr="#E0806F", motor="#3F4046", bed="#55585E", pei="#E2C36B",
           druck="#F0A85A", steel="#BFC2C7", indx="#5E6067", dry="#ECEBE6", el="#7FBF8C", iso="#F2E4B4", pan="#DCEAF2", cfk="#1E1E1E",
           anker="#D9463B", belt="#2A2A2A", glas="#CFE6F2", heat="#C0504D", filt="#7F9F5F", hose="#7030A0", rolle="#FFFFFF", bow="#F2B84B")
RS = np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]])     # INDX-STEP -> Maschine (Werkzeug zeigt nach -x)


def loc(R=None, t=(0, 0, 0)):
    R = np.eye(3) if R is None else R
    tr = gp_Trsf()
    tr.SetValues(R[0, 0], R[0, 1], R[0, 2], float(t[0]), R[1, 0], R[1, 1], R[1, 2], float(t[1]), R[2, 0], R[2, 1], R[2, 2], float(t[2]))
    return cq.Location(TopLoc_Location(tr))


def box(x0, x1, y0, y1, z0, z1):
    x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
    return cq.Solid.makeBox(x1 - x0, y1 - y0, z1 - z0, cq.Vector(x0, y0, z0))


def cyl(p0, p1, r):
    p0, p1 = np.asarray(p0, float), np.asarray(p1, float); v = p1 - p0; L = np.linalg.norm(v)
    return cq.Solid.makeCylinder(r, L, cq.Vector(*p0), cq.Vector(*(v / L)))


def sphere(c, r):
    return cq.Solid.makeSphere(r, cq.Vector(*[float(v) for v in c]))


def comp(shapes):
    return cq.Compound.makeCompound(list(shapes))


def tube(pts, r):
    pts = [np.asarray(p, float) for p in pts]
    return comp([cyl(a, b, r) for a, b in zip(pts[:-1], pts[1:]) if np.linalg.norm(b - a) > 1e-6] + [sphere(p, r) for p in pts[1:-1]])


def tw_axes(i):
    a = math.radians(M.TOW_ANG[i])
    return np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])


def tw_loc(i):
    """Turm-Lokal (tau, d, z) -> Welt.  d = 0 Turmachse, d > 0 zur Delta-Mitte."""
    u, t = tw_axes(i)
    return loc(np.column_stack([t, -u, [0, 0, 1.0]]), np.array([M.CX, 0, 0]) + M.TOW_R * u)


def tw_pt(i, tau, d, z):
    u, t = tw_axes(i)
    return np.array([M.CX, 0, 0]) + (M.TOW_R - d) * u + tau * t + np.array([0, 0, z])


# ---------------------------------------------------------------------------------------------
# Einzelteile
# ---------------------------------------------------------------------------------------------
def hull_xy(circles):
    from scipy.spatial import ConvexHull
    pts = np.array([(c[0] + r * math.cos(a), c[1] + r * math.sin(a)) for (c, r) in circles for a in np.linspace(0, 2 * math.pi, 28, endpoint=False)])
    return pts[ConvexHull(pts).vertices]


FINGER_Y0, FINGER_Y1, BODY_X0 = M.GAP / 2.0, 37.0, 8.0


def effector_plate():
    """Dreieck (CNC-10, 7075-T6, 10 mm) im Kopf-System (Ursprung Duesenspitze, +x weg von den Docks).
    Koerper hinter x = 8, davor nur die zwei Finger zu den vorderen Gelenken A2 / B1 mit 20 mm Spalt (keine Bruecke)."""
    J = M.EFF_J; z0 = M.H_FRAME - 20.0
    o = hull_xy([((J[0][0], J[0][1]), 14.0), ((J[3][0], J[3][1]), 14.0), ((J[4][0], J[4][1]), 14.0), ((J[5][0], J[5][1]), 14.0), ((14.0, 38.0), 6.0), ((14.0, -38.0), 6.0)])
    p = cq.Workplane("XY").polyline([tuple(q) for q in o]).close().extrude(10.0).translate((0, 0, z0))
    for s, fj in ((1, J[1]), (-1, J[2])):
        ym = s * (FINGER_Y0 + FINGER_Y1) / 2
        p = p.union(cq.Workplane("XY").box(24.0 - fj[0], FINGER_Y1 - FINGER_Y0, 10.0).translate(((24.0 + fj[0]) / 2, ym, z0 + 5)))
        p = p.union(cq.Workplane("XY").circle(13.5).extrude(10.0).translate((fj[0], fj[1], z0)))
        p = p.union(cq.Workplane("XY").box(20.0 - (fj[0] + 18.0), 7.0, 12.0).translate(((20.0 + fj[0] + 18.0) / 2, s * (FINGER_Y1 - 3.5), z0 - 6)))      # Rippe unter dem Finger
    p = p.union(cq.Workplane("XY").box(54.0, 2 * FINGER_Y0 + 2, 10.0).translate((-3.0, 0, z0 + 5)))                                               # Steg an der Fingerwurzel (x -30..24)
    p = p.cut(cq.Workplane("XY").box(90.0, 2 * FINGER_Y0, 30.0).translate((-75.0, 0, z0 + 5)))                                                    # Spalt x -120..-30 offen
    p = p.cut(cq.Workplane("XY").box(34.0, 28.0, 30.0).edges("|Z").fillet(6.0).translate((36.0, 0.0, z0 + 5)))                                    # Fenster Mitte (CPAP, Kabel)
    for sy in (-1, 1):
        p = p.cut(cq.Workplane("XY").box(30.0, 34.0, 30.0).edges("|Z").fillet(6.0).translate((36.0, sy * 44.0, z0 + 5)))                         # Fenster seitlich
        p = p.cut(cq.Workplane("XY").box(44.0, 12.0, 7.0).edges("|Z").fillet(4.0).translate((-36.0, sy * 23.5, z0 + 6.5)))                       # Tasche im Finger, 7 tief
    for j in J:
        p = p.union(cq.Workplane("XY").circle(8.0).extrude(4.0).translate((j[0], j[1], z0 + 10.0)))
    return p.val()


def indx_carrier():
    """INDX-Traeger (CNC-11, 7075): Anschraubflaeche wie MGN12H-Schlitten bei x = 35,4 (4x M3), oben an das Dreieck geschraubt."""
    H = M.H_FRAME
    s = cq.Workplane("XY").box(8, 48, H - 28 - 14).translate((70, 0, (H - 28 + 14) / 2))                  # senkrechte Platte x 66..74
    s = s.union(cq.Workplane("XY").box(8, 48, 38).translate((39.4, 0, 33)))                               # Anschraubflaeche x 35,4..43,4
    s = s.union(cq.Workplane("XY").box(38.6, 48, 10).translate((54.7, 0, 19)))                            # Fuss
    s = s.union(cq.Workplane("XY").box(22.6, 6, 26).translate((54.7, 0, 37)))                             # Rippe
    s = s.union(cq.Workplane("XY").box(24, 100, 8).translate((70, 0, H - 24)))                            # Flansch unter dem Dreieck (x 58..82)
    s = s.cut(cq.Workplane("XY").box(10, 32, 80).translate((70, 0, 105)))                                 # Fenster
    return s.val()


def bow_shape():
    """Fuehrungsbogen am Werkzeug (gedruckt, PA-CF): Klemme am Werkzeugkopf + Rohr R60 / 65 Grad + 60 gerade, Kopf-System."""
    P, ge, gt = S5.bow_pts((0, 0, 0))
    return comp([tube(P, 4.0), cyl((0, 0, M.TOOL_H - 9.0), (0, 0, M.TOOL_H + 3.0), 7.0)])


_indx = {}


def indx_shapes():
    """(Kopf mit einem Werkzeug, Werkzeug allein) aus dem Bondtech-STEP (GPL-3.0, nur gelesen)."""
    if _indx: return _indx["head"], _indx["tool"]
    fn = os.path.join(CACHE, "indx.brep")
    if os.path.exists(fn + ".head") and os.path.exists(fn + ".tool") and os.path.exists(fn + ".empty"):
        _indx["head"], _indx["tool"], _indx["empty"] = (cq.Shape.importBrep(fn + e) for e in (".head", ".tool", ".empty"))
    else:
        w = cq.importers.importStep(INDX_STEP)
        head, tool, empty = [], [], []
        for s in w.solids().vals():
            b = s.BoundingBox()
            if b.zmin > 15.5: continue                                       # die beiden Docks im Referenzmodell weglassen
            is_tool = abs(b.xmin) <= 10.6 and abs(b.xmax) <= 10.6 and b.zmin > -11.5 and b.zmax < 16.0
            if is_tool and any(abs(b.ymin - v) < 0.2 for v in (-29.5, -24.5, 66.4)): continue   # zweite Werkzeugkopie (Dock-Lage)
            head.append(s)
            (tool if is_tool else empty).append(s)
        _indx["head"], _indx["tool"], _indx["empty"] = comp(head), comp(tool), comp(empty)
        _indx["head"].exportBrep(fn + ".head"); _indx["tool"].exportBrep(fn + ".tool"); _indx["empty"].exportBrep(fn + ".empty")
    return _indx["head"], _indx["tool"]


POSES = {
    "ref": dict(tcp=(0.0, 0.0, 150.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "unten": dict(tcp=(0.0, 0.0, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "oben": dict(tcp=(0.0, 0.0, 500.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "kipp": dict(tcp=(20.0, 0.0, 120.0), head=(0.0, 30.0), bed=(180.0, 12.0), tool=3),
    "kipp_seite": dict(tcp=(0.0, 30.0, 200.0), head=(90.0, 30.0), bed=(270.0, 15.0), tool=5),
    "kipp_dock": dict(tcp=(-127.0, 0.0, 320.0), head=(180.0, 20.0), bed=(0.0, 0.0), tool=3),
    "rand_links": dict(tcp=(-127.0, -117.5, 125.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=7),
    "ecke_vl": dict(tcp=(-127.0, -117.5, 0.3), head=(0.0, 0.0), bed=(0.0, 0.0), tool=0),
    "ecke_hr": dict(tcp=(127.0, 117.5, 500.0), head=(45.0, 20.0), bed=(0.0, 0.0), tool=7),
    "ecke_vr": dict(tcp=(127.0, -117.5, 250.0), head=(315.0, 20.0), bed=(0.0, 0.0), tool=7),
    "ecke_hl": dict(tcp=(-127.0, 117.5, 500.0), head=(135.0, 20.0), bed=(0.0, 0.0), tool=0),
    "dock0": dict(tcp=(M.X_ROW, M.tool_y(0), M.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=0),
    "dock3": dict(tcp=(M.X_ROW, M.tool_y(3), M.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "dock7": dict(tcp=(M.X_ROW, M.tool_y(7), M.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=7),
    "vor_dock3": dict(tcp=(M.X_ROW + M.PRE_X, M.tool_y(3), M.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3),
    "leer_vor4": dict(tcp=(M.X_ROW + M.PRE_X, M.tool_y(4), M.Z_TIP - 2.0), head=(0.0, 0.0), bed=(0.0, 0.0), tool=None),
    "bett_links": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(180.0, 15.0), tool=3),
    "bett_rechts": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(0.0, 15.0), tool=3),
    "bett_vorn": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(270.0, 15.0), tool=3),
    "bett_hinten": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(90.0, 15.0), tool=3),
    "bett_schraeg": dict(tcp=(0.0, 0.0, 200.0), head=(0.0, 0.0), bed=(225.0, 15.0), tool=3),
}

_tcache = {}


def parked_tube_pts(k):
    if "park" not in _tcache:
        Pb, X0, info = S5.parked_tube(0); _tcache["park"] = (X0, info)
    X0, info = _tcache["park"]
    return X0 + np.array([0, M.tool_y(k) - M.tool_y(0), 0]), info


def active_tube_pts(tcp, Rh, k):
    key = (tuple(np.round(tcp, 2)), tuple(np.round(Rh.ravel(), 5)), k)
    if key not in _tcache:
        P, X, info = S5.active_tube(tcp, Rh, k); _tcache[key] = (X, info)
    return _tcache[key]


def build(pose="ref", full=True):
    """-> (Teileliste, info).  Teil = dict(name, grp, shape, col[, alpha])."""
    sp = POSES[pose] if isinstance(pose, str) else pose
    Rh = rot_tilt(*sp["head"]); tcp = np.array(sp["tcp"], float)
    hx = HX.ik(tcp, Rh); bd = BED.solve(sp["bed"][0], sp["bed"][1], 0.0)
    tool_on = sp.get("tool", 3)
    parts = []
    def add(name, grp, shape, col, alpha=1.0, **kw):
        if isinstance(shape, cq.Workplane): shape = shape.val()
        parts.append(dict(name=name, grp=grp, shape=shape, col=COL.get(col, col), alpha=alpha, **kw))
    xl, xr, yi, xc = M.XL_IN, M.XR_IN, M.Y_IN, M.X_CAB
    zf, zt = M.Z_FLOOR, M.Z_TOP
    zb0, zb1 = M.Z_BAY0, M.Z_BAY1
    # ------------------------------------------------------------------ Rahmen Hauptkoerper
    for (x, nx) in ((xl - 20, "L"), (xr + 20, "R")):
        for (y, ny) in ((-yi - 20, "v"), (yi + 20, "h")):
            add(f"Pfosten_{nx}{ny}", "rahmen", box(x - 20, x + 20, y - 20, y + 20, zf, zt), "prof")
        add(f"Grundrahmen_Y_{nx}", "rahmen", box(x - 20, x + 20, -yi, yi, M.Z_BASE_BOT, zf), "prof")
        add(f"Kopfring_Y_{nx}", "rahmen", box(x - 20, x + 20, -yi, yi, zt - 40, zt), "prof")
        for z in M.RING_Z:
            if nx == "L" and z == M.RING_Z[1]: continue                      # links innen frei: Schachtoeffnung
            add(f"Guertel_{nx}_{int(z)}", "ring", box(x - 20, x + 20, -yi, yi, z - 20, z + 20), "ring")
    xd = M.X_DOORPOST
    add("Tuerpfosten", "rahmen", box(xd - 20, xd + 20, -yi - 40, -yi, zf, zt), "prof")
    for (y, ny) in ((-yi - 20, "v"), (yi + 20, "h"), (0.0, "m")):
        add(f"Grundrahmen_X_{ny}", "rahmen", box(xl - 40, xr + 40, y - 20, y + 20, M.Z_BASE_BOT, zf), "prof")
    for (y, ny) in ((-yi - 20, "v"), (yi + 20, "h")):
        add(f"Kopfring_X_{ny}", "rahmen", box(xl, xr, y - 20, y + 20, zt - 40, zt), "prof")
    for z in M.RING_Z:
        add(f"Guertel_h_{int(z)}", "ring", box(xl, xr, yi, yi + 40, z - 20, z + 20), "ring")
        add(f"Guertel_vl_{int(z)}", "ring", box(xl, xd - 20, -yi - 40, -yi, z - 20, z + 20), "ring")
    zl = M.RING_Z[1]
    add("Querriegel_Tuer", "ring", box(xd + 20, xr, -yi - 40, -yi, zl - 20, zl + 20), "ring")
    add("Dockriegel", "ring", box(xl - 40, xl, -yi, yi, M.BAR_Z - 20, M.BAR_Z + 20), "ring")
    add("Grundplatte", "rahmen", box(xl - 40, xr + 40, -yi - 40, yi + 40, zf, zf + 10), "steel")
    # ------------------------------------------------------------------ Rahmen links: Trocknerschrank unten, Schlauchschacht oben
    zs1 = zb1 + 60.0
    for (y, ny) in ((-yi - 20, "v"), (yi + 20, "h")):
        add(f"Pfosten_Schrank_{ny}", "rahmen", box(xc - 40, xc, y - 20, y + 20, zf, zs1), "prof")
        add(f"Grundrahmen_Schrank_X_{ny}", "rahmen", box(xc - 40, xl - 40, y - 20, y + 20, M.Z_BASE_BOT, zf), "prof")
        for z in (zb0 - 20, 680.0, zb1 + 40):
            add(f"Schachtring_X_{ny}_{int(z)}", "ring", box(xc, xl - 40, y - 20, y + 20, z - 20, z + 20), "ring")
    add("Grundrahmen_Schrank_Y", "rahmen", box(xc - 40, xc, -yi, yi, M.Z_BASE_BOT, zf), "prof")
    for z in (zb0 - 20, 680.0, zb1 + 40):
        add(f"Schachtring_Y_{int(z)}", "ring", box(xc - 40, xc, -yi, yi, z - 20, z + 20), "ring")
    add("Schrankboden", "rahmen", box(xc - 40, xl - 40, -yi - 40, yi + 40, zf, zf + 10), "steel")
    for (x, y) in ((xc - 20, -yi - 20), (xr + 20, -yi - 20), (xc - 20, yi + 20), (xr + 20, yi + 20), (xl - 20, -yi - 20), (xl - 20, yi + 20)):
        add(f"Rolle_{int(x)}_{int(y)}", "rollen", comp([box(x - 30, x + 30, y - 30, y + 30, M.Z_BASE_BOT - 6, M.Z_BASE_BOT),
                                                         cyl((x - 11, y, M.Z_CASTER + 25), (x + 11, y, M.Z_CASTER + 25), 25.0)]), "motor")
    # ------------------------------------------------------------------ Tuerme
    z_r0, z_r1 = -80 - M.Q_MAX - 20 - 40, M.ZC_MAX + 36
    SS = (-1, 1, -1)
    for i in range(3):
        n = "ABC"[i]; L = tw_loc(i)
        add(f"Turm_{n}_40x80", "turm", box(-40, 40, -20, 20, zf + 10, zt).moved(L), "prof")
        for s in (-1, 1):
            sd = "LR"[s > 0]
            add(f"Schiene_{n}{sd}_MGN15", "turm", box(s * M.RAIL_T - 7.5, s * M.RAIL_T + 7.5, 20, 30, z_r0, z_r1).moved(L), "rail")
            add(f"Antriebsbock_{n}{sd}", "antrieb", comp([box(s * 40, s * 46, -14, 46, M.Z_DRIVE - 22, M.Z_DRIVE + 22),
                                                           box(s * 46, s * 72, -14, -8, M.Z_DRIVE - 16, M.Z_DRIVE + 16),
                                                           box(s * 46, s * 72, 16, 22, M.Z_DRIVE - 16, M.Z_DRIVE + 16),
                                                           box(s * 40, s * 79, 40, 46, M.Z_DRIVE - 21, M.Z_DRIVE + 21)]).moved(L), "cnc")
            add(f"Scheibe_20Z_{n}{sd}", "antrieb", cyl((s * 58, -5.5, M.Z_DRIVE), (s * 58, 5.5, M.Z_DRIVE), 6.4).moved(L), "steel")
            add(f"Motor_Delta_{n}{sd}_Bremse", "antrieb", comp([box(s * 58 - 21.15, s * 58 + 21.15, 46, 94, M.Z_DRIVE - 21.15, M.Z_DRIVE + 21.15),
                                                                cyl((s * 58, 94, M.Z_DRIVE), (s * 58, 122, M.Z_DRIVE), 18.0)]).moved(L), "motor")
            add(f"Spannrolle_{n}{sd}", "antrieb", comp([box(s * 40, s * 46, -12, 12, M.Z_IDLER - 50, M.Z_IDLER + 16),
                                                         box(s * 46, s * 72, -12, -7, M.Z_IDLER - 16, M.Z_IDLER + 16),
                                                         box(s * 46, s * 72, 7, 12, M.Z_IDLER - 16, M.Z_IDLER + 16),
                                                         cyl((s * 58, -5.5, M.Z_IDLER), (s * 58, 5.5, M.Z_IDLER), 6.4)]).moved(L), "cnc")
            add(f"Riemen_{n}{sd}_GT2", "antrieb", comp([box(s * 52 - 0.7, s * 52 + 0.7, -4.5, 4.5, M.Z_IDLER, M.Z_DRIVE),
                                                         box(s * 64.4 - 0.7, s * 64.4 + 0.7, -4.5, 4.5, M.Z_IDLER, M.Z_DRIVE)]).moved(L), "belt")
        for z in M.RING_Z:
            b0, b1 = tw_pt(i, -40, -20, z), tw_pt(i, 40, -20, z)
            if i == 0: w0, w1 = np.array([b0[0], yi, z]), np.array([b1[0], yi, z])
            elif i == 1: w0, w1 = np.array([b0[0], -yi, z]), np.array([b1[0], -yi, z])
            else: w0, w1 = np.array([xr, b0[1], z]), np.array([xr, b1[1], z])
            poly = [tuple(q[:2]) for q in (b0, b1, w1, w0)]
            add(f"Turmanker_{n}_{int(z)}", "anker", cq.Workplane("XY").polyline(poly).close().extrude(36.0).translate((0, 0, z - 18.0)), "anker")
    # ------------------------------------------------------------------ Hexapod
    axC = HEXA_AX["axC"]; axE = HEXA_AX["axE"]
    for j in range(6):
        i, s = j // 2, (-1 if j % 2 == 0 else 1); n = HX.names[j]; zc = hx["zc"][j]; L = tw_loc(i)
        add(f"Wagen_{n}", "hexa", comp([box(s * 6, s * 58, 36, 46, zc - 35, zc + 35), box(s * 46.5, s * 57.5, -2, 36, zc - 16, zc + 16),
                                        box(s * 28, s * 52, 46, M.C_OFF - 16, zc - 30, zc - 8), box(s * 36, s * 44, 46, M.C_OFF - 30, zc - 8, zc + 26)]).moved(L), "cnc")   # Ausleger zum Kugelbolzen
        add(f"Fuehrungswagen_{n}_MGN15H", "hexa", box(s * M.RAIL_T - 17, s * M.RAIL_T + 17, 22, 36, zc - 29.4, zc + 29.4).moved(L), "rail")
        a = np.asarray(axC[j]); pc = hx["top"][j]
        add(f"Kugel_Wagen_{n}", "hexa", comp([sphere(pc, 6.35), cyl(pc, pc + a * 20.0, 3.0)]), "steel")
        pe = hx["Bw"][j]; v = (pc - pe) / np.linalg.norm(pc - pe)
        add(f"Arm_{n}_CFK_10x8", "hexa", cyl(pe + v * 18, pc - v * 18, 5.0), "cfk")
        add(f"Pfannen_{n}", "hexa", comp([cyl(pe + v * 4, pe + v * 18, 8.0), cyl(pc - v * 18, pc - v * 4, 8.0)]), "steel")
        ae = Rh @ (-np.asarray(axE[j]))
        add(f"Kugel_Effektor_{n}", "kopf", comp([sphere(pe, 6.35), cyl(pe, pe + ae * (10.0 / max(abs((Rh.T @ ae)[2]), 0.3) + 2.0), 3.0)]), "steel")
    Lk = loc(Rh, tcp)
    add("Effektor_Dreieck", "kopf", effector_plate().moved(Lk), "cncr")
    add("INDX_Traeger", "kopf", indx_carrier().moved(Lk), "cnc")
    head, tool = indx_shapes()
    if tool_on is not None:
        add("INDX_Smart_Head_mit_Werkzeug", "kopf", head.moved(loc(Rh @ RS, tcp + Rh @ np.array([0, 0, 31.5]))), "indx", env=tuple(M.INDX_BOX), envloc=(Rh, tcp),
            mkey="indx_head", mbase=head, mR=Rh @ RS, mt=tcp + Rh @ np.array([0, 0, 31.5]))
        add(f"Fuehrungsbogen_T{tool_on}", "kopf", bow_shape().moved(Lk), "bow")
    else:
        emp = _indx["empty"]
        add("INDX_Smart_Head", "kopf", emp.moved(loc(Rh @ RS, tcp + Rh @ np.array([0, 0, 31.5]))), "indx", env=(12.0, 62.0, -31.2, 31.2, 0.0, 152.5), envloc=(Rh, tcp),
            mkey="indx_empty", mbase=emp, mR=Rh @ RS, mt=tcp + Rh @ np.array([0, 0, 31.5]))
    # Versorgungsstrang (INDX-Link + CPAP-Schlauch): hinter dem Kopf nach oben, zwischen den beiden C-Armen
    um0 = tcp + Rh @ np.array([86.0, 0.0, M.H_FRAME - 16.0]); um1 = np.array([M.X_UMB, 0.0, M.Z_CEIL])
    add("Versorgung_Link_CPAP", "versorgung", tube([um0, um0 + Rh @ np.array([16.0, 0, 70.0]), um1 - np.array([0, 0, 150.0]), um1], 10.0), "hose")
    # ------------------------------------------------------------------ Bett (kippt nur, zentriert)
    Rb, pb = bd["R"], bd["p"]; Lb = loc(Rb, pb)
    ex, ey, eh = M.BED_ENV; ox = -M.CX
    add("Infinity_Bed_Huellraum", "bett", comp([box(ox - ex / 2, ox + ex / 2, -ey / 2 + 26, ey / 2 - 26, -eh, -6),
                                                 cyl((ox - ex / 2 + 12, -ey / 2 + 14, -14), (ox + ex / 2 - 12, -ey / 2 + 14, -14), 13.0),
                                                 cyl((ox - ex / 2 + 12, ey / 2 - 14, -14), (ox + ex / 2 - 12, ey / 2 - 14, -14), 13.0),
                                                 box(ox - ex / 2, ox - ex / 2 + 12, -ey / 2, ey / 2, -eh, -4), box(ox + ex / 2 - 12, ox + ex / 2, -ey / 2, ey / 2, -eh, -4)]).moved(Lb), "bed")
    add("Foerderband_PEI", "bett", box(ox - M.PX / 2, ox + M.PX / 2, -ey / 2 + 2, ey / 2 - 2, -1.2, 0).moved(Lb), "pei")
    star = cq.Workplane("XY").box(300, 340, 12).translate((ox, 0, -eh - 6))
    for cx in (-75, 75):
        for cy in (-85, 0, 85):
            star = star.cut(cq.Workplane("XY").box(100, 56, 14).translate((ox + cx, cy, -eh - 6)))
    star = star.val(); arms = []
    for i in range(3):
        u, t = tw_axes(i)
        S = M.BED_RS * u + np.array([0, 0, M.BED_ZS])
        foot = np.array([np.clip(S[0] * 0.55, ox - 140, ox + 140), np.clip(S[1] * 0.6, -160, 160), -eh - 6.0])
        v = S - foot; Lh = np.linalg.norm(v[:2])
        ang = math.degrees(math.atan2(v[1], v[0])); el = math.degrees(math.atan2(v[2] + 4, Lh))
        beam = cq.Workplane("XY").box(Lh + 30, 30, 16).translate(((Lh + 30) / 2 - 15, 0, 0)).rotate((0, 0, 0), (0, 1, 0), -el).rotate((0, 0, 0), (0, 0, 1), ang).translate(tuple(foot))
        cup = cq.Workplane("XY").circle(14).extrude(20).translate((S[0], S[1], S[2] - 2)).cut(cq.Workplane("XY").sphere(8.3).translate(tuple(S)))
        arms.append(beam.val()); arms.append(cup.val())
    add("Bettstern", "bett", comp([star] + arms).moved(Lb), "cnc")
    for i in range(3):
        n = "ABC"[i]; u, t = tw_axes(i); zh = bd["zh"][i]; L = tw_loc(i)
        ph = np.array([M.CX, 0, 0]) + M.BED_RR * u + np.array([0, 0, zh]); S = bd["S"][i]; de = M.TOW_R - M.BED_RR
        add(f"Strebe_{n}", "bett", comp([cyl(ph, S, 8.0), sphere(S, 7.94), cyl(ph - t * 9, ph + t * 9, 11.0)]), "cnc")
        add(f"Bettschlitten_{n}", "bett", comp([box(-50, 50, 36, 48, zh - 20, zh + 75), box(-19, -11, 48, de + 12, zh - 14, zh + 14), box(11, 19, 48, de + 12, zh - 14, zh + 14),
                                                box(SS[i] * 44, SS[i] * 88, -4, 48, zh + 52, zh + 62)]).moved(L), "cnc")
        for s in (-1, 1):
            add(f"Fuehrungswagen_Bett_{n}{'LR'[s > 0]}", "bett", box(s * M.RAIL_T - 17, s * M.RAIL_T + 17, 22, 36, zh + 5.6, zh + 64.4).moved(L), "rail")
        ts = SS[i] * M.SCREW_T
        add(f"Spindel_{n}_SFU1204", "bett", cyl((ts, M.SCREW_D, zf + 10), (ts, M.SCREW_D, 80.0), 6.0).moved(L), "steel")
        add(f"Mutter_{n}", "bett", cyl((ts, M.SCREW_D, zh + 24), (ts, M.SCREW_D, zh + 62), 11.0).moved(L), "steel")
        add(f"BK10_{n}", "bett", box(ts - 30, ts + 30, M.SCREW_D - 12.5, M.SCREW_D + 12.5, zf + 10, zf + 44).moved(L), "cnc")
        add(f"Motor_Bett_{n}_Bremse", "bett", comp([box(ts - 21.15, ts + 21.15, M.SCREW_D - 21.15, M.SCREW_D + 21.15, zf - 76, zf - 4),
                                                    cyl((ts, M.SCREW_D, zf - 4), (ts, M.SCREW_D, zf + 10), 9.0)]).moved(L), "motor")
    # ------------------------------------------------------------------ Docks (links)
    half = (M.N_SLOTS * M.PITCH + 30) / 2
    add("Dockleiste_15x15", "dock", box(M.BAR_X - 7.5, M.BAR_X + 7.5, -half, half, M.BAR_Z - 7.5, M.BAR_Z + 7.5), "prof")
    for y in (-half + 10, half - 10):
        add(f"Dockhalter_{int(y)}", "dock", box(xl, M.BAR_X - 7.5, y - 5, y + 5, M.BAR_Z - 7.5, M.BAR_Z + 7.5), "cnc")
    bow = bow_shape()
    info_t = []
    for k in range(M.N_TOOLS):
        y = M.tool_y(k); c = TCOL[k]
        add(f"Dock_T{k}", "dock", box(M.X_ROW - 50.7, M.X_ROW - 16.1, y - 14.25, y + 14.25, M.Z_TIP + 11.6, M.Z_TIP + 80.9), "druck")
        if k != tool_on:
            add(f"Werkzeug_T{k}", "dock", tool.moved(loc(RS, (M.X_ROW, y, M.Z_TIP + 31.5))), "steel",
                env=(-15.0, 10.0, -10.0, 10.0, 0.0, M.TOOL_H), envloc=(np.eye(3), np.array([M.X_ROW, y, M.Z_TIP])),
                mkey="indx_tool", mbase=tool, mR=RS, mt=np.array([M.X_ROW, y, M.Z_TIP + 31.5]))
            add(f"Fuehrungsbogen_T{k}", "bogen", bow.moved(loc(np.eye(3), (M.X_ROW, y, M.Z_TIP))), "bow")
            X, ti = parked_tube_pts(k)
            add(f"Schlauch_T{k}", "tube", tube(X[::2], 2.0), c)
        else:
            X, ti = active_tube_pts(tcp, Rh, k)
            add(f"Schlauch_T{k}", "tube_aktiv", tube(X[::2], 2.0), c)
        info_t.append(dict(k=k, rmin=ti["rmin"], apex=float(X[:, 2].max()), pts=X.tolist()))
    # ------------------------------------------------------------------ Schlauchschacht (links oben, Teil der Kammer)
    add("Schachtboden_isoliert", "schacht", box(xc, xl - 40, -yi, yi, zb0, zb0 + 20), "iso")
    add("Schachtdecke_isoliert", "schacht", box(xc, xl, -yi, yi, zb1, zb1 + 20), "iso")
    add("Schachtrueckwand_Blech", "schacht", box(M.X_BAY - 2, M.X_BAY, -yi, yi, zb0 + 20, zb1), "steel")
    add("Schachtdaemmung", "schacht", box(xc, M.X_BAY - 2, -yi, yi, zb0 + 20, zb1), "iso")
    for j in range(M.N_TOOLS + 1):
        y = (j - M.N_TOOLS / 2) * M.PITCH
        add(f"Trennblech_{j}", "gasse", comp([box(M.X_BAY, M.X_LANE, y - 1, y + 1, M.Z_LANE_STEP, M.Z_LANE1),
                                               box(M.X_BAY, M.X_LANE_LOW, y - 1, y + 1, M.Z_LANE0, M.Z_LANE_STEP)]), "steel", alpha=0.35)
    add("Halterleiste", "schacht", comp([box(M.X_HOLD - 10, M.X_HOLD + 10, -half, half, M.Z_HOLD - 24, M.Z_HOLD - 8),
                                          box(M.X_HOLD - 6, M.X_HOLD + 6, -half, -half + 12, zb0 + 20, M.Z_HOLD - 24),
                                          box(M.X_HOLD - 6, M.X_HOLD + 6, half - 12, half, zb0 + 20, M.Z_HOLD - 24)]), "cnc")
    for k in range(M.N_TOOLS):
        add(f"Schlauchhalter_T{k}_PC4", "schacht", cyl((M.X_HOLD, M.tool_y(k), M.Z_HOLD - 8), (M.X_HOLD, M.tool_y(k), M.Z_HOLD + 4), 5.0), "steel")
    # ------------------------------------------------------------------ Trocknerschrank (links unten, ausserhalb der Kammer)
    dx, dy, dz = M.DRYER; x0d = xc + 2
    for lv, z0 in enumerate(M.DRY_Z):
        add(f"Auszug_{lv + 1}", "regal", comp([box(x0d, x0d + dx, -dy / 2 - 10, dy / 2 + 10, z0 - 8, z0), box(x0d, x0d + 6, -dy / 2 - 10, dy / 2 + 10, z0, z0 + 30)]), "cnc")
        add(f"Trockner_{lv + 1}_4_Spulen", "regal", box(x0d, x0d + dx, -dy / 2, dy / 2, z0, z0 + dz), "dry")
        for q in range(4):
            k = q if lv == 1 else 4 + q                                      # oberer Trockner -> T0..T3, unterer -> T4..T7
            yq = (q - 1.5) * 100.0; xo = M.X_HOLD
            if lv == 1:
                pts = [(xo, yq, z0 + dz), (xo, yq, z0 + dz + 30), (xo, M.tool_y(k), zb0 - 30), (xo, M.tool_y(k), M.Z_HOLD - 8)]
            else:
                yr = dy / 2 + 30 + q * 12
                pts = [(xo, yq, z0 + dz), (xo, yq, z0 + dz + 12), (xo - 40, yr, z0 + dz + 12), (xo - 40, yr, zb0 - 60), (xo, M.tool_y(k), zb0 - 20), (xo, M.tool_y(k), M.Z_HOLD - 8)]
            add(f"Zufuhr_T{k}", "zufuhr", tube(pts, 2.0), TCOL[k])
    # ------------------------------------------------------------------ Kammer: Decke, Boden, Heizung, Abluft, Behaelter
    ceil = cq.Workplane("XY").box(xr - xl, 2 * yi, M.CEIL_T).translate(((xl + xr) / 2, 0, M.Z_CEIL + M.CEIL_T / 2))
    for i in range(3):
        u, t = tw_axes(i); c = tw_pt(i, 0, 10, 0); ang = math.degrees(math.atan2(t[1], t[0]))
        ceil = ceil.cut(cq.Workplane("XY").box(176, 70, 60).rotate((0, 0, 0), (0, 0, 1), ang).translate((c[0], c[1], M.Z_CEIL + 10)))
    ceil = ceil.cut(cq.Workplane("XY").circle(34).extrude(60).translate((M.X_UMB, 0, M.Z_CEIL - 20)))
    add("Kammerdecke_isoliert", "kammer", ceil, "iso")
    floor = cq.Workplane("XY").box(xr - xl, 2 * yi, 20).translate(((xl + xr) / 2, 0, zf + 20))
    for i in range(3):
        u, t = tw_axes(i); c = tw_pt(i, 0, 30, 0); ang = math.degrees(math.atan2(t[1], t[0]))
        floor = floor.cut(cq.Workplane("XY").box(200, 110, 60).rotate((0, 0, 0), (0, 0, 1), ang).translate((c[0], c[1], zf + 20)))
    add("Kammerboden_isoliert", "kammer", floor, "iso")
    for q, (x0, x1) in enumerate(M.HEATER):
        add(f"Heizluefter_PTC_300W_{q + 1}", "heizung", comp([box(x0, x1, yi - 62, yi - 2, zf + 40, zf + 160), cyl(((x0 + x1) / 2, yi - 70, zf + 100), ((x0 + x1) / 2, yi - 62, zf + 100), 40.0)]), "heat")
    f = M.FILTER
    add("Filterkassette_HEPA_Aktivkohle", "abluft", comp([box(f[0], f[0] + 34, f[2], f[3], f[4], f[5]), box(f[0] + 36, f[1], f[2], f[3], f[4], f[5])]), "filt")
    add("Abluftluefter_140", "abluft", comp([box(xr, xr + 40, f[2] + 5, f[3] - 5, f[4] + 5, f[5] - 5), box(M.XR_OUT, M.XR_OUT + 14, f[2], f[3], f[4], f[5])]), "motor")
    add("Zuluftklappe_gefiltert", "abluft", box(-335, -235, yi + 30, yi + 44, zf + 50, zf + 130), "filt")
    add("Auswurfbehaelter", "kammer", cq.Workplane("XY").box(230, 135, 76).translate((0, -277.5, zf + 30 + 38)).cut(
        cq.Workplane("XY").box(222, 127, 78).translate((0, -277.5, zf + 30 + 43))), "druck")
    add("Rutsche_Bandkante", "kammer", cq.Workplane("YZ").polyline([(-212, -118), (-222, -118), (-222, -152), (-254, -190), (-250, -194), (-212, -152)]).close().extrude(254).translate((-127, 0, 0)), "steel")
    # ------------------------------------------------------------------ Elektrik
    e = M.EBOX
    add("E-Box_Gehaeuse", "ebox", cq.Workplane("XY").box(e[1] - e[0], e[3] - e[2], e[5] - e[4]).translate(((e[0] + e[1]) / 2, (e[2] + e[3]) / 2, (e[4] + e[5]) / 2)).cut(
        cq.Workplane("XY").box(e[1] - e[0] - 2, e[3] - e[2] - 6, e[5] - e[4] - 6).translate(((e[0] + e[1]) / 2 + 2, (e[2] + e[3]) / 2, (e[4] + e[5]) / 2))), "steel")
    for nm, (y0, y1, z0, z1, th), col in (("Netzteil_48V_350W", (50, 165, 780, 995, 32), "steel"), ("Netzteil_24V_350W", (180, 295, 780, 995, 32), "steel"),
                                          ("Netzteil_5V", (310, 380, 880, 990, 30), "steel"), ("Octopus_Max_EZ_10_Treiber", (50, 240, 540, 720, 22), "el"),
                                          ("CPAP_Treiber_SSR", (260, 380, 600, 720, 30), "el"), ("Schuetz_K1_PNOZ_Sicherungen", (50, 380, 330, 480, 60), "motor")):
        add(nm, "ebox", box(e[0] + 4, e[0] + 4 + th, y0, y1, z0, z1), col)
    z0e = M.Z_CEIL + M.CEIL_T + 4
    add("Raspberry_Pi_5", "oben", box(110, 200, -200, -140, z0e, z0e + 25), "el")
    add("INDX_Link_Board", "oben", box(110, 200, -125, -55, z0e, z0e + 20), "el")
    add("CPAP_Geblaese_WS7040", "oben", comp([cyl((40, 150, z0e), (40, 150, z0e + 42), 38.0), box(40, 85, 150, 180, z0e + 6, z0e + 34)]), "motor")
    add("CPAP_Schlauch_oben", "oben", tube([(85, 165, z0e + 20), (M.X_UMB, 165, z0e + 20), (M.X_UMB, 30, z0e + 20), (M.X_UMB, 0, z0e + 20), (M.X_UMB, 0, M.Z_CEIL)], 9.0), "hose")
    # ------------------------------------------------------------------ Paneele, Tueren
    if full:
        zp0 = zf
        add("Seitenwand_links_aussen", "paneel", box(M.XL_OUT, M.XL_OUT + 4, -yi - 40, yi + 40, zp0, zs1), "pan", alpha=0.3)
        add("Kammerwand_links_unten", "paneel", box(M.XL_MAIN, M.XL_MAIN + 4, -yi - 40, yi + 40, zp0, zb0), "pan", alpha=0.3)
        add("Kammerwand_links_oben", "paneel", box(M.XL_MAIN, M.XL_MAIN + 4, -yi - 40, yi + 40, zs1, zt), "pan", alpha=0.3)
        add("Schacht_Front", "paneel", box(xc - 40, xl - 40, M.Y_F + 2, M.Y_F + 6, zb0, zs1), "pan", alpha=0.3)
        add("Schacht_Rueckwand", "paneel", box(xc - 40, xl - 40, M.Y_B - 4, M.Y_B, zp0, zs1), "pan", alpha=0.3)
        add("Schachtdeckel", "paneel", box(xc - 40, xl - 40, -yi - 40, yi + 40, zs1, zs1 + 3), "pan", alpha=0.3)
        for lv, z0 in enumerate(M.DRY_Z):
            add(f"Auszugfront_{lv + 1}", "paneel", box(xc, M.XL_MAIN, M.Y_F, M.Y_F + 6, z0 - 12, z0 + dz + 10), "pan", alpha=0.3)
        add("Seitenwand_rechts", "paneel", box(M.XR_OUT - 4, M.XR_OUT, -yi - 40, yi + 40, zp0, zt), "pan", alpha=0.3)
        add("Rueckwand", "paneel", box(xl - 40, xr + 40, M.Y_B - 4, M.Y_B, zp0, zt), "pan", alpha=0.3)
        add("Front_festes_Feld_unten", "paneel", box(xl - 40, xd - 20, M.Y_F + 2, M.Y_F + 6, zp0, M.RING_Z[0] + 20), "pan", alpha=0.3)
        add("Serviceklappe_Docks_PC", "paneel", box(xl - 40, xd - 20, M.Y_F + 2, M.Y_F + 6, M.RING_Z[0] + 20, zl - 20), "glas", alpha=0.25)
        add("Front_festes_Feld_oben", "paneel", box(xl - 40, xd - 20, M.Y_F + 2, M.Y_F + 6, zl + 20, zt), "pan", alpha=0.3)
        add("Tuer_unten_PC", "paneel", box(xd + 20, xr + 40, M.Y_F, M.Y_F + 6, zf + 10, zl - 20), "glas", alpha=0.25)
        add("Tuer_oben_PC", "paneel", box(xd + 20, xr + 40, M.Y_F, M.Y_F + 6, zl + 20, M.Z_CEIL + M.CEIL_T), "glas", alpha=0.25)
        add("Deckel", "paneel", box(xl - 40, xr + 40, -yi - 40, yi + 40, zt, zt + 3), "pan", alpha=0.3)
    info = dict(pose=pose if isinstance(pose, str) else "custom", tcp=tcp.tolist(), zc=hx["zc"].tolist(), theta=hx["theta"].tolist(), q=bd["q"].tolist(),
                pf=hx["pf"].tolist(), Rh=Rh.tolist(), Rb=Rb.tolist(), pb=pb.tolist(), tool=tool_on, tubes=info_t, Bw=hx["Bw"].tolist(), top=hx["top"].tolist(),
                S=bd["S"].tolist(), zh=bd["zh"].tolist())
    return parts, info


HEXA_AX = json.load(open(os.path.join(OUT, "hexa5.json")))


def to_step(parts, fn):
    asm = cq.Assembly(name="D5X-TC_v5")
    groups = {}
    for p in parts:
        g = groups.setdefault(p["grp"], cq.Assembly(name=p["grp"]))
        c = p["col"].lstrip("#")
        g.add(p["shape"], name=p["name"], color=cq.Color(int(c[0:2], 16) / 255, int(c[2:4], 16) / 255, int(c[4:6], 16) / 255, p.get("alpha", 1.0)))
    for n, g in groups.items():
        asm.add(g, name=n)
    asm.save(fn)
    return os.path.getsize(fn)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--pose", default="ref"); ap.add_argument("--step", action="store_true")
    a = ap.parse_args()
    import time; t = time.time()
    parts, info = build(a.pose)
    print(len(parts), "Teile,", round(time.time() - t, 1), "s; Wagen z", np.round(info["zc"], 1), "theta", np.round(info["theta"], 1), "q", np.round(info["q"], 1))
    if a.step:
        fn = os.path.join(OUT, f"D5X-TC_v5_{a.pose}.step")
        print("STEP", fn, to_step(parts, fn) // 1024, "kB", round(time.time() - t, 1), "s")


if __name__ == "__main__":
    main()
