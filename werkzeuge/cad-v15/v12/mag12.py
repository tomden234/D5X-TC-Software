"""D5X-TC v12 - Haftkraft der Magnetkugelgelenke (Kugel 12,7 auf der Sitzkante der Pfanne, Ringmagnet dahinter).   python3 -m v12.mag12
Rotationssymmetrische Magnetostatik (Skalarpotential, finite Volumen, lineare Werkstoffe): div(mu_r grad phi) = div M, H = -grad phi, B = mu0 (mu_r H + M).
Kraft auf die Kugel ueber den Maxwellschen Spannungstensor auf einer Huellflaeche in Luft.  Aluminium = Luft.  Saettigung des Stahls wird NICHT gerechnet
(mu_r konstant) - die Werte sind deshalb eine obere Abschaetzung; Pruefrechnung: Scheibenmagnet 10 x 5 auf einer Stahlplatte gegen den Katalogwert."""
import math, json, os, sys
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spl
MU0 = 4e-7 * math.pi
def solve(mag, steel, Br=1.33, h=0.05, rmax=20.0, z0=-16.0, z1=26.0, mur_s=1000.0):
    """mag(r, z) / steel(r, z): Masken (Felder in mm).  Liefert Gitter und Flussdichten an den Zellmitten."""
    nr, nz = int(round(rmax / h)), int(round((z1 - z0) / h)); r = (np.arange(nr) + 0.5) * h; z = z0 + (np.arange(nz) + 0.5) * h
    Rg, Zg = np.meshgrid(r, z, indexing="ij"); mu = np.where(steel(Rg, Zg), mur_s, 1.0); M = np.where(mag(Rg, Zg), Br / MU0, 0.0); mu = np.where(mag(Rg, Zg), 1.05, mu)
    idx = np.arange(nr * nz).reshape(nr, nz); hm = h * 1e-3
    rows, cols, vals = [], [], []; diag = np.zeros((nr, nz)); b = np.zeros((nr, nz))
    # r-Flaechen (zwischen i und i+1): Flaeche 2 pi r_f h, Leitwert mu_f * A / h
    rf = (np.arange(1, nr) * h)[:, None] * 1e-3; muf = 2 * mu[:-1] * mu[1:] / (mu[:-1] + mu[1:]); g = muf * 2 * math.pi * rf * hm / hm
    rows += [idx[:-1].ravel(), idx[1:].ravel()]; cols += [idx[1:].ravel(), idx[:-1].ravel()]; vals += [g.ravel(), g.ravel()]; diag[:-1] -= g; diag[1:] -= g
    diag[-1] -= mu[-1] * 2 * math.pi * (nr * h * 1e-3) * hm / (hm / 2)                      # Aussenrand phi = 0
    # z-Flaechen: Flaeche 2 pi r h
    Az = (2 * math.pi * r * 1e-3 * hm)[:, None]; muz = 2 * mu[:, :-1] * mu[:, 1:] / (mu[:, :-1] + mu[:, 1:]); g = muz * Az / hm
    rows += [idx[:, :-1].ravel(), idx[:, 1:].ravel()]; cols += [idx[:, 1:].ravel(), idx[:, :-1].ravel()]; vals += [g.ravel(), g.ravel()]; diag[:, :-1] -= g; diag[:, 1:] -= g
    diag[:, 0] -= mu[:, 0] * Az[:, 0] / (hm / 2); diag[:, -1] -= mu[:, -1] * Az[:, 0] / (hm / 2)
    Mf = 0.5 * (M[:, :-1] + M[:, 1:]) * Az                                                    # M_z * A an den z-Flaechen
    b[:, :-1] += Mf; b[:, 1:] -= Mf                                                           # Summe M.n A je Zelle
    A = sp.coo_matrix((np.concatenate(vals + [diag.ravel()]), (np.concatenate(rows + [idx.ravel()]), np.concatenate(cols + [idx.ravel()]))), shape=(nr * nz, nr * nz)).tocsc()
    phi = spl.spsolve(A, b.ravel()).reshape(nr, nz)
    # Felder an den z-Flaechen (Index j: Flaeche zwischen j und j+1)
    Bz = MU0 * (-muz * (phi[:, 1:] - phi[:, :-1]) / hm + 0.5 * (M[:, :-1] + M[:, 1:]))
    Hr = np.zeros_like(phi); Hr[1:-1] = -(phi[2:] - phi[:-2]) / (2 * hm); Hr[0] = -(phi[1] - phi[0]) / (2 * hm)
    Br_c = MU0 * mu * Hr
    return dict(r=r, z=z, h=h, phi=phi, Bz_f=Bz, Br_c=Br_c, mu=mu, z0=z0)
