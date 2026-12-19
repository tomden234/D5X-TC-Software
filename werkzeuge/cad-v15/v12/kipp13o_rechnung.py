import os, sys, math, json, numpy as np
os.environ.setdefault("D5X_VAR", "v12")
from v12 import delta13o as M, delta13m as M0, klein13k as Q
def Rt(az, t):
    a = np.array([math.cos(math.radians(az)), math.sin(math.radians(az)), 0.0]); th = math.radians(t); K = np.array([[0, -a[2], a[1]], [a[2], 0, -a[0]], [-a[1], a[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K
def cone(V):
    V = np.array(V); m = V.mean(0); m /= np.linalg.norm(m); return float(np.degrees(np.arccos(np.clip(V @ m, -1, 1))).max())
out = {}
for L in (float(M.L_ARM), 600.0):
    HX = M0.Hexa(tow=Q.M.TOW_ANG, center=(M.TC, 0.0), L=L, r_car=M.RT - M.C_OFF, p_car=M.P_ARM, h=M.H_J, B=M.kopf())
    for tilt in (10.0, 15.0, 20.0):
        res = {}; ck = [[] for _ in range(6)]; cw = [[] for _ in range(6)]; zc = []; dz = []
        for r in (0.0, 60.0, 105.0, 140.0, 175.0, 210.0):
            ok = True; thm = 0.0
            for z in (0.0, 250.0, 500.0):
                for ia in range(12 if r else 1):
                    p = (r * math.cos(2 * math.pi * ia / 12), r * math.sin(2 * math.pi * ia / 12), z)
                    for az in range(0, 360, 30):
                        R = Rt(az, tilt); q = HX.ik(p, R)
                        if q is None or not np.all(np.isfinite(q["zc"])) or np.max(q["theta"]) > 75.0: ok = False; continue
                        thm = max(thm, float(np.max(q["theta"])))
                        if r <= 105.0:
                            zc.append(q["zc"]); dz.append(max(abs(q["zc"][2 * i] - q["zc"][2 * i + 1]) for i in range(3)))
                            for j in range(6): v = q["top"][j] - q["Bw"][j]; v = v / np.linalg.norm(v); cw[j].append(v); ck[j].append(R.T @ v)
            res[r] = (ok, round(thm, 1))
        zc = np.array(zc); rmax = max([r for r, v in res.items() if v[0]] + [-1.0])
        o = dict(radius_voll=rmax, je_radius={str(int(r)): v for r, v in res.items()})
        if len(zc): o.update(bis_R105=dict(zc_min=round(float(zc.min()), 1), zc_max=round(float(zc.max()), 1), dz_paar_max=round(float(max(dz)), 1), kegel_kopf=round(max(cone(c) for c in ck), 1), kegel_wagen=round(max(cone(c) for c in cw), 1)))
        out[f"L{L:.0f}_kipp{tilt:.0f}"] = o; print(L, tilt, o, flush=True)
d = json.load(open(M.JS)); d["kipp"] = out; json.dump(d, open(M.JS, "w"), indent=1, ensure_ascii=False)
