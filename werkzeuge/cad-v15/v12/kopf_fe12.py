"""D5X-TC v12 - FE-Studie Kopf (Gelenkplatte + INDX-Traeger) in verschiedenen Werkstoffen und Bauweisen.  NUR Rechnung - aendert kein CAD-Modul.
  D5X_VAR=v12 python3 -m v12.kopf_fe12 geo      CadQuery: Geometrie (v12 und Konzepte) als STEP nach v12/out/fe/, dazu Lager (Bolzensitze, Armrichtungen)
  python3 -m v12.kopf_fe12 fe [Variante ...]     NGSolve: Eigenfrequenzen, Durchsenkung der Duese je m/s2 und je N  -> v12/out/kopf_fe12.json
Modell: lineare Elastizitaet, Tetraeder 2. Ordnung.  Lager: je Bolzensitz eine Feder NUR in Armrichtung (Zweikraftstab; starr oder mit Arm- / Antriebssteifigkeit).
INDX als Ersatzblock (0,405 kg mit CPAP-Kanaelen, E 20 GPa) an der Anschraubflaeche.  Einheiten mm, N, t -> Hz."""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); FE = os.path.join(HERE, "out", "fe"); os.makedirs(FE, exist_ok=True); JS = os.path.join(HERE, "out", "kopf_fe12.json")
DUMMY = (-22.0, 28.7, -24.0, 24.0, 0.0, 130.0); M_INDX = 0.405

# ---------------------------------------------------------------- Geometrie (CadQuery)
def _outline():
    """Aussenkontur der v12-Gelenkplatte (Draht in z = 0) aus einer Scheibe der Plattenmitte."""
    import cadquery as cq
    from . import head12 as H; from .norm12 import box
    zt = H.M.H_FRAME - 10.0; p0 = H.plate(); sl = p0.cut(box(-400, 400, -400, 400, zt - 4.0, zt + 60)).cut(box(-400, 400, -400, 400, zt - 60, zt - 6.0))
    f = max([q for q in sl.Faces() if abs(q.normalAt().z) > 0.99], key=lambda q: q.Area()); return f.outerWire().translate((0, 0, -f.Center().z))
def clean_plate(thk=10.0, holes=False, drop=0.0):
    """Gelenkplatte fuer die FE: Umriss wie v12, Dicke thk (Oberseite bei H - 10), Fenster 40 x 28, 6 schraege Bolzenaugen - ohne Schraubenloecher und ohne Kleinstflaechen."""
    import cadquery as cq
    from . import head12 as H; from .norm12 import box, cyl
    from v7 import cad7 as C7
    M = H.M; zt = M.H_FRAME - 10.0 - drop
    p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(_outline()), cq.Vector(0, 0, -thk)).translate((0, 0, zt)).cut(box(16, 56, -14, 14, zt - thk - 1, zt + 1)).cut(box(88, 128, -30, 30, zt - thk - 1, zt + 1))
    for j in range(6):
        c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); d = -np.asarray(C7.AXE[j], float); p = p.fuse(cyl(c + d * H.SEAT, c + d * min(19.0 + 1.2 * drop, 9.0 + thk + 2.0 + 1.2 * drop), 5.6))
    return p.clean()
def concept_plate(t_skin=5.0, h_rib=22.0, t_rib=4.0):
    """Konzept 'gedruckte Gelenkplatte': Umriss und Bolzenaugen wie v12, Deckhaut t_skin (Oberseite unveraendert bei H - 10), darunter Rippen bis h_rib:
    Sechseck zwischen den Bolzen, Rahmen ueber dem Traegerflansch, Streben Flansch - Bolzen, Butzen D 18 unter jedem Bolzen.  Kopf-System."""
    import cadquery as cq
    from . import head12 as H; from .norm12 import box, cyl
    M = H.M; zt = M.H_FRAME - 10.0; full = cq.Solid.extrudeLinear(cq.Face.makeFromWires(_outline()), cq.Vector(0, 0, -h_rib)).translate((0, 0, zt))
    J = [np.array([M.EFF_J[j][0], M.EFF_J[j][1]]) for j in range(6)]; FLc = [np.array(q, float) for q in H.FL_SCR]; ribs = None
    def rib(a, b):
        nonlocal ribs
        a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; L = np.linalg.norm(d); n = np.array([-d[1], d[0]]) / L * t_rib / 2
        w = cq.Workplane("XY").polyline([tuple(a + n), tuple(b + n), tuple(b - n), tuple(a - n)]).close().extrude(-(h_rib - t_skin + 0.5)).val().translate((0, 0, zt - t_skin + 0.5)); ribs = w if ribs is None else ribs.fuse(w)
    for (i, j) in ((1, 0), (2, 3), (5, 4), (1, 2), (0, 5), (3, 4)): rib(J[i], J[j])
    rib((38, 42), (60, 42)); rib((38, -42), (60, -42)); rib((38, -42), (38, 42)); rib((60, -42), (60, 42))
    rib((38, 42), J[1]); rib((38, -42), J[2]); rib((60, 42), J[0]); rib((60, -42), J[3]); rib((60, 42), J[5]); rib((60, -42), J[4])
    for q in J: ribs = ribs.fuse(cyl((q[0], q[1], zt - h_rib), (q[0], q[1], zt - t_skin + 0.5), 9.0))
    for q in FLc: ribs = ribs.fuse(cyl((q[0], q[1], zt - h_rib), (q[0], q[1], zt - t_skin + 0.5), 6.0))
    ribs = ribs.intersect(full).cut(box(DUMMY[0] - 3, DUMMY[1], DUMMY[2] - 3, DUMMY[3] + 3, zt - h_rib - 1, zt - t_skin + 1)).cut(box(16, 56, -14, 14, zt - h_rib - 1, zt + 1)).cut(box(88, 128, -30, 30, zt - h_rib - 1, zt + 1))
    body = clean_plate(t_skin).fuse(ribs).clean(); S = body.Solids(); return max(S, key=lambda q: q.Volume()) if len(S) > 1 else body
