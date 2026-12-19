"""D5X-TC v13e - Bettgelenke mit moeglichst wenigen Sonderteilen (Studie, aendert kein CAD-Modul).
Kugelgelenk am Bettstern = Gelenk BK (gleiche Kugel, Schraube, Gehaeuse, Haltering wie Kopf / Arme), aber QUER liegend: Gehaeuseachse parallel zur Drehachse
des Schlittens (Turm-Tangente).  Die Strebe dreht nur um diese Achse -> die Gehaeuseachse bleibt im Raum fest; das Gelenk sieht nur die Querneigung des Betts.
Kugel haengt an einer Schraube M5 aus dem Kugelbock (am Bettstern), Gehaeuse-Zapfen D 8 in der Strebe.  Drehgelenk am Schlitten: 2 x 608-2Z im Strebenauge
auf Zylinderstift 8 m6, Auge seitlich versetzt (Drehachse ist eine Linie - der Versatz aendert die Kinematik nicht).  Dazu: Anschlagstifte fuer das PEI-Blech.
python3 -m v12.bett13e winkel|kraft|grenze|pruefung|schaft|alles  ->  v12/out/bett13e.json"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import frame12 as F
M = C7.M; RZ = C7.RZ; BED = C7.BED
OUT = os.path.join(os.path.dirname(__file__), "out"); JS = os.path.join(OUT, "bett13e.json")
Y_HNG = F.TOW_R0 - M.BED_RR                     # Drehachse des Schlittens, Turm lokal y (R 262)
LS = M.BED_LS
G = 9.81
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(k, v): o = load(); o[k] = v; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1, default=float)
def u3(phi): return np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0])
def lagen(tmax=30.0, dt=2.5, daz=5):
    for tilt in np.arange(0.0, tmax + 0.01, dt):
        for az in (range(0, 360, daz) if tilt > 0 else (0,)):
            yield float(az), float(tilt), BED.solve(float(az), float(tilt), 0.0)
def bein(bd, i):
    """Welt (CAD): Kugelmitte S, Drehpunkt ph (auf der Achse, Turm lokal x = 0), Drehachse ex (Turm-Tangente), Strebe e (ph -> S), Bett-Tangente tb, Bettnormale nb."""
    n = "ABC"[i]; Rt, _ = F.tower_frame(n); ex = Rt[:, 0]
    S = RZ @ bd["S"][i]; ph = F.tw(n, (0, Y_HNG, float(bd["zh"][i]))); e = (S - ph) / np.linalg.norm(S - ph)
    Rb = RZ @ bd["R"]; tb0 = np.array([-math.sin(math.radians(M.TOW_ANG[i])), math.cos(math.radians(M.TOW_ANG[i])), 0.0])
    tb = Rb @ tb0; sg = 1.0 if (RZ @ tb0) @ ex > 0 else -1.0
    return dict(S=S, ph=ph, ex=ex, e=e, tb=sg * tb, nb=Rb[:, 2], Rb=Rb, pb=RZ @ bd["p"], ey=Rt[:, 1])
def ang(a, b): return math.degrees(math.acos(max(-1.0, min(1.0, float(a @ b) / (np.linalg.norm(a) * np.linalg.norm(b))))))

def winkel(tmax="30"):
    """Schwenkwinkel des Kugelgelenks je Lage: (a) quer (Gehaeuse || Drehachse), (b) laengs zur Strebe mit bester fester Achse im Bett (nur zum Vergleich)."""
    tq = []; dmax = 0.0; ortho = 0.0; z_rot = 0.0; E = []
    for az, tilt, bd in lagen(float(tmax)):
        z_rot = max(z_rot, abs(math.degrees(math.atan2(bd["R"][1, 0] - bd["R"][0, 1], bd["R"][0, 0] + bd["R"][1, 1]))))
        for i in range(3):
            b = bein(bd, i); tq.append(ang(b["ex"], b["tb"])); dmax = max(dmax, abs(np.linalg.norm(b["S"] - b["ph"]) - LS)); ortho = max(ortho, abs(b["e"] @ b["ex"]))
            E.append(b["Rb"].T @ (-b["e"]))                                       # Strebe (Kugel -> Drehpunkt) im Bett-System
    E = np.array(E)
    from scipy.optimize import minimize
    def req(a): a = a / np.linalg.norm(a); return float(np.degrees(np.arccos(np.clip(E @ a, -1, 1))).max())
    best = min((minimize(lambda q: req(np.array([q[0], q[1], -1.0])), x0, method="Nelder-Mead") for x0 in ([0.3, 0.0], [-0.3, 0.0], [0.0, 0.0])), key=lambda r: r.fun)
    o = dict(quer_max_grad=round(max(tq), 2), quer_lagen=len(tq), laengs_beste_achse_grad=round(best.fun, 2), strebe_laenge_fehler=dmax, strebe_senkrecht_achse=ortho,
             bett_drehung_um_z_max_grad=round(z_rot, 3))
    save(f"winkel_{tmax}", o); print(o); return o

# ---------------------------------------------------------------- Kraefte: Bett 9,3 kg (mit 3 kg Druckteil), Schwerpunkt-Varianten, +1 m/s2 in 6 Richtungen
def kraft(m="9.3", a="1.0"):
    """Gleichgewicht am Bett: je Bein Kraft an der Kugel F_i = f_i e_i + g_i ex_i (Strebe ist um ex drehbar -> keine Kraft senkrecht zu e und ex).
    Quer liegendes Gelenk: g_i = Last LAENGS der Gehaeuseachse (Halterand / Sitz), f_i = Last QUER (Halterand-Ring / Sitz radial)."""
    m = float(m); a = float(a); CG = [np.array([0, 0, z]) for z in (-10.0, 25.0, 60.0)] + [np.array([80 * math.cos(math.radians(p)), 80 * math.sin(math.radians(p)), 25.0]) for p in range(0, 360, 60)]
    AC = [np.zeros(3)] + [s * a * v for v in np.eye(3) for s in (-1, 1)]
    fmax = gmax = gmin = fmin = 0.0; worst = {}
    for az, tilt, bd in lagen(30.0, 5.0, 15):
        L = [bein(bd, i) for i in range(3)]
        Aq = np.zeros((6, 6))
        for i, b in enumerate(L):
            for k, v in enumerate((b["e"], b["ex"])): Aq[:3, 2 * i + k] = v; Aq[3:, 2 * i + k] = np.cross(b["S"], v)
        for c in CG:
            cw = L[0]["pb"] + L[0]["Rb"] @ c
            for ac in AC:
                W = m * (np.array([0, 0, -G]) - ac)                                   # Gewicht + d'Alembert (N)
                x = np.linalg.solve(Aq, -np.concatenate([W, np.cross(cw, W)]))
                for i in range(3):
                    f, g = x[2 * i], x[2 * i + 1]
                    if f > fmax: fmax = f; worst["f_max"] = (az, tilt, i, c.tolist(), ac.tolist())
                    fmin = min(fmin, f); gmax = max(gmax, abs(g))
    o = dict(masse_kg=m, beschl=a, strebe_druck_max_N=round(fmax, 1), strebe_zug_max_N=round(-fmin, 1), quer_laengs_gehaeuse_max_N=round(gmax, 1), worst=worst,
             lagerkraft_688_N=round(gmax * LS / 10.0 / 2.0 + fmax / 2.0, 1))
    save("kraft", o); print(o); return o

# ================================================================ Koerper (Studie)
import cadquery as cq
from . import bed12 as B, norm12 as N, gelenk3d12 as G3, gelenk13c as GC, head12 as H
from .norm12 import loc, cyl, box, fuse, cut
from .gelenk3d12 import fz
EZ = np.array([0, 0, 1.0])
G3.BVAR.setdefault("BK", dict(Rb=8.0, rn=2.5, rn2=2.5, e=11.5, gam=12.0, rsh=5.0, txt="Kaufkugel 16 mit M5, Hals = Schraube M5, Halterand 12 Grad"))     # wie gelenk13d
XS = 19.4                                        # Strebe / Auge / Gehaeusezapfen: Mitte 19,4 neben der Kugel (Gehaeuse x 1 ... 13,4, Zapfen 13,4 ... 25,4)
ZAP = (13.4, 25.4)
FACE = 11.5                                      # Anlageflaeche Kugelbock: 11,5 neben der Kugelmitte (wie Schulter BK)
SHIM_T = FACE - math.sqrt(8.0 ** 2 - 2.5 ** 2)   # Passscheiben-Paket DIN 988 5 x 10 zwischen Bock und Kugel (Kugel liegt an der Innenkante D 5 an)
KB = dict(x0=256.0, x1=284.0, y0=-FACE - 14.0, y1=-FACE, z0=None, z1=-9.0)      # Kugelbock im Arm-System (x radial, y wie Drehachse, z Bettnormale)
LAP = dict(x1=286.0, y0=-28.0, y1=-9.0)          # Lappen am Sternarm (gleiche Platte 10), traegt den Kugelbock
EYE = dict(r=15.0, w=18.0, rb=11.0)              # Strebenauge: D 30 x 18, Bohrung 22 H7 fuer 2 x 608-2Z (8 x 22 x 7), Bund D 20 x 4 dazwischen
PIN_R, PIN_A, PIN_D, PIN_UP = 216.0, (330.0, 30.0), 3.0, 1.5      # Anschlagstifte PEI-Blech: R 216 bei 330 / 30 Grad (hinten = Turm C), D 3, 1,5 ueber der Platte
_k = {}
def arm_frame(Rb, i):
    """Arm-System im Bett (x radial zum Turm i, y = Tangente = Richtung der Schlitten-Drehachse bei ebenem Bett, z Bettnormale) -> Welt (rechtshaendig, fuer alle 3 Beine gleich)."""
    phi = M.TOW_ANG[i]; return Rb @ np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ])
def stern13e():
    """Bettstern v12 (5083, 10) ohne Lochbild Gabelbock, je Arm ein Lappen auf der -y-Seite bis R 286 mit 2 x D 5,5 fuer den Kugelbock."""
    if "st" not in _k:
        zs = -B.ES - B.T_ST; z1 = -B.ES; f = cyl((0, 0, zs), (0, 0, z1), 75.0)
        for i, phi in enumerate(M.TOW_ANG):
            arm = box(0, B.R_ARM, -28, 28, zs, z1).fuse(box(B.R_ARM - 30, LAP["x1"], LAP["y0"], LAP["y1"], zs, z1)).clean()
            arm = cut(arm, box(B.R_SUP - 4.5, B.R_SUP + 4.5, -2.75, 2.75, zs - 1, z1 + 1), cyl((108, 0, zs - 1), (108, 0, z1 + 1), 17.0), cyl((196, 0, zs - 1), (196, 0, z1 + 1), 12.0))
            for x in (262.0, 278.0): arm = arm.cut(cyl((x, (KB["y0"] + KB["y1"]) / 2, zs - 1), (x, (KB["y0"] + KB["y1"]) / 2, z1 + 1), 2.75))
            Ra = np.column_stack([u3(phi), np.array([-math.sin(math.radians(phi)), math.cos(math.radians(phi)), 0.0]), EZ]); f = f.fuse(arm.moved(loc(Ra)))
        _k["st"] = f.clean().cut(cyl((0, 0, zs - 1), (0, 0, z1 + 1), 32.0))
    return _k["st"]
def kugelbock():
    """Kugelbock (Arm-System): Quader 28 x 14 x 23,8 aus Flachstange EN AW-6082 (Normhalbzeug 30 x 15 bzw. 25 x 14), Querbohrung D 5,5 fuer die Kugelschraube,
    2 x M5 von unten (Schrauben durch den Lappen).  Anlageflaeche y = -11,5."""
    if "kb" not in _k:
        z0 = -B.ES; f = box(KB["x0"], KB["x1"], KB["y0"], KB["y1"], z0, KB["z1"]).cut(cyl((270, KB["y0"] - 1, M.BED_ZS), (270, KB["y1"] + 1, M.BED_ZS), 2.75))
        for x in (262.0, 278.0): f = f.cut(cyl((x, (KB["y0"] + KB["y1"]) / 2, z0 - 1), (x, (KB["y0"] + KB["y1"]) / 2, z0 + 10), 2.1))
        _k["kb"] = f
    return _k["kb"]
def kugel_fest():
    """Kugel D 16 (M5, Sackloch) + Passscheiben D 10 x 5 (Paket SHIM_T) + Zylinderschraube ISO 4762 M5 x 25 mit Scheibe ISO 7089 - im Arm-System (Kugel bei 270 / 0 / ZS)."""
    if "kf" not in _k:
        c = np.array([270.0, 0.0, M.BED_ZS]); ey = np.array([0, 1.0, 0])
        _k["kf"] = dict(Kugel=H.ball(8.0).moved(loc(np.eye(3), c)),
                        Passscheiben=cyl(c - ey * FACE, c - ey * (FACE - SHIM_T), 5.0).cut(cyl(c - ey * (FACE + 1), c - ey * (FACE - SHIM_T - 1), 2.5)),
                        Schraube=cyl(c - ey * 1.5, c - ey * (FACE + 14.0 + 1.0), 2.5).fuse(cyl(c - ey * (FACE + 15.0), c - ey * (FACE + 20.0), 4.25)),
                        Scheibe=cyl(c - ey * (FACE + 14.0), c - ey * (FACE + 15.0), 5.0).cut(cyl(c - ey * (FACE + 13.5), c - ey * (FACE + 15.5), 2.65)))
    return _k["kf"]
def strebe13e():
    """Strebe v13e (7075 T6, Strebensystem: x = Drehachse, z vom Drehpunkt zur Kugel, Ursprung auf der Achse bei Turm lokal x = 0).
    Auge D 30 x 18 bei x = XS mit Bohrung 22 H7 (2 x 608-2Z, Bund D 20 x 4), Schaft 12 x 12 (x 13,4 ... 25,4), Kopf D 14 laengs x mit Bohrung 8 H7 x 12 fuer den Gehaeusezapfen
    (Loctite 638 + Gewindestift M4 ISO 4026), Kugelmitte bei z = 90."""
    if "sb" not in _k:
        r, w = EYE["r"], EYE["w"]
        f = fuse(cyl((XS - w / 2, 0, 0), (XS + w / 2, 0, 0), r), box(ZAP[0], ZAP[1], -6, 6, 8, LS), cyl((ZAP[0], 0, LS), (ZAP[1], 0, LS), 7.0))
        f = cut(f, cyl((XS - w / 2 - 1, 0, 0), (XS + w / 2 + 1, 0, 0), EYE["rb"]), cyl((ZAP[0] - 1, 0, LS), (ZAP[1] + 0.01, 0, LS), 4.0))
        f = f.fuse(cyl((XS - 2, 0, 0), (XS + 2, 0, 0), EYE["rb"]).cut(cyl((XS - 3, 0, 0), (XS + 3, 0, 0), 10.0)))     # Bund D 20 zwischen den Aussenringen
        _k["sb"] = f.cut(cyl((ZAP[0] + 6.0, 0, LS), (ZAP[0] + 6.0, 0, LS + 8.0), 1.65)).clean()
    return _k["sb"]
def lager608():
    if "l6" not in _k: _k["l6"] = [B.ring(8.0, 22.0, 7.0, (XS + s * 5.5, 0, 0), (1, 0, 0)) for s in (-1, 1)]
    return _k["l6"]
def gabel13e():
    """Gabel am Bettschlitten (Turm lokal, z 0 = Drehachse): 2 Wangen 6 bei x XS -+ (9,2 ... 15,2), Bruecke zum Schlittenarm, Stift ISO 8734 8 m6 x 30."""
    if "gb" not in _k:
        y0 = Y_HNG - EYE["r"] - 2.0 - 8.0; f = box(-12, XS + 15.2, y0, Y_HNG - EYE["r"] - 2.0, -12, 12)
        for s in (-1, 1):
            xa, xb = sorted((XS + s * 9.2, XS + s * 15.2)); f = f.fuse(box(xa, xb, y0, Y_HNG, -12, 12)).fuse(cyl((xa, Y_HNG, 0), (xb, Y_HNG, 0), 12.0))
        _k["gb"] = f.clean().cut(cyl((XS - 16, Y_HNG, 0), (XS + 16, Y_HNG, 0), 4.0))
    return _k["gb"]
def schlitten13e():
    """Bettschlitten v12 (30 Grad) mit versetzter Gabel: alte Gabel entfaellt, Arm wie v12, neue Gabel gabel13e (Studie - Mutternsitz fuer Steigung 10 folgt mit der CAD-Freigabe)."""
    if "sl" not in _k:
        s = B.schlitten().cut(box(-17, 17, Y_HNG - 17, Y_HNG + 10, -13, 13)); _k["sl"] = s.fuse(gabel13e()).clean()
    return _k["sl"]
def platte13e():
    """Bettplatte v12 + 2 Bohrungen D 3 H7 x 6,5 fuer die Anschlagstifte hinten."""
    if "pl" not in _k:
        p = B.platte()
        for a in PIN_A: q = PIN_R * u3(a); p = p.cut(cyl((q[0], q[1], B.Z_P0 - 6.5), (q[0], q[1], B.Z_P0 + 1), PIN_D / 2))
        _k["pl"] = p
    return _k["pl"]
def blech13e():
    """Federstahlblech D 440 x 0,8 PEI: Grifflasche VORN mittig (zur Tuer, Bett-System 180 Grad), 2 Kerben 3,2 breit hinten bis R 214,4 (Blech umdrehbar)."""
    if "bl" not in _k:
        R = np.column_stack([u3(180.0), np.cross(EZ, u3(180.0)), EZ]); f = cyl((0, 0, -B.T_SH), (0, 0, 0), B.R_PLATE).fuse(box(B.R_PLATE - 3, B.R_PLATE + 12, -15, 15, -B.T_SH, 0).moved(loc(R))).clean()
        for a in PIN_A:
            Ra = np.column_stack([u3(a), np.cross(EZ, u3(a)), EZ]); k = box(PIN_R, B.R_PLATE + 1, -1.6, 1.6, -B.T_SH - 1, 1).fuse(cyl((PIN_R, 0, -B.T_SH - 1), (PIN_R, 0, 1), 1.6))
            f = f.cut(k.moved(loc(Ra)))
        _k["bl"] = f
    return _k["bl"]
def stifte():
    return [cyl((PIN_R * u3(a))[:2].tolist() + [B.Z_P0 - 6.5], (PIN_R * u3(a))[:2].tolist() + [B.Z_P0 + PIN_UP], PIN_D / 2) for a in PIN_A]

def aufbau(bd, legs=(0, 1, 2), bett=True):
    """Alle Teile der Lage bd in Welt-Koordinaten: fest im Bett (Rb, pb), je Bein Strebe + Gehaeuse (Strebensystem) und Schlitten (Turm)."""
    Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]; P = []
    if bett:
        for nm, s in (("Stern", stern13e()), ("Platte", platte13e()), ("Blech", blech13e())): P.append(dict(name=nm, grp="bett", shape=s.moved(loc(Rb, pb))))
        for k, s in enumerate(stifte()): P.append(dict(name=f"Stift_{k}", grp="bett", shape=s.moved(loc(Rb, pb))))
    Bk = G3.B_parts("BK", 30.0)
    for i in legs:
        b = bein(bd, i); n = "ABC"[i]; Ra = arm_frame(Rb, i); Rt, _ = F.tower_frame(n)
        P.append(dict(name=f"Kugelbock_{n}", grp="bett", leg=i, shape=kugelbock().moved(loc(Ra, pb))))
        for nm, s in kugel_fest().items(): P.append(dict(name=f"{nm}_{n}", grp="kugel", leg=i, shape=s.moved(loc(Ra, pb))))
        ex = b["ex"]; e = b["e"]; Rs = np.column_stack([ex, np.cross(e, ex), e])
        P.append(dict(name=f"Strebe_{n}", grp="strebe", leg=i, shape=strebe13e().moved(loc(Rs, b["ph"]))))
        for k, s in enumerate(lager608()): P.append(dict(name=f"Lager608_{n}{k}", grp="lager", leg=i, shape=s.moved(loc(Rs, b["ph"]))))
        for nm, s, col in Bk["mov"]:
            if nm == "Armrohr": continue
            P.append(dict(name=f"{nm}_{n}", grp="gehaeuse", leg=i, shape=s.moved(loc(fz(ex), b["S"]))))
        zh = float(bd["zh"][i]); P.append(dict(name=f"Schlitten_{n}", grp="schlitten", leg=i, shape=schlitten13e().moved(loc(Rt, F.tw(n, (0, 0, zh))))))
        P.append(dict(name=f"Stift_Drehgelenk_{n}", grp="lager", leg=i, shape=cyl((XS - 15.2, Y_HNG, 0), (XS + 15.2, Y_HNG, 0), 4.0).moved(loc(Rt, F.tw(n, (0, 0, zh))))))
        c = F.tw(n, (0, F.Y_SPI, 0)); P.append(dict(name=f"Spindel_{n}", grp="spindel", leg=i, shape=B.spindel().moved(loc(Rt, (c[0], c[1], B.Z_PL)))))
    return P

def grenze_bett():
    """Anschlag des quer liegenden BK am Bett: Gehaeuse + Haltering gegen Schraube (Hals M5), Passscheiben D 10 und die Anlageflaeche des Kugelbocks."""
    Bk = G3.B_parts("BK", 30.0); O = np.zeros(3); ey = np.array([0, 1.0, 0])
    mov = None
    for nm, s, col in Bk["mov"]:
        if nm in ("Gehaeuse", "Haltering"): mov = s if mov is None else mov.fuse(s)
    zc = math.sqrt(64 - 6.25)
    fx = cyl((0, 0, -zc - 0.01), (0, 0, -1.0), 2.5).fuse(cyl((0, 0, -FACE), (0, 0, -FACE + SHIM_T), 5.0)).fuse(box(-40, 40, -40, 40, -FACE - 15, -FACE))
    lim = None
    for th in np.arange(25.0, 80.0, 0.25):
        t = math.radians(th)
        if G3._vol(mov.moved(loc(fz(np.array([math.sin(t), 0, math.cos(t)]), ey), O)), fx) > 0.005: lim = float(th); break
    o = dict(anschlag_grad=lim, passscheiben_mm=round(SHIM_T, 2)); save("grenze_bett", o); print(o); return o

def pruefung(n_az="12"):
    """Lagen: eben, 15/20/25/30 Grad in n_az Richtungen.  Je Bein: bewegte Teile (Strebe, Gehaeuse, Lager) gegen Bett-Teile (ohne eigene Kugel), gegen Schlitten (ohne Stift/Lager-Kontakt),
    gegen Spindel; Bett-Teile gegen Schlitten / Spindel; hoechster Punkt der Gelenkteile im Bett-System; Schwenkwinkel quer."""
    out = dict(lagen=[], min={}, hoechster_punkt_bett_z=-99.0)
    def upd(k, d, info):
        if d < out["min"].get(k, [9e9])[0]: out["min"][k] = [round(d, 2), info]
    L = [(0.0, 0.0)] + [(float(az), t) for t in (15.0, 20.0, 25.0, 30.0) for az in np.arange(0.0, 360.0, 360.0 / int(n_az))]
    for az, tilt in L:
        bd = BED.solve(az, tilt, 0.0); P = aufbau(bd); Rb = RZ @ bd["R"]; pb = RZ @ bd["p"]
        bb = {id(p): GC._bb(p["shape"]) for p in P}; thq = []
        for i in range(3):
            b = bein(bd, i); thq.append(ang(b["ex"], b["tb"]))
            mv = [p for p in P if p.get("leg") == i and p["grp"] in ("strebe", "gehaeuse", "lager")]
            for p in mv:
                if p["grp"] in ("strebe", "gehaeuse"):
                    V = np.array([v.toTuple() for v in p["shape"].Vertices()]);
                    if len(V): out["hoechster_punkt_bett_z"] = max(out["hoechster_punkt_bett_z"], float(((V - pb) @ Rb[:, 2]).max()))
                for q in P:
                    if q is p or q.get("leg", i) != i and q["grp"] not in ("bett",): continue
                    if q["grp"] in ("strebe", "gehaeuse", "lager") and q.get("leg") == i: continue
                    if q["grp"] == "kugel" and q["name"].startswith("Kugel_") and p["grp"] == "gehaeuse": continue
                    if q["grp"] == "schlitten" and p["grp"] == "lager": continue
                    if not GC._near(bb[id(p)], bb[id(q)], 6.0): continue
                    d = GC._dist(p["shape"], q["shape"]); upd(f"{p['grp']}->{q['grp']}", d, f"{p['name']} / {q['name']} az {az:.0f} t {tilt:.0f}")
            for p in [p for p in P if p.get("leg") == i and p["grp"] in ("schlitten", "spindel")]:
                for q in [q for q in P if q["grp"] in ("bett", "kugel")]:
                    if not GC._near(bb[id(p)], bb[id(q)], 6.0): continue
                    d = GC._dist(p["shape"], q["shape"]); upd(f"bett->{p['grp']}", d, f"{q['name']} / {p['name']} az {az:.0f} t {tilt:.0f}")
        out["lagen"].append([az, tilt, round(max(thq), 2)]); print(az, tilt, {k: v[0] for k, v in out["min"].items()}, round(out["hoechster_punkt_bett_z"], 2), flush=True)
    out["hoechster_punkt_bett_z"] = round(out["hoechster_punkt_bett_z"], 2); save("pruefung", out); return out

def schaft(n_lagen="40"):
    """Strebenschaft / Kopf (ohne Auge) gegen Schlitten und Spindel in den Lagen mit der staerksten Strebenneigung je Bein (Auge -> Gabel ist der gewollte Spalt 0,2)."""
    from .norm12 import box as bx
    L = []
    for az, tilt, bd in lagen(30.0, 5.0, 10):
        for i in range(3): L.append((float(bd["lean"][i]), az, tilt, i))
    L.sort(); sel = L[:int(n_lagen) // 2] + L[-int(n_lagen) // 2:]
    sh = strebe13e().intersect(bx(-50, 50, -50, 50, EYE["r"] + 0.5, 200)); best = (9e9, "")
    for lean, az, tilt, i in sel:
        bd = BED.solve(az, tilt, 0.0); b = bein(bd, i); n = "ABC"[i]; Rt, _ = F.tower_frame(n); Rs = np.column_stack([b["ex"], np.cross(b["e"], b["ex"]), b["e"]])
        s = sh.moved(loc(Rs, b["ph"])); zh = float(bd["zh"][i])
        for nm, q in (("Schlitten", schlitten13e().moved(loc(Rt, F.tw(n, (0, 0, zh))))), ("Spindel", B.spindel().moved(loc(Rt, (F.tw(n, (0, F.Y_SPI, 0))[0], F.tw(n, (0, F.Y_SPI, 0))[1], B.Z_PL))))):
            d = GC._dist(s, q)
            if d < best[0]: best = (d, f"{nm}, Strebe {lean:.1f} Grad, az {az:.0f} t {tilt:.0f} Bein {n}")
    o = dict(schaft_min_mm=round(best[0], 2), wo=best[1], lean_bereich=[round(L[0][0], 1), round(L[-1][0], 1)]); save("schaft", o); print(o); return o

if __name__ == "__main__":
    w = sys.argv[1:] or ["winkel", "kraft"]
    if "winkel" in w or "alles" in w: winkel()
    if "kraft" in w or "alles" in w: kraft()
    if "grenze" in w or "alles" in w: grenze_bett()
    if "pruefung" in w or "alles" in w: pruefung()
    if "schaft" in w or "alles" in w: schaft()
