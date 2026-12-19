"""D5X-TC v13o - Topologieoptimierung des INDX-Halters (nur als Vorschlag / Zeichnung).
SIMP-Verfahren (Dichtemethode, Nachgiebigkeit minimieren bei festem Volumenanteil), 3 Lastfaelle gleich gewichtet, Wuerfelelemente.
Bauraum: Quader hinter der Anschraubflaeche des INDX bis unter die Gelenkplatte, ohne die Koerper von INDX, CPAP-Kanal und Schlauch.
   python3 -m v12.topo13o [Kantenlaenge mm] [Volumenanteil]"""
import os, sys, math, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import scipy.sparse as sp
from scipy.sparse.linalg import cg, splu
import cadquery as cq
from . import head12 as H, delta13o as M
OUT = M.OUT; RZ = H.RZ
def ke_h8(E=1.0, nu=0.35, a=1.0):
    """Steifigkeitsmatrix des 8-Knoten-Wuerfels (Kante a), 2 x 2 x 2 Gauss."""
    C = E / ((1 + nu) * (1 - 2 * nu)) * np.array([[1 - nu, nu, nu, 0, 0, 0], [nu, 1 - nu, nu, 0, 0, 0], [nu, nu, 1 - nu, 0, 0, 0], [0, 0, 0, (1 - 2 * nu) / 2, 0, 0], [0, 0, 0, 0, (1 - 2 * nu) / 2, 0], [0, 0, 0, 0, 0, (1 - 2 * nu) / 2]])
    xi = np.array([[-1, -1, -1], [1, -1, -1], [1, 1, -1], [-1, 1, -1], [-1, -1, 1], [1, -1, 1], [1, 1, 1], [-1, 1, 1]], float); K = np.zeros((24, 24)); g = 1 / math.sqrt(3)
    for gp in xi * g:
        dN = np.array([[xi[i, 0] * (1 + xi[i, 1] * gp[1]) * (1 + xi[i, 2] * gp[2]), xi[i, 1] * (1 + xi[i, 0] * gp[0]) * (1 + xi[i, 2] * gp[2]), xi[i, 2] * (1 + xi[i, 0] * gp[0]) * (1 + xi[i, 1] * gp[1])] for i in range(8)]) / 8.0 * (2.0 / a)
        Bm = np.zeros((6, 24))
        for i in range(8):
            Bm[0, 3 * i] = dN[i, 0]; Bm[1, 3 * i + 1] = dN[i, 1]; Bm[2, 3 * i + 2] = dN[i, 2]; Bm[3, 3 * i] = dN[i, 1]; Bm[3, 3 * i + 1] = dN[i, 0]; Bm[4, 3 * i + 1] = dN[i, 2]; Bm[4, 3 * i + 2] = dN[i, 1]; Bm[5, 3 * i] = dN[i, 2]; Bm[5, 3 * i + 2] = dN[i, 0]
        K += Bm.T @ C @ Bm * (a / 2.0) ** 3
    return K
