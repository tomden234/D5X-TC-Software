"""D5X-TC Studie v13n - Delta mit festem Bett, Kopf ohne Neigung, auf Tempo ausgelegt (Auftrag 03.12. 18:40):
 - Riemen VOR den Schienen: 1 Riemen je Turm mittig zwischen den beiden Schienen, hinter der Wagenplatte; Motor NEMA 23 radial im Kopfraum
 - Gehaeuse: Seitenwaende buendig an die Tuerme A / B (Tuerme = Knickpfosten), vorn gerade in der Flucht der Filamentbox, hinten buendig an Turm C
 - Kopf: Gelenkrahmen statt Vollplatte, Traeger als ein Druckteil
 - Gewichte (Waende Alu / Plexiglas), Dynamik (800 ... 1000 mm/s)
Kinematik (R 390, Arme 520, Gelenkkreis r 60, Mitte 60 hinter der Duese, Docks 30 nach innen) unveraendert aus delta13m.
   python3 -m v12.delta13n grund | bau [--step] | pruef | fest | gewicht | dyn"""
import os, sys, math, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v5 import study5 as S
from . import frame12 as F, norm12 as N, head12 as H, bed12 as B, klein13k as Q, gelenk13c as GC, delta13m as M0
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
OUT = F.OUT; RZ = H.RZ; EZ = M0.EZ; JS = os.path.join(OUT, "delta13n.json")
RT, DX, CX, H_J, L_ARM, P_ARM, C_OFF = M0.RT, M0.DX, M0.CX, M0.H_J, M0.L_ARM, M0.P_ARM, M0.C_OFF
ZC_LO, ZC_HI, AX, tw, tframe, HX, lage = M0.ZC_LO, M0.ZC_HI, M0.AX, M0.tw, M0.tframe, M0.HX, M0.lage
ZB_TOP, Z_FLOOR, Z_BASE, Z_CAST, Z_DRIVE, Z_TOPP, RINGS, Z_HOLM = M0.ZB_TOP, M0.Z_FLOOR, M0.Z_BASE, M0.Z_CAST, M0.Z_DRIVE, M0.Z_TOPP, M0.RINGS, M0.Z_HOLM
T_BP, T_TP = 10.0, 6.0
# ---- Turm: 2 Schienen bei x +-30 (vorher +-25: Platz fuer den Riemen dazwischen), Riemen AT3-10 mittig, Achsen radial
RAIL_X, RAIL_L, RAIL_Z0 = 30.0, 920.0, ZC_LO - 45.0
Y_B = 28.0                        # Riemenmitte (Turm lokal y): zwischen Schienentraeger (y 20) und Wagenplatte (y 36)
R_PUL = 10.5                      # Teilkreisradius AT3, 22 Zaehne (66 mm je Umdrehung)
Z_IDLER = ZC_LO - 73.0            # Umlenkrolle unter dem Ende des Schienentraegers
Y_MOT = 96.0                      # Motorflansch (Turm lokal y), Motor zeigt zur Maschinenmitte
# ---- Grundriss (Profil-Mittellinien)
XS = 370.0                        # gerade Seitenwand vorn: Profil-Aussenflaeche 390 = Flucht der Filamentbox (Gehaeuse +-390)
YFP = M0.YFP                      # Front wie v13m (Dockreihe 30 nach innen)
G_FL = 8.0                        # so weit liegt die Turm-Aussenkante innerhalb der Profil-Aussenflaeche (vorn: 390 - 381,9)
YBP = RT + 28.0 + G_FL - 20.0     # Rueckwand buendig an Turm C
YK = float(tw("B", (40.0, 12.0, 0.0))[1]) - 0.6      # Knick an der vorderen Aussenkante von Turm B
AIR = 8.0
def _x2(a, b): return float(a[0] * b[1] - a[1] * b[0])
def _poly_off(P, d):
    """konvexes Polygon (gegen den Uhrzeigersinn) um d nach aussen versetzen (Gehrungsecken)."""
    P = [np.asarray(p, float) for p in P]; n = len(P); L = []
    for i in range(n):
        a, b = P[i], P[(i + 1) % n]; t = (b - a) / np.linalg.norm(b - a); nn = np.array([t[1], -t[0]]); L.append((a + nn * d, t))
    out = []
    for i in range(n):
        (a1, t1), (a2, t2) = L[i - 1], L[i]; s = np.linalg.solve(np.column_stack([t1, -t2]), a2 - a1); out.append(a1 + t1 * s[0])
    return out
