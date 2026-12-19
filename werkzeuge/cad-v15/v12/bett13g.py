"""D5X-TC v13g - Bett mit passiven Schienen, Spindel SEITLICH neben dem Turm (Variante S) im Vergleich zur Spindel mittig vor dem Turm (Variante M = v13f).
S: Spindel SFU1210 bei Turm lokal (+-66, 41) in der Ebene der Turmschlitten-Platte, Mutter in einem Ansatz der Platte; Schiene MGN12 vor dem Turm bis R 353;
Kugel R 250 NEBEN der Bettplatte (20 unter der Druckflaeche) am Kugelbock (wie v13e, Bohrung radial), Gehaeuse BK waagerecht radial auf einer Saeule am Schienenwagen.
Studie - aendert kein CAD-Modul.   python3 -m v12.bett13g geo|pruefung|umfeld|kraft|reach ...  ->  v12/out/bett13g.json"""
import os, sys, math, json, warnings
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
warnings.filterwarnings("ignore")
from v7 import cad7 as C7
from v5.kin5 import Bed3PRS, rot_tilt
from . import frame12 as F
M = C7.M; RZ = C7.RZ
OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "bett13g.json")
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(k, v): o = load(); o[k] = v; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
def u3(phi): return np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0])
BK_LIM = 56.75; T_DES = 50.0
Z_FLOOR_TOP = F.Z_FLOOR + F.T_BP; Z_FK_TOP = Z_FLOOR_TOP + 27.0; RAIL_END = F.RAIL_Z0          # -290 / -263 / -212

# ---------------------------------------------------------------- Variante S (Spindel seitlich)
RS, ZS = 250.0, -20.0                               # Kugelmitte im Bett-System: R 250, 20 unter der Druckflaeche (neben der Platte R 220)
SIDE = dict(A=1.0, B=-1.0, C=1.0)                   # Seite der Spindel am Turm (geprueft: A und B zur Tuer hin, C weg vom Kabelschacht)
XS, YS = 66.0, 41.0                                 # Spindelachse Turm lokal (x = SIDE * XS)
OFF_W = 30.0                                        # Schienenwagen-Mitte 30 ausserhalb der Kugel (Saeule steht mitten auf dem Wagen) -> Schiene muss weniger weit unter das Bett
H_R = 108.0                                         # Schienen-Oberkante unter der Kugelmitte (aus der Kollisionspruefung)
H_ARM = 40.0                                        # Arm 30 x 40
R_RAIL = (116.0, 353.0)                             # Schiene MGN12: R 116 ... 353 (L 237), endet 1 vor der Turmschlitten-Platte
L_W = 45.4                                          # Wagen MGN12H
DZ_C = 80.0                                         # Abstand der 2 Fuehrungswagen-Reihen MGN15H am Turmschlitten
TAG = ""
if os.environ.get("D5X_S_TMAX") in ("40", "45"):                                      # Auslegung fuer eine kleinere groesste Bettneigung: Schiene kuerzer und hoeher (aus /tmp/hr.py), Saeule kuerzer
    T_DES = float(os.environ["D5X_S_TMAX"]); H_R, R_RAIL = ((75.0, (162.0, 353.0)) if T_DES == 40.0 else (90.0, (140.0, 353.0))); TAG = f"_t{T_DES:.0f}"
def stack(h_r=None):
    h = H_R if h_r is None else h_r; arm_b = -h - 8.0 - H_ARM
    zk_min = Z_FLOOR_TOP + 5.0 - arm_b                                                 # Arm 5 ueber der Bodenplatte
    c1 = RAIL_END + 2.0 + 29.4 - zk_min                                                # untere Wagenreihe 2 ueber dem Schienenende
    fl = Z_FK_TOP + 3.0 - zk_min                                                       # Mutterflansch 3 ueber dem Festlager
    return dict(rail_top=-h, rail_bot=-h - 8.0, arm_bot=arm_b, zk_min=zk_min, c1=c1, c2=c1 + DZ_C, top=c1 + DZ_C + 32.0, fl=fl, lug=(fl + 8.0, fl + 38.0), nut_top=fl + 40.0)
BEDS = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RS, ls=900.0)
def lage(az, T, dz_extra=0.0, edge=None, bed=None, zk_min=None):
    """Bettlage: Bett so weit angehoben, dass keine Kugel unter zk_min liegt; edge: zusaetzlich so hoch, dass der tiefste Punkt der Druckflaeche (R 210) nicht unter edge liegt."""
    bed = bed or BEDS; zk_min = stack()["zk_min"] if zk_min is None else zk_min
    bd = bed.solve(float(az), float(T), 0.0); dz = max(0.0, zk_min - float(bd["S"][:, 2].min()))
    if edge is not None:
        n = bd["R"][:, 2]; low = float(bd["p"][2]) - 210.0 * math.hypot(n[0], n[1]); dz = max(dz, edge - low)
    dz += dz_extra
    if dz > 0: bd = bed.solve(float(az), float(T), dz)
    bd["dz"] = dz; return bd
