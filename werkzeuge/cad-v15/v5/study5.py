"""Auslegung v5: symmetrisches Dreieck, Bett zentriert, Schlaeuche zur Dockseite, freie Boegen.
python3 -m v5.study5            Kinematik + Schlauchpruefung, schreibt out/hexa5.json und out/tubes5.json"""
import json, math, os, sys
import numpy as np
from . import machine5 as M
from .kin5 import Hexa, rot_tilt, min_cone, seg_dist
from .tube5 import solve

OUT = os.path.join(os.path.dirname(__file__), "out")
R_ARM, R_CUP, R_TUBE, R_BOW = 5.0, 11.0, 2.0, 4.0

def hexa():
    return Hexa(tow=M.TOW_ANG, center=(M.CX, 0.0), L=M.ARM_L, r_car=M.TOW_R - M.C_OFF, p_car=M.P_CAR, h=M.H_FRAME, B=M.EFF_J)

def spec(x, y):
    if abs(x) < 1 and abs(y) < 1: return 35.0
    if abs(x) <= 75 and abs(y) <= 60: return 30.0
    return 20.0

def bow_pts(tip, R=np.eye(3), n=8):
    """Mittellinie des Fuehrungsbogens (Welt) vom Werkzeugeinlauf bis zum Bogenende, dazu Endpunkt und Richtung."""
    a = math.radians(M.BOW_ANG); pts = []
    for i in range(n + 1):
        t = a * i / n
        pts.append((-M.BOW_R * (1 - math.cos(t)), 0.0, M.TOOL_H + M.BOW_R * math.sin(t)))
    d = np.array([-math.sin(a), 0.0, math.cos(a)])
    pts.append(tuple(np.array(pts[-1]) + d * M.BOW_STRAIGHT))
    P = np.asarray(tip, float) + (R @ np.array(pts).T).T
    return P, P[-1], R @ d

def holder(k): return np.array([M.X_HOLD, M.tool_y(k), M.Z_HOLD])

def parked_tube(k=0, L=None):
    L = L or M.TUBE_L
    P, ge, gt = bow_pts((M.X_ROW, M.tool_y(k), M.Z_TIP))
    hp = holder(k)
    X, info = solve(ge, gt, hp, (0, 0, -1), L, via=[(ge[0] - 40, ge[1], ge[2] + L * 0.42), (hp[0] + 10, hp[1], hp[2] + L * 0.42)], walls=dict(xmin=M.X_BAY + 3))
    return P, X, info

def active_tube(tip, R, k, L=None):
    L = L or M.TUBE_L
    P, ge, gt = bow_pts(tip, R)
    hp = holder(k)
    mid = (ge + hp) / 2; d = np.linalg.norm(ge - hp)
    rise = math.sqrt(max(L ** 2 - d ** 2, 100.0)) * 0.45
    via = [ge + gt * 60, mid + np.array([0, 0, rise]), hp + np.array([0, 0, min(150.0, L * 0.2)])]
    X, info = solve(ge, gt, hp, (0, 0, -1), L, via=via, walls=dict(xmin=M.X_BAY + 3, zmax=M.Z_CEIL - 10), lane=((hp[1], M.LANE_HW, M.X_LANE, M.Z_LANE1) if getattr(M, "GASSEN", True) else None))
    return P, X, info

def poly_seg_min(A, B):
    """kleinster Abstand zweier Polylinien (Mittellinien)."""
    m = 1e9
    for i in range(len(A) - 1):
        for j in range(len(B) - 1):
            m = min(m, seg_dist(A[i], A[i + 1], B[j], B[j + 1]))
    return m

def arms_vs_poly(k, poly, r_poly):
    """Luft zwischen den 6 Armen / Gelenkpfannen und einer Polylinie."""
    m = 1e9
    for j in range(6):
        a, b = k["Bw"][j], k["top"][j]
        for i in range(len(poly) - 1):
            d = seg_dist(a, b, poly[i], poly[i + 1])
            m = min(m, d - R_ARM - r_poly)
            dc = seg_dist(a, a + 1e-6, poly[i], poly[i + 1])
            m = min(m, dc - R_CUP - r_poly)
    return m