def concept_carrier(wall=8.0, zflange=None):
    """Konzept 'gedruckter INDX-Traeger': wie v12, aber Wangen / Rueckwand `wall` dick, geschlossene Rueckwand mit kleinem Fenster, Flansch 10; Flanschoberseite bei zflange."""
    from . import head12 as H; from .norm12 import box, cyl, fuse, cut
    M = H.M; zt = (M.H_FRAME - 20.0) if zflange is None else zflange; X = H.X_PAD
    f = fuse(box(X, X + 8, -32 - (wall - 6), 32 + (wall - 6), 18.5, 62.0), box(X, 70, 26, 26 + wall, 18.5, zt), box(X, 70, -26 - wall, -26, 18.5, zt), box(70 - wall, 70, -26, 26, 62, zt), box(X, 74, -52, 52, zt - 10, zt))
    f = cut(f, box(60, 72, -12, 12, 80, zt - 30), box(16, 56, -14, 14, zt - 11, zt + 1))
    for (y, z) in H.MNT: f = f.cut(cyl((X - 1, y, z), (X + 9, y, z), 1.7))
    for (x, y) in H.FL_SCR: f = f.cut(cyl((x, y, zt - 11), (x, y, zt + 1), 2.25))
    return f
def geo():
    os.environ.setdefault("D5X_VAR", "v12")
    import cadquery as cq
    from . import head12 as H, dyn12 as D; from .norm12 import box
    from v7 import cad7 as C7
    M = H.M; exp = lambda s, n: cq.exporters.export(cq.Workplane(obj=s), os.path.join(FE, n + ".step"))
    info = dict(vol={})
    def put(s, n): exp(s, n); info["vol"][n] = round(s.Volume() / 1000.0, 1)
    put(clean_plate(10.0), "platte_v12"); put(H.carrier(), "traeger_v12"); put(box(*DUMMY), "indx")
    for nm, kw in (("platte_rippen22", dict(t_skin=5.0, h_rib=22.0, t_rib=4.0)), ("platte_rippen30", dict(t_skin=4.0, h_rib=30.0, t_rib=4.0))):
        p = concept_plate(**kw); put(p, nm); zb = M.H_FRAME - 10.0 - kw["h_rib"]; put(concept_carrier(8.0, zb), nm.replace("platte", "traeger"))
    put(concept_carrier(8.0), "traeger_wand8"); put(clean_plate(7.0, drop=3.0), "platte_duenn7")
    _, hx = D.setup(); k = hx.ik((0.0, 0.0, 100.0), np.eye(3))
    info["lager"] = [dict(sitz=[float(M.EFF_J[j][0]), float(M.EFF_J[j][1]), float(M.H_FRAME)], bolzen=[float(-x) for x in C7.AXE[j]], arm=[float(x) for x in np.asarray(k["arm"][j]) / np.linalg.norm(k["arm"][j])]) for j in range(6)]
    info["H"] = float(M.H_FRAME); json.dump(info, open(os.path.join(FE, "info.json"), "w"), indent=1); print(json.dumps(info["vol"], indent=1))

