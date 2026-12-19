"""D5X-TC v13c - kleinster Kegel um alle Armrichtungen je Gelenk (Kopf / Wagen) ueber alle 5677 Lagen.
Ergebnis: noetiger Schwenkwinkel bei bester Bolzenrichtung -> Anforderung an Kauf-Kugelgelenke.   python3 -m v12.kegel13c"""
import os, json, math
import numpy as np
from scipy.optimize import minimize
from . import kraft12 as KR
OUT = os.path.join(os.path.dirname(__file__), "out")
def cone(U, a0):
    U = U / np.linalg.norm(U, axis=1)[:, None]
    def f(p):
        a = np.array([math.sin(p[0]) * math.cos(p[1]), math.sin(p[0]) * math.sin(p[1]), math.cos(p[0])])
        return float(np.degrees(np.arccos(np.clip(U @ a, -1, 1))).max())
    a0 = a0 / np.linalg.norm(a0); p0 = [math.acos(a0[2]), math.atan2(a0[1], a0[0])]
    best = None
    for d in ((0, 0), (0.15, 0), (-0.15, 0), (0, 0.15), (0, -0.15)):
        r = minimize(f, np.add(p0, d), method="Nelder-Mead", options=dict(xatol=1e-6, fatol=1e-5, maxiter=4000))
        if best is None or r.fun < best.fun: best = r
    p = best.x; a = np.array([math.sin(p[0]) * math.cos(p[1]), math.sin(p[0]) * math.sin(p[1]), math.cos(p[0])])
    return a, best.fun
if __name__ == "__main__":
    K = KR.kin(); res = {"lagen": int(len(K["P"]))}
    for where, U, ax in (("kopf", K["uE"], K["axE"]), ("wagen", K["uC"], K["axC"])):
        rows = []
        for j in range(6):
            Uj = U[:, j, :]; ist = float(np.degrees(np.arccos(np.clip(Uj @ ax[j], -1, 1))).max())
            mean = Uj.mean(axis=0); a, th = cone(Uj, mean)
            # nur Drucklagen (ohne Andocken)
            sel = K["kind"] != "dock"; a2, th2 = cone(Uj[sel], mean)
            rows.append(dict(arm=j, ist_achse_grad=round(ist, 1), best_grad=round(th, 1), best_ohne_dock_grad=round(th2, 1),
                             best_achse=[round(float(x), 4) for x in a], drehung_zur_ist_grad=round(KR.ang(a, ax[j]), 1)))
        res[where] = rows
        print(where, [(r["ist_achse_grad"], r["best_grad"], r["best_ohne_dock_grad"], r["drehung_zur_ist_grad"]) for r in rows])
    json.dump(res, open(os.path.join(OUT, "kegel13c.json"), "w"), indent=1)

def sweep(T_list=(0, 10, 15, 20, 25, 30, 35)):
    """Noetiger Schwenkwinkel (beste Bolzenrichtung) abhaengig von der groessten Kopfneigung; Andocklagen immer dabei."""
    from v5.kin5 import rot_tilt
    from . import kin12
    K = KR.kin(); hx = K["hx"]; P0 = KR.poses(); out = []
    for T in T_list:
        uE = []; uC = []; kd = []
        for (tcp, R, k) in P0:
            if k == "neigung":
                continue
            Rs = [R]
            if k == "druck":
                rr = math.hypot(tcp[0], tcp[1]); s = min(kin12.spec(rr), T)
                if s > 0: Rs += [rot_tilt(az, s) for az in range(0, 360, 30)]
            for Rm in Rs:
                q = hx.ik(tcp, Rm); A = np.array([np.asarray(q["arm"][j], float) for j in range(6)]); A /= np.linalg.norm(A, axis=1)[:, None]
                uE.append((Rm.T @ A.T).T); uC.append(A); kd.append(k)
        uE = np.array(uE); uC = np.array(uC); kd = np.array(kd)
        row = dict(kopfneigung_max=T, lagen=len(kd))
        for where, U in (("kopf", uE), ("wagen", uC)):
            th = [cone(U[:, j, :], U[:, j, :].mean(axis=0))[1] for j in range(6)]
            th2 = [cone(U[kd != "dock", j, :], U[kd != "dock", j, :].mean(axis=0))[1] for j in range(6)]
            row[where] = round(max(th), 1); row[where + "_ohne_dock"] = round(max(th2), 1)
        print(row); out.append(row)
    return out

