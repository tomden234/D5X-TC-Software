"""D5X-TC v12 - Kinematik fuer das Rundbett: Gelenkkegel / Kegelachsen ueber die runde Druckflaeche (Durchmesser 420), Soll-Neigungen und Andocklagen.
Wird von v7/cad7.py geladen, wenn D5X_VAR = v12 (ersetzt dort kin_study der rechteckigen Flaeche).  v5-Rechenrahmen."""
import math
import numpy as np
R_PRINT = 210.0
def spec(rr):
    """Soll-Neigung des Kopfes im Abstand rr von der Bettmitte."""
    return 35.0 if rr < 1 else 30.0 if rr <= 90 else 20.0 if rr <= 175 else 0.0
def study(r=R_PRINT, zs=(0.0, 125.0, 250.0, 375.0, 500.0)):
    from v5 import study5 as S; from v5.kin5 import rot_tilt, min_cone
    M = S.M; hx = S.hexa(); poses = []
    for rr in (0.0, 45.0, 90.0, 130.0, 175.0, 0.25 * r, 0.5 * r, 0.75 * r, 0.9 * r, r):
        for a in (range(0, 360, 30) if rr > 0 else (0,)):
            x, y = rr * math.cos(math.radians(a)), rr * math.sin(math.radians(a))
            for z in zs:
                poses.append(((x, y, z), np.eye(3)))
                if spec(rr) > 0: poses += [((x, y, z), rot_tilt(az, spec(rr))) for az in range(0, 360, 30)]
    for k in range(M.N_TOOLS):
        for dx in (0.0, 13.0, 26.0, M.SAFE_X): poses.append(((M.X_ROW + dx, M.tool_y(k), M.Z_TIP - 2.0), np.eye(3)))
    armE, armC = [[] for _ in range(6)], [[] for _ in range(6)]; zc, th = [], []
    for tcp, R in poses:
        k = hx.ik(tcp, R); assert k is not None, tcp
        zc.append(k["zc"]); th.append(k["theta"].max())
        for j in range(6): armE[j].append(R.T @ k["arm"][j]); armC[j].append(k["arm"][j])
    cE = [min_cone(np.array(a)) for a in armE]; cC = [min_cone(np.array(a)) for a in armC]; zc = np.array(zc)
    return dict(axE=[c[0].tolist() for c in cE], axC=[c[0].tolist() for c in cC], coneE=max(c[1] for c in cE), coneC=max(c[1] for c in cC), zc=(float(zc.min()), float(zc.max())), theta=float(max(th)),
                armC=[np.array(a) for a in armC])
