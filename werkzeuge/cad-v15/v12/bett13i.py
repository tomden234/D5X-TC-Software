"""D5X-TC v13i - wie v13h (Schienen, Spindel seitlich, Auslegung 40 Grad), aber das Gelenk UMGEKEHRT und nur aus Kaufteilen + einem Drehteil:
die Kugel haengt am Bett (Kugelknopf Stahl aehnlich DIN 319 Form C, D 20, M5, mit ISO 4762 M5 und Distanzhuelse D 10 x 6 unter den Sternarm geschraubt),
der Sitz steht auf dem Schienenwagen MGN12H (Sitzsaeule: Drehteil Stahl mit Kegel 90 Grad, Oeffnung nach oben, darunter ein Scheibenmagnet D 10 x 5 Guete SH).
Gehalten von Schwerkraft + Magnet.  Nutzt bett13h / bett13g; Ergebnisse in v12/out/bett13i.json.  Studie - aendert kein CAD-Modul.
python3 -m v12.bett13i geo|selbst|pruefung|umfeld"""
import os, sys, math, json, itertools
os.environ.setdefault("D5X_VAR", "v12"); os.environ.pop("D5X_S_TMAX", None)
import numpy as np
import cadquery as cq
from v5.kin5 import Bed3PRS
from . import bett13h as K0
from .bett13h import G, M, RZ, F, B, N, GC, H, EZ, u3, loc, cyl, box, cut
# ---------------------------------------------------------------- Masse
T_DES = 40.0
RB = 10.0                                           # Kugelknopf D 20: Hoehe 18 -> Planflaeche D 12 liegt 8 ueber der Kugelmitte
Z_FLAT = 8.0
L_SLEEVE = 6.0                                      # Distanzhuelse D 10 x 5,3 x 6 zwischen Sternunterseite und Planflaeche
RS = 240.0; ZS = -B.ES - B.T_ST - L_SLEEVE - Z_FLAT # Kugelmitte 56,8 unter der Druckflaeche
H_R = 50.0; R_RAIL = K0.R_RAIL; R_STAR = RS + 12.0
ALPHA = 45.0                                        # Kegelsitz 90 Grad: Beruehrkreis 45 Grad unter dem Aequator
R_MOUTH = 8.5; R_BODY = 11.0; R_FLANGE = 19.0       # Sitz: Muendung D 17, Koerper D 22, Flansch D 38 x 5 (4 x M3 im Bild 20 x 20)
R_MAG, H_MAG, GAP_MAG = 5.0, 5.0, 0.4               # Scheibenmagnet D 10 x 5, 0,4 unter der Kugel
Z_CONTACT = -RB * math.cos(math.radians(ALPHA)); R_CONTACT = RB * math.sin(math.radians(ALPHA))
Z_MOUTH = Z_CONTACT + (R_MOUTH - R_CONTACT)         # Oberkante des Sitzes unter der Kugelmitte (-5,6)
Z_POCKET = Z_CONTACT - (R_CONTACT - (R_MAG + 0.05)) # hier geht der Kegel in die Magnettasche ueber (-9,1)
G.RS, G.ZS, G.OFF_W, G.H_R, G.R_RAIL, G.T_DES = RS, ZS, 0.0, H_R, R_RAIL, T_DES
G.BEDS = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RS, ls=900.0)
G.JS = os.path.join(G.OUT, "bett13i.json")
Z_SPI_TOP = K0.Z_SPI_TOP
load, save, lage, stack = G.load, G.save, G.lage, G.stack
def geo(tilts="30,35,40"): return G.geo(tilts)

_k = {}
def stern():
    """Bettstern (5083, 10) wie v12, Arme bis R 252; je Arm ein Durchgang D 5,5 bei R 240 fuer die Schraube der Kugel."""
    if "st" not in _k:
        zs, z1 = -B.ES - B.T_ST, -B.ES; f = cyl((0, 0, zs), (0, 0, z1), 75.0)
        for phi in M.TOW_ANG:
            Ra = np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            arm = box(0, R_STAR, -28, 28, zs, z1)
            arm = cut(arm, box(B.R_SUP - 4.5, B.R_SUP + 4.5, -2.75, 2.75, zs - 1, z1 + 1), cyl((108, 0, zs - 1), (108, 0, z1 + 1), 17.0), cyl((196, 0, zs - 1), (196, 0, z1 + 1), 12.0), cyl((RS, 0, zs - 1), (RS, 0, z1 + 1), 2.75))
            f = f.fuse(arm.moved(loc(Ra)))
        _k["st"] = f.clean().cut(cyl((0, 0, zs - 1), (0, 0, z1 + 1), 32.0))
    return _k["st"]
