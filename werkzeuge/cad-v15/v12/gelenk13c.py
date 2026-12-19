"""D5X-TC v13c - Kauf-Kugelgelenk N1: Gelenkkopf DIN ISO 12240-4 (Masreihe K, M5, Innengewinde) auf einseitigem Bolzen (ISO 4762 M5 + 2 Distanzhuelsen 6 x 0,5),
Bolzenbock gedruckt (PA-CF, Gewindeeinsatz M5) am Kopf und am Wagen.  Studie - aendert kein CAD-Modul.
D5X_VAR=v12 python3 -m v12.gelenk13c [grenze|pruefung]   ->  v12/out/gelenk13c.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from .norm12 import loc, cyl, box
from . import head12 as H, frame12 as F, kraft12 as KR, kegel13c as KG, rev13b_kopf as RB, norm12 as N
from .gelenk3d12 import rev, fz, ALU, STEEL, CFK, PPA, LAG
from v7 import cad7 as C7
M = H.M; OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "gelenk13c.json"); KJ = os.path.join(OUT, "kegel13c.json")
RE = dict(rk=5.55, B=8.0, C1=6.0, d2=18.0, l1=27.0, d_sh=9.0, bore=5.0)        # Gelenkkopf M5 Masreihe K (z. B. igubal KBRM-05, Aurora CW-M5)
SP = dict(od=6.0, L=6.0)                                                       # Distanzhuelse D 6 x 0,5 x 6 (Praezisionsrohr abgelaengt) je Seite
SCR = dict(dk=8.5, k=5.0, L=35.0)                                              # ISO 4762 M5 x 35
BOSS = dict(r=7.0, L=14.0)                                                     # Bolzenbock: Nabe D 14 x 14 hinter der Distanzhuelse
TUBE = dict(ro=5.0, ri=4.0)                                                    # CFK-Rohr 10 x 1
PRINT = "#F0A85A"; RODE = "#9AA3AD"; BALL = "#D9DCE0"
_c = {}
def _sphere(r): return cq.Solid.makeSphere(r, angleDegrees1=-90, angleDegrees2=90)
def rod_end(Lt=40.0):
    """Lokal: Kugelmitte im Ursprung, Bohrung (Bolzen) entlang x, Schaft / Arm entlang +z.  -> (kugel, gehaeuse_mit_schaft_und_arm)"""
    k = ("re", Lt)
    if k not in _c:
        r, B, C1 = RE["rk"], RE["B"], RE["C1"]
        ball = _sphere(r).intersect(box(-B / 2, B / 2, -9, 9, -9, 9)).cut(cyl((-6, 0, 0), (6, 0, 0), RE["bore"] / 2))
        hs = cyl((-C1 / 2, 0, 0), (C1 / 2, 0, 0), RE["d2"] / 2).fuse(cyl((0, 0, 6.0), (0, 0, RE["l1"]), RE["d_sh"] / 2)).cut(_sphere(r + 0.05))
        hs = hs.cut(cyl((0, 0, RE["l1"] - 10), (0, 0, RE["l1"] + 1), 2.1))
        nut = cyl((0, 0, RE["l1"]), (0, 0, RE["l1"] + 4.0), 4.6)               # Kontermutter M5 (SW 8)
        arm = cyl((0, 0, RE["l1"] + 4.0), (0, 0, RE["l1"] + 4.0 + Lt), TUBE["ro"]).cut(cyl((0, 0, RE["l1"] + 12.0), (0, 0, RE["l1"] + 5.0 + Lt), TUBE["ri"]))
        _c[k] = (ball, hs.fuse(nut), arm)
    return _c[k]
def pin_set(side=-1):
    """Lokal wie rod_end; Bock auf der Seite side (x < 0 fuer -1).  -> (Distanzhuelsen, Schraube, Nabe des Bocks)"""
    B, L = RE["B"] / 2, SP["L"]; s = side
    sp = cyl((s * B, 0, 0), (s * (B + L), 0, 0), SP["od"] / 2).fuse(cyl((-s * B, 0, 0), (-s * (B + L), 0, 0), SP["od"] / 2))
    scr = cyl((-s * (B + L), 0, 0), (-s * (B + L + SCR["k"]), 0, 0), SCR["dk"] / 2).fuse(cyl((-s * (B + L), 0, 0), (s * (B + L + 12.0), 0, 0), 2.5))
    boss = cyl((s * (B + L), 0, 0), (s * (B + L + BOSS["L"]), 0, 0), BOSS["r"])
    return sp, scr, boss
def frame_re(u, p):
    """Gelenkkopf-Lage: z = Armrichtung u, x = Bolzen p in die Ebene senkrecht zu u gelegt (beste Armdrehung).  Kippwinkel m = asin(u.p)."""
    u = u / np.linalg.norm(u); b = p - (p @ u) * u; b = b / np.linalg.norm(b); return np.column_stack([b, np.cross(u, b), u]), math.degrees(math.asin(min(1.0, abs(float(u @ p)))))
def frame_pin(p, up=(0, 0, 1.0)):
    p = p / np.linalg.norm(p); y = np.cross(np.asarray(up, float), p); y = y / np.linalg.norm(y); return np.column_stack([p, y, np.cross(p, y)])

# ---------------------------------------------------------------- Anschlag Gehaeuse / Distanzhuelse (Kippen aus der Bolzenebene)
def grenze():
    ball, hs, arm = rod_end(10.0); sp, scr, boss = pin_set(-1); fixed = sp.fuse(scr).fuse(boss); res = {}
    for od in (5.6, 6.0, 6.5, 7.0):
        SP["od"] = od; _c.clear(); ball, hs, arm = rod_end(10.0); sp, scr, boss = pin_set(-1); fx = sp.fuse(scr).fuse(boss); lim = {}
        for sgn in (-1, 1):
            for th in np.arange(10.0, 45.0, 0.25):
                t = math.radians(th * sgn); Rm = np.array([[math.cos(t), 0, math.sin(t)], [0, 1, 0], [-math.sin(t), 0, math.cos(t)]])
                try: v = float(hs.moved(loc(Rm, (0, 0, 0))).intersect(fx).Volume())
                except Exception: v = 0.0
                if v > 0.002: lim["zum_bock" if sgn > 0 else "zur_schraube"] = round(float(th), 2); break
        res[f"huelse_D{od}"] = lim; print(od, lim, flush=True)
    SP["od"] = 6.0; _c.clear(); return res

# ---------------------------------------------------------------- Einbau am Kopf (Kopf-System v5) und am Wagen (Turm lokal)
def pins():
    o = json.load(open(KJ)); rows = o["gelenkkopf_gekoppelt"]["0"]
    pE = [np.array(r["pE"], float) for r in rows]; pC = [C7.RZ @ np.array(r["pC"], float) for r in rows]     # pC: Welt v5 -> CAD-Welt
    return pE, pC
def head_side(j, p):
    c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); a = c - p * 16.0; b = c + p * 16.0
    return (-1 if np.hypot(a[0], a[1]) < np.hypot(b[0], b[1]) else 1), c
def block_head(j, p, side, c):
    """Bolzenbock Kopf (gedruckt PA-CF): Nabe D 14 x 14 + Steg 14 breit bis auf die Plattenoberseite; 2 x M3 von unten in Gewindeeinsaetze."""
    Rp = frame_pin(p * side); B0, B1 = RE["B"] / 2 + SP["L"], RE["B"] / 2 + SP["L"] + BOSS["L"]
    boss = cyl(c + Rp[:, 0] * B0, c + Rp[:, 0] * B1, BOSS["r"])
    ph = np.array([p[0], p[1]]) * side; ph = ph / np.linalg.norm(ph); q = np.array([-ph[1], ph[0]])
    a0 = (c + Rp[:, 0] * (B0 + 3.0))[:2]; a1 = (c + Rp[:, 0] * B1)[:2]; zt = (c + Rp[:, 0] * B0)[2]; zt1 = (c + Rp[:, 0] * B1)[2]
    pts = [a0 + q * 7.0, a1 + q * 7.0, a1 - q * 7.0, a0 - q * 7.0]
    web = cq.Solid.extrudeLinear(cq.Face.makeFromWires(cq.Wire.makePolygon([cq.Vector(x, y, RB.ZPT) for x, y in pts], close=True)), cq.Vector(0, 0, min(zt, zt1) - RB.ZPT))
    f = boss.fuse(web).clean().cut(cyl(c + Rp[:, 0] * (B0 - 1), c + Rp[:, 0] * (B0 + 13.0), 2.0))         # Gewindeeinsatz M5 (Bohrung D 6,4 im Druck), hier Kernloch
    return f
def head_parts(pose=((0.0, 0.0, 150.0), None), Lt=60.0, indx=True, only=None):
    _, hx = KR.D.setup(); R0 = np.eye(3) if pose[1] is None else pose[1]; k = hx.ik(pose[0], R0); pE, _ = pins(); P = []; mv = []
    P.append(dict(name="Platte", shape=RB.plate13b(), col=CFK, alpha=1.0))
    for nm, sh, bz, dm in RB.carrier13b(): P.append(dict(name=nm, shape=sh, col=CFK, alpha=1.0))
    if indx: P.append(dict(name="INDX", shape=H.indx_head12().moved(loc(H.RS, (0, 0, 31.5))), col="#5E6067", alpha=1.0))
    ball, hs, arm = rod_end(Lt); mis = []
    for j in range(6):
        if only is not None and j not in only: continue
        p = pE[j]; side, c = head_side(j, p); Rp = frame_pin(p * side); sp, scr, boss = pin_set(-1)
        u = R0.T @ np.asarray(k["arm"][j], float); Rr, m = frame_re(u, p * side); mis.append(m)
        P += [dict(name=f"Bock_{j}", shape=block_head(j, p, side, c), col=PRINT, alpha=1.0), dict(name=f"Huelsen_{j}", shape=sp.moved(loc(Rp, c)), col=STEEL, alpha=1.0),
              dict(name=f"Schraube_{j}", shape=scr.moved(loc(Rp, c)), col="#4A4F57", alpha=1.0), dict(name=f"Kugel_{j}", shape=ball.moved(loc(Rp, c)), col=BALL, alpha=1.0)]
        mv += [dict(name=f"Gelenkkopf_{j}", shape=hs.moved(loc(Rr, c)), col=RODE, alpha=1.0, j=j), dict(name=f"Arm_{j}", shape=arm.moved(loc(Rr, c)), col="#222428", alpha=1.0, j=j)]
    return P, mv, mis
def carriage_block(s, p, c):
    """Wagen (Turm lokal): Bolzenbock gedruckt / Alu auf dem Ausleger des Wagens (Ausleger y 44 ... 104, z 16 ... 38)."""
    Rp = frame_pin(p); B0, B1 = RE["B"] / 2 + SP["L"], RE["B"] / 2 + SP["L"] + BOSS["L"]
    boss = cyl(c + Rp[:, 0] * B0, c + Rp[:, 0] * B1, BOSS["r"]); e0 = c + Rp[:, 0] * B0; e1 = c + Rp[:, 0] * B1
    tgt = np.array([s * 40.0, 92.0, 22.0]); strut = cyl(e1 + (tgt - e1) * 0.0, tgt, 6.0)                 # Strebe D 12 von der Nabe zum Ausleger
    pad = box(s * 30.0, s * 50.0, 80.0, 104.0, 12.0, 16.0)
    return boss.fuse(strut).fuse(pad).clean().cut(cyl(c + Rp[:, 0] * (B0 - 1), c + Rp[:, 0] * (B0 + 13.0), 2.0))
def carriage_base(s):
    """Wagen N1: Grundplatte und Ausleger wie v13 (ohne Sitz fuer die Grundgabel)."""
    return box(s * 7, s * 58.2, 36, 44, -32, 38).fuse(box(s * 30, s * 50, 44, 104, 16, 38)).fuse(box(s * 47, s * 54.95, -12, 36, 0, 27))
def carriage_parts(j, u_loc, Lt=60.0):
    s = -1 if j % 2 == 0 else 1; c = np.array([s * 40.0, 110.0, 0.0]); _, pC = pins(); Rt = F.tower_frame("ABC"[j // 2])[0]; p = Rt.T @ pC[j]
    if p[1] > 0: p = -p                                                            # Bock zum Wagen hin (y kleiner)
    Rp = frame_pin(p); sp, scr, boss = pin_set(-1); ball, hs, arm = rod_end(Lt); Rr, m = frame_re(-np.asarray(u_loc, float), p)      # Arm verlaesst den Wagen zum Kopf hin
    P = [dict(name="Wagen", shape=carriage_base(s), col="#8FB0E0", alpha=1.0), dict(name="MGN15H", shape=N.block().moved(loc(np.eye(3), (s * F.RAIL_X, 20.0, 0.0))), col="#9AA3AD", alpha=1.0),
         dict(name="Bock", shape=carriage_block(s, p, c), col=PRINT, alpha=1.0), dict(name="Huelsen", shape=sp.moved(loc(Rp, c)), col=STEEL, alpha=1.0),
         dict(name="Schraube", shape=scr.moved(loc(Rp, c)), col="#4A4F57", alpha=1.0), dict(name="Kugel", shape=ball.moved(loc(Rp, c)), col=BALL, alpha=1.0)]
    mv = [dict(name="Gelenkkopf", shape=hs.moved(loc(Rr, c)), col=RODE, alpha=1.0), dict(name="Arm", shape=arm.moved(loc(Rr, c)), col="#222428", alpha=1.0)]
    return P, mv, m

# ---------------------------------------------------------------- Pruefung: Durchdringung in den aeussersten Lagen
def _vol(a, b):
    try: return float(a.intersect(b).Volume())
    except Exception: return -1.0
def _bb(s):
    b = s.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin]), np.array([b.xmax, b.ymax, b.zmax])
def _near(a, b, g=1.0):
    (a0, a1), (b0, b1) = a, b; return bool(np.all(a0 - g <= b1) and np.all(b0 - g <= a1))
def _dist(a, b):
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    d = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return float(d.Value()) if d.IsDone() else -1.0
def extreme_poses(U, n=10):
    """Indizes der Lagen mit den aeussersten Armrichtungen (je Gelenk): Maximum entlang n x 2 Richtungen um den Mittelwert."""
    idx = set()
    for j in range(U.shape[1]):
        Uj = U[:, j, :]; m = Uj.mean(0); m /= np.linalg.norm(m); e1 = np.cross(m, [0, 0, 1.0]); e1 = e1 / np.linalg.norm(e1) if np.linalg.norm(e1) > 1e-6 else np.array([1.0, 0, 0]); e2 = np.cross(m, e1)
        for t in np.linspace(0, 2 * math.pi, n, endpoint=False): idx.add(int(np.argmax(Uj @ (math.cos(t) * e1 + math.sin(t) * e2))))
    return sorted(idx)
def pruefung(T_head=0, beta=26.0, limit=None, only_feasible=False):
    """Kopf: alle 6 Gelenke je Lage gegen Platte, Traeger, INDX, Boecke, Huelsen, Schrauben und gegen die Nachbargelenke.  Wagen: Gelenk gegen Wagen, Bock, Fuehrungswagen."""
    from v5.kin5 import rot_tilt
    uE, uC, kd, _ = KG.dirs13(T_head=T_head); pE, pC = pins()
    if only_feasible:                                                              # nur Lagen innerhalb der Kippgrenze (Kopf und Wagen), daraus die aeussersten
        mE = np.array([[math.degrees(math.asin(min(1.0, abs(float(uE[i, j] @ pE[j]))))) for j in range(6)] for i in range(len(uE))])
        mC = np.array([[math.degrees(math.asin(min(1.0, abs(float(uC[i, j] @ (C7.RZ.T @ pC[j])))))) for j in range(6)] for i in range(len(uC))])
        ok = np.where((mE.max(1) <= beta) & (mC.max(1) <= beta))[0]; sub = extreme_poses(uE[ok]); idx = [int(ok[i]) for i in sub]
    else: idx = extreme_poses(uE)
    if limit is not None: idx = idx[:limit]
    P0 = [(t, R) for (t, R, k) in KG.poses13(T_head)]
    res = dict(lagen_kopf=len(idx), kopf=[], min_kopf=9e9, wagen={}, min_wagen=9e9); fixed_cache = None
    for i in idx:
        if i >= len(P0): continue
        tcp, R = P0[i]; P, mv, mis = head_parts((tcp, R), Lt=60.0)
        FX = [(p["name"], p["shape"], _bb(p["shape"])) for p in P]; MV = [(p["name"], p["shape"], _bb(p["shape"]), p["j"]) for p in mv]; worst = (9e9, "")
        if max(mis) > beta: res.setdefault("kopf_ueber_kippgrenze", []).append(int(i)); print("kopf", i, "ueber Kippgrenze", round(max(mis), 1), flush=True); continue
        for nm, sh, bb, j in MV:
            for fn, fs, fb in FX:
                if fn.endswith(f"_{j}") and fn.startswith(("Huelsen", "Schraube", "Kugel")): continue       # eigene Bolzenteile: Kippgrenze getrennt (grenze)
                if not _near(bb, fb, 3.0): continue
                d = _dist(sh, fs)
                if d < worst[0]: worst = (d, f"{nm} / {fn}")
            for nm2, sh2, bb2, j2 in MV:
                if j2 <= j or not _near(bb, bb2, 3.0): continue
                d = _dist(sh, sh2)
                if d < worst[0]: worst = (d, f"{nm} / {nm2}")
        res["kopf"].append(dict(lage=int(i), abstand=round(worst[0], 2), paar=worst[1], kipp_max=round(max(mis), 1)))
        res["min_kopf"] = min(res["min_kopf"], worst[0]); print("kopf", i, round(worst[0], 2), worst[1], round(max(mis), 1), flush=True)
    for j in range(6):
        s = -1 if j % 2 == 0 else 1; Rt = F.tower_frame("ABC"[j // 2])[0]; ids = extreme_poses(uC[:, j:j + 1, :], 16); worst = (9e9, "", 0)
        for i in ids:
            u_loc = Rt.T @ (C7.RZ @ uC[i, j]); P, mv, m = carriage_parts(j, u_loc, 60.0)
            if m > beta: res.setdefault("wagen_ueber_kippgrenze", []).append((j, int(i), round(m, 1))); continue
            for p_ in mv:
                for q in P:
                    if q["name"] in ("Huelsen", "Schraube", "Kugel"): continue
                    d = _dist(p_["shape"], q["shape"])
                    if d < worst[0]: worst = (d, f"{p_['name']} / {q['name']}", m)
        res["wagen"][str(j)] = dict(abstand=round(worst[0], 2), paar=worst[1]); res["min_wagen"] = min(res["min_wagen"], worst[0]); print("wagen", j, worst, flush=True)
    return res
if __name__ == "__main__":
    o = json.load(open(JS)) if os.path.exists(JS) else {}
    what = sys.argv[1:] or ["grenze", "pruefung"]
    if "grenze" in what: o["grenze"] = grenze()
    if "pruefung" in what: o["pruefung_T0"] = pruefung(0)
    if "pruefung15" in what: o["pruefung_T15_innerhalb"] = pruefung(15, only_feasible=True)
    json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