def geo(tilts="30,35,40,45,50"):
    st = stack(); out = dict(stack=st)
    for T in [float(t) for t in tilts.split(",")]:
        zs, rs, sh, dzm = [], [], 0.0, 0.0
        for az in range(0, 360, 5):
            bd = lage(az, T); dzm = max(dzm, bd["dz"]); sh = max(sh, float(np.hypot(*bd["p"][:2])))
            for i in range(3): zs.append(float(bd["S"][i, 2])); rs.append(float(bd["S"][i] @ u3(M.TOW_ANG[i])))
        out[f"{T:.0f}"] = dict(kugel_z=[round(min(zs), 1), round(max(zs), 1)], hub=round(max(zs) - min(zs), 1), kugel_r=[round(min(rs), 1), round(max(rs), 1)], schiene_weg=round(max(rs) - min(rs), 1),
                              schiene_R=[round(min(rs) + OFF_W - L_W / 2 - 5, 0), round(max(rs) + OFF_W + L_W / 2 + 5, 0)], bett_hoch=round(dzm, 1), mitte_wandert=round(sh, 1),
                              spindel_oben=round(max(zs) + st["nut_top"] + 3.0, 0), schlitten_oben=round(max(zs) + st["top"], 0), bk_reserve=round(BK_LIM - T, 2))
        print(T, out[f"{T:.0f}"], flush=True)
    save("geo" + TAG, out); return out

# ================================================================ Koerper
import cadquery as cq
from . import bed12 as B, norm12 as N, gelenk3d12 as G3, gelenk13c as GC, head12 as H
from .norm12 import loc, cyl, box, fuse, cut
from .gelenk3d12 import fz
EZ = np.array([0, 0, 1.0])
G3.BVAR.setdefault("BK", dict(Rb=8.0, rn=2.5, rn2=2.5, e=11.5, gam=12.0, rsh=5.0, txt="Kaufkugel 16 mit M5, Hals = Schraube M5, Halterand 12 Grad"))
FACE = 11.5; KBX = (RS - FACE - 14.0, RS - FACE); R_STAR = RS - 11.0
_k = {}
def stern():
    """Bettstern (5083, 10) wie v12, Arme bis R 239; je Arm 2 x D 5,5 fuer den Kugelbock."""
    if "st" not in _k:
        zs, z1 = -B.ES - B.T_ST, -B.ES; f = cyl((0, 0, zs), (0, 0, z1), 75.0)
        for phi in M.TOW_ANG:
            Ra = np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            arm = box(0, R_STAR, -28, 28, zs, z1)
            arm = cut(arm, box(B.R_SUP - 4.5, B.R_SUP + 4.5, -2.75, 2.75, zs - 1, z1 + 1), cyl((108, 0, zs - 1), (108, 0, z1 + 1), 17.0), cyl((196, 0, zs - 1), (196, 0, z1 + 1), 12.0))
            f = f.fuse(arm.moved(loc(Ra)))
        _k["st"] = f.clean().cut(cyl((0, 0, zs - 1), (0, 0, z1 + 1), 32.0))
    return _k["st"]
def kugel_bett():
    """Arm-System (x radial, y tangential, z Bettnormale): Kugelbock 14 x 28 x 23,8 (Flachstange, wie v13e, Bohrung D 5,5 radial), ISO 4762 M5 x 25 von innen, Kugel D 16 bei R 250."""
    if "kb" not in _k:
        c = np.array([RS, 0.0, ZS]); ex = np.array([1.0, 0, 0])
        kb = box(KBX[0], KBX[1], -14, 14, -B.ES, -9.0).cut(cyl((KBX[0] - 1, 0, ZS), (KBX[1] + 1, 0, ZS), 2.75))
        _k["kb"] = dict(Kugelbock=kb, Kugel=H.ball(8.0).moved(loc(np.eye(3), c)), Hals=cyl(c - ex * FACE, c - ex * 7.0, 2.5),
                        Schraube=cyl((KBX[0], 0, ZS), (KBX[1], 0, ZS), 2.5).fuse(cyl((KBX[0] - 5.0, 0, ZS), (KBX[0], 0, ZS), 4.25)))
    return _k["kb"]
def bein(n, zk, r, h_r=None, z_spi=None):
    """Turm lokal, Welt-z: alle Teile eines Beins (ohne Gehaeuse BK).  zk = Hoehe der Kugelmitte, r = Radius der Kugelmitte."""
    st = stack(h_r); s = SIDE[n]; yb = 400.0 - r; yw = yb - OFF_W; xs = s * XS; P = {}; z = lambda v: zk + v
    pl = box(-44.0, 44.0, 36, 46, z(st["arm_bot"]), z(st["top"]))                      # Platte nur vor dem Turm; zur Spindel hin nur der Mutteransatz (die Spindel laeuft frei neben der Platte)
    pl = pl.cut(box(min(s * 36.0, s * 45.0), max(s * 36.0, s * 45.0), 35, 47, z(st["arm_bot"]) - 1.0, z(st["arm_bot"] + 26.0)))      # Ecke frei fuer das Festlager FK10 (tiefste Lage)
    for sx in (-25.0, 25.0):
        for c in (st["c1"], st["c2"]): pl = pl.fuse(N.block().moved(loc(np.eye(3), (sx, 20.0, z(c)))))
    lug = box(xs - 23, xs + 23, 18, 64, z(st["lug"][0]), z(st["lug"][1])).cut(cyl((xs, YS, z(st["lug"][0]) - 1), (xs, YS, z(st["lug"][1]) + 1), 12.2))
    P["Turmschlitten"] = pl.fuse(lug).clean()
    P["Mutter"] = cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["fl"] + 8.0)), 21.0).fuse(cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["nut_top"])), 12.0)).cut(cyl((xs, YS, z(st["fl"]) - 1), (xs, YS, z(st["nut_top"]) + 1), 6.5))
    P["Arm"] = box(-15, 15, 46, 400.0 - R_RAIL[0] + 3.0, z(st["arm_bot"]), z(st["rail_bot"]))
    P["Schiene"] = box(-6, 6, 400.0 - R_RAIL[1], 400.0 - R_RAIL[0], z(st["rail_bot"]), z(st["rail_top"]))
    P["Schienenwagen"] = box(-13.5, 13.5, yw - L_W / 2, yw + L_W / 2, z(st["rail_top"] - 5.0), z(st["rail_top"] + 5.0))
    sa = box(-13.5, 13.5, yb - 33.4, yw + L_W / 2, z(st["rail_top"] + 5.0), z(st["rail_top"] + 11.0)).fuse(box(-10, 10, yb - 33.4, yb - 18.4, z(st["rail_top"] + 11.0), z(-9.0))).fuse(box(-10, 10, yb - 33.4, yb - 13.4, z(-9.0), z(10.0)))    # unter dem Gehaeuse 5 zurueckgesetzt (Luft zum Sternarm)
    P["Saeule"] = sa.clean().cut(cyl((0, yb - 26.0, zk), (0, yb - 13.0, zk), 4.0))
    P["Spindel"] = cyl((xs, YS, Z_FK_TOP), (xs, YS, Z_SPI_TOP if z_spi is None else z_spi), 6.0)
    P["Festlager"] = B.fk10().moved(loc(np.eye(3), (xs, YS, Z_FLOOR_TOP)))
    return P