def kugel_bett():
    """Arm-System (x radial, y tangential, z Bettnormale): Kugelknopf D 20 (Planflaeche oben), Distanzhuelse D 10 x 6, Schraube ISO 4762 M5 x 25 mit Scheibe von oben durch den Sternarm."""
    if "kb" not in _k:
        c = np.array([RS, 0.0, ZS]); z1 = -B.ES
        ball = H.ball(RB).cut(box(-RB - 1, RB + 1, -RB - 1, RB + 1, Z_FLAT, RB + 1)).moved(loc(np.eye(3), c))
        _k["kb"] = dict(Kugel=ball, Huelse=cyl(c + EZ * Z_FLAT, c + EZ * (Z_FLAT + L_SLEEVE), 5.0),
                        Schraube=cyl((RS, 0, z1), (RS, 0, z1 + 1.0), 5.0).fuse(cyl((RS, 0, z1 + 1.0), (RS, 0, z1 + 6.0), 4.25)))
    return _k["kb"]
def sitz(yb, zk):
    """Turm lokal: Sitzsaeule (ein Drehteil, Stahl): Flansch D 38 x 5 auf dem Wagen, Koerper D 22, oben Kegel 90 Grad, Tasche D 10,1 fuer den Magnet, Durchgang D 3,2 zum Ausdruecken."""
    st = stack(); z0 = zk + st["rail_top"] + 5.0; V = cq.Vector
    s = cyl((0, yb, z0), (0, yb, z0 + 5.0), R_FLANGE).fuse(cyl((0, yb, z0 + 5.0), (0, yb, zk + Z_MOUTH), R_BODY))
    kegel = cq.Solid.makeCone(R_MAG + 0.05, R_MOUTH + 0.6, (Z_MOUTH + 0.6) - Z_POCKET, pnt=V(0, yb, zk + Z_POCKET), dir=V(0, 0, 1))
    zt = -RB - GAP_MAG - H_MAG - 0.5
    s = s.cut(kegel).cut(cyl((0, yb, zk + zt), (0, yb, zk + Z_POCKET + 0.01), R_MAG + 0.05)).cut(cyl((0, yb, z0 - 1), (0, yb, zk + zt + 0.01), 1.6))
    mag = cyl((0, yb, zk - RB - GAP_MAG - H_MAG), (0, yb, zk - RB - GAP_MAG), R_MAG)
    return s.clean(), mag
def bein(n, zk, r, z_spi=None):
    """Turm lokal, Welt-z: Turmschlitten, Mutter, Arm, Schiene, Wagen wie v13h; darauf die Sitzsaeule mit Magnet."""
    P = K0.bein(n, zk, r, z_spi)
    for k in ("Saeule", "Schulter", "Hals", "Kugel"): P.pop(k)
    P["Saeule"], P["Magnet"] = sitz(400.0 - r, zk)
    return P
def aufbau(bd, legs=(0, 1, 2), bett=True, drive=False):
    Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; P = []
    if bett:
        for nm, s_ in (("Stern", stern()), ("Platte", B.platte()), ("Blech", B.blech()), ("Daemmung", B.daemmung()), ("Heizmatte", B.heizmatte(2))): P.append(dict(name=nm, grp="bett", shape=s_.moved(loc(Rb, pb))))
    for i in legs:
        n = "ABC"[i]; Rt, _ = F.tower_frame(n); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); T0 = loc(Rt, F.tw(n, (0, 0, 0)))
        if bett:
            phi = M.TOW_ANG[i]; Ra = Rb @ np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            for nm, s_ in kugel_bett().items(): P.append(dict(name=f"{nm}_{n}", grp="kugel", leg=i, shape=s_.moved(loc(Ra, pb))))
        for nm, s_ in bein(n, zk, r).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
        if drive:
            for nm, s_ in G.antrieb_unten(n).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
    return P
