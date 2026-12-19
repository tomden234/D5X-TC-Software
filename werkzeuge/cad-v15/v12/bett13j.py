"""D5X-TC v13j - Bettbein OHNE Dreh- und Fraesteile (Regel des Nutzers vom 03.12.2026): Schienen, Spindel seitlich neben dem Turm, Auslegung 40 Grad.
Gegenueber v13i:  Distanzhuelsen Platte - Stern 12 statt 24 (Stern 12 naeher am Bett), Kugelknopf D 20 an einer Stahl-Distanzhuelse D 10 x 12 unter dem Stern,
Sitzsaeule GEDRUCKT (Kegel 90 Grad, 2 Scheibenmagnete D 10 x 5 beim Druck eingelegt), Schiene nur 42 unter der Kugel (kurzer Hebel am Wagen MGN12H),
Arm = Profil 40 x 40 (gerade gesaegt), Turmschlitten gedruckt, Mutter in einem gekauften Mutterngehaeuse.
python3 -m v12.bett13j geo|selbst|pruefung|umfeld|halt|jobs"""
import os, sys, math, json, itertools
os.environ.setdefault("D5X_VAR", "v12"); os.environ.pop("D5X_S_TMAX", None)
import numpy as np
import cadquery as cq
from v5.kin5 import Bed3PRS, rot_tilt
from . import bett13i as I
from .bett13i import G, M, RZ, F, B, N, GC, H, EZ, u3, loc, cyl, box, cut, K0
# ---------------------------------------------------------------- Masse
T_DES = float(os.environ.get("D5X_J_T", "40"))
L_HU = 12.0; ES = -B.Z_P1 + L_HU; T_ST = B.T_ST          # Sternoberkante 20,8 unter der Druckebene (v12 / v13i: 32,8)
RB, Z_FLAT, L_SLEEVE = 10.0, 8.0, 12.0
RS = 240.0; ZS = -ES - T_ST - L_SLEEVE - Z_FLAT          # Kugelmitte 50,8 unter der Druckflaeche
H_R = 42.0 if T_DES == 40.0 else 62.0                    # Schienenoberkante unter der Kugelmitte (aus der Unterseiten-Regel, 6 Luft)
R_RAIL = (126.0, 300.0) if T_DES == 40.0 else (104.0, 306.0)
R_STAR = RS + 12.0; ALPHA = 45.0
R_MOUTH, R_BODY = 8.5, 11.0
R_MAG, H_MAG, N_MAG, GAP_AIR, SKIN = 5.0, 5.0, 2, 0.4, 0.6     # 2 Magnete D 10 x 5 uebereinander, 0,6 Druckhaut + 0,4 Luft unter der Kugel
Z_CONTACT = -RB * math.cos(math.radians(ALPHA)); R_CONTACT = RB * math.sin(math.radians(ALPHA))
Z_MOUTH = Z_CONTACT + (R_MOUTH - R_CONTACT); Z_CONE0 = -RB - GAP_AIR; Z_MAGTOP = Z_CONE0 - SKIN
T_SL = 16.0                                              # Turmschlitten gedruckt: 16 dick (v13i: Alu 10)
NH = dict(bx=20.0, by=26.0, h=35.0)                      # Mutterngehaeuse (Kaufteil, Masse ANGENOMMEN 40 x 52 x 35 - am Datenblatt pruefen)
for k, v in dict(RS=RS, ZS=ZS, H_R=H_R, L_SLEEVE=L_SLEEVE, R_RAIL=R_RAIL, R_STAR=R_STAR, T_DES=T_DES).items(): setattr(I, k, v)
G.RS, G.ZS, G.OFF_W, G.H_R, G.R_RAIL, G.T_DES = RS, ZS, 0.0, H_R, R_RAIL, T_DES
G.BEDS = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RS, ls=900.0)
TAG = "" if T_DES == 40.0 else f"_t{T_DES:.0f}"
G.JS = os.path.join(G.OUT, "bett13j.json"); G.NPZ = os.path.join(G.OUT, "bett13j_scan" + TAG); os.makedirs(G.NPZ, exist_ok=True)
load, save, lage, stack = G.load, G.save, G.lage, G.stack
def geo(tilts="30,35,40"):
    G.TAG = TAG; o = G.geo(tilts if T_DES == 40.0 else "40,45"); return o