def segs_dist(P1, Q1, P2, Q2):
    """kleinste Abstaende aller Streckenpaare (N,3) x (M,3) -> (N,M); vektorisiert (Ericson)."""
    P1, Q1, P2, Q2 = P1[:, None, :], Q1[:, None, :], P2[None, :, :], Q2[None, :, :]
    d1, d2, r = Q1 - P1, Q2 - P2, P1 - P2
    a = (d1 * d1).sum(-1); e = (d2 * d2).sum(-1); f = (d2 * r).sum(-1); c = (d1 * r).sum(-1); b = (d1 * d2).sum(-1)
    a = np.maximum(a, 1e-9); e = np.maximum(e, 1e-9)
    den = np.maximum(a * e - b * b, 1e-9)
    s = np.clip((b * f - c * e) / den, 0, 1)
    t = (b * s + f) / e
    s = np.where(t < 0, np.clip(-c / a, 0, 1), np.where(t > 1, np.clip((b - c) / a, 0, 1), s))
    t = np.clip(t, 0, 1)
    return np.linalg.norm(P1 + d1 * s[..., None] - P2 - d2 * t[..., None], axis=-1)

_STAT = {}
def static_env(skip=None):
    """feste Teile der Dockseite als Kapseln: geparkte Werkzeuge, Boegen, Schlaeuche, Dockleiste, Kanten der Trennbleche."""
    key = skip
    if key in _STAT: return _STAT[key]
    Pb, X0, _ = parked_tube(0); y0 = M.tool_y(0)
    A, B, Rr = [], [], []
    for j in range(M.N_TOOLS):
        if j == skip: continue
        y = M.tool_y(j); s = np.array([0, y - y0, 0])
        A.append((M.X_ROW, y, M.Z_TIP + 8)); B.append((M.X_ROW, y, M.Z_TIP + M.TOOL_H)); Rr.append(16.0)
        for i in range(len(Pb) - 1): A.append(Pb[i] + s); B.append(Pb[i + 1] + s); Rr.append(R_BOW)
        for i in range(0, len(X0) - 2, 2): A.append(X0[i] + s); B.append(X0[i + 2] + s); Rr.append(R_TUBE)
    for j in range(M.N_TOOLS):       # Dockkoerper (auch leer vorhanden)
        y = M.tool_y(j); A.append((M.X_ROW - 20, y, M.Z_TIP + 60)); B.append((M.X_ROW - 85, y, M.Z_TIP + 60)); Rr.append(15.0)
    A.append((M.BAR_X, -M.Y_IN, M.BAR_Z + 20)); B.append((M.BAR_X, M.Y_IN, M.BAR_Z + 20)); Rr.append(22.0)
    for j in (range(M.N_TOOLS + 1) if getattr(M, "GASSEN", True) else ()):   # Blechkanten der Gassen (v9: keine Bleche)
        y = (j - M.N_TOOLS / 2) * M.PITCH
        A.append((M.X_LANE, y, M.Z_LANE_STEP)); B.append((M.X_LANE, y, M.Z_LANE1)); Rr.append(1.5)
        A.append((M.X_LANE_LOW, y, M.Z_LANE0)); B.append((M.X_LANE_LOW, y, M.Z_LANE_STEP)); Rr.append(1.5)
        A.append((M.X_LANE_LOW, y, M.Z_LANE_STEP)); B.append((M.X_LANE, y, M.Z_LANE_STEP)); Rr.append(1.5)
    _STAT[key] = (np.array(A, float), np.array(B, float), np.array(Rr))
    return _STAT[key]

_BOX = None
def moving_env(kk, tcp, R):
    """bewegte Teile als Kapseln: Arme, Pfannen, Plattenrand, INDX-Koerper, eigener Fuehrungsbogen."""
    global _BOX
    A, B, Rr = [], [], []
    for j in range(6):
        A.append(kk["Bw"][j]); B.append(kk["top"][j]); Rr.append(R_ARM)
        A.append(kk["Bw"][j]); B.append(kk["Bw"][j] + 1e-6); Rr.append(R_CUP)
    order = (0, 5, 4, 3, 2, 1)     # A1 C2 C1 B2 B1 A2 = Umlauf; Luecke A2-B1 (Spalt) bleibt offen
    for a, b in zip(order[:-1], order[1:]):
        A.append(kk["Bw"][a]); B.append(kk["Bw"][b]); Rr.append(14.0)
    if _BOX is None:
        x0, x1, y0, y1, z0, z1 = M.INDX_BOX
        _BOX = np.array([(x, y, z) for x in np.linspace(x0, x1, 5) for y in np.linspace(y0, y1, 4) for z in np.linspace(z0 + 6, z1, 7)
                         if x in (x0, x1) or y in (y0, y1)])
    pts = np.asarray(tcp, float) + (R @ _BOX.T).T
    for p in pts: A.append(p); B.append(p + 1e-6); Rr.append(3.0)
    P, ge, gt = bow_pts(tcp, R)
    for i in range(len(P) - 1): A.append(P[i]); B.append(P[i + 1]); Rr.append(R_BOW)
    return np.array(A, float), np.array(B, float), np.array(Rr)

