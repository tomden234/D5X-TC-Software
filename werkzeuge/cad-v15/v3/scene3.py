"""D5X-TC v3 - Szenenaufbau (einfache Koerper aus machine3 + Kinematik) fuer die Zeichnungen."""
import math
import numpy as np
from . import machine3 as M
from .kin3 import Hexa, Bed3PRS, rot_tilt

HX = Hexa(L=M.ARM_L, r_car=M.TOW_R - M.C_OFF, p_car=M.P_CAR, r_eff=M.R_EFF, p_eff=M.P_EFF, h=M.H_FRAME)
BED = Bed3PRS(M.BED_RS, M.BED_ZS, M.BED_RR, M.BED_LS)
TCOL = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#17becf"]
C = dict(prof="#D5D8DC", rail="#9AA0A6", cnc="#7FA6DB", cncr="#E08A7B", motor="#4A4A4F", bed="#55585E", pei="#E2C36B",
         druck="#F3B36A", steel="#C9CBCF", indx="#6A6C72", dry="#EEEDE8", el="#8FC79A", iso="#F4E8BF", pan="#F4F7F9")


def bx(x0, x1, y0, y1, z0, z1):
    return np.array([[x, y, z] for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)], float)


def tf(P, R=None, t=(0, 0, 0)):
    P = np.asarray(P, float)
    return (P @ R.T if R is not None else P) + np.asarray(t, float)


def tw_axes(i):
    a = math.radians(M.TOW_ANG[i])
    return np.array([math.cos(a), math.sin(a), 0.0]), np.array([-math.sin(a), math.cos(a), 0.0])


def tw(i, P):
    """Turm-Lokal (tau, d, z) -> Welt."""
    u, t = tw_axes(i)
    P = np.atleast_2d(np.asarray(P, float))
    return np.outer(M.TOW_R - P[:, 1], u) + np.outer(P[:, 0], t) + np.outer(P[:, 2], [0, 0, 1.0])


def eff_outline(n=10, margin=17.0):
    """Aussenkontur des Dreiecks (Huelle der Gelenkfuesse + Rand) im Effektor-System (xy)."""
    from scipy.spatial import ConvexHull
    pts = []
    for b in HX.B:
        for a in np.linspace(0, 2 * math.pi, n, endpoint=False):
            pts.append((b[0] + margin * math.cos(a), b[1] + margin * math.sin(a)))
    pts = np.array(pts)
    return pts[ConvexHull(pts).vertices]


def head_mass():
    o = eff_outline(24)
    A = 0.5 * abs(np.dot(o[:, 0], np.roll(o[:, 1], -1)) - np.dot(o[:, 1], np.roll(o[:, 0], -1)))
    A_net = A - 52 * 84 - 20 * 60          # Mittenoeffnung, Schlitz vorn (20, mit Bruecke)
    vol = A_net * 10.0 - 0.45 * A_net * 6.0  # Taschen 6 tief auf 45 % der Flaeche (Restboden 4, Rippen)
    m_tri = vol * 2.81e-6
    tot = M.M_INDX + m_tri + M.M_HANGER + M.M_BALLS + M.M_MISC
    return dict(A=A, m_tri=m_tri, total=tot, size=(o[:, 0].max() - o[:, 0].min(), o[:, 1].max() - o[:, 1].min()))


