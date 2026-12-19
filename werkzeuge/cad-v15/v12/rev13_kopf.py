"""D5X-TC Entwurf v13 - Kopf: Gelenkboecke statt geklebter Gabelfuesse, Gelenkplatte als Fachwerk, leichterer Kopftraeger (NUR Entwurf / Machbarkeit, aendert head12 nicht).
   D5X_VAR=v12 python3 -m v12.rev13_kopf [pose] [--step]     Baugruppe 2 mit den neuen Kopfteilen
   D5X_VAR=v12 python3 -m v12.rev13_kopf massen              Massen alt / neu -> out/rev13_kopf.json
   D5X_VAR=v12 python3 -m v12.rev13_kopf fe                  FE (NGSolve) alt / neu, gleiche Modellierung -> out/rev13_kopf.json
Gelenkboecke (EN AW-7075 T6, 5-Achs-gefraest): Wangen und Lager des Kreuzgelenks unveraendert (Option C, MR74-2Z), aber
 - hinten je ZWEI Gelenke auf einem Bock (A1 + C2, B2 + C1; spiegelbildlich), vorn je ein Bock (A2, B1; spiegelbildlich) - der Filamentspalt vorn bleibt frei;
 - Lage ueber Passstifte D 3 m6 (im Bock eingepresst, in der CFK-Platte D 3 F7), befestigt mit M3 von unten in das Gewinde im Fuss - KEIN Kleber:
   Gelenk wird auf der Werkbank komplett vormontiert (Kreuz, Lager, Armgabel) und als Einheit gesetzt / getauscht."""
import math, os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v7 import cad7 as C7
from . import head12 as H, kreuz12 as KZ, norm12 as N, frame12 as F
from .norm12 import loc, box, cyl, prism, cut, fuse
from .frame12 import Asm, hull2, OUT

M = H.M; ZPT, ZPB, TPL = H.Z_PT, H.Z_PB, H.T_PL
BLOCKS = (("Gelenkbock_hinten_A1_C2", (0, 5)), ("Gelenkbock_hinten_B2_C1", (3, 4)), ("Gelenkbock_vorn_A2", (1,)), ("Gelenkbock_vorn_B1", (2,)))
LUG = 11.5                       # Schraube M3 von unten: 11,5 vom Fussmittelpunkt laengs der Achse 2 (wie v12)
PIN_OFF = {1: 3.0, 2: 3.0}       # vorn: 2 Stifte je Bock bei +- 3 laengs Achse 2 (zwischen den Wangen); hinten 1 Stift je Gelenk in der Fussmitte
_c = {}
def jframe(j):
    W = KZ.axes()["kopf"]; a = np.asarray(C7.AXE[j], float); w = np.asarray(W[j]["achse2"], float)
    Rb = KZ.frames(a, w, a)[0]; c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); return Rb, c
def foot(j):
    """Fusspunkte der Wangen auf der Plattenoberseite, Mitte, Richtung der Achse 2 (2D)."""
    Rb, c = jframe(j); az = Rb[:, 2]; pts = []
    for sx in (-9.0, -6.0, 6.0, 9.0):
        for sy in (-3.0, 3.0):
            q0 = c + Rb @ np.array([sx, sy, 0.0]); t = (ZPT - q0[2]) / az[2]; pts.append((q0 + az * t)[:2])
    pts = np.array(pts); m = pts.mean(0); e = Rb[:2, 0] / np.linalg.norm(Rb[:2, 0]); return pts, m, e
def holes_of(js):
    """-> Schrauben (M3 von unten) und Stifte (D 3) eines Bocks, 2D."""
    scr, pin = [], []
    for j in js:
        _, m, e = foot(j); scr += [m + e * LUG, m - e * LUG]
        if len(js) == 1: pin += [m + e * PIN_OFF[j], m - e * PIN_OFF[j]]
        else: pin += [m]
    return scr, pin