def selbst():
    """Teile eines Beins gegeneinander (tiefste Lage, eben) und Sitz der Kugel (Abstand Kugel - Sitzsaeule soll 0 sein, Kugel - Magnet = Spalt)."""
    st = stack(); out = {}
    for zk, r in ((st["zk_min"], 160.0), (ZS, RS)):
        P = bein("C", zk, r); bad = []
        for (a, sa), (b, sb) in itertools.combinations(P.items(), 2):
            try: v = sa.intersect(sb).Volume()
            except Exception: v = -1
            if v > 0.5 and {a, b} != {"Schiene", "Schienenwagen"}: bad.append((a, b, round(v)))
        ball = H.ball(RB).moved(loc(np.eye(3), (0, 400.0 - r, zk)))
        d = {"Kugel-Sitz": round(GC._dist(ball, P["Saeule"]), 3), "Kugel-Magnet": round(GC._dist(ball, P["Magnet"]), 3), "Durchdringung Kugel-Sitz mm3": round(ball.intersect(P["Saeule"]).Volume(), 3),
             "Turmschlitten-Festlager": round(GC._dist(P["Turmschlitten"], P["Festlager"]), 2), "Saeule-Schiene": round(GC._dist(P["Saeule"], P["Schiene"]), 2), "Saeule-Arm": round(GC._dist(P["Saeule"], P["Arm"]), 2)}
        print(zk, r, bad, d); out[f"{zk:.0f}"] = dict(durchdringung=bad, luft=d)
    save("selbst", out); return out
def pruefung(T="40", daz="15"):
    """Exakte Koerper: Beine (Arm, Schiene, Wagen, Sitzsaeule, Turmschlitten, Mutter, Spindel) gegen das Bett mit Kugeln, Huelsen und Schrauben.
    Eigenes Gelenk (Sitzsaeule gegen eigene Huelse / Schraube und gegen den Stern) getrennt als 'gelenk'; die eigene Kugel liegt im Sitz und wird nicht gewertet."""
    T = float(T); L = G.lagen_ext(T, int(daz)) + [(0.0, 0.0)]; out = dict(T=T, h_r=H_R, lagen=len(L), min={}, kontakte=[])
    def upd(k, d, info):
        if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 2), info]
    for az, t in L:
        bd = lage(az, t); P = aufbau(bd); bb = {id(p): GC._bb(p["shape"]) for p in P}
        for p in [p for p in P if p["grp"] == "bein" and not p["name"].startswith(("Magnet", "Festlager"))]:
            for q in [q for q in P if q["grp"] in ("bett", "kugel")]:
                own = q.get("leg") == p.get("leg"); pn = p["name"][:-2]; qn = q["name"] if q["grp"] == "bett" else q["name"][:-2]
                if own and qn == "Kugel" and pn == "Saeule": continue
                if not GC._near(bb[id(p)], bb[id(q)], 8.0): continue
                d = GC._dist(p["shape"], q["shape"])
                k = "gelenk" if (pn == "Saeule" and (qn == "Stern" or (own and qn in ("Huelse", "Schraube")))) else f"{pn}->{qn}"
                upd(k, d, f"{p['name']} / {q['name']} az {az:.0f} T {t:.0f}")
                if d <= 0.0: out["kontakte"].append([p["name"], q["name"], az, t])
        print(az, t, {k: v[0] for k, v in sorted(out["min"].items(), key=lambda kv: kv[1][0])[:6]}, flush=True)
    save(f"pruefung_{T:.0f}", out); return out
