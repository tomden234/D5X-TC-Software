"""D5X-TC v13h - Bett mit passiven Schienen, Spindel seitlich (wie v13g), aber das Kugelgelenk UNTER dem Bett wie im Video (Multipole Archer), Variante K:
Kugel D 16 steht auf einer kurzen senkrechten Saeule direkt auf dem Schienenwagen MGN12H; die Pfanne (Gehaeuse BK + Haltering, Oeffnung nach unten) sitzt unter dem Sternarm (R 240).
Auslegung fuer 40 Grad Bettneigung.  Nutzt die Funktionen von bett13g mit eigenen Massen; Ergebnisse in v12/out/bett13h.json.  Studie - aendert kein CAD-Modul.
python3 -m v12.bett13h geo|selbst|pruefung|jobs|auswertung|kraft"""
import os, sys, math, json, itertools
os.environ.setdefault("D5X_VAR", "v12"); os.environ.pop("D5X_S_TMAX", None)
import numpy as np
from v5.kin5 import Bed3PRS, rot_tilt
from . import bett13g as G
from .bett13g import M, RZ, F, B, N, G3, GC, H, EZ, u3, loc, cyl, box, cut, fz
# ---------------------------------------------------------------- Masse der Variante K (ueberschreiben die von bett13g)
T_DES = 40.0
RS, ZS = 240.0, -56.2                               # Kugelmitte: R 240, 56,2 unter der Druckflaeche = Gehaeuse-Ruecken (13,4 ueber der Kugelmitte) an der Sternunterseite (-42,8)
H_R = 50.0                                          # Schienen-Oberkante unter der Kugelmitte (tiefste Bettunterseite ueber der Schiene bei 40 Grad: -43,2; + 6 Luft)
R_RAIL = (126.0, 300.0)                             # Schiene MGN12: R 126 ... 300 (L 174); Wagen laeuft R 128 ... 296
R_STAR = RS + 12.0                                  # Sternarm bis R 252 (wie v13f), Bohrung D 8 H7 fuer den Zapfen des Gehaeuses
Z_POST = -25.0                                      # Saeule D 20 bis 25 unter der Kugelmitte, darueber Schulter D 10 bis -11,5, Hals M5
G.RS, G.ZS, G.OFF_W, G.H_R, G.R_RAIL, G.T_DES = RS, ZS, 0.0, H_R, R_RAIL, T_DES
G.BEDS = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RS, ls=900.0)
G.JS = os.path.join(G.OUT, "bett13h.json"); G.NPZ = os.path.join(G.OUT, "bett13h_scan"); os.makedirs(G.NPZ, exist_ok=True)
Z_SPI_TOP = 82.0                                    # aus geo(): hoechste Mutterlage bei 40 Grad + 3,5
load, save, lage, stack = G.load, G.save, G.lage, G.stack
def geo(tilts="30,35,40"): return G.geo(tilts)

_k = {}
def stern():
    """Bettstern (5083, 10) wie v12, Arme bis R 252; je Arm eine Bohrung D 8 H7 bei R 240 fuer den Zapfen des Gehaeuses BK."""
    if "st" not in _k:
        zs, z1 = -B.ES - B.T_ST, -B.ES; f = cyl((0, 0, zs), (0, 0, z1), 75.0)
        for phi in M.TOW_ANG:
            Ra = np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            arm = box(0, R_STAR, -28, 28, zs, z1)
            arm = cut(arm, box(B.R_SUP - 4.5, B.R_SUP + 4.5, -2.75, 2.75, zs - 1, z1 + 1), cyl((108, 0, zs - 1), (108, 0, z1 + 1), 17.0), cyl((196, 0, zs - 1), (196, 0, z1 + 1), 12.0), cyl((RS, 0, zs - 1), (RS, 0, z1 + 1), 4.0))
            f = f.fuse(arm.moved(loc(Ra)))
        _k["st"] = f.clean().cut(cyl((0, 0, zs - 1), (0, 0, z1 + 1), 32.0))
    return _k["st"]
