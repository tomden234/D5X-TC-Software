"""D5X-TC v13o - detailliertes Modell (Auftrag 03.12. 21:22): Delta mit festem Bett, Kopf ohne Neigung.
 - Boden und Dach aus Profilen (Kreuz) statt Alu-Platten, gedruckte Knoten; Waende, Deckel, Boden aus Polycarbonat
 - je Turm EINE Schiene HGR20 mit Wagen HGH20HA auf der einen Nut des 40 x 80, Riemen AT3-10 vor der anderen Nut, Spanner unten, Motor NEMA 23 zweischnittig in einer Laterne
 - Kopf: Platte CFK 5 voll, Duese 30 statt 60 vor der Gelenkmitte, Gelenkkreis r 50; spielfreie Gelenke: Kugelbolzen + Pfanne + Zugfeder je Armpaar
 - Bett 10 ueber dem Boden mit 3 Stellschrauben; Dock direkt an einem Querprofil; Kabelkanaele
   python3 -m v12.delta13o kin | bau [--step] | pruef | wand | turm | feder | gewicht | export | dyn"""
import os, sys, math, json, time, inspect
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v5 import study5 as S
from . import frame12 as F, norm12 as N, head12 as H, bed12 as B, klein13k as Q, gelenk13c as GC, delta13m as M0, delta13n as M1
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
OUT = F.OUT; RZ = H.RZ; EZ = M0.EZ; JS = os.path.join(OUT, "delta13o.json")
RT, DX, P_ARM, C_OFF, TH = M0.RT, M0.DX, M0.P_ARM, M0.C_OFF, M0.TH
TANG = M0.TANG
CX = float(os.environ.get("D13O_CX", "30"))      # Gelenkmitte hinter der Duese (v13n: 60)
TC = float(os.environ.get("D13O_TC", "-20"))     # Mitte des Turmkreises gegen die Bettmitte (v5 x = Welt y): negativ = zur Front
def tframe(n): u = F.U3(TANG[n]); return np.column_stack([np.array([-u[1], u[0], 0.0]), -u, EZ]), RT * u + np.array([0.0, TC, 0.0])
def tw(n, p): R, t = tframe(n); return R @ np.asarray(p, float) + t
RE = 50.0                         # Gelenkkreis am Kopf (v13n: 60)
H_J = M0.H_J                      # Kugelmitte 20 ueber der Plattenoberseite (171)
T_GP = 5.0                        # Gelenkplatte CFK
CAL = 12.0
def _load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def _save(k, v): d = _load(); d[k] = v; json.dump(d, open(JS, "w"), indent=1, ensure_ascii=False)
# ---------------------------------------------------------------- Kinematik
def kopf(cx=None, re=None):
    cx = CX if cx is None else cx; re = RE if re is None else re; Bj = []
    for phi in Q.M.TOW_ANG:
        u = M0.u3(phi); t = np.array([-u[1], u[0], 0.0])
        for s in (-1, 1): Bj.append(np.array([cx, 0.0, 0.0]) + re * u + s * P_ARM * t)
    return np.array(Bj)[:, :2]
def hexa(L=None):
    Bj = kopf(); mk = lambda L_: M0.Hexa(tow=Q.M.TOW_ANG, center=(TC, 0.0), L=L_, r_car=RT - C_OFF, p_car=P_ARM, h=H_J, B=Bj)
    if L is None:
        h0 = mk(900.0); dm = max(float(np.linalg.norm(h0.P[:, :2] - (p[:2] + Bj), axis=1).max()) for p, _ in M0.lagen())
        L = math.ceil(dm / math.sin(math.radians(TH)) / 10.0) * 10.0
    return mk(L)