# ---------------------------------------------------------------- FE (NGSolve)
MAT = {  # E N/mm2, Querkontraktion, Dichte t/mm3
    "Alu 7075": (71700.0, 0.33, 2.81e-9), "Magnesium AZ31": (45000.0, 0.35, 1.78e-9),
    "PA12 SLS (20 Grad C)": (1650.0, 0.40, 0.93e-9), "PA12 SLS (60 Grad C, E halbiert - Annahme)": (825.0, 0.40, 0.93e-9), "PA12-GF SLS (PA 3200 GF)": (3200.0, 0.38, 1.22e-9),
    "PA-CF FDM (E 5 GPa in der Schichtebene)": (5000.0, 0.38, 1.15e-9), "PPA-CF / PPS-CF FDM (E 8 GPa)": (8000.0, 0.38, 1.25e-9),
    "CFK-Platte quasiisotrop": (50000.0, 0.30, 1.55e-9), "CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte": (24400.0, 0.30, 0.45e-9),
    "Alu 7075 mit Taschen (Haut 3, Rippen 3 / 25) - Ersatzwerte": (19000.0, 0.33, 1.29e-9),
    "CFK-Sandwich 7 (2 x 1 mm CFK, Kern 5) - Ersatzwerte": (31800.0, 0.30, 0.60e-9)}
def fe_model(parts, maxh=7.0, order=2):
    import netgen.occ as occ, ngsolve as ng
    shp = []
    for nm, fn in parts.items():
        g = occ.OCCGeometry(os.path.join(FE, fn + ".step")); g.Heal(tolerance=0.02, fixsmalledges=True, fixspotstripfaces=True, sewfaces=True, makesolids=True)
        s = g.shape; s = occ.Glue(s.solids) if len(s.solids) > 1 else s.solids[0]; s.mat(nm); s.maxh = 25.0 if nm == 'indx' else maxh; shp.append(s)
    mesh = ng.Mesh(occ.OCCGeometry(occ.Glue(shp)).GenerateMesh(maxh=maxh, grading=0.4)); mesh.Curve(1)
    fes = ng.VectorH1(mesh, order=order); return mesh, fes
def fe_solve(mesh, fes, mats, k_arm=None, nmodes=4):
    """mats: {Gebietsname: (E, nu, rho)}.  k_arm: Federsteifigkeit je Arm in N/mm (None = starr)."""
    import ngsolve as ng, scipy.sparse as sp, scipy.sparse.linalg as spl
    info = json.load(open(os.path.join(FE, "info.json"))); u, v = fes.TnT()
    E = mesh.MaterialCF({k: m[0] for k, m in mats.items()}); nu = mesh.MaterialCF({k: m[1] for k, m in mats.items()}); rho = mesh.MaterialCF({k: m[2] for k, m in mats.items()})
    mu = E / (2 * (1 + nu)); lam = E * nu / ((1 + nu) * (1 - 2 * nu)); eps = lambda w: 0.5 * (ng.Grad(w) + ng.Grad(w).trans)
    a = ng.BilinearForm(fes, symmetric=True); a += (2 * mu * ng.InnerProduct(eps(u), eps(v)) + lam * ng.Trace(eps(u)) * ng.Trace(eps(v))) * ng.dx
    X = ng.CoefficientFunction((ng.x, ng.y, ng.z)); vols = []
    for L in info["lager"]:
        c = np.array(L["sitz"]) + np.array(L["bolzen"]) * 12.0; d = X - ng.CoefficientFunction(tuple(c)); chi = ng.IfPos(36.0 - ng.InnerProduct(d, d), 1.0, 0.0)
        V = ng.Integrate(chi, mesh, order=4); vols.append(V); n = ng.CoefficientFunction(tuple(L["arm"])); kk = (k_arm if k_arm else 1e7) / max(V, 1e-9)
        a += kk * chi * ng.InnerProduct(u, n) * ng.InnerProduct(v, n) * ng.dx(bonus_intorder=4)
    m = ng.BilinearForm(fes, symmetric=True); m += rho * ng.InnerProduct(u, v) * ng.dx
    a.Assemble(); m.Assemble()
    inv = a.mat.Inverse(fes.FreeDofs(), inverse="sparsecholesky"); t1 = a.mat.CreateColVector(); t2 = a.mat.CreateColVector(); t3 = a.mat.CreateColVector(); n = a.mat.height
    def mv(x): t1.FV().NumPy()[:] = x; t2.data = m.mat * t1; t3.data = inv * t2; return t3.FV().NumPy().copy()
    ev = spl.eigs(spl.LinearOperator((n, n), matvec=mv, dtype=float), k=nmodes, which="LM", return_eigenvectors=False, tol=1e-6); f = np.sort(np.sqrt(1.0 / np.abs(ev.real)) / (2 * math.pi))
    gf = ng.GridFunction(fes); res = dict(f_Hz=[round(float(x), 1) for x in f], lagervolumen=[round(x, 0) for x in vols]); tip = mesh(0.0, 0.0, 1.0)
    masses = {k: float(ng.Integrate(mesh.MaterialCF({k: mats[k][2]}, default=0.0), mesh)) * 1e3 for k in mats}; res["masse_kg"] = {k: round(x, 3) for k, x in masses.items()}
    for nm, dirv in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
        f1 = ng.LinearForm(fes); f1 += -rho * 1000.0 * ng.InnerProduct(ng.CoefficientFunction(dirv), v) * ng.dx; f1.Assemble()        # Traegheitslast bei 1 m/s2 = 1000 mm/s2
        gf.vec.data = inv * f1.vec; d = np.array(gf(tip)); res[f"duese_um_je_ms2_{nm}"] = round(float(np.linalg.norm(d)) * 1e3, 2)
    return res