Z_SPI_TOP = 116.0                                   # aus geo(): hoechste Mutterlage bei 50 Grad + 3,5 -> 115,2
if TAG: Z_SPI_TOP = 91.0 if T_DES == 40.0 else 104.0                                # Auslegung 40 Grad: +90 aus geo()
def antrieb_unten(n):
    """Turm lokal: Kupplung, Laterne, Bremsmotor (92 lang) unter der Bodenplatte."""
    xs = SIDE[n] * XS
    return dict(Laterne=box(xs - 28, xs + 28, YS - 28, YS + 28, F.Z_FLOOR - 40, F.Z_FLOOR), Motor=box(xs - 21, xs + 21, YS - 21, YS + 21, F.Z_FLOOR - 40 - 92, F.Z_FLOOR - 40))
def aufbau(bd, legs=(0, 1, 2), bett=True, h_r=None, drive=False):
    Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; P = []
    if bett:
        for nm, s_ in (("Stern", stern()), ("Platte", B.platte()), ("Blech", B.blech()), ("Daemmung", B.daemmung()), ("Heizmatte", B.heizmatte(2))): P.append(dict(name=nm, grp="bett", shape=s_.moved(loc(Rb, pb))))
    Bk = G3.B_parts("BK", 30.0)
    for i in legs:
        n = "ABC"[i]; Rt, _ = F.tower_frame(n); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); T0 = loc(Rt, F.tw(n, (0, 0, 0)))
        if bett:
            phi = M.TOW_ANG[i]; Ra = Rb @ np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            for nm, s_ in kugel_bett().items(): P.append(dict(name=f"{nm}_{n}", grp="kugel", leg=i, shape=s_.moved(loc(Ra, pb))))
        for nm, s_ in bein(n, zk, r, h_r).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
        if drive:
            for nm, s_ in antrieb_unten(n).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
        for nm, s_, col in Bk["mov"]:
            if nm == "Armrohr": continue
            P.append(dict(name=f"{nm}_{n}", grp="gehaeuse", leg=i, shape=s_.moved(loc(fz(-Rt[:, 1]), S))))
    return P
def lagen_ext(T=T_DES, daz=15):
    L = [(float(az), T) for az in range(0, 360, int(daz))]; best = {}
    for az in range(0, 360, 2):
        bd = lage(az, T)
        for i in range(3):
            S = bd["S"][i]; r = float(S @ u3(M.TOW_ANG[i])); z = float(S[2])
            for k, v, sg in (("rmin", r, -1), ("rmax", r, 1), ("zmin", z, -1), ("zmax", z, 1)):
                if (k, i) not in best or sg * v > sg * best[(k, i)][0]: best[(k, i)] = (v, float(az))
    return sorted(set(L + [(b[1], T) for b in best.values()]))
def pruefung(T="50", daz="15", h_r=None, tag=""):
    """Exakte Koerper: Beine (Arm, Schiene, Wagen, Saeule, Turmschlitten, Mutter, Spindel) und Gehaeuse BK gegen das Bett (Stern, Platte, Blech, Daemmung, Heizmatte, Kugelboecke, Schrauben);
    eigenes Gelenk (Gehaeuse / Haltering gegen eigenen Hals, Kugelbock, Schraube) getrennt als 'gelenk'."""
    T = float(T); h_r = None if h_r is None else float(h_r); L = lagen_ext(T, int(daz)) + [(0.0, 0.0)]; out = dict(T=T, h_r=H_R if h_r is None else h_r, lagen=len(L), min={}, kontakte=[])
    def upd(k, d, info):
        if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 2), info]
    for az, t in L:
        bd = lage(az, t, zk_min=stack(h_r)["zk_min"]); P = aufbau(bd, h_r=h_r); bb = {id(p): GC._bb(p["shape"]) for p in P}
        for p in [p for p in P if p["grp"] in ("bein", "gehaeuse")]:
            for q in [q for q in P if q["grp"] in ("bett", "kugel")]:
                own = q.get("leg") == p.get("leg")
                if own and q["name"].startswith("Kugel_") and (p["grp"] == "gehaeuse" or p["name"].startswith("Saeule")): continue
                if not GC._near(bb[id(p)], bb[id(q)], 8.0): continue
                d = GC._dist(p["shape"], q["shape"]); k = "gelenk" if (own and p["grp"] == "gehaeuse") else f"{p['name'][:-2]}->{q['name'] if q['grp'] == 'bett' else q['name'][:-2]}"
                upd(k, d, f"{p['name']} / {q['name']} az {az:.0f} T {t:.0f}")
                if d <= 0.0: out["kontakte"].append([p["name"], q["name"], az, t])
        print(az, t, {k: v[0] for k, v in sorted(out["min"].items(), key=lambda kv: kv[1][0])[:6]}, flush=True)
    save(f"pruefung_{T:.0f}{tag}{TAG}", out); return out
