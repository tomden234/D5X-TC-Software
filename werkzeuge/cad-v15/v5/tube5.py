"""D5X-TC v5 - Schlauchmodell: freier PTFE-Schlauch 4x2 mit Filament als diskreter Biegestab (beide Enden eingespannt).
Minimiert Biegeenergie + Gewicht, Laenge ueber Strafterm gehalten, optionale Waende (x >= xmin, x <= xmax, z >= zmin).
Einheiten mm, N.  Nur numpy + scipy."""
import math
import numpy as np
from scipy.optimize import minimize

EI = 6000.0        # N mm^2  (PTFE 4x2 bei 60 degC + Filament 1,75)
W = 0.235e-3       # N/mm    (24 g/m Schlauch + Filament)

def _unit(v):
    v = np.asarray(v, float); return v / np.linalg.norm(v)

def solve(p0, t0, p1, t1, L, n=48, via=None, walls=None, ei=EI, w=W, guess=None, iters=4000, lane=None):
    """Schlauch von p0 (Richtung t0, entlang des Schlauchs) nach p1 (Ankunftsrichtung t1).  via: Stuetzpunkte fuer die Startform.
    walls: dict(xmin=, xmax=, zmin=, zmax=).  lane: (y_mitte, halbe_breite, x_kante, z_oben) = Gasse im Schlauchschacht:
    fuer x < x_kante und z < z_oben bleibt der Schlauch zwischen den Trennblechen.  Rueckgabe: Punkte (n+1, 3), dict(rmin, len, e)."""
    p0, p1, t0, t1 = np.asarray(p0, float), np.asarray(p1, float), _unit(t0), _unit(t1)
    ds = L / n
    X = np.zeros((n + 1, 3))
    if guess is None:
        pts = [p0, p0 + t0 * ds] + [np.asarray(v, float) for v in (via or [])] + [p1 - t1 * ds, p1]
        pts = np.array(pts); seg = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
        s = np.linspace(0, seg[-1], n + 1)
        for c in range(3): X[:, c] = np.interp(s, seg, pts[:, c])
    else:
        X[:] = guess
    X[0], X[1], X[-1], X[-2] = p0, p0 + t0 * ds, p1, p1 - t1 * ds
    free = slice(2, n - 1)
    kb, ks, kw = ei / ds ** 3, 30.0, 2.0
    walls = walls or {}
    def fun(v):
        Y = X.copy(); Y[free] = v.reshape(-1, 3)
        G = np.zeros_like(Y)
        d2 = Y[2:] - 2 * Y[1:-1] + Y[:-2]
        e = 0.5 * kb * (d2 ** 2).sum()
        G[2:] += kb * d2; G[1:-1] -= 2 * kb * d2; G[:-2] += kb * d2
        d = Y[1:] - Y[:-1]; ln = np.linalg.norm(d, axis=1); ex = ln - ds
        e += 0.5 * ks * (ex ** 2).sum()
        g = (ks * ex / ln)[:, None] * d
        G[1:] += g; G[:-1] -= g
        e += w * ds * Y[:, 2].sum(); G[:, 2] += w * ds
        for key, ax, sgn in (("xmin", 0, 1), ("xmax", 0, -1), ("zmin", 2, 1), ("zmax", 2, -1), ("ymin", 1, 1), ("ymax", 1, -1)):
            if key in walls:
                pen = np.maximum(0.0, sgn * (walls[key] - Y[:, ax]))
                e += 0.5 * kw * (pen ** 2).sum(); G[:, ax] -= sgn * kw * pen
        for nrm, dd in walls.get("planes", ()):          # beliebige Ebenen: nrm . Y <= dd  (v10: schraege Kammerwaende)
            pen = np.maximum(0.0, Y @ nrm - dd)
            e += 0.5 * kw * (pen ** 2).sum(); G += kw * pen[:, None] * nrm[None, :]
        if lane is not None:
            yk, hw, xe, zt = lane; rmp = 25.0
            sx = np.clip((xe - Y[:, 0]) / rmp, 0, 1); sz = np.clip((zt - Y[:, 2]) / rmp, 0, 1)
            dy = Y[:, 1] - yk; pen = np.maximum(0.0, np.abs(dy) - hw); m = sx * sz
            e += 0.5 * kw * (m * pen ** 2).sum()
            G[:, 1] += kw * m * pen * np.sign(dy)
            G[:, 0] += 0.5 * kw * pen ** 2 * sz * np.where((sx > 0) & (sx < 1), -1.0 / rmp, 0.0)
            G[:, 2] += 0.5 * kw * pen ** 2 * sx * np.where((sz > 0) & (sz < 1), -1.0 / rmp, 0.0)
        return e, G[free].ravel()
    r = minimize(fun, X[free].ravel(), jac=True, method="L-BFGS-B", options=dict(maxiter=iters, maxfun=iters * 2, ftol=1e-13, gtol=1e-7))
    X[free] = r.x.reshape(-1, 3)
    d2 = X[2:] - 2 * X[1:-1] + X[:-2]
    kap = np.linalg.norm(d2, axis=1) / ds ** 2
    ln = np.linalg.norm(np.diff(X, axis=0), axis=1).sum()
    return X, dict(rmin=float(1.0 / max(kap.max(), 1e-9)), len=float(ln), e=float(r.fun), it=int(r.nit))

def end_force(X, L, ei=EI):
    """grobe Endkraft aus der Kruemmung am Anfang (Moment / Hebel) - nur Groessenordnung."""
    n = len(X) - 1; ds = L / n
    kap = np.linalg.norm(X[2] - 2 * X[1] + X[0]) / ds ** 2
    return ei * kap

if __name__ == "__main__":
    X, info = solve((0, 0, 0), (0, 0, 1), (150, 0, 0), (0, 0, -1), 600.0, via=[(75, 0, 250)])
    print(info, X[:, 2].max(), X[:, 0].min(), X[:, 0].max())