def umfeld(T="40", daz="30", lim="25"):
    """Exakte Koerper: Bett + Beine + Antrieb unten gegen Rahmen, Kammer, Schaltschrank, Kabel."""
    from . import bett13g_env as EV
    T = float(T); lim = float(lim); out = dict(T=T, min={}, eingriffe=[])
    for az, t in G.lagen_ext(T, int(daz)) + [(0.0, 0.0)]:
        bd = lage(az, t); P = aufbau(bd, drive=True)
        for p in P:
            sk = ("Bodenplatte", "Bodendaemmung") if p["name"][:-2] in ("Festlager", "Spindel", "Laterne", "Motor") else ()
            if p["name"].startswith("Turmschlitten"): sk = ("Schiene_", "Fuehrungswagen")
            for d, qn in EV.nearest(p["shape"], lim, skip=sk):
                k = p["name"].split("_")[0]
                if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [d, qn, az, t]
                if d <= 0.0 and [p["name"], qn] not in [e[:2] for e in out["eingriffe"]]: out["eingriffe"].append([p["name"], qn, az, t])
        print(az, t, {k: v[:2] for k, v in out["min"].items()}, flush=True)
    save(f"umfeld_{T:.0f}", out); return out
def halt(mu="0.12"):
    """Schwerkraft / Magnet (Sitz am Wagen, Achse senkrecht): je Neigung und Querkraft an der Duese die kleinste Auflagekraft, die groesste Schraeglage der Kraft und die noetige Magnetkraft
    fuer den Kegel 90 Grad ohne Reibung und mit Reibung mu; dazu die Biegung der Schraube M5."""
    mu = float(mu); mb, mt, g = 9.3, 2.0, 9.81; out = {}; a0 = math.radians(ALPHA); a1 = a0 + math.atan(mu)
    for T in (0.0, 20.0, 30.0, 40.0):
        for fq in (0.0, 5.0, 10.0, 20.0, 30.0):
            r = dict(V_min=9e9, V_max=0.0, H_max=0.0, schraeg=0.0, magnet=0.0, magnet_reibung=0.0)
            for az in range(0, 360, 15):
                bd = lage(az, T); Sb = bd["S"]; R = bd["R"]; p = bd["p"]; A = np.zeros((6, 6)); tt = []
                for i in range(3):
                    u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); tt.append(t)
                    for k, d in enumerate((t, np.array([0, 0, 1.0]))): A[:3, 2 * i + k] = d; A[3:, 2 * i + k] = np.cross(Sb[i], d)
                loads = [(p + R @ np.array([0, 0, -18.0]), np.array([0, 0, -mb * g])), (p + R @ np.array([0, 0, 80.0]), np.array([0, 0, -mt * g]))]
                for q in ([None] if fq == 0 else range(0, 360, 30)):
                    for ph in ((0,) if fq == 0 else range(0, 360, 60)):
                        L = list(loads)
                        if q is not None: L.append((p + R @ np.array([150 * math.cos(math.radians(ph)), 150 * math.sin(math.radians(ph)), 100.0]), fq * u3(q)))
                        b = np.zeros(6)
                        for pt, f in L: b[:3] -= f; b[3:] -= np.cross(pt, f)
                        x = np.linalg.solve(A, b)
                        for i in range(3):
                            Hh, V = abs(x[2 * i]), x[2 * i + 1]
                            r["V_min"] = min(r["V_min"], V); r["V_max"] = max(r["V_max"], V); r["H_max"] = max(r["H_max"], Hh); r["schraeg"] = max(r["schraeg"], math.degrees(math.atan2(Hh, V)))
                            r["magnet"] = max(r["magnet"], Hh / math.tan(a0) - V); r["magnet_reibung"] = max(r["magnet_reibung"], Hh / math.tan(a1) - V)
            out[f"{T:.0f}_{fq:.0f}"] = {k: round(float(v), 1) for k, v in r.items()}; print(T, fq, out[f"{T:.0f}_{fq:.0f}"], flush=True)
    hm = max(v["H_max"] for k, v in out.items() if k.endswith("_20")); arm = Z_FLAT + L_SLEEVE            # Querkraft an der Kugelmitte, Einspannung an der Sternunterseite
    out["schraube"] = dict(H=hm, hebel=arm, moment_Nmm=round(hm * arm, 0), spannung_MPa=round(hm * arm / (math.pi * 4.134 ** 3 / 32), 0))
    save("halt", out); return out

if __name__ == "__main__":
    a = sys.argv[1:] or ["geo"]; globals()[a[0]](*a[1:])
