"""D5X-TC v12 - Kraftstudie (Auftrag 01.12.): Gelenkwinkel und Gelenkkraefte ueber alle Lagen, Gelenkoptionen A - E, Riemen / Motor NEMA 17 60 mm,
Kraftpruefung des ganzen Druckers.   D5X_VAR=v12 python3 -m v12.kraft12 [gelenk|magnet|riemen|alles]
NUR Rechnung - aendert kein CAD-Modul.  Ergebnisse: v12/out/kraft12.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from . import dyn12 as D, kin12
G = 9.81
OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "kraft12.json")
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(o): json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
def ang(a, b): return math.degrees(math.acos(max(-1.0, min(1.0, float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))))))

# ---------------------------------------------------------------- Lagen
def poses(dock=True):
    """Alle Lagen der v12-Auslegung (wie kin12.study): Druckflaeche D 420, z 0 ... 500, senkrecht und mit Soll-Neigung, dazu die Andocklagen."""
    from v5 import study5 as S; from v5.kin5 import rot_tilt
    M = S.M; P = []; r = kin12.R_PRINT
    for rr in (0.0, 45.0, 90.0, 130.0, 175.0, 0.25 * r, 0.5 * r, 0.75 * r, 0.9 * r, r):
        for a in (range(0, 360, 30) if rr > 0 else (0,)):
            x, y = rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))
            for z in (0.0, 125.0, 250.0, 375.0, 500.0):
                P.append(((x, y, z), np.eye(3), "druck"))
                if kin12.spec(rr) > 0: P += [((x, y, z), rot_tilt(az, kin12.spec(rr)), "neigung") for az in range(0, 360, 30)]
    if dock:
        for k in range(M.N_TOOLS):
            for dx in (0.0, 13.0, 26.0, M.SAFE_X): P.append(((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0), np.eye(3), "dock"))
    return P
def frames():
    """Bolzenachsen: Kopf (Kopfsystem v5, zeigt vom Kugelmittelpunkt zum Arm) und Wagen (v5-Rahmen, zeigt vom Kugelmittelpunkt in den Wagen = in Armrichtung)."""
    from v7 import cad7 as C7; from . import head12 as H, frame12 as F
    axE = [np.asarray(C7.AXE[j], float) / np.linalg.norm(C7.AXE[j]) for j in range(6)]
    axC = [C7.RZ.T @ (F.tower_frame("ABC"[j // 2])[0] @ H.A_C) for j in range(6)]
    return axE, axC, C7
def kin():
    """Je Lage und Arm: Winkel Arm / Bolzenachse am Kopf und am Wagen, Armrichtung im Kopfsystem."""
    M, hx = D.setup(); axE, axC, C7 = frames(); P = poses(); n = len(P)
    thE = np.zeros((n, 6)); thC = np.zeros((n, 6)); uE = np.zeros((n, 6, 3)); uC = np.zeros((n, 6, 3)); kind = []
    for i, (tcp, R, kd) in enumerate(P):
        k = hx.ik(tcp, R); kind.append(kd)
        for j in range(6):
            a = np.asarray(k["arm"][j], float); a = a / np.linalg.norm(a); uE[i, j] = R.T @ a; uC[i, j] = a
            thE[i, j] = ang(uE[i, j], axE[j]); thC[i, j] = ang(a, axC[j])
    return dict(P=P, kind=np.array(kind), thE=thE, thC=thC, uE=uE, uC=uC, axE=axE, axC=axC, M=M, hx=hx, C7=C7)

# ---------------------------------------------------------------- Gelenkkraefte
def loads(K, m_eff, com, a_lin=(0.0, 5.0, 10.0), f_tool=(0.0, 5.0, 10.0, 20.0)):
    """Groesster Armzug / Armdruck ueber alle Lagen: Ruhe, mit waagerechter Beschleunigung (unguenstigste Richtung), mit Querkraft an der Duese / am Werkzeug."""
    hx = K["hx"]; D.M_EFF = m_eff; D.COM = np.asarray(com, float); res = {}; rows = []
    for (tcp, R, kd) in K["P"]:
        k, u, B, c, Ai = D.state(hx, tcp, R); fg = Ai @ np.r_[0, 0, m_eff * G, 0, 0, 0]
        Fa = Ai[:, :3] * m_eff; ka = np.hypot(Fa[:, 0], Fa[:, 1])
        tip = np.asarray(tcp, float); Kn = np.abs(np.array([Ai @ np.r_[d, np.cross(tip - c, d)] for d in D.DIRS])).max(axis=0)
        rows.append((kd, fg, ka, Kn))
    def mx(sel, a, f): return float(max((fg + a * ka + f * kn).max() for (kd, fg, ka, kn) in rows if kd in sel)), float(min((fg - a * ka - f * kn).min() for (kd, fg, ka, kn) in rows if kd in sel))
    res["ruhe_senkrecht"] = mx(("druck",), 0, 0); res["ruhe_geneigt"] = mx(("druck", "neigung"), 0, 0)
    for a in a_lin: res[f"a{a:.0f}"] = mx(("druck", "neigung"), a, 0)
    for f in f_tool: res[f"dock_F{f:.0f}"] = mx(("dock",), 2.0, f)                                # Andocken: 2 m/s2 und Kraft am Werkzeug in beliebiger waagerechter Richtung
    res["je_ms2"] = float(max(ka.max() for (kd, fg, ka, kn) in rows)); res["je_N_duese"] = float(max(kn.max() for (kd, fg, ka, kn) in rows))
    res["je_N_dock"] = float(max(kn.max() for (kd, fg, ka, kn) in rows if kd == "dock"))
    return res
SCEN = {  # Kopfmasse kg, Schwerpunkt im Kopfsystem
    "v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)": (D.M_EFF - 0.330 + 0.345, (40.0, 0.0, 147.0)),
    "leichter Kopf (Platte 0,20 kg, Traeger 0,10 kg)": (D.M_EFF - 0.330 + 0.345 - 0.547 - 0.281 + 0.30, (36.0, 0.0, 135.0)),
    "leichter Kopf, Schwerpunkt unter der Gelenkmitte (x 60)": (D.M_EFF - 0.330 + 0.345 - 0.547 - 0.281 + 0.30, (60.0, 0.0, 135.0))}
def gelenk():
    K = kin(); o = load()
    o["winkel"] = dict(kopf_max=[round(float(K["thE"][:, j].max()), 2) for j in range(6)], wagen_max=[round(float(K["thC"][:, j].max()), 2) for j in range(6)],
                       kopf_max_druck=round(float(K["thE"][K["kind"] != "dock"].max()), 2), kopf_max_dock=round(float(K["thE"][K["kind"] == "dock"].max()), 2),
                       wagen_max_druck=round(float(K["thC"][K["kind"] != "dock"].max()), 2), wagen_max_dock=round(float(K["thC"][K["kind"] == "dock"].max()), 2), lagen=len(K["P"]))
    m0, c0 = D.M_EFF, D.COM.copy(); o["lasten"] = {}
    for nm, (m, com) in SCEN.items(): o["lasten"][nm] = dict(masse=round(m, 3), **{k: (tuple(round(x, 1) for x in v) if isinstance(v, tuple) else round(v, 2)) for k, v in loads(K, m, com).items()})
    D.M_EFF, D.COM = m0, c0; save(o); return K, o
if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else "gelenk"
    if what in ("gelenk", "alles"):
        K, o = gelenk(); print(json.dumps(o["winkel"], indent=1)); print(json.dumps(o["lasten"], indent=1, ensure_ascii=False))

# ---------------------------------------------------------------- Gelenkoptionen: Geometrie und Tragkraft
def _frame(a):
    a = np.asarray(a, float) / np.linalg.norm(a); t = np.array([1.0, 0, 0]) if abs(a[0]) < 0.9 else np.array([0, 1.0, 0]); e1 = np.cross(a, t); e1 /= np.linalg.norm(e1); return e1, np.cross(a, e1), a
def _rot(a, u):
    """Kleinste Drehung a -> u (Einheitsvektoren)."""
    v = np.cross(a, u); c = float(a @ u); s = np.linalg.norm(v)
    if s < 1e-12: return np.eye(3)
    k = v / s; Kx = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]]); return np.eye(3) + s * Kx + (1 - c) * Kx @ Kx
def _dseg(p, q, a, b):
    """Kleinster Abstand der Strecken p-q und a-b."""
    d1, d2, r = q - p, b - a, p - a; A, E, Fq = d1 @ d1, d2 @ d2, d2 @ r
    if A < 1e-12 and E < 1e-12: return float(np.linalg.norm(r))
    if A < 1e-12: s = 0.0; t = min(1.0, max(0.0, Fq / E))
    else:
        c = d1 @ r
        if E < 1e-12: t = 0.0; s = min(1.0, max(0.0, -c / A))
        else:
            Bq = d1 @ d2; den = A * E - Bq * Bq; s = min(1.0, max(0.0, (Bq * Fq - c * E) / den)) if den > 1e-12 else 0.0; t = (Bq * s + Fq) / E
            if t < 0: t = 0.0; s = min(1.0, max(0.0, -c / A))
            elif t > 1: t = 1.0; s = min(1.0, max(0.0, (Bq - c) / A))
    return float(np.linalg.norm(p + d1 * s - a - d2 * t))
def opt_A(K, ra, za, rc, zc, k=0.5, F0=12.0, rs=2.5, Rb=6.35, rcup=8.0, zcup=16.0, where="kopf", n=3, sub=7):
    """Federkorb: n Zugfedern vom Federteller am Bolzen (Radius ra, za hinter der Kugelmitte) zum Bund am Arm (Radius rc, zc vor der Kugelmitte).
    Liefert kleinste Freiraeume (mm) und die Federkraefte ueber alle Lagen (jede `sub`-te Lage, Armdrehung 0 / 30 / 60 Grad)."""
    ax = K["axE"] if where == "kopf" else K["axC"]; U = K["uE"] if where == "kopf" else K["uC"]; L0 = math.hypot(za + zc, rc - ra)
    cl = dict(feder_kugel=9e9, feder_pfanne=9e9, feder_rohr=9e9, feder_bolzen=9e9, bund_platte=9e9, bund_bund=9e9); ret = []; lat = []; mom = []; Ls = []
    for i in range(0, U.shape[0], sub):
        cen = []
        for j in range(6):
            a = ax[j]; u = U[i, j]; e1, e2, _ = _frame(a); Rm = _rot(a, u); cen.append(u * zc)
            for psi in (0.0, 30.0, 60.0):
                Fres = np.zeros(3); Mres = np.zeros(3)
                for q in range(n):
                    ph = math.radians(360.0 / n * q); A = -za * a + ra * (math.cos(ph) * e1 + math.sin(ph) * e2)
                    ph2 = ph + math.radians(psi); C = zc * u + rc * (math.cos(ph2) * (Rm @ e1) + math.sin(ph2) * (Rm @ e2)) if psi else zc * u + rc * (Rm @ (math.cos(ph) * e1 + math.sin(ph) * e2))
                    if psi:
                        f1, f2 = Rm @ e1, Rm @ e2; C = zc * u + rc * (math.cos(ph2) * f1 + math.sin(ph2) * f2)
                    L = np.linalg.norm(C - A); F = max(0.0, F0 + k * (L - L0)); fv = F * (A - C) / L; Fres += fv; Mres += np.cross(C, fv); Ls.append(L)
                    cl["feder_kugel"] = min(cl["feder_kugel"], _dseg(A, C, np.zeros(3), np.zeros(3)) - Rb - rs)
                    cl["feder_pfanne"] = min(cl["feder_pfanne"], _dseg(A, C, u * 3.85, u * zcup) - rcup - rs)
                    cl["feder_rohr"] = min(cl["feder_rohr"], _dseg(A, C, u * zcup, u * (zc - 3.0)) - 5.0 - rs)
                    cl["feder_bolzen"] = min(cl["feder_bolzen"], _dseg(A, C, -a * 4.0, -a * 9.0) - 3.0 - rs)
                    if where == "kopf": cl["bund_platte"] = min(cl["bund_platte"], C[2] + 10.0 - rs)
                if psi == 0.0: ret.append(float(-Fres @ u)); lat.append(float(np.linalg.norm(Fres - (Fres @ u) * u))); mom.append(float(np.linalg.norm(Mres)))
        if where == "kopf":
            B = K["hx"]; 
    if where == "kopf":
        EJ = np.array([[K["M"].EFF_J[j][0], K["M"].EFF_J[j][1], 0.0] for j in range(6)])
        for i in range(0, U.shape[0], sub):
            for j in range(6):
                for l in range(j + 1, 6): cl["bund_bund"] = min(cl["bund_bund"], float(np.linalg.norm(EJ[j] + zc * U[i, j] - EJ[l] - zc * U[i, l])) - 2 * rc - 2 * rs)
    else: cl.pop("bund_platte"); cl.pop("bund_bund")
    return dict(par=dict(ra=ra, za=za, rc=rc, zc=zc, k=k, F0=F0, n=n), L_einbau=round(L0, 1), L_min=round(min(Ls), 1), L_max=round(max(Ls), 1), freiraum={a: round(b, 2) for a, b in cl.items()},
                halt_min=round(min(ret), 1), halt_max=round(max(ret), 1), quer_max=round(max(lat), 1), moment_max_Nmm=round(max(mom), 0))
def opt_B(th_max, Rb, rn, gam, e, r_rim, lip=1.5, p_zul=30.0, mu=0.12):
    """Geschlossenes Gelenk: Kugelradius Rb, Halsradius rn, Halterand gam Grad hinter dem Aequator, Schulter e hinter der Kugelmitte, Aussenradius der Nase r_rim."""
    sig = math.degrees(math.asin(rn / Rb)); res_w = 90.0 - gam - sig - th_max                                    # Winkelreserve Hals / Halterand
    t = math.radians(th_max); h = Rb * math.sin(math.radians(gam)) + lip; res_s = e - (h * math.cos(t) + r_rim * math.sin(t))   # Abstand Nase / Schulter
    A = math.pi * Rb ** 2 * math.sin(math.radians(gam)) ** 2; F_ring = A * p_zul
    W = math.pi * (2 * rn) ** 3 / 32; F_hals = 400.0 * W / (math.sin(t) * e)                                         # Biegung am Halsfuss, zul. 400 N/mm2 (verguetet)
    return dict(kugel=2 * Rb, hals=2 * rn, gamma=gam, sigma=round(sig, 1), winkelreserve=round(res_w, 1), abstand_nase_schulter=round(res_s, 2), ueberdeckung_radial=round(Rb * (1 - math.cos(math.radians(gam))), 2),
                F_halterand_N=round(F_ring), F_hals_N=round(F_hals), keil=round(1 / math.sin(math.radians(gam)), 2), reibmoment_je_10N_Nmm=round(mu * 10 / math.sin(math.radians(gam)) * Rb * math.cos(math.radians(gam)), 1),
                masse_kugel_g=round(4 / 3 * math.pi * Rb ** 3 * 7.85e-3, 1))
def opt_C(K):
    """Kreuzgelenk: beste Lage der plattenfesten Achse 2 (senkrecht zur Bolzenachse) -> groesster Querwinkel beta (um die Kreuzachse) und Bereich alpha (um Achse 2)."""
    out = {}
    for where, ax, U in (("kopf", K["axE"], K["uE"]), ("wagen", K["axC"], K["uC"])):
        rows = []
        for j in range(6):
            e1, e2, a = _frame(ax[j]); best = None
            for w_deg in range(0, 180, 3):
                w = math.cos(math.radians(w_deg)) * e1 + math.sin(math.radians(w_deg)) * e2; v = np.cross(a, w); u = U[:, j]
                beta = np.degrees(np.arcsin(np.clip(u @ w, -1, 1))); alpha = np.degrees(np.arctan2(u @ v, u @ a)); b = float(np.abs(beta).max())
                if best is None or b < best[0]: best = (b, float(alpha.min()), float(alpha.max()), w)
            rows.append(dict(beta_max=round(best[0], 1), alpha=(round(best[1], 1), round(best[2], 1)), achse2=[round(float(x), 3) for x in best[3]]))
        out[where] = rows
    return out
def opt_E(K, m_eff, com, Fs=(30.0, 45.0, 60.0), top=(0.0, 0.0, 1250.0), att=(60.0, 0.0, 200.0)):
    """Gewichtsausgleich: Seil mit konstanter Kraft F vom Kopf (Punkt att im Kopfsystem) zu einem festen Punkt top ueber der Bettmitte.  Groesster verbleibender Armzug (Ruhe / 5 m/s2)."""
    hx = K["hx"]; D.M_EFF = m_eff; D.COM = np.asarray(com, float); out = {}
    for F in Fs:
        t0 = t5 = -9e9; d0 = 9e9
        for (tcp, R, kd) in K["P"]:
            if kd == "dock": continue
            k, u, B, c, Ai = D.state(hx, tcp, R); p = np.asarray(tcp, float) + R @ np.asarray(att, float); d = np.asarray(top, float) - p; d /= np.linalg.norm(d)
            f = Ai @ np.r_[0, 0, m_eff * G, 0, 0, 0] - Ai @ np.r_[F * d, np.cross(p - c, F * d)]; ka = np.hypot(Ai[:, 0], Ai[:, 1]) * m_eff
            t0 = max(t0, float(f.max())); t5 = max(t5, float((f + 5 * ka).max())); d0 = min(d0, float(f.min() - 0))
        out[f"{F:.0f} N"] = dict(zug_ruhe_max=round(t0, 1), zug_a5_max=round(t5, 1), druck_max=round(-d0, 1))
    return out
def optionen():
    K = kin(); o = load(); W = o.get("winkel") or gelenk()[1]["winkel"]; thE, thC = max(W["kopf_max"]), max(W["wagen_max"])
    A = {}
    for nm, where, par in (("wagen_D36", "wagen", dict(ra=18, za=3, rc=18, zc=30)), ("kopf_D36", "kopf", dict(ra=18, za=3, rc=18, zc=30)), ("kopf_D40", "kopf", dict(ra=20, za=3, rc=20, zc=30)),
                           ("kopf_D44", "kopf", dict(ra=22, za=3, rc=22, zc=32)), ("kopf_D44_zc40", "kopf", dict(ra=22, za=3, rc=22, zc=40)), ("kopf_D48", "kopf", dict(ra=24, za=2, rc=24, zc=36))):
        A[nm] = opt_A(K, where=where, **par); print("A", nm, A[nm], flush=True)
    o["A_federkorb"] = A
    o["B_geschlossen"] = {"kopf_12,7_Hals6_v12-Bolzen": opt_B(thE, 6.35, 3.0, 8.0, 9.0, 8.5), "kopf_12,7_Hals4": opt_B(thE, 6.35, 2.0, 14.0, 9.0, 7.6),
                          "kopf_16_Hals5": opt_B(thE, 8.0, 2.5, 15.0, 11.0, 9.2), "kopf_18_Hals5": opt_B(thE, 9.0, 2.5, 17.0, 12.0, 10.2), "kopf_20_Hals6": opt_B(thE, 10.0, 3.0, 16.0, 13.0, 11.2),
                          "wagen_12,7_Hals6_v12-Bolzen": opt_B(thC, 6.35, 3.0, 19.0, 9.0, 7.6), "wagen_16_Hals5": opt_B(thC, 8.0, 2.5, 25.0, 11.0, 9.0)}
    o["C_kreuzgelenk"] = opt_C(K)
    m, com = SCEN["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"]; m0, c0 = D.M_EFF, D.COM.copy(); o["E_gewichtsausgleich"] = opt_E(K, m, com); D.M_EFF, D.COM = m0, c0
    save(o); return o
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "optionen":
    o = optionen(); print(json.dumps({k: o[k] for k in ("B_geschlossen", "C_kreuzgelenk", "E_gewichtsausgleich")}, indent=1, ensure_ascii=False))

# ---------------------------------------------------------------- Option D: grosse Magnetgelenke (Topfsitz), Modell wie mag12 (linear, ohne Saettigung -> obere Abschaetzung)
def _epot(lift, Rb, rm, L, rsi, rso, bt, gap0, h, Br=1.33, mur=1000.0):
    from . import mag12 as MG
    sag = Rb - math.sqrt(Rb ** 2 - rsi ** 2); ztop = gap0 + sag; zc = gap0 + lift + Rb
    mag = lambda r, z: (r <= rm) & (z >= -L) & (z <= 0)
    steel = lambda r, z: ((r ** 2 + (z - zc) ** 2) <= Rb ** 2) | ((r >= rsi) & (r <= rso) & (z >= -L - bt) & (z <= ztop) & ((r ** 2 + (z - (gap0 + Rb)) ** 2) > Rb ** 2)) | ((r <= rso) & (z < -L) & (z >= -L - bt))
    S = MG.solve(mag, steel, Br=Br, h=h, rmax=max(20.0, 2.2 * rso), z0=-(L + bt + 10.0), z1=2 * Rb + 10.0, mur_s=mur); phi = S["phi"]; hm = h * 1e-3
    Rg, Zg = np.meshgrid(S["r"], S["z"], indexing="ij"); m = mag(Rg, Zg); Hz = np.zeros_like(phi); Hz[:, 1:-1] = -(phi[:, 2:] - phi[:, :-2]) / (2 * hm)
    return float(-0.5 * MG.MU0 * np.sum((Br / MG.MU0) * Hz * m * 2 * math.pi * Rg * 1e-3 * hm * hm))
def mag_pot(Rb, rm, L, rsi, rso, bt=2.0, gap0=0.2, lift=0.1, h=0.05, **kw):
    d = 0.05; return (_epot(lift + d, Rb, rm, L, rsi, rso, bt, gap0, h, **kw) - _epot(lift - d, Rb, rm, L, rsi, rso, bt, gap0, h, **kw)) / (2 * d * 1e-3)
def magnet():
    o = load(); res = {}
    for nm, (Rb, rm, L, rsi, rso, bt) in {"Kugel 12,7 - Scheibe 10 x 6 im Topf D 16": (6.35, 5.0, 6.0, 5.2, 8.0, 2.0), "Kugel 16 - Scheibe 12 x 8 im Topf D 20": (8.0, 6.0, 8.0, 6.3, 10.0, 2.5),
                                        "Kugel 19,05 - Scheibe 15 x 8 im Topf D 24": (9.525, 7.5, 8.0, 7.8, 12.0, 3.0), "Kugel 25,4 - Scheibe 20 x 10 im Topf D 32": (12.7, 10.0, 10.0, 10.3, 16.0, 4.0)}.items():
        F = mag_pot(Rb, rm, L, rsi, rso, bt); mk = 4 / 3 * math.pi * Rb ** 3 * 7.85e-3; mp = (math.pi * rso ** 2 * (L + bt + 3.0) - math.pi * rm ** 2 * L) * 7.85e-3 + math.pi * rm ** 2 * L * 7.5e-3
        res[nm] = dict(modell_N=round(F, 1), erwartet_N=round(F * 0.75 * 0.93, 1), kugel_g=round(mk, 1), topf_magnet_g=round(mp, 1)); print(nm, res[nm], flush=True)
    res["hinweis"] = "erwartet = Modell x 0,75 (Pruefrechnung gegen Katalogwert, ohne Saettigung) x 0,93 (N45SH bei 80 Grad C)"
    o["D_magnet_gross"] = res; save(o); return res
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "magnet": magnet()

# ---------------------------------------------------------------- Riemen und Motor NEMA 17 60 mm
MOT60 = dict(T=0.83, I=2.0, L=3.3e-3, J=120e-7, m=0.50)
BELTS = {  # EA = spez. Federrate c_spez [N], F_zul [N], Teilung mm, Zaehne der Antriebsscheibe, kg/m, Quelle
    "GT2 9 mm, Glasfaser (Stand v12)": dict(EA=1400.0 * 9, Fzul=None, p=2.0, z=20, m=0.012, src="EA angenommen (1400 N je mm Breite)"),
    "GT2 12 mm, Glasfaser": dict(EA=1400.0 * 12, Fzul=None, p=2.0, z=20, m=0.016, src="EA angenommen"),
    "BRECO AT3 10 mm, Stahlcord": dict(EA=0.10e6, Fzul=400.0, p=3.0, z=22, m=0.022, src="BRECOclassic AT3 (M): c_spez 10,0e4 N, F_Tzul 400 N, z_min 22"),
    "BRECO AT3 20 mm, Stahlcord": dict(EA=0.20e6, Fzul=800.0, p=3.0, z=22, m=0.044, src="BRECOclassic AT3 (M): c_spez 20,0e4 N, F_Tzul 800 N, z_min 22"),
    "BRECO AT5 10 mm, Stahlcord (E)": dict(EA=0.175e6, Fzul=700.0, p=5.0, z=15, m=0.033, src="BRECO AT5 (M): c_spez 0,175e6 N, F_Tzul 700 N, z_min 15 (E-Zugtraeger)"),
    "BRECO AT5 16 mm, Stahlcord (E)": dict(EA=0.28e6, Fzul=1120.0, p=5.0, z=15, m=0.052, src="BRECO AT5 (M): c_spez 0,280e6 N, F_Tzul 1120 N"),
    "BRECO ATL5 16 mm, Stahlcord (E)": dict(EA=0.33e6, Fzul=1300.0, p=5.0, z=25, m=0.059, src="BRECO ATL5 (M): c_spez 0,33e6 N, F_Tzul 1300 N, z_min 25")}
def freq(hx, pts, zm, zi, EA, r, m_eff, m_car, T_hold, k_extra=None):
    """Erste Eigenfrequenz des Kopfes: Riemen (beide Truemer) in Reihe mit der magnetischen Steifigkeit des Schrittmotors (50 x Haltemoment je rad) und optional weiteren Federn (N/m)."""
    f = []; km = 50.0 * T_hold / r ** 2
    for p in pts:
        J, Hh = D.jac(hx, p); q = np.asarray(hx.ik(p, np.eye(3))["zc"]); Lb = (zm - zi) * 1e-3
        kb = np.array([EA / (max(zm - qi, 30.0) * 1e-3) + EA / (max(qi - zi, 30.0) * 1e-3 + Lb) for qi in q]); kc = 1.0 / (1.0 / kb + 1.0 / km + (1.0 / k_extra if k_extra else 0.0))
        Kk = J.T @ np.diag(kc) @ J; Mm = m_eff * np.eye(3) + J.T @ (m_car * np.eye(6)) @ J
        f.append(math.sqrt(np.linalg.eigvals(np.linalg.solve(Mm, Kk)).real.min()) / (2 * math.pi))
    return f, km
def riemen():
    from . import frame12 as F
    M, hx = D.setup(); o = load(); pts = D.grid(210.0); pre = []; m0, c0, mc0 = D.M_EFF, D.COM.copy(), D.M_CAR
    for p in pts:
        J, Hh = D.jac(hx, p); k, u, B, c, Ai = D.state(hx, p); pre.append((J, Hh, Ai, u[:, 2]))
    tab = []
    for nm, b in BELTS.items():
        r = b["z"] * b["p"] / (2 * math.pi) * 1e-3; teq = b["z"] * b["p"] / 2.0; mcar = mc0 - 0.040 + b["m"] * 2.9
        row = dict(riemen=nm, quelle=b["src"], EA_kN=round(b["EA"] / 1e3, 1), Fzul_N=b["Fzul"], scheibe=f"{b['z']} Z, d0 {2 * r * 1e3:.1f}", mm_je_U=b["z"] * b["p"], aufloesung_um=round(b["z"] * b["p"] / 3200 * 1e3, 1))
        for tag, m_eff in (("v12", SCEN["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"][0]), ("leicht", SCEN["leichter Kopf (Platte 0,20 kg, Traeger 0,10 kg)"][0])):
            fb, km = freq(hx, pts, F.Z_DRIVE, F.Z_IDLER, b["EA"], r, m_eff, mcar, 1e9); fm, km = freq(hx, pts, F.Z_DRIVE, F.Z_IDLER, b["EA"], r, m_eff, mcar, MOT60["T"])
            row[f"f_nur_riemen_{tag}"] = (round(min(fb), 1), round(max(fb), 1)); row[f"f_mit_motor_{tag}"] = (round(min(fm), 1), round(max(fm), 1)); row[f"a_sinnvoll_{tag}"] = (round(2.9 * min(fm) ** 2, -2), round(2.9 * max(fm) ** 2, -2))
        row["k_motor_N_mm"] = round(km / 1e3, 0)
        D.M_EFF = SCEN["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"][0]; D.M_CAR = mcar
        row["a_max_motor"] = round(D.amax(hx, pre, MOT60, teq), -2); row["v_bei_a10000"] = round(D.vmax(hx, pre, MOT60, teq, 10000.0), -1); row["v_bei_a20000"] = round(D.vmax(hx, pre, MOT60, teq, 20000.0), -1)
        # groesste Riemenkraft (Wagen + Armkraft + Reibung) bei 10 m/s2
        Fmax = 0.0
        for (J, Hh, Ai, uz) in pre:
            for d in D.DIRS:
                for sg in (1.0, -1.0):
                    q1 = J @ d; f = Ai @ np.r_[D.M_EFF * (d * 10.0 * sg + np.array([0, 0, G])), 0, 0, 0]; Fmax = max(Fmax, float(np.abs(mcar * (q1 * 10.0 * sg + G) + f * uz + D.F_FRIC).max()))
        row["F_riemen_max_a10_N"] = round(Fmax, 1); tab.append(row); print(row, flush=True)
    D.M_EFF, D.COM, D.M_CAR = m0, c0, mc0; o["riemen"] = tab; o["riemen_geometrie"] = dict(Z_DRIVE=F.Z_DRIVE, Z_IDLER=F.Z_IDLER); save(o); return tab
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "riemen": riemen()

# ---------------------------------------------------------------- Kraftpruefung des ganzen Druckers (Handrechnungen, Lasten aus gelenk())
def audit():
    o = load(); L = o["lasten"]["v12 (Alu-Platte, Alu-Traeger, INDX 345 g lt. Bondtech)"]; Fz5, Fd5 = L["a5"][0], -L["a5"][1]; Fz10, Fd10 = L["a10"][0], -L["a10"][1]; W = o["winkel"]; thE = max(W["kopf_max"])
    R = []
    def row(st, last, trag, s, urt, bem): R.append(dict(stelle=st, last=last, tragfaehigkeit=trag, sicherheit=s, urteil=urt, bemerkung=bem))
    row("Magnetgelenk v12 (Ring 10 x 3 x 5)", f"Zug {L['ruhe_geneigt'][0]:.0f} N in Ruhe, {Fz5:.0f} N bei 5 m/s²", "ca. 7 N (gerechnet)", f"{7.2 / Fz5:.2f}", "NICHT TRAGFÄHIG", "hält nicht einmal das Kopfgewicht am Bettrand / bei geneigtem Kopf → Gelenkoption B oder C")
    # Kugelbolzen
    e = 9.0; Wb = math.pi * 6.0 ** 3 / 32; Mq = Fz10 * math.sin(math.radians(thE)) * e; row("Kugelbolzen Kopf, Hals D 6 (Biegung)", f"{Fz10:.0f} N unter {thE:.0f}°, Hebel {e:.0f} → {Mq:.0f} Nmm", f"{Wb:.1f} mm³ x 400 N/mm² = {Wb * 400:.0f} Nmm", f"{Wb * 400 / Mq:.0f}", "in Ordnung", "auch mit Hals D 5 / D 4 noch Sicherheit > 8")
    Fv = 2 * Mq / (11.2 / 4) + Fz10; row("Kugelbolzen M5 in der Alu-Platte (7075)", f"Kippmoment {2 * Mq:.0f} Nmm (S 2) → Schraubenkraft >= {Fv:.0f} N", "M5 8.8 Vorspannung ca. 4000 N, Gewinde 8 tief in 7075", f"{4000 / Fv:.0f}", "in Ordnung", "mit Schraubensicherung mittelfest")
    row("Kugelbolzen M5 in Nylon (Einschmelzgewinde)", f"Schraubenkraft >= {Fv:.0f} N dauernd, 50 - 60 °C", "Auszug kurzzeitig ca. 1500 - 2500 N (Richtwert), dauernd warm <= 20 % = 300 - 500 N", "ca. 1", "KRITISCH", "Vorspannung kriecht weg → Bolzen lockert sich. Lösung: Durchgangsschraube mit Stützhülse und Mutter oder Einsatz mit Bund von der Gegenseite")
    # Arme
    I = math.pi * (10.0 ** 4 - 8.0 ** 4) / 64; Fk = math.pi ** 2 * 110000.0 * I / 570.0 ** 2; row("Arm CFK 10 x 8, Knicken", f"Druck {Fd10:.0f} N bei 10 m/s²", f"Euler {Fk:.0f} N (E 110 GPa, 570 lang)", f"{Fk / Fd10:.0f}", "in Ordnung", "")
    Ak = math.pi * 8.0 * 12.0; row("Arm: Klebung Zapfen 8 x 12 im Rohr", f"Zug {Fz10:.0f} N", f"{Ak:.0f} mm² x 5 N/mm² (Epoxid warm, vorsichtig) = {Ak * 5:.0f} N", f"{Ak * 5 / Fz10:.0f}", "in Ordnung", "Rohr innen anrauen, Klebespalt 0,1")
    # Wagen
    Mw = Fz10 * 0.090; row("Führungswagen MGN15H, Kippmoment", f"{Fz10:.0f} N x 90 mm Hebel = {Mw:.1f} Nm", "statisch ca. 57 Nm (HIWIN-Katalog, aus dem Gedächtnis - prüfen)", f"{57 / Mw:.0f}", "Festigkeit in Ordnung", "Kippsteifigkeit eines einzelnen Wagens bei 90 mm Hebel ist NICHT gerechnet (keine Herstellerwerte) - am Muster messen, sonst zweiter Wagen")
    Ia = 20.0 * 22.0 ** 3 / 12; da = Fz10 * 66.0 ** 3 / (3 * 71700.0 * Ia); row("Wagen-Ausleger 20 x 22, 66 lang (Biegung)", f"{Fz10:.0f} N", f"Durchbiegung {da * 1e3:.1f} µm → {Fz10 / da:.0f} N/mm", "-", "in Ordnung", "viel steifer als der Antrieb")
    # Riemen
    rb = {r["riemen"]: r for r in o["riemen"]}; g2 = rb["GT2 9 mm, Glasfaser (Stand v12)"]; a3 = rb["BRECO AT3 10 mm, Stahlcord"]
    row("Riemen GT2 9 mm (v12)", f"{g2['F_riemen_max_a10_N']:.0f} N bei 10 m/s²", "Festigkeit reicht; Dehnsteifigkeit nur ca. 12,6 kN (angenommen)", "-", "ZU WEICH", f"erste Eigenfrequenz {g2['f_mit_motor_v12'][0]:.0f} - {g2['f_mit_motor_v12'][1]:.0f} Hz → AT3 10 mm Stahlcord")
    row("Riemen BRECO AT3 10 mm Stahlcord", f"{a3['F_riemen_max_a10_N']:.0f} N bei 10 m/s²", "F_Tzul 400 N, c_spez 100 kN", f"{400 / a3['F_riemen_max_a10_N']:.0f}", "in Ordnung", f"erste Eigenfrequenz {a3['f_mit_motor_v12'][0]:.0f} - {a3['f_mit_motor_v12'][1]:.0f} Hz; PU-Riemen nur bis 80 °C")
    row("Motorwelle NEMA 17 (Riemenvorspannung)", "2 x 60 ... 80 N Vorspannung = 120 ... 160 N quer", "Motorlager allein ca. 28 N bei 20 mm (typ. Datenblattwert - prüfen)", "< 1 ohne Gegenlager", "in Ordnung MIT Gegenlager", "die zweischnittige Lagerung aus v12 ist Pflicht; Riemenscheibe 22 Z braucht 21 mm Teilkreis - Platz im Antriebsbock prüfen")
    row("Motor NEMA 17, 60 mm (0,83 Nm), 48 V", "Beschleunigung bis Schrittverlust (Sicherheit 2)", f"GT2 20 Z: {g2['a_max_motor']:.0f} mm/s²; AT3 22 Z: {a3['a_max_motor']:.0f} mm/s²", "2", "in Ordnung", "mit Stahlcord-Riemen wird die magnetische Steifigkeit des Schrittmotors zur weichsten Feder (AT3 22 Z: 376 N/mm)")
    # Kopf
    row("Kopf Alu / Alu (v12)", "Eigenfrequenz bei starren Armen", "170 Hz (FE)", "-", "in Ordnung, aber 0,83 kg", "")
    row("Kopf komplett PA12 SLS (auch verrippt)", "Eigenfrequenz bei starren Armen", "28 - 35 Hz (FE), warm ca. 25 Hz", "-", "ZU WEICH", "nur als Funktionsmuster bei kleiner Beschleunigung")
    # Werkzeugwechsel
    row("Werkzeugwechsel am Dock", f"je 1 N am Werkzeug bis {L['je_N_dock']:.2f} N Gelenkzug; 20 N → {L['dock_F20'][0]:.0f} N", "Kräfte beim Greifen / Lösen von Bondtech nicht angegeben", "?", "OFFEN", "am Tisch messen (INDX-Wägezelle); mit Gelenk B / C unkritisch")
    # Bett
    mb = 3.23 + 1.5 + 0.95 + 0.6 + 3.0; Fl = mb * (G + 1.0) * 0.6; T = Fl * 0.004 / (2 * math.pi * 0.9)
    row("Bett: Spindeln SFU1204, Motoren, Bremsen", f"bewegte Masse ca. {mb:.1f} kg (mit 3 kg Druckteil, geschätzt) → {Fl:.0f} N je Bein", f"Spindel > 4 kN; nötiges Moment {T:.3f} Nm, Rücktrieb {Fl * 0.004 * 0.85 / (2 * math.pi):.3f} Nm", "> 10", "in Ordnung", "Bremsen halten stromlos")
    Fs = (0.95 + 3.0) * G * math.sin(math.radians(15.0)); row("Federstahlblech auf 60 SmCo-Magneten, Bett 15° gekippt", f"Hangabtrieb {Fs:.0f} N", "60 x ca. 6 N x Reibung 0,2 = ca. 70 N (geschätzt)", f"{70 / Fs:.0f}", "in Ordnung", "zusätzlich Anschlagstifte vorsehen (Formschluss)")
    # Waerme
    dT = 35.0; de = (23.0 - 11.5) * 1e-6 * dT; EAs, EAa, EIa, ex = 210000.0 * 150.0, 70000.0 * 700.0, 70000.0 * 1.0e5, 25.0; Fb = de / (1 / EAs + 1 / EAa + ex ** 2 / EIa); kap = Fb * ex / EIa
    row("Türme: Stahlschiene auf Alu-Profil in der warmen Kammer", f"Dehnungsunterschied {de * 1e6:.0f} µm/m bei +{dT:.0f} K → Zwangskraft ca. {Fb:.0f} N", f"Verkrümmung: {kap * 415 ** 2 / 8:.2f} mm je Feld 415, {kap * 1200 ** 2 / 8:.1f} mm frei über 1200", "-", "PRÜFEN", "Bimetall-Effekt (bekannt von Voron): Gegenschiene / Stahlband auf der Rückseite des Turmprofils oder warm kalibrieren")
    row("INDX in der Kammer", "Kammer bis 60 °C (Auslegung v2: Sollwert 50 - 55)", "Bondtech: Umgebung höchstens 60 °C", "-", "GRENZE", "Kammerregelung auf 55 °C begrenzen; PU-Riemen bis 80 °C")
    row("Filamentbox / Kippen des Druckers, Tür", "-", "-", "-", "NICHT GEPRÜFT", "Massen der Baugruppen sind im Modell nicht hinterlegt")
    o["audit"] = R; save(o); return R
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "audit":
    for r in audit(): print(r["stelle"], "|", r["last"], "|", r["tragfaehigkeit"], "| S", r["sicherheit"], "|", r["urteil"])

# ---------------------------------------------------------------- Huelle des armseitigen Gelenkteils gegen die Gelenkplatte (Oberseite 10 unter der Kugelmitte)
def plate_clear(K, circles):
    """circles: [(z entlang der Armachse ab Kugelmitte, Radius)].  Kleinster Abstand zur Plattenoberseite ueber alle Lagen (negativ = Kollision)."""
    cz = K["uE"][:, :, 2].ravel(); sn = np.sqrt(np.clip(1 - cz ** 2, 0, 1)); return float(min((z * cz - r * sn).min() for z, r in circles) + 10.0)
def huelle():
    K = kin(); o = load(); Rb = 8.0; g = math.radians(15.0)
    env = {"v12 Pfanne D 16": [(3.85, 6.6), (5.25, 8.0), (16.0, 8.0)],
           "A Bund D 40 bei 30": [(30.0, 21.5), (5.25, 8.0)],
           "B Kugel 16, Haltering D 25": [(-Rb * math.sin(g) - 1.5, Rb * math.cos(g) + 1.5), (-0.6, Rb + 4.5), (4.5, Rb + 4.5), (13.4, Rb + 2.7)],
           "B Kugel 16, schlanker Haltering D 22": [(-Rb * math.sin(g) - 1.5, Rb * math.cos(g) + 1.5), (-0.6, Rb + 3.0), (4.5, Rb + 3.0), (13.4, Rb + 1.8)],
           "B Kugel 12,7 Hals 4, Haltering D 19": [(-6.35 * math.sin(math.radians(14)) - 1.5, 6.35 * math.cos(math.radians(14)) + 1.5), (-0.6, 9.5), (4.5, 9.5), (11.0, 8.2)],
           "C Kreuzgelenk, Armgabel 14 breit": [(-3.0, 7.5), (14.0, 7.5)],
           "D Topf D 24 an Kugel 19": [(5.5, 12.0), (20.0, 12.0)]}
    cz = K["uE"][:, :, 2]; o["huelle_platte"] = dict(arm_flachster_winkel_zur_platte_grad=round(90.0 - float(np.degrees(np.arccos(cz.min()))), 1), abstand_mm={k: round(plate_clear(K, v), 1) for k, v in env.items()})
    save(o); return o["huelle_platte"]
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "huelle": print(json.dumps(huelle(), indent=1, ensure_ascii=False))

# ---------------------------------------------------------------- Nachtrag 01.12. (2): Nachbargelenke am Kopf, Bettgelenke, Riemen 1,5 mm Teilung
def nachbar():
    """Kleinster Abstand der armseitigen Gelenkkoerper benachbarter Kopfgelenke (Kapsel um die Armachse: z0 ... z1 ab Kugelmitte, Radius r) und Gelenk gegen Nachbar-Armrohr (r 5)."""
    K = kin(); o = load(); EJ = np.array([[K["M"].EFF_J[j][0], K["M"].EFF_J[j][1], 0.0] for j in range(6)]); U = K["uE"]; res = {}
    for nm, (z0, z1, r) in {"B Kugel 16 (Gehaeuse D 22)": (-3.6, 14.0, 11.0), "B Kugel 12,7 / Hals 4 (D 19)": (-3.1, 12.0, 9.5), "C Kreuzgelenk (Gabel + Drehlager)": (-4.5, 27.0, 8.6), "v12 Pfanne": (3.85, 16.0, 8.0)}.items():
        dg = dr = 9e9
        for i in range(U.shape[0]):
            for j in range(6):
                for l in range(j + 1, 6):
                    a0, a1 = EJ[j] + z0 * U[i, j], EJ[j] + z1 * U[i, j]; b0, b1 = EJ[l] + z0 * U[i, l], EJ[l] + z1 * U[i, l]
                    if np.linalg.norm(EJ[j] - EJ[l]) > 60: continue
                    dg = min(dg, _dseg(a0, a1, b0, b1) - 2 * r); dr = min(dr, _dseg(a0, a1, b1, EJ[l] + 120 * U[i, l]) - r - 5.0, _dseg(b0, b1, a1, EJ[j] + 120 * U[i, j]) - r - 5.0)
        res[nm] = dict(gelenk_gelenk=round(dg, 1), gelenk_rohr=round(dr, 1))
    o["nachbar_kopf"] = res; save(o); return res
def bett(m_bed=9.3, zc=-40.0):
    """Bettgelenke (3-PRS): Strebe 60 mit Drehgelenk am Schlitten und Winkelgelenk DIN 71802 CS 13 am Bettstern.  Querwinkel am Kugelzapfen, Strebenneigung, Kraefte."""
    from v7 import cad7 as C7; from . import bed12 as B, frame12 as F
    M = C7.M; RZ = C7.RZ; o = load(); quer = []; lean = []; ax = []; tg = []; hub = []
    for tilt in (0.0, 2.5, 5.0, 7.5, 10.0, 12.5, 15.0):
        for az in (range(0, 360, 10) if tilt else (0,)):
            bd = C7.BED.solve(float(az), tilt, 0.0); Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; E = []; S_ = []; T = []
            for i, n in enumerate("ABC"):
                R, _ = F.tower_frame(n); zh = float(bd["zh"][i]); S = RZ @ bd["S"][i]; ph = F.tw(n, (0, B.Y_HNG, zh)); e = (S - ph) / np.linalg.norm(S - ph)
                tb = Rb @ np.array([-math.sin(math.radians(M.TOW_ANG[i])), math.cos(math.radians(M.TOW_ANG[i])), 0.0]); tb = RZ @ (RZ.T @ tb) if False else tb
                tb = Rb @ (RZ.T @ np.array([0, 0, 0]) + np.array([-math.sin(math.radians(M.TOW_ANG[i])), math.cos(math.radians(M.TOW_ANG[i])), 0.0]))
                quer.append(math.degrees(math.asin(min(1.0, abs(float(e @ tb)))))); lean.append(ang(e, np.array([0, 0, 1.0]))); E.append(e); S_.append(S); T.append(R[:, 0]); hub.append(float(bd["q"][i]))
            c = pb + Rb @ np.array([0, 0, zc]); A6 = np.zeros((6, 6))
            for i in range(3): A6[:3, i] = E[i]; A6[3:, i] = np.cross(S_[i] - c, E[i]); A6[:3, 3 + i] = T[i]; A6[3:, 3 + i] = np.cross(S_[i] - c, T[i])
            x = np.linalg.solve(A6, np.r_[0, 0, m_bed * (G + 1.0), 0, 0, 0]); ax += list(x[:3]); tg += list(np.abs(x[3:]))
    res = dict(querwinkel_max_grad=round(max(quer), 2), strebe_zur_senkrechten_grad=(round(min(lean), 1), round(max(lean), 1)), hub_mm=(round(min(hub), 1), round(max(hub), 1)),
               strebe_druck_N=(round(min(ax), 1), round(max(ax), 1)), tangentialkraft_max_N=round(max(tg), 1), masse_kg=m_bed,
               din71802_cs13=dict(schwenkwinkel_zul=15.0, schwenkwinkel_ohne_buegel=18.0, F_zul_stat_N=1211, F_zul_dyn_N=881))
    o["bettgelenke"] = res; save(o); return res
BELTS.update({
    "Gates 1.5GT 9 mm, Glasfaser (RF)": dict(EA=1400.0 * 9, Fzul=None, p=1.5, z=26, m=0.010, src="LL-1.5GT-9 RF; EA wie 2GT angenommen (kein Datenblattwert)"),
    "Gates 1.5GT 12 mm, Glasfaser (RF)": dict(EA=1400.0 * 12, Fzul=None, p=1.5, z=26, m=0.013, src="LL-1.5GT-12 RF; EA wie 2GT angenommen"),
    "1.5GT 15 mm, Glasfaser": dict(EA=1400.0 * 15, Fzul=None, p=1.5, z=26, m=0.016, src="15 mm nur von Drittanbietern gelistet; EA angenommen"),
    "2 x 1.5GT 12 mm nebeneinander": dict(EA=1400.0 * 24, Fzul=None, p=1.5, z=26, m=0.026, src="zwei Riemen je Wagen; EA angenommen")})
if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "nachtrag":
    print(json.dumps(bett(), indent=1)); print(json.dumps(nachbar(), indent=1, ensure_ascii=False)); riemen()