_k = {}
def stern():
    """Bettstern 10 wie v12, aber 12 naeher an der Platte (Distanzhuelsen 12); Arme bis R 252, Durchgang D 5,5 bei R 240."""
    if "st" not in _k:
        zs, z1 = -ES - T_ST, -ES; f = cyl((0, 0, zs), (0, 0, z1), 75.0)
        for phi in M.TOW_ANG:
            Ra = np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
            arm = box(0, R_STAR, -28, 28, zs, z1)
            arm = cut(arm, box(B.R_SUP - 4.5, B.R_SUP + 4.5, -2.75, 2.75, zs - 1, z1 + 1), cyl((108, 0, zs - 1), (108, 0, z1 + 1), 17.0), cyl((196, 0, zs - 1), (196, 0, z1 + 1), 12.0), cyl((RS, 0, zs - 1), (RS, 0, z1 + 1), 2.75))
            f = f.fuse(arm.moved(loc(Ra)))
        _k["st"] = f.clean().cut(cyl((0, 0, zs - 1), (0, 0, z1 + 1), 32.0))
    return _k["st"]
def kugel_bett():
    """Arm-System: Kugelknopf D 20 (Planflaeche oben), Stahl-Distanzhuelse D 10 x 5,3 x 12, ISO 4762 M5 x 30 mit Scheibe von oben durch den Sternarm."""
    if "kb" not in _k:
        c = np.array([RS, 0.0, ZS]); z1 = -ES
        ball = H.ball(RB).cut(box(-RB - 1, RB + 1, -RB - 1, RB + 1, Z_FLAT, RB + 1)).moved(loc(np.eye(3), c))
        _k["kb"] = dict(Kugel=ball, Huelse=cyl(c + EZ * Z_FLAT, c + EZ * (Z_FLAT + L_SLEEVE), 5.0),
                        Schraube=cyl((RS, 0, z1), (RS, 0, z1 + 1.0), 5.0).fuse(cyl((RS, 0, z1 + 1.0), (RS, 0, z1 + 6.0), 4.25)))
    return _k["kb"]
def sitz(yb, zk):
    """Turm lokal: gedruckte Sitzsaeule (PA-CF / ABS): Fuss 27 x 45 x 6 auf dem Wagen MGN12H (4 x M3 von oben in die Wagengewinde), Koerper D 22 mit 4 Rippen,
    oben Kegel 90 Grad; darunter geschlossene Tasche D 10,2 x 10 fuer 2 Magnete (beim Druck eingelegt), 0,6 Haut ueber dem Magnet."""
    st = stack(); z0 = zk + st["rail_top"] + 5.0; V = cq.Vector
    s = box(-13.5, 13.5, yb - 22.7, yb + 22.7, z0, z0 + 6.0).fuse(cyl((0, yb, z0 + 6.0), (0, yb, zk + Z_MOUTH), R_BODY))
    for a in (0, 90, 180, 270):
        c, sn = math.cos(math.radians(a)), math.sin(math.radians(a)); L = 13.5 if a in (0, 180) else 22.0
        rib = cq.Workplane("XZ").polyline([(R_BODY - 1, 0), (L, 0), (R_BODY - 1, 16.0)]).close().extrude(1.5, both=True).val()
        s = s.fuse(rib.moved(cq.Location(V(0, yb, z0 + 6.0), V(0, 0, 1), a)))
    kegel = cq.Solid.makeCone((Z_CONE0 - Z_CONTACT) + R_CONTACT, R_MOUTH + 0.6, (Z_MOUTH + 0.6) - Z_CONE0, pnt=V(0, yb, zk + Z_CONE0), dir=V(0, 0, 1))
    s = s.cut(kegel).cut(cyl((0, yb, zk + Z_MAGTOP - N_MAG * H_MAG - 0.2), (0, yb, zk + Z_MAGTOP), R_MAG + 0.1))
    for sx, sy in itertools.product((-10.0, 10.0), repeat=2): s = s.cut(cyl((sx, yb + sy, z0 - 1), (sx, yb + sy, z0 + 7.0), 1.7))
    mag = cyl((0, yb, zk + Z_MAGTOP - N_MAG * H_MAG), (0, yb, zk + Z_MAGTOP), R_MAG)
    return s.clean(), mag