def force_z(S, zp, rb, zt):
    """Kraft in z auf den Koerper in der Huelle: Ebene z = zp (unten), Zylinder r = rb, Ebene z = zt (oben); alle Flaechen muessen in Luft liegen. N."""
    r, h, z0 = S["r"], S["h"], S["z0"]; hm = h * 1e-3; jp = int(round((zp - z0) / h)) - 1; jt = int(round((zt - z0) / h)) - 1; ib = int(round(rb / h))
    def plane(j):
        Bz = S["Bz_f"][:ib, j]; Br = 0.5 * (S["Br_c"][:ib, j] + S["Br_c"][:ib, j + 1]); return float(np.sum((Bz ** 2 - Br ** 2) / (2 * MU0) * 2 * math.pi * r[:ib] * 1e-3 * hm))
    # Zylinder: B_r an der r-Flaeche ib, B_z gemittelt
    phi = S["phi"]; Brs = -MU0 * (phi[ib, jp + 1:jt + 1] - phi[ib - 1, jp + 1:jt + 1]) / hm
    Bzc = np.zeros(phi.shape[1]); Bzc[1:-1] = -MU0 * (phi[ib - 1:ib + 1, 2:] - phi[ib - 1:ib + 1, :-2]).mean(axis=0) / (2 * hm)
    side = float(np.sum(Brs * Bzc[jp + 1:jt + 1] / MU0 * 2 * math.pi * rb * 1e-3 * hm))
    return plane(jt) - plane(jp) + side
