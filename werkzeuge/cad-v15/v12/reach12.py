"""D5X-TC v12-Vorstudie Rundbett: erreichbarer Bereich der Duese (Kopf senkrecht) mit den Massen der v11-Maschine, groesster Kreis.
D5X_VAR=v11 python3 -m v12.reach12 [H]      v5-Rechenrahmen: +x5 = weg von den Docks (= Welt +y, zu Turm C), y5 = -Welt x.
Pruefung je Duesenlage und Hoehe: Kinematik (Armwinkel), Wagenhub, Luft zur Dockseite, Luft zu Tuermen / Riemen / Spannbock, Fehlerverstaerkung.
Danach fuer Kreise (Mitte auf der Symmetrieachse): Gelenkkegel ueber alle Lagen des Kreises + Andocklagen + Soll-Neigungen."""
import sys, os, json, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from v7 import machine7 as P
M = P.patch_v5()
H = float(sys.argv[1]) if len(sys.argv) > 1 else 185.0; M.H_FRAME = H
from v5 import study5 as S
from v7 import tube10        # ersetzt in study5 das Schlauch- und Dockmodell durch den v10-Stand
from v5.kin5 import rot_tilt, min_cone
HERE = os.path.dirname(os.path.abspath(__file__))
hx = S.hexa()
AIR = 8.0; AMP_MAX = 8.0; STEP = 10.0
ZS = tuple(float(z) for z in range(0, 501, 50))
XS = np.arange(-340.0, 240.1, STEP); YS = np.arange(0.0, 340.1, STEP)

def tower_env():
    """Tuerme als Kapseln (v5-Rahmen): Schienen (Oberkante R 365), Riemen, Spannbock."""
    A, B, Rr = [], [], []
    for phi in M.TOW_ANG:
        u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0]); t = np.array([-u[1], u[0], 0.0])
        for s in (-1, 1):
            p = 374.0 * u + s * 25.0 * t; A.append(p + [0, 0, -212]); B.append(p + [0, 0, 1338]); Rr.append(9.0)          # Schiene MGN15
            p = 400.0 * u + s * 66.0 * t; A.append(p + [0, 0, 330]); B.append(p + [0, 0, 1400]); Rr.append(9.0)           # Riemen
            p = 398.0 * u + s * 60.0 * t; A.append(p + [0, 0, 325]); B.append(p + [0, 0, 420]); Rr.append(22.0)           # Spannbock / Umlenkrolle
        p = 392.0 * u; A.append(p + [0, 0, -212]); B.append(p + [0, 0, 1338]); Rr.append(20.0)                            # Turmprofil / Schienentraeger
    return np.array(A, float), np.array(B, float), np.array(Rr)
TA, TB, TR = tower_env()
WPL = [(np.array([P.U(a)[1], -P.U(a)[0], 0.0]), d) for a, d in P.FACES]      # Kammerwaende innen (v5-Rahmen): schraege Seiten, Rueckwand, Front

def pose(tcp, R=np.eye(3), dock=None):
    """dict mit Luft Dockseite, Luft Tuerme, zc, theta - oder None."""
    a, kk = S.env_air(hx, tcp, R, skip=dock)
    if a is None: return None
    A1, B1, R1 = S.moving_env(kk, tcp, R)
    n_arm = 12                                         # Arme + Pfannen: die Arme selbst enden am Wagen (am Turm) -> nur die untere Haelfte gegen den Turm pruefen
    A1 = A1.copy(); B1 = B1.copy()
    for j in range(6): B1[2 * j] = A1[2 * j] + 0.5 * (B1[2 * j] - A1[2 * j])
    D = S.segs_dist(A1, B1, TA, TB) - R1[:, None] - TR[None, :]
    pts = np.r_[A1[n_arm:], B1[n_arm:]]; rr = np.r_[R1[n_arm:], R1[n_arm:]]
    wall = min(float((d - pts @ n - rr).min()) for n, d in WPL)
    return dict(dock=a, tow=float(D.min()), wall=wall, zc=(float(kk["zc"].min()), float(kk["zc"].max())), theta=float(kk["theta"].max()), kk=kk)