def kopfpunkte():
    """Punkte der bewegten Teile am Kopf (Welt, z egal) ueber alle Pflichtlagen: Ecken der Gabelfuesse + Gelenkmitten (mit Radius 10 des Gelenkkopfs)."""
    Bj = M0.kopf(); loc_ = []
    for j in range(6):
        a = RZ.T @ AX["ABC"[j // 2]]; w = np.array([-a[1], a[0]])
        for su in (-16.5, 16.5):
            for sv in (-10.0, 10.0): loc_.append(Bj[j] + su * a[:2] + sv * w)
        for k in range(12): loc_.append(Bj[j] + 10.0 * np.array([math.cos(k * math.pi / 6), math.sin(k * math.pi / 6)]))
    loc_ = np.array(loc_); out = []
    for p, k in M0.lagen(True):
        if p[2] in (0.0, 250.0, 500.0, 518.0): q = p[:2][None, :] + loc_; out.append(np.column_stack([-q[:, 1], q[:, 0]]))
    for ia in range(360): q = 210.0 * np.array([math.cos(math.radians(ia)), math.sin(math.radians(ia))])[None, :] + loc_; out.append(np.column_stack([-q[:, 1], q[:, 0]]))       # Bettrand in 1-Grad-Schritten
    return np.vstack(out)
def _grundriss():
    """hinterer Pfosten XB: schraege Wand vom Knick (XS, YK) so steil wie moeglich, Innenhaut (Profil-Innenflaeche + 2) mindestens AIR vor dem Kopf in allen Lagen."""
    K = np.array([XS, YK]); P = kopfpunkte(); P = P[P[:, 0] > 0]; best = None
    for xb in np.arange(220.0, XS, 1.0):
        d = np.array([xb, YBP]) - K; d /= np.linalg.norm(d); n = np.array([d[1], -d[0]])       # n nach aussen (+x)
        if float(((K - P) @ n).min()) - 22.0 >= AIR: best = xb; break
    return float(math.ceil(best / 5.0) * 5.0)
_d = json.load(open(JS)) if os.path.exists(JS) else {}
if _d.get("grund", {}).get("key") != [XS, YK, YBP, CX, 2]: _d["grund"] = dict(key=[XS, YK, YBP, CX, 2], XB=_grundriss()); json.dump(_d, open(JS, "w"), indent=1)
XB = _d["grund"]["XB"]
CL = [(XS, YFP), (XS, YK), (XB, YBP), (-XB, YBP), (-XS, YK), (-XS, YFP)]            # Mittellinien, gegen den Uhrzeigersinn ab vorn rechts
SEG = [("Seite_gerade_R", 0), ("Seite_schraeg_R", 1), ("Rueckwand", 2), ("Seite_schraeg_L", 3), ("Seite_gerade_L", 4), ("Front", 5)]
OUTLINE = _poly_off(CL, 20.0)
def seg(i):
    a = np.array(CL[i]); b = np.array(CL[(i + 1) % 6]); d = (b - a) / np.linalg.norm(b - a); return a, b, d, np.array([d[1], -d[0]])
_c = {}
# ---------------------------------------------------------------- Einzelteile
def wagen():
    """Delta-Wagen (gedruckt PA-CF), Turm lokal, Wagenmitte z = 0: Platte 96 x 70 x 8 auf 2 x MGN15H (x +-30), Riemenklemme hinter der Platte am Trum x +10,5,
    Ausleger zu den 2 Gabeln bei (+-40, 110, 0) - Gabeln haengen unter dem Ausleger."""
    if "wag" not in _c:
        f = fuse(box(-48, 48, 36, 44, -32, 38), box(-30, 30, 44, 100, 20, 34), box(-60, 60, 96, 124, 20, 34), cq.Workplane("YZ").polyline([(44, 20), (44, -30), (88, 20)]).close().extrude(4.0, both=True).val(),
                 box(5.0, 13.5, 23, 36, -16, 16))
        _c["wag"] = f
    return _c["wag"]
def lagerbock():
    """Lagerbock am Turmkopf (gedruckt): Platte auf der Turmflaeche mit Sitz fuer das Lager 688 (8 x 16 x 5), 2 Stege neben dem Riemen, Wange fuer das Flanschlager KFL08.
    Turm lokal, Wellenmitte z = 0; alles innerhalb x +-38 (nichts neben dem Turm)."""
    f = fuse(box(-38, 38, 12, 20, -40, 30), box(-30, 30, 44, 50, -30, 30))
    for s in (-1, 1): f = fuse(f, box(s * 22, s * 30, 20, 44, -30, 30))
    return cut(f, cyl((0, 11, 0), (0, 21, 0), 8.0), cyl((0, 43, 0), (0, 51, 0), 6.0))
def motorwinkel():
    """Motorwinkel NEMA 23 (Kaufteil, Stahl 3), haengt an der Kopfplatte.  Turm lokal, Wellenmitte z = 0, Motorflansch bei y = Y_MOT, Motor nach +y."""
    zt = Z_TOPP - Z_DRIVE
    return fuse(box(-30, 30, Y_MOT - 3, Y_MOT, -30, zt), box(-30, 30, Y_MOT, Y_MOT + 50, zt - 3, zt)).cut(cyl((0, Y_MOT - 4, 0), (0, Y_MOT + 1, 0), 19.5))
def spanner():
    """Riemenspanner (gedruckt) auf der Turmflaeche unter dem Schienentraeger: 2 Wangen um die Umlenkrolle (Achse radial, zweischnittig), Spannschraube von unten.  Turm lokal, Rollenmitte z = 0."""
    f = fuse(box(-18, 18, 12, 20.5, -45, 15), box(-18, 18, 36, 40, -45, 15), box(-18, 18, 12, 40, -45, -37))
    return f.cut(cyl((0, 11, 0), (0, 41, 0), 2.5))
T_KR = 4.0
def kopfrahmen():
    """Gelenkrahmen (CFK 4 oder Alu 3, eben, nur senkrechte Bohrungen; Kopf-System v5): Rand 10 breit um die 6 Gabelfuesse, 6 Auflagen fuer die Gabeln, 2 Laengstraeger y 17 ... 48
    fuer den Kopftraeger und den Schlauchhalter; dazwischen offen (INDX, CPAP-Schlauch), Schlitz nach vorn fuer den Fuehrungsbogen.  Oberseite wie v12 (171 ueber der Duese)."""
    if "kr" not in _c:
        Bj = M0.kopf(); pts = []; pads = None; z0, z1 = H.Z_PT - T_KR, H.Z_PT
        for j in range(6):
            a = RZ.T @ AX["ABC"[j // 2]]; w = np.array([-a[1], a[0]]); q = [Bj[j] + su * a[:2] + sv * w for su, sv in ((-16.5, -10.0), (16.5, -10.0), (16.5, 10.0), (-16.5, 10.0))]; pts += q
            pd = prism(q if _x2(q[1] - q[0], q[2] - q[1]) > 0 else q[::-1], z0, z1); pads = pd if pads is None else pads.fuse(pd)
        hull = [np.asarray(p) for p in F.hull2(pts)]
        if sum(_x2(hull[i] - hull[i - 1], hull[(i + 1) % len(hull)] - hull[i]) for i in range(len(hull))) < 0: hull = hull[::-1]
        full = prism(hull, z0, z1); inner = prism(_poly_off(hull, -10.0), z0 - 1, z1 + 1); f = full.cut(inner).fuse(pads)
        for sg in (-1, 1): f = f.fuse(full.intersect(box(-200, 200, sg * 17, sg * 48, z0, z1)))
        _c["kr"] = f.clean().cut(box(-150, -12, -8, 8, z0 - 1, z1 + 1)); _c["kr_voll"] = full
    return _c["kr"]
def kopftraeger():
    """Kopftraeger als EIN Druckteil (PA-CF, Einschmelzgewinde) statt 5 verklebter CFK-Platten: Anschraubplatte 5 (4 x M3 von hinten in den INDX, wie v12), 2 Wangen 4 mit Fenster,
    Rueckwand 4 mit Fenster, 2 Flansche 6 bis unter den Gelenkrahmen (4 x M4).  Kopf-System v5."""
    if "kt" not in _c:
        zt = H.Z_PT - T_KR; pad = H.carrier_plates()[0][1]; f = pad
        for sg in (-1, 1):
            y0, y1 = (28, 32) if sg > 0 else (-32, -28)
            f = fuse(f, box(H.X_PAD + 5, 68, y0, y1, 18.5, zt).cut(box(40, 60, y0 - 1, y1 + 1, 70, zt - 24)), box(H.X_PAD, 72, sg * 28, sg * 50, zt - 6, zt))
        f = fuse(f, box(64, 68, -28, 28, 66, zt).cut(box(63, 69, -17, 17, 76, zt - 10)))
        _c["kt"] = f.clean()
    return _c["kt"]
# ---------------------------------------------------------------- Aufbau
def fest():
    A = F.Asm(); zb, zt = Z_BASE, Z_TOPP; PK = dict(src="Kaufteil"); DR = dict(mat="PA-CF gedruckt", src="Druckteil"); AL = dict(mat="EN AW-6060")
    def tag(**k): A.parts[-1].update(k)
    # ---- Pfosten (2 vorn, 2 hinten) - die 3 Tuerme sind die uebrigen Pfosten
    for k, (x, y) in dict(VR=(XS, YFP), VL=(-XS, YFP), HR=(XB, YBP), HL=(-XB, YBP)).items():
        F.prof(A, f"Pfosten_{k}", "40x40L", (x, y, zb), (x, y, zt), (1, 0, 0)); tag(rho=2.70)
        A.at(f"Lenkrolle_{k}", "Rahmen", N.caster(), (x, y, zb), EZ, (0, 1, 0) if x > 0 else (0, -1, 0), col="motor", bez="Lenkrolle 50, Bauhoehe 65"); tag(m=0.58)
        A.screw(f"Schraube_Kopfplatte_Pfosten_{k}", "M12", 25, (x, y, zt + T_TP), EZ); tag(rho=7.85)
    # ---- Streben je Ebene: Front durchgehend; Seite gerade bis vor Turm A / B; Seite schraeg ab Turm bis Pfosten hinten; Rueckwand links / rechts von Turm C
    yt = float(tw("B", (40.0, -28.0, 0.0))[1]) + (XS - 20.0 - float(tw("B", (40.0, -28.0, 0.0))[0])) * math.tan(math.radians(60.0)) - 8.0          # Ende der geraden Strebe vor der Turmrueckseite
    for nn, kind, zc in (("Grundrahmen", "40x80L", zb + 40), ("Kopfrahmen", "40x80L", zt - 40), ("Ring_500", "40x40L", RINGS[0]), (f"Ring_{RINGS[1]:.0f}", "40x40L", RINGS[1])):
        F.prof(A, f"{nn}_vorn" if nn != "Ring_500" else "Tuersturz_500", kind, (-XS + 20, YFP, zc), (XS - 20, YFP, zc), EZ); tag(rho=2.70)
        for sg in (-1, 1):
            sd = "LR"[sg > 0]; K = np.array([sg * XS, YK, 0.0]); Rr = np.array([sg * XB, YBP, 0.0]); d = (Rr - K) / np.linalg.norm(Rr - K)
            F.prof(A, f"{nn}_Seite_gerade_{sd}", kind, (sg * XS, YFP + 20, zc), (sg * XS, yt, zc), EZ); tag(rho=2.70)
            F.prof(A, f"{nn}_Seite_schraeg_{sd}", kind, K + d * 14.0 + EZ * zc, Rr - d * 26.0 + EZ * zc, EZ); a_, b_, d_, n_ = seg(1 if sg > 0 else 3); tag(rho=2.70, ebene=(a_ - n_ * 20.0, n_))
            F.prof(A, f"{nn}_hinten_{sd}", kind, (sg * 44.0, YBP, zc), (sg * (XB - 20), YBP, zc), EZ); tag(rho=2.70)
    F.prof(A, "Traegerholm_Spuleneinheit_805", "40x40L", (-XS + 20, YFP, Z_HOLM), (XS - 20, YFP, Z_HOLM), EZ); tag(rho=2.70)
    A.add("Bodenplatte", "Platten", prism(OUTLINE, Z_FLOOR, Z_FLOOR + T_BP), col="plate", bez="Bodenplatte 10"); tag(rho=2.66)
    A.add("Kopfplatte", "Platten", prism(OUTLINE, zt, zt + T_TP), col="plate", bez="Kopfplatte 6"); tag(rho=2.68)
    # ---- Innenhaut (Profil-Innenflaeche, 2 dick) als Grenze des Innenraums
    h0, h1 = ZB_TOP, ZC_HI + 44.0
    for nm, i in SEG:
        a, b, d, n = seg(i); R, t = frame(np.r_[a - n * 20.0, 0.0], EZ, np.r_[d, 0.0]); A.add(f"Innenhaut_{nm}", "Huelle", box(0, np.linalg.norm(b - a), 0.0, 2.0, h0, h1), R, t, col="sheet", alpha=0.25, bez="Innenhaut"); tag(ebene=(a - n * 20.0, n), m=0.0)
    A.add("Kammerdecke", "Huelle", prism(_poly_off(CL, -22.0), ZC_HI + 44.0, ZC_HI + 76.0), col="sheet", alpha=0.25, bez="Kammerdecke mit Daemmung 32"); tag(m=0.0)
    # ---- Tuerme, Schienen, Antrieb (alles vor bzw. auf dem Turm, nichts daneben)
    for n in "ABC":
        R, t = tframe(n); ex, ey = R[:, 0], R[:, 1]
        F.prof(A, f"Turm_{n}", "40x80L", tw(n, (0, -F.TOW_SH, ZB_TOP)), tw(n, (0, -F.TOW_SH, zt)), ex, grp="Tuerme"); tag(rho=2.70)
        A.add(f"Schienentraeger_{n}", "Tuerme", box(-40, 40, 12, 20, RAIL_Z0 - 10, RAIL_Z0 + RAIL_L), R, t, col="cncr", key="car", bez="Schienentraeger Flach 80 x 8"); tag(rho=2.70)
        for s in (-1, 1):
            A.add(f"Schiene_{n}{'12'[s > 0]}", "Tuerme", N.rail(RAIL_L, 20.0), R, tw(n, (s * RAIL_X, 20, RAIL_Z0)), col="rail", bez=f"Profilschiene MGNR15, L = {RAIL_L:.0f}", **PK); tag(m=1.06 * RAIL_L / 1000.0)
        A.at(f"Scheibe_22Z_{n}", "Antrieb", M0.pulley8(), tw(n, (0, Y_B, Z_DRIVE)), ey, ex, col="steel", bez="Zahnriemenscheibe AT3, 22 Zaehne, Riemen 10, Bohrung 8", **PK); tag(m=0.03)
        A.at(f"Welle_{n}", "Antrieb", cyl((0, 0, 13.0), (0, 0, 64.0), 4.0), tw(n, (0, 0, Z_DRIVE)), ey, ex, col="steel", bez="Welle 8 h6 x 51", **PK); tag(rho=7.85)
        A.at(f"Lager_688_{n}", "Antrieb", N.bearing(8.0, 16.0, 5.0), tw(n, (0, 13.5, Z_DRIVE)), ey, ex, col="rail", bez="Rillenkugellager 688-2Z", **PK); tag(m=0.004)
        A.at(f"Flanschlager_{n}", "Antrieb", M0.kfl08(), tw(n, (0, 50.0, Z_DRIVE)), ey, EZ, col="rail", bez="Flanschlager KFL08", **PK); tag(m=0.06)
        A.add(f"Lagerbock_{n}", "Antrieb", lagerbock(), R, tw(n, (0, 0, Z_DRIVE)), col="druck", key="lb", bez="Lagerbock am Turmkopf", **DR); tag(rho=1.2)
        A.at(f"Kupplung_{n}", "Antrieb", cyl((0, 0, 64.0), (0, 0, 89.0), 12.5), tw(n, (0, 0, Z_DRIVE)), ey, ex, col="cnc", bez="Wellenkupplung 8 / 8, D 25 x 25, spielfrei", **PK); tag(m=0.03)
        A.at(f"Motor_{n}", "Antrieb", M0.nema23(), tw(n, (0, Y_MOT, Z_DRIVE)), -ey, EZ, col="motor", bez="Schrittmotor NEMA 23 Closed Loop 2,0 Nm, 76 lang, mit Geber", **PK); tag(m=1.15)
        A.add(f"Motorwinkel_{n}", "Antrieb", motorwinkel(), R, tw(n, (0, 0, Z_DRIVE)), col="steel", key="mw", bez="Motorwinkel NEMA 23", **PK); tag(rho=7.85)
        A.at(f"Umlenkrolle_{n}", "Antrieb", N.idler_at3(), tw(n, (0, Y_B, Z_IDLER)), ey, ex, col="steel", bez="Umlenkrolle AT3, 22 Zaehne, 2 x MR105", **PK); tag(m=0.02)
        A.add(f"Riemenspanner_{n}", "Antrieb", spanner(), R, tw(n, (0, 0, Z_IDLER)), col="druck", key="sp", bez="Riemenspanner", **DR); tag(rho=1.2)
        A.add(f"Zahnriemen_{n}", "Antrieb", N.belt_loop(Z_DRIVE - Z_IDLER, R_PUL, 10.0, 0.8), R, tw(n, (0, Y_B, Z_IDLER)), col="belt", bez="Zahnriemen AT3, 10 breit, Stahlcord", **PK); tag(m=0.035 * 2.05)
        for q in (tw(n, (sx * 20.0, -F.TOW_SH, 0.0)) for sx in (-1, 1)): A.screw(f"Schraube_Turm_{n}_oben_{q[0]:.0f}", "M12", 25, (q[0], q[1], zt + T_TP), EZ); tag(rho=7.85)
    # ---- festes Bett
    A.add("PEI_Blech", "Bett", cyl((0, 0, -B.T_SH), (0, 0, 0), B.R_PLATE), col="#C9A227", bez="PEI-Federstahlblech D 440"); tag(rho=7.85)
    A.add("Bettplatte", "Bett", cyl((0, 0, B.Z_P1), (0, 0, B.Z_P0), B.R_PLATE), col="plate", bez="Bettplatte Alu-Guss 8, D 440"); tag(rho=2.66)
    A.add("Heizmatte", "Bett", cyl((0, 0, B.Z_P1 - B.T_HEAT), (0, 0, B.Z_P1), B.R_HEAT), col="#D0603A", bez="Silikonheizmatte D 400"); tag(rho=1.6)
    A.add("Daemmung_Bett", "Bett", cyl((0, 0, B.Z_P1 - B.T_HEAT - B.T_INS), (0, 0, B.Z_P1 - B.T_HEAT), B.R_HEAT + 10.0), col="#EEE8D5", bez="Daemmung 6"); tag(rho=0.15)
    for i, a_ in enumerate((30.0, 150.0, 270.0)):
        c = B.R_SUP * F.U3(a_); A.add(f"Bettstuetze_{i + 1}", "Bett", cyl(c + EZ * ZB_TOP, c + EZ * B.Z_P1, 8.0), col="steel", bez="Bettstuetze, einstellbar", **PK); tag(rho=7.85)
    # ---- Dockseite aus v12, um DX nach innen
    P7 = H.P7; sh = np.array([0.0, DX, 0.0]); dk = H.indx("dock"); td = H.indx("toold"); fl = H.dock_flange(); bw = H.bow()
    A.add("Dockleiste", "Docks", H.dock_bar(), t=sh, col="cncr", bez="Dockleiste Flach 50 x 10 x 440")
    for sg in (-1, 1): A.add(f"Dockkonsole_{'LR'[sg > 0]}", "Docks", H.konsole(), t=sh + np.array([sg * H.X_KON, 0, 0]), col="cnc", key="kons", bez="Dockkonsole")
    for k in range(P7.N_TOOLS):
        T = np.array([P7.xk(k), P7.Y_ROW, P7.Z_TIP]) + sh; t = T + np.array([0, 0, 29.5])
        A.add(f"Dock_T{k + 1}", "Docks", dk, H.RD, t, col="druck", key="dock", bez="INDX-Dock"); tag(dock=k)
        A.add(f"Dockflansch_T{k + 1}", "Docks", fl, H.RD, t, col="druck", key="dockfl", bez="Dockflansch"); tag(dock=k)
        A.add(f"Werkzeug_T{k + 1}", "Docks", td, H.RD, t, col="tool", key="toold", bez="INDX Passive Tool"); tag(slot=k)
        A.add(f"Fuehrungsbogen_T{k + 1}", "Docks", bw, RZ, T, col="druck", key="bow", bez="Fuehrungsbogen am Werkzeug"); tag(slot=k)
        X0 = S.parked_tube(7 - k)[1]; A.add(f"Filamentschlauch_T{k + 1}", "Docks", M0.rohr([RZ @ np.asarray(p, float) for p in X0[::2]], S.R_TUBE), t=sh, col="#F5F5F5", bez="PTFE-Schlauch 4 x 2"); tag(slot=k)
    # ---- Aussenhaut und Anbauten als Huellkoerper
    HK = dict(col="#9FB7D1", alpha=0.3, src="Huellkoerper")
    A.add("Huelle_Aussenhaut", "Anbauten", prism(_poly_off(CL, 23.0), Z_FLOOR - 35.0, zt - 45.0).cut(prism(_poly_off(CL, 20.0), Z_FLOOR - 36.0, zt - 44.0)), bez="Aussenhaut 3 auf den Profilen", **HK)
    A.add("Huelle_Tueren", "Anbauten", box(-XS - 30, XS + 39, YFP - 64.5, YFP - 22.5, Z_FLOOR - 25.0, 803.0), bez="Tueren mit Baendern und Griffen (Zuschlag wie v12)", **HK)
    A.add("Huelle_Filamentbox", "Anbauten", box(-396, 396, YFP - 272.5, YFP - 22.5, 814.0, 1098.0), bez="Filamentbox (8 Spulen)", **HK)
    A.add("Huelle_Filamentbox_Elektrik", "Anbauten", box(396, 414, YFP - 222.0, YFP - 22.5, 873.0, 1020.0), bez="Elektrik-Kasten rechts an der Filamentbox (v12)", **HK)
    A.add("Huelle_Schaltschrank", "Anbauten", box(-202, 202, YBP + 22.0, YBP + 185.0, 126.0, 1112.0), bez="Schaltschrank", **HK)
    A.add("Huelle_Abluft", "Anbauten", box(-152, 152, YBP + 22.0, YBP + 167.0, zt - 255.0, zt - 1.0), bez="Abluft / Filter (mittig gesetzt)", **HK)
    return A.parts
def kopfteile():
    if "kopf" not in _c:
        K = lambda sh, R=None, p=(0, 0, 0): sh.moved(loc(RZ if R is None else RZ @ R, RZ @ np.asarray(p, float))); L = [("Gelenkrahmen", K(kopfrahmen()))]; Bj = M0.kopf()
        for j in range(6):
            R, t = frame(RZ @ np.array([Bj[j][0], Bj[j][1], H_J]), EZ, AX["ABC"[j // 2]]); L.append((f"Gabel_Kopf_{'ABC'[j // 2]}{j % 2 + 1}", M0.gabel().moved(loc(R, t))))
        hd = H.indx_head12(); L += [("Kopftraeger", K(kopftraeger())), ("INDX_Smart_Head", K(hd, H.RS, (0, 0, 31.5))), ("CPAP_Kanaele", K(H._c["cpap"], H.RS, (0, 0, 31.5))), ("CPAP_Schlauch_Kopf", K(H.hose())),
                                    ("Schlauchhalter_Kopf", K(H.hose_clip())), ("Werkzeug_am_Kopf", K(H.indx("toolh"), H.RS, (0, 0, 31.5))), ("Fuehrungsbogen_Kopf", K(H.bow()))]
        _c["kopf"] = L
    return _c["kopf"]
def wagenteile(n):
    if ("w", n) not in _c:
        R, t = tframe(n); L = [(f"Wagen_{n}", wagen().moved(loc(R, t)))]
        for s in (-1, 1):
            L.append((f"Fuehrungswagen_{n}{'12'[s > 0]}", N.block().moved(loc(R, tw(n, (s * RAIL_X, 20, 0))))))
            Rg, tg = frame(tw(n, (s * P_ARM, C_OFF, 0)), -EZ, AX[n]); L.append((f"Gabel_Wagen_{n}{'12'[s > 0]}", M0.gabel().moved(loc(Rg, tg))))
        _c[("w", n)] = L
    return _c[("w", n)]
def beweglich(tcp5):
    A = F.Asm(); g = lage(tcp5)
    for nm, sh in kopfteile(): A.add(nm, "Kopf", sh, t=g["tK"], col="druck" if nm.startswith(("Gabel", "Schlauchh", "Fuehr", "Kopftr")) else "#8395A7" if nm.startswith("Gelenkr") else "indx" if "INDX" in nm else "tool" if "Werkzeug" in nm else "#F5F5F5", key=nm)
    for i, n in enumerate("ABC"):
        for nm, sh in wagenteile(n): A.add(nm, "Wagen", sh, t=(0, 0, g["zc"][i]), col="rail" if nm.startswith("Fuehr") else "druck", key=nm)
    for j in range(6): A.add(f"Arm_{'ABC'[j // 2]}{j % 2 + 1}", "Arme", M0.arm(), g["arms"][j][0], g["arms"][j][1], col="cfk", key="arm", bez=f"Arm {L_ARM:.0f}")
    return A.parts, g
def bau(step=True):
    t0 = time.time(); P = fest(); Pm, g = beweglich((0.0, 0.0, 150.0)); P = [p for p in P if p.get("slot") != 3] + Pm; print(len(P), "Teile", round(time.time() - t0, 1), "s", flush=True)
    lo, hi = M0.bbox(P); lo1, hi1 = M0.bbox(P, lambda p: p["grp"] not in ("Anbauten",)); o = np.array(OUTLINE)
    m = dict(gesamt=[round(float(v)) for v in (hi - lo)], gesamt_x=[round(float(lo[0])), round(float(hi[0]))], gesamt_y=[round(float(lo[1])), round(float(hi[1]))], gesamt_z=[round(float(lo[2])), round(float(hi[2]))],
             ohne_anbauten=[round(float(v)) for v in (hi1 - lo1)], rahmen=[round(float(o[:, 0].max() - o[:, 0].min())), round(float(o[:, 1].max() - o[:, 1].min()))], rumpf_mit_haut=[round(2 * (XS + 23)), round(YBP - YFP + 46)],
             XS=XS, XB=XB, YFP=YFP, YBP=YBP, YK=round(YK, 1), winkel_schraeg=round(math.degrees(math.atan2(XS - XB, YBP - YK)), 1), hinten_breit=round(2 * (XB + 20)), Z_TOPP=Z_TOPP, Z_CAST=Z_CAST)
    d = json.load(open(JS)); d["masse"] = m; json.dump(d, open(JS, "w"), indent=1); print(json.dumps(m), flush=True)
    if step:
        fn = os.path.join(OUT, "D5X-TC_v13n_Huellmodell.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v13n") / 1e6, 1), "MB", round(time.time() - t0, 1), "s")
    return P
# ---------------------------------------------------------------- Pruefung mit den Koerpern (wie delta13m)
GAP = 10.0; _bb, _gap = M0._bb, M0._gap
FAM = ("INDX_Smart_Head", "CPAP_Kanaele", "Werkzeug_am_Kopf", "Fuehrungsbogen_Kopf", "Kopftraeger", "CPAP_Schlauch_Kopf", "Schlauchhalter_Kopf")
def _klasse(nm):
    for k in ("Arm", "Gabel_Kopf", "Gabel_Wagen", "Gelenkrahmen", "Fuehrungswagen", "Wagen"):
        if nm.startswith(k): return k
    return "Kopf (INDX, Traeger, Schlauch)"
def _sklasse(p):
    nm = p["name"]
    if p["grp"] == "Docks": return "Docks: " + nm.split("_T")[0]
    if p["grp"] == "Antrieb": return "Antrieb: " + nm.rsplit("_", 1)[0]
    if p["grp"] == "Huelle": return nm if nm == "Kammerdecke" else "Innenhaut"
    return p["grp"]
def _vor_ebene(bb, p, gap):
    """True, wenn der Quader bb sicher weiter als gap vor der Wandebene des Teils p liegt (schraege Waende: der Huellquader der Wand taugt nicht)."""
    if "ebene" not in p: return False
    a, n = p["ebene"]; cs = np.array([(x, y) for x in (bb[0], bb[3]) for y in (bb[1], bb[4])]); return float(((a - cs) @ n).min()) - 2.0 >= gap
def pruef():
    t0 = time.time(); ST = [p for p in fest() if p["grp"] not in ("Anbauten", "Platten") or p["name"] == "Kopfplatte"]; sb = np.array([_bb(p["shape"]) for p in ST]); sk = [_sklasse(p) for p in ST]
    KT = kopfteile(); kb = np.array([_bb(sh) for _, sh in KT]); WT = {n: wagenteile(n) for n in "ABC"}; wb = {n: np.array([_bb(sh) for _, sh in WT[n]]) for n in "ABC"}; AR = M0.arm(); zz = np.linspace(-10.0, L_ARM + 10.0, 28)
    res = {}; n_ex = 0; PO = M0.posen(); print(len(ST), "feste Teile,", len(PO), "Lagen", flush=True)
    def upd(art, kl, d, txt):
        r = res.setdefault(art, {}).setdefault(kl, dict(min=9e9, bei="", eng=0, kontakt=0)); r["eng"] += d < AIR; r["kontakt"] += d < 0.05
        if d < r["min"]: r["min"] = round(d, 2); r["bei"] = txt
    for ip, (tcp, art, dk) in enumerate(PO):
        g = lage(tcp); tK = g["tK"]; sh3 = np.r_[tK, tK]; MV = []; tool = 3 if dk is None else dk
        for (nm, sh), b in zip(KT, kb): MV.append((nm, sh, loc(t=tK), b + sh3, None))
        for i, n in enumerate("ABC"):
            dz = np.array([0, 0, g["zc"][i]] * 2)
            for (nm, sh), b in zip(WT[n], wb[n]):
                if not nm.startswith("Fuehrungswagen"): MV.append((nm, sh, loc(t=(0, 0, g["zc"][i])), b + dz, None))
        for j in range(6):
            R, t = g["arms"][j]; pts = t[None, :] + zz[:, None] * R[:, 2][None, :]; MV.append((f"Arm_{'ABC'[j // 2]}{j % 2 + 1}", AR, loc(R, t), np.r_[pts.min(0) - 10.5, pts.max(0) + 10.5], pts))
        ptxt = f"{art} ({tcp[0]:.0f}, {tcp[1]:.0f}, {tcp[2]:.0f})"
        def near(m, b):
            if m[4] is None: return _gap(m[3], b)
            d = np.maximum(0.0, np.maximum(b[:3][None, :] - m[4], m[4] - b[3:][None, :])); return float(np.linalg.norm(d, axis=1).min()) - 10.5
        for m in MV:
            nm = m[0]; mk = _klasse(nm); msh = None
            cand = np.where(np.all(sb[:, :3] - GAP <= m[3][3:], axis=1) & np.all(m[3][:3] - GAP <= sb[:, 3:], axis=1))[0]
            for i in cand:
                p = ST[i]; sn = p["name"]
                if p.get("slot") == tool: continue
                if nm.startswith(FAM) and (p["grp"] == "Docks" and art == "dock"): continue
                if nm.startswith(FAM) and p["grp"] == "Bett": continue
                if mk in ("Wagen", "Gabel_Wagen") and p["grp"] in ("Tuerme", "Antrieb") and (sn.split("_")[-1][0] == nm.split("_")[-1][0]): continue      # eigener Turm: einmalig in wagen_turm()
                if near(m, sb[i]) >= GAP or _vor_ebene(m[3], p, GAP): continue
                if msh is None: msh = m[1].moved(m[2])
                d = GC._dist(msh, p["shape"]); n_ex += 1; upd(art, f"{mk} -> {sk[i]}", d, f"{nm} / {sn} bei {ptxt}")
        for a_ in range(len(MV)):
            ma = MV[a_]
            if not ma[0].startswith("Arm"): continue
            for b_ in range(len(MV)):
                mb = MV[b_]
                if b_ == a_ or (mb[0].startswith("Arm") and b_ < a_): continue
                if mb[0] in (f"Gabel_Kopf_{ma[0][4:]}", f"Gabel_Wagen_{ma[0][4:]}"): continue
                if mb[0].startswith("Arm"):
                    ds = float(S.segs_dist(ma[4][:1], ma[4][-1:], mb[4][:1], mb[4][-1:]).min()) - 21.0
                    if ds >= GAP: upd(art, "Arm -> Arm (bewegt, Achsabstand - 21)", ds, f"{ma[0]} / {mb[0]} bei {ptxt}"); continue
                elif near(ma, mb[3]) >= GAP: continue
                d = GC._dist(ma[1].moved(ma[2]), mb[1].moved(mb[2])); n_ex += 1; upd(art, f"Arm -> {_klasse(mb[0])} (bewegt)", d, f"{ma[0]} / {mb[0]} bei {ptxt}")
        if ip % 40 == 0: print(ip, ptxt, n_ex, "Abstaende", round(time.time() - t0), "s", flush=True)
    # Waende ohne Vorfilter: kleinster Abstand Kopf / Arme / Wagen zur Innenhaut ueber alle Lagen (Ebenenabstand der Huellquader-Ecken ist zu grob -> Koerper in den 40 engsten Lagen)
    kin_ = {}
    for a_, (na, sa) in enumerate(KT):
        if not na.startswith(("Gelenkrahmen", "Gabel_Kopf", "Kopftraeger")): continue
        for b_, (nb, sb_) in enumerate(KT):
            if nb.startswith("Gabel_Kopf") and (not na.startswith("Gabel_Kopf") or b_ <= a_): continue
            if nb == na or (nb == "Gelenkrahmen" and na == "Kopftraeger") or _gap(kb[a_], kb[b_]) > 3.0: continue
            v = GC._vol(sa, sb_); d = GC._dist(sa, sb_); kin_[f"{na} / {nb}"] = dict(abstand=round(d, 2), durchdringung_mm3=round(v, 1))
    d = json.load(open(JS)); d["pruefung"] = res; d["kopf_intern"] = kin_; d["pruefung_info"] = dict(lagen=len(PO), abstaende=n_ex, vorfilter=GAP, sekunden=round(time.time() - t0)); json.dump(d, open(JS, "w"), indent=1)
    for art in res:
        print("==", art)
        for k, r in sorted(res[art].items(), key=lambda kv: kv[1]["min"]): print(f"  {r['min']:7.2f}  {k:55s} eng {r['eng']:3d} Kontakt {r['kontakt']:3d}  {r['bei']}")
    print("Kopf intern:"); [print("  ", k, v) for k, v in kin_.items()]
    return res
def wand():
    """Kopf, Arme, Wagen gegen die Innenhaut (2 dick, vor den Profil-Innenflaechen) OHNE Vorfilter in den Lagen am Rand (R 210, 24 Richtungen, 4 Hoehen) und in den aeusseren Docks."""
    ST = [p for p in fest() if p["grp"] == "Huelle" and p["name"] != "Kammerdecke"]; out = {}; t0 = time.time(); sbb = {p["name"]: _bb(p["shape"]) for p in ST}
    PO = [(210.0 * math.cos(2 * math.pi * i / 24), 210.0 * math.sin(2 * math.pi * i / 24), z) for z in (0.3, 310.0, 330.0, 500.0) for i in range(24)] + [tuple(p + np.array([DX, 0, 0])) for p, R in Q.DOCK if abs(abs(p[1]) - 175.0) < 1]
    for tcp in PO:
        Pm, g = beweglich(tcp)
        for m in Pm:
            if m["name"].startswith(("Fuehrungswagen", "INDX", "CPAP", "Werkzeug", "Schlauch", "Fuehrungsbogen")): continue
            bm = _bb(m["shape"])
            for p in ST:
                if "ebene" in p and _vor_ebene(bm, p, 60.0): continue
                if "ebene" not in p and _gap(bm, sbb[p["name"]]) > 40.0: continue
                if p["grp"] == "Rahmen" and (bm[5] < sbb[p["name"]][2] - 40 or bm[2] > sbb[p["name"]][5] + 40): continue
                if m["name"].startswith("Arm") and p["grp"] == "Rahmen" and "ebene" in p and _vor_ebene(bm, p, 25.0): continue
                d = GC._dist(m["shape"], p["shape"]); k = f"{_klasse(m['name'])} -> {'Innenhaut' if p['grp'] == 'Huelle' else 'Ringstrebe'}"
                if k not in out or d < out[k][0]: out[k] = (round(d, 2), f"{m['name']} / {p['name']} bei Duese ({tcp[0]:.0f}, {tcp[1]:.0f}, {tcp[2]:.0f})")
    d = json.load(open(JS)); d["wand"] = out; json.dump(d, open(JS, "w"), indent=1)
    for k, v in sorted(out.items(), key=lambda kv: kv[1][0]): print(f"  {v[0]:7.2f}  {k:40s} {v[1]}")
    print(round(time.time() - t0), "s"); return out
def turm():
    """(1) Kopf dicht vor einem Turm gegen alles Feste am Turm, (2) Wagen gegen die Teile des eigenen Turms unten / oben, (3) feste Antriebsteile gegen Rahmen, Kopfplatte, Innenhaut - ohne Vorfilter."""
    FE = fest(); ST = [p for p in FE if p["grp"] in ("Tuerme", "Antrieb")]; sb = [_bb(p["shape"]) for p in ST]; best = (9e9, ""); t0 = time.time(); out = {}
    PO = [(210.0 * math.cos(math.radians(a)), 210.0 * math.sin(math.radians(a)), z) for a in (0.0, 7.5, 15.0, 22.5, 30.0, 120.0, 105.0, 135.0) for z in (0.3, 120.0, 160.0, 200.0, 500.0)] + [tuple(p + np.array([DX, 0, 0])) for p, R in Q.DOCK if abs(abs(p[1]) - 175.0) < 1]
    for tcp in PO:
        Pm, g = beweglich(tcp)
        for m in Pm:
            if not m["name"].startswith(("Gelenkrahmen", "Gabel_Kopf", "Arm")): continue
            bm = _bb(m["shape"])
            for p, b in zip(ST, sb):
                if _gap(bm, b) > 45.0: continue
                d = GC._dist(m["shape"], p["shape"])
                if d < best[0]: best = (d, f"{m['name']} / {p['name']} bei Duese ({tcp[0]:.0f}, {tcp[1]:.0f}, {tcp[2]:.0f})")
    out["kopf_vor_turm"] = (round(best[0], 2), best[1])
    for n in "AC":
        for zc in (ZC_LO, ZC_HI):
            for nm, sh in wagenteile(n):
                if nm.startswith("Fuehrungswagen"): continue
                m = sh.moved(loc(t=(0, 0, zc))); bm = _bb(m)
                for p, b in zip(ST, sb):
                    if p["name"].split("_")[-1][0] != n or p["name"].startswith(("Schiene_", "Zahnriemen")) or _gap(bm, b) > 40.0: continue
                    d = GC._dist(m, p["shape"]); k = f"{_klasse(nm)} -> {_sklasse(p)}"
                    if k not in out or d < out[k][0]: out[k] = (round(d, 2), f"{nm} / {p['name']} bei Wagenmitte {zc:.0f}")
    RS = [p for p in FE if p["grp"] in ("Rahmen", "Huelle") or p["name"] == "Kopfplatte"]; rb = [_bb(p["shape"]) for p in RS]
    for p, b in zip(ST, sb):
        for q, c in zip(RS, rb):
            if q["name"] == "Kammerdecke" or _gap(b, c) > 25.0 or _vor_ebene(b, q, 30.0) or (p["name"].startswith("Turm_") and q["name"] == "Kopfplatte"): continue
            d = GC._dist(p["shape"], q["shape"]); k = f"fest: {_sklasse(p)} -> {q['name'] if q['grp'] == 'Rahmen' else _sklasse(q)}"
            if k not in out or d < out[k][0]: out[k] = (round(d, 2), p["name"] + " / " + q["name"])
    d = json.load(open(JS)); d["turm"] = out; json.dump(d, open(JS, "w"), indent=1)
    for k, v in sorted(out.items(), key=lambda kv: kv[1][0])[:30]: print(f"  {v[0]:7.2f}  {k:60s} {v[1]}")
    print(round(time.time() - t0), "s"); return out
# ---------------------------------------------------------------- Massen
RHO = dict(alu=2.70, pmma=1.19, pc=1.20, cfk=1.55, druck=1.20, stahl=7.85)
M_ARM = 0.0226 * 1.55 + 2 * 0.0042 + 2 * 0.0052 + 2 * 0.0025            # Arm: CFK-Rohr 10 x 6 x 450 (22,6 cm3), 2 x KCRM-06, 2 Gewindestifte M6 x 30, 2 Muttern
def kopfmasse():
    """bewegte Masse am Kopf (kg), neu; ANNAHMEN wie dyn12: INDX 0,300, Werkzeug 0,030, Anteil Kopfversorgung 0,150."""
    kr = kopfrahmen().Volume() / 1e6; gb = M0.gabel().Volume() / 1e6; kt = kopftraeger().Volume() / 1e6
    return {"Gelenkrahmen CFK 4": kr * RHO["cfk"], "6 Gabeln gedruckt": 6 * gb * RHO["druck"], "6 Zylinderstifte 6 x 32": 6 * 0.0071, "Schrauben, Einschmelzgewinde": 0.020, "Kopftraeger gedruckt": kt * RHO["druck"],
            "INDX Smart Head (ANNAHME)": 0.300, "Werkzeug (ANNAHME)": 0.030, "CPAP-Kanaele, Schlauch, Halter, Bogen": 0.067, "6 Arme, halbe Masse": 3 * M_ARM, "Kabel / Schlauch, Anteil (ANNAHME)": 0.150}
def kopfmasse_v12():
    """zum Vergleich: Stand v12 aus den CAD-Massen (Vollplatte CFK 7, 6 Gabelfuesse Alu, Traeger aus 5 CFK-Platten, Arme mit Kreuzgelenken), gleiche ANNAHMEN."""
    return {"Gelenkplatte CFK 7": 0.208, "6 Gabelfuesse Alu": 0.022, "Schrauben": 0.014, "Kopftraeger 5 CFK-Platten": 0.135, "INDX Smart Head (ANNAHME)": 0.300, "Werkzeug (ANNAHME)": 0.030, "CPAP-Kanaele, Schlauch, Halter, Bogen": 0.067,
            "6 Arme mit Kreuzgelenken, halbe Masse": 0.250, "Kabel / Schlauch, Anteil (ANNAHME)": 0.150}
def wagenmasse():
    return {"Wagen gedruckt (157 cm3, 80 % gefuellt)": wagen().Volume() / 1e6 * RHO["druck"] * 0.8, "2 Fuehrungswagen MGN15H": 0.180, "2 Gabeln + 2 Stifte": 2 * (M0.gabel().Volume() / 1e6 * RHO["druck"] + 0.0071), "2 Arme, halbe Masse": M_ARM,
            "Riemenklemme, Schrauben": 0.020, "Riemen, bewegter Anteil": 0.050}
# ---------------------------------------------------------------- Werkstoffe: JEDES Teil bekommt Werkstoff und Dichte (Regel des Nutzers 03.12.: richtige Materialzuweisung, Alu-Profile sind Aluminium)
# (Namensanfang, Werkstoff, Dichte g/cm3 oder None, feste Masse kg oder None) - erste passende Zeile gilt; feste Masse = Kaufteil nach Katalog / Annahme, die Dichte wird dann aus Masse / Volumen gebildet
WK = [(("Pfosten", "Grundrahmen", "Kopfrahmen", "Ring_", "Tuersturz", "Traegerholm", "Turm_"), "Aluminium EN AW-6060 T66 (Strebenprofil)", 2.70, None),
      (("Bodenplatte",), "Aluminium EN AW-5083 (Platte 10)", 2.66, None), (("Kopfplatte",), "Aluminium EN AW-5754 (Blech 6)", 2.68, None),
      (("Schienentraeger",), "Aluminium EN AW-6060 (Flach 80 x 8)", 2.70, None), (("Schiene_",), "Stahl gehaertet (Kaufteil MGNR15, 1,06 kg/m)", None, 1.06 * RAIL_L / 1000.0),
      (("Fuehrungswagen",), "Stahl / Kunststoff (Kaufteil MGN15H, 0,09 kg)", None, 0.090), (("Lenkrolle",), "Stahl / PA (Kaufteil)", None, 0.58), (("Schraube_",), "Stahl verzinkt", 7.85, None),
      (("Scheibe_22Z",), "Aluminium (Kaufteil)", None, 0.030), (("Welle_",), "Stahl (Welle 8 h6)", 7.85, None), (("Lager_688",), "Waelzlagerstahl (Kaufteil)", None, 0.004), (("Flanschlager",), "Zinkdruckguss / Stahl (Kaufteil KFL08)", None, 0.060),
      (("Lagerbock", "Riemenspanner"), "PA-CF gedruckt", 1.20, None), (("Kupplung",), "Aluminium (Kaufteil)", None, 0.030), (("Motor_",), "Schrittmotor NEMA 23 (Kaufteil, 1,15 kg)", None, 1.15),
      (("Motorwinkel",), "Stahl (Kaufteil)", 7.85, None), (("Umlenkrolle",), "Aluminium (Kaufteil)", None, 0.020), (("Zahnriemen",), "PU mit Stahlcord (Kaufteil)", None, 0.072),
      (("PEI_Blech",), "Federstahl mit PEI", 7.85, None), (("Bettplatte",), "Aluminium EN AW-5083 (Gussplatte 8)", 2.66, None), (("Heizmatte",), "Silikon (Heizmatte)", 1.60, None), (("Daemmung_Bett",), "Daemmstoff", 0.15, None), (("Bettstuetze",), "Stahl", 7.85, None),
      (("Dockleiste", "Dockkonsole"), "Aluminium EN AW-6060", 2.70, None), (("Dock_T", "Dockflansch", "Fuehrungsbogen"), "PA-CF gedruckt", 1.20, None), (("Werkzeug",), "INDX Passive Tool (Kaufteil, Masse ANGENOMMEN 30 g)", None, 0.030),
      (("Filamentschlauch",), "PTFE (Schlauch 4 x 2)", 1.60, None), (("Gelenkrahmen",), "CFK-Platte 4 (quasiisotrop)", 1.55, None), (("Gabel_",), "PA-CF gedruckt + Zylinderstift 6 x 32 Stahl", None, "gabel"), (("Kopftraeger",), "PA-CF gedruckt", 1.20, None),
      (("INDX_Smart_Head",), "INDX Smart Toolhead (Kaufteil, Masse ANGENOMMEN 300 g)", None, 0.300), (("CPAP_Kanaele", "Schlauchhalter"), "PA-CF gedruckt", 1.20, None), (("CPAP_Schlauch",), "Silikon", 1.15, None),
      (("Wagen_",), "PA-CF gedruckt (80 % gefuellt) + Riemenklemme", None, "wagen"), (("Arm_",), "CFK-Rohr 10 x 6 + 2 Gelenkkoepfe igubal + Gewindestifte", None, "arm")]
def werkstoff(p):
    """-> (Werkstoff, Dichte g/cm3 wirksam, Masse kg).  Huellkoerper (Gruppen Huelle / Anbauten) sind keine Bauteile: Masse 0."""
    V = p["shape"].Volume() / 1e6
    if p["grp"] in ("Huelle", "Anbauten"): return "Huellkoerper (kein Bauteil)", 0.0, 0.0
    for pre, nm, rho, m in WK:
        if p["name"].startswith(pre):
            if m == "gabel": m = V * 1.20 + 0.0071
            elif m == "wagen": m = V * 1.20 * 0.8 + 0.020
            elif m == "arm": m = M_ARM
            if m is None: m = V * rho
            return nm, m / V, m
    raise KeyError("kein Werkstoff fuer " + p["name"])
def to_step_mat(parts, fn, name):
    """STEP mit Namen, Farben UND Werkstoff + Dichte je Teil (STEP-Eigenschaften 'material name' / 'density' in g/cm3)."""
    from cadquery.occ_impl.assembly import toCAF
    from OCP.XCAFDoc import XCAFDoc_DocumentTool
    from OCP.STEPCAFControl import STEPCAFControl_Writer
    from OCP.STEPControl import STEPControl_StepModelType
    from OCP.TCollection import TCollection_HAsciiString as HS
    from OCP.TDF import TDF_LabelSequence
    from OCP.TDataStd import TDataStd_Name
    asm = cq.Assembly(name=name); sub = {}; wk = {}; solids = {}
    for p in parts:
        g = p["grp"]; sub.setdefault(g, cq.Assembly(name=g)); r, gg, b = [int(p["col"][i:i + 2], 16) / 255 for i in (1, 3, 5)]; col = cq.Color(r, gg, b, p.get("alpha", 1.0))
        sl = solids.setdefault(id(p["mbase"]), p["mbase"].Solids())            # der STEP-Schreiber haengt Werkstoffe nur an Volumenkoerper (SOLID), nicht an Verbunde -> Verbunde aufloesen
        if len(sl) == 1: sub[g].add(sl[0], name=p["name"], loc=loc(p["mR"], p["mt"]), color=col); wk[p["name"]] = werkstoff(p)
        else:
            sa = cq.Assembly(name=p["name"])
            for k_, so in enumerate(sl): sa.add(so, name=f"{p['name']}_K{k_ + 1}", color=col); wk[f"{p['name']}_K{k_ + 1}"] = werkstoff(p)
            sub[g].add(sa, name=p["name"], loc=loc(p["mR"], p["mt"]))
    for g, a in sub.items(): asm.add(a, name=g)
    _, doc = toCAF(asm, True); st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main()); mt = XCAFDoc_DocumentTool.MaterialTool_s(doc.Main()); seq = TDF_LabelSequence(); st.GetShapes(seq); mats = {}; n = 0
    for i in range(1, seq.Length() + 1):
        l = seq.Value(i); a = TDataStd_Name()
        if st.IsAssembly_s(l) or not l.FindAttribute(TDataStd_Name.GetID_s(), a): continue
        nm = a.Get().ToExtString()
        if nm not in wk: continue
        w, rho, m = wk[nm]; key = (w, round(rho, 3))
        if key not in mats: mats[key] = mt.AddMaterial(HS(w), HS(f"{rho:.3f} g/cm3"), float(round(rho, 3)), HS("density"), HS("POSITIVE_RATIO_MEASURE"))
        mt.SetMaterial(l, mats[key]); n += 1
    w = STEPCAFControl_Writer(); w.SetColorMode(True); w.SetNameMode(True); w.SetMaterialMode(True); w.Transfer(doc, STEPControl_StepModelType.STEPControl_AsIs); w.Write(fn)
    return os.path.getsize(fn), n, len(mats)
def teileliste(parts, fn):
    """Teileliste mit Werkstoff, wirksamer Dichte, Volumen und Masse (CSV mit Semikolon und Dezimalkomma fuer Excel)."""
    rows = []; f = lambda v, n=3: f"{v:.{n}f}".replace(".", ",")
    for p in parts:
        w, rho, m = werkstoff(p); rows.append((p["grp"], p["name"], w, rho, p["shape"].Volume() / 1e3, m))
    with open(fn, "w", encoding="utf-8-sig") as fh:
        fh.write("Gruppe;Teil;Werkstoff;Dichte g/cm3 (wirksam);Volumen cm3;Masse kg\n")
        for r in rows: fh.write(f"{r[0]};{r[1]};{r[2]};{f(r[3], 2)};{f(r[4], 1)};{f(r[5])}\n")
        fh.write(f";;;;Summe Teile im Modell;{f(sum(r[5] for r in rows))}\n")
    return rows
def csv_nachtrag(fn):
    """haengt an die Teileliste an, was NICHT als Koerper im Modell ist (aus der Gewichtsrechnung), damit die Summe zum Gesamtgewicht passt."""
    g = json.load(open(JS))["gewicht"]; f = lambda v: f"{v:.1f}".replace(".", ","); A_ = list(g["waende"].keys())[0]
    with open(fn, "a", encoding="utf-8") as fh:
        fh.write(";;;;;\nNicht als Koerper im Modell (aus der Gewichtsrechnung):;;;;;\n")
        fh.write(f";Verbinder, Schrauben (geschaetzt, ohne Lenkrollen und M12-Schrauben, die im Modell sind);Stahl / PA-CF;;;{f(11.5 - 2.32 - 0.48)}\n")
        for k, v in g["kammer_fest"].items(): fh.write(f";{k};;;;{f(v)}\n")
        for k, v in g["waende"].items(): fh.write(f";Waende Variante {k};;;;{f(v['summe'])}\n")
        for k, v in g["anbauten"].items(): fh.write(f";{k};;;;{f(v)}\n")
        for k, v in g["gesamt"].items(): fh.write(f";GESAMT leer, Waende {k};;;;{f(v['gesamt_leer'])}\n")
def modell(tcp5=(0.0, 0.0, 150.0), tool=3):
    return [p for p in fest() if p.get("slot") != tool] + beweglich(tcp5)[0]
def export():
    """STEP des Modells OHNE Huellkoerper (die wuerden im CAD-Programm als Vollkoerper mitgewogen), mit Werkstoff je Teil; Huellkoerper getrennt; Teileliste."""
    P = modell(); real = [p for p in P if p["grp"] not in ("Huelle", "Anbauten")]; hk = [p for p in P if p["grp"] in ("Huelle", "Anbauten")]
    for p in hk: p["name"] = "HUELLE_kein_Bauteil_" + p["name"]
    a = to_step_mat(real, os.path.join(OUT, "D5X-TC_v13n_Modell_mit_Werkstoffen.step"), "D5X-TC_v13n"); b = F.to_step(hk, os.path.join(OUT, "D5X-TC_v13n_Huellkoerper_nicht_wiegen.step"), "D5X-TC_v13n_Huellkoerper")
    rows = teileliste(real, os.path.join(OUT, "D5X-TC_v13n_Teileliste_Werkstoffe.csv")); csv_nachtrag(os.path.join(OUT, "D5X-TC_v13n_Teileliste_Werkstoffe.csv")); by = {}
    for r in rows: by[r[2]] = by.get(r[2], 0.0) + r[5]
    d = json.load(open(JS)); d["export"] = dict(teile=len(real), mit_werkstoff=a[1], werkstoffe=a[2], masse_modell_kg=round(sum(r[5] for r in rows), 1), je_werkstoff={k: round(v, 2) for k, v in sorted(by.items(), key=lambda kv: -kv[1])}); json.dump(d, open(JS, "w"), indent=1, ensure_ascii=False)
    print("STEP", round(a[0] / 1e6, 1), "MB,", a[1], "Teile mit Werkstoff,", a[2], "Werkstoffe; Masse im Modell", d["export"]["masse_modell_kg"], "kg"); [print(f"  {v:7.2f}  {k}") for k, v in d["export"]["je_werkstoff"].items()]
def gewicht():
    P = fest(); mass = lambda p: werkstoff(p)[2]
    prof = sum(mass(p) for p in P if p["name"].startswith(("Pfosten", "Grundrahmen", "Kopfrahmen", "Ring", "Tuersturz", "Traegerholm", "Turm_")))
    L40 = sum(p["shape"].Volume() for p in P if p["name"].startswith(("Pfosten", "Ring", "Tuersturz", "Traegerholm"))) / 1e6 * 2.70 / 1.5; L80 = sum(p["shape"].Volume() for p in P if p["name"].startswith(("Grundrahmen", "Kopfrahmen", "Turm_"))) / 1e6 * 2.70 / 2.6
    g = {}
    g["Profile 40 x 40 / 40 x 80 (Alu)"] = prof
    g["Bodenplatte Alu 10"] = mass([p for p in P if p["name"] == "Bodenplatte"][0]); g["Kopfplatte Alu 6"] = mass([p for p in P if p["name"] == "Kopfplatte"][0])
    g["6 Schienen MGNR15 + 3 Schienentraeger"] = sum(mass(p) for p in P if p["name"].startswith(("Schiene_", "Schienentraeger")))
    g["3 Antriebe (Motor NEMA 23, Welle, Lager, Kupplung, Winkel, Bock, Riemen, Spanner)"] = sum(mass(p) for p in P if p["grp"] == "Antrieb")
    g["Verbinder, Schrauben, 4 Lenkrollen (v12: 13,2; geschaetzt)"] = 11.5
    km = kopfmasse(); wm = wagenmasse()
    g["Kopf, 6 Arme, 3 Wagen"] = sum(v for k, v in km.items() if "Arme" not in k and "Kabel" not in k) + 6 * M_ARM + 3 * sum(v for k, v in wm.items() if "Arme" not in k and "Riemen," not in k)
    g["Docks, Dockleiste, Konsolen, 8 Werkzeuge (v12)"] = 1.42
    g["Bett fest (PEI, Platte 8, Heizmatte, Daemmung, 3 Stuetzen)"] = sum(mass(p) for p in P if p["grp"] == "Bett")
    # ---- Kammer: Flaechen
    Po = _poly_off(CL, 23.0); Pi = _poly_off(CL, -22.0); el = lambda Q_, i: float(np.linalg.norm(np.asarray(Q_[(i + 1) % 6]) - np.asarray(Q_[i])))
    Lo = sum(el(Po, i) for i in range(5)); Li = sum(el(Pi, i) for i in range(5)); Lf = el(Po, 5); Lfi = el(Pi, 5)                     # Seiten + Rueckwand aussen / innen, Front
    Ho = (Z_TOPP - 45.0) - (Z_FLOOR - 35.0); Hi = (ZC_HI + 76.0) - ZB_TOP; z_tuer = 803.0
    A_out = (Lo * Ho + Lf * (Z_TOPP - 45.0 - 1102.0)) / 1e6; A_in = (Li * Hi + Lfi * (ZC_HI + 76.0 - 1062.0)) / 1e6; A_tuer = Lf * (z_tuer - (Z_FLOOR - 25.0)) / 1e6
    xs = np.array(Pi); A_decke = 0.5 * abs(float(np.dot(xs[:, 0], np.roll(xs[:, 1], -1)) - np.dot(xs[:, 1], np.roll(xs[:, 0], -1)))) / 1e6
    fl = dict(aussen_m2=round(A_out, 2), innen_m2=round(A_in, 2), tuer_m2=round(A_tuer, 2), decke_m2=round(A_decke, 2), umfang_aussen=round(Lo + Lf), hoehe_aussen=Ho)
    fix = {"Tueren Plexiglas 6 (mit Baendern, Griffen)": A_tuer * 6.0 * RHO["pmma"] + 0.5, "Kammerdecke Alu 1,5 + Daemmung": A_decke * (1.5 * RHO["alu"] + 0.85), "Bodendaemmung": A_decke * 0.95, "Display, Kameras, Schrauben der Kammer": 4.0}
    var = {"A  Alu 1,5 aussen + Alu 1,5 innen + Steinwolle 40": {"Aussenblech Alu 1,5": A_out * 1.5 * RHO["alu"], "Innenblech Alu 1,5": A_in * 1.5 * RHO["alu"], "Steinwolle 40 (2,33 kg/m2 auf 85 % der Wand)": 0.85 * A_out * 2.33},
           "B  Plexiglas 4 aussen + Plexiglas 3 innen, ohne Daemmung": {"Aussenscheiben Plexiglas 4": A_out * 4.0 * RHO["pmma"], "Innenscheiben Plexiglas 3": A_in * 3.0 * RHO["pmma"]},
           "C  wie v12: Alu 2 + Alu 2 + Steinwolle 40": {"Aussenblech Alu 2": A_out * 2.0 * RHO["alu"], "Innenblech Alu 2": A_in * 2.0 * RHO["alu"], "Steinwolle 40": 0.85 * A_out * 2.33}}
    rest = {"Schaltschrank, Abluft, Heizung, Netzteile (v12: 38,6) + 3 Closed-Loop-Treiber": 39.6, "Filamentbox leer (v12: 31,9 mit 10,0 Spulen)": 21.9, "Kabel, Fuehler, Bedienung (v12)": 3.3}
    basis = sum(g.values()) + sum(fix.values()); out = dict(mechanik={k: round(v, 2) for k, v in g.items()}, kammer_fest={k: round(v, 2) for k, v in fix.items()}, flaechen=fl, profil_m=dict(p40=round(L40, 2), p80=round(L80, 2)),
                                                        waende={k: dict(teile={a: round(b, 2) for a, b in v.items()}, summe=round(sum(v.values()), 1)) for k, v in var.items()}, anbauten=rest,
                                                        kopf={k: round(v * 1000) for k, v in km.items()}, kopf_v12={k: round(v * 1000) for k, v in kopfmasse_v12().items()}, wagen={k: round(v * 1000) for k, v in wm.items()}, arm_g=round(M_ARM * 1000, 1))
    out["gesamt"] = {k: dict(drucker_ohne_anbauten=round(basis + sum(v.values()), 1), gesamt_leer=round(basis + sum(v.values()) + sum(rest.values()), 1), mit_8_spulen=round(basis + sum(v.values()) + sum(rest.values()) + 10.0, 1)) for k, v in var.items()}
    out["stand_v12"] = dict(gesamt_mit_spulen=288.3, gesamt_leer=278.3, profile=52.6, bodenplatte=20.6, kopfplatte=12.6, kammer=74.1, bett=12.7, rahmen_tuerme=123.2)
    d = json.load(open(JS)); d["gewicht"] = out; json.dump(d, open(JS, "w"), indent=1, ensure_ascii=False); print(json.dumps(out, indent=1, ensure_ascii=False)); return out
# ---------------------------------------------------------------- Dynamik (Modell wie dyn12: starre Koerper, Motor 0,7 x Haltemoment bis zur Eckdrehzahl, darueber ~ 1/n, Sicherheit 2)
MOTORS = {"NEMA 17, 60 mm, 2,0 A (LDO-42STH60-2004BH) - nur zum Vergleich": dict(T=0.83, I=2.0, L=3.3e-3, J=120e-7),
          "NEMA 23, 56 mm, 2,8 A (23HS22-2804S)": dict(T=1.26, I=2.8, L=2.5e-3, J=300e-7),
          "NEMA 23, 76 mm, 2,8 A (23HS30-2804S)": dict(T=1.90, I=2.8, L=5.4e-3, J=480e-7),
          "NEMA 23 Closed Loop, 76 mm, 5,0 A (23HS30-5004D-E1000)": dict(T=2.00, I=5.0, L=1.7e-3, J=480e-7)}
U_BUS = 48.0; SF = 2.0; G_ = 9.81; F_FRIC = 4.0; R_P = R_PUL * 1e-3; J_ZUS = 30e-7           # Scheibe + Kupplung + Welle
EA_BELT = 70000.0                 # N, AT3 10 mm Stahlcord (ANNAHME, Groessenordnung Katalog)
DIRS = [np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0]) for a in range(0, 360, 15)]
def _vor(pts, m_eff, com):
    from . import dyn12 as DY
    out = []
    for p in pts:
        J, Hh = DY.jac(HX, p); k = HX.ik(p, np.eye(3)); u = np.asarray(k["arm"]); Bw = np.asarray(k["Bw"]); c = np.asarray(p, float) + com; Ai = np.linalg.inv(np.vstack([u.T, np.cross(Bw - c, u).T])); uz = u[:, 2]
        J3 = J[::2]; H3 = Hh[::2]; q1 = np.array([J3 @ d for d in DIRS]); q2 = np.array([np.einsum("iab,a,b->i", H3, d, d) for d in DIRS])
        pair = lambda f: np.array([f[0] * uz[0] + f[1] * uz[1], f[2] * uz[2] + f[3] * uz[3], f[4] * uz[4] + f[5] * uz[5]])
        fa = np.array([pair(Ai[:, :3] @ (m_eff * d)) for d in DIRS]); fg = pair(Ai[:, :3] @ np.array([0, 0, m_eff * G_])); stab = np.array([np.abs(Ai[:, :3] @ (m_eff * d)).max() for d in DIRS]).max()
        out.append(dict(q1=q1, q2=q2, fa=fa, fg=fg, J3=J3, zc=np.asarray(k["zc"])[::2], stab_g=float(np.abs(Ai[:, :3] @ np.array([0, 0, m_eff * G_])).max()), stab_a=float(stab)))
    return out
def _geht(pre, mo, m_car, v, a, detail=False):
    nc = U_BUS / (2 * mo["L"] * mo["I"] * 200.0); Jr = mo["J"] + J_ZUS; worst = 0.0; fmax = 0.0; nmax = 0.0
    for s in pre:
        for sg in (1.0, -1.0):
            qd = s["q1"] * v * 1e-3; qdd = (s["q1"] * a * sg + s["q2"] * v * v) * 1e-3; Fb = m_car * (qdd + G_) + s["fa"] * (a * sg * 1e-3) + s["fg"][None, :] + F_FRIC * np.sign(qd + 1e-12)
            tau = np.abs(Fb * R_P + Jr * qdd / R_P); n = np.abs(qd) / (2 * math.pi * R_P); Tm = 0.7 * mo["T"] * np.minimum(1.0, nc / np.maximum(n, 1e-9)); w = float((tau * SF / Tm).max())
            if detail: fmax = max(fmax, float(np.abs(Fb).max())); nmax = max(nmax, float(n.max())); worst = max(worst, w)
            elif w > 1.0: return False
    return (worst, fmax, nmax) if detail else True
def _vmax(pre, mo, m_car, a, hi=3000.0):
    if not _geht(pre, mo, m_car, 20.0, a): return 0.0
    if _geht(pre, mo, m_car, hi, a): return hi
    lo = 20.0
    for _ in range(12):
        mid = 0.5 * (lo + hi)
        if _geht(pre, mo, m_car, mid, a): lo = mid
        else: hi = mid
    return lo
def _amax(pre, mo, m_car, v=50.0):
    lo, hi = 0.0, 300000.0
    for _ in range(15):
        mid = 0.5 * (lo + hi)
        if _geht(pre, mo, m_car, v, mid): lo = mid
        else: hi = mid
    return lo
def dyn():
    from . import dyn12 as DY
    km = kopfmasse(); m_eff = sum(km.values()); wm = wagenmasse(); m_car = sum(wm.values()); com = np.array([40.0, 0.0, 140.0]); t0 = time.time()
    zonen = {"Mitte (R 105)": DY.grid(105.0), "R 175": DY.grid(175.0), "ganz (R 210)": DY.grid(210.0)}; pre = {k: _vor(v, m_eff, com) for k, v in zonen.items()}
    out = dict(masse_kopf_kg=round(m_eff, 3), masse_wagen_kg=round(m_car, 3), masse_kopf_v12_kg=round(sum(kopfmasse_v12().values()), 3), scheibe="AT3, 22 Zaehne, 66 mm je Umdrehung", U=U_BUS, sicherheit=SF,
               rotor_am_riemen_kg=round((480e-7 + J_ZUS) / R_P ** 2, 3))
    out["uebersetzung"] = {k: round(float(max(np.abs(s["q1"]).max() for s in pre[k])), 2) for k in pre}                       # Wagentempo / Kopftempo, groesster Wert
    out["uebersetzung_mittel"] = {k: round(float(np.mean([np.abs(s["q1"]).max(axis=1).mean() for s in pre[k]])), 2) for k in pre}
    out["stabkraft"] = dict(ruhe_N=round(max(s["stab_g"] for s in pre["ganz (R 210)"]), 1), je_ms2_N=round(max(s["stab_a"] for s in pre["ganz (R 210)"]), 2))
    # Eigenfrequenz aus der Riemensteifigkeit (Kopf + Wagen auf 3 Riemen)
    fs = []
    for s in pre["ganz (R 210)"]:
        kc = np.array([EA_BELT / (max(Z_DRIVE - q, 30.0) * 1e-3) + EA_BELT / (max(q - Z_IDLER, 30.0) * 1e-3 + (Z_DRIVE - Z_IDLER) * 1e-3) for q in s["zc"]]); K = s["J3"].T @ np.diag(kc) @ s["J3"]; Mm = m_eff * np.eye(3) + s["J3"].T @ (m_car * np.eye(3)) @ s["J3"]
        fs.append(math.sqrt(np.linalg.eigvals(np.linalg.solve(Mm, K)).real.min()) / (2 * math.pi))
    out["eigenfrequenz_Hz"] = dict(min=round(min(fs), 1), max=round(max(fs), 1), mitte_z0=round(fs[0], 1))
    tab = []
    for nm, mo in MOTORS.items():
        nc = U_BUS / (2 * mo["L"] * mo["I"] * 200.0); row = dict(motor=nm, n_eck_rps=round(nc, 1), v_wagen_eck=round(nc * 2 * math.pi * R_PUL))
        for zn in pre:
            row[f"a_max {zn}"] = round(_amax(pre[zn], mo, m_car), -2)
            for a in (10000.0, 20000.0, 30000.0, 50000.0): row[f"v {zn} a{a / 1000:.0f}"] = round(_vmax(pre[zn], mo, m_car, a), -1)
        tab.append(row); print(row, round(time.time() - t0), "s", flush=True)
    out["motoren"] = tab
    mo = MOTORS["NEMA 23 Closed Loop, 76 mm, 5,0 A (23HS30-5004D-E1000)"]; out["punkt"] = {}
    for v, a in ((800.0, 20000.0), (1000.0, 20000.0), (1000.0, 30000.0), (500.0, 30000.0)):
        for zn in pre:
            w, fm, nm_ = _geht(pre[zn], mo, m_car, v, a, detail=True); out["punkt"][f"{v:.0f} mm/s, {a / 1000:.0f} m/s2, {zn}"] = dict(auslastung=round(w / SF, 2), riemenkraft_N=round(fm), drehzahl_rps=round(nm_, 1), v_wagen=round(nm_ * 2 * math.pi * R_PUL))
    d = json.load(open(JS)); d["dyn"] = out; json.dump(d, open(JS, "w"), indent=1, ensure_ascii=False); print(json.dumps({k: v for k, v in out.items() if k != "motoren"}, indent=1, ensure_ascii=False)); return out
if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "grund"
    if cmd == "grund": print("XS", XS, "YK", round(YK, 1), "XB", XB, "YBP", YBP, "Winkel", round(math.degrees(math.atan2(XS - XB, YBP - YK)), 1), "Umriss", np.round(np.array(OUTLINE), 1).tolist())
    elif cmd == "bau": bau("--step" in sys.argv)
    elif cmd == "pruef": pruef()
    elif cmd == "wand": wand()
    elif cmd == "turm": turm()
    elif cmd == "gewicht": gewicht()
    elif cmd == "export": export()
    elif cmd == "dyn": dyn()