def env_air(hx, tcp, R, skip=None):
    """kleinste Luft Kopf/Arme gegen die Dockseite; None wenn nicht erreichbar."""
    kk = hx.ik(tcp, R)
    if kk is None: return None, None
    A1, B1, R1 = moving_env(kk, tcp, R); A2, B2, R2 = static_env(skip)
    D = segs_dist(A1, B1, A2, B2) - R1[:, None] - R2[None, :]
    return float(D.min()), kk

def tilt_limit(hx, x, y, z, az, cones=None, air=8.0, step=2.5, tmax=35.0):
    """groesste Kopfneigung in Richtung az, bei der Kinematik, Gelenkkegel und Luft zur Dockseite passen."""
    ok = 0.0; t = step
    while t <= tmax + 1e-6:
        R = rot_tilt(az, t); a, kk = env_air(hx, (x, y, z), R)
        if a is None or a < air or kk["theta"].max() > M.THETA_MAX: break
        if cones is not None:
            axE, axC = cones
            ce = max(math.degrees(math.acos(np.clip((R.T @ kk["arm"][j]) @ axE[j], -1, 1))) for j in range(6))
            cc = max(math.degrees(math.acos(np.clip(kk["arm"][j] @ axC[j], -1, 1))) for j in range(6))
            if ce > M.CONE_EFF or cc > M.CONE_CAR: break
        ok = t; t += step
    return ok

def kin_study(verbose=True):
    hx = hexa(); zs = (0.0, 125.0, 250.0, 375.0, 500.0)
    poses = []
    for x in np.linspace(-M.PX / 2, M.PX / 2, 5):
        for y in np.linspace(-M.PY / 2, M.PY / 2, 5):
            for z in zs:
                poses.append(((x, y, z), np.eye(3), "eben"))
                for az in range(0, 360, 30):
                    poses.append(((x, y, z), rot_tilt(az, spec(x, y)), f"neig{az}"))
    for k in range(M.N_TOOLS):
        for dx in (0.0, 13.0, 26.0, M.SAFE_X):
            poses.append(((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0), np.eye(3), f"dock{k}"))
    armE, armC, zc, th = [[] for _ in range(6)], [[] for _ in range(6)], [], []
    for tcp, R, tag in poses:
        k = hx.ik(tcp, R)
        if k is None:
            print("  nicht erreichbar", tcp, tag); return None
        zc.append(k["zc"]); th.append(k["theta"].max())
        for j in range(6):
            armE[j].append(R.T @ k["arm"][j]); armC[j].append(k["arm"][j])
    zc = np.array(zc)
    cE = [min_cone(np.array(a)) for a in armE]; cC = [min_cone(np.array(a)) for a in armC]
    amps = np.array([hx.amp(tcp, R) for tcp, R, tag in poses if tag in ("eben", "neig0", "neig90", "neig180", "neig270") and tcp[2] in (zs[0], zs[-1])])
    res = dict(CX=M.CX, zc=(float(zc.min()), float(zc.max())), theta=float(max(th)), coneE=max(c[1] for c in cE), coneC=max(c[1] for c in cC),
               amp_med=float(np.median(amps[:, 0])), amp_max=float(amps[:, 0].max()), tilt_err=float(amps[:, 2].max()), B=[list(b) for b in M.EFF_J],
               axE=[c[0].tolist() for c in cE], axC=[c[0].tolist() for c in cC], coneE_each=[c[1] for c in cE], coneC_each=[c[1] for c in cC])
    if verbose:
        print(f"Kinematik: zc {res['zc'][0]:.0f}..{res['zc'][1]:.0f} (Hub {res['zc'][1]-res['zc'][0]:.0f})  theta {res['theta']:.1f}  Kegel E/W {res['coneE']:.1f}/{res['coneC']:.1f}"
              f"  Verst. med {res['amp_med']:.2f} max {res['amp_max']:.2f}  Neigefehler {res['tilt_err']:.2f}")
    return res, poses

