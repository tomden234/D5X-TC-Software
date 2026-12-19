"""D5X-TC v13o - Zusatz NUR ALS SKIZZE: Kopf kippen (rund 20 Grad) im unveraenderten Gehaeuse.
Je Turm 2 Schienen HGR15 auf einem Flach 100 x 8, 2 Wagen (je 1 Arm), 2 Riemen (einer zwischen den Schienen, einer neben dem Turm auf der Seite zur Front), 2 Motoren NEMA 23, 2 Spanner.
Gelenke wie im Modell v13o: Kugelbolzen + Pfanne + Zugfeder je Armpaar (die Feder gleicht den Hoehenversatz der beiden Wagen aus).  Keine Kollisionspruefung - Skizze."""
import os, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import frame12 as F, norm12 as N, head12 as H, klein13k as Q, delta13m as M0, delta13o as M
from .norm12 import loc, frame, box, cyl, fuse
RZ = H.RZ; EZ = M0.EZ; RX = 32.0; XB2 = 62.0; YB2 = 8.0
RY90 = np.array([[0.0, -1.0, 0.0], [1.0, 0.0, 0.0], [0.0, 0.0, 1.0]])
def Rt(az, t):
    a = np.array([math.cos(math.radians(az)), math.sin(math.radians(az)), 0.0]); th = math.radians(t); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K
def sb(n): return 1.0 if n in "AC" else -1.0          # Seite des zweiten Riemens (lokal x): A zur Front, B gespiegelt
def turm_fest(n, zlo, zhi):
    """feste Teile eines Turms der Kippvariante, Turm lokal -> Welt: [(name, shape, farbe)]."""
    R, t = M.tframe(n); s = sb(n); Zd = zhi + 99.5; Zi = zlo - 73.0; L = []; mv = lambda sh: sh.moved(loc(R, t))
    L.append(("Schienentraeger Flach 100 x 8", mv(box(-50, 50, 12, 20, zlo - 60, zhi + 60)), "cncr"))
    for sx in (-1, 1): L.append((f"Schiene HGR15 {'LR'[sx > 0]}", mv(box(sx * RX - 7.5, sx * RX + 7.5, 20, 35, zlo - 50, zhi + 50)), "rail"))
    # Riemen 1 zwischen den Schienen (Achsen radial), Motor 1 radial im Kopfraum
    L.append(("Riemen 1 (zwischen den Schienen)", mv(N.belt_loop(Zd - Zi, 10.5, 10.0, 0.8).moved(loc(t=(0, 28, Zi)))), "belt"))
    L.append(("Scheibe 1", M0.pulley8().moved(loc(*frame(M.tw(n, (0, 28, Zd)), R[:, 1], R[:, 0]))), "steel")); L.append(("Umlenkrolle 1", N.idler_at3().moved(loc(*frame(M.tw(n, (0, 28, Zi)), R[:, 1], R[:, 0]))), "steel"))
    L.append(("Motor 1", M0.nema23().moved(loc(*frame(M.tw(n, (0, 96, Zd)), -R[:, 1], EZ))), "motor"))
    L.append(("Laterne 1", mv(fuse(box(-34, 34, 12, 20, Zd - 40, Zd + 30), box(-30, -24, 20, 96, Zd - 30, Zd + 30), box(24, 30, 20, 96, Zd - 30, Zd + 30), box(-30, 30, 90, 96, Zd - 30, Zd + 30).cut(cyl((0, 89, Zd), (0, 97, Zd), 19.5)))), "druck"))
    L.append(("Spanner 1", mv(fuse(box(-18, 18, 12, 17, Zi - 62, Zi + 20), box(-18, 18, 12, 40, Zi - 62, Zi - 52), box(-13, 13, 36.5, 40, Zi - 30, Zi + 14))), "druck"))
    # Riemen 2 neben dem Turm (Achsen tangential), Motor 2 tangential neben dem Turmkopf, Welle zweischnittig (Lager am Turm + Motorflansch)
    L.append(("Riemen 2 (neben dem Turm)", mv(N.belt_loop(Zd - Zi, 10.5, 10.0, 0.8).moved(loc(RY90, (s * XB2, YB2, Zi)))), "belt"))
    L.append(("Scheibe 2", M0.pulley8().moved(loc(*frame(M.tw(n, (s * XB2, YB2, Zd)), s * R[:, 0], EZ))), "steel")); L.append(("Umlenkrolle 2", N.idler_at3().moved(loc(*frame(M.tw(n, (s * XB2, YB2, Zi)), s * R[:, 0], EZ))), "steel"))
    L.append(("Motor 2", M0.nema23().moved(loc(*frame(M.tw(n, (s * 78.0, YB2, Zd)), -s * R[:, 0], EZ))), "motor"))
    x0, x1 = sorted((s * 40.0, s * 52.0)); x2, x3 = sorted((s * 72.0, s * 78.0))
    L.append(("Lagerbock 2", mv(fuse(box(x0, x1, YB2 - 22, YB2 + 22, Zd - 22, Zd + 22), box(x2, x3, YB2 - 30, YB2 + 30, Zd - 30, Zd + 30).cut(cyl((x2 - 1, YB2, Zd), (x3 + 1, YB2, Zd), 19.5)), box(min(x0, x2), max(x1, x3), YB2 - 30, YB2 + 30, Zd + 24, Zd + 30))), "druck"))
    L.append(("Spanner 2", mv(fuse(box(x0, x1 + (0 if s > 0 else -0), YB2 - 16, YB2 + 16, Zi - 62, Zi + 20), box(min(s * 52, s * 72), max(s * 52, s * 72), YB2 - 16, YB2 + 16, Zi - 62, Zi - 52))), "druck"))
    return L
