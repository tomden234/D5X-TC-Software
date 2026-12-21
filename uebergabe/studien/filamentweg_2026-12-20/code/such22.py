"""Suche: bester Austrittspunkt je Werkzeug fuer den straffen Schlauch (grobes Lagenraster). python3 such22.py -> such22.json"""
import json, math, sys
import numpy as np
import geo as G
import fw22 as S

F = 3.0
def grob():
    P = []
    for z in (0.0, 250.0, 500.0):
        P.append(np.array([0, 0, z]))
        for r in (105.0, 210.0):
            for i in range(12):
                a = 2 * math.pi * i / 12; P.append(np.array([r * math.cos(a), r * math.sin(a), z]))
    P += [np.array([-176.9, -170.9, -5.0]), np.array([-88.2, -229.7, 23.0])]
    return [p for p in P if G.ik(p) is not None]
POSEN = grob(); IK = [G.ik(p) for p in POSEN]
def bewerte(A, T):
    """kleinste Luft: aktiver Schlauch (ohne Kopf) in allen Lagen + geparkter Schlauch (Austritt -> Dock) gegen die Arme in allen Lagen"""
    A = np.asarray(A, float); Hd = np.array([S.xk(T), G.Y_ROW, G.Z_TIP]) + S.ST
    Xp = S.schlauch(A, Hd, F, 24)[0]; worst = 9e9; wo = ""
    for p, q in zip(POSEN, IK):
        d = min(S.pt_seg(Xp[1:-1], h, c).min() for h, c in q["arms"]) - S.R_T - G.R_ARM
        if d < worst: worst, wo = d, "geparkt/arme"
        lf = S.luft(S.schlauch(A, p + S.ST, F, 24)[0], p, T)
        for k, v in lf.items():
            if k != "kopf" and v < worst: worst, wo = v, k
    for _, p in S.dockposen(T, 5):
        lf = S.luft(S.schlauch(A, p + S.ST, F, 24)[0], p, T)
        for k, v in lf.items():
            if k != "kopf" and v < worst: worst, wo = v, "dock:" + k
    Lmax = max(np.linalg.norm(p + S.ST - A) for p in POSEN)
    return round(float(worst), 1), wo, round(float(np.linalg.norm(Hd - A))), round(float(Lmax))
if __name__ == "__main__":
    out = {}
    for T in (0, 3):
        best = []
        for x in range(-240, 241, 40):
            for y in range(-380, 301, 40):
                if math.hypot(x, y + 20) > 330: continue
                best.append((bewerte((x, y, 1340.0), T), ("decke", x, y, 1340)))
        for x in range(-240, 241, 40):
            for z in range(1110, 1331, 55):
                best.append((bewerte((x, -252.0, z), T), ("wand", x, -252, z)))
        best.sort(key=lambda b: -b[0][0])
        out["T%d" % T] = [dict(ort=o, luft=b[0], wo=b[1], L_dock=b[2], L_max=b[3], hub=b[3] - b[2]) for b, o in best[:12]]
        print("T%d" % T); [print("   ", e) for e in out["T%d" % T][:8]]
    json.dump(out, open("such22.json", "w"), indent=1)