def umfeld(T="50", daz="30", lim="25"):
    """Exakte Koerper: Bett + Beine + Antrieb unten gegen Rahmen, Kammer, Schaltschrank, Kabel."""
    from . import bett13g_env as EV
    T = float(T); lim = float(lim); out = dict(T=T, min={}, eingriffe=[])
    for az, t in lagen_ext(T, int(daz)) + [(0.0, 0.0)]:
        bd = lage(az, t); P = aufbau(bd, drive=True)
        for p in P:
            sk = ("Bodenplatte", "Bodendaemmung") if p["name"][:-2] in ("Festlager", "Spindel", "Laterne", "Motor") else ()
            if p["name"].startswith("Turmschlitten"): sk = ("Schiene_", "Fuehrungswagen")
            for d, qn in EV.nearest(p["shape"], lim, skip=sk):
                k = p["name"].split("_")[0]
                if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [d, qn, az, t]
                if d <= 0.0 and [p["name"], qn] not in [e[:2] for e in out["eingriffe"]]: out["eingriffe"].append([p["name"], qn, az, t])
        print(az, t, {k: v[:2] for k, v in out["min"].items()}, flush=True)
    save(f"umfeld_{T:.0f}{TAG}", out); return out

# ================================================================ Reichweite (Kapselmodell reach12) mit Bett- und Kopfneigung
HS = (0.3, 25.0, 50.0, 100.0, 150.0, 200.0, 250.0, 300.0); RR = (0.0, 60.0, 105.0, 140.0, 175.0, 190.0, 200.0, 210.0); NA = 12
NPZ = os.path.join(OUT, "bett13g_scan" + TAG); os.makedirs(NPZ, exist_ok=True)
_r = {}
def _rc():
    if "RC" not in _r:
        av = sys.argv[:]; sys.argv = sys.argv[:1]
        from . import reach12 as RC
        sys.argv = av; _r["RC"] = RC
    return _r["RC"]
def achsen():
    """Bolzenachsen BK im v5-Rahmen: Kopf (Kopf-System, A2 / B1 mit der Schlitz-Achse aus gelenk13d) und Wagen (beste Achse aus kegel13c)."""
    if "ax" not in _r:
        from . import kraft12 as KR
        K = KR.kin(); aE = [np.asarray(K["axE"][j], float) / np.linalg.norm(K["axE"][j]) for j in range(6)]
        fa = np.array(json.load(open(os.path.join(OUT, "gelenk13d.json")))["achse_vorn"]["achse"], float); fa /= np.linalg.norm(fa); aE[1] = fa; aE[2] = fa * np.array([1.0, -1.0, 1.0])
        o = json.load(open(os.path.join(OUT, "kegel13c.json")))["achsen_v12_volle_lagen"]; aC = [np.asarray(o[str(j)]["aCo"], float) for j in range(6)]
        _r["ax"] = (np.array(aE), np.array([a / np.linalg.norm(a) for a in aC]))
    return _r["ax"]
_st = {}
def spi_top(var, T, edge=None):
    """Oberes Spindelende (fest im Raum) einer Maschine, die fuer die Neigung T und die Anheberegel edge gebaut ist: hoechste Mutterlage ueber alle Richtungen + 3,5."""
    k = (var, float(T), edge)
    if k not in _st:
        if var == "S": _st[k] = max(float(lage(a, T, edge=edge)["S"][:, 2].max()) for a in range(0, 360, 15)) + stack()["nut_top"] + 3.5
        elif var == "M":
            from . import bett13f as Fm
            _st[k] = max(float((Fm.lage(a, T) if edge is None else lage(a, T, edge=edge, bed=Fm.BEDN, zk_min=Fm.Z_KUGEL_MIN))["S"][:, 2].max()) for a in range(0, 360, 15)) + Fm.Z_NUT_TOP + 3.5
        else: _st[k] = max(float(C7.BED.solve(float(a), float(T), 0.0)["zh"].max()) for a in range(0, 360, 15)) + 15.5
    return _st[k]
