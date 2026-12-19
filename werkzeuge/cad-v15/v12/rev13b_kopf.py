"""D5X-TC Entwurf v13b - Kopf: Korrekturen zu v13 nach den Markierungen des Nutzers (01.12. abends) und Plattenvarianten (NUR Entwurf, aendert head12 nicht).
   D5X_VAR=v12 python3 -m v12.rev13b_kopf [pose] [--step]     Baugruppe 2 mit den v13b-Kopfteilen
   D5X_VAR=v12 python3 -m v12.rev13b_kopf massen              Massen aller Plattenvarianten -> out/rev13b_kopf.json
   D5X_VAR=v12 python3 -m v12.rev13b_kopf fe [name ...]       FE (NGSolve) der Varianten: Eigenfrequenzen, Duese je m/s2, Spannung bei 1 m/s2 -> out/rev13b_kopf.json
Aenderungen gegen v13:
 1. Vordere Gelenke A2 / B1: feste Achse 2 des Kreuzgelenks gedreht (Richtung +x statt -132 Grad, B1 gespiegelt). Damit liegen Wangen und Fuss des Bocks
    ganz auf dem Plattenlappen und 1,5 vom Filamentspalt weg (v13: Fuss ragte 1,9 in den Spalt und ueber den Lappenrand). Winkel im Betrieb alpha -49 ... +49, beta 48,8
    (Anschlag Option C: alpha 74, beta 60,5 -> Reserve > 11 Grad; Luft Armgabel / Wange 0,46 statt 0,6 ... 1). Schrauben M3 10 statt 11,5 von der Fussmitte
    (Randabstand in der CFK-Platte 4,4).
 2. Kopftraeger: untere Enden der Wangen geschlossen - Feld unter z 72 voll (dort sitzen die Zapfen der Anschraubplatte), hintere untere Ecke schraeg
    abgesetzt und R 5 gerundet; Fachwerkfenster nur noch oberhalb.
 3. Gelenkplatte 'moderat': Fachwerk wie v13, aber Stege 20 / 18 / 16 statt 13 / 12 / 11 und groessere Felder unter den Boecken (Nutzer: 'nicht ganz so aussparen').
    Varianten fuer den Vergleich: CFK voll (v12), CFK Fachwerk (v13), CFK moderat (v13b), Alu 7075 5 mm moderat, Alu 7075 4 mm voll."""
import math, os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from . import kreuz12 as KZ
# ---------------------------------------------------------------- 1. feste Achse 2 der vorderen Gelenke (vor jedem anderen Import setzen, der die Achsen liest)
ANG_FRONT = 0.0                   # Grad gegen +x (Kopf-System) fuer A2; B1 gespiegelt
LUG_F = 10.0                      # Schraube M3 vorn: 10 vom Fussmittelpunkt laengs der Achse 2
_W = KZ.axes()["kopf"]; W_V13 = {j: list(_W[j]["achse2"]) for j in range(6)}
def w_front(j, ang=ANG_FRONT):
    sg = 1.0 if j == 1 else -1.0; a = np.asarray(C7.AXE[j], float); a = a / np.linalg.norm(a)
    w = np.array([math.cos(math.radians(ang)), sg * math.sin(math.radians(ang)), 0.0]); w = w - (w @ a) * a; return w / np.linalg.norm(w)
for _j in (1, 2): _W[_j]["achse2"] = [float(x) for x in w_front(_j)]
from . import head12 as H, norm12 as N, frame12 as F, rev13_kopf as R13
from .norm12 import loc, box, cyl, prism, cut, fuse
from .frame12 import hull2, OUT
M = H.M; ZPT, ZPB, TPL = H.Z_PT, H.Z_PB, H.T_PL
BLOCKS = R13.BLOCKS; foot = R13.foot; jframe = R13.jframe
def holes_of(js):
    """Schrauben (M3 von unten) und Stifte (D 3) eines Bocks, 2D - vorn mit LUG_F."""
    scr, pin = [], []
    for j in js:
        _, m, e = foot(j); lug = LUG_F if len(js) == 1 else R13.LUG; scr += [m + e * lug, m - e * lug]
        if len(js) == 1: pin += [m + e * R13.PIN_OFF[j], m - e * R13.PIN_OFF[j]]
        else: pin += [m]
    return scr, pin