def bein(n, zk, r, z_spi=None):
    """Turm lokal, Welt-z: alle Teile eines Beins.  zk = Hoehe der Kugelmitte, r = Radius der Kugelmitte.  Kugel, Hals, Schulter und Saeule stehen senkrecht auf dem Schienenwagen."""
    st = stack(); s = G.SIDE[n]; yb = 400.0 - r; xs = s * G.XS; YS = G.YS; P = {}; z = lambda v: zk + v
    pl = box(-44.0, 44.0, 36, 46, z(st["arm_bot"]), z(st["top"]))
    pl = pl.cut(box(min(s * 36.0, s * 45.0), max(s * 36.0, s * 45.0), 35, 47, z(st["arm_bot"]) - 1.0, z(st["arm_bot"] + 26.0)))
    for sx in (-25.0, 25.0):
        for c in (st["c1"], st["c2"]): pl = pl.fuse(N.block().moved(loc(np.eye(3), (sx, 20.0, z(c)))))
    lug = box(xs - 23, xs + 23, 18, 64, z(st["lug"][0]), z(st["lug"][1])).cut(cyl((xs, YS, z(st["lug"][0]) - 1), (xs, YS, z(st["lug"][1]) + 1), 12.2))
    P["Turmschlitten"] = pl.fuse(lug).clean()
    P["Mutter"] = cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["fl"] + 8.0)), 21.0).fuse(cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["nut_top"])), 12.0)).cut(cyl((xs, YS, z(st["fl"]) - 1), (xs, YS, z(st["nut_top"]) + 1), 6.5))
    P["Arm"] = box(-15, 15, 46, 400.0 - R_RAIL[0] + 3.0, z(st["arm_bot"]), z(st["rail_bot"]))
    P["Schiene"] = box(-6, 6, 400.0 - R_RAIL[1], 400.0 - R_RAIL[0], z(st["rail_bot"]), z(st["rail_top"]))
    P["Schienenwagen"] = box(-13.5, 13.5, yb - G.L_W / 2, yb + G.L_W / 2, z(st["rail_top"] - 5.0), z(st["rail_top"] + 5.0))
    P["Saeule"] = box(-13.5, 13.5, yb - 13.5, yb + 13.5, z(st["rail_top"] + 5.0), z(st["rail_top"] + 11.0)).fuse(cyl((0, yb, z(st["rail_top"] + 11.0)), (0, yb, z(Z_POST)), 10.0))
    P["Schulter"] = cyl((0, yb, z(Z_POST)), (0, yb, z(-11.5)), 5.0)
    P["Hals"] = cyl((0, yb, z(-11.6)), (0, yb, z(-1.0)), 2.5)
    P["Kugel"] = H.ball(8.0).moved(loc(np.eye(3), (0, yb, zk)))
    P["Spindel"] = cyl((xs, YS, G.Z_FK_TOP), (xs, YS, Z_SPI_TOP if z_spi is None else z_spi), 6.0)
    P["Festlager"] = B.fk10().moved(loc(np.eye(3), (xs, YS, G.Z_FLOOR_TOP)))
    return P
def aufbau(bd, legs=(0, 1, 2), bett=True, drive=False):
    """Bett (Stern, Platte, Blech, Daemmung, Heizmatte) mit den drei Pfannen (Gehaeuse BK am Stern, Oeffnung nach unten) + Beine."""
    Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; P = []
    if bett:
        for nm, s_ in (("Stern", stern()), ("Platte", B.platte()), ("Blech", B.blech()), ("Daemmung", B.daemmung()), ("Heizmatte", B.heizmatte(2))): P.append(dict(name=nm, grp="bett", shape=s_.moved(loc(Rb, pb))))
    Bk = G3.B_parts("BK", 30.0)
    for i in legs:
        n = "ABC"[i]; Rt, _ = F.tower_frame(n); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); T0 = loc(Rt, F.tw(n, (0, 0, 0)))
        if bett:
            for nm, s_, col in Bk["mov"]:
                if nm == "Armrohr": continue
                P.append(dict(name=f"{nm}_{n}", grp="pfanne", leg=i, shape=s_.moved(loc(fz(Rb[:, 2]), S))))
        for nm, s_ in bein(n, zk, r).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
        if drive:
            for nm, s_ in G.antrieb_unten(n).items(): P.append(dict(name=f"{nm}_{n}", grp="bein", leg=i, shape=s_.moved(T0)))
    return P
def selbst():
    """Teile eines Beins gegeneinander (tiefste Lage, eben)."""
    st = stack(); out = {}
    for zk, r in ((st["zk_min"], 160.0), (ZS, RS)):
        P = bein("C", zk, r); bad = []
        for (a, sa), (b, sb) in itertools.combinations(P.items(), 2):
            try: v = sa.intersect(sb).Volume()
            except Exception: v = -1
            if v > 0.5 and {a, b} not in ({"Schiene", "Schienenwagen"}, {"Hals", "Kugel"}): bad.append((a, b, round(v)))
        d = {f"{a}-{b}": round(GC._dist(P[a], P[b]), 2) for a, b in (("Turmschlitten", "Festlager"), ("Mutter", "Festlager"), ("Arm", "Festlager"), ("Turmschlitten", "Spindel"), ("Saeule", "Schiene"))}
        print(zk, r, bad, d); out[f"{zk:.0f}"] = dict(durchdringung=bad, luft=d)
    save("selbst", out); return out