def bettlage(var, az, T, edge=None, t_bau=None):
    """-> bd (v5-Rahmen), Kapseln des Bettantriebs (A, B, r), Oberkante der Bettschlitten je Turm.  t_bau: Neigung, fuer die die Spindel gebaut ist (Standard: T)."""
    A2, B2, R2 = [], [], []; top = []; zsp = spi_top(var, T if t_bau is None else t_bau, edge)
    if var == "S":
        bd = lage(az, T, edge=edge); st = stack()
        for i in range(3):
            u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); S = bd["S"][i]; zk = float(S[2]); sd = SIDE["ABC"[i]]; top.append(zk + st["top"])
            for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zk + st["arm_bot"]]); B2.append(359.0 * u + sx * t + [0, 0, zk + st["top"]]); R2.append(8.0)
            A2.append(359.0 * u + sd * XS * t + [0, 0, zk + st["fl"]]); B2.append(359.0 * u + sd * XS * t + [0, 0, zk + st["nut_top"]]); R2.append(32.0)      # Mutteransatz 46 x 46
            c = 359.0 * u + sd * XS * t; A2.append(c + [0, 0, Z_FK_TOP]); B2.append(c + [0, 0, zsp]); R2.append(6.0)
            A2.append(S); B2.append(S + 34.0 * u); R2.append(12.0)                                                    # Gehaeuse BK + Saeulenkopf
            A2.append(S + 23.4 * u + [0, 0, -3.0]); B2.append(S + 23.4 * u + [0, 0, st["rail_top"]]); R2.append(13.0)   # Saeule
    elif var == "M":
        from . import bett13f as Fm
        bd = Fm.lage(az, T) if edge is None else lage(az, T, edge=edge, bed=Fm.BEDN, zk_min=Fm.Z_KUGEL_MIN)
        for i in range(3):
            u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); zk = float(bd["S"][i, 2]); c = Fm.R_SPI * u; top.append(zk + Fm.Z_TS_TOP)
            A2.append(c + [0, 0, Z_FK_TOP]); B2.append(c + [0, 0, zsp]); R2.append(6.0)
            for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zk + Fm.Z_ARM_BOT_SP]); B2.append(359.0 * u + sx * t + [0, 0, zk + Fm.Z_TS_TOP]); R2.append(8.0)
    else:                                                                                                             # "V" = Streben v13e / v12 (bis 30 Grad)
        bd = C7.BED.solve(float(az), float(T), 0.0); bd["dz"] = 0.0
        for i in range(3):
            u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); zh = float(bd["zh"][i]); c = 322.0 * u; top.append(zh + 72.0)
            A2.append(c + [0, 0, Z_FK_TOP]); B2.append(c + [0, 0, zsp]); R2.append(6.0)
            for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zh - 12.0]); B2.append(359.0 * u + sx * t + [0, 0, zh + 72.0]); R2.append(8.0)
    return bd, np.array(A2, float), np.array(B2, float), np.array(R2), np.array(top)
def scan(var="S", T="50", Hk="0", edge="x", t_bau="50", force=""):
    """Je Richtung psi (12): Bettnormale um T nach psi + 180 geneigt, Kopfachse um Hk nach psi geneigt (Relativneigung T + Hk), Punkte (Hoehe, Radius, Winkel) auf dem Bett.
    Speichert je Lage die Rohwerte (Armwinkel, Luft Turm / Wand / Dock / Bettantrieb, Wagenhoehen, groesster Gelenkwinkel, Luft Delta-Wagen - Bettschlitten) als npz."""
    T = float(T); Hk = float(Hk); edge = None if edge in ("x", None) else float(edge); t_bau = max(float(t_bau), T)
    fn = os.path.join(NPZ, f"{var}_T{T:.0f}_H{Hk:.0f}_e{'x' if edge is None else f'{edge:.0f}'}_b{t_bau:.0f}.npz")
    if os.path.exists(fn) and not force: return fn
    RC = _rc(); S = RC.S; hx = RC.hx; aE, aC = achsen(); sh = (NA, len(HS), len(RR), NA)
    ok = np.zeros(sh, bool); th = np.full(sh, 99.0); tow = np.full(sh, -99.0); wall = np.full(sh, -99.0); dock = np.full(sh, -99.0); cap = np.full(sh, -99.0); zlo = np.full(sh, -999.0); zhi = np.full(sh, 9999.0)
    gj = np.full(sh, 99.0); gap = np.full(sh, -999.0); bett = np.full(sh, -99.0); info = []; lam = np.linspace(0.0, 1.0, 7)[:, None, None]
    tw_i = [int(np.argmax([hx.P[j][:2] @ u3(a)[:2] for a in M.TOW_ANG])) for j in range(6)]
    for ia in range(NA):
        psi = 30.0 * ia; bd, A2, B2, R2, top = bettlage(var, psi + 180.0, T, edge, t_bau); Rb = bd["R"]; Rh = rot_tilt(psi, Hk)
        info.append((float(bd["dz"]), float(bd["S"][:, 2].max()), float(bd["S"][:, 2].min())))
        for ih, h in enumerate(HS):
            for ir, r in enumerate(RR):
                for ip in range(NA):
                    if r == 0.0 and ip: continue
                    ph = math.radians(30.0 * ip); p = bd["p"] + Rb @ np.array([r * math.cos(ph), r * math.sin(ph), h]); q = RC.pose(tuple(p), Rh)
                    if q is None: continue
                    kk = q["kk"]; ix = (ia, ih, ir, ip); ok[ix] = True; th[ix] = q["theta"]; tow[ix] = q["tow"]; wall[ix] = q["wall"]; dock[ix] = q["dock"]; zlo[ix], zhi[ix] = q["zc"]
                    arm = np.asarray(kk["arm"], float); uE = (Rh.T @ arm.T).T
                    gj[ix] = float(np.degrees(np.arccos(np.clip(np.r_[np.einsum("ij,ij->i", uE, aE), np.einsum("ij,ij->i", arm, aC)], -1, 1))).max())
                    A1, B1, R1 = S.moving_env(kk, tuple(p), Rh); cap[ix] = float((S.segs_dist(A1, B1, A2, B2) - R1[:, None] - R2[None, :]).min())
                    gap[ix] = float(min(kk["zc"][j] - 35.0 - top[tw_i[j]] for j in range(6)))
                    Q = ((A1[None] + lam * (B1 - A1)[None]) - bd["p"]) @ Rb; zb = Q[..., 2] - R1[None]; ins = np.hypot(Q[..., 0], Q[..., 1]) <= 221.0 + R1[None]     # Kopf / Arme / Bogen ueber der Bettplatte (R 220)
                    bett[ix] = float(zb[ins].min()) if ins.any() else 99.0
        for a in (ok, th, tow, wall, dock, cap, zlo, zhi, gj, gap, bett): a[ia, :, 0, 1:] = a[ia, :, 0, :1]
        pass
    np.savez_compressed(fn, ok=ok, th=th, tow=tow, wall=wall, dock=dock, cap=cap, zlo=zlo, zhi=zhi, gj=gj, gap=gap, bett=bett, info=np.array(info), spi=spi_top(var, t_bau, edge)); return fn