def tube_study(poses, verbose=True, full=False):
    hx = hexa()
    # geparkte Schlaeuche (alle gleich, nur in y verschoben)
    Pb, X0, info0 = parked_tube(0)
    y0 = M.tool_y(0)
    def parked(j):
        s = np.array([0, M.tool_y(j) - y0, 0]); return Pb + s, X0 + s
    up = X0[X0[:, 2] > Pb[-1][2] + 15]
    res = dict(L=M.TUBE_L, park=dict(apex=float(X0[:, 2].max()), xin=float(up[:, 0].max()), xout=float(X0[:, 0].min()), rmin=info0["rmin"]))
    # 1) Andocken: Kopf faehrt in der Gasse k gerade ein/aus, Nachbarschlaeuche geparkt
    w = (1e9, None)
    for k in range(M.N_TOOLS):
        for dx in np.arange(0.0, M.SAFE_X + 1, 5.0):
            kk = hx.ik((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0))
            for j in range(M.N_TOOLS):
                if j == k: continue
                bp, tp = parked(j)
                d = min(arms_vs_poly(kk, bp, R_BOW), arms_vs_poly(kk, tp, R_TUBE))
                if d < w[0]: w = (d, (k, j, float(dx)))
    res["dock"] = w
    # 2) Drucken: Kopf, Arme, eigener Bogen gegen die ganze Dockseite; eben = muss frei sein, geneigt = Grenzkarte
    w, bad = (1e9, None), []
    for tcp, R, tag in poses:
        if tag.startswith("dock"): continue
        a, kk = env_air(hx, tcp, R)
        if tag == "eben" and a < w[0]: w = (a, (tag, tuple(float(v) for v in np.round(tcp, 0))))
        if tag != "eben" and a < 8.0: bad.append((tag, tuple(float(v) for v in np.round(tcp, 0)), round(a, 1)))
    res["print"] = w; res["print_bad"] = bad
    # 3) aktiver Schlauch: Arme, Radius, Nachbarschlaeuche
    wa, wr, wt, shapes = (1e9, None), (1e9, None), (1e9, None), {}
    xs = (-M.PX / 2, 0.0, M.PX / 2); ys = (-M.PY / 2, 0.0, M.PY / 2); zz = (0.0, 250.0, 500.0)
    tools = range(M.N_TOOLS) if full else (0, 3, 7)
    n = 0
    for x in xs:
        for y in ys:
            for z in zz:
                tl = [("eben", np.eye(3))] + [(f"neig{az}", rot_tilt(az, spec(x, y))) for az in (0, 90, 180, 270)]
                for tag, R in tl:
                    air, kk = env_air(hx, (x, y, z), R)
                    if air is None or air < 8.0: continue          # Pose liegt ausserhalb der Neigungsgrenze zur Dockseite
                    for k in tools:
                        P, X, info = active_tube((x, y, z), R, k); n += 1
                        d = arms_vs_poly(kk, X[2:], R_TUBE)
                        if d < wa[0]: wa = (d, (tag, (x, y, z), k))
                        if info["rmin"] < wr[0]: wr = (info["rmin"], (tag, (x, y, z), k))
                        for j in range(M.N_TOOLS):
                            if j == k: continue
                            dj = poly_seg_min(X[::2], parked(j)[1][::2]) - 2 * R_TUBE
                            if dj < wt[0]: wt = (dj, (tag, (x, y, z), k, j))
                        if tag == "eben" and k in (0, 3, 7) and (x, y) in ((0.0, 0.0), (M.PX / 2, -M.PY / 2), (-M.PX / 2, M.PY / 2)):
                            shapes[f"{x:.0f},{y:.0f},{z:.0f},{k}"] = X.tolist()
    res.update(act_arm=wa, act_rmin=wr, act_tube=wt, n=n)
    if verbose:
        p = res["park"]
        print(f"Schlauch L {M.TUBE_L:.0f}: geparkt Scheitel z {p['apex']:.0f}, innen x {p['xin']:.0f}, aussen x {p['xout']:.0f}, Rmin {p['rmin']:.0f}")
        print(f"  Andocken: Luft Arm/Pfanne - Nachbarschlauch min {res['dock'][0]:.1f}  {res['dock'][1]}")
        print(f"  Drucken eben: Luft Kopf/Arme - Dockseite min {res['print'][0]:.1f}  {res['print'][1]};  geneigte Soll-Posen mit < 8 mm: {len(bad)}")
        for b in bad[:40]: print("     ", b)
        print(f"  aktiv ({n} Formen): Luft zum Arm min {wa[0]:.1f} {wa[1]};  Rmin {wr[0]:.0f} {wr[1]};  zu geparkten Schlaeuchen {wt[0]:.1f} {wt[1]}")
    return res, dict(parked=X0.tolist(), bow=Pb.tolist(), active=shapes)

if __name__ == "__main__":
    kr = kin_study()
    if kr is None: sys.exit(1)
    res, poses = kr
    tr, shapes = tube_study(poses, full="--full" in sys.argv)
    if "--write" in sys.argv:
        res["tube"] = {k: (v if not isinstance(v, tuple) else [v[0], str(v[1])]) for k, v in tr.items()}
        json.dump(res, open(os.path.join(OUT, "hexa5.json"), "w"), indent=1)
        json.dump(shapes, open(os.path.join(OUT, "tubes5.json"), "w"))
        print("geschrieben")
