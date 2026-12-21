"""Issue 17, Tom 21.12. 9:38: "Der Kopf soll in seiner Halterung 5 cm hoeher sitzen" - neu gerechnet.
Lesart: Gelenkplatte und Arme bleiben, der INDX-Kopf (mit Werkzeug) wird an der Platte 50 mm hoeher angeschraubt.
Folge: Duese 50 mm naeher an der Gelenkebene, H_J 191 -> 141 mm (Kinematik geo.py, v15/v21).
Kopfmasse aus dem INDX-Referenzmodell (indx_head.brep im Code-ZIP v21): Kopfsystem x_k -15,5..62 (= Welt +y), y_k +-37,2 (= Welt -x), z 3,2..152,5.
Werkzeug geparkt (indx_toold.brep): x +-10, y -15..5,5, z 0..106 ueber der Duese; Fuehrungsbogen ab z 115 (R 60, 40 Grad nach vorn, + 60 gerade).
Gelenkplatte: CFK 7, Oberseite 14 unter der Gelenkebene (head12.py), Umriss ~ Huelle der 6 Gabelfuesse R 14 um die Kopfgelenke.
python kopf5b.py <ausgabe>"""
import sys, os, math, json
sys.path.insert(0, os.environ.get("FWSTUDIE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "../filamentweg_2026-12-20/code")))
import numpy as np, geo as G
OUT = sys.argv[1] if len(sys.argv) > 1 else "."; os.makedirs(OUT, exist_ok=True)
ZMIN, ZMAX = 455.0, 1266.0        # Wagenhub printer_v15.cfg
FALL = {"heute (191)": 191.0, "Kopf 50 hoeher (141)": 141.0}
KOPF = dict(x=(-37.2, 37.2), y=(-15.5, 62.0), z=(3.2, 152.5))   # Welt relativ zur Duese, heute
R_FUSS, R_ARM = 14.0, 8.0
def gelenke():   # Kopfgelenke in der Ebene, relativ zur Duese (Welt x, y)
    c = np.array([0.0, G.CX]); P = []
    for n, a in G.TANG.items():
        u, t = G.u3(a)[:2], G.t3(a)[:2]
        for s in (-1, 1): P.append(c + G.RE * u + s * G.P_ARM * t)
    return np.array(P)
J = gelenke()
def huelle(P):
    P = sorted(map(tuple, P)); 
    def kr(o, a, b): return (a[0]-o[0])*(b[1]-o[1]) - (a[1]-o[1])*(b[0]-o[0])
    lo, hi = [], []
    for p in P:
        while len(lo) >= 2 and kr(lo[-2], lo[-1], p) <= 0: lo.pop()
        lo.append(p)
    for p in reversed(P):
        while len(hi) >= 2 and kr(hi[-2], hi[-1], p) <= 0: hi.pop()
        hi.append(p)
    return np.array(lo[:-1] + hi[:-1])
KREIS = np.array([[math.cos(a), math.sin(a)] for a in np.linspace(0, 2*math.pi, 36, endpoint=False)])
PLATTE = huelle(np.vstack([j + R_FUSS * KREIS for j in J]))          # grob: Huelle aller 6 Gabelfuesse (zu breit an der Dockseite)
# feiner, wie C7.effector_plate (v10+): Koerper = Huelle der 4 hinteren Gelenke + Taille (x +-30 bei y 16, R 6);
# die beiden vorderen Gelenke (y -29,6) nur als Finger (Kreis R 13,5 + Steg 20 breit zur Taille)
VORN = [j for j in J if j[1] < 0]; HINTEN = [j for j in J if j[1] >= 0]
TEILE = [huelle(np.vstack([j + R_FUSS * KREIS for j in HINTEN] + [np.array([s_ * 30.0, 16.0]) + 6.0 * KREIS for s_ in (-1, 1)]))]
for j in VORN:
    TEILE.append(huelle(j + 13.5 * KREIS))
    TEILE.append(np.array([[j[0] - 10, j[1]], [j[0] + 10, j[1]], [j[0] + 10, 16.0], [j[0] - 10, 16.0]]))
MODELL = os.environ.get("PLATTE", "fein")
def in_poly(P, Q):   # P (n,2) in konvexem Q (ccw)
    ok = np.ones(len(P), bool)
    for i in range(len(Q)):
        a, b = Q[i], Q[(i+1) % len(Q)]; ok &= ((b[0]-a[0])*(P[:, 1]-a[1]) - (b[1]-a[1])*(P[:, 0]-a[0])) >= 0
    return ok
def d_poly(P, Q):    # Abstand Punkte - Polygonrand (eben)
    d = np.full(len(P), 1e9)
    for i in range(len(Q)):
        a, b = Q[i], Q[(i+1) % len(Q)]; ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1); d = np.minimum(d, np.linalg.norm(P - (a + t[:, None]*ab), axis=1))
    return np.where(in_poly(P, Q), -d, d)
def platte_abstand(P3, H):  # Punkte (n,3) relativ zur Duese -> Abstand zur Plattenscheibe z H-21..H-14
    z0, z1 = H - 21.0, H - 14.0
    dh = d_poly(P3[:, :2], PLATTE) if MODELL == "grob" else np.min([d_poly(P3[:, :2], T) for T in TEILE], axis=0)
    dz = np.maximum(np.maximum(z0 - P3[:, 2], P3[:, 2] - z1), 0)
    return np.where(dz > 0, np.hypot(np.maximum(dh, 0), dz), dh)
# Nachbarwerkzeug (bei dx) als Punktwolke: Koerper + Bund + Fuehrungsbogen (Radius Schlauch/Bund dazu)
def nachbar(dx):
    P = []
    for x in np.linspace(-10, 10, 9):
        for y in np.linspace(-15, 5.5, 9):
            for z in np.linspace(0, 106, 23): P.append((dx + x, y, z, 0.0))
    for z in np.linspace(103, 118, 6):
        for a in np.linspace(0, 2*math.pi, 16, endpoint=False): P.append((dx + 5.5*math.cos(a), 5.5*math.sin(a), z, 0.0))
    St, d = G.stub()
    for i in range(len(St) - 1):
        for t in np.linspace(0, 1, 6): q = St[i] + t*(St[i+1] - St[i]); P.append((dx + q[0], q[1], q[2], 2.0))
    A = np.array(P); return A[:, :3], A[:, 3]
def bauraum(H):
    G.H_J = H; r = {}
    for rr in (0.0, 105.0, 157.5, 210.0):
        lo_ok, hi_z = True, None; zcmin = 1e9
        for i in range(24 if rr else 1):
            a = 2*math.pi*i/24; q = G.ik((rr*math.cos(a), rr*math.sin(a), 0.0))
            zcmin = min(zcmin, min(q["zc"].values()))
        lo, hi = 0.0, 1000.0
        for _ in range(40):
            m = (lo+hi)/2; ok = True
            for i in range(24 if rr else 1):
                a = 2*math.pi*i/24; q = G.ik((rr*math.cos(a), rr*math.sin(a), m))
                if q is None or max(q["zc"].values()) > ZMAX: ok = False; break
            lo, hi = (m, hi) if ok else (lo, m)
        r[str(rr)] = dict(wagen_min_bei_z0=round(zcmin, 1), z0_erreichbar=zcmin >= ZMIN, z_max=round(lo, 1))
    return r
def docks(H):
    G.H_J = H; zc = []
    for T in range(10):
        x = -189.0 + 42.0*T
        for k in range(11):
            q = G.ik((x, -281.5 + 125.0*(1 - k/10), 520.0)); zc += list(q["zc"].values())
    return dict(wagen_min=round(min(zc), 1), wagen_max=round(max(zc), 1), alle_im_hub=min(zc) >= ZMIN and max(zc) <= ZMAX)
def arme_kopf(H, hoch):   # kleinste Luft Arm (Linie r 8) - Kopfquader (heute bzw. 50 hoeher) ueber Drucklagen
    G.H_J = H; kz = KOPF["z"]; best = (1e9, None)     # Kopf bleibt relativ zur Duese gleich, nur die Gelenkebene rueckt naeher (H_J)
    for p in G.lagen_druck(dz=100.0):
        q = G.ik(p)
        if q is None: continue
        lo = np.array([p[0] + KOPF["x"][0], p[1] + KOPF["y"][0], p[2] + kz[0]]); hi = np.array([p[0] + KOPF["x"][1], p[1] + KOPF["y"][1], p[2] + kz[1]])
        for hj, cj in q["arms"]:
            d = G.seg_box(hj, cj, lo, hi, n=80) - R_ARM
            if d < best[0]: best = (round(d, 1), [round(float(c), 1) for c in p])
    return best
def andocken(H):   # Gelenkplatte gegen die Nachbarwerkzeuge (dx +-42) beim Anfahren (Duese 125 mm vor bis ins Dock)
    best = (1e9, None)
    for dx in (-42.0, 42.0):
        P, rad = nachbar(dx)
        for k in range(11):
            dy = 125.0 * (1 - k/10)      # Kopf steht dy weiter hinten (+y) als das Dock
            Q = P - np.array([0.0, dy, 0.0]); d = platte_abstand(Q, H) - rad
            i = int(np.argmin(d))
            if d[i] < best[0]: best = (round(float(d[i]), 1), dict(dx=dx, kopf_hinter_dock=dy, punkt=[round(float(c), 1) for c in Q[i]]))
    return best
def kopf_platte(hoch, H):   # Kopfumriss (eben) gegen die Gabelfuesse, wenn der Kopf durch die Platte reicht
    top = KOPF["z"][1]; durch = top > H - 21.0
    rect = np.array([[KOPF["x"][0], KOPF["y"][0]], [KOPF["x"][1], KOPF["y"][0]], [KOPF["x"][1], KOPF["y"][1]], [KOPF["x"][0], KOPF["y"][1]]])
    d = [float(-d_poly(np.array([j]), rect[::1])[0]) for j in J]     # >0: Gelenk ausserhalb des Kopfumrisses
    d = [abs(x) if x < 0 else -x for x in [float(d_poly(np.array([j]), rect)[0]) for j in J]]
    return dict(kopf_oben=round(top, 1), platte=[H - 21.0, H - 14.0], kopf_durch_platte=bool(durch),
                luft_gabelfuss_kopf=[round(x - R_FUSS, 1) for x in [float(d_poly(np.array([j]), rect)[0]) for j in J]])
R = {"gelenke": J.round(1).tolist()}
for name, H in FALL.items():
    hoch = 191.0 - H
    R[name] = dict(H_J=H, bauraum=bauraum(H), docks=docks(H), arme_kopf=arme_kopf(H, hoch), andocken_platte=andocken(H), kopf_platte=kopf_platte(hoch, H))
    global_m = "fein"
    for m in ("grob", "fein"):
        MODELL = m; R[name]["andocken_platte_" + m] = andocken(H)
    MODELL = global_m
    G.H_J = 191.0
def r_max_z0(H):
    G.H_J = H; lo, hi = 0.0, 230.0
    for _ in range(30):
        m = (lo + hi) / 2; ok = all(min(G.ik((m*math.cos(2*math.pi*i/48), m*math.sin(2*math.pi*i/48), 0.0))["zc"].values()) >= ZMIN for i in range(48))
        lo, hi = (m, hi) if ok else (lo, m)
    return round(lo, 1)
R["anhebung"] = []
for d in range(0, 55, 5):
    H = 191.0 - d; MODELL = "fein"
    R["anhebung"].append(dict(mm=d, H_J=H, r_max_bei_z0=r_max_z0(H), z_max_rand=bauraum(H)["210.0"]["z_max"], arme_kopf=arme_kopf(H, d)[0],
                              andocken_fein=andocken(H)[0], kopf_unter_platte=round((H - 21.0) - KOPF["z"][1], 1)))
G.H_J = 191.0
json.dump(R, open(os.path.join(OUT, "kopf5b_ergebnis.json"), "w"), indent=1, ensure_ascii=False, default=float)
print(json.dumps(R, indent=1, ensure_ascii=False, default=float))