R13.holes_of = holes_of           # block() / plate13() von v13 benutzen ab hier die neue Lochlage
block = R13.block
_c = {}

# ---------------------------------------------------------------- 3. Gelenkplatte: Bereich mit Stegbreiten als Parameter
def plate_region(ribs=(20.0, 18.0, 16.0), pad=9.0):
    k = ("reg", ribs, pad)
    if k not in _c:
        old = cq.Solid.extrudeLinear(cq.Face.makeFromWires(H.outline()), cq.Vector(0, 0, -TPL)).translate((0, 0, ZPT))
        R = old.intersect(box(-60, 26, -120, 120, ZPB - 1, ZPT + 1)).fuse(box(26, 74, -52, 52, ZPB, ZPT))
        ang = np.linspace(0, 2 * math.pi, 18, endpoint=False)
        for name, js in BLOCKS[:2]:
            sc, pi = holes_of(js); cloud = []
            for j in js: cloud += list(foot(j)[0])
            cloud += sc + pi
            cl2 = [p + pad * np.array([math.cos(t), math.sin(t)]) for p in cloud for t in ang]; R = R.fuse(prism([tuple(p) for p in hull2(np.array(cl2))], ZPB, ZPT))
        for sg in (1, -1):
            S = lambda p: (p[0], sg * p[1])
            mR0, mR5 = foot(0 if sg > 0 else 3)[1], foot(5 if sg > 0 else 4)[1]
            R = R.fuse(R13._rib(S((66, 44)), (mR0[0], mR0[1]), ribs[0])).fuse(R13._rib(S((70, 12)), (mR5[0], mR5[1]), ribs[1]))
        mR5, mR4 = foot(5)[1], foot(4)[1]
        R = R.fuse(R13._rib((mR5[0] + 4, mR5[1] - 6), (mR4[0] + 4, mR4[1] + 6), ribs[2]))
        _c[k] = R.intersect(old).clean()
    return _c[k]
def _finish(reg, z0, z1, windows=True):
    """Kontur glaetten (aussen R 4, innen R 6), Fenster, Bohrungen.  Platte von z0 bis z1 (Oberseite z1 = ZPT)."""
    top = max([f for f in reg.Faces() if f.normalAt().z > 0.99], key=lambda f: f.Area())
    def opn(w, r): return w.offset2D(-r, "arc")[0].offset2D(r, "arc")[0]
    def cls(w, r): return w.offset2D(r, "arc")[0].offset2D(-r, "arc")[0]
    ow = cls(opn(top.outerWire(), 4.0), 6.0); iw = [opn(w, 4.0) for w in top.innerWires()]
    p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(ow.translate((0, 0, z0 - ZPT)), [w.translate((0, 0, z0 - ZPT)) for w in iw]), cq.Vector(0, 0, z1 - z0))
    p = p.cut(R13._win_xy([(16.0, -14.0), (56.0, -14.0), (56.0, 14.0), (16.0, 14.0)], z0, z1, 3.0))
    if windows:
        for sg in (1, -1):
            p = p.cut(R13._win_xy([(47.0, sg * 20.0), (70.0, sg * 20.0), (70.0, sg * 34.0), (47.0, sg * 34.0)], z0, z1, 4.0))
            p = p.cut(R13._win_xy([(-2.0, sg * 17.0), (12.0, sg * 17.0), (12.0, sg * 30.0), (-2.0, sg * 30.0)], z0, z1, 4.0))
    for _, js in BLOCKS:
        sc, pi = holes_of(js)
        for q in sc: p = p.cut(cyl((q[0], q[1], z0 - 1), (q[0], q[1], z1 + 1), 1.6))
        for q in pi: p = p.cut(cyl((q[0], q[1], z0 - 1), (q[0], q[1], z1 + 1), 1.5))
    for (x, y) in H.FL_SCR: p = p.cut(cyl((x, y, z0 - 1), (x, y, z1 + 1), 2.15))
    for (x, y) in H.HS_SCR: p = p.cut(cyl((x, y, z0 - 1), (x, y, z1 + 1), 1.6))
    S = p.Solids(); assert len(S) == 1, len(S); return S[0]