def frei(fn, zc_min=425.0, th_max=None, lim_j=55.0, air=8.0, gap_min=10.0, bett_min=None):
    """Maske der freien Lagen aus einem Scan und Zaehlung der Gruende (erster zutreffender)."""
    d = np.load(fn); th_max = M.THETA_MAX if th_max is None else th_max
    c = [("Kinematik / Armwinkel", ~d["ok"] | (d["th"] > th_max)), ("Turm", d["tow"] < air), ("Kammerwand", d["wall"] < air), ("Dockseite", d["dock"] < air), ("Wagen oben", d["zhi"] > M.ZC_MAX),
         ("Gelenk BK", d["gj"] > lim_j), ("Kopf auf Bettplatte", d["bett"] < (-1e9 if bett_min is None else bett_min)), ("Bettantrieb", d["cap"] < air), ("Wagen unten", d["zlo"] < zc_min), ("Bettschlitten", d["gap"] < gap_min)]
    bad = np.zeros(d["ok"].shape, bool); why = {}
    for nm, m in c:
        n = int((m & ~bad).sum())
        if n: why[nm] = n
        bad |= m
    return ~bad, why, d
_W = {}
def gewicht():
    """Volumen je Gitterpunkt [Liter]: Ringflaeche (Grenzen mittig zwischen den Radien, aussen R 215) / 12 x Schichthoehe (Grenzen mittig, 0 ... 325)."""
    if "w" not in _W:
        rb = [0.0] + [0.5 * (a + b) for a, b in zip(RR[:-1], RR[1:])] + [215.0]; hb = [0.0] + [0.5 * (a + b) for a, b in zip(HS[:-1], HS[1:])] + [325.0]
        ar = np.array([math.pi * (rb[i + 1] ** 2 - rb[i] ** 2) for i in range(len(RR))]) / NA; dh = np.diff(hb)
        _W["w"] = (dh[:, None, None] * ar[None, :, None] * np.ones((1, 1, NA))) / 1e6
    return _W["w"]
def liter(free):
    """-> (Raum, der in JEDER Neigungsrichtung frei ist; Mittel ueber die Richtungen) in Litern."""
    w = gewicht(); return float((free.all(axis=0) * w).sum()), float((free * w[None]).sum() / free.shape[0])
def jobs(spec):
    """spec: 'S:50:0:x:50,M:...'"""
    for j in spec.split(","):
        fn = scan(*j.split(":")); print(os.path.basename(fn), flush=True)
def durchmesser(free):
    """free: bool [psi, h, r, phi] -> je Hoehe der groesste Durchmesser, der in jeder Richtung und an jedem Winkel frei ist (-1: nicht einmal die Mitte)."""
    o = []
    for ih in range(len(HS)):
        k = 0
        while k < len(RR) and free[:, ih, k, :].all(): k += 1
        o.append(2 * RR[k - 1] if k else -1.0)
    return o