# ---------------------------------------------------------------- Gelenkkopf (Bolzen durch die Kugel): Band statt Kegel
def sph(p): return np.array([math.sin(p[0]) * math.cos(p[1]), math.sin(p[0]) * math.sin(p[1]), math.cos(p[0])])
def band(U, starts=24, seed=1):
    """Kleinste Bandbreite: Bolzenachse p so, dass max |asin(u.p)| minimal (Arm darf sich frei um den Bolzen drehen, Kippen +-beta)."""
    U = U / np.linalg.norm(U, axis=1)[:, None]
    f = lambda q: float(np.degrees(np.arcsin(np.clip(np.abs(U @ sph(q)), 0, 1))).max())
    rng = np.random.default_rng(seed); best = None
    for k in range(starts):
        q0 = [math.acos(rng.uniform(-1, 1)), rng.uniform(-math.pi, math.pi)]
        r = minimize(f, q0, method="Nelder-Mead", options=dict(xatol=1e-7, fatol=1e-6, maxiter=4000))
        if best is None or r.fun < best.fun: best = r
    return sph(best.x), best.fun

# ---------------------------------------------------------------- Lagen v13: v12-Lagen (Kopfneigung nach Soll, Docks) + Bett geneigt bis 30 Grad, Kopf senkrecht im Raum
def dirs13(T_head=None, bed_tilts=(10.0, 20.0, 30.0), heights=(0.3, 150.0)):
    from v5.kin5 import rot_tilt, Bed3PRS
    from . import kin12
    K = KR.kin(); hx = K["hx"]; M = K["M"]; uE = []; uC = []; kd = []
    def add(tcp, Rm, k):
        try: q = hx.ik(tcp, Rm)
        except Exception: return False
        if q is None or not np.all(np.isfinite(q["zc"])): return False
        A = np.array([np.asarray(q["arm"][j], float) for j in range(6)]); A /= np.linalg.norm(A, axis=1)[:, None]
        uE.append((Rm.T @ A.T).T); uC.append(A); kd.append(k); return True
    for (tcp, R, k) in KR.poses():
        if k == "neigung": continue
        add(tcp, R, k)
        if k == "druck":
            rr = math.hypot(tcp[0], tcp[1]); s = kin12.spec(rr) if T_head is None else min(kin12.spec(rr), T_head)
            if s > 0:
                for az in range(0, 360, 30): add(tcp, rot_tilt(az, s), "neigung")
    bed = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=M.BED_RS, zs=M.BED_ZS, rr=262.0, ls=90.0); fail = 0
    for tilt in bed_tilts:
        for az in range(0, 360, 20):
            bd = bed.solve(float(az), tilt, 0.0); R = bd["R"]
            for r in (0.0, 105.0, 160.0, 210.0):
                for ph in (range(0, 360, 30) if r else (0,)):
                    for zz in heights:
                        p = bd["p"] + R @ np.array([r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)), zz])
                        if not add(p, np.eye(3), f"bett{tilt:.0f}"): fail += 1
    return np.array(uE), np.array(uC), np.array(kd), fail
def bedarf(uE, uC, kd):
    out = {}
    groups = {"alle": np.ones(len(kd), bool), "ohne_bett": ~np.char.startswith(kd.astype(str), "bett"), "ohne_dock": kd != "dock",
              "nur_bett_kopf_senkrecht": np.char.startswith(kd.astype(str), "bett") | (kd == "druck")}
    for g, sel in groups.items():
        row = {}
        for where, U in (("kopf", uE), ("wagen", uC)):
            row[where + "_kegel"] = round(max(cone(U[sel, j, :], U[sel, j, :].mean(axis=0))[1] for j in range(6)), 1)
            row[where + "_band"] = round(max(band(U[sel, j, :], starts=10)[1] for j in range(6)), 1)
        out[g] = row; print(g, int(sel.sum()), row, flush=True)
    return out