def wagen_halb(n, sx, zc):
    """ein Wagen (traegt 1 Arm) am Turm n auf der Schiene sx bei der Hoehe zc: [(name, shape, farbe)]."""
    R, t = M.tframe(n); s = sb(n); mv = lambda sh: sh.moved(loc(R, t + EZ * zc)); a, b = sorted((sx * 2.0, sx * 49.0)); o0, o1 = sorted((sx * 26.0, sx * 50.0))
    pl = fuse(box(a, b, 48, 56, -35, 35), box(o0, o1, 56, 118, 6, 18), box(o0, o1, 102, 118, -6, 6))
    if sx < 0: pl = fuse(pl, box(-17, -4.5, 21, 48, -15, 15))                                   # Klemme am Riemen 1
    if sx * s > 0: c0, c1 = sorted((s * 51.0, s * 68.0)); pl = fuse(pl, box(c0, c1, 14, 56, -15, 15))           # Klemme am Riemen 2 (der Wagen auf der Seite des zweiten Riemens)
    elif sx > 0: pl = fuse(pl, box(4.5, 17, 21, 48, -15, 15))
    k0, k1 = sorted((sx * 26.0, sx * 37.0)); ku = fuse(cyl((k0, 110, 0), (k1, 110, 0), 4.0), cq.Workplane("XY").sphere(5.0).translate((sx * 40.0, 110, 0)).val())
    return [("Wagen", mv(pl), "druck"), ("Fuehrungswagen HGH15CA", mv(box(sx * RX - 17, sx * RX + 17, 24.3, 48, -30.7, 30.7)), "rail"), ("Kugelbolzen", mv(ku), "steel")]
def lage(tcp5, az, tilt, L=None):
    """Kipplage: Kopfteile gedreht um die Duesenspitze, 6 Arme, 6 Wagen.  -> (teile, q)"""
    HX = M.HX if L is None else M0.Hexa(tow=Q.M.TOW_ANG, center=(M.TC, 0.0), L=L, r_car=M.RT - M.C_OFF, p_car=M.P_ARM, h=M.H_J, B=M.kopf())
    R = Rt(az, tilt); q = HX.ik(tuple(tcp5), R); Rw = RZ @ R @ RZ.T; tK = RZ @ np.asarray(tcp5, float); P = []
    for nm, sh in M.kopfteile(): P.append((nm, sh.moved(loc(Rw, tK)), "#3B3F45" if nm.startswith("Gelenkpl") else "steel" if nm.startswith("Kugel") else "indx" if "INDX" in nm else "tool" if "Werkzeug" in nm else "druck"))
    Bw = (RZ @ q["Bw"].T).T; top = (RZ @ q["top"].T).T
    for j in range(6):
        P.append((f"Arm {j + 1}", cyl(Bw[j], top[j], 5.0), "cfk")); n = "ABC"[j // 2]; P += wagen_halb(n, -1 if j % 2 == 0 else 1, float(q["zc"][j]))
    return P, q
def teile(tcp5=(100.0, 0.0, 150.0), az=90.0, tilt=20.0):
    """Skizzenmodell: Gehaeuse und Bett aus v13o (unveraendert), Tuerme der Kippvariante, Kopf in einer Kipplage."""
    P = [dict(name=p["name"], shape=p["shape"], col=p["col"], alpha=p.get("alpha", 1.0), grp=p["grp"]) for p in M.fest() if p["grp"] not in ("Antrieb", "Huelle", "Anbauten") and not p["name"].startswith("Schiene_") and p.get("slot") != 3]
    mv, q = lage(tcp5, az, tilt); zlo, zhi = M.ZC_LO - 40.0, M.ZC_HI
    for n in "ABC": mv = mv + turm_fest(n, zlo, zhi)
    for nm, sh, col in mv: P.append(dict(name=nm, shape=sh, col=F.COL.get(col, col), alpha=1.0, grp="Kipp"))
    return P, q