def pruefung(T="40", daz="15"):
    """Exakte Koerper: Beine (Arm, Schiene, Wagen, Saeule, Schulter, Hals, Turmschlitten, Mutter, Spindel) gegen das Bett mit den Pfannen;
    eigenes Gelenk (Hals / Schulter / Saeule gegen die eigene Pfanne) getrennt als 'gelenk'."""
    T = float(T); L = G.lagen_ext(T, int(daz)) + [(0.0, 0.0)]; out = dict(T=T, h_r=H_R, lagen=len(L), min={}, kontakte=[])
    def upd(k, d, info):
        if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 2), info]
    for az, t in L:
        bd = lage(az, t); P = aufbau(bd); bb = {id(p): GC._bb(p["shape"]) for p in P}
        for p in [p for p in P if p["grp"] == "bein" and not p["name"].startswith(("Kugel", "Festlager"))]:
            for q in [q for q in P if q["grp"] in ("bett", "pfanne")]:
                own = q.get("leg") == p.get("leg")
                if not GC._near(bb[id(p)], bb[id(q)], 8.0): continue
                d = GC._dist(p["shape"], q["shape"]); pn = p["name"][:-2]; qn = q["name"] if q["grp"] == "bett" else q["name"][:-2]
                k = "gelenk" if (own and q["grp"] == "pfanne" and pn in ("Hals", "Schulter", "Saeule")) else f"{pn}->{qn}"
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

# ---------------------------------------------------------------- Reichweite: Kapseln des Bettantriebs fuer die Scans aus bett13g
def bettlage(var, az, T, edge=None, t_bau=None):
    A2, B2, R2 = [], [], []; top = []; zsp = G.spi_top("S", T if t_bau is None else t_bau, edge); bd = lage(az, T, edge=edge); st = stack(); Rb = bd["R"]
    for i in range(3):
        u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); S = bd["S"][i]; zk = float(S[2]); sd = G.SIDE["ABC"[i]]; top.append(zk + st["top"])
        for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zk + st["arm_bot"]]); B2.append(359.0 * u + sx * t + [0, 0, zk + st["top"]]); R2.append(8.0)
        c = 359.0 * u + sd * G.XS * t; A2.append(c + [0, 0, zk + st["fl"]]); B2.append(c + [0, 0, zk + st["nut_top"]]); R2.append(32.0)
        A2.append(c + [0, 0, G.Z_FK_TOP]); B2.append(c + [0, 0, zsp]); R2.append(6.0)
        A2.append(S + Rb @ np.array([0, 0, 1.0])); B2.append(S + Rb @ np.array([0, 0, 9.0])); R2.append(14.0)          # Pfanne + Ende des Sternarms (unter der Druckebene)
        A2.append(S + [0, 0, -14.0]); B2.append(S + [0, 0, st["rail_top"]]); R2.append(13.0)                           # Saeule + Wagen
    return bd, np.array(A2, float), np.array(B2, float), np.array(R2), np.array(top)
G.bettlage = bettlage
SCANS = ((0, 0), (20, 0), (30, 0), (40, 0), (0, 20), (10, 10), (10, 20), (20, 20), (30, 20), (40, 20), (35, 25), (40, 25), (40, 30), (40, 35), (30, 30), (25, 20))
def jobs(teil="0", von="1"):
    for T, Hh in SCANS[int(teil)::int(von)]: print(os.path.basename(G.scan("S", str(T), str(Hh), "x", "40")), flush=True)
def auswertung():
    out = {}
    for T, Hh in SCANS:
        fn = os.path.join(G.NPZ, f"S_T{T}_H{Hh}_ex_b40.npz")
        if os.path.exists(fn): out[f"{T}_{Hh}"] = G._ev(fn); v = out[f"{T}_{Hh}"]; print(T, Hh, v["d"], v["liter_alle"], v["liter_mittel"], "| Platte", v["liter_alle_platte"], v["liter_mittel_platte"], v["gruende"])
    save("auswertung", out); return out
def kraft():
    o = G.kraft(); save("kraft_K", o["S"]); return o["S"]

if __name__ == "__main__":
    a = sys.argv[1:] or ["geo"]; globals()[a[0]](*a[1:])