def plate_full(t=TPL):
    """Voller Umriss v12 (nur INDX-Fenster 40 x 28 und hinteres Fenster 40 x 60 wie v12), Dicke t, Oberseite ZPT; Bohrbild v13b."""
    k = ("full", t)
    if k not in _c:
        p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(H.outline()), cq.Vector(0, 0, -t)).translate((0, 0, ZPT)).cut(box(16, 56, -14, 14, ZPT - t - 1, ZPT + 1)).cut(box(88, 128, -30, 30, ZPT - t - 1, ZPT + 1))
        for _, js in BLOCKS:
            sc, pi = holes_of(js)
            for q in sc: p = p.cut(cyl((q[0], q[1], ZPT - t - 1), (q[0], q[1], ZPT + 1), 1.6))
            for q in pi: p = p.cut(cyl((q[0], q[1], ZPT - t - 1), (q[0], q[1], ZPT + 1), 1.5))
        for (x, y) in H.FL_SCR: p = p.cut(cyl((x, y, ZPT - t - 1), (x, y, ZPT + 1), 2.15))
        for (x, y) in H.HS_SCR: p = p.cut(cyl((x, y, ZPT - t - 1), (x, y, ZPT + 1), 1.6))
        _c[k] = p.Solids()[0]
    return _c[k]
VARIANTS = {   # Name: (Geometrie-Funktion, Werkstoff, Dicke)
    "CFK 7 voll (v12)": (lambda: plate_full(7.0), "cfk", 7.0),
    "CFK 7 Fachwerk (v13)": (lambda: R13.plate13(), "cfk", 7.0),
    "CFK 7 moderat (v13b)": (lambda: plate13b(), "cfk", 7.0),
    "Alu 7075 5 moderat": (lambda: plate13b(5.0), "al", 5.0),
    "Alu 7075 4 voll": (lambda: plate_full(4.0), "al", 4.0)}
def plate13b(t=TPL):
    k = ("p13b", t)
    if k not in _c: _c[k] = _finish(plate_region(), ZPT - t, ZPT)
    return _c[k]

# ---------------------------------------------------------------- 2. Kopftraeger: Wangen unten geschlossen
Z_SOLID = 72.0
WANGE_WIN = R13.truss_windows(38.7, 63.0, Z_SOLID, 151.0, (Z_SOLID, 151.0), (111.5,), 2.5)
def _wange(sh, y0, y1):
    zf = ZPB - H.T_FL
    s = sh.fuse(box(40, 60, y0, y1, 70, zf - 24)).clean()                                         # v12-Fenster zu
    corner = cq.Workplane("XZ").polyline([(46.0, 17.0), (70.0, 17.0), (70.0, 66.0)]).close().extrude(-(y1 - y0) - 2).translate((0, y0 - 1, 0)).val()
    s = s.cut(corner)                                                                                 # hintere untere Ecke schraeg ab (46 / 18,5 -> 68 / 63)
    try:
        s = cq.Workplane("XY").add(s).edges("|Y").edges(cq.selectors.BoxSelector((40.0, y0 - 1, 10.0), (70.0, y1 + 1, 30.0))).fillet(5.0).val()
    except Exception: pass
    for w in WANGE_WIN: s = s.cut(R13._win_xz(w, y0, y1))
    return s.clean()
def carrier13b():
    if "car" not in _c:
        out = []
        for nm, sh, bz, dm in R13.carrier13():
            if "Wange" in nm:
                y0, y1 = (26.0, 32.0) if "rechts" in nm else (-32.0, -26.0)
                base = [s for n_, s, _, _ in H.carrier_plates() if n_ == nm][0]
                sh = _wange(base, y0, y1); dm = "34,3 x 139,5 x 6; unten bis z 72 voll, Ecke schraeg + R 5; 3 Fachwerkfenster (Stege 5); 6 Zapfen / Schlitze 10"
            out.append((nm, sh.Solids()[0] if len(sh.Solids()) == 1 else sh, bz, dm))
        _c["car"] = out
    return _c["car"]

