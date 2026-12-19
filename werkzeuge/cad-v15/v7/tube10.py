"""D5X-TC v10 - Schlauchmodell: Halter an den schraegen Waenden vorn (zeigen nach oben), freier Schlauch in hohem Bogen,
senkrecht von oben durch den Schlitz der Gelenkplatte ins Tool (Skizze des Nutzers vom 30.11.).
Beim Import werden die v5-Funktionen holder / parked_tube / active_tube / static_env in v5.study5 ersetzt (v5-Rahmen).
D5X_VAR=v10 python3 v7/tube10.py            Studie -> out/tube10_v10.json"""
import sys, os, json, math
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v7 import machine7 as P
M = P.patch_v5()
from v5 import study5 as S
from v5.tube5 import solve
from v5.kin5 import rot_tilt
R_GUIDE = 4.0
EI10, W10 = 27000.0, 0.32e-3         # PTFE 4x2 + Filament (6000) + Federstahldraht 1,2 mm im Geflechtschlauch (21000); ohne Draht kippen die hohen Boegen
def to5(p): return np.array([p[1], -p[0], p[2]], float)                       # v7 -> v5
def to7(X): X = np.asarray(X, float); return np.column_stack([-X[:, 1], X[:, 0], X[:, 2]])
def holder(k): return to5(P.holder7(P.N_SLOTS - 1 - k))                       # k = v5-Platzindex
def guide(tip, R=np.eye(3)): return S.bow_pts(tip, R)          # kurzer Fuehrungsbogen am Tool (M.BOW_* aus machine7.BOW10)
PLANES = [(np.array([P.U(a)[1], -P.U(a)[0], 0.0]), d - 8.0) for a, d in P.FACES]       # Kammerwaende (innen - 8) im v5-Rahmen
def _tube(tip, R, k, L=None):
    L = L or P.TUBE_L; Pg, ge, gt = guide(tip, R); hp = holder(k)
    d = np.linalg.norm(ge - hp); rise = math.sqrt(max(L ** 2 - d ** 2, 100.0)) * 0.45
    via = [ge + gt * 80, (ge + hp) / 2 + np.array([0, 0, rise]), hp + np.array([0, 0, 120.0])]
    X, info = solve(ge, gt, hp, (0, 0, -1), L, via=via, walls=dict(zmax=M.Z_CEIL - 12, planes=PLANES), ei=EI10, w=W10)
    return Pg, X, info
_park = {}
def parked_tube(k=0, L=None):
    if (k, L) not in _park: _park[(k, L)] = _tube((M.X_ROW, M.tool_y(k), M.Z_TIP), np.eye(3), k, L)
    return _park[(k, L)]
def active_tube(tip, R, k, L=None): return _tube(tip, R, k, L)
_stat = {}
def static_env(skip=None):
    """feste Teile der Dockseite als Kapseln: geparkte Tools, Fuehrungsrohre, geparkte Schlaeuche, Dockkoerper, Dockleiste."""
    if skip in _stat: return _stat[skip]
    A, B, Rr = [], [], []
    for j in range(M.N_TOOLS):
        y = M.tool_y(j)
        A.append((M.X_ROW - 20, y, M.Z_TIP + 60)); B.append((M.X_ROW - 85, y, M.Z_TIP + 60)); Rr.append(15.0)
        if j == skip: continue
        A.append((M.X_ROW, y, M.Z_TIP + 8)); B.append((M.X_ROW, y, M.Z_TIP + M.TOOL_H)); Rr.append(16.0)
        Pg, X, _ = parked_tube(j)
        for i in range(len(Pg) - 1): A.append(Pg[i]); B.append(Pg[i + 1]); Rr.append(R_GUIDE)
        for i in range(0, len(X) - 2, 2): A.append(X[i]); B.append(X[i + 2]); Rr.append(S.R_TUBE)
    A.append((M.BAR_X, -M.Y_IN, M.BAR_Z + 20)); B.append((M.BAR_X, M.Y_IN, M.BAR_Z + 20)); Rr.append(22.0)
    _stat[skip] = (np.array(A, float), np.array(B, float), np.array(Rr))
    return _stat[skip]
if P.TOP: S.holder, S.parked_tube, S.active_tube, S.static_env = holder, parked_tube, active_tube, static_env

def frame_caps(kk):
    """Tuerme (Profil + Schienen + Riemen) und Wagen als Kapseln."""
    A, B, Rr = [], [], []
    for i, phi in enumerate(M.TOW_ANG):
        u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0]); pt = M.TOW_R * u
        A.append(pt + np.array([0, 0, M.Z_FLOOR])); B.append(pt + np.array([0, 0, M.Z_TOP])); Rr.append(68.0)
        for j in (2 * i, 2 * i + 1):
            A.append(kk["top"][j]); B.append(pt - 30.0 * u + np.array([0, 0, kk["top"][j][2]])); Rr.append(38.0)
    return np.array(A, float), np.array(B, float), np.array(Rr)