def bein(n, zk, r, z_spi=None):
    """Turm lokal, Welt-z: Turmschlitten (gedruckt, 16 dick) mit 4 x MGN15H, Mutterngehaeuse (Kaufteil) seitlich angeschraubt, Arm = Profil 40 x 40,
    Schiene MGN12 + Wagen MGN12H, gedruckte Sitzsaeule mit Magneten, Spindel, Festlager FK10."""
    st = stack(); s = G.SIDE[n]; yb = 400.0 - r; xs = s * G.XS; YS = G.YS; P = {}; z = lambda v: zk + v
    y1 = 36.0 + T_SL
    pl = box(-44.0, 44.0, 36, y1, z(st["arm_bot"]), z(st["top"]))
    pl = pl.cut(box(min(s * 36.0, s * 45.0), max(s * 36.0, s * 45.0), 35, y1 + 1, z(st["arm_bot"]) - 1.0, z(st["arm_bot"] + 26.0)))                # Ecke frei fuer das Festlager FK10
    pl = pl.fuse(box(-26.0, 26.0, y1, y1 + 30.0, z(st["arm_bot"] - 0.0), z(st["rail_bot"] + 14.0)).cut(box(-20.2, 20.2, y1 - 1, y1 + 31.0, z(st["arm_bot"]) - 1, z(st["rail_bot"]) + 0.2)))   # Schuh um das Profilende (6 Wand, 14 Decke bis unter die Schiene)
    for sx in (-25.0, 25.0):
        for c in (st["c1"], st["c2"]): pl = pl.fuse(N.block().moved(loc(np.eye(3), (sx, 20.0, z(c)))))
    P["Turmschlitten"] = pl.clean()
    zn = z(st["fl"] + 8.0)
    P["Mutterngehaeuse"] = box(xs - NH["bx"], xs + NH["bx"], YS - NH["by"], YS + NH["by"], zn, zn + NH["h"]).cut(cyl((xs, YS, zn - 1), (xs, YS, zn + NH["h"] + 1), 12.2))
    P["Mutter"] = cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["fl"] + 8.0)), 21.0).fuse(cyl((xs, YS, z(st["fl"])), (xs, YS, z(st["nut_top"])), 12.0)).cut(cyl((xs, YS, z(st["fl"]) - 1), (xs, YS, z(st["nut_top"]) + 1), 6.5))
    P["Arm"] = box(-20, 20, y1, 400.0 - R_RAIL[0] + 3.0, z(st["arm_bot"]), z(st["rail_bot"]))
    P["Schiene"] = box(-6, 6, 400.0 - R_RAIL[1], 400.0 - R_RAIL[0], z(st["rail_bot"]), z(st["rail_top"]))
    P["Schienenwagen"] = box(-13.5, 13.5, yb - G.L_W / 2, yb + G.L_W / 2, z(st["rail_top"] - 5.0), z(st["rail_top"] + 5.0))
    P["Saeule"], P["Magnet"] = sitz(yb, zk)
    P["Spindel"] = cyl((xs, YS, G.Z_FK_TOP), (xs, YS, Z_SPI_TOP if z_spi is None else z_spi), 6.0)
    P["Festlager"] = B.fk10().moved(loc(np.eye(3), (xs, YS, G.Z_FLOOR_TOP)))
    return P