# ---------------------------------------------------------------- Baugruppe v13b
def build(pose="ref", plate=None):
    A = H.build(pose); A.parts = [p for p in A.parts if not p["name"].startswith(R13.NEW_KOPF)]
    sp = C7.POSES[pose]; Rh = C7.rot_tilt(sp["head"][0] - 90.0, sp["head"][1]); tcp5 = C7.v5(sp["tcp"]); RK = C7.RZ @ Rh; tK = C7.RZ @ tcp5
    K = lambda p: RK @ np.asarray(p, float) + tK
    A.add("Gelenkplatte", "Kopf", plate or plate13b(), RK, tK, col="cfk", bez="Gelenkplatte CFK 7 v13b (Fachwerk moderat)", mat="CFK-Platte 7 mm Vollmaterial, quasiisotrop (0 / 90 / +-45), gefraest", dim="Umriss innerhalb v12; 12 x D 3,2, 6 x D 3 F7, 4 x D 4,3, 2 x D 3,2; Fenster 40 x 28")
    for nm, js in BLOCKS:
        A.add(nm, "Kopf", block(js), RK, tK, col="cnc", key=("bk13b", js), bez=nm.replace("_", " ").replace("Gelenkbock", "Gelenkbock v13b"), mat="EN AW-7075 T6, 5-Achs-gefraest", dim=f"{2 * len(js)} x D 7 H7 (MR74); {2 * len(js)} x M3 x 3; 2 x D 3 H7 (Stift)")
        sc, pi = holes_of(js)
        for i, q in enumerate(sc): A.screw(f"Schraube_{nm}_{i}", "M3", 10, K((q[0], q[1], ZPB)), -RK[:, 2], grp="Kopf")
        for i, q in enumerate(pi): A.at(f"Stift_{nm}_{i}", "Kopf", N.pin(3.0, 8.0), K((q[0], q[1], ZPB + 2.0)), RK[:, 2], RK[:, 0], col="steel", key="pin3", bez="Zylinderstift 3 m6 x 8 (im Bock eingepresst)", norm="ISO 8734 3x8", mat="Stahl gehaertet", src="Normmass modelliert")
    for nm, sh, bz, dm in carrier13b(): A.add(nm, "Kopf", sh, RK, tK, col="cfk", bez=bz + " (v13b)", mat="CFK-Platte Vollmaterial, quasiisotrop, gefraest; verzapft und verklebt (2K-Epoxid)", dim=dm)
    return A

# ---------------------------------------------------------------- Massen, FE mit Spannungen, Kopfmasse -> Dynamik
RHO = dict(cfk=1.55e-3, al=2.81e-3)
JS = os.path.join(OUT, "rev13b_kopf.json")
def _load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def _save(o): json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1)
def massen():
    o = _load(); m = {}
    for nm, (fn, mt, t) in VARIANTS.items(): m[nm] = round(fn().Volume() * RHO[mt], 1)
    car = {"Traeger v12": sum(sh.Volume() for _, sh, _, _ in H.carrier_plates()) * RHO["cfk"], "Traeger v13": sum(sh.Volume() for _, sh, _, _ in R13.carrier13()) * RHO["cfk"],
           "Traeger v13b": sum(sh.Volume() for _, sh, _, _ in carrier13b()) * RHO["cfk"]}
    bl = sum(block(js).Volume() for _, js in BLOCKS) * RHO["al"]
    o["massen"] = dict(platte_g=m, traeger_g={k: round(v, 1) for k, v in car.items()}, boecke_g=round(bl, 1), einzel_boecke=[(nm, round(block(js).Volume() * RHO["al"], 1)) for nm, js in BLOCKS]); _save(o); return o["massen"]
def fe_geo(names):
    from . import kopf_fe12 as KF
    exp = lambda s, n: cq.exporters.export(cq.Workplane(obj=s), os.path.join(KF.FE, n + ".step"))
    def simple_plate(pl):
        S = pl
        for j in range(6):
            Rb, c = jframe(j); d = -np.asarray(C7.AXE[j], float); S = S.fuse(cyl(c + d * H.SEAT, c - Rb[:, 2] * ((c[2] - ZPT) / Rb[2, 2] + 0.5), 5.6))
        return S.clean()
    files = {}
    for nm in names:
        fn, mt, t = VARIANTS[nm]; key = "pl13b_" + "".join(ch for ch in nm if ch.isalnum())[:24]; exp(simple_plate(fn()), key); files[nm] = key
    c1 = None
    for _, sh, _, _ in carrier13b(): c1 = sh if c1 is None else c1.fuse(sh)
    exp(c1.clean(), "traeger_v13b")
    for dz in (2.0, 3.0):                                     # duennere Alu-Platte: Flanschplatte des Traegers um dz dicker (Oberkante bleibt an der Plattenunterseite)
        exp(c1.fuse(cut(box(H.X_PAD, 72, -50, 50, ZPB, ZPB + dz), box(H.X_PAD - 1, 56, -14, 14, ZPB - 1, ZPB + dz + 1))).clean(), f"traeger_v13b_fl{dz:.0f}")
    exp(box(*KF.DUMMY), "indx")
    info = json.load(open(os.path.join(KF.FE, "info.json"))) if os.path.exists(os.path.join(KF.FE, "info.json")) else {}
    from . import dyn12 as D
    _, hx = D.setup(); k = hx.ik((0.0, 0.0, 100.0), np.eye(3))
    info["lager"] = [dict(sitz=[float(M.EFF_J[j][0]), float(M.EFF_J[j][1]), float(M.H_FRAME)], bolzen=[float(-x) for x in C7.AXE[j]], arm=[float(x) for x in np.asarray(k["arm"][j]) / np.linalg.norm(k["arm"][j])]) for j in range(6)]
    info["H"] = float(M.H_FRAME); json.dump(info, open(os.path.join(KF.FE, "info.json"), "w"), indent=1)
    return files