def block(js):
    """Gelenkbock: Wangen (wie Gabelfuss v12) je Gelenk + gemeinsamer Fuss 3 (Huelle um Wangenfuesse, Schraubenaugen D 9, Stiftaugen).  Kopf-System."""
    k = ("bk", js)
    if k not in _c:
        cloud = []; f = None; ang = np.linspace(0, 2 * math.pi, 18, endpoint=False)
        scr, pin = holes_of(js)
        for j in js:
            Rb, c = jframe(j); pts, m, e = foot(j)
            ch = KZ._cheeks(-45.0).moved(loc(Rb, c)).cut(box(c[0] - 80, c[0] + 80, c[1] - 80, c[1] + 80, ZPT - 80, ZPT))
            f = ch if f is None else f.fuse(ch)
            cloud += [p + 2.5 * np.array([math.cos(t), math.sin(t)]) for p in pts for t in ang]
        pad = None
        for j in js:                                     # je Gelenk ein Fuss wie v12 (Huelle um Wangenfuesse, 2 Schraubenaugen D 9, Stiftauge)
            pts, m, e = foot(j); cl = [p + 2.5 * np.array([math.cos(t), math.sin(t)]) for p in pts for t in ang]
            cl += [q + 4.5 * np.array([math.cos(t), math.sin(t)]) for q in (m + e * LUG, m - e * LUG) for t in ang]
            pj = prism([tuple(p) for p in hull2(np.array(cl))], ZPT, ZPT + KZ.T_FOOT); pad = pj if pad is None else pad.fuse(pj)
        if len(js) == 2:                                 # Steg 9 breit zwischen den beiden Fuessen (verbindet die Stifte)
            a_, b_ = foot(js[0])[1], foot(js[1])[1]; d = (b_ - a_) / np.linalg.norm(b_ - a_); n = np.array([-d[1], d[0]]) * 4.5
            pad = pad.fuse(prism([tuple(a_ + n), tuple(b_ + n), tuple(b_ - n), tuple(a_ - n)], ZPT, ZPT + KZ.T_FOOT))
        try: pad = cq.Workplane("XY").add(pad.clean()).edges("|Z").fillet(1.5).val()
        except Exception: pad = pad.clean()
        f = pad.fuse(f).clean()
        for j in js: Rb, c = jframe(j); f = f.cut(cyl(c - Rb[:, 0] * 9.5, c + Rb[:, 0] * 9.5, 3.5))
        for p in scr: f = f.cut(cyl((p[0], p[1], ZPT - 1), (p[0], p[1], ZPT + KZ.T_FOOT + 1), 1.25))          # M3, Kernloch 2,5 durch den Fuss 3
        for p in pin: f = f.cut(cyl((p[0], p[1], ZPT - 1), (p[0], p[1], ZPT + KZ.T_FOOT + 1), 1.5))           # D 3 H7 (Stift eingepresst, steht 5 nach unten vor)
        _c[k] = f
    return _c[k]

# ---------------------------------------------------------------- Gelenkplatte als Fachwerk (CFK 7)
def _rib(a, b, w):
    a = np.asarray(a, float); b = np.asarray(b, float); d = b - a; L = np.linalg.norm(d); n = np.array([-d[1], d[0]]) / L * w / 2; ang = np.linspace(0, math.pi, 9)
    pts = [tuple(b + n * math.cos(t) + d / L * w / 2 * math.sin(t)) for t in ang] + [tuple(a - n * math.cos(t) - d / L * w / 2 * math.sin(t)) for t in ang]
    return prism(pts, ZPB, ZPT)
NODES = dict(F=(-10.0, 30.0), K1=(36.0, 46.0), K2=(62.0, 46.0), K3=(70.0, 16.0))
def plate_region():
    """2D-Bereich der Platte als Koerper (z ZPB ... ZPT) vor dem Fraesen der Bohrungen: vorderer Teil wie v12 (x <= 26: Gabeln um die vorderen Gelenke, Filamentspalt),
    Traegerfeld 46 x 104 um den Flansch, Felder unter den Gelenkboecken, Stege (Breite 14 / 12) dazwischen - alles innerhalb des v12-Umrisses."""
    if "reg" not in _c:
        old = cq.Solid.extrudeLinear(cq.Face.makeFromWires(H.outline()), cq.Vector(0, 0, -TPL)).translate((0, 0, ZPT))
        front = old.intersect(box(-60, 26, -120, 120, ZPB - 1, ZPT + 1))
        R = front.fuse(box(26, 74, -52, 52, ZPB, ZPT))
        for name, js in BLOCKS[:2]:
            sc, pi = holes_of(js); cloud = []
            for j in js: cloud += list(foot(j)[0])
            cloud += sc + pi; ang = np.linspace(0, 2 * math.pi, 18, endpoint=False)
            cl2 = [p + 7.0 * np.array([math.cos(t), math.sin(t)]) for p in cloud for t in ang]; R = R.fuse(prism([tuple(p) for p in hull2(np.array(cl2))], ZPB, ZPT))
        for sg in (1, -1):
            S = lambda p: (p[0], sg * p[1])
            mR0, mR5 = foot(0 if sg > 0 else 3)[1], foot(5 if sg > 0 else 4)[1]
            R = R.fuse(_rib(S((66, 44)), (mR0[0], mR0[1]), 13.0)).fuse(_rib(S((70, 12)), (mR5[0], mR5[1]), 12.0))
        mR5, mR4 = foot(5)[1], foot(4)[1]
        R = R.fuse(_rib((mR5[0] + 4, mR5[1] - 6), (mR4[0] + 4, mR4[1] + 6), 11.0))
        _c["reg"] = R.intersect(old).clean()
    return _c["reg"]