def fe(names=None):
    out = json.load(open(JS)) if os.path.exists(JS) else {}
    AL = MAT["Alu 7075"]; IX = (20000.0, 0.35, M_INDX * 1e-3 / ((DUMMY[1] - DUMMY[0]) * (DUMMY[3] - DUMMY[2]) * (DUMMY[5] - DUMMY[4])))
    geos = {"v12": dict(plate="platte_v12", carrier="traeger_v12", indx="indx"), "rippen22": dict(plate="platte_rippen22", carrier="traeger_rippen22", indx="indx"),
            "rippen30": dict(plate="platte_rippen30", carrier="traeger_rippen30", indx="indx"), "wand8": dict(plate="platte_v12", carrier="traeger_wand8", indx="indx"), "wand8d": dict(plate="platte_duenn7", carrier="traeger_wand8", indx="indx"), "v12d": dict(plate="platte_duenn7", carrier="traeger_v12", indx="indx")}
    runs = [("v12", "Alu 7075", "Alu 7075"), ("v12", "PA12 SLS (20 Grad C)", "Alu 7075"), ("v12", "Alu 7075", "PA12 SLS (20 Grad C)"), ("v12", "PA12 SLS (20 Grad C)", "PA12 SLS (20 Grad C)"),
            ("v12", "PPA-CF / PPS-CF FDM (E 8 GPa)", "PPA-CF / PPS-CF FDM (E 8 GPa)"), ("v12", "CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte", "Alu 7075"),
            ("v12", "Alu 7075 mit Taschen (Haut 3, Rippen 3 / 25) - Ersatzwerte", "Alu 7075"), ("v12", "Magnesium AZ31", "Magnesium AZ31"), ("v12", "CFK-Platte quasiisotrop", "Alu 7075")]
    for g in ("rippen22", "rippen30"):
        for mt in ("PA12 SLS (20 Grad C)", "PA12 SLS (60 Grad C, E halbiert - Annahme)", "PA12-GF SLS (PA 3200 GF)", "PA-CF FDM (E 5 GPa in der Schichtebene)", "PPA-CF / PPS-CF FDM (E 8 GPa)"): runs.append((g, mt, mt))
    runs += [("wand8", "CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte", "PPA-CF / PPS-CF FDM (E 8 GPa)"), ("wand8", "CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte", "PA12-GF SLS (PA 3200 GF)")]
    runs += [("wand8d", "CFK-Sandwich 7 (2 x 1 mm CFK, Kern 5) - Ersatzwerte", "PPA-CF / PPS-CF FDM (E 8 GPa)"), ("wand8d", "CFK-Sandwich 7 (2 x 1 mm CFK, Kern 5) - Ersatzwerte", "Alu 7075")]
    runs += [("wand8d", "CFK-Platte quasiisotrop", "PPA-CF / PPS-CF FDM (E 8 GPa)"), ("v12d", "CFK-Platte quasiisotrop", "CFK-Platte quasiisotrop"), ("v12d", "CFK-Platte quasiisotrop", "Alu 7075")]
    cache = {}
    for (g, mp, mc) in runs:
        if names and g not in names: continue
        if f"{g} | Platte: {mp} | Traeger: {mc}" in out and os.environ.get("FE_NEU") != "1": continue
        key = f"{g} | Platte: {mp} | Traeger: {mc}"
        if g not in cache: cache[g] = fe_model(geos[g]); print(g, "ne", cache[g][0].ne, "ndof", cache[g][1].ndof, flush=True)
        mesh, fes = cache[g]; r = fe_solve(mesh, fes, dict(plate=MAT[mp], carrier=MAT[mc], indx=IX)); r.update(geo=g, platte=mp, traeger=mc); out[key] = r; print(key, r, flush=True)
        json.dump(out, open(JS, "w"), ensure_ascii=False, indent=1)
    return out
if __name__ == "__main__":
    if sys.argv[1] == "geo": geo()
    else: fe(sys.argv[2:] or None)