def check(tip, R, k, hx):
    kk = hx.ik(tip, R)
    if kk is None: return None
    Pg, X, info = active_tube(tip, R, k); Xs = X[::2]
    r = dict(tcp=[float(v) for v in tip], k=int(k), rmin=float(info["rmin"]), zmax=float(X[:, 2].max()), arm=float(S.arms_vs_poly(kk, X, S.R_TUBE)))
    fa, fb, fr = frame_caps(kk); D = S.segs_dist(Xs[:-1], Xs[1:], fa, fb) - S.R_TUBE - fr[None, :]; r["turm"] = float(D.min())
    dt, dw = 1e9, 1e9
    for j in range(M.N_TOOLS):
        if j == k: continue
        Pj, Xj, _ = parked_tube(j)
        dt = min(dt, S.poly_seg_min(Xs, Xj[::2]) - 2 * S.R_TUBE)
        dw = min(dw, S.poly_seg_min(Xs, np.array([(M.X_ROW, M.tool_y(j), M.Z_TIP + 8), Pj[-1]])) - 16.0 - S.R_TUBE)
    r["tube"], r["tool"] = float(dt), float(dw)
    X7 = to7(X); r["wand"] = float(min((d - (X7[:, :2] @ P.U(a)).max()) for a, d in P.FACES) - S.R_TUBE)
    return r, X
def study(tools=None, full=True, verbose=True):
    hx = S.hexa(); tools = tools if tools is not None else [P.N_SLOTS - 1 - s for s in (4, 5, 6, 7)]     # T5 ... T8 (rechte Seite; links gespiegelt)
    rows, shapes = [], {}
    for k in range(M.N_TOOLS):
        Pg, X, info = parked_tube(k); shapes[f"park{P.N_SLOTS - 1 - k}"] = to7(X).tolist()
    pk = [parked_tube(k) for k in range(M.N_TOOLS)]
    park = dict(apex=[float(p[1][:, 2].max()) for p in pk], rmin=[float(p[2]["rmin"]) for p in pk],
                gegenseitig=float(min(S.poly_seg_min(pk[a][1][::2], pk[b][1][::2]) - 4.0 for a in range(M.N_TOOLS) for b in range(a))))
    xs = (-M.PX / 2, 0.0, M.PX / 2); ys = (-M.PY / 2, 0.0, M.PY / 2)
    for x in xs:
        for y in ys:
            for z in (0.0, 250.0, 500.0):
                tl = [("eben", np.eye(3))] + ([(f"neig{az}", rot_tilt(az, min(S.spec(x, y), 20.0 if abs(x) > 1 or abs(y) > 1 else 35.0))) for az in (0, 90, 180, 270)] if full else [])
                for tag, R in tl:
                    for k in tools:
                        c = check((x, y, z), R, k, hx)
                        if c is None: continue
                        r, X = c; r["tag"] = tag; rows.append(r)
                        if tag == "eben" and (x, y) in ((0.0, 0.0), (M.PX / 2, M.PY / 2), (-M.PX / 2, M.PY / 2), (M.PX / 2, -M.PY / 2)) and k in (tools[0], tools[-1]):
                            shapes[f"akt{P.N_SLOTS - 1 - k}_{-y:.0f}_{x:.0f}_{z:.0f}"] = to7(X).tolist()
    for k in tools:        # Andocken: Kopf faehrt gerade in die Reihe
        for dx in (0.0, 26.0, 125.0):
            c = check((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0), np.eye(3), k, hx)
            if c: c[0]["tag"] = f"dock{dx:.0f}"; rows.append(c[0])
    out = dict(par=dict(Z_H=P.Z_H, L=P.TUBE_L, BOW=P.BOW10, halter=[P.holder7(s).tolist() for s in range(P.N_SLOTS)]), park=park, n=len(rows))
    for key in ("arm", "turm", "tube", "tool", "wand", "rmin"):
        v = np.array([r[key] for r in rows]); i = int(v.argmin()); out[key] = dict(min=float(v.min()), wo=(rows[i]["tcp"], rows[i]["k"], rows[i]["tag"]), unter8=int((v < 8).sum()), unter0=int((v < 0).sum()))
    out["zmax"] = max(r["zmax"] for r in rows)
    if verbose:
        print(f"Z_H {P.Z_H:.0f} L {P.TUBE_L:.0f}: geparkt Scheitel {min(park['apex']):.0f}..{max(park['apex']):.0f} Rmin {min(park['rmin']):.0f} untereinander {park['gegenseitig']:.1f} | n {len(rows)}", flush=True)
        for key in ("arm", "turm", "tube", "tool", "wand", "rmin"): print(f"   {key:5s} min {out[key]['min']:7.1f}  < 8: {out[key]['unter8']:3d}  < 0: {out[key]['unter0']:3d}  bei {out[key]['wo']}", flush=True)
    return out, rows, shapes
if __name__ == "__main__":
    out, rows, shapes = study()
    json.dump(dict(sum=out, rows=rows, shapes=shapes), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"tube10_{P.VAR}{os.environ.get('D5X_TAG', '')}.json"), "w"))