def joint(gap=0.25, ro=5.0, ri=1.5, L=5.0, Br=1.33, ball=6.35, pot=None, h=0.05):
    """Haftkraft Kugel / Ringmagnet (Stirnflaeche z = 0, Kugelscheitel bei z = gap).  pot = (Wand, Boden): Stahltopf um den Magneten (Rueckschluss)."""
    zc = gap + ball
    mag = lambda r, z: (r >= ri) & (r <= ro) & (z >= -L) & (z <= 0)
    def steel(r, z):
        s = (r ** 2 + (z - zc) ** 2) <= ball ** 2
        if pot: w, bt = pot; s = s | ((r > ro + 0.1) & (r <= ro + 0.1 + w) & (z >= -L - bt) & (z <= 0)) | ((r <= ro + 0.1 + w) & (z < -L) & (z >= -L - bt))
        return s
    S = solve(mag, steel, Br=Br, h=h); zp = round(max(gap / 2, h) / h) * h
    if pot: zp = h * max(1, int(gap / h) // 2)
    return -force_z(S, zp, 14.0, zc + ball + 3.0)
def plate(gap=0.05, ro=5.0, L=5.0, Br=1.30, h=0.05):
    mag = lambda r, z: (r <= ro) & (z >= -L) & (z <= 0); steel = lambda r, z: (z >= gap) & (z <= gap + 8.0) & (r <= 18.0)
    S = solve(mag, steel, Br=Br, h=h); return -force_z(S, h * max(1, int(round(gap / h / 2))) if gap > h else h * 0 + (gap / 2 if gap / 2 >= h else h), 18.5, gap + 8.0 + 2.0) if False else -force_z(S, gap / 2 if (gap / 2 / h) == int(gap / 2 / h) and gap / 2 >= h else h, 19.0, gap + 10.0)
if __name__ == "__main__":
    out = {}
    out["pruef_scheibe_10x5_N42_platte_spalt_0.1"] = round(plate(gap=0.1, h=0.05), 1)
    print(out, flush=True)
    for nm, kw in (("v12: Ring 10 x 3 x 5 N45SH, Spalt 0,25", dict()), ("Spalt 0,10", dict(gap=0.10)), ("Spalt 0,50", dict(gap=0.5)),
                   ("Ring 12 x 4 x 6", dict(ro=6.0, ri=2.0, L=6.0)), ("Ring 15 x 4 x 6", dict(ro=7.5, ri=2.0, L=6.0)),
                   ("Ring 10 x 3 x 5 im Stahltopf 1,5", dict(pot=(1.5, 1.5))), ("Ring 12 x 4 x 6 im Stahltopf 2", dict(ro=6.0, ri=2.0, L=6.0, pot=(2.0, 2.0)))):
        out[nm] = round(joint(**kw), 1); print(nm, out[nm], flush=True)
    json.dump(out, open(os.path.join(os.path.dirname(__file__), "out", "mag12.json"), "w"), ensure_ascii=False, indent=1)

def energy(gap, ro, ri, L, Br=1.33, ball=6.35, h=0.05, pot=None):
    """Feldenergie E = -mu0/2 * Integral M.H dV (starre Magnetisierung, lineare Weichteile); Kugelscheitel bei z = gap (auch negativ: Kugel taucht in die Bohrung)."""
    zc = gap + ball; mag = lambda r, z: (r >= ri) & (r <= ro) & (z >= -L) & (z <= 0) & ((r ** 2 + (z - zc) ** 2) > ball ** 2)
    def steel(r, z):
        s = (r ** 2 + (z - zc) ** 2) <= ball ** 2
        if pot: w, bt = pot; s = s | ((r > ro + 0.1) & (r <= ro + 0.1 + w) & (z >= -L - bt) & (z <= 0)) | ((r <= ro + 0.1 + w) & (z < -L) & (z >= -L - bt))
        return s
    S = solve(mag, steel, Br=Br, h=h); phi = S["phi"]; hm = h * 1e-3; Rg, Zg = np.meshgrid(S["r"], S["z"], indexing="ij"); m = mag(Rg, Zg)
    Hz = np.zeros_like(phi); Hz[:, 1:-1] = -(phi[:, 2:] - phi[:, :-2]) / (2 * hm)
    return float(-0.5 * MU0 * np.sum((Br / MU0) * Hz * m * 2 * math.pi * Rg * 1e-3 * hm * hm))
def hold(gap, ro, ri, L, d=0.05, **kw):
    """Haftkraft in N aus der Energieaenderung (zentrale Differenz ueber 2 d)."""
    return (energy(gap + d, ro, ri, L, **kw) - energy(gap - d, ro, ri, L, **kw)) / (2 * d * 1e-3)
def seat(ri, ball=6.35): return -(ball - math.sqrt(ball ** 2 - ri ** 2))        # Scheitellage, wenn die Kugel auf der Bohrungskante r = ri aufliegt
def variants():
    out = {}
    for nm, (g, ro, ri, L, kw) in {"A  v12: Ring 10 x 3 x 5 hinter der Kugel, Spalt 0,25": (0.25, 5.0, 1.5, 5.0, {}),
                                   "B  Scheibe 10 x 5 hinter der Kugel, Spalt 0,25": (0.25, 5.0, 0.0, 5.0, {}),
                                   "C  Ring 12 x 6 x 6, Kugel sitzt in der Bohrung (Luft 0,1)": (seat(3.0) + 0.1, 6.0, 3.0, 6.0, {}),
                                   "D  Ring 15 x 8 x 6, Kugel sitzt in der Bohrung (Luft 0,1)": (seat(4.0) + 0.1, 7.5, 4.0, 6.0, {}),
                                   "E  Ring 15 x 8 x 8 im Stahltopf 2, Kugel in der Bohrung": (seat(4.0) + 0.1, 7.5, 4.0, 8.0, dict(pot=(2.0, 2.0))),
                                   "F  Ring 20 x 10 x 6, Kugel sitzt in der Bohrung (Luft 0,1)": (seat(5.0) + 0.1, 10.0, 5.0, 6.0, {})}.items():
        out[nm] = round(hold(g, ro, ri, L, **kw), 1); print(nm, out[nm], flush=True)
    return out

def energy_pot(lift, rm, L, rsi, rso, bt=2.0, gap0=0.2, Br=1.33, ball=6.35, h=0.05, mur_s=1000.0):
    """Topfsitz: Scheibenmagnet (Radius rm, Laenge L, Stirn z = 0) in einem Stahltopf (Wand rsi ... rso, Boden bt); die Kugel sitzt auf der Innenkante der Topfwand,
    Scheitel gap0 ueber dem Magneten.  lift = Abheben der Kugel in mm."""
    sag = ball - math.sqrt(ball ** 2 - rsi ** 2); ztop = gap0 + sag; zc = gap0 + lift + ball
    mag = lambda r, z: (r <= rm) & (z >= -L) & (z <= 0)
    steel = lambda r, z: ((r ** 2 + (z - zc) ** 2) <= ball ** 2) | ((r >= rsi) & (r <= rso) & (z >= -L - bt) & (z <= ztop) & ((r ** 2 + (z - (gap0 + ball)) ** 2) > ball ** 2)) | ((r <= rso) & (z < -L) & (z >= -L - bt))
    S = solve(mag, steel, Br=Br, h=h, mur_s=mur_s); phi = S["phi"]; hm = h * 1e-3; Rg, Zg = np.meshgrid(S["r"], S["z"], indexing="ij"); m = mag(Rg, Zg)
    Hz = np.zeros_like(phi); Hz[:, 1:-1] = -(phi[:, 2:] - phi[:, :-2]) / (2 * hm)
    return float(-0.5 * MU0 * np.sum((Br / MU0) * Hz * m * 2 * math.pi * Rg * 1e-3 * hm * hm))
def hold_pot(rm, L, rsi, rso, lift=0.1, d=0.05, **kw): return (energy_pot(lift + d, rm, L, rsi, rso, **kw) - energy_pot(lift - d, rm, L, rsi, rso, **kw)) / (2 * d * 1e-3)