def main(h=2.5, vf=0.14, iters=70):
    t0 = time.time(); zt = H.Z_PT - M.T_GP; tag = f"_{round(vf * 100):02d}"
    x0, x1, y0, y1, z0, z1 = H.X_PAD, 64.0, -42.0, 42.0, 18.5, zt
    nx, ny, nz = int(round((x1 - x0) / h)), int(round((y1 - y0) / h)), int(round((z1 - z0) / h)); ne = nx * ny * nz
    cx = x0 + (np.arange(nx) + 0.5) * h; cy = y0 + (np.arange(ny) + 0.5) * h; cz = z0 + (np.arange(nz) + 0.5) * h; X, Y, Z = np.meshgrid(cx, cy, cz, indexing="ij")
    # ---- gesperrt: INDX-Koerper, CPAP-Kanal, Schlauch (Kopf-System v5) + 1,5 Luft
    from matplotlib.path import Path
    from scipy import ndimage
    def voxel(sh):
        """Koerper -> belegte Zellen: Dreiecksnetz, je Spalte (x, y) ein Strahl laengs z, Zelle innen bei ungerader Zahl der Durchstosspunkte darueber."""
        vs, ts = sh.tessellate(0.2); Vv = np.array([[v.x, v.y, v.z] for v in vs]); T = np.array(ts, int); out = np.zeros((nx, ny, nz), bool)
        A, B_, C = Vv[T[:, 0]], Vv[T[:, 1]], Vv[T[:, 2]]; d = (B_[:, 0] - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (B_[:, 1] - A[:, 1]); ok = np.abs(d) > 1e-9; A, B_, C, d = A[ok], B_[ok], C[ok], d[ok]
        for i in range(nx):
            for j in range(ny):
                px, py = cx[i] + 0.013, cy[j] + 0.017          # leicht versetzt: keine Strahlen genau durch Kanten
                u = ((px - A[:, 0]) * (C[:, 1] - A[:, 1]) - (C[:, 0] - A[:, 0]) * (py - A[:, 1])) / d; v = ((B_[:, 0] - A[:, 0]) * (py - A[:, 1]) - (px - A[:, 0]) * (B_[:, 1] - A[:, 1])) / d; m = (u >= 0) & (v >= 0) & (u + v <= 1)
                if not m.any(): continue
                zs = A[m, 2] + u[m] * (B_[m, 2] - A[m, 2]) + v[m] * (C[m, 2] - A[m, 2]); out[i, j, :] = ((zs[None, :] > cz[:, None]).sum(axis=1) % 2) == 1
        return out
    hd = H.indx_head12(); K_ = lambda sh, R=None, p=(0, 0, 0): sh.moved(M.loc(np.eye(3) if R is None else R, np.asarray(p, float))); void = np.zeros((nx, ny, nz), bool)
    for sh in (K_(hd, H.RS, (0, 0, 31.5)), K_(H._c["cpap"], H.RS, (0, 0, 31.5)), H.hose()): void |= voxel(sh)
    void = ndimage.binary_dilation(void, iterations=1); print("gesperrt", int(void.sum()), "von", ne, round(time.time() - t0), "s", flush=True)
    # nur dort Material, wo auch der bisherige Traeger Platz hat: ausserhalb y +-32 nur der Flansch unter der Platte (z > zt - 12)
    void |= (np.abs(Y) > 32.0) & (Z < zt - 12.0)
    # ---- fest (Volldichte): Anschraubaugen um die 4 x M3 (erste 2 Schichten), Flanschaugen unter der Platte (4 x M4)
    solid = np.zeros((nx, ny, nz), bool)
    for (yb, zb_) in H.MNT: solid |= (X < x0 + 2 * h) & ((Y - yb) ** 2 + (Z - zb_) ** 2 < 5.0 ** 2)
    FL = [(36.0, 35.0), (54.0, 35.0), (36.0, -35.0), (54.0, -35.0)]
    for (xf, yf) in FL: solid |= (Z > zt - 2 * h) & ((X - xf) ** 2 + (Y - yf) ** 2 < 5.5 ** 2)
    solid &= ~void | solid
    # ---- Knoten, Freiheitsgrade
    nid = lambda i, j, k: (i * (ny + 1) + j) * (nz + 1) + k; nn = (nx + 1) * (ny + 1) * (nz + 1); I, J, Kk = np.meshgrid(np.arange(nx), np.arange(ny), np.arange(nz), indexing="ij"); I, J, Kk = I.ravel(), J.ravel(), Kk.ravel()
    en = np.stack([nid(I, J, Kk), nid(I + 1, J, Kk), nid(I + 1, J + 1, Kk), nid(I, J + 1, Kk), nid(I, J, Kk + 1), nid(I + 1, J, Kk + 1), nid(I + 1, J + 1, Kk + 1), nid(I, J + 1, Kk + 1)], axis=1)
    ed = (3 * en[:, :, None] + np.arange(3)[None, None, :]).reshape(ne, 24); KE = ke_h8(a=h); iK = np.repeat(ed, 24, axis=1).ravel(); jK = np.tile(ed, (1, 24)).ravel()
    # Lager: Knoten der Flanschaugen an der Oberseite (z = zt); Lasten: an den 4 Schraubaugen (x = x0), ersetzt Kraft im Schwerpunkt des INDX (10, 0, 70) -> Kraft + Moment
    NX, NY, NZ = np.meshgrid(x0 + np.arange(nx + 1) * h, y0 + np.arange(ny + 1) * h, z0 + np.arange(nz + 1) * h, indexing="ij"); NX, NY, NZ = NX.ravel(), NY.ravel(), NZ.ravel()
    fix = np.zeros(nn, bool)
    for (xf, yf) in FL: fix |= (NZ > z0 + nz * h - 0.1) & ((NX - xf) ** 2 + (NY - yf) ** 2 < 6.5 ** 2)
    assert fix.sum() >= 8, fix.sum()
    fixd = np.where(np.repeat(fix, 3))[0]; free = np.setdiff1d(np.arange(3 * nn), fixd)
    ln = [int(np.argmin((NX - x0) ** 2 + (NY - yb) ** 2 + (NZ - zb_) ** 2)) for (yb, zb_) in H.MNT]; Pn = np.array([[NX[n], NY[n], NZ[n]] for n in ln]); com = np.array([10.0, 0.0, 70.0])
    def last(Fv):
        """4 Knotenkraefte mit gleicher Summe und gleichem Moment um den Schwerpunkt wie die Kraft Fv im Schwerpunkt (kleinste Norm)."""
        A = np.zeros((6, 12))
        for i in range(4):
            A[:3, 3 * i:3 * i + 3] = np.eye(3); r = Pn[i] - com; A[3:, 3 * i:3 * i + 3] = np.array([[0, -r[2], r[1]], [r[2], 0, -r[0]], [-r[1], r[0], 0]])
        f = np.linalg.lstsq(A, np.r_[Fv, 0, 0, 0], rcond=None)[0]; F = np.zeros(3 * nn)
        for i in range(4): F[3 * ln[i]:3 * ln[i] + 3] = f[3 * i:3 * i + 3]
        return F
    m_k = 0.40; a_ = 30.0; LC = [last(np.array([m_k * a_, 0, 0])), last(np.array([0, m_k * a_, 0])), last(np.array([0, 0, m_k * a_ + 20.0]))]
    # ---- Filter (Radius 1,6 h)
    rmin = 1.6; rr = int(math.ceil(rmin)); offs = [(a, b, c, rmin - math.sqrt(a * a + b * b + c * c)) for a in range(-rr, rr + 1) for b in range(-rr, rr + 1) for c in range(-rr, rr + 1) if rmin - math.sqrt(a * a + b * b + c * c) > 0]
    def filt(v):
        v3 = v.reshape(nx, ny, nz); num = np.zeros_like(v3); den = np.zeros_like(v3)
        for a, b, c, w in offs:
            sl = (slice(max(0, a), nx + min(0, a)), slice(max(0, b), ny + min(0, b)), slice(max(0, c), nz + min(0, c))); sr = (slice(max(0, -a), nx + min(0, -a)), slice(max(0, -b), ny + min(0, -b)), slice(max(0, -c), nz + min(0, -c)))
            num[sl] += w * v3[sr]; den[sl] += w
        return (num / den).ravel()
    vo = void.ravel(); so = solid.ravel() & ~vo; act = ~vo & ~so; x = np.where(vo, 1e-3, np.where(so, 1.0, vf)); pen = 3.0; Emin = 1e-4; U = [np.zeros(3 * nn) for _ in LC]; hist = []
    target = vf * ne
    fz = os.path.join(OUT, f"topo13o{tag}.npz")
    if os.environ.get("TOPO_FERTIG") and os.path.exists(fz): x = np.load(fz)["rho"].ravel(); iters = 0          # nur Auswertung eines gespeicherten Ergebnisses
    for it in range(iters):
        Ee = Emin + x ** pen * (1 - Emin); Kg = sp.coo_matrix(((KE.ravel()[None, :] * Ee[:, None]).ravel(), (iK, jK)), shape=(3 * nn, 3 * nn)).tocsr(); Kf = Kg[free][:, free].tocsc(); lu = splu(Kf, permc_spec="MMD_AT_PLUS_A")
        c = 0.0; dc = np.zeros(ne)
        for l, F in enumerate(LC):
            u = lu.solve(F[free]); U[l][free] = u; ue = U[l][ed]; ce = np.einsum("ei,ij,ej->e", ue, KE, ue); c += float((Ee * ce).sum()); dc += -pen * (1 - Emin) * x ** (pen - 1) * ce
        dc = filt(x * dc) / np.maximum(x, 1e-3)
        lo, hi = 0.0, 1e9
        while (hi - lo) / (hi + lo + 1e-30) > 1e-4:
            lm = 0.5 * (lo + hi); xn = np.clip(x * np.sqrt(np.maximum(-dc, 0) / lm), np.maximum(x - 0.2, 1e-3), np.minimum(x + 0.2, 1.0)); xn = np.where(vo, 1e-3, np.where(so, 1.0, xn))
            if xn.sum() > target: lo = lm
            else: hi = lm
        ch = float(np.abs(xn - x).max()); x = xn; hist.append(c); print(it, "Nachgiebigkeit", round(c, 4), "Aenderung", round(ch, 3), round(time.time() - t0), "s", flush=True)
        if it > 25 and ch < 0.02: break
    rho = x.reshape(nx, ny, nz); vol = float((rho > 0.5).sum()) * h ** 3 / 1000.0
    np.savez_compressed(os.path.join(OUT, f"topo13o{tag}.npz"), rho=rho, h=h, box=np.array([x0, x1, y0, y1, z0, z1]), void=void, solid=solid)
    # Vergleich: der Traeger des Modells auf demselben Netz
    ref = voxel(M.kopftraeger()) & ~void
    def nachg(xr):
        Ee = Emin + xr ** pen * (1 - Emin); Kg = sp.coo_matrix(((KE.ravel()[None, :] * Ee[:, None]).ravel(), (iK, jK)), shape=(3 * nn, 3 * nn)).tocsr(); Kf = Kg[free][:, free].tocsc(); lu = splu(Kf, permc_spec="MMD_AT_PLUS_A"); c = 0.0
        for F in LC: u = lu.solve(F[free]); c += float(F[free] @ u)
        return c
    c_opt = nachg(np.where(rho.ravel() > 0.5, 1.0, 1e-3)); c_ref = nachg(np.where(ref.ravel(), 1.0, 1e-3))
    res = dict(netz=[nx, ny, nz], kante=h, volumenanteil=vf, iterationen=len(hist) or int(os.environ.get("TOPO_FERTIG", "0")), volumen_cm3=round(vol, 1), masse_g=round(vol * 1.2, 1), nachgiebigkeit_opt=round(c_opt, 4), nachgiebigkeit_traeger_modell=round(c_ref, 4),
               volumen_traeger_modell_cm3=round(float(ref.sum()) * h ** 3 / 1000.0, 1), masse_traeger_modell_g=round(float(ref.sum()) * h ** 3 / 1000.0 * 1.2, 1), lastfaelle="0,40 kg x 30 m/s2 in x, y; z zusaetzlich 20 N; Angriff im Schwerpunkt des INDX", sekunden=round(time.time() - t0))
    M._save("topo" + tag, res); print(json.dumps(res, indent=1, ensure_ascii=False))
    try:
        from skimage import measure
        pad = np.pad(rho, 1, constant_values=0.0); v, f, n_, _ = measure.marching_cubes(pad, 0.5, spacing=(h, h, h)); v = v + np.array([x0 - h / 2 - h / 2, y0 - h / 2 - h / 2, z0 - h / 2 - h / 2])
        with open(os.path.join(OUT, f"D5X-TC_v13o_INDX-Halter_Topologie{tag}.stl"), "w") as fh:
            fh.write("solid halter\n")
            for t in f:
                a, b, c_ = v[t]; nrm = np.cross(b - a, c_ - a); nrm = nrm / (np.linalg.norm(nrm) + 1e-12); fh.write(f"facet normal {nrm[0]:.4f} {nrm[1]:.4f} {nrm[2]:.4f}\n outer loop\n")
                for p in (a, b, c_): fh.write(f"  vertex {p[0]:.3f} {p[1]:.3f} {p[2]:.3f}\n")
                fh.write(" endloop\nendfacet\n")
            fh.write("endsolid halter\n")
        print("STL geschrieben", len(f), "Dreiecke")
    except Exception as e: print("kein STL:", e)
if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 2.5, float(sys.argv[2]) if len(sys.argv) > 2 else 0.14)