Z_SPI_TOP = 93.0 if T_DES == 40.0 else 110.0             # aus geo(): spindel_oben
I.stern, I.kugel_bett, I.sitz, I.bein = stern, kugel_bett, sitz, bein
aufbau = I.aufbau
def selbst():
    st = stack(); out = {}
    for zk, r in ((st["zk_min"], 160.0), (ZS, RS)):
        P = bein("C", zk, r); bad = []
        for (a, sa), (b, sb) in itertools.combinations(P.items(), 2):
            try: v = sa.intersect(sb).Volume()
            except Exception: v = -1
            if v > 0.5 and {a, b} not in ({"Schiene", "Schienenwagen"}, {"Saeule", "Magnet"}, {"Mutter", "Mutterngehaeuse"}): bad.append((a, b, round(v)))
        ball = H.ball(RB).moved(loc(np.eye(3), (0, 400.0 - r, zk)))
        d = {"Kugel-Sitz": round(GC._dist(ball, P["Saeule"]), 3), "Kugel-Magnet": round(GC._dist(ball, P["Magnet"]), 3), "Durchdringung Kugel-Sitz mm3": round(ball.intersect(P["Saeule"]).Volume(), 3),
             "Turmschlitten-Festlager": round(GC._dist(P["Turmschlitten"], P["Festlager"]), 2), "Mutterngehaeuse-Festlager": round(GC._dist(P["Mutterngehaeuse"], P["Festlager"]), 2),
             "Saeule-Schiene": round(GC._dist(P["Saeule"], P["Schiene"]), 2), "Mutterngehaeuse-Turmschlitten": round(GC._dist(P["Mutterngehaeuse"], P["Turmschlitten"]), 2)}
        print(zk, r, bad, d); out[f"{zk:.0f}"] = dict(durchdringung=bad, luft=d)
    out["saeule_volumen_cm3"] = round(P["Saeule"].Volume() / 1000.0, 1); save("selbst" + TAG, out); return out
def pruefung(T=None, daz="15"):
    T = str(T_DES if T is None else T); o = I.pruefung(T, daz); d = load(); d[f"pruefung_{float(T):.0f}{TAG}"] = d.pop(f"pruefung_{float(T):.0f}") if TAG else d[f"pruefung_{float(T):.0f}"]
    json.dump(d, open(G.JS, "w"), indent=1); return o
def umfeld(T=None, daz="30", lim="25"): return I.umfeld(str(T_DES if T is None else T), daz, lim)
def halt(mu="0.12"):
    I.Z_FLAT, I.L_SLEEVE = Z_FLAT, L_SLEEVE; return I.halt(mu)
# ---------------------------------------------------------------- Reichweite (wie bett13g.scan, zusaetzlich die Armrichtungen je Lage fuer die Gelenkkopf-Auswertung)
def bettlage(var, az, T, edge=None, t_bau=None):
    A2, B2, R2 = [], [], []; top = []; zsp = G.spi_top("S", T if t_bau is None else t_bau, edge); bd = lage(az, T, edge=edge); st = stack(); Rb = bd["R"]
    for i in range(3):
        u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); S = bd["S"][i]; zk = float(S[2]); sd = G.SIDE["ABC"[i]]; top.append(zk + st["top"])
        for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zk + st["arm_bot"]]); B2.append(359.0 * u + sx * t + [0, 0, zk + st["top"]]); R2.append(8.0)
        c = 359.0 * u + sd * G.XS * t; A2.append(c + [0, 0, zk + st["fl"]]); B2.append(c + [0, 0, zk + st["fl"] + 8.0 + NH["h"]]); R2.append(33.0)   # Mutter + Mutterngehaeuse 40 x 52
        A2.append(c + [0, 0, G.Z_FK_TOP]); B2.append(c + [0, 0, zsp]); R2.append(6.0)
        A2.append(S); B2.append(S + Rb @ np.array([0, 0, 25.0])); R2.append(14.0)                                      # Kugel, Huelse, Ende des Sternarms (alles unter der Druckebene)
        A2.append(S + [0, 0, -12.0]); B2.append(S + [0, 0, st["rail_top"]]); R2.append(14.0)                            # Sitzsaeule + Wagen
    return bd, np.array(A2, float), np.array(B2, float), np.array(R2), np.array(top)
