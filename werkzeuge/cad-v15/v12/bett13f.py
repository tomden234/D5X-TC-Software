"""D5X-TC v13f - Bett mit Schienen statt Streben (3-PPS, wie Multipole 'Archer'): je Turm angetriebener Bettschlitten (Spindel wie bisher) mit einer
WAAGERECHTEN, RADIALEN Linearschiene (passiv), darauf ein Wagen mit dem Kugelgelenk BK (Achse senkrecht).  Bettbewegung = gleiche Zwangsbedingung wie 3-PRS
(Kugelmitte bleibt in der Turm-Radialebene) -> Bed3PRS.solve gilt unveraendert; die Strebe entfaellt, der radiale Weg laeuft auf der Schiene.
Frage des Nutzers (02.12. 10:17): geht das ohne groesseres Gehaeuse, und bis zu welcher Neigung?  Studie - aendert kein CAD-Modul.
python3 -m v12.bett13f kin|spindel|...  ->  v12/out/bett13f.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import frame12 as F
M = C7.M; RZ = C7.RZ; BED = C7.BED
OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "bett13f.json")
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(k, v): o = load(); o[k] = v; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
def u3(phi): return np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0])
TILTS = (30.0, 35.0, 40.0, 45.0, 50.0, 55.0)
BK_LIM = 56.75                                      # Anschlag BK (Haltering an der Schraube M5), Achse senkrecht -> Bedarf = Bettneigung
def kin(daz="5"):
    """Je Neigung (alle Richtungen): Kugelhoehe z (Bettebene bei z 0) und radiale Lage r je Bein, Mittenwanderung, Drehung um z."""
    out = {}
    for T in TILTS:
        zs, rs, sh = [], [], 0.0
        for az in range(0, 360, int(daz)):
            bd = BED.solve(float(az), T, 0.0); S = bd["S"]
            for i in range(3):
                u = u3(M.TOW_ANG[i]); zs.append(float(S[i, 2])); rs.append(float(S[i] @ u))
            sh = max(sh, float(np.hypot(*bd["p"][:2])))
        out[f"{T:.0f}"] = dict(kugel_z=[round(min(zs), 1), round(max(zs), 1)], kugel_r=[round(min(rs), 1), round(max(rs), 1)], hub=round(max(zs) - min(zs), 1),
                              schiene=round(max(rs) - min(rs), 1), mitte_wandert=round(sh, 1), bk_bedarf=T, bk_reserve=round(BK_LIM - T, 2))
        print(T, out[f"{T:.0f}"], flush=True)
    save("kin", out); return out

# ================================================================ Auslegung Schienenbein (Turm lokal: x tangential, y zur Mitte, R = 400 - y; z = Kugelmitte)
from v5.kin5 import Bed3PRS
RS_N, ZS_N = 240.0, -57.0                          # Kugelmitte im Bett: R 240 (statt 270, Schiene muss vor der Spindel R 322 enden), 57 unter der Druckflaeche (Kugel haengt unter dem Stern)
BEDN = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS_N, zs=ZS_N, rr=262.0, ls=90.0)
# senkrechter Aufbau unter der Kugel (Turm lokal, z relativ zur Kugelmitte): Gehaeuse BK (Oeffnung oben, Zapfen bis -25,4) auf einer Saeule (Adapter 74 hoch) auf dem
# Wagen MGN12H (Oberkante 5 ueber der Schiene), Schiene MGN12 auf dem Arm; Arm innen 30 tief (Kastenprofil 7075 30 x 30), an der Spindel nur 12 (Mutter SFU1210, Koerper nach oben).
H_POST, H_MGN12, T_ARM_IN, T_ARM_SP = 74.0, 13.0, 30.0, 12.0
Z_CAR_TOP = -13.4 - H_POST                          # Oberkante Schienenwagen -87,4
Z_RAIL_TOP = Z_CAR_TOP - 5.0                        # -92,4
Z_RAIL_BOT = Z_RAIL_TOP - 8.0                       # -100,4
Z_ARM_BOT_IN = Z_RAIL_BOT - T_ARM_IN                # -130,4 (innen, ueber dem Boden)
Z_ARM_BOT_SP = Z_RAIL_BOT - T_ARM_SP                # -112,4 (an der Spindel, ueber dem Festlager)
Z_FK_TOP = F.Z_FLOOR + F.T_BP + 27.0                # Oberkante Festlager FK10 (-263)
Z_FLOOR_TOP = F.Z_FLOOR + F.T_BP                    # Oberkante Bodenplatte (-290)
Z_KUGEL_MIN = max(Z_FK_TOP + 3.0 - Z_ARM_BOT_SP, Z_FLOOR_TOP + 5.0 - Z_ARM_BOT_IN)    # -147,6
WM_TS, Z_TS_TOP = -35.0, 2.0                        # Fuehrungswagen MGN15H des Turmschlittens: Mitte 35 unter der Kugel (Schienenende -212), Oberkante Platte 2 ueber der Kugel
Z_NUT_TOP = Z_ARM_BOT_SP - 8.0 + 40.0               # Oberkante Mutter SFU1210 (L 40, Flansch 8 unter dem Arm): -80,4 relativ zur Kugelmitte
Z_SPI_TOP = 94.0                                    # Spindelende (Welt) fuer 50 Grad: Kugel bis z 170,8, Mutter endet 80,4 darunter, + 3
R_SPI, R_SPI_D = 400.0 - F.Y_SPI, 6.0             # Spindel R 322, Gewinde D 12
L_MGN12H = 45.4
def lage(az, T):
    """Bettlage mit Hoehenausgleich: Bett so weit angehoben, dass keine Kugel tiefer als Z_KUGEL_MIN liegt (Bett-z ist frei, der Delta gleicht aus)."""
    bd = BEDN.solve(float(az), float(T), 0.0); dz = max(0.0, Z_KUGEL_MIN - float(bd["S"][:, 2].min()))
    if dz > 0: bd = BEDN.solve(float(az), float(T), dz)
    bd["dz"] = dz; return bd
def kin2(tilts="30,35,40,45,50", daz="5"):
    out = {}
    for T in [float(t) for t in tilts.split(",")]:
        zs, rs, sh, dzm = [], [], 0.0, 0.0
        for az in range(0, 360, int(daz)):
            bd = lage(az, T); S = bd["S"]; dzm = max(dzm, bd["dz"])
            for i in range(3): zs.append(float(S[i, 2])); rs.append(float(S[i] @ u3(M.TOW_ANG[i])))
            sh = max(sh, float(np.hypot(*bd["p"][:2])))
        zmax = max(zs); r1 = max(rs)
        out[f"{T:.0f}"] = dict(kugel_z=[round(min(zs), 1), round(zmax, 1)], hub=round(zmax - min(zs), 1), kugel_r=[round(min(rs), 1), round(r1, 1)], schiene_weg=round(r1 - min(rs), 1),
                              schiene_L=round(r1 - min(rs) + L_MGN12H + 20, 0), luft_wagen_spindel=round(R_SPI - R_SPI_D - (r1 + L_MGN12H / 2), 1),
                              bett_angehoben_max=round(dzm, 1), mitte_wandert=round(sh, 1), spindel_oben=round(zmax + Z_NUT_TOP + 3.0, 0), bk_reserve=round(BK_LIM - T, 2),
                              schlitten_oben=round(zmax + Z_TS_TOP, 0), schiene_innen_R=round(min(rs) - L_MGN12H / 2 - 5, 0), schiene_aussen_R=round(r1 + L_MGN12H / 2 + 5, 0))
        print(T, out[f"{T:.0f}"], flush=True)
    save("kin2", out); return out
def _rc():
    av = sys.argv[:]; sys.argv = sys.argv[:1]
    from . import reach12 as RC
    sys.argv = av; return RC
def spindel(tops="52,90,130,170,210"):
    """Spindel (Kapsel R 322, D 12 + 3 Luft) bis zur Hoehe z_top gegen Arme / Pfannen / Kopf: Duese senkrecht ueber Druckflaeche D 420, z 0 ... 500 (Raster 15 mm / 50 mm)."""
    RC = _rc(); S = RC.S; hx = RC.hx; Mv = RC.M; tops = [float(t) for t in tops.split(",")]
    sp = [(400.0 - F.Y_SPI) * u3(a) for a in Mv.TOW_ANG]
    res = {t: dict(min=9e9, wo=None, gesperrt=0) for t in tops}; n = 0
    for z in range(0, 501, 50):
        for x in np.arange(-210.0, 210.1, 15.0):
            for y in np.arange(-210.0, 210.1, 15.0):
                if x * x + y * y > 210.0 ** 2: continue
                q = RC.pose((x, y, float(z)))
                if q is None: continue
                n += 1; A1, B1, R1 = S.moving_env(q["kk"], (x, y, float(z)), np.eye(3))
                for t in tops:
                    P2 = np.array([[c[0], c[1], Z_FK_TOP] for c in sp]); Q2 = np.array([[c[0], c[1], t] for c in sp])
                    D = S.segs_dist(A1, B1, P2, Q2) - R1[:, None] - (R_SPI_D + 3.0); d = float(D.min())
                    if d < res[t]["min"]: res[t]["min"] = round(d, 1); res[t]["wo"] = (round(x), round(y), z)
                    if d < 0: res[t]["gesperrt"] += 1
    o = dict(lagen=n, je_hoehe={f"{t:.0f}": res[t] for t in tops}); save("spindel", o); print(o); return o

def raum(tilts="40,45,50", zc_min="425", spi=None):
    """Erreichbarkeit (Kapselmodell reach12, Kopf senkrecht) von Punkten auf dem geneigten Bett (mit Hoehenausgleich): je Neigung 12 Richtungen x Radien x Winkel x Hoehen.
    Zusaetzlich: Arme / Pfannen / Kopf gegen die 3 Spindeln (bis Z_SPI_TOP) und die Turmschlitten des Betts in der jeweiligen Lage (Kapseln, 8 Luft).
    Ergebnis: groesster Durchmesser, der in JEDER Richtung frei ist, je Hoehe ueber dem Bett.  Gruende: 1 Kinematik, 2 Turm, 3 Dock, 4 Wagen oben, 5 Wagen unten, 6 Wand, 7 Bettantrieb."""
    RC = _rc(); S = RC.S; Mv = RC.M; zc_min = float(zc_min); spi = Z_SPI_TOP if spi is None else float(spi)       # spi = 0: Spindel nicht vor dem Turm (Variante seitlich)
    HS = (0.3, 25.0, 50.0, 100.0, 150.0, 200.0, 250.0, 300.0); RR = (0.0, 60.0, 105.0, 140.0, 175.0, 190.0, 200.0, 210.0); out = {}
    for T in [float(t) for t in tilts.split(",")]:
        G = np.zeros((len(HS), len(RR)), int); why = {}; dmin = 9e9; zcl = 9e9
        for az in range(0, 360, 30):
            bd = lage(az, T); R = bd["R"]; A2, B2, R2 = [], [], []
            for i in range(3):
                u = u3(Mv.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); zk = float(bd["S"][i, 2]); c = R_SPI * u
                if spi: A2.append(c + [0, 0, Z_FK_TOP]); B2.append(c + [0, 0, spi]); R2.append(R_SPI_D)
                for sx in (-36.0, -12.0, 12.0, 36.0): A2.append(359.0 * u + sx * t + [0, 0, zk + Z_ARM_BOT_SP]); B2.append(359.0 * u + sx * t + [0, 0, zk + Z_TS_TOP]); R2.append(8.0)
            A2 = np.array(A2, float); B2 = np.array(B2, float); R2 = np.array(R2)
            for ih, h in enumerate(HS):
                for ir, r in enumerate(RR):
                    for ph in (range(0, 360, 30) if r else (0,)):
                        p = bd["p"] + R @ np.array([r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)), h]); q = RC.pose(tuple(p)); g = 0
                        if q is None or q["theta"] > Mv.THETA_MAX: g = 1
                        elif q["tow"] < RC.AIR: g = 2
                        elif q["wall"] < RC.AIR: g = 6
                        elif q["dock"] < RC.AIR: g = 3
                        elif q["zc"][1] > Mv.ZC_MAX: g = 4
                        elif q["zc"][0] < zc_min: g = 5
                        else:
                            A1, B1, R1 = S.moving_env(q["kk"], tuple(p), np.eye(3)); d = float((S.segs_dist(A1, B1, A2, B2) - R1[:, None] - R2[None, :]).min()); dmin = min(dmin, d)
                            if d < RC.AIR: g = 7
                        if q is not None and g in (0, 5): zcl = min(zcl, q["zc"][0])
                        if g: G[ih, ir] += 1; why[g] = why.get(g, 0) + 1
        frei = []
        for ih in range(len(HS)):
            k = 0
            while k < len(RR) and G[ih, k] == 0: k += 1
            frei.append(2 * RR[k - 1] if k else -1.0)
        out[f"{T:.0f}"] = dict(hoehe=list(HS), durchmesser_frei=frei, gruende={str(k): v for k, v in why.items()}, luft_bettantrieb_min=round(dmin, 1), wagen_z_min=round(zcl, 0))
        print(T, frei, why, "Bettantrieb", round(dmin, 1), "zc", round(zcl), flush=True)
    save(f"raum_zc{zc_min:.0f}_spi{spi:.0f}", out); return out

# ================================================================ Koerper (Studie): Bein mit Radialschiene, Bett (Stern R 252, Kugel haengt darunter)
import cadquery as cq
from . import bed12 as B, norm12 as N, gelenk3d12 as G3, gelenk13c as GC, head12 as H
from .norm12 import loc, cyl, box, fuse, cut
from .gelenk3d12 import fz
EZ = np.array([0, 0, 1.0])
G3.BVAR.setdefault("BK", dict(Rb=8.0, rn=2.5, rn2=2.5, e=11.5, gam=12.0, rsh=5.0, txt="Kaufkugel 16 mit M5, Hals = Gewindestift M5, Halterand 12 Grad"))
T_DES = 50.0                                         # Auslegungsneigung
R_RAIL = (84.0, 308.0)                              # Schiene MGN12 von R 84 bis R 308 (Laenge 224)
R_STAR = 252.0
_k = {}
def stern13f():
    """Bettstern (5083, 10) wie v12, Arme nur bis R 252; je Arm unten eine Schulter D 10 (Gewindeeinsatz / Gewinde M5) fuer den Kugel-Gewindestift bei R 240."""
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
    """Im Bett-System je Bein: Kugel D 16 bei (R_S, 0, ZS_N), Gewindestift M5 nach oben, Schulter D 10 von 11,5 bis zur Sternunterseite."""
    if "kb" not in _k:
        L = []
        for phi in M.TOW_ANG:
            c = RS_N * u3(phi) + np.array([0, 0, ZS_N]); zs = -B.ES - B.T_ST
            L.append(dict(Kugel=H.ball(8.0).moved(loc(np.eye(3), c)), Hals=cyl(c + EZ * 1.0, c + EZ * 11.6, 2.5),
                          Schulter=cyl(c + EZ * 11.5, (c[0], c[1], zs), 5.0)))
        _k["kb"] = L
    return _k["kb"]
def bein_fest(zk):
    """Turm lokal (Kugelmitte auf der Hoehe zk): Turmschlitten (Platte + 2 MGN15H), Arm (innen 30 tief, an der Spindel 12), Schiene MGN12, Mutter, Spindel."""
    yi = 400.0 - R_RAIL[0] + 5.0; y_sp = F.Y_SPI; P = {}
    P["Turmschlitten"] = box(-44, 44, 36, 46, zk + Z_ARM_BOT_SP, zk + Z_TS_TOP).fuse(N.block().moved(loc(np.eye(3), (-25.0, 20.0, zk + WM_TS)))).fuse(N.block().moved(loc(np.eye(3), (25.0, 20.0, zk + WM_TS))))
    arm = box(-15, 15, 46, y_sp + 24, zk + Z_ARM_BOT_SP, zk + Z_RAIL_BOT).fuse(box(-15, 15, y_sp + 24, yi, zk + Z_ARM_BOT_IN, zk + Z_RAIL_BOT))
    P["Arm"] = arm.cut(cyl((0, y_sp, zk - 200), (0, y_sp, zk + 50), 7.0))
    P["Schiene"] = box(-6, 6, 400.0 - R_RAIL[1], 400.0 - R_RAIL[0], zk + Z_RAIL_BOT, zk + Z_RAIL_TOP)
    P["Mutter"] = cyl((0, y_sp, zk + Z_ARM_BOT_SP - 8.0), (0, y_sp, zk + Z_ARM_BOT_SP), 21.0).fuse(cyl((0, y_sp, zk + Z_ARM_BOT_SP), (0, y_sp, zk + Z_ARM_BOT_SP + 32.0), 12.0)).cut(cyl((0, y_sp, zk - 300), (0, y_sp, zk + 50), 6.5))
    return P
def bein_wagen(zk, r):
    """Turm lokal: Schienenwagen MGN12H bei R r, Saeule D 20 bis -13,4 (Zapfen BK D 8 oben eingeklebt)."""
    y = 400.0 - r
    return dict(Schienenwagen=box(-13.5, 13.5, y - L_MGN12H / 2, y + L_MGN12H / 2, zk + Z_RAIL_TOP - 4.0, zk + Z_CAR_TOP),
                Saeule=box(-13.5, 13.5, y - 13.5, y + 13.5, zk + Z_CAR_TOP, zk + Z_CAR_TOP + 6).fuse(cyl((0, y, zk + Z_CAR_TOP + 6), (0, y, zk - 13.4), 10.0)).cut(cyl((0, y, zk - 26.0), (0, y, zk - 13.0), 4.0)))
def aufbau(bd, legs=(0, 1, 2), bett=True):
    Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; P = []
    if bett:
        for nm, s_ in (("Stern", stern13f()), ("Platte", B.platte()), ("Blech", B.blech()), ("Daemmung", B.daemmung()), ("Heizmatte", B.heizmatte(2))): P.append(dict(name=nm, grp="bett", shape=s_.moved(loc(Rb, pb))))
    Bk = G3.B_parts("BK", 30.0)
    for i in legs:
        n = "ABC"[i]; Rt, t0 = F.tower_frame(n); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1]))
        for nm, s_ in kugel_bett()[i].items(): P.append(dict(name=f"{nm}_{n}", grp="kugel", leg=i, shape=s_.moved(loc(Rb, pb))))
        for nm, s_ in bein_fest(zk).items(): P.append(dict(name=f"{nm}_{n}", grp="fest", leg=i, shape=s_.moved(loc(Rt, F.tw(n, (0, 0, 0))))))
        for nm, s_ in bein_wagen(zk, r).items(): P.append(dict(name=f"{nm}_{n}", grp="wagen", leg=i, shape=s_.moved(loc(Rt, F.tw(n, (0, 0, 0))))))
        for nm, s_, col in Bk["mov"]:
            if nm == "Armrohr": continue
            P.append(dict(name=f"{nm}_{n}", grp="gehaeuse", leg=i, shape=s_.moved(loc(fz(-EZ), S))))
        c = F.tw(n, (0, F.Y_SPI, 0)); P.append(dict(name=f"Spindel_{n}", grp="fest", leg=i, shape=cyl((c[0], c[1], Z_FK_TOP), (c[0], c[1], Z_SPI_TOP), R_SPI_D)))
    return P
def extreme(T=T_DES, daz=10):
    """Lagen: je Richtung (daz) bei T, dazu je Bein die Lagen mit kleinstem / groesstem R und tiefster / hoechster Kugel."""
    L = []
    for az in range(0, 360, int(daz)): L.append((float(az), T))
    best = {}
    for az in range(0, 360, 2):
        bd = lage(az, T)
        for i in range(3):
            S = bd["S"][i]; r = float(S @ u3(M.TOW_ANG[i])); z = float(S[2])
            for k, v, sg in (("rmin", r, -1), ("rmax", r, 1), ("zmin", z, -1), ("zmax", z, 1)):
                kk = (k, i)
                if kk not in best or sg * v > sg * best[kk][0]: best[kk] = (v, float(az))
    return sorted(set(L + [(b[1], T) for b in best.values()]))
def pruefung(T="50", daz="30"):
    """Exakte Koerper: Bett gegen Beine / Spindeln, Beine gegen Bett; je Lage kleinste Luft und Paar."""
    T = float(T); L = extreme(T, int(daz)); out = dict(T=T, lagen=len(L), min={}, kontakte=[])
    def upd(k, d, info):
        if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 2), info]
    for az, t in L:
        bd = lage(az, t); P = aufbau(bd); bb = {id(p): GC._bb(p["shape"]) for p in P}
        bett = [p for p in P if p["grp"] in ("bett", "kugel")]
        for p in [p for p in P if p["grp"] in ("fest", "wagen", "gehaeuse")]:
            for q in bett:
                if q["grp"] == "kugel" and q.get("leg") == p.get("leg") and p["grp"] == "gehaeuse": continue
                if q["grp"] == "kugel" and q.get("leg") != p.get("leg") and not GC._near(bb[id(p)], bb[id(q)], 8.0): continue
                if not GC._near(bb[id(p)], bb[id(q)], 8.0): continue
                d = GC._dist(p["shape"], q["shape"]); upd(f"{p['grp']}->{q['grp'] if q['grp'] == 'kugel' else q['name']}", d, f"{p['name']} / {q['name']} az {az:.0f} dz {bd['dz']:.0f}")
                if d <= 0.0: out["kontakte"].append([p["name"], q["name"], az])
        print(az, t, {k: v[0] for k, v in out["min"].items()}, flush=True)
    save(f"pruefung_{T:.0f}", out); return out

def umfeld(T="50", daz="30", lim="30"):
    """Exakte Koerper: Bett + Beine (alle Teile) in den Lagen von extreme() gegen Rahmen, Kammer, Schaltschrank, Kabel (alles Feste der Maschine)."""
    import importlib
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    T = float(T); lim = float(lim); env = []
    for m in ("frame", "chamber", "elec", "cable"):
        A = importlib.import_module("v12." + m + "12").build()
        for p in A.parts: env.append(dict(name=m + ":" + p["name"], shape=p["shape"], bb=GC._bb(p["shape"])))
        print(m, len(A.parts), flush=True)
    out = dict(T=T, min={}, eingriffe=[])
    for az, t in extreme(T, int(daz)) + [(0.0, 0.0)]:
        bd = lage(az, t); P = aufbau(bd)
        for p in P:
            b = GC._bb(p["shape"])
            for q in env:
                if not GC._near(b, q["bb"], lim): continue
                if p["grp"] == "fest" and ("Schiene" in q["name"] or "Fuehrungswagen" in q["name"]) and p["name"].startswith("Turmschlitten"): continue
                e = BRepExtrema_DistShapeShape(p["shape"].wrapped, q["shape"].wrapped)
                if not e.IsDone(): continue
                d = float(e.Value()); k = p["name"].split("_")[0]
                if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 1), q["name"], az, t]
                if d <= 0.0: out["eingriffe"].append([p["name"], q["name"], az, t])
        print(az, t, {k: v[:2] for k, v in out["min"].items()}, flush=True)
    save(f"umfeld_{T:.0f}", out); return out

if __name__ == "__main__":
    a = sys.argv[1:] or ["kin"]; globals()[a[0]](*a[1:])