def scan():
    """Karte: fuer jede (x, y >= 0) und z der begrenzende Grund.  0 = frei."""
    G = np.zeros((len(ZS), len(XS), len(YS)), int); V = {}
    for iz, z in enumerate(ZS):
        for ix, x in enumerate(XS):
            for iy, y in enumerate(YS):
                p = pose((x, y, z))
                if p is None: G[iz, ix, iy] = 1; continue
                if p["theta"] > M.THETA_MAX: G[iz, ix, iy] = 1
                elif p["tow"] < AIR or p["wall"] < AIR: G[iz, ix, iy] = 2
                elif p["dock"] < AIR: G[iz, ix, iy] = 3
                elif p["zc"][0] < M.ZC_MIN - 15.0 or p["zc"][1] > M.ZC_MAX: G[iz, ix, iy] = 4      # Umlenkrolle darf 15 tiefer (H 185 statt 200)
                else:
                    try: am = hx.amp((x, y, z))[0]
                    except Exception: am = 99.0
                    if not np.isfinite(am) or am > AMP_MAX: G[iz, ix, iy] = 5
                    V[(iz, ix, iy)] = (p["zc"][0], p["zc"][1], p["theta"], am, p["dock"], p["tow"])
        print(f"z {z:.0f}: frei {int((G[iz] == 0).sum())} von {G[iz].size}", flush=True)
    return G, V

def free(G, x, y, zs=None):
    ix = int(round((x - XS[0]) / STEP)); iy = int(round(abs(y) / STEP))
    if ix < 0 or ix >= len(XS) or iy >= len(YS): return False
    iz = range(len(ZS)) if zs is None else zs
    return all(G[k, ix, iy] == 0 for k in iz)

def circle_ok(G, cx, r, zs=None):
    for x in XS:
        for y in YS:
            if (x - cx) ** 2 + y ** 2 <= r * r + 1e-6 and not free(G, x, y, zs): return False
    # Rand feiner
    for a in np.linspace(0, math.pi, 37):
        x, y = cx + r * math.cos(a), r * math.sin(a)
        if not free(G, STEP * round(x / STEP), STEP * round(y / STEP), zs): return False
    return True

def best_circle(G, cxs, zs=None):
    out = []
    for cx in cxs:
        r = 0.0
        while circle_ok(G, cx, r + 5.0, zs): r += 5.0
        out.append((cx, r))
    return out

def spec(rr):
    """Soll-Neigung des Kopfes ueber dem Rundbett (Abstand rr von der Bettmitte)."""
    if rr < 1: return 35.0
    if rr <= 90: return 30.0
    if rr <= 175: return 20.0
    return 0.0

def cones(cx, r, tilt=True, zs=(0.0, 125.0, 250.0, 375.0, 500.0)):
    """Gelenkkegel ueber alle Lagen des Kreises, Soll-Neigungen und Andocklagen."""
    poses = []
    rs = sorted(set([0.0, 45.0, 90.0, 130.0, 175.0] + [r * f for f in (0.25, 0.5, 0.75, 0.9, 1.0)]))
    for rr in rs:
        if rr > r + 1e-6: continue
        for a in (range(0, 360, 30) if rr > 0 else (0,)):
            x, y = cx + rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))
            for z in zs:
                poses.append(((x, y, z), np.eye(3)))
                t = spec(rr) if tilt else 0.0
                if t > 0:
                    for az in range(0, 360, 30): poses.append(((x, y, z), rot_tilt(az, t)))
    for k in range(M.N_TOOLS):
        for dx in (0.0, 13.0, 26.0, M.SAFE_X): poses.append(((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0), np.eye(3)))
    armE, armC = [[] for _ in range(6)], [[] for _ in range(6)]; zc = []; th = []; bad = 0
    for tcp, R in poses:
        k = hx.ik(tcp, R)
        if k is None: bad += 1; continue
        zc.append(k["zc"]); th.append(k["theta"].max())
        for j in range(6): armE[j].append(R.T @ k["arm"][j]); armC[j].append(k["arm"][j])
    cE = [min_cone(np.array(a)) for a in armE]; cC = [min_cone(np.array(a)) for a in armC]; zc = np.array(zc)
    return dict(coneE=max(c[1] for c in cE), coneC=max(c[1] for c in cC), axE=[c[0] for c in cE], axC=[c[0] for c in cC], zc=(float(zc.min()), float(zc.max())), theta=float(max(th)), bad=bad, n=len(poses))

