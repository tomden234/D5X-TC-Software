"""Filament (elastic rod) in a curved PTFE tube with clearance: contact forces from bending stiffness.
Rod offset w(s) from the tube centre line, |w| <= c; curvature of rod ~ kappa_tube(s) + w''(s) (small offset).
Minimise EI/2 * int (kappa + w'')^2 ds  ->  QP; contact force per node = Lagrange multiplier = |dE/dw| at active bounds."""
import numpy as np
from scipy.optimize import minimize
def kontakt(R_mm, theta_deg, EI=1.61e-3, c_mm=0.125, ds_mm=0.5, frei_mm=60.0):
    R = R_mm / 1000; c = c_mm / 1000; ds = ds_mm / 1000
    Lb = R * np.radians(theta_deg); n0 = int(frei_mm / ds_mm); nb = max(2, int(round(Lb / ds)))
    k = np.r_[np.zeros(n0), np.full(nb, 1 / R), np.zeros(n0)]; n = k.size
    # second difference operator (interior nodes), w at both far ends free to be anywhere within c
    D = (np.eye(n, k=-1)[1:-1] - 2 * np.eye(n)[1:-1] + np.eye(n, k=1)[1:-1]) / ds ** 2
    kk = k[1:-1]
    H = EI * ds * D.T @ D; g0 = EI * ds * D.T @ kk
    f = lambda w: 0.5 * w @ H @ w + g0 @ w + 0.5 * EI * ds * kk @ kk
    jac = lambda w: H @ w + g0
    r = minimize(f, np.zeros(n), jac=jac, method="L-BFGS-B", bounds=[(-c, c)] * n, options=dict(maxiter=20000, ftol=1e-15, gtol=1e-12))
    gr = jac(r.x)                                  # = contact reaction (N) at nodes on a bound
    N = np.abs(gr[np.abs(np.abs(r.x) - c) < c * 1e-3]).sum()
    return N, r.fun                                # total contact force N, stored bending energy J
if __name__ == "__main__":
    for R in (30, 50, 80, 120, 200):
        for th in (40, 90, 180):
            N, E = kontakt(R, th)
            print("R %3d mm  %3d deg: Kontaktkraft aus Steifigkeit %.2f N  (Biegemoment EI/R %.3f Nm)" % (R, th, N, 1.61e-3 / (R / 1000)))
