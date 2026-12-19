"""Huelle optimieren: Sechseck mit freien Wandrichtungen um Kopfschwenkraum (30 Grad am Rand, 35 in der Mitte), Tuerme und Schlauchgassen."""
import sys, os, math, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v7 import machine7 as P
M = P.patch_v5()
from v5 import study5 as S
from v5.kin5 import rot_tilt
hx = S.hexa(); RZ = np.array([[0, -1.0], [1.0, 0]])
pts = []
if P.V9:      # v9: Schwenkraum = was die Kinematik wirklich erreicht (Gelenkkegel, theta), nicht pauschal 30 Grad
    _r = S.kin_study(verbose=False)[0]; _c = (np.array(_r["axE"]), np.array(_r["axC"]))
    _far = (np.array([[9e3, 0, 0.0]]), np.array([[9e3, 1, 0.0]]), np.array([1.0])); S.static_env = lambda skip=None: _far
for x in (-M.PX / 2, 0, M.PX / 2):
    for y in (-M.PY / 2, 0, M.PY / 2):
        for z in (0.0, 250.0, 500.0):
            t = 35.0 if (x == 0 and y == 0) else 30.0
            for az in range(0, 360, 15):
                tt = min(t, S.tilt_limit(hx, x, y, z, az, _c)) if P.V9 else t
                k = hx.ik((x, y, z), rot_tilt(az, tt))
                if k is None or k["theta"].max() > 68: continue
                pts.append(k["Bw"][:, :2])
SW = np.vstack(pts) @ RZ.T                        # v7-Rahmen
TW = np.array([P.U(a) * (P.TOW_R + 45.0) + P.T(a) * s * 42.0 for a in (90, 210, 330) for s in (-1, 1)])
LN = np.array([(sx * (P.LANE_HALF + 15), y) for sx in (-1, 1) for y in (P.Y_F, P.Y_LANE)])
def need(ang):
    n = P.U(ang); return max((SW @ n).max() + 26.0, (TW @ n).max(), (LN @ n).max())
def hexa(b, g):
    F = [(90 - b, None), (90, None), (90 + b, None), (270 - g, None), (270, None), (270 + g, None)]
    F = [(a, (P.TOW_R + 45.0 if a == 90 else (-P.Y_F if a == 270 else need(a)))) for a, _ in F]
    L = [(P.U(a), d) for a, d in F]
    H = np.array([np.linalg.solve(np.array([L[i][0], L[(i + 1) % 6][0]]), [L[i][1], L[(i + 1) % 6][1]]) for i in range(6)])
    return F, H
best = None
for b in np.arange(40, 81, 2.5):
    for g in np.arange(35, 81, 2.5):
        F, H = hexa(b, g)
        if H[5][1] < H[4][1] or H[0][0] < 0 or H[4][0] < P.LANE_HALF + 14: continue
        w = 2 * np.abs(H[:, 0]).max() + 2 * 51; A = P.area(H) / 1e6
        if best is None or (w, A) < best[:2]: best = (w, A, b, g, F, H)
w, A, b, g, F, H = best
print(P.VAR, "Schwenkraum: seitlich 30/150:", round(need(30) , 1), "schraeg 210:", round(need(210), 1), "vorn:", round((SW @ P.U(270)).max() + 26, 1))
print("bestes Sechseck: Breite aussen ~", round(w), "Flaeche innen", round(A, 3), "beta", b, "gamma", g, [(a, round(d, 1)) for a, d in F], "Ecken", np.round(H).tolist())
F0, H0 = hexa(60, 60); print("60/60:", round(2 * np.abs(H0[:, 0]).max() + 102), round(P.area(H0) / 1e6, 3), [(a, round(d, 1)) for a, d in F0])

def rect_on(F, H, i, depth, half, shift):
    a, b = H[(i - 1) % 6], H[i]; n = P.U(F[i][0]); t = (b - a) / np.linalg.norm(b - a); c = (a + b) / 2 + n * 44.0 + t * shift + n * depth / 2
    return np.array([c + n * sx * depth / 2 + t * sy * half for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), float(np.linalg.norm(b - a))
res = []
for b in np.arange(40, 90.1, 2.5):
    for g in np.arange(35, 85.1, 2.5):
        F, H = hexa(b, g)
        if H[5][1] < H[4][1] + 150 or H[0][0] < 60 or H[4][0] < P.LANE_HALF + 14 or H[0][1] < H[5][1] + 300: continue
        Lf = np.linalg.norm(H[3] - H[2])
        if Lf < P.BOX_W + 30: continue
        Ho = H * 1.0; wo = 2 * (np.abs(H[:, 0]).max() + 51)
        bestb = None
        for sh in np.arange(-(Lf - P.BOX_W) / 2 + 10, (Lf - P.BOX_W) / 2 - 9, 10):
            R, _ = rect_on(F, H, 3, P.BOX_DEP + 6, P.BOX_W / 2, sh)
            xw = max(np.abs(R[:, 0]).max(), np.abs(H[:, 0]).max() + 51); yf = min(R[:, 1].min(), H[:, 1].min() - 44)
            if bestb is None or (xw, -yf) < bestb[:2]: bestb = (xw, -yf, sh)
        E, Ls = rect_on(F, H, 0, 120.0, 200.0, 0.0)
        for se in np.arange(-(Ls - 400) / 2, (Ls - 400) / 2 + 1, 20):
            E2, _ = rect_on(F, H, 0, 120.0, 200.0, se)
            if E2[:, 1].max() <= P.TOW_R + 89 and np.abs(E2[:, 0]).max() < np.abs(E[:, 0]).max(): E = E2
        W = 2 * max(bestb[0], np.abs(E[:, 0]).max()); D = bestb[1] + 489
        res.append((round(W), round(D), round(wo), round(P.area(H) / 1e6, 3), b, g, round(bestb[2]), round(Lf), round(Ls)))
res.sort()
print("Gesamtbreite, Tiefe, Huelle, Flaeche innen, beta, gamma, Boxversatz, Laenge schraeg, Laenge Seite")
for r in res[:6]: print(r)
print("need:", {a: round(need(a), 1) for a in (10, 12.5, 15, 17.5, 20, 195, 197.5, 200, 202.5, 205, 222.5, 225, 227.5)})
print("zum Vergleich 60/60:", [r for r in res if r[4] == 60 and r[5] == 60])