def kin():
    hx = hexa(); zc = []; th = []; kipp = [[], [], []]
    for p, k in M0.lagen(True):
        q = hx.ik(tuple(p)); zc.append(q["zc"]); th.append(np.max(q["theta"]))
        for j in range(6):
            v = q["top"][j] - q["Bw"][j]; v = v / np.linalg.norm(v); u = M0.u3(Q.M.TOW_ANG[j // 2]); t = np.array([-u[1], u[0], 0.0]); kipp[j // 2].append(math.degrees(math.asin(abs(float(v @ t)))))
    zc = np.array(zc); return dict(key=[CX, RE, RT, H_J, TC], L=hx.L, zc_min=round(float(zc.min()), 1), zc_max=round(float(zc.max()), 1), theta_max=round(float(max(th)), 1), kipp={"ABC"[i]: round(max(kipp[i]), 1) for i in range(3)})
KIN = _load().get("kin", {})
if KIN.get("key") != [CX, RE, RT, H_J, TC]: KIN = kin(); _save("kin", KIN)
L_ARM = KIN["L"]; ZC_LO = math.floor(KIN["zc_min"]); ZC_HI = math.ceil(KIN["zc_max"]) + CAL
HX = hexa(L_ARM); AX = {n: tframe(n)[0][:, 0] for n in "ABC"}           # Kugelachse je Turm: tangential, waagrecht
def lage(tcp5):
    q = HX.ik(tuple(tcp5)); Bw = (RZ @ q["Bw"].T).T; top = (RZ @ q["top"].T).T; arms = []
    for j in range(6):
        v = (top[j] - Bw[j]) / np.linalg.norm(top[j] - Bw[j]); a = AX["ABC"[j // 2]]; x = a - (a @ v) * v; x /= np.linalg.norm(x); arms.append((np.column_stack([x, np.cross(v, x), v]), Bw[j]))
    return dict(tK=RZ @ np.asarray(tcp5, float), Bw=Bw, top=top, zc=[float(q["zc"][2 * i]) for i in range(3)], arms=arms, theta=float(np.max(q["theta"])))
# ---------------------------------------------------------------- Hoehen
T_FLR = 5.0                        # Bodenplatte PC getoent
ZB_TOP = B.Z_P1 - B.T_HEAT - B.T_INS - 10.0 - 0.2     # Oberseite Boden: 10 unter der Daemmung des Betts
Z_PROF0 = ZB_TOP - T_FLR           # Oberseite der Bodenprofile
Z_BASE = Z_PROF0 - 80.0; Z_CAST = Z_BASE - 65.0
Z_DRIVE = ZC_HI + 64.0             # Wellenmitte Antrieb (Laterne ueber dem Wagen ausgespart)
Z_FR = math.ceil(Z_DRIVE + 28.6 + 8.85)       # Unterseite der Dachholme (liegend 40 hoch)
Z_TOPP = Z_FR + 40.0               # Oberseite Rahmen
Z_IDLER = ZC_LO - 73.0
RAIL_Z0 = ZC_LO - 51.0; RAIL_L = math.ceil((ZC_HI - ZC_LO + 102.0) / 10.0) * 10.0      # Wagen HGH20HA 92 lang, je 5 Reserve
RINGS = (570.0, Z_FR - 341.0); Z_HOLM = 805.0
Y_B = 28.0; R_PUL = 10.5; Y_MOT = 96.0
SR = dict(A=-1, B=1, C=1)          # Seite der Schiene am Turm (lokal x): A / B zur schraegen Wand, Riemen und Antrieb zur Front
_poly_off, _x2, SEG = M1._poly_off, M1._x2, M1.SEG
# ---- Grundriss (Profil-Mittellinien): vorn gerade in der Flucht der Filamentbox, Knick an Turm A / B, hinten buendig an Turm C
XS = 370.0; YFP = M1.YFP; G_FL = 8.0; YBP = RT + TC + 28.0 + G_FL - 20.0; YK = float(tw("B", (40.0, 12.0, 0.0))[1]) - 0.6
PL_GP = [(-22, 12), (-22, 30), (-14, 34), (-4, 36), (2, 58), (24, 70), (42, 70), (90, 30), (90, -30), (42, -70), (24, -70), (2, -58), (-4, -36), (-14, -34), (-22, -30), (-22, -12)]
def kopfpunkte():
    """Punkte des Kopfs (Welt x, y) in allen Pflichtlagen: Ecken der Gelenkplatte und Kreise r 17 um die Kugelmitten (Pfanne aussen)."""
    loc_ = [np.array(p, float) for p in PL_GP]
    for b in kopf():
        for k in range(12): loc_.append(b + 17.0 * np.array([math.cos(k * math.pi / 6), math.sin(k * math.pi / 6)]))
    loc_ = np.array(loc_); out = []
    for p, k in M0.lagen(True):
        if p[2] in (0.0, 250.0, 500.0, 518.0): q = p[:2][None, :] + loc_; out.append(np.column_stack([-q[:, 1], q[:, 0]]))
    for ia in range(360): q = 210.0 * np.array([math.cos(math.radians(ia)), math.sin(math.radians(ia))])[None, :] + loc_; out.append(np.column_stack([-q[:, 1], q[:, 0]]))
    return np.vstack(out)
def _grundriss():
    K = np.array([XS, YK]); P = kopfpunkte(); P = P[P[:, 0] > 0]
    for xb in np.arange(200.0, XS, 1.0):
        d = np.array([xb, YBP]) - K; d /= np.linalg.norm(d); n = np.array([d[1], -d[0]])
        if float(((K - P) @ n).min()) - 22.0 >= 10.0: return float(math.ceil(xb / 5.0) * 5.0)
if _load().get("grund", {}).get("key") != [XS, YK, YBP, CX, RE, TC]: _save("grund", dict(key=[XS, YK, YBP, CX, RE, TC], XB=_grundriss()))
XB = _load()["grund"]["XB"]
CL = [(XS, YFP), (XS, YK), (XB, YBP), (-XB, YBP), (-XS, YK), (-XS, YFP)]
def seg(i):
    a = np.array(CL[i]); b = np.array(CL[(i + 1) % 6]); d = (b - a) / np.linalg.norm(b - a); return a, b, d, np.array([d[1], -d[0]])
T_PC, T_TUER = 4.0, 6.0
Y_CROSS = float(tw("A", (0, -F.TOW_SH, 0))[1])          # Querholm unter / zwischen den Tuermen A und B
Y_REAR = 75.0                       # hinterer Querholm (40 x 40) unter dem Bett
Y_DH = H.Y_DOCK - H.BAR[1] + DX - 20.0                 # Dockholm (40 x 40) direkt vor der Dockleiste
_c = {}
# ---------------------------------------------------------------- Kaufteile
def hgr20(L):
    """Profilschiene HGR20 (20 x 17,5; Bohrbild 60, Senkung 9,5 x 8,5 fuer M5).  Lokal: Auflage y = 0, Laenge z 0 ... L."""
    if ("hgr", L) not in _c:
        r = box(-10, 10, 0, 17.5, 0, L); n = int((L - 40.0) // 60.0) + 1; e = (L - 60.0 * (n - 1)) / 2.0
        for i in range(n): r = r.cut(cyl((0, -1, e + 60.0 * i), (0, 18.5, e + 60.0 * i), 3.0)).cut(cyl((0, 9.0, e + 60.0 * i), (0, 18.5, e + 60.0 * i), 4.75))
        _c[("hgr", L)] = r
    return _c[("hgr", L)]
def hgh20ha():
    """Fuehrungswagen HGH20HA (44 breit, 30 hoch ueber der Auflage, Koerper 65,2, mit Kappen 92; 4 x M5 im Bild 32 x 50).  Lokal: Schienenauflage y = 0, Wagenmitte z = 0."""
    if "hgh" not in _c:
        b = fuse(box(-22, 22, 4.6, 30, -32.6, 32.6), box(-21, 21, 5.5, 29, -46, -32.6), box(-21, 21, 5.5, 29, 32.6, 46)).cut(box(-10.6, 10.6, 4.5, 18.6, -47, 47))
        for x in (-16, 16):
            for z in (-25, 25): b = b.cut(cyl((x, 24, z), (x, 31, z), 2.5))
        _c["hgh"] = b
    return _c["hgh"]
def kugelachse():
    """Kugelachse: Abstandsbolzen M6 innen / innen SW 10 x 56 + 2 Kugelbolzen DIN 71803 C 10 (M6), Kugelmitten 80.  Lokal: Achse x, Mitte im Ursprung."""
    if "ka" not in _c:
        f = cyl((-28, 0, 0), (28, 0, 0), 5.0)
        for sg in (-1, 1): f = fuse(f, cyl((sg * 28, 0, 0), (sg * 31, 0, 0), 5.5), cyl((sg * 31, 0, 0), (sg * 37, 0, 0), 3.0), cq.Workplane("XY").sphere(5.0).translate((sg * 40.0, 0, 0)).val())
        _c["ka"] = f
    return _c["ka"]
def arm(sg):
    """Arm: CFK-Rohr 10 x 8, 2 gedruckte Pfannen (iglidur), Pfanne aussen an der Kugel, offen zur Mitte des Paars - die Zugfedern ziehen das Armpaar zusammen.
    Lokal: Kopfkugel im Ursprung, Wagenkugel bei z = L, Paarachse x; sg = Seite der Pfanne."""
    if ("arm", sg) not in _c:
        L = L_ARM; e = fuse(cyl((0, 0, 0), (sg * 8.0, 0, 0), 8.0), box(min(sg * 2.0, sg * 8.0), max(sg * 2.0, sg * 8.0), -5, 5, 0, 16), cyl((0, 0, 14), (0, 0, 32), 6.0)).cut(cq.Workplane("XY").sphere(5.05).val())
        _c[("arm", sg)] = fuse(e, e.mirror("XY").moved(loc(t=(0, 0, L))), cyl((0, 0, 30), (0, 0, L - 30), 5.0))
    return _c[("arm", sg)]
Z_FED = 45.0                       # Zugfedern so weit von den Kugelmitten
def sattel(x0=-22.0, x1=22.0):
    """Sattel am Kopf (gedruckt): klemmt den Abstandsbolzen der Kugelachse auf die Gelenkplatte (2 x M4 von unten in Einschmelzgewinde).  Lokal: Achse x, Kugelmitte z = 0, Platte bei z = -20."""
    return box(x0, x1, -6, 6, -20, 7).cut(cyl((x0 - 1, 0, 0), (x1 + 1, 0, 0), 5.1))
def wagen(s):
    """Delta-Wagen (gedruckt PA-CF, Einschmelzgewinde): Platte auf dem Fuehrungswagen (4 x M5), Riemenklemme am inneren Trum, Ausleger mit Sattel fuer die Kugelachse bei (0, 110, 0).
    Turm lokal, Wagenmitte z = 0; s = Seite der Schiene."""
    if "wag" not in _c:
        f = fuse(box(-22, 44, 42, 50, -46, 46), box(-17, -4.5, 21, 42, -18, 18), box(-28, 28, 50, 118, 6, 20), box(-28, 28, 102, 118, -6, 6))
        for x in (-18, 18): f = fuse(f, cq.Workplane("YZ").polyline([(50, 20), (50, 46), (112, 20)]).close().extrude(3.0, both=True).translate((x, 0, 0)).val())
        _c["wag"] = f.cut(cyl((-30, C_OFF, 0), (30, C_OFF, 0), 5.1)).cut(box(-10.2, -8.8, 20, 34, -19, 19))
    return _c["wag"] if s > 0 else _c["wag"].mirror("YZ")
def laterne(s):
    """Antriebslaterne (gedruckt PA-CF): Grundplatte auf der Turmnut der Riemenseite mit Sitz fuer das Lager 688, 2 Wangen, Wand fuer das Flanschlager KFL08, Motorflansch NEMA 23 - Welle zweischnittig
    gelagert; Deckplatte liegt unter dem Dachholm an (2 x M6 in Nutensteine).  Ueber dem Wagen ausgespart.  Turm lokal, Wellenmitte z = 0, Welle bei x = -20 s."""
    zt = Z_FR - Z_DRIVE - 0.1
    f = fuse(box(-50, -4, 12, 20, -40, 30), box(-50, -44, 20, 96, -30, 30), box(4, 10, 44, 96, -10, 30), box(4, 10, 60, 96, -30, -10), box(-50, 10, 44, 50, -14, 30), box(-50, 10, 90, 96, -30, 30), box(-50, 10, 20, 96, 29, zt), box(-50, -4, 12, 20, 29, zt))
    f = f.cut(cyl((-20, 11, 0), (-20, 21, 0), 8.0)).cut(cyl((-20, 43, 0), (-20, 51, 0), 7.0)).cut(cyl((-20, 89, 0), (-20, 97, 0), 19.5))
    return f if s > 0 else f.mirror("YZ")
def spanner(s):
    """Riemenspanner unten: Gehaeuse (gedruckt) auf der Turmnut, Spannschlitten (gedruckt) mit der Umlenkrolle zwischen 2 Wangen, Spannschraube M5 von unten.  Turm lokal, Rollenmitte z = 0."""
    xb = -20.0 * s
    g = fuse(box(xb - 18, xb + 18, 12, 17, -62, 20), box(xb - 18, xb + 18, 12, 40, -62, -52), box(xb - 18, xb - 14.5, 17, 40, -52, -20), box(xb + 14.5, xb + 18, 17, 40, -52, -20)).cut(cyl((xb, 28, -63), (xb, 28, -51), 2.75))
    y = fuse(box(xb - 13, xb + 13, 17.5, 20.5, -24, 14), box(xb - 13, xb + 13, 36.5, 40, -24, 14), box(xb - 13, xb + 13, 17.5, 40, -32, -24)).cut(cyl((xb, 17, 0), (xb, 41, 0), 2.5))
    sc = fuse(cyl((xb, 28, -67), (xb, 28, -62), 4.25), cyl((xb, 28, -62), (xb, 28, -26), 2.5))
    return g, y, sc
# ---------------------------------------------------------------- Kopf
def gelenkplatte():
    """Gelenkplatte CFK 5, voll (Kopf-System v5, Oberseite 171 ueber der Duese): Vorderkante 22 vor der Duese, Aussparung 24 breit fuer den Fuehrungsbogen / Filamentweg, Fenster 30 x 26 fuer den CPAP-Schlauch."""
    if "gp" not in _c:
        P = PL_GP; z0, z1 = H.Z_PT - T_GP, H.Z_PT
        _c["gp"] = prism(P[::-1], z0, z1).cut(box(-23, -8, -12, 12, z0 - 1, z1 + 1)).cut(box(13, 43, -13, 13, z0 - 1, z1 + 1))
    return _c["gp"]
def kopftraeger():
    """Kopftraeger (ein Druckteil PA-CF): Anschraubplatte (4 x M3 von hinten in den INDX) mit Fenster, 2 Wangen als Dreieck-Fachwerk, 2 Flansche unter der Gelenkplatte (4 x M4).  Kopf-System v5."""
    if "kt" not in _c:
        zt = H.Z_PT - T_GP; pad = H.carrier_plates()[0][1].cut(box(H.X_PAD - 1, H.X_PAD + 6, -11, 11, 28, 53)); f = pad
        for sg in (-1, 1):
            y0, y1 = (28, 32) if sg > 0 else (-32, -28)
            w = box(H.X_PAD + 5, 60, y0, y1, 18.5, zt)
            w = w.cut(cq.Workplane("XZ").polyline([(H.X_PAD + 11, 30), (54, 30), (54, 92)]).close().extrude(80, both=True).val()).cut(cq.Workplane("XZ").polyline([(H.X_PAD + 11, 44), (H.X_PAD + 11, zt - 14), (50, zt - 14)]).close().extrude(80, both=True).val())
            w = w.cut(cq.Workplane("XZ").polyline([(54, 108), (54, zt - 14), (58, zt - 14)]).close().extrude(80, both=True).val())
            f = fuse(f, w, box(H.X_PAD, 60, sg * 28, sg * 42, zt - 5, zt))
        _c["kt"] = f.clean()
    return _c["kt"]
def kopfteile():
    if "kopf" not in _c:
        K = lambda sh, R=None, p=(0, 0, 0): sh.moved(loc(RZ if R is None else RZ @ R, RZ @ np.asarray(p, float))); L = [("Gelenkplatte", K(gelenkplatte()))]; Bj = kopf()
        for i, n in enumerate("ABC"):
            m = 0.5 * (Bj[2 * i] + Bj[2 * i + 1]); R, t = frame(RZ @ np.array([m[0], m[1], H_J]), EZ, AX[n]); L.append((f"Kugelachse_Kopf_{n}", kugelachse().moved(loc(R, t))))
            L.append((f"Sattel_Kopf_{n}", (sattel(-28.0, 4.0) if n == "A" else sattel(-4.0, 28.0) if n == "B" else sattel()).moved(loc(R, t))))       # A / B: Sattel zur hinteren Kugel versetzt (vorn frei fuer die Nachbarwerkzeuge)
        hd = H.indx_head12(); L += [("Kopftraeger", K(kopftraeger())), ("INDX_Smart_Head", K(hd, H.RS, (0, 0, 31.5))), ("CPAP_Kanaele", K(H._c["cpap"], H.RS, (0, 0, 31.5))), ("CPAP_Schlauch_Kopf", K(H.hose())),
                                    ("Schlauchhalter_Kopf", K(H.hose_clip())), ("Werkzeug_am_Kopf", K(H.indx("toolh"), H.RS, (0, 0, 31.5))), ("Fuehrungsbogen_Kopf", K(H.bow()))]
        _c["kopf"] = L
    return _c["kopf"]
def wagenteile(n):
    if ("w", n) not in _c:
        R, t = tframe(n); s = SR[n]
        _c[("w", n)] = [(f"Wagen_{n}", wagen(s).moved(loc(R, t))), (f"Fuehrungswagen_{n}", hgh20ha().moved(loc(R, tw(n, (20.0 * s, 12, 0))))), (f"Kugelachse_Wagen_{n}", kugelachse().moved(loc(R, tw(n, (0, C_OFF, 0)))))]
    return _c[("w", n)]
def federn(g):
    """Zugfedern je Armpaar (oben und unten): [(name, shape)] in der Lage g."""
    out = []
    for i, n in enumerate("ABC"):
        (R1, t1), (R2, t2) = g["arms"][2 * i], g["arms"][2 * i + 1]
        for nm, z in (("Kopf", Z_FED), ("Wagen", L_ARM - Z_FED)):
            p1 = t1 + R1[:, 2] * z; p2 = t2 + R2[:, 2] * z; d = (p2 - p1) / np.linalg.norm(p2 - p1); out.append((f"Feder_{nm}_{n}", cyl(p1 + d * 5.5, p2 - d * 5.5, 3.0)))
    return out
def beweglich(tcp5):
    A = F.Asm(); g = lage(tcp5)
    for nm, sh in kopfteile(): A.add(nm, "Kopf", sh, t=g["tK"], col="druck" if nm.startswith(("Sattel", "Schlauchh", "Fuehr", "Kopftr")) else "#3B3F45" if nm.startswith("Gelenkpl") else "steel" if nm.startswith("Kugel") else "indx" if "INDX" in nm else "tool" if "Werkzeug" in nm else "#F5F5F5", key=nm)
    for i, n in enumerate("ABC"):
        for nm, sh in wagenteile(n): A.add(nm, "Wagen", sh, t=(0, 0, g["zc"][i]), col="rail" if nm.startswith("Fuehr") else "steel" if nm.startswith("Kugel") else "druck", key=nm)
    for j in range(6): A.add(f"Arm_{'ABC'[j // 2]}{j % 2 + 1}", "Arme", arm(-1 if j % 2 == 0 else 1), g["arms"][j][0], g["arms"][j][1], col="cfk", key=("arm", j % 2), bez=f"Arm {L_ARM:.0f}")
    for nm, sh in federn(g): A.add(nm, "Arme", sh, col="steel", bez="Zugfeder")
    return A.parts, g
# ---------------------------------------------------------------- Rahmen
def _obox(p, g=0.0, z0=None, z1=None):
    """Huellquader eines Profils (in seiner Lage), um g aufgedickt, laengs auf z0 ... z1 (lokal) begrenzt."""
    hx = 40.0 if "40x80" in p["bez"] else 20.0; L = p["plen"]; z0 = 0.0 if z0 is None else max(0.0, z0); z1 = L if z1 is None else min(L, z1)
    return box(-hx - g, hx + g, -20 - g, 20 + g, z0, z1).moved(loc(p["mR"], p["mt"]))
def fest():
    if "fest" in _c: return _c["fest"]
    A = F.Asm(); zb, zt, zf = Z_BASE, Z_TOPP, Z_FR; PK = dict(src="Kaufteil"); DR = dict(mat="PA-CF gedruckt", src="Druckteil"); PR = {}
    def tag(**k): A.parts[-1].update(k)
    def prof(name, kind, p0, p1, up, grp="Rahmen", **k):
        L = F.prof(A, name, kind, p0, p1, up, grp=grp); A.parts[-1].update(plen=L, **k); PR[name] = A.parts[-1]
    # ---- Pfosten
    for k, (x, y) in dict(VR=(XS, YFP), VL=(-XS, YFP), HR=(XB, YBP), HL=(-XB, YBP)).items():
        prof(f"Pfosten_{k}", "40x40L", (x, y, zb), (x, y, zt), (1, 0, 0))
        A.at(f"Lenkrolle_{k}", "Rahmen", N.caster(), (x, y, zb), EZ, (0, 1, 0) if x > 0 else (0, -1, 0), col="motor", bez="Lenkrolle 50 mit Feststeller, Bauhoehe 65", **PK)
    # ---- umlaufende Streben: Grundrahmen, Ring 570 (ohne Front: dort der Dockholm), Ring oben, Kopfrahmen
    yt = float(tw("B", (40.0, -28.0, 0.0))[1]) + (XS - 20.0 - float(tw("B", (40.0, -28.0, 0.0))[0])) * math.tan(math.radians(60.0)) - 8.0
    for nn, kind, zc in (("Grundrahmen", "40x80L", zb + 40), ("Kopfrahmen", "40x80L", zt - 40), (f"Ring_{RINGS[0]:.0f}", "40x40L", RINGS[0]), (f"Ring_{RINGS[1]:.0f}", "40x40L", RINGS[1])):
        if not nn.startswith("Ring_570"): prof(f"{nn}_vorn", kind, (-XS + 20, YFP, zc), (XS - 20, YFP, zc), EZ)
        for sg in (-1, 1):
            sd = "LR"[sg > 0]; K = np.array([sg * XS, YK, 0.0]); Rr = np.array([sg * XB, YBP, 0.0]); d = (Rr - K) / np.linalg.norm(Rr - K); a_, b_, d_, n_ = seg(1 if sg > 0 else 3)
            prof(f"{nn}_Seite_gerade_{sd}", kind, (sg * XS, YFP + 20, zc), (sg * XS, yt, zc), EZ)
            prof(f"{nn}_Seite_schraeg_{sd}", kind, K + d * (30.0 if nn.startswith("Ring") else 14.0) + EZ * zc, Rr - d * 26.0 + EZ * zc, EZ, ebene=(a_ - n_ * 20.0, n_))
            prof(f"{nn}_hinten_{sd}", kind, (sg * (24.0 if nn == "Grundrahmen" else 44.0), YBP, zc), (sg * (XB - 20), YBP, zc), EZ)
    prof("Traegerholm_Spuleneinheit_805", "40x40L", (-XS + 20, YFP, Z_HOLM), (XS - 20, YFP, Z_HOLM), EZ)
    prof("Dockholm", "40x40L", (-XS + 24, Y_DH, RINGS[0]), (XS - 24, Y_DH, RINGS[0]), EZ)
    # ---- Bodenkreuz: Querholm 40 x 80 unter den Tuermen A / B bis zum Rand, Laengsholm 40 x 80 (geteilt am Querholm) bis unter Turm C, hinterer Querholm 40 x 40
    prof("Bodenholm_quer", "40x80L", (-XS - 18, Y_CROSS, zb + 40), (XS + 18, Y_CROSS, zb + 40), EZ)
    prof("Bodenholm_laengs_vorn", "40x80L", (0, YFP + 24, zb + 40), (0, Y_CROSS - 24, zb + 40), EZ); prof("Bodenholm_laengs_hinten", "40x80L", (0, Y_CROSS + 24, zb + 40), (0, YBP + 18, zb + 40), EZ)
    xe = XS - (Y_REAR + 20 - YK) * (XS - XB) / (YBP - YK) - 20.3 - 4.0
    for sg in (-1, 1): prof(f"Bodenholm_hinten_quer_{'LR'[sg > 0]}", "40x40L", (sg * 24.0, Y_REAR, Z_PROF0 - 20), (sg * xe, Y_REAR, Z_PROF0 - 20), EZ)
    # ---- Dachkreuz: liegende 40 x 80, oben buendig: Laengsholm durchgehend von der Front bis Turm C, Querholm zwischen den Tuermen A / B (geteilt am Laengsholm)
    prof("Dachholm_laengs", "40x80L", (0, YFP + 24, zf + 20), (0, RT + TC - 12 - 4, zf + 20), (1, 0, 0))
    for sg in (-1, 1): prof(f"Dachholm_quer_{'LR'[sg > 0]}", "40x80L", (sg * 44.0, Y_CROSS, zf + 20), (sg * 300.0, Y_CROSS, zf + 20), (0, 1, 0))
    # ---- Tuerme mit Schiene, Riemen, Antrieb, Spanner
    for n in "ABC":
        R, t = tframe(n); ex, ey = R[:, 0], R[:, 1]; s = SR[n]; xr, xb = 20.0 * s, -20.0 * s
        prof(f"Turm_{n}", "40x80L", tw(n, (0, -F.TOW_SH, Z_PROF0)), tw(n, (0, -F.TOW_SH, zt)), ex, grp="Tuerme")
        A.add(f"Schiene_{n}", "Tuerme", hgr20(RAIL_L), R, tw(n, (xr, 12, RAIL_Z0)), col="rail", bez=f"Profilschiene HGR20, L = {RAIL_L:.0f}", **PK)
        A.at(f"Scheibe_22Z_{n}", "Antrieb", M0.pulley8(), tw(n, (xb, Y_B, Z_DRIVE)), ey, ex, col="steel", bez="Zahnriemenscheibe AT3, 22 Zaehne, Riemen 10, Bohrung 8", **PK)
        A.at(f"Welle_{n}", "Antrieb", cyl((0, 0, 13.0), (0, 0, 64.0), 4.0), tw(n, (xb, 0, Z_DRIVE)), ey, ex, col="steel", bez="Welle 8 h6 x 51", **PK)
        A.at(f"Lager_688_{n}", "Antrieb", N.bearing(8.0, 16.0, 5.0), tw(n, (xb, 13.5, Z_DRIVE)), ey, ex, col="rail", bez="Rillenkugellager 688-2Z", **PK)
        A.at(f"Flanschlager_{n}", "Antrieb", M0.kfl08(), tw(n, (xb, 50.0, Z_DRIVE)), ey, EZ, col="rail", bez="Flanschlager KFL08", **PK)
        A.add(f"Laterne_{n}", "Antrieb", laterne(s), R, tw(n, (0, 0, Z_DRIVE)), col="druck", bez="Antriebslaterne", **DR)
        A.at(f"Kupplung_{n}", "Antrieb", cyl((0, 0, 64.0), (0, 0, 89.0), 12.5), tw(n, (xb, 0, Z_DRIVE)), ey, ex, col="cnc", bez="Wellenkupplung 8 / 8, D 25 x 25, spielfrei", **PK)
        A.at(f"Motor_{n}", "Antrieb", M0.nema23(), tw(n, (xb, Y_MOT, Z_DRIVE)), -ey, EZ, col="motor", bez="Schrittmotor NEMA 23 Closed Loop 2,0 Nm, 76 lang, mit Geber", **PK)
        A.at(f"Umlenkrolle_{n}", "Antrieb", N.idler_at3(), tw(n, (xb, Y_B, Z_IDLER)), ey, ex, col="steel", bez="Umlenkrolle AT3, 22 Zaehne, 2 x MR105", **PK)
        g_, y_, sc_ = spanner(s)
        A.add(f"Spanngehaeuse_{n}", "Antrieb", g_, R, tw(n, (0, 0, Z_IDLER)), col="druck", bez="Riemenspanner, Gehaeuse", **DR); A.add(f"Spannschlitten_{n}", "Antrieb", y_, R, tw(n, (0, 0, Z_IDLER)), col="cnc", bez="Riemenspanner, Schlitten", **DR)
        A.add(f"Spannschraube_{n}", "Antrieb", sc_, R, tw(n, (0, 0, Z_IDLER)), col="scr", bez="Zylinderschraube ISO 4762 M5 x 40 (Spannschraube)", **PK)
        A.add(f"Zahnriemen_{n}", "Antrieb", N.belt_loop(Z_DRIVE - Z_IDLER, R_PUL, 10.0, 0.8), R, tw(n, (xb, Y_B, Z_IDLER)), col="belt", bez="Zahnriemen AT3, 10 breit, Stahlcord", **PK)
    # ---- gedruckte Knoten: Huelsen um die Profilenden, aussen offen (nichts steht ueber die Profil-Aussenflaechen), an den Tuermen vorn frei
    aussen = prism(_poly_off(CL, 20.0), zb, zt); allp = list(PR.values())
    def knoten(name, c, r, namen, vorn_frei=None, zlim=None):
        c = np.asarray(c, float); sl = None
        for nm in namen:
            p = PR[nm]; zl = float((p["mR"].T @ (c - p["mt"]))[2]); o = _obox(p, 5.0, zl - r, zl + r); sl = o if sl is None else sl.fuse(o)
        sl = sl.intersect(aussen)
        if zlim: sl = sl.intersect(box(-900, 900, -900, 900, zlim[0], zlim[1]))
        for p in allp:
            if np.linalg.norm((p["mR"].T @ (c - p["mt"]))[:2]) < r + 120: sl = sl.cut(_obox(p, 0.15))
        if vorn_frei: Rv, tv = tframe(vorn_frei); sl = sl.cut(box(-200, 200, 11.5, 300, -3000, 3000).moved(loc(Rv, tv)))
        A.add(name, "Verbinder", sl.clean(), col="druck", bez="Knoten, zweiteilig verschraubt", **DR)
    for lv, zc, pre in (("unten", zb + 40, "Grundrahmen"), (f"{RINGS[0]:.0f}", RINGS[0], f"Ring_{RINGS[0]:.0f}"), (f"{RINGS[1]:.0f}", RINGS[1], f"Ring_{RINGS[1]:.0f}"), ("oben", zt - 40, "Kopfrahmen")):
        ring = pre.startswith("Ring"); r = 55.0 if ring else 75.0
        for k, (x, y) in dict(VR=(XS, YFP), VL=(-XS, YFP), HR=(XB, YBP), HL=(-XB, YBP)).items():
            sd = k[1]; nb = [f"Pfosten_{k}"] + ([f"{pre}_Seite_gerade_{sd}"] + ([f"{pre}_vorn"] if f"{pre}_vorn" in PR else ["Dockholm"]) if k[0] == "V" else [f"{pre}_Seite_schraeg_{sd}", f"{pre}_hinten_{sd}"])
            knoten(f"Knoten_Pfosten_{k}_{lv}", (x, y, zc), r, nb)
        for n in "AB":
            sd = "L" if n == "A" else "R"; c = tw(n, (0, -F.TOW_SH, 0)); c[2] = zc; nb = [f"Turm_{n}", f"{pre}_Seite_gerade_{sd}", f"{pre}_Seite_schraeg_{sd}"]
            if lv == "unten": nb.append("Bodenholm_quer")
            if lv == "oben": nb.append(f"Dachholm_quer_{sd}")
            knoten(f"Knoten_Turm_{n}_{lv}", c, 95.0 if not ring else 80.0, nb, vorn_frei=None if lv == "unten" else n)
        c = tw("C", (0, -F.TOW_SH, 0)); c[2] = zc; nb = ["Turm_C", f"{pre}_hinten_L", f"{pre}_hinten_R"] + (["Bodenholm_laengs_hinten"] if lv == "unten" else ["Dachholm_laengs"] if lv == "oben" else [])
        knoten(f"Knoten_Turm_C_{lv}", c, 90.0 if not ring else 75.0, nb, vorn_frei=None if lv == "unten" else "C")
    knoten("Knoten_Bodenkreuz_vorn", (0, Y_CROSS, zb + 40), 75.0, ["Bodenholm_quer", "Bodenholm_laengs_vorn", "Bodenholm_laengs_hinten"], zlim=(zb, Z_PROF0))
    knoten("Knoten_Bodenkreuz_hinten", (0, Y_REAR, zb + 40), 70.0, ["Bodenholm_laengs_hinten", "Bodenholm_hinten_quer_L", "Bodenholm_hinten_quer_R"], zlim=(zb, Z_PROF0))
    knoten("Knoten_Boden_vorn", (0, YFP, zb + 40), 70.0, ["Grundrahmen_vorn", "Bodenholm_laengs_vorn"], zlim=(zb, Z_PROF0))
    for sg in (-1, 1): knoten(f"Knoten_Boden_hinten_quer_{'LR'[sg > 0]}", (sg * (xe + 14), Y_REAR, zb + 40), 60.0, [f"Bodenholm_hinten_quer_{'LR'[sg > 0]}", f"Grundrahmen_Seite_schraeg_{'LR'[sg > 0]}"], zlim=(zb, Z_PROF0))
    knoten("Knoten_Dachkreuz", (0, Y_CROSS, zf + 20), 85.0, ["Dachholm_laengs", "Dachholm_quer_L", "Dachholm_quer_R"], zlim=(zf - 5, zt))
    knoten("Knoten_Dach_vorn", (0, YFP, zt - 40), 75.0, ["Kopfrahmen_vorn", "Dachholm_laengs"], zlim=(zb, zt))
    for sg in (-1, 1):
        for nm in ("Traegerholm_Spuleneinheit_805",): knoten(f"Knoten_Holm_805_{'LR'[sg > 0]}", (sg * XS, YFP, Z_HOLM), 50.0, [nm, f"Pfosten_V{'LR'[sg > 0]}"])
    # ---- Innenhaut als Pruefgrenze (Profil-Innenflaechen; hier koennen spaeter Innenscheiben sitzen)
    for nm, i in SEG:
        a, b, d, n = seg(i); R, t = frame(np.r_[a - n * 20.0, 0.0], EZ, np.r_[d, 0.0]); A.add(f"Innenhaut_{nm}", "Huelle", box(0, np.linalg.norm(b - a), 0.0, 2.0, ZB_TOP, zf), R, t, col="sheet", alpha=0.15, bez="Grenze Innenraum"); tag(ebene=(a - n * 20.0, n))
    # ---- Waende, Deckel, Boden: Polycarbonat (klar, Boden getoent)
    for nm, i in SEG[:5]:
        a, b, d, n = seg(i); R, t = frame(np.r_[a + n * 20.0, 0.0], EZ, np.r_[d, 0.0]); A.add(f"Wand_PC_{nm}", "Waende", box(1.0, np.linalg.norm(b - a) - 1.0, -T_PC, 0.0, zb, zt), R, t, col="#BFE3F2", alpha=0.25, bez=f"Wandscheibe Polycarbonat klar {T_PC:.0f}")
    A.add("Wand_PC_Front_oben", "Waende", box(-XS - 20, XS + 20, YFP - 20 - T_PC, YFP - 20, Z_HOLM - 20, zt), col="#BFE3F2", alpha=0.25, bez=f"Frontscheibe oben Polycarbonat klar {T_PC:.0f}")
    for sg in (-1, 1): A.add(f"Tuer_PC_{'LR'[sg > 0]}", "Waende", box(min(sg * 1.5, sg * (XS + 20)), max(sg * 1.5, sg * (XS + 20)), YFP - 20 - T_TUER, YFP - 20, zb, Z_HOLM - 22), col="#BFE3F2", alpha=0.25, bez=f"Tuer Polycarbonat klar {T_TUER:.0f}")
    A.add("Deckel_PC", "Waende", prism(_poly_off(CL, 24.0), zt, zt + T_PC), col="#BFE3F2", alpha=0.25, bez=f"Deckel Polycarbonat klar {T_PC:.0f}")
    bo = prism(_poly_off(CL, 19.0), Z_PROF0, ZB_TOP)
    for p in allp:
        if p["name"].startswith(("Turm_", "Pfosten_")): bo = bo.cut(_obox(p, 2.0))
    for p in A.parts:
        if p["name"].startswith("Knoten_") and p["name"].endswith("_unten"): b_ = p["shape"].BoundingBox(); bo = bo.cut(box(b_.xmin - 1, b_.xmax + 1, b_.ymin - 1, b_.ymax + 1, Z_PROF0 - 1, ZB_TOP + 1)) if b_.zmax > Z_PROF0 + 0.5 else bo
    SUP = [(0.0, -150.0), (-130.0, Y_REAR), (130.0, Y_REAR)]
    for (x, y) in SUP: bo = bo.cut(cyl((x, y, Z_PROF0 - 1), (x, y, ZB_TOP + 1), 8.0))
    A.add("Boden_PC_getoent", "Waende", bo, col="#2B2F36", alpha=0.85, bez=f"Bodenplatte Polycarbonat getoent {T_FLR:.0f}")
    # ---- festes Bett: 10 ueber dem Boden, 3 Stellschrauben von oben (unter dem PEI-Blech), Druckfedern
    hm = cyl((0, 0, B.Z_P1 - B.T_HEAT), (0, 0, B.Z_P1), B.R_HEAT); dm = cyl((0, 0, B.Z_P1 - B.T_HEAT - B.T_INS), (0, 0, B.Z_P1 - B.T_HEAT), B.R_HEAT + 10.0); bp = cyl((0, 0, B.Z_P1), (0, 0, B.Z_P0), B.R_PLATE)
    for (x, y) in SUP: hm = hm.cut(cyl((x, y, -30), (x, y, 0), 9.0)); dm = dm.cut(cyl((x, y, -30), (x, y, 0), 9.0)); bp = bp.cut(cyl((x, y, -30), (x, y, 0), 3.3))
    A.add("PEI_Blech", "Bett", cyl((0, 0, -B.T_SH), (0, 0, 0), B.R_PLATE), col="#C9A227", bez="PEI-Federstahlblech D 440"); A.add("Bettplatte", "Bett", bp, col="plate", bez="Bettplatte Alu-Guss 8, D 440")
    A.add("Heizmatte", "Bett", hm, col="#D0603A", bez="Silikonheizmatte D 400"); A.add("Daemmung_Bett", "Bett", dm, col="#EEE8D5", bez="Daemmung 6")
    for i, (x, y) in enumerate(SUP):
        A.add(f"Stellschraube_Bett_{i + 1}", "Bett", fuse(cyl((x, y, B.Z_P0 - 3.3), (x, y, B.Z_P0), 6.0), cyl((x, y, Z_PROF0 - 8.0), (x, y, B.Z_P0 - 3.3), 3.0)), col="scr", bez="Senkschraube ISO 10642 M6 x 35 (Stellschraube, in Nutenstein M6)", **PK)
        A.add(f"Druckfeder_Bett_{i + 1}", "Bett", cyl((x, y, Z_PROF0), (x, y, B.Z_P1), 7.0).cut(cyl((x, y, Z_PROF0 - 1), (x, y, B.Z_P1 + 1), 5.0)), col="steel", bez="Druckfeder 14 x 1,5 x 25", **PK)
    # ---- Dock direkt am Dockholm (keine Konsolen), Leiste 400 lang
    P7 = H.P7; sh = np.array([0.0, DX, 0.0]); dk = H.indx("dock"); td = H.indx("toold"); fl = H.dock_flange(); bw = H.bow()
    A.add("Dockleiste", "Docks", H.dock_bar().intersect(box(-200, 200, -900, 900, 0, 900)), t=sh, col="cncr", bez="Dockleiste Flach 50 x 10 x 400, direkt am Dockholm (4 x M5 in Nutensteine)")
    for k in range(P7.N_TOOLS):
        T = np.array([P7.xk(k), P7.Y_ROW, P7.Z_TIP]) + sh; t = T + np.array([0, 0, 29.5])
        A.add(f"Dock_T{k + 1}", "Docks", dk, H.RD, t, col="druck", key="dock", bez="INDX-Dock"); tag(dock=k)
        A.add(f"Dockflansch_T{k + 1}", "Docks", fl, H.RD, t, col="druck", key="dockfl", bez="Dockflansch"); tag(dock=k)
        A.add(f"Werkzeug_T{k + 1}", "Docks", td, H.RD, t, col="tool", key="toold", bez="INDX Passive Tool"); tag(slot=k)
        A.add(f"Fuehrungsbogen_T{k + 1}", "Docks", bw, RZ, T, col="druck", key="bow", bez="Fuehrungsbogen am Werkzeug"); tag(slot=k)
        X0 = S.parked_tube(7 - k)[1]; A.add(f"Filamentschlauch_T{k + 1}", "Docks", M0.rohr([RZ @ np.asarray(p, float) for p in X0[::2]], S.R_TUBE), t=sh, col="#F5F5F5", bez="PTFE-Schlauch 4 x 2"); tag(slot=k)
    # ---- Kabelkanaele (Verdrahtungskanal geschlitzt 25 x 40 mit Deckel)
    KK = dict(col="#8A9099", bez="Verdrahtungskanal 25 x 40, geschlitzt, mit Deckel", src="Kaufteil")
    A.add("Kabelkanal_Dach_laengs", "Kabel", box(46, 71, Y_CROSS + 96, RT + TC - 115, zf, zf + 40), **KK)
    for sg in (-1, 1): A.add(f"Kabelkanal_Dach_quer_{'LR'[sg > 0]}", "Kabel", box(min(sg * 100, sg * 240), max(sg * 100, sg * 240), Y_CROSS + 46, Y_CROSS + 71, zf, zf + 40), **KK)
    A.add("Kabelkanal_hinten_aussen", "Kabel", box(165, 205, YBP + 20 + T_PC, YBP + 45 + T_PC, 1112.0, zt - 30), **KK)
    A.add("Kabelkanal_Boden", "Kabel", box(20, 45, Y_REAR + 80, YBP - 105, zb, zb + 38), **KK)
    # ---- Anbauten als Huellkoerper
    HK = dict(col="#9FB7D1", alpha=0.3, src="Huellkoerper")
    A.add("Huelle_Filamentbox", "Anbauten", box(-396, 396, YFP - 272.5, YFP - 26.5, 814.0, 1098.0), bez="Filamentbox (8 Spulen)", **HK)
    A.add("Huelle_Filamentbox_Elektrik", "Anbauten", box(196, 396, YFP - 226.0, YFP - 26.5, 1098.0, 1160.0), bez="Elektrik-Kasten der Filamentbox, auf die Box versetzt (v12: seitlich)", **HK)
    A.add("Huelle_Schaltschrank", "Anbauten", box(-160, 160, YBP + 24.0 + T_PC, YBP + 187.0, 126.0, 1112.0), bez="Schaltschrank", **HK)
    A.add("Huelle_Abluft", "Anbauten", box(-152, 152, YBP + 24.0 + T_PC, YBP + 169.0, zt - 295.0, zt - 41.0), bez="Abluft / Filter", **HK)
    _c["fest"] = A.parts; return A.parts
def bau(step=False):
    t0 = time.time(); P = fest(); Pm, g = beweglich((0.0, 0.0, 150.0)); P = [p for p in P if p.get("slot") != 3] + Pm; print(len(P), "Teile", round(time.time() - t0, 1), "s", flush=True)
    lo, hi = M0.bbox(P); lo1, hi1 = M0.bbox(P, lambda p: p["grp"] not in ("Anbauten",)); o = np.array(_poly_off(CL, 20.0))
    m = dict(gesamt=[round(float(v)) for v in (hi - lo)], gesamt_x=[round(float(lo[0])), round(float(hi[0]))], gesamt_y=[round(float(lo[1])), round(float(hi[1]))], gesamt_z=[round(float(lo[2])), round(float(hi[2]))],
             ohne_anbauten=[round(float(v)) for v in (hi1 - lo1)], rahmen=[round(float(o[:, 0].max() - o[:, 0].min())), round(float(o[:, 1].max() - o[:, 1].min()))], teile=len(P),
             L_ARM=L_ARM, ZC_LO=ZC_LO, ZC_HI=ZC_HI, RAIL_L=RAIL_L, Z_DRIVE=Z_DRIVE, Z_TOPP=Z_TOPP, Z_CAST=Z_CAST, ZB_TOP=ZB_TOP, hoehe=round(Z_TOPP + T_PC - Z_CAST, 1))
    _save("masse", m); print(json.dumps(m), flush=True)
    if step: print("STEP", round(F.to_step(P, os.path.join(OUT, "D5X-TC_v13o_roh.step"), "D5X-TC_v13o") / 1e6, 1), "MB")
    return P
# ---------------------------------------------------------------- Pruefungen: Quelltext aus delta13n, auf die Namen dieses Modells umgestellt
GAP = 10.0; AIR = 8.0; _bb, _gap = M0._bb, M0._gap; FAM = M1.FAM
def _uebernehmen(namen, ers):
    for nm in namen:
        src = inspect.getsource(getattr(M1, nm))
        for a, b in ers: src = src.replace(a, b)
        exec(src, globals())
_ERS = [("AR = M0.arm()", "AR = (arm(-1), arm(1))"), (", AR, loc(R, t)", ", AR[j % 2], loc(R, t)"),
        ('if mb[0] in (f"Gabel_Kopf_{ma[0][4:]}", f"Gabel_Wagen_{ma[0][4:]}"): continue', 'if mb[0] in (f"Kugelachse_Kopf_{ma[0][4]}", f"Kugelachse_Wagen_{ma[0][4]}", f"Sattel_Kopf_{ma[0][4]}", f"Wagen_{ma[0][4]}"): continue'),
        ("Gelenkrahmen", "Gelenkplatte"), ("Gabel_Kopf", "Kugelachse_Kopf"), ("Gabel_Wagen", "Kugelachse_Wagen"), ('("Anbauten", "Platten")', '("Anbauten", "Platten", "Waende", "Kabel")'), ('p["name"] == "Kopfplatte"', "False"),
        ('for k in ("Arm", ', 'for k in ("Arm", "Feder", "Sattel_Kopf", '), ("M0.posen()", "posen()")]
def posen(): return M0.posen()
_uebernehmen(("_klasse", "_sklasse", "_vor_ebene", "pruef", "wand", "turm"), _ERS)
def feder():
    """Zugfedern (bewegt) gegen Kopfteile und alles Feste in den Docklagen und jeder dritten Drucklage; die geparkten Filamentschlaeuche als Linienzuege (Abstand Strecke - Strecke)."""
    ST = [p for p in fest() if (p["grp"] in ("Docks", "Antrieb", "Verbinder") or p["name"].startswith("Schiene_")) and not p["name"].startswith("Filamentschlauch")]; sb = np.array([_bb(p["shape"]) for p in ST]); out = {}; KT = kopfteile()
    sh = np.array([0.0, DX, 0.0]); TUB = {k: np.array([RZ @ np.asarray(p, float) + sh for p in S.parked_tube(7 - k)[1]]) for k in range(H.P7.N_TOOLS)}
    PO = [p for i, p in enumerate(posen()) if p[1] == "dock" or i % 3 == 0]; t0 = time.time()
    def upd(k, d, txt):
        if k not in out or d < out[k][0]: out[k] = (round(float(d), 2), txt)
    for ip, (tcp, art, dk) in enumerate(PO):
        g = lage(tcp); tool = 3 if dk is None else dk; ptxt = f"{art} {tuple(round(float(x)) for x in tcp)}"
        if ip % 20 == 0: print(ip, len(PO), round(time.time() - t0), "s", flush=True)
        for i, n in enumerate("ABC"):
            (R1, t1), (R2, t2) = g["arms"][2 * i], g["arms"][2 * i + 1]
            for nm, z in (("Kopf", Z_FED), ("Wagen", L_ARM - Z_FED)):
                p1 = t1 + R1[:, 2] * z; p2 = t2 + R2[:, 2] * z; b = np.r_[np.minimum(p1, p2) - 3.0, np.maximum(p1, p2) + 3.0]; shp = None
                for k, T in TUB.items():
                    if k != tool: upd("Feder -> Docks: Filamentschlauch", float(S.segs_dist(p1[None, :], p2[None, :], T[:-1], T[1:]).min()) - 3.0 - S.R_TUBE, f"Feder_{nm}_{n} / Schlauch T{k + 1} bei {ptxt}")
                for q in np.where(np.all(sb[:, :3] - GAP <= b[3:], axis=1) & np.all(b[:3] - GAP <= sb[:, 3:], axis=1))[0]:
                    if ST[q].get("slot") == tool: continue
                    shp = cyl(p1, p2, 3.0) if shp is None else shp; upd(f"Feder -> {_sklasse(ST[q])}", GC._dist(shp, ST[q]["shape"]), f"Feder_{nm}_{n} / {ST[q]['name']} bei {ptxt}")
                if nm == "Kopf":
                    for kn, ks in KT:
                        if kn.startswith(("Kugelachse", "Sattel", "INDX", "Werkzeug", "CPAP_Kanaele", "Kopftraeger")): continue
                        m = ks.moved(loc(t=g["tK"]))
                        if _gap(b, _bb(m)) > GAP: continue
                        shp = cyl(p1, p2, 3.0) if shp is None else shp; upd(f"Feder -> Kopf: {kn}", GC._dist(shp, m), f"Feder_{nm}_{n} bei {ptxt}")
    _save("feder", out); [print(f"  {v[0]:7.2f}  {k:40s} {v[1]}") for k, v in sorted(out.items(), key=lambda kv: kv[1][0])]; return out
# ---------------------------------------------------------------- Werkstoffe und Massen (jedes Teil hat Werkstoff und Dichte)
RHO = dict(alu=2.70, pc=1.20, cfk=1.55, druck=1.20, stahl=7.85)
M_ARM = 0.0130 * 1.55 + 2 * 0.004 + 0.002          # Arm: CFK-Rohr 10 x 8 x 460 (13,0 cm3), 2 Pfannen gedruckt, Klebstoff
M_KA = 0.028                                        # Kugelachse: Abstandsbolzen Alu SW 10 x 56 (10 g) + 2 Kugelbolzen C 10 Stahl (je 9 g)
M_FED = 0.005
M_RIEMEN = 0.035 * (2.0 * (Z_DRIVE - Z_IDLER) + 66.0) / 1000.0
WK = [(("Pfosten", "Grundrahmen", "Kopfrahmen", "Ring_", "Traegerholm", "Turm_", "Bodenholm", "Dachholm", "Dockholm"), "Aluminium EN AW-6060 T66 (Strebenprofil)", 2.70, None),
      (("Knoten_",), "PA-CF gedruckt (80 % gefuellt)", 0.96, None), (("Schiene_",), "Stahl gehaertet (Kaufteil HGR20, 2,21 kg/m)", None, 2.21 * RAIL_L / 1000.0), (("Fuehrungswagen",), "Stahl (Kaufteil HGH20HA, 0,39 kg)", None, 0.39),
      (("Lenkrolle",), "Stahl / PA (Kaufteil)", None, 0.58), (("Scheibe_22Z",), "Aluminium (Kaufteil)", None, 0.030), (("Welle_",), "Stahl (Welle 8 h6)", 7.85, None), (("Lager_688",), "Waelzlagerstahl (Kaufteil)", None, 0.004),
      (("Flanschlager",), "Zinkdruckguss / Stahl (Kaufteil KFL08)", None, 0.060), (("Laterne", "Spanngehaeuse", "Spannschlitten"), "PA-CF gedruckt (80 % gefuellt)", 0.96, None), (("Spannschraube", "Stellschraube"), "Stahl verzinkt", 7.85, None),
      (("Kupplung",), "Aluminium (Kaufteil)", None, 0.030), (("Motor_",), "Schrittmotor NEMA 23 Closed Loop (Kaufteil, 1,15 kg)", None, 1.15), (("Umlenkrolle",), "Aluminium (Kaufteil)", None, 0.020), (("Zahnriemen",), "PU mit Stahlcord (Kaufteil)", None, M_RIEMEN),
      (("Wand_PC", "Tuer_PC", "Deckel_PC"), "Polycarbonat klar", 1.20, None), (("Boden_PC",), "Polycarbonat getoent", 1.20, None), (("Kabelkanal",), "PVC hart (Verdrahtungskanal, hohl: wirksam 0,35)", 0.35, None),
      (("PEI_Blech",), "Federstahl mit PEI", 7.85, None), (("Bettplatte",), "Aluminium EN AW-5083 (Gussplatte 8)", 2.66, None), (("Heizmatte",), "Silikon (Heizmatte)", 1.60, None), (("Daemmung_Bett",), "Daemmstoff", 0.15, None), (("Druckfeder",), "Federstahl (Kaufteil)", None, 0.006),
      (("Dockleiste",), "Aluminium EN AW-6060 (Flach 50 x 10)", 2.70, None), (("Dock_T", "Dockflansch", "Fuehrungsbogen"), "PA-CF gedruckt", 1.20, None), (("Werkzeug",), "INDX Passive Tool (Kaufteil, Masse ANGENOMMEN 30 g)", None, 0.030),
      (("Filamentschlauch",), "PTFE (Schlauch 4 x 2)", 1.60, None), (("Gelenkplatte",), "CFK-Platte 5 (quasiisotrop)", 1.55, None), (("Kugelachse",), "Abstandsbolzen Alu + 2 Kugelbolzen DIN 71803 Stahl (Kaufteile)", None, M_KA),
      (("Sattel_Kopf", "Kopftraeger", "CPAP_Kanaele", "Schlauchhalter"), "PA-CF gedruckt", 1.20, None), (("INDX_Smart_Head",), "INDX Smart Toolhead (Kaufteil, Masse ANGENOMMEN 300 g)", None, 0.300), (("CPAP_Schlauch",), "Silikon", 1.15, None),
      (("Wagen_",), "PA-CF gedruckt (80 % gefuellt) + Riemenklemme", None, "wagen"), (("Arm_",), "CFK-Rohr 10 x 8 + 2 Pfannen gedruckt (iglidur)", None, "arm"), (("Feder_",), "Federstahl (Zugfeder, Kaufteil)", None, M_FED)]
kopfmasse_v12 = M1.kopfmasse_v12
def kopfmasse():
    """bewegte Masse am Kopf (kg); ANNAHMEN wie bisher: INDX 0,300, Werkzeug 0,030, Anteil Kopfversorgung 0,150."""
    v = lambda sh: sh.Volume() / 1e6
    return {"Gelenkplatte CFK 5": v(gelenkplatte()) * RHO["cfk"], "3 Kugelachsen (Abstandsbolzen + 2 Kugelbolzen)": 3 * M_KA, "3 Saettel gedruckt": (2 * v(sattel(-4.0, 28.0)) + v(sattel())) * RHO["druck"], "Schrauben, Einschmelzgewinde": 0.020,
            "Kopftraeger gedruckt": v(kopftraeger()) * RHO["druck"], "INDX Smart Head (ANNAHME)": 0.300, "Werkzeug (ANNAHME)": 0.030, "CPAP-Kanaele, Schlauch, Halter, Bogen": 0.067, "6 Arme, halbe Masse": 3 * M_ARM, "6 Zugfedern am Kopf": 6 * M_FED,
            "Kabel / Schlauch, Anteil (ANNAHME)": 0.150}
def wagenmasse():
    return {"Wagen gedruckt (80 % gefuellt)": wagen(1).Volume() / 1e6 * RHO["druck"] * 0.8, "Fuehrungswagen HGH20HA": 0.39, "Kugelachse": M_KA, "2 Arme, halbe Masse": M_ARM, "2 Zugfedern": 2 * M_FED, "Riemenklemme, Schrauben": 0.020, "Riemen, bewegter Anteil": 0.050}
def kopfschwerpunkt():
    """Schwerpunkt der bewegten Masse am Kopf im Kopf-System (Duese im Ursprung): aus den Koerpern; Armanteile und Federn in der Gelenkebene bei CX, Kabelanteil 30 ueber der Platte bei CX."""
    m = 0.0; c = np.zeros(3)
    for nm, sh in kopfteile():
        w = werkstoff(dict(name=nm, grp="Kopf", shape=sh))[2]; ce = sh.Center(); p = RZ.T @ np.array([ce.x, ce.y, ce.z]); m += w; c += w * p
    for w, p in ((3 * M_ARM + 6 * M_FED, (CX, 0, H_J + 15.0)), (0.150, (CX, 0, H_J + 30.0)), (0.020, (CX, 0, H.Z_PT))): m += w; c += w * np.array(p, float)
    return m, c / m
MOTORS, U_BUS, SF, G_, F_FRIC, R_P, J_ZUS, EA_BELT, DIRS = M1.MOTORS, M1.U_BUS, M1.SF, M1.G_, M1.F_FRIC, M1.R_P, M1.J_ZUS, M1.EA_BELT, M1.DIRS
_uebernehmen(("werkstoff", "to_step_mat", "teileliste"), [])
COM_KOPF = None
_uebernehmen(("_vor", "_geht", "_vmax", "_amax", "dyn"), [("np.array([40.0, 0.0, 140.0])", "kopfschwerpunkt()[1]")])
def modell(tcp5=(0.0, 0.0, 150.0), tool=3):
    return [p for p in fest() if p.get("slot") != tool] + beweglich(tcp5)[0]
def gewicht():
    P = fest() + [p for p in beweglich((0.0, 0.0, 150.0))[0] if not p["name"].startswith(("Werkzeug_am", "Fuehrungsbogen_Kopf"))]; mass = lambda p: werkstoff(p)[2]
    def su(f): return sum(mass(p) for p in P if f(p))
    pr = ("Pfosten", "Grundrahmen", "Kopfrahmen", "Ring_", "Traegerholm", "Turm_", "Bodenholm", "Dachholm", "Dockholm")
    L40 = sum(p["plen"] for p in P if "plen" in p and "40x40" in p["bez"]) / 1000.0; L80 = sum(p["plen"] for p in P if "plen" in p and "40x80" in p["bez"]) / 1000.0
    g = {"Profile 40 x 40 / 40 x 80 (Alu)": su(lambda p: p["name"].startswith(pr)), "gedruckte Knoten des Rahmens": su(lambda p: p["grp"] == "Verbinder"), "4 Lenkrollen": su(lambda p: p["name"].startswith("Lenkrolle")),
         "3 Schienen HGR20": su(lambda p: p["name"].startswith("Schiene_")), "3 Antriebe (Motor NEMA 23, Laterne, Welle, Lager, Kupplung, Riemen, Spanner)": su(lambda p: p["grp"] == "Antrieb"),
         "Kopf, 6 Arme, 12 Federn, 3 Wagen": su(lambda p: p["grp"] in ("Kopf", "Arme", "Wagen")), "Dock: Leiste, 8 Docks, 8 Werkzeuge, Schlaeuche": su(lambda p: p["grp"] == "Docks"), "Bett fest (PEI, Platte 8, Heizmatte, Daemmung, Stellschrauben)": su(lambda p: p["grp"] == "Bett"),
         "Kabelkanaele": su(lambda p: p["grp"] == "Kabel")}
    pc = {p["name"]: round(mass(p), 2) for p in P if p["grp"] == "Waende"}
    nm = {"Schrauben, Nutensteine, Einschmelzgewinde (geschaetzt)": 6.0, "Tuerbaender, Griffe, Magnetschnaepper, Dichtprofil (geschaetzt)": 1.8, "Display, 3 Kameras, Licht (v12)": 2.5}
    an = {"Schaltschrank, Abluft, Heizung, Netzteile (v12: 38,6) + 3 Closed-Loop-Treiber": 39.6, "Filamentbox leer (v12: 31,9 mit 10,0 Spulen)": 21.9, "Kabel, Fuehler, Bedienung (v12)": 3.3}
    dr = sum(g.values()) + sum(pc.values()) + sum(nm.values()); m_k, c_k = kopfschwerpunkt()
    out = dict(mechanik={k: round(v, 2) for k, v in g.items()}, waende_pc=pc, waende_summe=round(sum(pc.values()), 1), nicht_modelliert=nm, anbauten=an, profil_m=dict(p40=round(L40, 2), p80=round(L80, 2)),
               drucker_ohne_anbauten=round(dr, 1), gesamt_leer=round(dr + sum(an.values()), 1), mit_8_spulen=round(dr + sum(an.values()) + 10.0, 1), kopf={k: round(v * 1000) for k, v in kopfmasse().items()}, kopf_v12={k: round(v * 1000) for k, v in kopfmasse_v12().items()},
               wagen={k: round(v * 1000) for k, v in wagenmasse().items()}, arm_g=round(M_ARM * 1000, 1), kopf_schwerpunkt=[round(float(x), 1) for x in c_k], kopf_koerper_kg=round(m_k, 3),
               stand_v13n=dict(drucker_alu=150.5, drucker_pc=144.6, gesamt_alu=215.3, gesamt_pc=209.4, profile=42.4), stand_v12=dict(gesamt_leer=278.3, drucker=214.5, profile=52.6))
    _save("gewicht", out); print(json.dumps(out, indent=1, ensure_ascii=False)); return out
def export():
    """STEP mit Werkstoff je Teil (ohne Huellkoerper), Huellkoerper getrennt, Teileliste CSV."""
    P = modell(); real = [p for p in P if p["grp"] not in ("Huelle", "Anbauten")]; hk = [dict(p) for p in P if p["grp"] in ("Huelle", "Anbauten")]
    for p in hk: p["name"] = "HUELLE_kein_Bauteil_" + p["name"]
    a = to_step_mat(real, os.path.join(OUT, "D5X-TC_v13o_Modell_mit_Werkstoffen.step"), "D5X-TC_v13o"); F.to_step(hk, os.path.join(OUT, "D5X-TC_v13o_Huellkoerper_nicht_wiegen.step"), "D5X-TC_v13o_Huellkoerper")
    rows = teileliste(real, os.path.join(OUT, "D5X-TC_v13o_Teileliste_Werkstoffe.csv")); by = {}
    for r in rows: by[r[2]] = by.get(r[2], 0.0) + r[5]
    e = dict(teile=len(real), mit_werkstoff=a[1], werkstoffe=a[2], masse_modell_kg=round(sum(r[5] for r in rows), 1), je_werkstoff={k: round(v, 2) for k, v in sorted(by.items(), key=lambda kv: -kv[1])}); _save("export", e)
    print("STEP", round(a[0] / 1e6, 1), "MB,", a[1], "Koerper mit Werkstoff,", a[2], "Werkstoffe; Masse im Modell", e["masse_modell_kg"], "kg"); [print(f"  {v:7.2f}  {k}") for k, v in e["je_werkstoff"].items()]
if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "kin"
    if cmd == "kin": print(KIN, "ZC", ZC_LO, ZC_HI, "Schiene", RAIL_L, "Z_DRIVE", Z_DRIVE, "Z_FR", Z_FR, "Z_TOPP", Z_TOPP, "ZB_TOP", ZB_TOP, "Z_CAST", Z_CAST, "Y_CROSS", round(Y_CROSS, 1), "Y_DH", round(Y_DH, 1), "XB", XB, "YK", round(YK, 1), "YBP", YBP, "Winkel", round(math.degrees(math.atan2(XS - XB, YBP - YK)), 1))
    elif cmd == "bau": bau("--step" in sys.argv)
    elif cmd in ("pruef", "wand", "turm", "feder", "gewicht", "export", "dyn"): globals()[cmd]()