if __name__ == "__main__":
    fn = os.path.join(HERE, f"reach12_H{H:.0f}.npz")
    if os.path.exists(fn) and "--neu" not in sys.argv:
        d = np.load(fn, allow_pickle=True); G = d["G"]; V = d["V"].item()
    else:
        G, V = scan(); np.savez(fn, G=G, V=np.array(V, dtype=object))
    names = {0: "frei", 1: "Kinematik", 2: "Turm/Wand", 3: "Dockseite", 4: "Wagenhub", 5: "Verstaerkung"}
    for iz, z in enumerate(ZS):
        xs_free = [x for x in XS if free(G, x, 0.0, [iz])]; ys_free = [y for y in YS if free(G, 0.0, y, [iz])]
        print(f"z {z:.0f}: auf der Achse x5 {min(xs_free):.0f}..{max(xs_free):.0f}, quer bei x5 = 0 bis +-{max(ys_free):.0f}", flush=True)
    cxs = np.arange(-120.0, 60.1, 10.0)
    for lab, zs in (("z 0..500", None), ("z 0..400", range(0, 9)), ("z 0..300", range(0, 7)), ("z 0..250", range(0, 6))):
        bc = best_circle(G, cxs, zs); b = max(bc, key=lambda q: q[1]); c0 = [q for q in bc if abs(q[0]) < 1][0]
        print(lab, "Mitte 0: R", c0[1], " beste Mitte x5", b[0], "R", b[1], " alle:", [(int(a), int(b_)) for a, b_ in bc], flush=True)

def tilt_lim(x, y, z, az, axE, axC, step=2.5, tmax=35.0):
    """groesste Kopfneigung in Richtung az: Kinematik, Gelenkkegel, Luft Dockseite / Tuerme / Waende."""
    ok = 0.0; t = step
    while t <= tmax + 1e-6:
        R = rot_tilt(az, t); p = pose((x, y, z), R)
        if p is None or p["theta"] > M.THETA_MAX or min(p["dock"], p["tow"], p["wall"]) < AIR or p["zc"][0] < M.ZC_MIN - 15.0 or p["zc"][1] > M.ZC_MAX: break
        kk = p["kk"]
        ce = max(math.degrees(math.acos(np.clip((R.T @ kk["arm"][j]) @ axE[j], -1, 1))) for j in range(6))
        cc = max(math.degrees(math.acos(np.clip(kk["arm"][j] @ axC[j], -1, 1))) for j in range(6))
        if ce > M.CONE_EFF or cc > M.CONE_CAR: break
        ok = t; t += step
    return ok

def tilt_map(cx, r, radii, zs=(0.0, 250.0, 500.0)):
    c = cones(cx, r, True); out = {}
    for rr in radii:
        vals = []
        for a in (range(0, 360, 30) if rr > 0 else (0,)):
            x, y = cx + rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))
            vals.append(min(tilt_lim(x, y, z, az, c["axE"], c["axC"]) for z in zs for az in range(0, 360, 30)))
        out[rr] = (min(vals), float(np.median(vals)), max(vals))
    return c, out