def plate13():
    """Gelenkplatte CFK 7 als Fachwerk: Bereich plate_region(), Fenster 40 x 28 (INDX / CPAP), Bohrungen: Gelenkboecke 12 x D 3,2 (M3 von unten) + 6 x D 3 F7 (Stifte),
    Traeger 4 x D 4,3, Schlauchhalter 2 x D 3,2.  Innenecken R 4, Aussenkanten gebrochen."""
    if "pl" not in _c:
        reg = plate_region(); top = max([f for f in reg.Faces() if f.normalAt().z > 0.99], key=lambda f: f.Area())
        def opn(w, r): return w.offset2D(-r, "arc")[0].offset2D(r, "arc")[0]
        def cls(w, r): return w.offset2D(r, "arc")[0].offset2D(-r, "arc")[0]
        ow = cls(opn(top.outerWire(), 4.0), 6.0); iw = [opn(w, 4.0) for w in top.innerWires()]       # Aussenecken R 4, Innenecken R 6, Fensterecken R 4
        p = cq.Solid.extrudeLinear(cq.Face.makeFromWires(ow.translate((0, 0, ZPB - ZPT)), [w.translate((0, 0, ZPB - ZPT)) for w in iw]), cq.Vector(0, 0, TPL))
        p = p.cut(_win_xy([(16.0, -14.0), (56.0, -14.0), (56.0, 14.0), (16.0, 14.0)], ZPB, ZPT, 3.0))
        for sg in (1, -1):
            p = p.cut(_win_xy([(47.0, sg * 20.0), (70.0, sg * 20.0), (70.0, sg * 34.0), (47.0, sg * 34.0)], ZPB, ZPT, 4.0))      # Fenster im Traegerfeld (ausserhalb der Schlauchhalter-Fuesse)
            p = p.cut(_win_xy([(-4.0, sg * 17.0), (12.0, sg * 17.0), (12.0, sg * 30.0), (-4.0, sg * 30.0)], ZPB, ZPT, 4.0))     # Fenster hinter den vorderen Gelenkboecken
        for _, js in BLOCKS:
            sc, pi = holes_of(js)
            for q in sc: p = p.cut(cyl((q[0], q[1], ZPB - 1), (q[0], q[1], ZPT + 1), 1.6))
            for q in pi: p = p.cut(cyl((q[0], q[1], ZPB - 1), (q[0], q[1], ZPT + 1), 1.5))
        for (x, y) in H.FL_SCR: p = p.cut(cyl((x, y, ZPB - 1), (x, y, ZPT + 1), 2.15))
        for (x, y) in H.HS_SCR: p = p.cut(cyl((x, y, ZPB - 1), (x, y, ZPT + 1), 1.6))
        S = p.Solids(); assert len(S) == 1, len(S); _c["pl"] = S[0]
    return _c["pl"]

# ---------------------------------------------------------------- Kopftraeger leichter (5 CFK-Platten wie v12, Fachwerk-Fenster)
def _win_xz(pts, y0, y1, r=3.0):
    """Fenster mit Profil in (x, z), durch die Platte y0 ... y1, Ecken gerundet."""
    w = cq.Workplane("XZ").polyline([tuple(p) for p in pts]).close().extrude(-(y1 - y0) - 2).translate((0, y0 - 1, 0))
    try: w = w.edges("|Y").fillet(r)
    except Exception: pass
    return w.val()
def _win_yz(pts, x0, x1, r=3.0):
    w = cq.Workplane("YZ").polyline([tuple(p) for p in pts]).close().extrude(x1 - x0 + 2).translate((x0 - 1, 0, 0))
    try: w = w.edges("|X").fillet(r)
    except Exception: pass
    return w.val()