# ================================================================ Kraefte / Steifigkeit (3 Kugeln auf frei laufenden radialen Schienen: Kugelkraft nur tangential + senkrecht)
def kraft(m_bett="9.3", m_teil="2.0", f_quer="20.0"):
    """Statik je Variante und Lage: Gewicht Bett (Schwerpunkt 18 unter der Druckflaeche) + Bauteil (80 ueber der Flaeche) + Querkraft an der Duese (R 150, h 100, alle Richtungen).
    -> groesste Senkrecht- / Tangentialkraft je Kugel, Momente am Turmschlitten und am Schienenwagen, Spindelkraft, Haltemoment; Steifigkeit je Bein als Abschaetzung."""
    from . import bett13f as Fm
    mb, mt, fq = float(m_bett), float(m_teil), float(f_quer); g = 9.81; out = {}
    E, G_ = 70000.0, 26000.0
    V_ = dict(S=dict(lage=lambda a, T: lage(a, T), h_ball=H_R, r_sl=353.0, r_spi=359.0, x_spi=XS, n_row=2, dz=DZ_C, arm=(30.0, 40.0), col=("vierkant", 20.0, H_R - 13.0), m_bein=1.9, off=OFF_W, tm=T_DES),
              M=dict(lage=lambda a, T: Fm.lage(a, T), h_ball=-Fm.Z_RAIL_TOP, r_sl=354.0, r_spi=Fm.R_SPI, x_spi=0.0, n_row=1, dz=0.0, arm=(30.0, 30.0), col=("rund", 20.0, 74.0), m_bein=1.6, off=0.0, tm=50.0))
    for var, c in V_.items():
        o = {}
        for T in [t_ for t_ in (0.0, 30.0, 40.0, 50.0) if t_ <= c["tm"]]:
            vmax = hmax = mp = mr = mw = 0.0; vmin = 9e9; rmin, rmax = 9e9, 0.0
            for az in range(0, 360, 15):
                bd = c["lage"](az, T); Sb = bd["S"]; R = bd["R"]; p = bd["p"]
                A = np.zeros((6, 6)); cols = []
                for i in range(3):
                    u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0])
                    for k, d in enumerate((t, np.array([0, 0, 1.0]))): A[:3, 2 * i + k] = d; A[3:, 2 * i + k] = np.cross(Sb[i], d)
                loads = [(p + R @ np.array([0, 0, -18.0]), np.array([0, 0, -mb * g])), (p + R @ np.array([0, 0, 80.0]), np.array([0, 0, -mt * g]))]
                for q in [None] + list(range(0, 360, 45)):
                    L = list(loads)
                    if q is not None: L.append((p + R @ np.array([150.0 * math.cos(math.radians(az)), 150.0 * math.sin(math.radians(az)), 100.0]), fq * u3(q)))
                    b = np.zeros(6)
                    for pt, f in L: b[:3] -= f; b[3:] -= np.cross(pt, f)
                    x = np.linalg.solve(A, b)
                    for i in range(3):
                        Hh, Vv = x[2 * i], x[2 * i + 1]; r = float(np.hypot(*Sb[i, :2])); rmin = min(rmin, r); rmax = max(rmax, r)
                        vmax = max(vmax, Vv); vmin = min(vmin, Vv); hmax = max(hmax, abs(Hh))
                        mp = max(mp, abs(Vv) * (376.0 - r) / 1000.0); mr = max(mr, abs(Vv) * c["x_spi"] / 1000.0 + abs(Hh) * (376.0 - r) / 1000.0); mw = max(mw, abs(Hh) * c["h_ball"] / 1000.0)
            fs = vmax + c["m_bein"] * g
            o[f"{T:.0f}"] = dict(V_max=round(vmax, 1), V_min=round(vmin, 1), H_max=round(hmax, 1), M_nick_Turmschlitten_Nm=round(mp, 2), M_roll_gier_Turmschlitten_Nm=round(mr, 2), M_roll_Schienenwagen_Nm=round(mw, 2),
                                 F_spindel=round(fs, 1), M_halte_Nm=round(fs * 0.010 / (2 * math.pi) * 0.9, 3), M_heben_Nm=round(fs * 0.010 / (2 * math.pi) / 0.9, 3), r_kugel=(round(rmin, 1), round(rmax, 1)))
        # Steifigkeit je Bein (Abschaetzung, Kugel innen = laengster Hebel): tangential und senkrecht
        r_in = o[f"{c['tm']:.0f}"]["r_kugel"][0]; Lh = c["r_sl"] - r_in - c["off"]; b_, h_ = c["arm"]; hb = c["h_ball"]
        Iy = b_ * h_ ** 3 / 12.0; Iz = h_ * b_ ** 3 / 12.0; a_, c_ = max(b_, h_), min(b_, h_); J = a_ * c_ ** 3 * (1 / 3.0 - 0.21 * c_ / a_ * (1 - c_ ** 4 / (12 * a_ ** 4)))
        kind, dcol, Lc = c["col"]; Ic = dcol ** 4 / 12.0 if kind == "vierkant" else math.pi * dcol ** 4 / 64.0
        k_roll = 3.0e6                                                               # Nmm/rad Rollsteifigkeit MGN12H (Annahme, leichte Vorspannung Z1)
        ct = dict(saeule=Lc ** 3 / (3 * E * Ic), wagen_rollen=hb ** 2 / k_roll, arm_torsion=(hb + 8.0 + h_ / 2) ** 2 * Lh / (G_ * J), arm_biegung=Lh ** 3 / (3 * E * Iz))
        k_blk = 60000.0                                                              # N/mm je Fuehrungswagen MGN15H radial (Annahme)
        cv = dict(arm_biegung=Lh ** 3 / (3 * E * Iy))
        if c["n_row"] == 2: cv["turmschlitten_nicken"] = (376.0 - r_in) ** 2 / (2 * k_blk * (c["dz"] / 2) ** 2 * 2)
        else: cv["turmschlitten_nicken"] = (376.0 - r_in) ** 2 / (2 * 2.5e7)       # 2 Wagen MGN15H nebeneinander: Nicksteifigkeit je Wagen ca. 25 Nm/mrad (Annahme)
        kt = 1 / sum(ct.values()); kv = 1 / sum(cv.values())
        o["steif"] = dict(hebel_mm=round(Lh, 1), tangential_N_mm=round(kt, 0), senkrecht_N_mm=round(kv, 0), anteile_tangential_um_N={k: round(v * 1000, 2) for k, v in ct.items()}, anteile_senkrecht_um_N={k: round(v * 1000, 2) for k, v in cv.items()},
                          bett_quer_N_mm=round(1.5 * kt, 0), bett_senkrecht_N_mm=round(3 * kv, 0))
        out[var] = o; print(var, json.dumps(o, ensure_ascii=False))
    save("kraft" + TAG, out); return out

# ================================================================ Auswertung der Scans
def _fn(var, T, H, e="x", b=50):
    if TAG and var == "S": b = int(T_DES)
    return os.path.join(NPZ, f"{var}_T{T:.0f}_H{H:.0f}_e{e if e == 'x' else f'{float(e):.0f}'}_b{max(b, T):.0f}.npz")
