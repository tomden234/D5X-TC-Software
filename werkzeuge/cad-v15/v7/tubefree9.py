"""v9: freie Schlaeuche ohne Trennbleche - wie oft und wo beruehrt der aktive Schlauch geparkte Schlaeuche / Boegen / Werkzeuge?  D5X_VAR=v9 python3 v7/tubefree9.py"""
import sys, os, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v7 import machine7 as P
M = P.patch_v5()
from v5 import study5 as S
from v5.kin5 import rot_tilt
hx = S.hexa(); Pb, X0, _ = S.parked_tube(0); y0 = M.tool_y(0)
NT = M.N_TOOLS; occ = [P.N_SLOTS - 1 - (k + (P.N_SLOTS - P.N_TOOLS) // 2) for k in range(P.N_TOOLS)]     # belegte Plaetze (v5-Index)
def parked(j): s = np.array([0, M.tool_y(j) - y0, 0]); return Pb + s, X0 + s
rows = []
xs = (-M.PX / 2, 0.0, M.PX / 2); ys = (-M.PY / 2, 0.0, M.PY / 2)
for x in xs:
    for y in ys:
        for z in (0.0, 250.0, 500.0):
            for tag, R in [("eben", np.eye(3))] + [(f"neig{az}", rot_tilt(az, min(S.spec(x, y), 20.0 if abs(x) > 1 or abs(y) > 1 else 35.0))) for az in (0, 90, 180, 270)]:
                air, kk = S.env_air(hx, (x, y, z), R)
                if air is None or air < 8.0: continue
                for k in (occ[0], occ[3], occ[4], occ[-1]):
                    Pa, X, info = S.active_tube((x, y, z), R, k)
                    dt, db, dw, zt = 1e9, 1e9, 1e9, None
                    for j in occ:
                        if j == k: continue
                        bp, tp = parked(j)
                        d = S.poly_seg_min(X[::2], tp[::2]) - 4.0
                        if d < dt:
                            dt = d
                        db = min(db, S.poly_seg_min(X[::2], bp) - 6.0)
                        dw = min(dw, S.poly_seg_min(X[::2], np.array([(M.X_ROW, M.tool_y(j), M.Z_TIP + 8), (M.X_ROW, M.tool_y(j), M.Z_TIP + M.TOOL_H)])) - 18.0)
                    rows.append(dict(tcp=(x, y, z), tag=tag, k=k, tube=float(dt), bow=float(db), tool=float(dw), rmin=float(info["rmin"]), arm=float(S.arms_vs_poly(kk, X[2:], S.R_TUBE)), zmax=float(X[:, 2].max()), ymax=float(np.abs(X[:, 1] - M.tool_y(k)).max())))
n = len(rows); T = np.array([r["tube"] for r in rows]); Bw = np.array([r["bow"] for r in rows]); W = np.array([r["tool"] for r in rows])
out = dict(n=n, tube_contact=int((T < 0).sum()), tube_lt8=int((T < 8).sum()), tube_min=float(T.min()), bow_min=float(Bw.min()), bow_contact=int((Bw < 0).sum()), tool_min=float(W.min()), tool_contact=int((W < 0).sum()),
           arm_min=min(r["arm"] for r in rows), rmin=min(r["rmin"] for r in rows), zmax=max(r["zmax"] for r in rows), side=max(r["ymax"] for r in rows),
           eben_contact=int(sum(1 for r in rows if r["tag"] == "eben" and r["tube"] < 0)), eben_n=int(sum(1 for r in rows if r["tag"] == "eben")))
print(out)
json.dump(dict(sum=out, rows=rows), open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"tubefree_{P.VAR}.json"), "w"))
