import math, sys, json, numpy as np
sys.path.insert(0, "/home/claude/d5x")
from v3.kin3 import Hexa, rot_tilt, min_cone
from v3.study_hexa import evaluate, poses
import v3.study_hexa as S
KW = dict(r_eff=65, p_eff=65, h=188)
def run(dock_y=-205.0, dock_z=78.0):
    def poses2():
        out = [p for p in poses() if not (abs(p[0][2] - 8.0) < 1e-9)]
        for k in (0, 7):
            for dy in (0.0, 26.0):
                out.append((((k - 3.5) * 41.0, dock_y + dy, dock_z), np.eye(3)))
        return out
    S.poses = poses2
    return evaluate("v3 r65 p65 h188", **KW)
r = run()
hx = Hexa(**KW)
PS = S.poses()
aE, aC = [[] for _ in range(6)], [[] for _ in range(6)]
for tcp, R in PS:
    k = hx.ik(tcp, R)
    for j in range(6):
        aE[j].append(R.T @ k["arm"][j]); aC[j].append(k["arm"][j])
axE = [min_cone(np.array(a))[0] for a in aE]; axC = [min_cone(np.array(a))[0] for a in aC]
def feasible(tcp, R):
    k = hx.ik(tcp, R)
    if k is None or k["theta"].max() > 65: return False
    for j in range(6):
        if math.degrees(math.acos(np.clip((R.T @ k["arm"][j]) @ axE[j], -1, 1))) > 55: return False
        if math.degrees(math.acos(np.clip(k["arm"][j] @ axC[j], -1, 1))) > 40: return False
    return True
xs = np.linspace(-127, 127, 7); ys = np.linspace(-117.5, 117.5, 5)
tmap = {}
for y in ys[::-1]:
    row = []
    for x in xs:
        best = 0.0
        for t in np.arange(10, 45.1, 2.5):
            if all(feasible((x, y, z), rot_tilt(az, t)) for z in (0, 50, 100) for az in range(0, 360, 30)): best = t
            else: break
        row.append(best); tmap[f"{x:.1f},{y:.1f}"] = best
    print(" ".join(f"{v:5.1f}" for v in row))
amp0 = Hexa().amp((0, 0, 50)); amp3 = hx.amp((0, 0, 50))
print("Mitte z50: v2", [round(float(a), 2) for a in amp0], "v3", [round(float(a), 2) for a in amp3])
json.dump(dict(axE=[a.tolist() for a in axE], axC=[a.tolist() for a in axC], tmap=tmap, zc=[float(r["zc"][0]), float(r["zc"][1])],
               cone=[r["cE"], r["cC"]], theta=r["th"], amp=[float(r["amp_med"]), float(r["amp_max"])]), open("v3/out/hexa3.json", "w"), indent=1)
for j in range(6):
    a = axE[j]; print(hx.names[j], "Achse Eff: Neigung", round(math.degrees(math.acos(a[2])), 1), "Azimut", round(math.degrees(math.atan2(a[1], a[0])) % 360, 1))