def _ev(fn, **kw):
    fr, why, d = frei(fn, **kw); la, lm = liter(fr); fb, whyb, _ = frei(fn, bett_min=1.0, **kw); lab, lmb = liter(fb)
    gp = d["gap"][fr]
    return dict(d=[float(x) for x in durchmesser(fr)], d_platte=[float(x) for x in durchmesser(fb)], liter_alle=round(la, 1), liter_mittel=round(lm, 1), liter_alle_platte=round(lab, 1), liter_mittel_platte=round(lmb, 1), gruende=why, frei=int(fr.sum()),
                spindel_oben=round(float(d["spi"]), 1), bett_hoch=round(float(d["info"][:, 0].max()), 1), schlitten_luft_min=round(float(gp.min()), 1) if gp.size else None, wagen_tief=round(float(d["zlo"][fr].min()), 1) if gp.size else None)
def hoehe_noetig(thetas=(15, 20, 30, 40, 45, 50, 60, 65, 70, 75, 80)):
    """Noetige Hoehe der Duesenspitze ueber der Bettplatte je Relativneigung und Richtung (kopffeste Teile: INDX-Huelle, Gelenkplatte, Pfannen, Fuehrungsbogen; 1 mm Luft)."""
    RC = _rc(); S = RC.S; q = RC.pose((0.0, 0.0, 150.0), np.eye(3)); A1, B1, R1 = S.moving_env(q["kk"], (0.0, 0.0, 150.0), np.eye(3))
    idx = [i for i in range(len(R1)) if i >= 12 or i % 2 == 1]; P = np.r_[A1[idx], B1[idx]] - np.array([0.0, 0.0, 150.0]); rr = np.r_[R1[idx], R1[idx]]; o = {}
    for th in thetas:
        hs = []
        for psi in range(0, 360, 15):
            Rr = rot_tilt(float(psi), float(th)); z = (P @ Rr.T)[:, 2] - rr; hs.append(1.0 - float(z.min()))      # Kopf relativ zum Bett um th nach psi geneigt
        o[str(th)] = dict(min=round(max(0.0, min(hs)), 1), max=round(max(hs), 1), psi_min=int(np.argmin(hs)) * 15, psi_max=int(np.argmax(hs)) * 15)
    return o
def auswertung():
    out = {}; ex = os.path.exists
    # A: Vergleich bei senkrechtem Kopf
    A = {}
    for var, b in (("S", 50), ("M", 50), ("V", 30), ("S", 30), ("S", 40), ("M", 30), ("M", 40)):
        for T in (0, 20, 30, 40, 45, 50):
            fn = _fn(var, T, 0, "x", b)
            if ex(fn) and T <= b: A[f"{var}{b}_{T}"] = _ev(fn)
    out["vergleich"] = A
    # B: Hebel - Bett anheben (Spindel laenger) und Delta-Wagen tiefer
    B = {}
    for var in ("S", "M"):
        for T in (30, 40, 50):
            for H in (0, 20, 35):
                for e in ("x", "-60", "-30", "0"):
                    fn = _fn(var, T, H, e)
                    if not ex(fn): continue
                    for zc in (425, 400, 375, 350, 325):
                        B[f"{var}_{T}_{H}_{e}_{zc}"] = _ev(fn, zc_min=float(zc))
    out["hebel"] = B
    # C: Zusammenspiel Bett + Kopf
    C = {}
    for var, b in (("S", 50), ("M", 50), ("V", 30)):
        for T in (0, 10, 15, 20, 25, 30, 35, 40, 45, 50):
            for H in (0, 10, 20, 25, 30, 35):
                fn = _fn(var, T, H, "x", b)
                if ex(fn) and T <= b: C[f"{var}_{T}_{H}"] = _ev(fn)
    out["zusammenspiel"] = C; out["hoehe_noetig"] = hoehe_noetig()
    save("auswertung" + TAG, out)
    f = lambda v: " ".join(f"{x:4.0f}" for x in v)
    print("A Vergleich (Kopf senkrecht): D je Hoehe", HS)
    for k, v in A.items(): print(f"  {k:8s} {f(v['d'])} | L alle {v['liter_alle']:5.1f} mittel {v['liter_mittel']:5.1f} | Spindel {v['spindel_oben']:6.1f} Luft Schlitten {v['schlitten_luft_min']} zc_min {v['wagen_tief']} | {v['gruende']}")
    print("B Hebel")
    for k, v in B.items(): print(f"  {k:18s} {f(v['d'])} | L alle {v['liter_alle']:5.1f} mittel {v['liter_mittel']:5.1f} | Spindel {v['spindel_oben']:6.1f} hoch {v['bett_hoch']:5.1f} Luft {v['schlitten_luft_min']}")
    print("C Zusammenspiel")
    for k, v in C.items(): print(f"  {k:10s} th {sum(float(x) for x in k.split('_')[1:]):3.0f} {f(v['d'])} | L alle {v['liter_alle']:5.1f} mittel {v['liter_mittel']:5.1f} | mit Platte {v['liter_alle_platte']:5.1f} {v['liter_mittel_platte']:5.1f} | {v['gruende']}")
    print(json.dumps(out["hoehe_noetig"]))
    return out

if __name__ == "__main__":
    a = sys.argv[1:] or ["geo"]; globals()[a[0]](*a[1:])