# ---------------------------------------------------------------- Gelenkkoepfe an beiden Armenden: Armdrehung koppelt die beiden Kippwinkel
def coupled(uE_w, uC, RE, pE, pC, betas=np.arange(20.0, 60.01, 0.1)):
    """uE_w: Armrichtung (Welt) je Lage, RE: Kopfdrehung je Lage, pE: Bolzen im Kopfsystem, pC: Bolzen Welt.  Bohrungen beider Gelenkkoepfe im Arm um delta verdreht (frei waehlbar).
    Rueckgabe: kleinstes beta (Kipp je Seite), bei dem fuer jede Lage eine Armdrehung existiert, und bestes delta."""
    s = uE_w / np.linalg.norm(uE_w, axis=1)[:, None]; pw = np.einsum("nij,j->ni", RE, pE)
    def proj(p):
        b = p - (np.sum(p * s, axis=1))[:, None] * s; return b / np.linalg.norm(b, axis=1)[:, None]
    bE = proj(pw); bC = proj(np.broadcast_to(pC, s.shape))
    mE = np.degrees(np.arcsin(np.clip(np.abs(np.sum(pw * s, axis=1)), 0, 1))); mC = np.degrees(np.arcsin(np.clip(np.abs(s @ pC), 0, 1)))
    gam = np.degrees(np.arctan2(np.sum(np.cross(bE, bC) * s, axis=1), np.sum(bE * bC, axis=1)))
    best = (99.0, 0.0)
    for d in np.arange(0.0, 180.0, 1.0):
        g = (gam - d + 90.0) % 180.0 - 90.0
        for b in betas:
            if b < max(mE.max(), mC.max()): continue
            cb = math.cos(math.radians(b))
            wE = np.degrees(np.arccos(np.clip(cb / np.cos(np.radians(mE)), -1, 1))); wC = np.degrees(np.arccos(np.clip(cb / np.cos(np.radians(mC)), -1, 1)))
            if np.all(wE + wC >= np.abs(g)):
                if b < best[0]: best = (float(b), float(d))
                break
    return dict(beta=round(best[0], 1), delta=best[1], mE=round(float(mE.max()), 1), mC=round(float(mC.max()), 1))

def poses13(T_head=None, bed_tilts=(10.0, 20.0, 30.0), heights=(0.3, 150.0)):
    """Lagenliste (tcp, R, Art) in derselben Reihenfolge wie dirs13 (ohne die nicht erreichbaren)."""
    from v5.kin5 import rot_tilt, Bed3PRS
    from . import kin12
    K = KR.kin(); hx = K["hx"]; M = K["M"]; out = []
    def add(tcp, Rm, k):
        try: q = hx.ik(tcp, Rm)
        except Exception: return
        if q is None or not np.all(np.isfinite(q["zc"])): return
        out.append((tcp, Rm, k))
    for (tcp, R, k) in KR.poses():
        if k == "neigung": continue
        add(tcp, R, k)
        if k == "druck":
            rr = math.hypot(tcp[0], tcp[1]); s = kin12.spec(rr) if T_head is None else min(kin12.spec(rr), T_head)
            if s > 0:
                for az in range(0, 360, 30): add(tcp, rot_tilt(az, s), "neigung")
    bed = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=M.BED_RS, zs=M.BED_ZS, rr=262.0, ls=90.0)
    for tilt in bed_tilts:
        for az in range(0, 360, 20):
            bd = bed.solve(float(az), tilt, 0.0); R = bd["R"]
            for r in (0.0, 105.0, 160.0, 210.0):
                for ph in (range(0, 360, 30) if r else (0,)):
                    for zz in heights: add(bd["p"] + R @ np.array([r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)), zz]), np.eye(3), f"bett{tilt:.0f}")
    return out