def _win_xy(pts, z0, z1, r=3.0):
    w = cq.Workplane("XY").polyline([tuple(p) for p in pts]).close().extrude(z1 - z0 + 2).translate((0, 0, z0 - 1))
    try: w = w.edges("|Z").fillet(r)
    except Exception: pass
    return w.val()
def _clip(poly, p, n, h):
    """Polygon auf die Halbebene n . (q - p) >= h beschneiden (Sutherland-Hodgman)."""
    out = []; f = lambda q: float(np.dot(n, np.asarray(q) - p) - h)
    for i in range(len(poly)):
        a, b = np.asarray(poly[i - 1], float), np.asarray(poly[i], float); fa, fb = f(a), f(b)
        if fb >= 0:
            if fa < 0: out.append(a + (b - a) * fa / (fa - fb))
            out.append(b)
        elif fa >= 0: out.append(a + (b - a) * fa / (fa - fb))
    return out
def _area(P): P = np.asarray(P, float); return 0.5 * abs(float(np.dot(P[:, 0], np.roll(P[:, 1], 1)) - np.dot(P[:, 1], np.roll(P[:, 0], 1))))
def truss_windows(x0, x1, z0, z1, nodes_f, nodes_r, h):
    """Fenster eines Fachwerks zwischen den Gurten x0 / x1 (Innenkanten) und z0 / z1: Diagonalen im Zickzack zwischen Knoten vorn (x0, z) und hinten (x1, z), halbe Stegbreite h."""
    N_ = sorted([(x0, z) for z in nodes_f] + [(x1, z) for z in nodes_r], key=lambda q: q[1]); D = list(zip(N_[:-1], N_[1:])); W = []
    for k in range(len(D) + 1):
        poly = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        for i, (a, b) in enumerate(D):
            a = np.array(a); b = np.array(b); d = (b - a) / np.linalg.norm(b - a); n = np.array([-d[1], d[0]])
            side = 1.0 if i < k else -1.0                 # Fenster k liegt oberhalb der Diagonalen < k und unterhalb der uebrigen
            if (n[1] < 0): n = -n
            poly = _clip(poly, a, side * n, h)
            if len(poly) < 3: break
        q2 = []
        for q in poly:
            if not q2 or np.linalg.norm(np.asarray(q) - np.asarray(q2[-1])) > 0.05: q2.append(q)
        while len(q2) > 1 and np.linalg.norm(np.asarray(q2[0]) - np.asarray(q2[-1])) < 0.05: q2.pop()
        poly = q2
        if len(poly) >= 3 and _area(poly) > 30: W.append([tuple(map(float, q)) for q in poly])
    return W
WANGE_WIN = truss_windows(38.7, 63.0, 23.5, 151.0, (23.5, 87.0, 151.0), (55.0, 119.0), 2.5)
def carrier13():
    """INDX-Traeger v13: dieselben 5 CFK-Platten und Zapfen wie v12, aber Wangen als Fachwerk (5 Dreiecksfenster), Rueckwand mit grossem Fenster, Anschraubplatte und
    Flansch mit Erleichterungen.  -> [(Name, Koerper, Bezeichnung, Masse-Text)]"""
    if "car" not in _c:
        zf = ZPB - H.T_FL; out = []
        for nm, sh, bz, dm in H.carrier_plates():
            s = sh
            if "Wange" in nm:
                y0, y1 = (26.0, 32.0) if "rechts" in nm else (-32.0, -26.0)
                s = s.fuse(box(40, 60, y0, y1, 70, zf - 24)).clean()                         # v12-Fenster zu, dafuer Fachwerk
                for w in WANGE_WIN: s = s.cut(_win_xz(w, y0, y1))
                dm = "34,3 x 139,5 x 6; 5 Dreiecksfenster (Stege 6), 6 Zapfen / Schlitze 10"
            elif "Rueckwand" in nm:
                s = s.cut(_win_yz([(-19.5, 74.0), (19.5, 74.0), (19.5, 150.0), (-19.5, 150.0)], 63.0, 68.0, 5.0)); dm = "64 x 92 x 5; Fenster 39 x 76, 4 Zapfen 10"
            elif "Anschraubplatte" in nm:
                s = s.cut(_win_yz([(-12.5, 29.0), (12.5, 29.0), (12.5, 50.0), (-12.5, 50.0)], H.X_PAD, H.X_PAD + 5, 3.0)); dm = "64 x 43,5 x 5; Fenster 25 x 21; 4 x D 3,4; 4 Schlitze 10 x 6"
            elif "Flansch" in nm:
                for sg in (1, -1): s = s.cut(_win_xy([(43.5, sg * 34.0), (54.5, sg * 34.0), (54.5, sg * 47.0), (43.5, sg * 47.0)], zf, ZPB, 2.5))
                dm = "43,3 x 100 x 6; 2 Fenster 11 x 13; 4 x D 4,3, 2 x D 3,2; 4 Schlitze 10 x 6"
            out.append((nm, s.Solids()[0] if len(s.Solids()) == 1 else s, bz, dm))
        _c["car"] = out
    return _c["car"]