def tube_path(k):
    """Mittellinie Filamentschlauch Werkzeug k (geparkt): Liste von Abschnitten (name, punkte)."""
    x = M.tool_x(k); side = -1 if k < 4 else 1
    j = k if k < 4 else 7 - k                      # 0 = aussen ... 3 = innen
    ly = M.LANE_Y[j]; R = M.TUBE_R; zt = M.Z_TUBE
    arc1 = [(x, M.Y_TOOL - R + R * math.cos(a), M.Z_TIP + M.TOOL_H + R * math.sin(a)) for a in np.linspace(0, math.pi / 2, 12)]
    st1 = [(x, M.Y_EXIT, zt), (x, ly + R, zt)]
    cx = x + side * R
    arc2 = [(cx - side * R * math.cos(a), ly + R - R * math.sin(a), zt) for a in np.linspace(0, math.pi / 2, 12)]
    xw = side * M.X_OUT
    st2 = [(cx, ly, zt), (xw, ly, zt)]
    xb = side * (M.X_OUT + 14.0 + 12.0 + j * 25.0)
    # Speicher (Kasten auf der Konsole): von der Wand in die Bahn, ueber Rolle unten zum Einlauf oben
    buf = [(xw, ly, zt), (xb, ly, zt), (xb, ly, 60.0), (xb, ly + 76.0, 60.0), (xb, ly + 76.0, M.BUFFER_BOX[2] + 20.0)]
    xd = side * (M.X_OUT + M.CONSOLE_W / 2 + (j - 1.5) * 40.0)
    dry = [(xb, ly + 76.0, M.BUFFER_BOX[2] + 20.0), (xb, ly + 76.0, M.BUFFER_BOX[2] + 60.0), (xd, -100.0, 400.0), (xd, -100.0, 312.0)]
    return dict(k=k, x=x, side=side, j=j, ly=ly, arc1=arc1, st1=st1, arc2=arc2, st2=st2, buf=buf, dry=dry)


def plen(P):
    P = np.asarray(P, float)
    return float(np.linalg.norm(np.diff(P, axis=0), axis=1).sum())


def tube_active_max(k):
    """groesste freie Laenge Austritt -> Werkzeugeinlauf ueber den Druckraum (inkl. 30 Grad Neigung in der Mitte)."""
    ex = np.array([M.tool_x(k), M.Y_EXIT, M.Z_TUBE])
    best = 0.0
    cands = [((x, y, z), np.eye(3)) for x in (-M.PX / 2, 0, M.PX / 2) for y in (-M.PY / 2, 0, M.PY / 2) for z in (0.0, 100.0)]
    cands += [((0, 0, 50), rot_tilt(az, 30)) for az in (0, 90, 180, 270)]
    for tcp, R in cands:
        tip = np.asarray(tcp, float)
        top = tip + R @ np.array([0, 0, M.TOOL_H])
        knee = tip + R @ np.array([0, -M.TUBE_R, M.TOOL_H + M.TUBE_R])
        L = np.linalg.norm(knee - ex) + math.pi / 2 * M.TUBE_R
        best = max(best, L)
    return best


