"""D5X-TC v12 - Gelenkstudie in 3D (Konzeptkoerper, KEIN Eingriff in die CAD-Module): Option B (geschlossenes Kugelgelenk) und Option C (Kreuzgelenk mit Lagern)
am Kopf (CFK-Sandwich-Platte dick / duenn, Traeger PPA-CF) und am Wagen; Durchdringungspruefung der echten Koerper in den aeussersten Lagen.
D5X_VAR=v12 python3 -m v12.gelenk3d12      ->  v12/out/gelenk3d12.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from .norm12 import loc, cyl, box
from . import head12 as H, frame12 as F, kopf_fe12 as KF, kraft12 as KR
from v7 import cad7 as C7
M = H.M; OUT = os.path.join(os.path.dirname(__file__), "out")
def rev(pts): return cq.Workplane("XZ").polyline([(float(a), float(b)) for a, b in pts]).close().revolve(360, (0, 0, 0), (0, 1, 0)).val()
def arc(R, a0, a1, n=8): return [(R * math.sin(math.radians(a)), R * math.cos(math.radians(a))) for a in np.linspace(a0, a1, n)]
def fz(z, x=None):
    """Drehmatrix: lokale z-Achse -> z, lokale x-Achse moeglichst -> x."""
    z = np.asarray(z, float); z = z / np.linalg.norm(z); x = np.array([1.0, 0, 0]) if x is None else np.asarray(x, float); x = x - (x @ z) * z
    if np.linalg.norm(x) < 1e-6: x = np.array([0, 1.0, 0]) - z[1] * z
    x = x / np.linalg.norm(x); return np.column_stack([x, np.cross(z, x), z])
ALU, STEEL, BRONZE, PEEK, CFK, PPA, LAG = "#B9C4D0", "#D9DCE0", "#C99A45", "#EADBA0", "#33363B", "#F0A85A", "#6D7C8C"

# ---------------------------------------------------------------- Option B: Kugel am Bolzen, Gehaeuse am Arm.  Lokal: Kugelmitte im Ursprung, Arm nach +z, Bolzen nach -z
BVAR = {"B16": dict(Rb=8.0, rn=2.0, rn2=2.0, e=13.0, gam=15.0, rsh=5.0, txt="Kugel 16, Hals 4"), "B127": dict(Rb=6.35, rn=1.75, rn2=1.75, e=11.0, gam=12.0, rsh=5.0, txt="Kugel 12,7, Hals 3,5"),
        "B127W": dict(Rb=6.35, rn=3.0, rn2=3.0, e=9.0, gam=15.0, rsh=3.0, rboss=7.0, txt="Kugel 12,7, Hals 6 (Bolzen v12)"), "B16W": dict(Rb=8.0, rn=2.0, rn2=2.0, e=13.0, gam=22.0, rsh=5.0, txt="Kugel 16, Hals 4")}
LIP = 0.8
_c = {}
def B_parts(var, Lt=60.0):
    if (var, Lt) in _c: return _c[(var, Lt)]
    p = BVAR[var]; Rb, rn, e, gam, rsh = p["Rb"], p["rn"], p["e"], p["gam"], p["rsh"]; g = math.radians(gam); zc = -Rb * math.sin(g); ro, rh, zt = Rb + 3.0, Rb + 1.8, Rb * 0.55
    ring = rev(arc(Rb, 90 + gam, 90, 6) + [(Rb + 0.15, 1.0), (rh, 1.0), (rh, 4.5), (ro, 4.5), (ro, -0.6), (Rb * math.cos(g) + 1.2, zc - LIP), (Rb * math.cos(g) + 0.3, zc - LIP)])
    seat = rev(arc(Rb, 22, 58, 8) + [(Rb + 0.1, Rb * math.cos(math.radians(58))), (Rb + 0.1, zt + 3.2), (Rb * math.sin(math.radians(22)), zt + 3.2)])
    spr = rev([(1.5, zt + 3.2), (Rb + 0.1, zt + 3.2), (Rb + 0.1, zt + 4.0), (1.5, zt + 4.0)])
    hous = rev([(Rb + 0.15, 1.0), (rh, 1.0), (rh, zt + 9.0), (4.0, zt + 9.0), (4.0, zt + 21.0), (0.0, zt + 21.0), (0.0, zt + 4.0), (Rb + 0.15, zt + 4.0)])
    tube = cyl((0, 0, zt + 9.0), (0, 0, zt + 9.0 + Lt), 5.0).cut(cyl((0, 0, zt + 8.0), (0, 0, zt + 10.0 + Lt), 4.0))
    ball = H.ball(Rb); zn = -math.sqrt(Rb ** 2 - rn ** 2); neck = (cq.Solid.makeCone(p["rn2"], rn, (e - 2.0) + zn, cq.Vector(0, 0, -e + 2.0), cq.Vector(0, 0, 1)) if p["rn2"] > rn else cyl((0, 0, -e + 2.0), (0, 0, zn), rn)).fuse(cyl((0, 0, zn - 0.01), (0, 0, zn + 0.6), rn)).fuse(cyl((0, 0, -e), (0, 0, -e + 2.0), rsh)); thr = cyl((0, 0, -e - 9.0), (0, 0, -e), 2.5)
    r = dict(fix=[("Kugel", ball, STEEL), ("Bolzen", neck.fuse(thr), STEEL)], mov=[("Gehaeuse", hous, ALU), ("Haltering", ring, BRONZE), ("Sitzring", seat, PEEK), ("Wellfeder", spr, LAG), ("Armrohr", tube, CFK)],
             fixc=neck, movc=hous.fuse(ring).fuse(tube), e=e, rsh=rsh, par=p)
    _c[(var, Lt)] = r; return r
# ---------------------------------------------------------------- Option C: Kreuzgelenk mit 4 x MR74 (4 x 7 x 2,5) + Drehlager 2 x MR105 im Arm.
# Lokal: Gelenkmitte im Ursprung; Achse 2 (fest) = x; Grundgabel nach -z (Anlage 9 unter der Mitte, Gewinde M5 wie der Kugelbolzen); Arm nach +z
CE = 13.0                                              # Gelenkmitte ueber der Anlageflaeche der Grundgabel
def C_parts(Lt=60.0):
    if ("C", Lt) in _c: return _c[("C", Lt)]
    base = None
    for s in (-1, 1):
        ch = box(min(s * 6, s * 9), max(s * 6, s * 9), -3.0, 3.0, -CE, 0.0).fuse(cyl((s * 6, 0, 0), (s * 9, 0, 0), 4.2)).cut(cyl((s * 5.5, 0, 0), (s * 9.5, 0, 0), 3.5)); base = ch if base is None else base.fuse(ch)
    base = base.fuse(box(-9, 9, -4.2, 4.2, -CE, -CE + 2.4)).fuse(cyl((0, 0, -CE - 9.0), (0, 0, -CE), 2.5)).clean()
    lb = None
    for s in (-1, 1):
        q = cyl((s * 6.2, 0, 0), (s * 8.7, 0, 0), 3.5).cut(cyl((s * 6.0, 0, 0), (s * 9.0, 0, 0), 2.0)); lb = q if lb is None else lb.fuse(q)
    cross = box(-5.5, 5.5, -4.0, 4.0, -3.5, 3.5).fuse(cyl((-9, 0, 0), (9, 0, 0), 2.0)).fuse(cyl((0, -7.5, 0), (0, 7.5, 0), 2.0)).clean()
    fork = None; ZB, ZT = 14.0, 17.5
    for s in (-1, 1):
        ch = box(-3.0, 3.0, min(s * 4.5, s * 7.5), max(s * 4.5, s * 7.5), 0.0, ZT).fuse(cyl((0, s * 4.5, 0), (0, s * 7.5, 0), 4.2)).cut(cyl((0, s * 4.0, 0), (0, s * 8.0, 0), 3.5)); fork = ch if fork is None else fork.fuse(ch)
    fork = fork.fuse(box(-3.5, 3.5, -7.5, 7.5, ZB, ZT)).fuse(cyl((0, 0, ZT), (0, 0, ZT + 11.0), 6.2)).cut(cyl((0, 0, ZT + 1.0), (0, 0, ZT + 12.0), 5.0)).clean()
    la = None
    for s in (-1, 1):
        q = cyl((0, s * 4.7, 0), (0, s * 7.2, 0), 3.5).cut(cyl((0, s * 4.5, 0), (0, s * 7.5, 0), 2.0)); la = q if la is None else la.fuse(q)
    ld = cyl((0, 0, ZT + 1.5), (0, 0, ZT + 5.5), 5.0).fuse(cyl((0, 0, ZT + 6.5), (0, 0, ZT + 10.5), 5.0)).cut(cyl((0, 0, ZT + 1.0), (0, 0, ZT + 11.0), 2.5))
    shaft = cyl((0, 0, ZT + 1.0), (0, 0, ZT + 11.5), 2.5).fuse(cyl((0, 0, ZT + 11.5), (0, 0, ZT + 13.0), 5.0)).fuse(cyl((0, 0, ZT + 13.0), (0, 0, ZT + 23.0), 4.0))
    tube = cyl((0, 0, ZT + 13.0), (0, 0, ZT + 13.0 + Lt), 5.0).cut(cyl((0, 0, ZT + 12.0), (0, 0, ZT + 14.0 + Lt), 4.0))
    r = dict(base=[("Grundgabel", base, ALU), ("Lager_Achse2", lb, LAG)], cross=[("Kreuz", cross, STEEL)], fork=[("Armgabel", fork, ALU), ("Lager_Achse1", la, LAG), ("Drehlager", ld, LAG), ("Armzapfen", shaft, STEEL), ("Armrohr", tube, CFK)],
             fixc=base, crossc=cross, movc=fork.fuse(tube))
    _c[("C", Lt)] = r; return r
def C_frames(a, w, u):
    """Grundgabel (z = a, x = w), Kreuz, Armgabel fuer die Armrichtung u.  Liefert (R_base, R_cross, R_fork, alpha, beta)."""
    a = a / np.linalg.norm(a); w = w - (w @ a) * a; w = w / np.linalg.norm(w); v = np.cross(a, w); al = math.atan2(u @ v, u @ a); zc = a * math.cos(al) + v * math.sin(al); yc = np.cross(zc, w)
    be = math.asin(max(-1.0, min(1.0, float(u @ w)))); Rb = np.column_stack([w, v, a]); Rc = np.column_stack([w, yc, zc]); Rf = np.column_stack([np.cross(yc, u), yc, u]); return Rb, Rc, Rf, math.degrees(al), math.degrees(be)

# ---------------------------------------------------------------- Kopf: CFK-Sandwich-Platte (dick 10 / duenn 7, Oberseite 10 / 13 unter der Gelenkebene) mit Hartpunkten
def plate(thk=10.0, drop=0.0, e=9.0, rb=5.6):
    key = ("pl", thk, drop, e, rb)
    if key not in _c:
        zt = M.H_FRAME - 10.0 - drop; p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(KF._outline()), cq.Vector(0, 0, -thk)).translate((0, 0, zt)).cut(box(16, 56, -14, 14, zt - thk - 1, zt + 1)).cut(box(88, 128, -30, 30, zt - thk - 1, zt + 1))
        hp = None
        for j in range(6):
            c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); d = -np.asarray(C7.AXE[j], float); d = d / np.linalg.norm(d); q = cyl(c + d * e, c + d * (e + thk + drop + 8.0), rb); hp = q if hp is None else hp.fuse(q)
        hp = hp.cut(box(-400, 400, -400, 400, zt - thk - 60, zt - thk)); _c[key] = (p.cut(hp), hp)
    return _c[key]
def head_parts(opt, thk=10.0, drop=0.0, pose=((0.0, 0.0, 150.0), None), Lt=70.0, indx=True, only=None):
    """Teileliste (Kopf-System) fuer die Ansicht: Platte, Hartpunkte, Traeger, INDX, 6 Gelenke mit Armstummel."""
    _, hx = KR.D.setup(); R0 = np.eye(3) if pose[1] is None else pose[1]; k = hx.ik(pose[0], R0); P = []
    e = BVAR[opt]["e"] if opt in BVAR else CE; rb = (BVAR[opt]["rsh"] + 0.6) if opt in BVAR else 10.0
    pl, hp = plate(thk, drop, e, rb); P += [dict(name="Platte", shape=pl, col=CFK, alpha=1.0), dict(name="Hartpunkte", shape=hp, col=ALU, alpha=1.0)]
    P.append(dict(name="Traeger", shape=KF.concept_carrier(8.0, M.H_FRAME - 10.0 - drop - thk), col=PPA, alpha=1.0))
    if indx: P.append(dict(name="INDX", shape=H.indx_head12().moved(loc(H.RS, (0, 0, 31.5))), col="#5E6067", alpha=1.0))
    W = json.load(open(KR.JS))["C_kreuzgelenk"]["kopf"]
    for j in range(6):
        if only is not None and j not in only: continue
        c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); a = np.asarray(C7.AXE[j], float); a = a / np.linalg.norm(a); u = R0.T @ np.asarray(k["arm"][j], float); u = u / np.linalg.norm(u)
        if opt in BVAR:
            B = B_parts(opt, Lt)
            for nm, s, col in B["fix"]: P.append(dict(name=f"{nm}_{j}", shape=s.moved(loc(fz(a), c)), col=col, alpha=1.0))
            for nm, s, col in B["mov"]: P.append(dict(name=f"{nm}_{j}", shape=s.moved(loc(fz(u), c)), col=col, alpha=1.0))
        else:
            Cp = C_parts(Lt); Rb, Rc, Rf, al, be = C_frames(a, np.asarray(W[j]["achse2"], float), u)
            for grp, Rm in (("base", Rb), ("cross", Rc), ("fork", Rf)):
                for nm, s, col in Cp[grp]: P.append(dict(name=f"{nm}_{j}", shape=s.moved(loc(Rm, c)), col=col, alpha=1.0))
    return P
def carriage_parts(opt, s=1, th=0.0, phi=0.0, Lt=70.0):
    """Wagen (Turm lokal, Kugelmitte (s 40, 110, 0)) mit Gelenk und Armstummel; Arm um th gegen die Bolzenachse geschwenkt (Richtung phi)."""
    from . import norm12 as N
    c = np.array([s * 40.0, 110.0, 0.0]); a = -H.A_C; e1 = np.array([1.0, 0, 0]); e2 = np.cross(a, e1); t, p = math.radians(th), math.radians(phi); u = a * math.cos(t) + (e1 * math.cos(p) + e2 * math.sin(p)) * math.sin(t)
    P = [dict(name="Wagen", shape=H.carriage(s), col="#8FB0E0", alpha=1.0), dict(name="MGN15H", shape=N.block().moved(loc(np.eye(3), (s * F.RAIL_X, 20.0, 0.0))), col="#9AA3AD", alpha=1.0)]
    if opt in BVAR:
        B = B_parts(opt, Lt)
        for nm, sh, col in B["fix"]: P.append(dict(name=nm, shape=sh.moved(loc(fz(a), c)), col=col, alpha=1.0))
        for nm, sh, col in B["mov"]: P.append(dict(name=nm, shape=sh.moved(loc(fz(u), c)), col=col, alpha=1.0))
    else:
        Cp = C_parts(Lt); Rb, Rc, Rf, al, be = C_frames(a, e1, u)
        for grp, Rm in (("base", Rb), ("cross", Rc), ("fork", Rf)):
            for nm, sh, col in Cp[grp]: P.append(dict(name=nm, shape=sh.moved(loc(Rm, c)), col=col, alpha=1.0))
    return P

# ---------------------------------------------------------------- Durchdringungspruefung der echten Koerper in den aeussersten Lagen
def _vol(a, b):
    try: return float(a.intersect(b).Volume())
    except Exception: return -1.0
def _dist(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return float(d.Value()) if d.IsDone() else -1.0
def limits():
    """Anschlagwinkel aus den Koerpern: B = erster Winkel, bei dem Gehaeuse / Haltering den Bolzen (Hals, Schulter, Auge) beruehrt; C = Grenzen um Achse 1 (beta) und Achse 2 (alpha)."""
    res = {}; ex = np.array([1.0, 0, 0]); ey = np.array([0, 1.0, 0]); ez = np.array([0, 0, 1.0]); O = np.zeros(3)
    for var in BVAR:
        B = B_parts(var, 30.0); fx = B["fixc"].fuse(cyl((0, 0, -B["e"] - 6.0), (0, 0, -B["e"]), BVAR[var].get("rboss", B["rsh"] + 0.6))); lim = None
        for th in np.arange(30.0, 80.0, 0.25):
            t = math.radians(th)
            if _vol(B["movc"].moved(loc(fz(np.array([math.sin(t), 0, math.cos(t)]), ey), O)), fx) > 0.005: lim = th; break
        res[var] = dict(anschlag_grad=float(lim) if lim else None, text=BVAR[var]["txt"], halterand=BVAR[var]["gam"])
    Cp = C_parts(30.0)
    def clash(al, be):
        u = np.array([math.sin(math.radians(be)), math.cos(math.radians(be)) * math.sin(math.radians(al)), math.cos(math.radians(be)) * math.cos(math.radians(al))]); Rb, Rc, Rf, a_, b_ = C_frames(ez, ex, u)
        return max(_vol(Cp["movc"].moved(loc(Rf, O)), Cp["fixc"]), _vol(Cp["crossc"].moved(loc(Rc, O)).cut(cyl((-10, 0, 0), (10, 0, 0), 2.2)), Cp["fixc"].cut(cyl((-10, 0, 0), (10, 0, 0), 3.6)))) > 0.005
    def first(f, lo=20.0, hi=95.0):
        for x in np.arange(lo, hi, 0.5):
            if f(x): return float(x)
        return hi
    res["C"] = dict(beta_anschlag_bei_alpha_0=first(lambda b: clash(0.0, b)), beta_anschlag_bei_alpha_51=first(lambda b: clash(51.0, b)), alpha_anschlag_bei_beta_0=first(lambda a: clash(a, 0.0)), alpha_anschlag_bei_beta_46=first(lambda a: clash(a, 46.0)),
                    alpha_anschlag_bei_beta_m46=first(lambda a: clash(a, -46.0)), ecke_51_46=clash(51.0, 46.0), ecke_51_m46=clash(51.0, -46.0), ecke_m51_46=clash(-51.0, 46.0), ecke_m51_m46=clash(-51.0, -46.0))
    return res
def check():
    K = KR.kin(); o = json.load(open(KR.JS)); W = o["C_kreuzgelenk"]; res = dict(anschlag=limits()); n = K["uE"].shape[0]; print(res["anschlag"], flush=True)
    for nm, opt, thk, drop in (("Kopf B Kugel 16, Platte duenn (7, Oberseite 13 unter der Gelenkebene)", "B16", 7.0, 3.0), ("Kopf B Kugel 16, Platte dick (10, Oberseite 10)", "B16", 10.0, 0.0),
                               ("Kopf B Kugel 12,7, Platte dick (10, Oberseite 10)", "B127", 10.0, 0.0), ("Kopf B Kugel 12,7, Platte duenn (7, Oberseite 13)", "B127", 7.0, 3.0),
                               ("Kopf C Kreuzgelenk, Platte dick (10, Oberseite 10)", "C", 10.0, 0.0), ("Kopf C Kreuzgelenk, Platte duenn (7, Oberseite 13)", "C", 7.0, 3.0)):
        e = BVAR[opt]["e"] if opt in BVAR else CE; rb = (BVAR[opt]["rsh"] + 0.6) if opt in BVAR else 10.0; pl, hp = plate(thk, drop, e, rb); fixp = pl.fuse(hp); tot = 0; cp = cf = 0; dmin = 9e9; worst = None
        for j in range(6):
            c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); a = K["axE"][j]; dk = np.where(K["kind"] == "dock")[0]
            idx = {int(np.argmax(K["thE"][:, j])), int(dk[np.argmax(K["thE"][dk, j])]), int(dk[np.argmin(K["uE"][dk, j, 2])])} | set(range(j * 37, n, 431)) | set(int(x) for x in np.argsort(K["uE"][:, j, 2])[:30]) | set(int(x) for x in np.argsort(-K["thE"][:, j])[:12])
            near = fixp.intersect(H.ball(46.0, c)); assert near.Volume() > 100.0
            for i in sorted(idx):
                u = K["uE"][i, j]; tot += 1
                if opt in BVAR:
                    B = B_parts(opt, 60.0); mv = B["movc"].moved(loc(fz(u), c)); vf = _vol(mv, B["fixc"].moved(loc(fz(a), c)))
                else:
                    Cp = C_parts(60.0); Rb, Rc, Rf, al, be = C_frames(a, np.asarray(W["kopf"][j]["achse2"], float), u); mv = Cp["movc"].moved(loc(Rf, c)); bs = Cp["fixc"].moved(loc(Rb, c)); vf = _vol(mv, bs)
                vp = _vol(mv, near); d = 0.0 if vp > 0.005 else _dist(mv, near); cp += vp > 0.005; cf += vf > 0.005
                if d < dmin: dmin = d; worst = (j, i)
        res[nm] = dict(lagen=tot, gegen_platte=int(cp), gegen_bolzen_oder_gabel=int(cf), kleinster_abstand_platte_mm=round(dmin, 2), lage=worst); print(nm, res[nm], flush=True)
    for nm, opt in (("Wagen B Kugel 12,7 (Bolzen v12)", "B127W"), ("Wagen B Kugel 16", "B16W"), ("Wagen C Kreuzgelenk", "C")):
        tot = 0; cc = cf = 0; dmin = 9e9
        for j in range(6):
            s = -1 if j % 2 == 0 else 1; Rt = F.tower_frame("ABC"[j // 2])[0]; c = np.array([s * 40.0, 110.0, 0.0]); a = -H.A_C; car = H.carriage(s); dk = np.where(K["kind"] == "dock")[0]
            car = car.cut(cyl(c - a * 8.9, c - a * 30.0, 10.5)) if opt == "C" else car                              # bei C ersetzt der Gabelfuss das Bolzenauge
            idx = {int(np.argmax(K["thC"][:, j])), int(dk[np.argmax(K["thC"][dk, j])])} | set(range(j * 37, n, 431))
            for i in sorted(idx):
                u = -(Rt.T @ (C7.RZ @ K["uC"][i, j])); tot += 1
                if opt in BVAR:
                    B = B_parts(opt, 60.0); mv = B["movc"].moved(loc(fz(u), c)); vf = _vol(mv, B["fixc"].moved(loc(fz(a), c)))
                else:
                    Cp = C_parts(60.0); w = Rt.T @ (C7.RZ @ np.asarray(W["wagen"][j]["achse2"], float)); Rb, Rc, Rf, al, be = C_frames(a, w, u); mv = Cp["movc"].moved(loc(Rf, c)); vf = _vol(mv, Cp["fixc"].moved(loc(Rb, c)))
                vc = _vol(mv, car); d = 0.0 if vc > 0.005 else _dist(mv, car); cc += vc > 0.005; cf += vf > 0.005; dmin = min(dmin, d)
        res[nm] = dict(lagen=tot, gegen_wagen=int(cc), gegen_bolzen_oder_gabel=int(cf), kleinster_abstand_wagen_mm=round(dmin, 2)); print(nm, res[nm], flush=True)
    json.dump(res, open(os.path.join(OUT, "gelenk3d12.json"), "w"), ensure_ascii=False, indent=1); return res
if __name__ == "__main__": check()