# ---------------------------------------------------------------- Baugruppe
NEW_KOPF = ("Gelenkplatte", "Gabelfuss_", "Schraube_Gabelfuss_", "Traeger_")
def build(pose="ref"):
    A = H.build(pose); A.parts = [p for p in A.parts if not p["name"].startswith(NEW_KOPF)]
    sp = C7.POSES[pose]; Rh = C7.rot_tilt(sp["head"][0] - 90.0, sp["head"][1]); tcp5 = C7.v5(sp["tcp"]); RK = C7.RZ @ Rh; tK = C7.RZ @ tcp5
    K = lambda p: RK @ np.asarray(p, float) + tK
    A.add("Gelenkplatte", "Kopf", plate13(), RK, tK, col="cfk", bez="Gelenkplatte CFK 7 v13 (Fachwerk)", mat="CFK-Platte 7 mm Vollmaterial, quasiisotrop (0 / 90 / +-45), gefraest", dim="Umriss innerhalb v12; 12 x D 3,2, 6 x D 3 F7, 4 x D 4,3, 2 x D 3,2; Fenster 40 x 28")
    for nm, js in BLOCKS:
        A.add(nm, "Kopf", block(js), RK, tK, col="cnc", key=("bk", js), bez=nm.replace("_", " ").replace("Gelenkbock", "Gelenkbock v13"), mat="EN AW-7075 T6, 5-Achs-gefraest", dim=f"{2 * len(js)} x D 7 H7 (MR74); {2 * len(js)} x M3 x 3; {2 if len(js) == 1 else 2} x D 3 H7 (Stift)")
        sc, pi = holes_of(js)
        for i, q in enumerate(sc): A.screw(f"Schraube_{nm}_{i}", "M3", 10, K((q[0], q[1], ZPB)), -RK[:, 2], grp="Kopf")
        for i, q in enumerate(pi): A.at(f"Stift_{nm}_{i}", "Kopf", N.pin(3.0, 8.0), K((q[0], q[1], ZPB + 2.0)), RK[:, 2], RK[:, 0], col="steel", key="pin3", bez="Zylinderstift 3 m6 x 8 (im Bock eingepresst)", norm="ISO 8734 3x8", mat="Stahl gehaertet", src="Normmass modelliert")
    for nm, sh, bz, dm in carrier13(): A.add(nm, "Kopf", sh, RK, tK, col="cfk", bez=bz + " (v13)", mat="CFK-Platte Vollmaterial, quasiisotrop, gefraest; verzapft und verklebt (2K-Epoxid)", dim=dm)
    return A

# ---------------------------------------------------------------- Massen und FE
RHO = dict(cfk=1.55e-3, al=2.81e-3)
def massen():
    old_pl = H.plate().Volume() * RHO["cfk"]; new_pl = plate13().Volume() * RHO["cfk"]
    old_c = sum(sh.Volume() for _, sh, _, _ in H.carrier_plates()) * RHO["cfk"]; new_c = sum(sh.Volume() for _, sh, _, _ in carrier13()) * RHO["cfk"]
    old_f = sum(f.Volume() for f, _ in H.feet()) * RHO["al"]; new_f = sum(block(js).Volume() for _, js in BLOCKS) * RHO["al"]
    o = dict(gelenkplatte_g=(round(old_pl, 1), round(new_pl, 1)), traeger_g=(round(old_c, 1), round(new_c, 1)), gelenkfuesse_g=(round(old_f, 1), round(new_f, 1)),
             einzel_traeger=[(nm, round(sh.Volume() * RHO["cfk"], 1)) for nm, sh, _, _ in carrier13()], einzel_boecke=[(nm, round(block(js).Volume() * RHO["al"], 1)) for nm, js in BLOCKS],
             schrauben_kleber="v12: 6 Gabelfuesse geklebt + 12 x M3; v13: 4 Boecke, 12 x M3, 6 Stifte D 3, kein Kleber")
    o["summe_g"] = (round(old_pl + old_c + old_f, 1), round(new_pl + new_c + new_f, 1)); return o