def build(tcp=(0, 0, 20), head=(0, 0), bed_z=0.0, bed_tilt=(0, 0), tool=3, enclosure=True):
    it = []
    def S(name, grp, pts, fc="white", **kw): it.append(dict(name=name, grp=grp, pts=np.asarray(pts, float), fc=fc, kind="solid", **kw))
    def L(name, grp, pts, color="k", lw=0.6, **kw): it.append(dict(name=name, grp=grp, pts=np.asarray(pts, float), kind="line", color=color, lw=lw, **kw))
    Rh = rot_tilt(*head)
    hx = HX.ik(tcp, Rh)
    bd = BED.solve(bed_tilt[0], bed_tilt[1], bed_z)
    xp, yf, yb = M.X_IN + 20, M.Y_FRONT_IN - 20, M.Y_BACK_IN + 20
    # ---- Rahmen
    for x in (-xp, xp):
        for y in (yf, yb):
            S(f"Pfosten_{int(x)}_{int(y)}", "rahmen", bx(x - 20, x + 20, y - 20, y + 20, M.Z_FLOOR, M.Z_TOP), C["prof"])
    for y in (yf, yb, 0.0):
        S(f"Grundrahmen_X_{int(y)}", "rahmen", bx(-xp - 20, xp + 20, y - 20, y + 20, M.Z_BASE_BOT, M.Z_FLOOR), C["prof"])
    for x in (-xp, xp):
        S(f"Grundrahmen_Y_{int(x)}", "rahmen", bx(x - 20, x + 20, yf + 20, yb - 20, M.Z_BASE_BOT, M.Z_FLOOR), C["prof"])
        S(f"Kopfring_Y_{int(x)}", "rahmen", bx(x - 20, x + 20, yf + 20, yb - 20, M.Z_TOP - 40, M.Z_TOP), C["prof"])
        for z in M.RING_Z:
            S(f"Guertel_Y_{int(x)}_{int(z)}", "ring", bx(x - 20, x + 20, yf + 20, yb - 20, z - 20, z + 20), "#BFD7EA")
    for y in (yf, yb):
        S(f"Kopfring_X_{int(y)}", "rahmen", bx(-xp + 20, xp - 20, y - 20, y + 20, M.Z_TOP - 40, M.Z_TOP), C["prof"])
    for z in M.RING_Z:
        S(f"Guertel_hinten_{int(z)}", "ring", bx(-xp + 20, xp - 20, yb - 20, yb + 20, z - 20, z + 20), "#BFD7EA")
    S("Querriegel_vorn", "ring", bx(-M.X_IN, M.X_IN, yf - 20, yf + 20, M.Z_LINTEL - 20, M.Z_LINTEL + 20), "#BFD7EA")
    S("Grundplatte", "rahmen", bx(-xp - 20, xp + 20, yf - 20, yb + 20, M.Z_FLOOR, M.Z_FLOOR + 10), C["steel"])
    for (x, y) in ((-xp, yf), (xp, yf), (-xp, yb), (xp, yb), (-(M.X_CON - 40), yf), (M.X_CON - 40, yf), (-(M.X_CON - 40), yb), (M.X_CON - 40, yb)):
        S(f"Rolle_{int(x)}_{int(y)}", "rollen", bx(x - 14, x + 14, y - 25, y + 25, M.Z_CASTER, M.Z_BASE_BOT), C["motor"])
    # ---- Tuerme
    z_r0, z_r1 = -80 + M.Q_MIN - 20 - 38, M.ZC_MAX + 35
    for i in range(3):
        n = "ABC"[i]
        S(f"Turm_{n}", "turm", tw(i, bx(-40, 40, -20, 20, M.Z_FLOOR + 10, M.Z_TOP)), C["prof"])
        for s in (-1, 1):
            S(f"Schiene_{n}{'LR'[s > 0]}", "turm", tw(i, bx(s * M.RAIL_T - 7.5, s * M.RAIL_T + 7.5, 20, 30, z_r0, z_r1)), C["rail"])
            S(f"Antrieb_{n}{'LR'[s > 0]}", "antrieb", tw(i, bx(s * 58 - 18, s * 58 + 21, -8, 52, M.Z_DRIVE - 22, M.Z_DRIVE + 22)), C["cnc"])
            S(f"Motor_{n}{'LR'[s > 0]}", "antrieb", tw(i, bx(s * 58 - 21, s * 58 + 21, 52, 128, M.Z_DRIVE - 21, M.Z_DRIVE + 21)), C["motor"])
            S(f"Spannrolle_{n}{'LR'[s > 0]}", "antrieb", tw(i, bx(s * 58 - 18, s * 58 + 14, -6, 18, M.Z_IDLER - 50, M.Z_IDLER + 16)), C["cnc"])
            L(f"Riemen_{n}{'LR'[s > 0]}", "antrieb", tw(i, [(s * 52, 6, M.Z_IDLER), (s * 52, 6, M.Z_DRIVE)]), "0.2", 0.35)
        for z in M.RING_Z:   # Turmanker: Rueckseite Turm -> Guertelring
            u, t = tw_axes(i)
            b0, b1 = tw(i, [(-40, -20, z)])[0], tw(i, [(40, -20, z)])[0]
            if i == 2:
                w0, w1 = np.array([b0[0], yb - 20, z]), np.array([b1[0], yb - 20, z])
            else:
                sx = math.copysign(M.X_IN, b0[0])
                w0, w1 = np.array([sx, b0[1], z]), np.array([sx, b1[1], z])
            pts = [p + np.array([0, 0, dz]) for p in (b0, b1, w0, w1) for dz in (-20, 20)]
            S(f"Turmanker_{n}_{int(z)}", "anker", pts, "#E0564A")
    # ---- Hexapod
    for j in range(6):
        i, s = j // 2, (-1 if j % 2 == 0 else 1)
        zc = hx["zc"][j]
        S(f"Wagen_{HX.names[j]}", "hexa", tw(i, bx(min(s * 6, s * 58), max(s * 6, s * 58), 22, 46, zc - 35, zc + 35)), C["cnc"])
        L(f"Arm_{HX.names[j]}", "hexa", [hx["top"][j], hx["Bw"][j]], "0.1", 1.3)
    o = eff_outline()
    tri = np.array([[x, y, z] for (x, y) in o for z in (-20.0, -10.0)])
    S("Dreieck", "kopf", tf(tri, Rh, hx["pf"]), C["cncr"])
    for j in range(6):
        S(f"Kugel_{j}", "kopf", tf(bx(-6, 6, -6, 6, -10, 6) + HX.B[j], Rh, hx["pf"]), C["steel"])
    tcp_ = np.asarray(tcp, float)
    b = M.INDX_BOX
    S("INDX", "kopf", tf(bx(*b), Rh, tcp_), C["indx"])
    S("Haenger", "kopf", tf(bx(-24, 24, 66, 74, 14, M.H_FRAME - 10), Rh, tcp_), C["cnc"])
    S("Haenger_Fuss", "kopf", tf(bx(-24, 24, 62, 74, 14, 52), Rh, tcp_), C["cnc"])
    # ---- Bett
    Rb, pb = bd["R"], bd["p"]
    ex, ey, eh = M.BED_ENV
    S("Bettmodul_Huelle", "bett", tf(bx(-ex / 2, ex / 2, -ey / 2, ey / 2, -eh, -1.5), Rb, pb), C["bed"])
    S("Band", "bett", tf(bx(-M.PX / 2, M.PX / 2, -M.PY / 2, M.PY / 2, -1.5, 0), Rb, pb), C["pei"])
    S("Bettstern", "bett", tf(bx(-150, 150, -170, 170, -eh - 12, -eh), Rb, pb), C["cnc"])
    for i in range(3):
        u, t = tw_axes(i)
        arm = np.array([p for r in (140.0, M.BED_RS - 10) for tt in (-16, 16) for z in (-eh - 12, -eh)
                        for p in [r * u + tt * t + np.array([0, 0, z])]])
        neck = np.array([p for (r, z) in ((M.BED_RS - 40, -eh - 6), (M.BED_RS + 12, M.BED_ZS - 2), (M.BED_RS + 12, M.BED_ZS + 16), (M.BED_RS - 40, -eh))
                         for tt in (-15, 15) for p in [r * u + tt * t + np.array([0, 0, z])]])
        S(f"Ausleger_{'ABC'[i]}", "bett", tf(arm, Rb, pb), C["cnc"]); S(f"Hals_{'ABC'[i]}", "bett", tf(neck, Rb, pb), C["cnc"])
        zh = bd["zh"][i]
        ph = (M.TOW_R - 80) * u + np.array([0, 0, zh])
        L(f"Strebe_{'ABC'[i]}", "bett", [ph, bd["S"][i]], "#2F5D8A", 1.6)
        S(f"Bettschlitten_{'ABC'[i]}", "bett", tw(i, bx(-50, 50, 36, 48, zh - 20, zh + 75)), C["cnc"])
        S(f"Gabel_{'ABC'[i]}", "bett", tw(i, bx(-19, 19, 48, 92, zh - 14, zh + 14)), C["cnc"])
        ss = (-1, 1, -1)[i]
        S(f"Spindel_{'ABC'[i]}", "bett", tw(i, bx(ss * 64 - 6, ss * 64 + 6, 4, 16, M.Z_FLOOR - 2, 104)), C["steel"])
        S(f"Motor_Bett_{'ABC'[i]}", "bett", tw(i, bx(ss * 64 - 21, ss * 64 + 21, -11, 31, M.Z_FLOOR - 78, M.Z_FLOOR - 4)), C["motor"])
    # ---- Docks
    S("Dockleiste", "dock", bx(-N12 / 2, N12 / 2, M.BAR_Y - 7.5, M.BAR_Y + 7.5, M.BAR_Z - 7.5, M.BAR_Z + 7.5), C["prof"])
    for x in (-164.0, 164.0):
        S(f"Dockhalter_{int(x)}", "dock", bx(x - 5, x + 5, M.BAR_Y - 7.5, yf + 20, M.BAR_Z + 7.5, M.Z_LINTEL - 20), C["cnc"])
    for k in range(M.N_TOOLS):
        x = M.tool_x(k)
        S(f"Dock_T{k}", "dock", bx(x - 14.25, x + 14.25, M.Y_TOOL - 50.7, M.Y_TOOL - 16.1, M.Z_TIP + 11.6, M.Z_TIP + 80.9), C["druck"])
        if k != tool:
            S(f"Werkzeug_T{k}", "dock", bx(x - 10, x + 10, M.Y_TOOL - 12.5, M.Y_TOOL + 12.5, M.Z_TIP, M.Z_TIP + M.TOOL_H), C["steel"])
            L(f"Schlauch_T{k}", "tube", tube_path(k)["arc1"], TCOL[k], 1.0)
    S("Schlauchweiche", "weiche", bx(-M.X_IN, M.X_IN, yf - 20, M.Y_EXIT - 2, M.Z_TUBE - 6, M.Z_TUBE + 8), "#FBE3BF")
    # aktiver Schlauch
    top = tcp_ + Rh @ np.array([0, 0, M.TOOL_H]); knee = tcp_ + Rh @ np.array([0, -M.TUBE_R, M.TOOL_H + M.TUBE_R])
    arc = [tcp_ + Rh @ np.array([0, -M.TUBE_R + M.TUBE_R * math.cos(a), M.TOOL_H + M.TUBE_R * math.sin(a)]) for a in np.linspace(0, math.pi / 2, 10)]
    L(f"Schlauch_aktiv_T{tool}", "tube", arc + [np.array([M.tool_x(tool), M.Y_EXIT, M.Z_TUBE])], TCOL[tool], 1.0)
    # ---- Konsolen, Schraenke, Trockner
    for side in (-1, 1):
        nm = "L" if side < 0 else "R"
        x0, x1 = sorted((side * M.X_OUT, side * M.X_CON))
        S(f"Schrank_{nm}", "schrank", bx(x0, x1, M.Y_F, M.Y_B, M.Z_BASE_BOT, -12), C["pan"])
        S(f"Konsole_{nm}", "schrank", bx(x0, x1, M.Y_F, M.Y_B, -12, 0), "#DDE6F2")
        xc = side * (M.X_OUT + M.CONSOLE_W / 2)
        S(f"Trockner_{nm}", "trockner", bx(xc - 109, xc + 109, -129, 329, 0, 312), C["dry"])
        b0, b1 = sorted((side * (M.X_OUT + 14), side * (M.X_OUT + 14 + M.BUFFER_BOX[0])))
        S(f"Speicher_{nm}", "trockner", bx(b0, b1, -350, -240, 0, M.BUFFER_BOX[2]), C["druck"])
    # ---- Gehaeuse
    if enclosure:
        S("Kammerdecke", "geh", bx(-M.X_IN, M.X_IN, M.Y_FRONT_IN, M.Y_BACK_IN, M.Z_CEIL, M.Z_CEIL + M.CEIL_T), C["iso"])
        S("Kammerboden", "geh", bx(-M.X_IN, M.X_IN, M.Y_FRONT_IN, M.Y_BACK_IN, M.Z_FLOOR + 10, M.Z_FLOOR + 30), C["iso"])
        S("Auswurfbehaelter", "geh", bx(-150, 150, -300, -196, M.Z_FLOOR + 30, M.Z_FLOOR + 150), C["druck"])
    info = dict(zc=hx["zc"], theta=hx["theta"], q=bd["q"], pf=hx["pf"], Rh=Rh, Rb=Rb, pb=pb, tcp=tcp_, hx=hx, bd=bd)
    return it, info


N12 = M.N_SLOTS * M.PITCH + 30.0

if __name__ == "__main__":
    it, info = build()
    print(len(it), "Koerper; zc", info["zc"].round(1), "q", info["q"].round(1))
    print(head_mass())
    for k in (0, 3):
        p = tube_path(k)
        print(k, {n: round(plen(p[n]), 0) for n in ("arc1", "st1", "arc2", "st2", "buf", "dry")}, "aktiv max", round(tube_active_max(k)))
