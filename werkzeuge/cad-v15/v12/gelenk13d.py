"""D5X-TC v13d - Gelenk "BK": geschlossenes Kugelgelenk (Option B) mit moeglichst vielen Kaufteilen, auf der Gelenkplatte v13b (moderat) und am Wagen.
Kaufteile: Edelstahlkugel D 16 mit Gewindebohrung M5 (Halbgewinde), Zylinderschraube ISO 4762 M5 12.9, Wellfeder, Scheibe.  Gedruckt: Keilsockel (oben) und
Keilscheibe (unten) je Kopfgelenk, Sitzring (iglidur-Filament).  Drehteile: Gehaeuse (Alu) und Haltering (CuSn8) - wie Option B v12.
Studie - aendert kein CAD-Modul.   D5X_VAR=v12 python3 -m v12.gelenk13d [grenze|platte|pruefung]  ->  v12/out/gelenk13d.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from .norm12 import loc, cyl, box
from . import head12 as H, frame12 as F, kraft12 as KR, kegel13c as KG, rev13b_kopf as RB, norm12 as N, gelenk3d12 as G3, gelenk13c as GC
from .gelenk3d12 import fz, ALU, STEEL, BRONZE, PEEK, CFK, LAG
from v7 import cad7 as C7
M = H.M; OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "gelenk13d.json"); KJ = os.path.join(OUT, "kegel13c.json")
G3.BVAR["BK"] = dict(Rb=8.0, rn=2.5, rn2=2.5, e=11.5, gam=12.0, rsh=5.0, txt="Kaufkugel 16 mit M5, Hals = Schraube M5, Schulter D 10 (Keilsockel), Halterand 12 Grad")
ZPT, ZPB = RB.ZPT, RB.ZPB; E_SH = 11.5; R_SH = 5.0                      # Schulter 11,5 unter der Kugelmitte, D 10 (Keilsockel dort mind. 1,5 dick)
PRINT = "#F0A85A"
_c = {}
AY_MAX = 0.36                                                                  # vorn (A2, B1): Bolzen hoechstens so schraeg zur Seite, damit die Bohrung 3,5 vom Schlauchschlitz bleibt
SLOT = dict(x0=-80.0, x1=10.0, hw=10.0, r=6.0)                                 # Schlitz fuer Fuehrungsbogen / Filamentschlauch (wie v12 / v13b), offen nach vorn (-x)
def front_axis(lim=AY_MAX):
    """Beste Bolzenachse fuer Gelenk 1 (A2) mit a_y / a_z <= lim (Gelenk 2 gespiegelt) ueber alle v13-Lagen."""
    if "fa" in _c: return _c["fa"]
    from scipy.optimize import minimize
    uE, uC, kd, _ = KG.dirs13(T_head=None); U = uE[:, 1] / np.linalg.norm(uE[:, 1], axis=1)[:, None]
    def req(a): a = a / np.linalg.norm(a); return float(np.degrees(np.arccos(np.clip(U @ a, -1, 1))).max())
    best = None
    for sx in (-0.4, -0.3):
        r = minimize(lambda q: req(np.array([q[0], q[1], 1.0])) + max(0.0, q[1] - lim) * 1e4, [sx, lim - 0.01], method="Nelder-Mead", options=dict(xatol=1e-6, fatol=1e-6, maxiter=3000))
        if best is None or r.fun < best.fun: best = r
    a = np.array([best.x[0], best.x[1], 1.0]); a /= np.linalg.norm(a); _c["fa"] = (a, req(a)); return _c["fa"]
def slot_solid(grow=0.0):
    w = SLOT["hw"] + grow
    return cq.Workplane("XY").box(SLOT["x1"] + grow - SLOT["x0"], 2 * w, 60.0).edges("|Z").fillet(SLOT["r"]).translate(((SLOT["x0"] + SLOT["x1"] + grow) / 2, 0, 160.0)).val()
def axes():
    """Kopf: Achsen v12 (C7.AXE, Kegel 51,8 ... 52,0 Grad), vorn A2 / B1 seitlich weniger schraeg (Schlauchschlitz); Wagen: beste Achse ueber alle v13-Lagen.  -> Kopf-System / CAD-Welt"""
    K = KR.kin(); o = json.load(open(KJ))["achsen_v12_volle_lagen"]
    aE = [np.asarray(K["axE"][j], float) / np.linalg.norm(K["axE"][j]) for j in range(6)]
    fa, _ = front_axis(); aE[1] = fa.copy(); aE[2] = fa * np.array([1.0, -1.0, 1.0])
    aC = [C7.RZ @ np.asarray(o[str(j)]["aCo"], float) for j in range(6)]            # zeigt vom Kugelmittelpunkt in den Wagen (Bolzenrichtung)
    return aE, aC
def center(j): return np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME])
def keilsockel(j, a):
    """Gedruckter Keilsockel (PA-CF) auf der Plattenoberseite: Schulter D 10 bei 13 unter der Kugelmitte, Kegel auf D 22, unten eben auf der Platte; Stift D 3 gegen Verdrehen."""
    c = center(j); R = fz(a)
    loc_s = cyl((0, 0, -E_SH - 2.0), (0, 0, -E_SH), R_SH).fuse(cq.Solid.makeCone(11.0, R_SH, 5.0, cq.Vector(0, 0, -E_SH - 7.0), cq.Vector(0, 0, 1))).fuse(cyl((0, 0, -45.0), (0, 0, -E_SH - 7.0), 11.0))
    s = loc_s.moved(loc(R, c)).intersect(box(c[0] - 40, c[0] + 40, c[1] - 40, c[1] + 40, ZPT, ZPT + 40))
    return s.cut(cyl(c - a * 5.0, c - a * 60.0, 2.75)).cut(slot_solid(0.5))
def keilscheibe(j, a):
    """Gedruckte Keilscheibe (PA-CF) unter der Platte: oben eben an der Platte, unten senkrecht zur Bolzenachse (Auflage Schraubenkopf), mind. 2 dick."""
    c = center(j); R = fz(a); t_b = (c[2] - ZPB) / a[2]                          # Achsabstand bis Plattenunterseite (Mitte)
    t_end = t_b + 2.0 + 7.5 * math.tan(math.acos(a[2]))                          # Unterseite so tief, dass die duenne Seite 2 mm hat
    s = cyl((0, 0, -t_end), (0, 0, -t_b + 8.0), 7.5).moved(loc(R, c)).intersect(box(c[0] - 40, c[0] + 40, c[1] - 40, c[1] + 40, ZPB - 30, ZPB))
    return s.cut(cyl(c - a * 5.0, c - a * 60.0, 2.75)).cut(slot_solid(0.5)), t_end
def schraube(j, a, t_end):
    """ISO 4762 M5 x L von unten: Kopf D 8,5 x 5 unter der Keilscheibe, Gewinde 8 tief in der Kugel."""
    c = center(j); L = t_end - 0.5; Ln = 5 * math.ceil(L / 5.0)
    sh = cyl(c - a * 0.5, c - a * t_end, 2.5).fuse(cyl(c - a * t_end, c - a * (t_end + 5.0), 4.25)); return sh, Ln
def head_parts(pose=((0.0, 0.0, 150.0), None), Lt=60.0, indx=True, plate=None):
    _, hx = KR.D.setup(); R0 = np.eye(3) if pose[1] is None else pose[1]; k = hx.ik(pose[0], R0); aE, _ = axes(); P = []; mv = []; th = []
    P.append(dict(name="Platte", shape=plate or plate13d(), col=CFK, alpha=1.0))
    for nm, sh, bz, dm in RB.carrier13b(): P.append(dict(name=nm, shape=sh, col=CFK, alpha=1.0))
    if indx: P.append(dict(name="INDX", shape=H.indx_head12().moved(loc(H.RS, (0, 0, 31.5))), col="#5E6067", alpha=1.0))
    P.append(dict(name="Fuehrungsbogen", shape=H.bow(), col="#F5F5F5", alpha=1.0))
    B = G3.B_parts("BK", Lt)
    for j in range(6):
        a = aE[j]; c = center(j); u = R0.T @ np.asarray(k["arm"][j], float); u /= np.linalg.norm(u); th.append(KR.ang(u, a))
        if ("fix", j) not in _c:
            ks = keilsockel(j, a); kw, t_end = keilscheibe(j, a); scr, Ln = schraube(j, a, t_end); _c[("fix", j)] = (ks, kw, scr)
        ks, kw, scr = _c[("fix", j)]
        P += [dict(name=f"Keilsockel_{j}", shape=ks, col=PRINT, alpha=1.0), dict(name=f"Keilscheibe_{j}", shape=kw, col=PRINT, alpha=1.0),
              dict(name=f"Schraube_{j}", shape=scr, col="#4A4F57", alpha=1.0), dict(name=f"Kugel_{j}", shape=H.ball(8.0).moved(loc(np.eye(3), c)), col=STEEL, alpha=1.0)]
        for nm, s, col in B["mov"]: mv.append(dict(name=f"{nm}_{j}", shape=s.moved(loc(fz(u), c)), col=col, alpha=1.0, j=j))
    return P, mv, th

# ---------------------------------------------------------------- Gelenkplatte v13d: moderat v13b + Polster um die Keilsockel, Loecher schraeg (Rest wie v13b)
def plate13d():
    if "pl" not in _c:
        aE, _ = axes(); reg = RB.plate_region(); old = cq.Solid.extrudeLinear(cq.Face.makeFromWires(H.outline()), cq.Vector(0, 0, -RB.TPL)).translate((0, 0, ZPT))
        for j in range(6):
            a = aE[j]; c = center(j); ft = c - a * ((c[2] - ZPT) / a[2]); fb = c - a * ((c[2] - ZPB) / a[2])
            pad = cyl((ft[0], ft[1], ZPB), (ft[0], ft[1], ZPT), 13.0).fuse(cyl((fb[0], fb[1], ZPB), (fb[0], fb[1], ZPT), 10.5))
            reg = reg.fuse(pad)
        reg = reg.clean(); keep = RB.BLOCKS; RB.BLOCKS = ()                             # Lochbild der Gelenkboecke C entfaellt
        try: p = RB._finish(reg, ZPT - RB.TPL, ZPT)
        finally: RB.BLOCKS = keep
        p = p.cut(slot_solid(0.0))                                                     # Schlitz fuer Fuehrungsbogen / Filamentschlauch wie v13b
        for j in range(6):
            a = aE[j]; c = center(j); p = p.cut(cyl(c - a * 5.0, c - a * 60.0, 2.75))
        for j in range(6):
            q = pin_xy(j, p); p = p.cut(cyl((q[0], q[1], ZPB - 1), (q[0], q[1], ZPT + 1), 1.5))      # Stift D 3 gegen Verdrehen des Keilsockels
        _c["pl"] = p
        _c["umriss_ausserhalb_v12"] = float(p.cut(old).Volume())
    return _c["pl"]
def pin_xy(j, plate):
    """Stift D 3 im Keilsockel: 7 neben der Bohrung, unter dem Keilsockel und rundum 2 Plattenmaterial (Kreis R 3,5 ganz in der Platte, nicht in der Bohrung)."""
    aE, _ = axes(); a = aE[j]; c = center(j); ft = c - a * ((c[2] - ZPT) / a[2]); ah = np.array([a[0], a[1]]) / np.hypot(a[0], a[1]); ks = keilsockel(j, a)
    for ang in (180, 135, 225, 90, 270, 45, 315, 0):
        t = math.radians(ang); d = np.array([ah[0] * math.cos(t) - ah[1] * math.sin(t), ah[0] * math.sin(t) + ah[1] * math.cos(t)]); q = ft[:2] + 7.0 * d
        ring = cyl((q[0], q[1], ZPB + 0.5), (q[0], q[1], ZPT - 0.5), 3.5); foot = cyl((q[0], q[1], ZPT), (q[0], q[1], ZPT + 0.4), 1.6)
        if abs(ring.cut(plate).Volume()) < 0.05 and foot.cut(ks).Volume() < 0.05: return q
    return ft[:2] - 7.0 * ah
def platte():
    """Liegen Keilsockel und Keilscheiben ganz auf der Platte?  Flaechenanteil der Auflage, der auf Plattenmaterial liegt."""
    aE, _ = axes(); pl13b = RB.plate13b(); pl = plate13d(); res = {}
    for j in range(6):
        a = aE[j]; ks = keilsockel(j, a); kw, t_end = keilscheibe(j, a)
        SL = lambda z0, z1: box(-400, 400, -400, 400, z0, z1)
        ft = ks.intersect(SL(ZPT, ZPT + 0.3)).translate((0, 0, -0.3)); fb = kw.intersect(SL(ZPB - 0.3, ZPB)).translate((0, 0, 0.3))
        def share(foot, plate, z0, z1):
            A = foot.Volume(); return round(100.0 * foot.intersect(plate.intersect(SL(z0, z1))).Volume() / A, 1) if A > 0 else None
        o13b, o13d = share(ft, pl13b, ZPT - 0.3, ZPT), share(ft, pl, ZPT - 0.3, ZPT); u13b, u13d = share(fb, pl13b, ZPB, ZPB + 0.3), share(fb, pl, ZPB, ZPB + 0.3)
        res[str(j)] = dict(oben_v13b=o13b, oben_v13d=o13d, unten_v13b=u13b, unten_v13d=u13d,
                           fuss_oben_xy=[round(float(x), 1) for x in (center(j) - a * ((center(j)[2] - ZPT) / a[2]))[:2]])
        print(j, res[str(j)], flush=True)
    m13b = sum(s.Volume() for s in [pl13b]) * 1.55e-3; m13d = pl.Volume() * 1.55e-3
    res["masse_platte_g"] = dict(v13b=round(m13b, 1), v13d=round(m13d, 1)); res["mehr_als_umriss_v12_mm3"] = round(_c.get("umriss_ausserhalb_v12", 0.0), 1)
    return res

# ---------------------------------------------------------------- Anschlag (Haltering / Gehaeuse gegen Hals, Schulter, Keilsockel) aus den Koerpern
def grenze():
    B = G3.B_parts("BK", 30.0); O = np.zeros(3); ey = np.array([0, 1.0, 0]); res = {}
    fx_kopf = B["fixc"].fuse(cyl((0, 0, -E_SH - 2.0), (0, 0, -E_SH), R_SH)).fuse(cq.Solid.makeCone(11.0, R_SH, 5.0, cq.Vector(0, 0, -E_SH - 7.0), cq.Vector(0, 0, 1)))
    fx_wagen = B["fixc"].fuse(cyl((0, 0, -E_SH - 2.0), (0, 0, -E_SH), R_SH)).fuse(cyl((0, 0, -32.0), (0, 0, -E_SH - 2.0), 7.0))
    for nm, fx in (("kopf_keilsockel", fx_kopf), ("wagen_nabe_D14", fx_wagen)):
        lim = None
        for th in np.arange(40.0, 80.0, 0.25):
            t = math.radians(th)
            if G3._vol(B["movc"].moved(loc(fz(np.array([math.sin(t), 0, math.cos(t)]), ey), O)), fx) > 0.005: lim = float(th); break
        res[nm] = lim; print(nm, lim, flush=True)
    return res

# ---------------------------------------------------------------- Wagen: Nabe D 14 mit Schulter D 10 in Richtung der besten Achse, M5 durchgehend, Schraube von hinten
def carriage_parts(j, u_loc, Lt=60.0):
    s = -1 if j % 2 == 0 else 1; c = np.array([s * 40.0, 110.0, 0.0]); _, aC = axes(); Rt = F.tower_frame("ABC"[j // 2])[0]; d = Rt.T @ aC[j]; d /= np.linalg.norm(d)
    a = -d                                                                        # vom Kugelmittelpunkt zur Armseite
    base = GC.carriage_base(s).fuse(cyl(c + d * (E_SH + 2.0), c + d * 34.0, 7.0)).fuse(cyl(c + d * E_SH, c + d * (E_SH + 2.0), R_SH)).cut(cyl(c + d * 5.0, c + d * 60.0, 2.1))
    B = G3.B_parts("BK", Lt); u = -np.asarray(u_loc, float); u /= np.linalg.norm(u)
    P = [dict(name="Wagen", shape=base, col="#8FB0E0", alpha=1.0), dict(name="MGN15H", shape=N.block().moved(loc(np.eye(3), (s * F.RAIL_X, 20.0, 0.0))), col="#9AA3AD", alpha=1.0),
         dict(name="Kugel", shape=H.ball(8.0).moved(loc(np.eye(3), c)), col=STEEL, alpha=1.0), dict(name="Schraube", shape=cyl(c + d * 0.5, c + d * 40.0, 2.5), col="#4A4F57", alpha=1.0)]
    mv = [dict(name=nm, shape=sh.moved(loc(fz(u), c)), col=col, alpha=1.0) for nm, sh, col in B["mov"]]
    return P, mv, KR.ang(u, a)

# ---------------------------------------------------------------- Pruefung in den aeussersten Lagen (volles Soll: Kopfneigung v12, Docks, Bett 30 Grad)
def pruefung(limit=None):
    uE, uC, kd, _ = KG.dirs13(T_head=None); P0 = KG.poses13(None); aE, aC = axes()
    thE = np.array([[KR.ang(uE[i, j], aE[j]) for j in range(6)] for i in range(len(uE))])
    idx = GC.extreme_poses(uE, 12)
    if limit is not None: idx = idx[:limit]
    res = dict(winkel_kopf_max=round(float(thE.max()), 1), lagen_kopf=len(idx), kopf=[], min_kopf=9e9)
    for i in idx:
        tcp, R, kk = P0[i]; P, mv, th = head_parts((tcp, R), Lt=60.0)
        FX = [(p["name"], p["shape"], GC._bb(p["shape"])) for p in P]; MV = [(p["name"], p["shape"], GC._bb(p["shape"]), p["j"]) for p in mv]; worst = (9e9, "")
        for nm, sh, bb, j in MV:
            for fn, fs, fb in FX:
                if fn in (f"Kugel_{j}",): continue
                if not GC._near(bb, fb, 3.0): continue
                d = GC._dist(sh, fs)
                if d < worst[0]: worst = (d, f"{nm} / {fn}")
            for nm2, sh2, bb2, j2 in MV:
                if j2 <= j or not GC._near(bb, bb2, 3.0): continue
                d = GC._dist(sh, sh2)
                if d < worst[0]: worst = (d, f"{nm} / {nm2}")
        res["kopf"].append(dict(lage=int(i), art=str(kk), abstand=round(worst[0], 2), paar=worst[1], winkel_max=round(max(th), 1)))
        res["min_kopf"] = min(res["min_kopf"], worst[0]); print("kopf", i, kk, round(worst[0], 2), worst[1], round(max(th), 1), flush=True)
    res["wagen"] = {}; res["min_wagen"] = 9e9; res["winkel_wagen_max"] = 0.0
    for j in range(6):
        Rt = F.tower_frame("ABC"[j // 2])[0]; ids = GC.extreme_poses(uC[:, j:j + 1, :], 16); worst = (9e9, "", 0)
        for i in ids:
            u_loc = Rt.T @ (C7.RZ @ uC[i, j]); P, mv, th = carriage_parts(j, u_loc, 60.0); res["winkel_wagen_max"] = max(res["winkel_wagen_max"], round(th, 1))
            for p_ in mv:
                for q in P:
                    if q["name"] == "Kugel": continue
                    d = GC._dist(p_["shape"], q["shape"])
                    if d < worst[0]: worst = (d, f"{p_['name']} / {q['name']}", round(th, 1))
        res["wagen"][str(j)] = dict(abstand=round(worst[0], 2), paar=worst[1], winkel=worst[2]); res["min_wagen"] = min(res["min_wagen"], worst[0]); print("wagen", j, worst, flush=True)
    return res
def bogen(dmax=80.0):
    """Werkzeugwechsel: Fuehrungsbogen (mit dem Werkzeug) faehrt relativ zum Kopf nach -x aus dem Schlitz.  Huelle der Bewegung = Quader ueber den ganzen
    Querschnitt des Bogens (y, z) von x_max des Bogens bis dmax davor - konservativ.  Gegen Platte (nur ausserhalb des Schlitzes zaehlt), Keile, Schrauben,
    Kugeln und gegen Gehaeuse / Haltering / Armrohr der vorderen Gelenke in allen 32 Andocklagen."""
    bw = H.bow(); bb = bw.BoundingBox()
    env = box(bb.xmin - dmax, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)
    P, mv, th = head_parts(((0.0, 0.0, 150.0), None), Lt=60.0, indx=False)
    res = dict(bogen_huelle=[round(v, 1) for v in (bb.xmin - dmax, bb.xmax, bb.ymin, bb.ymax, bb.zmin, bb.zmax)], fest={}); best = (9e9, "")
    for p_ in P:
        if p_["name"] in ("Fuehrungsbogen",) or p_["name"].startswith(("Wange", "Steg", "Traeger", "Boden", "Deckel")) and False: continue
        if p_["name"] == "Fuehrungsbogen": continue
        d = GC._dist(env, p_["shape"]); res["fest"][p_["name"]] = round(d, 2)
        if d < best[0]: best = (d, p_["name"])
    res["fest_min"] = [round(best[0], 2), best[1]]
    P0 = KG.poses13(None); worst = (9e9, "", -1)
    for i, (tcp, R, kk) in enumerate(P0):
        if kk != "dock": continue
        _, mv, _ = head_parts((tcp, R), Lt=60.0, indx=False)
        for m_ in mv:
            if m_["j"] not in (1, 2): continue
            d = GC._dist(env, m_["shape"])
            if d < worst[0]: worst = (d, m_["name"], i)
    res["gehaeuse_docklagen_min"] = [round(worst[0], 2), worst[1]]; print(res, flush=True); return res
if __name__ == "__main__":
    o = json.load(open(JS)) if os.path.exists(JS) else {}
    what = sys.argv[1:] or ["grenze", "platte", "pruefung"]
    if "grenze" in what: o["grenze"] = grenze()
    if "platte" in what: o["platte"] = platte()
    if "pruefung" in what: o["pruefung"] = pruefung()
    if "bogen" in what: o["bogen"] = bogen()
    if "achse" in what: a, r = front_axis(); o["achse_vorn"] = dict(achse=[round(float(x), 4) for x in a], bedarf_grad=round(r, 2), ay_az_max=AY_MAX)
    json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
