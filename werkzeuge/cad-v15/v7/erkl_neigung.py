"""Erklaerung: was begrenzt die Kopfneigung am vorderen Bettrand?  v6-Lage der Docks (y -246,5) gegen v7 (y -336,5).  Ausgabe JSON fuer die Skizze."""
import sys, os, json, math, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v5 import machine5 as M
d, L = float(sys.argv[1]), float(sys.argv[2])
M.PX, M.PY = 235.0, 254.0; M.ARM_L = L; M.X_ROW = -246.5 - d; M.Z_TIP = 520.0; M.BAR_X, M.BAR_Z = M.X_ROW - 58.0, M.Z_TIP + 70.0
be = M.bow_end()[0]; M.X_HOLD = M.X_ROW - be[0] - 120.0; M.Z_HOLD = 520.0; M.X_BAY = M.X_HOLD - 25.0; M.TUBE_L = 850.0
M.X_LANE, M.X_LANE_LOW = M.X_ROW - be[0] - 1.0, M.X_ROW - 88.8 - 11 - 14.0; M.Z_LANE0, M.Z_LANE_STEP, M.Z_LANE1 = 510.0, 780.0, 1160.0; M.ZC_MAX = 1500.0; M.Z_CEIL = 1544.0
from v5 import study5 as S
from v5.kin5 import rot_tilt
hx = S.hexa(); sA, sB, sR = S.static_env()
names_m = [f"Arm {n}" if i % 2 == 0 else f"Gelenk {n}" for n in hx.names for i in (0, 1)] + ["Plattenrand"] * 5
out = dict(d=d, L=L, row=M.X_ROW, poses=[])
Pb, X0, info = S.parked_tube(3)
out["park"] = dict(tube=X0[::3, [0, 2]].round(1).tolist(), bow=np.array(Pb)[:, [0, 2]].round(1).tolist(), tip=[M.X_ROW, M.Z_TIP], bar=[M.BAR_X, M.BAR_Z], hold=[M.X_HOLD, M.Z_HOLD])
for z, t in ((400.0, 0.0), (400.0, 20.0), (0.0, 20.0), (250.0, 20.0)):
    tcp = np.array([-M.PX / 2, 0.0, z]); R = rot_tilt(180.0, t); kk = hx.ik(tcp, R)
    mA, mB, mR = S.moving_env(kk, tcp, R); D = S.segs_dist(mA, mB, sA, sB) - mR[:, None] - sR[None, :]
    i, j = np.unravel_index(np.argmin(D), D.shape)
    what = names_m[i] if i < len(names_m) else ("Kopfkoerper" if i < len(mA) - 7 else "eigener Fuehrungsbogen")
    # welches statische Teil: Hoehe / Lage des naechsten Punkts
    sm = (sA[j] + sB[j]) / 2
    bw = kk["Bw"]; top = kk["top"]
    PbA, ge, gt = S.bow_pts(tcp, R)
    out["poses"].append(dict(z=z, tilt=t, air=round(float(D[i, j]), 1), teil=what, stat=[round(float(v), 1) for v in sm], srad=float(sR[j]),
                             n_unter8=int((D.min(axis=1) < 8).sum()), tcp=[float(tcp[0]), float(tcp[2])], axis=[float(v) for v in (R @ np.array([0, 0, 1.0]))[[0, 2]]],
                             fingers=[[round(float(bw[k][0]), 1), round(float(bw[k][1]), 1), round(float(bw[k][2]), 1)] for k in range(6)],
                             tops=[[round(float(top[k][0]), 1), round(float(top[k][1]), 1), round(float(top[k][2]), 1)] for k in range(6)],
                             bow=np.array(PbA)[:, [0, 2]].round(1).tolist(), names=list(hx.names)))
    print(f"d {d:.0f} z {z:.0f} Neigung {t:.0f}: Luft {D[i, j]:6.1f}  {what} gegen statisch bei (y {sm[0]:.0f}, x {-sm[1]:.0f}, z {sm[2]:.0f}) r {sR[j]:.0f};  Teile < 8 mm: {int((D.min(axis=1) < 8).sum())}")
    worst = np.argsort(D.min(axis=1))[:4]
    print("     ", [(names_m[w] if w < len(names_m) else ("Kopf" if w < len(mA) - 7 else "Bogen"), round(float(D[w].min()), 1), [round(float(v)) for v in ((sA[D[w].argmin()] + sB[D[w].argmin()]) / 2)]) for w in worst])
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", f"erkl_{int(d)}.json"), "w"))
