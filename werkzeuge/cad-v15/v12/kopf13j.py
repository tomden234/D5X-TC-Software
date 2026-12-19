"""D5X-TC v13j - Kopf- und Armgelenke OHNE Dreh- und Fraesteile: Gelenkkopf igubal KCRM-06 (Kaufteil, Kippwinkel 40 Grad laut Katalog) an beiden Armenden,
Bolzen M6 zweischnittig in gedruckten Gabelboecken auf der Gelenkplatte und am Wagen.  Rechnet aus den Scans von bett13j (Armrichtungen je Lage):
beste Bolzenachsen (Kopf / Wagen) und Verdrehung der beiden Augen je Arm, noetiger Kippwinkel je Lage, Druckraum je Grenzwinkel.
python3 -m v12.kopf13j opt|ausw|tabelle"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from scipy.optimize import minimize
from v5.kin5 import rot_tilt
from . import bett13j as J
G = J.G; M = J.M; JS = os.path.join(G.OUT, "kopf13j.json")
LIM_KAT = 40.0; LIM = 37.0                                # Katalogwert KCRM-06 / genutzt (3 Grad Reserve fuer Distanzhuelsen und Toleranzen)
def load():
    return json.load(open(JS)) if os.path.exists(JS) else {}
def save(k, v):
    d = load(); d[k] = v; json.dump(d, open(JS, "w"), indent=1)
def sph(q): return np.array([math.sin(q[0]) * math.cos(q[1]), math.sin(q[0]) * math.sin(q[1]), math.cos(q[0])])
def ang(p): p = p / np.linalg.norm(p); return [math.acos(p[2]), math.atan2(p[1], p[0])]
_s = {}
def scan(T, Hk):
    """-> dict: arm [N,6,3] (v5), RE [N,3,3], idx (Indizes im Gitter), sonst (frei nach allen anderen Kriterien), shape"""
    k = (T, Hk)
    if k not in _s:
        fn = os.path.join(G.NPZ, f"J_T{T:.0f}_H{Hk:.0f}.npz"); free, why, d = G.frei(fn, lim_j=999.0, bett_min=1.0)
        sh = d["ok"].shape; RE = np.zeros(sh + (3, 3))
        for ia in range(sh[0]): RE[ia] = rot_tilt(30.0 * ia, Hk)
        _s[k] = dict(arm=d["arm"].astype(float), RE=RE, sonst=free, ok=d["ok"], why=why, fn=fn)
    return _s[k]
def docks():
    if "dock" not in _s:
        from . import kraft12 as KR
        hx = G._rc().hx; A = []; R = []
        for tcp, Rm, k in KR.poses():
            if k != "dock": continue
            q = hx.ik(tcp, np.eye(3) if Rm is None else Rm); a = np.asarray(q["arm"], float); A.append(a / np.linalg.norm(a, axis=1)[:, None]); R.append(np.eye(3) if Rm is None else Rm)
        _s["dock"] = (np.array(A), np.array(R))
    return _s["dock"]
def beta(s, RE, pE, pC, delta):
    """s [N,3] Armrichtung (Welt), RE [N,3,3], pE (Kopf-System), pC (Welt), delta Grad -> noetiger Kippwinkel je Lage [N] (beide Enden gleich begrenzt)."""
    pw = RE @ pE; cE = np.clip(np.abs(np.sum(pw * s, axis=1)), 0, 1); cC = np.clip(np.abs(s @ pC), 0, 1); mE = np.arcsin(cE); mC = np.arcsin(cC)
    bE = pw - np.sum(pw * s, axis=1)[:, None] * s; bC = pC[None] - (s @ pC)[:, None] * s
    gam = np.degrees(np.arctan2(np.sum(np.cross(bE, bC) * s, axis=1), np.sum(bE * bC, axis=1))); g = np.radians(np.abs((gam - delta + 90.0) % 180.0 - 90.0))
    lo = np.maximum(mE, mC); hi = np.full_like(lo, math.pi / 2)
    f = lambda b: np.arccos(np.clip(np.cos(b) / np.cos(mE), -1, 1)) + np.arccos(np.clip(np.cos(b) / np.cos(mC), -1, 1)) - g
    need = f(lo) < 0
    for _ in range(40):
        mid = 0.5 * (lo + hi); ok = f(mid) >= 0; hi = np.where(ok, mid, hi); lo = np.where(ok, lo, mid)
    return np.degrees(np.where(need, hi, np.maximum(mE, mC)))
def satz(design):
    """design: Liste (T, H) -> s [N,6,3], RE [N,3,3] aller sonst freien Lagen + Docklagen"""
    A = []; R = []
    for T, Hk in design:
        d = scan(T, Hk); m = d["sonst"]; A.append(d["arm"][m]); R.append(d["RE"][m])
    a, r = docks(); A.append(a); R.append(r); return np.concatenate(A), np.concatenate(R)
START = {0: [-0.378, -0.9029, 0.2046], 1: [-0.3878, -0.8771, 0.2834], 2: [0.3878, -0.8771, -0.2834], 3: [0.378, -0.9029, -0.2046], 4: [-0.2806, 0.9592, 0.0344], 5: [-0.2806, -0.9592, 0.0344]}
def opt(design, starts=3, seed=3, sub=3):
    """Arme 0, 1, 4: Bolzen Kopf pE, Bolzen Wagen pC, Verdrehung delta so, dass der groesste noetige Kippwinkel ueber den Satz minimal wird; Arme 3, 2, 5 gespiegelt (y)."""
    A, R = satz(design); rng = np.random.default_rng(seed); out = {}; MIR = {0: 3, 1: 2, 4: 5}; my = np.array([1.0, -1.0, 1.0])
    for j in (0, 1, 4):
        s = A[:, j]; ss, Rs = s[::sub], R[::sub]
        f = lambda x: float(beta(ss, Rs, sph(x[0:2]), sph(x[2:4]), x[4]).max())
        best = None
        for k in range(starts):
            p0 = np.array(START[j], float) + (rng.normal(0, 0.12, 3) if k else 0); x0 = ang(p0) + ang(p0 + (rng.normal(0, 0.08, 3) if k else 0)) + [0.0 if k < 2 else rng.uniform(-20, 20)]
            r = minimize(f, x0, method="Nelder-Mead", options=dict(xatol=1e-3, fatol=1e-2, maxiter=900))
            if best is None or r.fun < best.fun: best = r
        pE, pC, dl = sph(best.x[0:2]), sph(best.x[2:4]), float(best.x[4]); b = float(beta(s, R, pE, pC, dl).max())
        out[j] = dict(arm=j, beta=round(b, 2), pE=[round(float(v), 4) for v in pE], pC=[round(float(v), 4) for v in pC], delta=round(dl, 1))
        m = MIR[j]; bm = float(beta(A[:, m], R, pE * my, pC * my, -dl).max())
        out[m] = dict(arm=m, beta=round(bm, 2), pE=[round(float(v), 4) for v in pE * my], pC=[round(float(v), 4) for v in pC * my], delta=round(-dl, 1))
        print(design[-1], out[j], "Spiegel", bm, flush=True)
    return [out[j] for j in range(6)]
def pins(key):
    o = json.load(open(os.path.join(G.OUT, f"kopf13j_pins_{key}.json"))); return [(np.array(a["pE"]), np.array(a["pC"]), a["delta"]) for a in o]
def beta_scan(T, Hk, P):
    d = scan(T, Hk); sh = d["ok"].shape; b = np.zeros(sh); A = d["arm"].reshape(-1, 6, 3); R = d["RE"].reshape(-1, 3, 3); m = d["ok"].reshape(-1)
    bb = np.zeros(m.shape)
    for j, (pE, pC, dl) in enumerate(P): bb[m] = np.maximum(bb[m], beta(A[m, j], R[m], pE, pC, dl))
    bb[~m] = 99.0; return bb.reshape(sh)
SETS = {"H0": [(0, 0), (20, 0), (30, 0), (40, 0)],
        "H10": [(0, 0), (20, 0), (30, 0), (40, 0), (0, 10), (10, 10), (20, 10), (30, 10), (40, 10)],
        "H15": [(0, 0), (20, 0), (30, 0), (40, 0), (0, 10), (10, 10), (20, 10), (30, 10), (40, 10), (0, 15), (20, 15), (30, 15), (40, 15)],
        "H20": [(0, 0), (20, 0), (30, 0), (40, 0), (0, 10), (10, 10), (20, 10), (30, 10), (40, 10), (0, 15), (20, 15), (30, 15), (40, 15), (0, 20), (20, 20), (30, 20), (40, 20)]}
def optimiere(keys="H0,H10,H15,H20"):
    for k in keys.split(","):
        o = opt(SETS[k]); json.dump(o, open(os.path.join(G.OUT, f"kopf13j_pins_{k}.json"), "w")); print(k, "max", max(a["beta"] for a in o), flush=True)
def liter(free): return G.liter(free)
def ausw(key="H15", lims="30,35,37,40,56.75"):
    """Je Scan: Druckraum in Litern (in jeder Neigerichtung erreichbar) fuer die Bolzen 'key' und verschiedene Grenzwinkel; dazu der groesste Durchmesser je Hoehe."""
    P = pins(key); out = {}
    for T, Hk in J.SCANS:
        fn = os.path.join(G.NPZ, f"J_T{T:.0f}_H{Hk:.0f}.npz")
        if not os.path.exists(fn): continue
        d = scan(T, Hk); b = beta_scan(T, Hk, P); r = dict(gruende=d["why"], liter={}, d={})
        for lim in [float(x) for x in lims.split(",")]:
            free = d["sonst"] & (b <= lim); r["liter"][f"{lim:g}"] = [round(v, 1) for v in liter(free)]; r["d"][f"{lim:g}"] = G.durchmesser(free)
        r["liter_ohne_gelenk"] = [round(v, 1) for v in liter(d["sonst"])]; r["beta_max_frei"] = round(float(b[d["sonst"]].max()), 1) if d["sonst"].any() else None
        out[f"{T}_{Hk}"] = r; print(T, Hk, r["liter_ohne_gelenk"], {k: v[0] for k, v in r["liter"].items()}, r["beta_max_frei"], flush=True)
    save("ausw_" + key, out); return out

# ---------------------------------------------------------------- Optionen: A = Gelenkkopf an beiden Enden, B = Kugel (gedruckte Pfanne) am Kopf + Gelenkkopf am Wagen, C = Kugel an beiden Enden
def kegel(T, Hk):
    """Kegelwinkel wie beim Gelenk BK: Kopf (Armrichtung im Kopf-System gegen die Bolzenachse) und Wagen, je Lage das Maximum ueber die 6 Arme."""
    d = scan(T, Hk); aE, aC = G.achsen(); uE = np.einsum("...ji,...kj->...ki", d["RE"], d["arm"])
    kE = np.degrees(np.arccos(np.clip(np.einsum("...kj,kj->...k", uE, aE), -1, 1))).max(-1); kC = np.degrees(np.arccos(np.clip(np.einsum("...kj,kj->...k", d["arm"], aC), -1, 1))).max(-1)
    return kE, kC
def band_wagen(design=None):
    """Option B: bester Bolzen am Wagen je Arm, wenn nur der Wagen einen Gelenkkopf hat (Arm dreht frei in der Kugel am Kopf): kleinster groesster Winkel Arm - Bolzenebene."""
    design = design or [s for s in J.SCANS if os.path.exists(os.path.join(G.NPZ, f"J_T{s[0]:.0f}_H{s[1]:.0f}.npz"))]
    A, R = satz(design); out = []; my = np.array([1.0, -1.0, 1.0])
    for j in (0, 1, 4):
        s = A[:, j]; f = lambda q: float(np.degrees(np.arcsin(np.clip(np.abs(s @ sph(q)), 0, 1))).max()); best = None
        for k in range(4):
            r = minimize(f, ang(np.array(START[j]) + (np.random.default_rng(k).normal(0, 0.15, 3) if k else 0)), method="Nelder-Mead", options=dict(xatol=1e-4, fatol=1e-3, maxiter=800))
            if best is None or r.fun < best.fun: best = r
        out.append((j, sph(best.x), best.fun)); print(j, np.round(sph(best.x), 4), round(best.fun, 2), flush=True)
    P = {}
    for j, p, b in out: P[j] = dict(pC=[round(float(v), 4) for v in p], band=round(float(b), 2)); P[{0: 3, 1: 2, 4: 5}[j]] = dict(pC=[round(float(v), 4) for v in p * my], band=round(float(b), 2))
    json.dump(P, open(os.path.join(G.OUT, "kopf13j_pinsB.json"), "w")); return P
def optionen():
    PA = pins("H10"); PA15 = pins("H15"); PB = json.load(open(os.path.join(G.OUT, "kopf13j_pinsB.json"))); out = {}
    for T, Hk in J.SCANS:
        fn = os.path.join(G.NPZ, f"J_T{T:.0f}_H{Hk:.0f}.npz")
        if not os.path.exists(fn): continue
        d = scan(T, Hk); so = d["sonst"]; bA = beta_scan(T, Hk, PA); bA15 = beta_scan(T, Hk, PA15); kE, kC = kegel(T, Hk)
        mC = np.zeros(d["ok"].shape)
        for j in range(6): mC = np.maximum(mC, np.degrees(np.arcsin(np.clip(np.abs(d["arm"][..., j, :] @ np.array(PB[str(j)]["pC"])), 0, 1))))
        fr = dict(ohne=so, A37=so & (bA <= 37.0), A40=so & (bA15 <= 40.0), B=so & (kE <= 55.0) & (mC <= 37.0), C=so & (kE <= 55.0) & (kC <= 55.0))
        r = {k: dict(liter=round(liter(v)[0], 1), mittel=round(liter(v)[1], 1), d=G.durchmesser(v)) for k, v in fr.items()}
        r["bedarf"] = dict(A=round(float(bA[so].max()), 1) if so.any() else None, kopf_kegel=round(float(kE[so].max()), 1) if so.any() else None, wagen_band=round(float(mC[so].max()), 1) if so.any() else None, wagen_kegel=round(float(kC[so].max()), 1) if so.any() else None)
        out[f"{T}_{Hk}"] = r; print(T, Hk, {k: r[k]["liter"] for k in fr}, r["bedarf"], flush=True)
    save("optionen", out); return out
def kopf_pruefung(key="H10"):
    """Kopf, Kapselmodell im Kopf-System: Arm j (Rohr D 10 + Schaft, ab 12 vor der Gelenkmitte) gegen die Gabelboecke der anderen Gelenke (Bolzen +-16, Radius 9),
    gegen den Schlauchraum ueber dem Schlitz (x -80 ... 10, y 0, z 0 ... 90 ueber der Platte, Radius 10) und Hoehenwinkel der Arme ueber der Plattenebene.  Nur Lagen, die mit Grenze 37 frei sind."""
    from . import rev13b_kopf as RB
    S = G._rc().S; P = pins(key); c = np.array([[M.EFF_J[j][0], M.EFF_J[j][1], 0.0] for j in range(6)]); hp = M.H_FRAME - RB.ZPT
    FA = np.array([c[j] - 16.0 * P[j][0] for j in range(6)]); FB = np.array([c[j] + 16.0 * P[j][0] for j in range(6)])
    SA = np.array([[-80.0, 0, -hp + 10.0], [-80.0, 0, 0.0]]); SB = np.array([[10.0, 0, -hp + 10.0], [10.0, 0, 90.0 - hp]])
    res = dict(gabel=[9e9, None], schlauch=[9e9, None], hoehenwinkel=[9e9, None], platte_ueber=hp, lagen=0); a_, r_ = docks(); sets = [("dock", a_, r_)]
    for T, Hk in ((0, 0), (40, 0), (0, 10), (20, 10), (40, 10), (0, 15), (30, 15), (40, 20), (40, 25)):
        d = scan(T, Hk); m = d["sonst"] & (beta_scan(T, Hk, P) <= LIM); sets.append((f"{T}+{Hk}", d["arm"][m][::3], d["RE"][m][::3]))
    for nm, A, R in sets:
        for a, Rm in zip(A, R):
            u = (Rm.T @ a.T).T; A1 = c + 12.0 * u; B1 = c + 300.0 * u; D = S.segs_dist(A1, B1, FA, FB) - 5.5 - 9.0; np.fill_diagonal(D, 9e9); res["lagen"] += 1
            if D.min() < res["gabel"][0]: res["gabel"] = [round(float(D.min()), 1), nm, [int(v) for v in np.unravel_index(np.argmin(D), D.shape)]]
            Ds = S.segs_dist(A1, B1, SA, SB) - 5.5 - 10.0
            if Ds.min() < res["schlauch"][0]: res["schlauch"] = [round(float(Ds.min()), 1), nm, int(np.argmin(Ds.min(1)))]
            el = np.degrees(np.arcsin(u[:, 2]))
            if el.min() < res["hoehenwinkel"][0]: res["hoehenwinkel"] = [round(float(el.min()), 1), nm, int(np.argmin(el))]
    print(res); save("kopf_pruefung", res); return res
if __name__ == "__main__":
    a = sys.argv[1:] or ["optimiere"]; globals()[a[0]](*a[1:])
