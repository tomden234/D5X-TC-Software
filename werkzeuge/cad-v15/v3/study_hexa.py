import math, sys, numpy as np
sys.path.insert(0, "/home/claude/d5x")
from v3.kin3 import Hexa, rot_tilt, min_cone
PX, PY = 254.0, 235.0
def spec_tilt(x, y):
    if abs(x) < 1 and abs(y) < 1: return 35.0
    if abs(x) <= 75 and abs(y) <= 60: return 30.0
    return 20.0
def poses(dock_y=-205.0, zs=(0.0, 50.0, 100.0)):
    out = []
    for x in np.linspace(-PX / 2, PX / 2, 5):
        for y in np.linspace(-PY / 2, PY / 2, 5):
            for z in zs:
                out.append(((x, y, z), np.eye(3)))
                T = spec_tilt(x, y)
                for az in range(0, 360, 30):
                    out.append(((x, y, z), rot_tilt(az, T)))
    for k in (0, 7):
        for dy in (0.0, 26.0):
            out.append((((k - 3.5) * 41.0, dock_y + dy, 8.0), np.eye(3)))
    return out
def evaluate(name, **kw):
    hx = Hexa(**kw)
    PS = poses()
    armE, armC, zc, th, ok = [[] for _ in range(6)], [[] for _ in range(6)], [], [], True
    for tcp, R in PS:
        k = hx.ik(tcp, R)
        if k is None: ok = False; continue
        zc.append(k["zc"]); th.append(k["theta"].max())
        for j in range(6):
            armE[j].append(R.T @ k["arm"][j]); armC[j].append(k["arm"][j])
    cE = max(min_cone(np.array(armE[j]))[1] for j in range(6))
    cC = max(min_cone(np.array(armC[j]))[1] for j in range(6))
    amps = []
    for x in (-PX / 2, 0, PX / 2):
        for y in (-PY / 2, 0, PY / 2):
            for z in (0, 100):
                amps.append(hx.amp((x, y, z)))
                for az in (0, 90, 180, 270):
                    amps.append(hx.amp((x, y, z), rot_tilt(az, 20)))
    amps = np.array(amps); zc = np.array(zc)
    print(f"{name:34s} ok={ok} Kegel Eff {cE:5.1f} Wagen {cC:5.1f} | theta max {max(th):5.1f} | zc {zc.min():6.0f}..{zc.max():6.0f} Hub {zc.max()-zc.min():5.0f}"
          f" | Verst. worst med {np.median(amps[:,0]):4.2f} max {amps[:,0].max():4.2f} rms med {np.median(amps[:,1]):4.2f} | Neigefehler {amps[:,2].max():4.2f} Grad/mm")
    return dict(cE=cE, cC=cC, th=max(th), zc=(zc.min(), zc.max()), amp_med=np.median(amps[:, 0]), amp_max=amps[:, 0].max())
if __name__ == "__main__":
    evaluate("v2 (r65 p40 h178 L520)")
    for r, p in ((65, 55), (80, 40), (80, 55), (80, 70), (95, 55), (95, 70), (110, 70)):
        evaluate(f"r{r} p{p} h178 L520", r_eff=r, p_eff=p)
    evaluate("r80 p55 h178 L520 pcar55", r_eff=80, p_eff=55, p_car=55)
    evaluate("r80 p55 h165", r_eff=80, p_eff=55, h=165)
    evaluate("v2-Geom. h120 (zum Vergleich)", h=120)
    evaluate("v2-Geom. h40 (Video-Prinzip)", h=40)
    evaluate("Var. B: r60 p40 h120 off95 hinten", r_eff=60, p_eff=40, h=120, off=(0, 95))