def fe_geo():
    """STEP fuer die FE (gleiche Modellierung alt / neu): Platte + 6 Lastknoten (Bolzenauge D 11,2 wie kopf_fe12), Traeger als ein Koerper, INDX-Ersatzblock."""
    from . import kopf_fe12 as KF
    exp = lambda s, n: cq.exporters.export(cq.Workplane(obj=s), os.path.join(KF.FE, n + ".step"))
    def simple_plate(pl):
        S = pl
        for j in range(6):
            Rb, c = jframe(j); d = -np.asarray(C7.AXE[j], float); S = S.fuse(cyl(c + d * H.SEAT, c - Rb[:, 2] * ((c[2] - ZPT) / Rb[2, 2] + 0.5), 5.6))
        return S.clean()
    exp(simple_plate(H.plate()), "platte_v12cfk"); exp(simple_plate(plate13()), "platte_v13")
    c0 = None
    for _, sh, _, _ in H.carrier_plates(): c0 = sh if c0 is None else c0.fuse(sh)
    exp(c0.clean(), "traeger_v12cfk")
    c1 = None
    for _, sh, _, _ in carrier13(): c1 = sh if c1 is None else c1.fuse(sh)
    exp(c1.clean(), "traeger_v13"); exp(box(*KF.DUMMY), "indx")
    info = json.load(open(os.path.join(KF.FE, "info.json"))) if os.path.exists(os.path.join(KF.FE, "info.json")) else {}
    from . import dyn12 as D
    _, hx = D.setup(); k = hx.ik((0.0, 0.0, 100.0), np.eye(3))
    info["lager"] = [dict(sitz=[float(M.EFF_J[j][0]), float(M.EFF_J[j][1]), float(M.H_FRAME)], bolzen=[float(-x) for x in C7.AXE[j]], arm=[float(x) for x in np.asarray(k["arm"][j]) / np.linalg.norm(k["arm"][j])]) for j in range(6)]
    info["H"] = float(M.H_FRAME); json.dump(info, open(os.path.join(KF.FE, "info.json"), "w"), indent=1)
def fe():
    from . import kopf_fe12 as KF
    fe_geo(); CF = KF.MAT["CFK-Platte quasiisotrop"]; IX = (20000.0, 0.35, KF.M_INDX * 1e-3 / ((KF.DUMMY[1] - KF.DUMMY[0]) * (KF.DUMMY[3] - KF.DUMMY[2]) * (KF.DUMMY[5] - KF.DUMMY[4]))); res = {}
    for nm, g in (("v12 (CFK 7 voll, Traeger CFK)", dict(plate="platte_v12cfk", carrier="traeger_v12cfk", indx="indx")), ("v13 (Fachwerkplatte, leichter Traeger)", dict(plate="platte_v13", carrier="traeger_v13", indx="indx")),
                  ("v13 Platte + Traeger v12", dict(plate="platte_v13", carrier="traeger_v12cfk", indx="indx"))):
        mesh, fes = KF.fe_model(g, maxh=6.0); r = KF.fe_solve(mesh, fes, dict(plate=CF, carrier=CF, indx=IX)); res[nm] = r; print(nm, r, flush=True)
    o = json.load(open(os.path.join(OUT, "rev13_kopf.json"))) if os.path.exists(os.path.join(OUT, "rev13_kopf.json")) else {}
    o["fe"] = res; json.dump(o, open(os.path.join(OUT, "rev13_kopf.json"), "w"), ensure_ascii=False, indent=1); return res

if __name__ == "__main__":
    a = sys.argv[1] if len(sys.argv) > 1 else "ref"
    if a == "massen":
        o = json.load(open(os.path.join(OUT, "rev13_kopf.json"))) if os.path.exists(os.path.join(OUT, "rev13_kopf.json")) else {}
        o["massen"] = massen(); json.dump(o, open(os.path.join(OUT, "rev13_kopf.json"), "w"), ensure_ascii=False, indent=1); print(json.dumps(o["massen"], indent=1, ensure_ascii=False)); sys.exit()
    if a == "fe": fe(); sys.exit()
    import time; t0 = time.time(); pose = a if a in C7.POSES else "ref"
    A = build(pose); P = A.parts; print(len(P), "Teile;", round(time.time() - t0, 1), "s")
    if "--step" in sys.argv: fn = os.path.join(OUT, "D5X-TC_v13_Kopf.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v13_Kopf") / 1e6, 2), "MB")