def fe_stress(mesh, fes, mats, region="plate", a_dir=(1, 0, 0), keep_out=9.0):
    """Statische Traegheitslast 1 m/s2 in a_dir: groesste Vergleichsspannung (von Mises) im Gebiet region, ohne die Kugeln um die Lagersitze (Einleitung als Feder - dort nicht aussagekraeftig)."""
    import ngsolve as ng
    from . import kopf_fe12 as KF
    info = json.load(open(os.path.join(KF.FE, "info.json"))); u, v = fes.TnT()
    E = mesh.MaterialCF({k: m[0] for k, m in mats.items()}); nu = mesh.MaterialCF({k: m[1] for k, m in mats.items()}); rho = mesh.MaterialCF({k: m[2] for k, m in mats.items()})
    mu = E / (2 * (1 + nu)); lam = E * nu / ((1 + nu) * (1 - 2 * nu)); eps = lambda w: 0.5 * (ng.Grad(w) + ng.Grad(w).trans)
    a = ng.BilinearForm(fes, symmetric=True); a += (2 * mu * ng.InnerProduct(eps(u), eps(v)) + lam * ng.Trace(eps(u)) * ng.Trace(eps(v))) * ng.dx
    X = ng.CoefficientFunction((ng.x, ng.y, ng.z)); cs = []
    for L in info["lager"]:
        c = np.array(L["sitz"]) + np.array(L["bolzen"]) * 12.0; cs.append(c); d = X - ng.CoefficientFunction(tuple(c)); chi = ng.IfPos(36.0 - ng.InnerProduct(d, d), 1.0, 0.0)
        V = ng.Integrate(chi, mesh, order=4); n = ng.CoefficientFunction(tuple(L["arm"])); a += 1e7 / max(V, 1e-9) * chi * ng.InnerProduct(u, n) * ng.InnerProduct(v, n) * ng.dx(bonus_intorder=4)
    a.Assemble(); f1 = ng.LinearForm(fes); f1 += -rho * 1000.0 * ng.InnerProduct(ng.CoefficientFunction(a_dir), v) * ng.dx; f1.Assemble()
    gf = ng.GridFunction(fes); gf.vec.data = a.mat.Inverse(fes.FreeDofs(), inverse="sparsecholesky") * f1.vec
    e_ = eps(gf); s = 2 * mu * e_ + lam * ng.Trace(e_) * ng.Id(3)
    vm = ng.sqrt(0.5 * ((s[0, 0] - s[1, 1]) ** 2 + (s[1, 1] - s[2, 2]) ** 2 + (s[2, 2] - s[0, 0]) ** 2) + 3 * (s[0, 1] ** 2 + s[1, 2] ** 2 + s[0, 2] ** 2))
    # Auswertung an den Knoten der Plattenelemente (Gebiet region), ausserhalb keep_out um die Lagersitze
    mat_names = mesh.GetMaterials(); P = []
    for el in mesh.Elements(ng.VOL):
        if mat_names[el.index] != region: continue
        vs = [mesh.vertices[vv.nr].point for vv in el.vertices]; P.append(np.mean(vs, axis=0))
    P = np.array(P); far = np.array([min(np.linalg.norm(p - c) for c in cs) > keep_out for p in P]); P = P[far]
    vals = np.asarray(vm(mesh(P[:, 0], P[:, 1], P[:, 2]))).ravel(); i = int(np.argmax(vals)); return round(float(vals[i]), 4), [round(float(x), 1) for x in P[i]]