G.bettlage = bettlage
HS, RR, NA = G.HS, G.RR, G.NA
def scan(T="0", Hk="0", force=""):
    """Je Richtung psi: Bett um T nach psi + 180, Kopf um Hk nach psi geneigt.  Wie bett13g.scan; zusaetzlich 'arm' (6 Armrichtungen, v5-Rahmen) je Lage."""
    T = float(T); Hk = float(Hk); fn = os.path.join(G.NPZ, f"J_T{T:.0f}_H{Hk:.0f}.npz")
    if os.path.exists(fn) and not force: return fn
    RC = G._rc(); S = RC.S; hx = RC.hx; sh = (NA, len(HS), len(RR), NA)
    ok = np.zeros(sh, bool); th = np.full(sh, 99.0); tow = np.full(sh, -99.0); wall = np.full(sh, -99.0); dock = np.full(sh, -99.0); cap = np.full(sh, -99.0); zlo = np.full(sh, -999.0); zhi = np.full(sh, 9999.0)
    gap = np.full(sh, -999.0); bett = np.full(sh, -99.0); arms = np.zeros(sh + (6, 3)); info = []; lam = np.linspace(0.0, 1.0, 7)[:, None, None]
    tw_i = [int(np.argmax([hx.P[j][:2] @ u3(a)[:2] for a in M.TOW_ANG])) for j in range(6)]
    for ia in range(NA):
        psi = 30.0 * ia; bd, A2, B2, R2, top = bettlage("S", psi + 180.0, T, None, T_DES); Rb = bd["R"]; Rh = rot_tilt(psi, Hk)
        info.append((float(bd["dz"]), float(bd["S"][:, 2].max()), float(bd["S"][:, 2].min())))
        for ih, h in enumerate(HS):
            for ir, r in enumerate(RR):
                for ip in range(NA):
                    if r == 0.0 and ip: continue
                    ph = math.radians(30.0 * ip); p = bd["p"] + Rb @ np.array([r * math.cos(ph), r * math.sin(ph), h]); q = RC.pose(tuple(p), Rh)
                    if q is None: continue
                    kk = q["kk"]; ix = (ia, ih, ir, ip); ok[ix] = True; th[ix] = q["theta"]; tow[ix] = q["tow"]; wall[ix] = q["wall"]; dock[ix] = q["dock"]; zlo[ix], zhi[ix] = q["zc"]
                    a = np.asarray(kk["arm"], float); arms[ix] = a / np.linalg.norm(a, axis=1)[:, None]
                    A1, B1, R1 = S.moving_env(kk, tuple(p), Rh); cap[ix] = float((S.segs_dist(A1, B1, A2, B2) - R1[:, None] - R2[None, :]).min())
                    gap[ix] = float(min(kk["zc"][j] - 35.0 - top[tw_i[j]] for j in range(6)))
                    Q = ((A1[None] + lam * (B1 - A1)[None]) - bd["p"]) @ Rb; zb = Q[..., 2] - R1[None]; ins = np.hypot(Q[..., 0], Q[..., 1]) <= 221.0 + R1[None]
                    bett[ix] = float(zb[ins].min()) if ins.any() else 99.0
        for a in (ok, th, tow, wall, dock, cap, zlo, zhi, gap, bett, arms): a[ia, :, 0, 1:] = a[ia, :, 0, :1]
    np.savez_compressed(fn, ok=ok, th=th, tow=tow, wall=wall, dock=dock, cap=cap, zlo=zlo, zhi=zhi, gap=gap, bett=bett, arm=arms.astype(np.float32), info=np.array(info), gj=np.zeros(sh)); return fn
SCANS = ((0, 0), (20, 0), (30, 0), (40, 0), (0, 10), (0, 15), (0, 20), (0, 25), (0, 30), (10, 10), (20, 10), (30, 10), (40, 10), (20, 15), (30, 15), (40, 15), (20, 20), (30, 20), (40, 20), (40, 25), (30, 25), (0, 35), (40, 30))
def jobs(teil="0", von="1"):
    for T, Hh in SCANS[int(teil)::int(von)]: print(os.path.basename(scan(str(T), str(Hh))), flush=True)

if __name__ == "__main__":
    a = sys.argv[1:] or ["geo"]; globals()[a[0]](*a[1:])