def fe(names=None):
    from . import kopf_fe12 as KF
    names = names or list(VARIANTS); files = fe_geo(names); o = _load(); res = o.get("fe", {})
    CF = KF.MAT["CFK-Platte quasiisotrop"]; AL = KF.MAT["Alu 7075"]; IX = (20000.0, 0.35, KF.M_INDX * 1e-3 / ((KF.DUMMY[1] - KF.DUMMY[0]) * (KF.DUMMY[3] - KF.DUMMY[2]) * (KF.DUMMY[5] - KF.DUMMY[4])))
    for nm in names:
        fn, mt, t = VARIANTS[nm]; car = "traeger_v13b" if t >= 6.99 else f"traeger_v13b_fl{7.0 - t:.0f}"
        mesh, fes = KF.fe_model(dict(plate=files[nm], carrier=car, indx="indx"), maxh=6.0); mats = dict(plate=CF if mt == "cfk" else AL, carrier=CF, indx=IX)
        r = KF.fe_solve(mesh, fes, mats)
        for ax, d in (("x", (1, 0, 0)), ("y", (0, 1, 0)), ("z", (0, 0, 1))):
            s, p = fe_stress(mesh, fes, mats, "plate", d); r[f"vM_platte_MPa_je_ms2_{ax}"] = s; r[f"vM_ort_{ax}"] = p
        r["traeger"] = car; res[nm] = r; print(nm, r, flush=True); o["fe"] = res; _save(o)
    return res
def dynamik():
    """Kopfmasse je Plattenvariante -> erste Eigenfrequenz der Riemenantriebe (BRECO AT3 10, NEMA 17 60), sinnvolle Beschleunigung (2,9 f^2), Armkraefte - wie KRAFTSTUDIE v12."""
    from . import kraft12 as KR, dyn12 as D
    o = _load(); ms = o["massen"]; M_, hx = D.setup(); pts = D.grid(210.0)
    b = KR.BELTS["BRECO AT3 10 mm, Stahlcord"]; r = b["z"] * b["p"] / (2 * math.pi) * 1e-3; mcar = D.M_CAR - 0.040 + b["m"] * 2.9
    m_light = KR.SCEN["leichter Kopf (Platte 0,20 kg, Traeger 0,10 kg)"][0]; com = KR.SCEN["leichter Kopf (Platte 0,20 kg, Traeger 0,10 kg)"][1]
    ref = 0.200 + 0.100 + 0.062                                         # im 'leichten Kopf' enthalten: Platte 0,20, Traeger 0,10, Kugelbolzen 0,062 (heute Gelenkboecke)
    tr = ms["traeger_g"]["Traeger v13b"] / 1e3; bl = ms["boecke_g"] / 1e3; out = {}
    for nm, mpl in ms["platte_g"].items():
        m_eff = m_light - ref + mpl / 1e3 + tr + bl
        fm, _ = KR.freq(hx, pts, F.Z_DRIVE, F.Z_IDLER, b["EA"], r, m_eff, mcar, KR.MOT60["T"])
        row = dict(kopf_kg=round(m_eff, 3), f_riemen_Hz=(round(min(fm), 1), round(max(fm), 1)), a_sinnvoll_mm_s2=(round(2.9 * min(fm) ** 2, -2), round(2.9 * max(fm) ** 2, -2)),
                   armzug_10ms2_N=round(5.0 + 22.5 * m_eff, 1))          # linear zwischen KRAFTSTUDIE v12: 1,586 kg -> 40,7 N, 1,058 kg -> 28,8 N
        out[nm] = row; print(nm, row, flush=True)
    o["dynamik"] = out; _save(o); return out

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "ref"
    if a == "massen": print(json.dumps(massen(), indent=1, ensure_ascii=False)); sys.exit()
    if a == "fe": fe(sys.argv[2:] or None); sys.exit()
    if a == "dynamik": dynamik(); sys.exit()
    import time; t0 = time.time(); pose = a if a in C7.POSES else "ref"
    A = build(pose); print(len(A.parts), "Teile;", round(time.time() - t0, 1), "s")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v13b_Kopf.step"); print("STEP", round(F.to_step(A.parts, fn, "D5X-TC_v13b_Kopf") / 1e6, 2), "MB")
