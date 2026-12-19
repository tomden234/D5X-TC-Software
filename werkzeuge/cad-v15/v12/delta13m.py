"""D5X-TC Studie v13m - klassischer Delta mit FESTEM Bett (kein Hub, keine Neigung), Kopf neigt nicht: Nachrechnung der vereinfachten Studie v13k (delta13k) an einem CAD-Modell.
3 Wagen (je 2 Schienen MGN15, 2 Riemen, 1 NEMA 23 Closed Loop auf einer Welle), 6 Arme mit Gelenkkoepfen igubal KCRM-06 an beiden Enden, Kopf / INDX / Docks aus dem Modell v12,
Dockseite und Frontwand um DX nach innen.  Huellmodell: Hauptkoerper massgenau, ohne Schrauben und Kleinteile.
   python3 -m v12.delta13m kin | bau | pruef | alles"""
import os, sys, math, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from v5.kin5 import Hexa
from v5 import study5 as S
from . import frame12 as F, norm12 as N, head12 as H, bed12 as B, klein13k as Q, gelenk13c as GC
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
M = Q.M; OUT = F.OUT; RZ = H.RZ; EZ = np.array([0, 0, 1.0]); JS = os.path.join(OUT, "delta13m.json")
# ---------------------------------------------------------------- Parameter
RT = 390.0                       # Turmradius (Anschraubebene der Schienen bei RT - 20)
C_OFF, P_ARM = 110.0, 40.0       # Wagengelenke 110 vor dem Turmursprung, +-40 neben der Turmmitte
RE = 60.0                        # Kreis der Kopfgelenke
CX = float(os.environ.get("D13M_CX", "60"))       # Mitte der Kopfgelenke hinter der Duese (v5 +x = Welt +y)
H_J = H.Z_PT + 20.0              # Gelenkebene ueber der Duese: Gelenkplatte wie v12 (Oberseite 171), Gabel 20 hoch -> 191
TH = 68.0                        # groesster Armwinkel gegen die Senkrechte
DX = 30.0                        # Dockreihe + Frontwand nach innen
Z_PR = 500.0; R_PR = 210.0       # Druckraum D 420 x 500
ZB_TOP = -60.0                   # Oberseite Bodenplatte (festes Bett: Platte, Heizung, Daemmung, 3 Stuetzen)
CAL = 12.0                       # Weg ueber der hoechsten Arbeitslage (Referenzfahrt)
def u3(a): return np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
def kopf(cx=None, re=RE):
    cx = CX if cx is None else cx; Bj = []
    for phi in M.TOW_ANG:
        u = u3(phi); t = np.array([-u[1], u[0], 0.0])
        for s in (-1, 1): Bj.append(np.array([cx, 0.0, 0.0]) + re * u + s * P_ARM * t)
    return np.array(Bj)[:, :2]
def lagen(fein=False):
    """Pflichtlagen (v5-Rahmen): Druckzylinder und alle Docklagen (um DX nach innen).  -> [(tcp, art)]"""
    P = []
    zs = np.arange(0.0, Z_PR + 0.1, 25.0 if fein else 125.0); rs = (0.0, 60.0, 105.0, 140.0, 175.0, 190.0, 200.0, 210.0) if fein else (0.0, 105.0, 175.0, 210.0)
    for z in zs:
        for r in rs:
            for ia in range(24 if r else 1): a = 2 * math.pi * ia / 24; P.append((np.array([r * math.cos(a), r * math.sin(a), float(z)]), "druck"))
    for p, R in Q.DOCK: P.append((p + np.array([DX, 0.0, 0.0]), "dock"))
    return P
def hexa(L=None, cx=None):
    Bj = kopf(cx); h0 = Hexa(tow=M.TOW_ANG, center=(0.0, 0.0), L=900.0, r_car=RT - C_OFF, p_car=P_ARM, h=H_J, B=Bj)
    if L is None:
        dm = max(float(np.linalg.norm(h0.P[:, :2] - (p[:2] + Bj), axis=1).max()) for p, _ in lagen())
        L = math.ceil(dm / math.sin(math.radians(TH)) / 10.0) * 10.0
    return Hexa(tow=M.TOW_ANG, center=(0.0, 0.0), L=L, r_car=RT - C_OFF, p_car=P_ARM, h=H_J, B=Bj)
def bolzen(hx, n=4000):
    """Bolzenachse je Turm (beide Arme und beide Enden gleich, Kopf dreht nicht): kleinster groesster Kippwinkel des Gelenkkopfs ueber alle Pflichtlagen.
    Kippwinkel = Winkel zwischen Arm und der Ebene senkrecht zum Bolzen."""
    V = [[] for _ in range(3)]; art = []
    for p, k in lagen(True):
        q = hx.ik(tuple(p)); art.append(k)
        for j in range(6): v = q["top"][j] - q["Bw"][j]; V[j // 2].append(v / np.linalg.norm(v))
    out = []; art = np.repeat(np.array(art), 2)
    for i in range(3):
        U = np.array(V[i]); u = u3(M.TOW_ANG[i]); t = np.array([-u[1], u[0], 0.0]); best = None
        bw = None
        for dz in np.arange(-45.0, 45.1, 1.0):              # Bolzen um die Hochachse gedreht (dz) und aus der Waagrechten geneigt (dn)
            for dn in np.arange(-25.0, 25.1, 1.0):
                a = math.cos(math.radians(dn)) * (math.cos(math.radians(dz)) * t + math.sin(math.radians(dz)) * u) + math.sin(math.radians(dn)) * EZ
                b = np.degrees(np.arcsin(np.abs(U @ a))); mx = float(b.max())
                if best is None or mx < best[0]: best = (mx, dz, dn, a, float(b[art == "druck"].max()), float(b[art == "dock"].max()))
                if dn == 0.0 and (bw is None or mx < bw[0]): bw = (mx, dz, a, float(b[art == "druck"].max()), float(b[art == "dock"].max()))
        b0 = np.degrees(np.arcsin(np.abs(U @ t)))
        out.append(dict(turm="ABC"[i], kipp_frei=round(best[0], 1), dreh_frei=best[1], neig_frei=best[2], kipp=round(bw[0], 1), dreh=bw[1], achse=[float(x) for x in bw[2]], kipp_druck=round(bw[3], 1), kipp_dock=round(bw[4], 1),
                        kipp_tangential=round(float(b0.max()), 1)))
    return out
def kin(cx=None):
    hx = hexa(cx=cx); zc = []; th = []; ra = []
    for p, k in lagen(True):
        q = hx.ik(tuple(p)); zc.append(q["zc"]); th.append(np.max(q["theta"])); ra.append(max(float((q["Bw"][:, :2] @ u3(a)[:2]).max()) for a in M.TOW_ANG))
    zc = np.array(zc); A2, B2, R2 = S.static_env(0); sh = np.array([DX, 0.0, 0.0]); A2 = A2 + sh; B2 = B2 + sh; mn = 9e9
    for p, k in lagen(True):
        if k != "druck": continue
        kk = hx.ik(tuple(p)); A1, B1, R1 = S.moving_env(kk, tuple(p), np.eye(3)); mn = min(mn, float((S.segs_dist(A1, B1, A2, B2) - R1[:, None] - R2[None, :]).min()))
    return dict(cx=CX if cx is None else cx, L=hx.L, zc_min=round(float(zc.min()), 1), zc_max=round(float(zc.max()), 1), theta_max=round(float(max(th)), 1), kopfgelenk_r_max=round(max(ra), 1), turm_frei=round(RT - max(ra), 1),
                luft_kapsel=round(mn, 1), bolzen=bolzen(hx))
# ================================================================ CAD-Huellmodell
TANG = dict(A=210.0, B=330.0, C=90.0)                 # Welt: Front bei -y, Turm C hinten
def tframe(n): u = F.U3(TANG[n]); return np.column_stack([np.array([-u[1], u[0], 0.0]), -u, EZ]), RT * u
def tw(n, p): R, t = tframe(n); return R @ np.asarray(p, float) + t
def _kin():
    d = json.load(open(JS)) if os.path.exists(JS) else {}
    if d.get("kin", {}).get("cx") != CX or d["kin"].get("RT") != RT or d["kin"].get("H_J") != H_J:
        k = kin(); k.update(RT=RT, H_J=H_J, DX=DX); d = dict(kin=k); json.dump(d, open(JS, "w"), indent=1)
    return d["kin"]
KIN = _kin(); L_ARM = KIN["L"]; ZC_LO = math.floor(KIN["zc_min"]); ZC_HI = math.ceil(KIN["zc_max"]) + CAL
AX = {b["turm"]: RZ @ np.array(b["achse"]) for b in KIN["bolzen"]}          # Bolzenachse je Turm (Welt), waagrecht
# ---- Hoehen
T_BP, T_TP = 10.0, 6.0
Z_FLOOR = ZB_TOP - T_BP; Z_BASE = Z_FLOOR - 80.0; Z_CAST = Z_BASE - 65.0
Z_DRIVE = ZC_HI + 92.0 + 7.5                       # Wellenmitte: NEMA 23 (57) statt NEMA 17 (42) -> 7,5 hoeher, Unterkante Motor wie v12 ueber dem Wagen
Z_TOPP = math.ceil(Z_DRIVE + 28.6 + 8.85)          # Unterseite Kopfplatte
Z_IDLER = ZC_LO - 60.0
RAIL_L = 920.0; RAIL_Z0 = ZC_LO - 45.0; RAIL_X = 25.0     # Schiene 15,6 unter dem tiefsten und 27,6 ueber dem hoechsten Wagenende
RINGS = (500.0, Z_TOPP - 341.0); Z_HOLM = 805.0
Y_SH, PUL_X, R_PUL = 20.0, 66.0, 10.25             # Antriebswelle (Turm lokal) quer vor der Turmflaeche, oberhalb der Schienenenden; Scheiben bei x +-66 -> beide Riemen NEBEN dem Turm (y 9 ... 32)
Y_MOT, X_ST, R_ST = 62.0, 51.0, 14.3               # Motor parallel vor dem Turmkopf (im Kopfraum ueber der Kammerdecke), Zwischenriemen bei x 51, Scheiben 30 Zaehne GT3
# ---- Grundriss: Front um DX nach innen, Rueckwand 67 hinter Turm C, Seitenwand im gleichen Winkel und Abstand zu den Tuermen A / B wie v12
YFP = F.YFP + DX; YBP = RT + (F.YBP - F.TOW_R0)
def _grundriss():
    a, b, d = F.side_line(1.0); n = np.array([d[1], -d[0], 0.0]); d0 = float((F.tw("B", (0, 0, 0)) - a) @ n); cB = tw("B", (0, 0, 0))
    xf = cB[0] - (d0 - (cB[1] - YFP - 20.0) * n[1]) / n[0]; xb = xf - math.tan(math.radians(F.SA)) * (YBP - YFP - 40.0); return float(xf), float(xb), d0
XF, XB, D_SEITE = _grundriss()
POSTS = dict(VR=(XF, YFP), VL=(-XF, YFP), HR=(XB, YBP), HL=(-XB, YBP))
OUTLINE = [(XF + 20, YFP - 20), (XF + 20, YFP + 20), (XB + 20, YBP - 20), (XB + 20, YBP + 20), (-XB - 20, YBP + 20), (-XB - 20, YBP - 20), (-XF - 20, YFP + 20), (-XF - 20, YFP - 20)]
def side_line(sg):
    a = np.array([sg * XF, YFP + 20.0, 0.0]); b = np.array([sg * XB, YBP - 20.0, 0.0]); d = (b - a) / np.linalg.norm(b - a); return a, b, d
_c = {}
# ---------------------------------------------------------------- Einzelteile (Huellkoerper nach Katalogmass; ANGENOMMENE Masse sind genannt)
def gelenkkopf():
    """igubal KCRM-06 (Masse ANGENOMMEN nach Katalogreihe K: Kopf D 20 x 7, Kalotte D 15 x 9, Bohrung 6, Schaft SW 11, Gelenkmitte - Schaftende 30).  Lokal: Bolzen x, Schaft +z."""
    if "gk" not in _c: _c["gk"] = fuse(cyl((-3.5, 0, 0), (3.5, 0, 0), 10.0), cyl((-4.5, 0, 0), (4.5, 0, 0), 6.0), cyl((0, 0, 8), (0, 0, 30), 5.5)).cut(cyl((-8, 0, 0), (8, 0, 0), 3.0))
    return _c["gk"]
def arm():
    """Arm: 2 Gelenkkoepfe, Kontermuttern M6, CFK-Rohr 10 x 6 (Gewindestifte M6 eingeklebt).  Lokal: Kopfgelenk im Ursprung, Wagengelenk bei z = L, Bolzen x."""
    if "arm" not in _c:
        g = gelenkkopf(); L = L_ARM
        _c["arm"] = fuse(g, g.mirror("XY").moved(loc(t=(0, 0, L))), cyl((0, 0, 30), (0, 0, 35), 5.5), cyl((0, 0, L - 35), (0, 0, L - 30), 5.5), cyl((0, 0, 35), (0, 0, L - 35), 5.0))
    return _c["arm"]
def gabel():
    """Gabel (gedruckt, an Wagen bzw. Gelenkplatte angeformt) mit Zylinderstift 6 x 32 und 2 Distanzkegeln.  Lokal: Bolzen x, Gelenkmitte im Ursprung, Fuss bei z -20 ... -13,5, Arm nach +z."""
    if "gab" not in _c:
        f = box(-15.5, 15.5, -9, 9, -20, -13.5)
        for sg in (-1, 1): f = fuse(f, box(sg * 9.5, sg * 15.5, -9, 9, -20, 0), cyl((sg * 9.5, 0, 0), (sg * 15.5, 0, 0), 9.0), cyl((sg * 4.6, 0, 0), (sg * 9.5, 0, 0), 4.5))
        _c["gab"] = f.cut(cyl((-17, 0, 0), (17, 0, 0), 3.0)); _c["stift"] = cyl((-16, 0, 0), (16, 0, 0), 3.0)
    return _c["gab"]
def wagen():
    """Delta-Wagen (gedruckt PA-CF oder Platte + Druckteil), Turm lokal, Wagenmitte z = 0: Platte 156 x 70 x 8 auf 2 x MGN15H, 2 Riemenklemmen hinter der Platte am vorderen Riementrum,
    Ausleger zu den 2 Gabeln bei (+-40, 110, 0) - Gabeln haengen unter dem Ausleger."""
    if "wag" not in _c:
        f = fuse(box(-78, 78, 36, 44, -32, 38), box(-30, 30, 44, 100, 20, 34), box(-60, 60, 96, 124, 20, 34), cq.Workplane("YZ").polyline([(44, 20), (44, -30), (88, 20)]).close().extrude(4.0, both=True).val())
        for s in (-1, 1): f = fuse(f, box(s * 58, s * 74, 24, 36, -14, 14))        # Riemenklemme am vorderen Trum (y 30,3 ... 31,1)
        _c["wag"] = f
    return _c["wag"]
def pulley8():
    """Zahnriemenscheibe AT3, 22 Zaehne, Riemen 10, Bohrung 8, Nabe D 16 x 7.  Lokal: Achse z, Riemenmitte z = 0, Nabe nach +z."""
    if "p8" not in _c: _c["p8"] = fuse(cyl((0, 0, -6.75), (0, 0, -5.55), 12.5), cyl((0, 0, -5.55), (0, 0, 5.55), R_PUL), cyl((0, 0, 5.55), (0, 0, 6.75), 12.5), cyl((0, 0, 6.75), (0, 0, 13.75), 8.0)).cut(cyl((0, 0, -8), (0, 0, 15), 4.0))
    return _c["p8"]
def kfl08():
    """Flanschlager KFL08 (Welle 8, Flansch 48 x 27 x 4, Gehaeuse D 27, Breite 12).  Lokal: Welle z, Flanschanlage z = 0, Gehaeuse nach +z, Flansch laengs y."""
    if "kfl" not in _c: _c["kfl"] = fuse(box(-13.5, 13.5, -24, 24, 0, 4), cyl((0, 0, 0), (0, 0, 12.0), 13.5)).cut(cyl((0, 0, -1), (0, 0, 13), 4.0))
    return _c["kfl"]
def nema23(length=76.0, enc=22.0):
    """NEMA 23 Closed Loop (56,4 x 56,4 x 76, Zentrierbund 38,1 x 1,6, Welle 8 x 21, Geberhaube D 48 x 22) - Katalogmasse.  Lokal: Flansch z = 0, Welle +z."""
    if "n23" not in _c:
        b = cq.Workplane("XY").rect(56.4, 56.4).extrude(-length).edges("|Z").chamfer(5.0).val()
        _c["n23"] = fuse(b, cyl((0, 0, 0), (0, 0, 1.6), 19.05), cyl((0, 0, 0), (0, 0, 21.0), 4.0), cyl((0, 0, -length - enc), (0, 0, -length), 24.0), box(-10, 10, -36, -28, -length + 4, -length + 24))
    return _c["n23"]
def konsole_antrieb():
    """Antriebskonsole (gedruckt oder Blech) am Turmkopf: Boden unter Welle und Motor, 2 Wangen fuer die Flanschlager, Schlitze fuer die Riemen, 2 Flansche an den Turmseiten.
    Turm lokal, Wellenmitte z = 0.  Zur Seitenwand hin (Tuerme A / B) reicht sie nur bis x 94 / y >= 2."""
    f = box(-94, 94, 22, 96, -40, -32)
    for s in (-1, 1): f = fuse(f, box(s * 40, s * 94, 2, 22, -40, -32), box(s * 81, s * 86, 2, 46, -32, 26), box(s * 40, s * 46, -28, 12, -90, -32))
    for s in (-1, 1): f = cut(f, box(s * 59, s * 73, 6, 35, -41, -14), cyl((s * 80, Y_SH, 0), (s * 87, Y_SH, 0), 6.0))
    return f
def motorwinkel():
    """Motorwinkel NEMA 23 (Kaufteil, Stahl 3) auf der Antriebskonsole.  Turm lokal, Wellenmitte z = 0, Motorflansch bei x = 38."""
    return fuse(box(38, 41, Y_MOT - 30, Y_MOT + 30, -32, 30), box(-10, 38, Y_MOT - 30, Y_MOT + 30, -32, -29)).cut(cyl((37, Y_MOT, 0), (42, Y_MOT, 0), 19.5))
def spanner(s):
    """Riemenspanner (gedruckt) NEBEN dem Turm: Flansch an der Turmseite, Gabel um die Umlenkrolle (Achse quer), Spannschraube von unten.  Turm lokal, Rollenmitte z = 0."""
    f = fuse(box(s * 40, s * 46, -28, 12, -50, 40), box(s * 46, s * 78, 6, 34, -38, -30), box(s * 54, s * 58.5, 6, 34, -38, 14), box(s * 73.5, s * 78, 6, 34, -38, 14), box(s * 46, s * 54, -10, 12, -38, -30))
    return f.cut(cyl((s * 53, Y_SH, 0), (s * 79, Y_SH, 0), 2.5))
def platte():
    """Gelenkplatte (Kopf-System, v5): Huelle um die 6 Gabelfuesse, Fenster 40 x 28 fuer INDX / CPAP wie v12, Schlitz nach vorn fuer den Fuehrungsbogen."""
    if "pl" not in _c:
        Bj = kopf(); pts = []
        for j in range(6):
            a = RZ.T @ AX["ABC"[j // 2]]; w = np.array([-a[1], a[0]])
            for su in (-16.5, 16.5):
                for sv in (-10.0, 10.0): pts.append(Bj[j] + su * a[:2] + sv * w)
        p = prism(F.hull2(pts), H.Z_PB, H.Z_PT)
        _c["pl"] = cut(p, box(16, 56, -14, 14, H.Z_PB - 1, H.Z_PT + 1), box(-150, -12, -8, 8, H.Z_PB - 1, H.Z_PT + 1))
    return _c["pl"]
def rohr(pts, r):
    s = None
    for a, b in zip(pts[:-1], pts[1:]):
        if np.linalg.norm(np.asarray(b) - np.asarray(a)) < 1e-6: continue
        c = cyl(a, b, r).fuse(H.ball(r, b)); s = c if s is None else s.fuse(c)
    return s
# ---------------------------------------------------------------- Aufbau
def fest():
    """Alle festen Teile (Welt)."""
    A = F.Asm(); zb, zt = Z_BASE, Z_TOPP
    PK = dict(src="Kaufteil"); DR = dict(mat="PA-CF gedruckt", src="Druckteil")
    # ---- Rahmen
    for k, (x, y) in POSTS.items():
        F.prof(A, f"Pfosten_{k}", "40x40L", (x, y, zb), (x, y, zt), (1, 0, 0))
        A.at(f"Lenkrolle_{k}", "Rahmen", N.caster(), (x, y, zb), EZ, (0, 1, 0) if x > 0 else (0, -1, 0), col="motor", bez="Lenkrolle 50, Bauhoehe 65")
        A.screw(f"Schraube_Kopfplatte_Pfosten_{k}", "M12", 25, (x, y, zt + T_TP), EZ)
    for nm, y, xh in (("vorn", YFP, XF), ("hinten", YBP, XB)):
        for nn, kind, zc in (("Grundrahmen", "40x80L", zb + 40), ("Kopfrahmen", "40x80L", zt - 40), ("Ring_500" if nm == "hinten" else "Tuersturz_500", "40x40L", RINGS[0]), (f"Ring_{RINGS[1]:.0f}", "40x40L", RINGS[1])):
            F.prof(A, f"{nn}_{nm}", kind, (-xh + 20, y, zc), (xh - 20, y, zc), EZ)
    F.prof(A, "Traegerholm_Spuleneinheit_805", "40x40L", (-XF + 20, YFP, Z_HOLM), (XF - 20, YFP, Z_HOLM), EZ)
    for sg in (-1, 1):
        a, b, d = side_line(sg); sd = "LR"[sg > 0]
        for nn, kind, zc in (("Grundrahmen", "40x80L", zb + 40), ("Kopfrahmen", "40x80L", zt - 40), ("Ring_500", "40x40L", RINGS[0]), (f"Ring_{RINGS[1]:.0f}", "40x40L", RINGS[1])):
            F.prof(A, f"{nn}_Seite_{sd}", kind, a + d * 8.0 + EZ * zc, b - d * 8.0 + EZ * zc, EZ)
    A.add("Bodenplatte", "Platten", prism(OUTLINE, Z_FLOOR, Z_FLOOR + T_BP), col="plate", bez="Bodenplatte 10"); A.add("Kopfplatte", "Platten", prism(OUTLINE, zt, zt + T_TP), col="plate", bez="Kopfplatte 6")
    # ---- Innenhaut (Grenze des Innenraums: Innenflaechen der Profile), nur fuer die Pruefung
    h0, h1 = ZB_TOP, ZC_HI + 44.0
    for sg in (-1, 1):
        a, b, d = side_line(sg); n = np.array([d[1], -d[0], 0.0]) * sg; R, t = frame(a - n * sg * 0.0 + np.array([-sg * 20.0 / abs(n[0]) * 0 , 0, 0]), EZ, d)
        o = a - sg * np.array([20.0 / abs(d[1]), 0, 0]); R, t = frame(o, EZ, d)
        A.add(f"Innenhaut_Seite_{'LR'[sg > 0]}", "Huelle", box(0, np.linalg.norm(b - a), -1.0, 0.0, h0, h1) if sg < 0 else box(0, np.linalg.norm(b - a), 0.0, 1.0, h0, h1), R, t, col="sheet", alpha=0.25, bez="Innenhaut (Grenze Innenraum)")
    A.add("Innenhaut_hinten", "Huelle", box(-XB + 20, XB - 20, YBP - 20, YBP - 19, h0, h1), col="sheet", alpha=0.25); A.add("Innenhaut_vorn", "Huelle", box(-XF + 20, XF - 20, YFP + 19, YFP + 20, h0, h1), col="sheet", alpha=0.25)
    A.add("Kammerdecke", "Huelle", prism([(x * 0.92, y * 0.92 if y < 0 else y * 0.92) for x, y in OUTLINE], ZC_HI + 44.0, ZC_HI + 76.0), col="sheet", alpha=0.25, bez="Kammerdecke mit Daemmung 32 (wie v12: 44 ueber der hoechsten Wagenmitte)")
    # ---- Tuerme, Schienen, Antrieb
    Rq = np.array([[0, -1.0, 0], [1.0, 0, 0], [0, 0, 1.0]])
    for n in "ABC":
        R, t = tframe(n); ex, ey = R[:, 0], R[:, 1]
        F.prof(A, f"Turm_{n}", "40x80L", tw(n, (0, -F.TOW_SH, ZB_TOP)), tw(n, (0, -F.TOW_SH, zt)), ex, grp="Tuerme")
        A.add(f"Schienentraeger_{n}", "Tuerme", box(-40, 40, 12, 20, RAIL_Z0 - 10, RAIL_Z0 + RAIL_L + 2), R, t, col="cncr", key="car", bez="Schienentraeger Flach 80 x 8")
        for s in (-1, 1):
            sd = "12"[s > 0]
            A.add(f"Schiene_{n}{sd}", "Tuerme", N.rail(RAIL_L, 20.0), R, tw(n, (s * RAIL_X, 20, RAIL_Z0)), col="rail", bez=f"Profilschiene MGNR15, L = {RAIL_L:.0f}", norm="HIWIN MGNR15R920HM", **PK)
            A.at(f"Scheibe_22Z_{n}{sd}", "Antrieb", pulley8(), tw(n, (s * PUL_X, Y_SH, Z_DRIVE)), s * ex, ey, col="steel", bez="Zahnriemenscheibe AT3, 22 Zaehne, Riemen 10, Bohrung 8", **PK)
            A.at(f"Flanschlager_{n}{sd}", "Antrieb", kfl08(), tw(n, (s * 86.0, Y_SH, Z_DRIVE)), s * ex, ey, col="rail", bez="Flanschlager KFL08", **PK)
            A.at(f"Umlenkrolle_{n}{sd}", "Antrieb", N.idler_at3(), tw(n, (s * PUL_X, Y_SH, Z_IDLER)), ex, ey, col="steel", bez="Umlenkrolle AT3, 22 Zaehne, 2 x MR105", **PK)
            A.add(f"Riemenspanner_{n}{sd}", "Antrieb", spanner(s), R, tw(n, (0, 0, Z_IDLER)), col="druck", key=("sp", s), bez="Riemenspanner", **DR)
            A.add(f"Zahnriemen_{n}{sd}", "Antrieb", N.belt_loop(Z_DRIVE - Z_IDLER, R_PUL, 10.0, 0.8), R @ Rq, tw(n, (s * PUL_X, Y_SH, Z_IDLER)), col="belt", bez="Zahnriemen AT3, 10 breit", **PK)
        A.add(f"Antriebskonsole_{n}", "Antrieb", konsole_antrieb(), R, tw(n, (0, 0, Z_DRIVE)), col="druck", key="kons_a", bez="Antriebskonsole", **DR)
        A.at(f"Welle_{n}", "Antrieb", cyl((0, 0, -96.0), (0, 0, 96.0), 4.0), tw(n, (0, Y_SH, Z_DRIVE)), ex, ey, col="steel", bez="Welle 8 h6 x 192", **PK)
        A.at(f"Motor_{n}", "Antrieb", nema23(), tw(n, (38.0, Y_MOT, Z_DRIVE)), ex, EZ, col="motor", bez="Schrittmotor NEMA 23 Closed Loop, 76 lang, mit Geber", **PK)
        A.add(f"Motorwinkel_{n}", "Antrieb", motorwinkel(), R, tw(n, (0, 0, Z_DRIVE)), col="steel", key="mw", bez="Motorwinkel NEMA 23", **PK)
        for nm_, yy in (("Motor", Y_MOT), ("Welle", Y_SH)): A.at(f"Zwischenscheibe_{nm_}_{n}", "Antrieb", cyl((0, 0, -7.0), (0, 0, 7.0), 16.0).cut(cyl((0, 0, -8), (0, 0, 8), 4.0)), tw(n, (X_ST, yy, Z_DRIVE)), ex, ey, col="steel", bez="Zahnriemenscheibe GT3, 30 Zaehne, Riemen 9, Bohrung 8", **PK)
        A.add(f"Zwischenriemen_{n}", "Antrieb", N.belt_loop(Y_MOT - Y_SH, R_ST, 9.0, 1.4), R @ np.array([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]]), tw(n, (X_ST, Y_SH, Z_DRIVE)), col="belt", bez="Zahnriemen GT3 endlos, 9 breit (Motor -> Welle)", **PK)
        for q in (tw(n, (sx * 20.0, -F.TOW_SH, 0.0)) for sx in (-1, 1)): A.screw(f"Schraube_Turm_{n}_oben_{q[0]:.0f}", "M12", 25, (q[0], q[1], zt + T_TP), EZ)
    # ---- festes Bett
    A.add("PEI_Blech", "Bett", cyl((0, 0, -B.T_SH), (0, 0, 0), B.R_PLATE), col="#C9A227", bez="PEI-Federstahlblech D 440")
    A.add("Bettplatte", "Bett", cyl((0, 0, B.Z_P1), (0, 0, B.Z_P0), B.R_PLATE), col="plate", bez="Bettplatte Alu-Guss 8, D 440, Magnete eingelassen")
    A.add("Heizmatte", "Bett", cyl((0, 0, B.Z_P1 - B.T_HEAT), (0, 0, B.Z_P1), B.R_HEAT), col="#D0603A", bez="Silikonheizmatte D 400, 2 Zonen")
    A.add("Daemmung_Bett", "Bett", cyl((0, 0, B.Z_P1 - B.T_HEAT - B.T_INS), (0, 0, B.Z_P1 - B.T_HEAT), B.R_HEAT + 10.0), col="#EEE8D5", bez="Daemmung 6")
    for i, a_ in enumerate((30.0, 150.0, 270.0)):
        c = B.R_SUP * F.U3(a_); A.add(f"Bettstuetze_{i + 1}", "Bett", cyl(c + EZ * ZB_TOP, c + EZ * B.Z_P1, 8.0), col="steel", bez="Bettstuetze: Abstandsbolzen M6 mit Keramik-/PEEK-Scheibe, einstellbar", **PK)
    # ---- Dockseite aus v12, um DX nach innen (mit der Frontwand)
    P7 = H.P7; sh = np.array([0.0, DX, 0.0]); dk = H.indx("dock"); td = H.indx("toold"); fl = H.dock_flange(); bw = H.bow()
    A.add("Dockleiste", "Docks", H.dock_bar(), t=sh, col="cncr", bez="Dockleiste Flach 50 x 10 x 440")
    for sg in (-1, 1): A.add(f"Dockkonsole_{'LR'[sg > 0]}", "Docks", H.konsole(), t=sh + np.array([sg * H.X_KON, 0, 0]), col="cnc", key="kons", bez="Dockkonsole")
    for k in range(P7.N_TOOLS):
        T = np.array([P7.xk(k), P7.Y_ROW, P7.Z_TIP]) + sh; t = T + np.array([0, 0, 29.5])
        A.add(f"Dock_T{k + 1}", "Docks", dk, H.RD, t, col="druck", key="dock", bez="INDX-Dock"); A.parts[-1]["dock"] = k
        A.add(f"Dockflansch_T{k + 1}", "Docks", fl, H.RD, t, col="druck", key="dockfl", bez="Dockflansch"); A.parts[-1]["dock"] = k
        A.add(f"Werkzeug_T{k + 1}", "Docks", td, H.RD, t, col="tool", key="toold", bez="INDX Passive Tool"); A.parts[-1]["slot"] = k
        A.add(f"Fuehrungsbogen_T{k + 1}", "Docks", bw, RZ, T, col="druck", key="bow", bez="Fuehrungsbogen am Werkzeug"); A.parts[-1]["slot"] = k
        X0 = S.parked_tube(7 - k)[1]; A.add(f"Filamentschlauch_T{k + 1}", "Docks", rohr([RZ @ np.asarray(p, float) for p in X0[::2]], S.R_TUBE), t=sh, col="#F5F5F5", bez="PTFE-Schlauch 4 x 2 des geparkten Werkzeugs"); A.parts[-1]["slot"] = k
    # ---- Anbauten als Huellkoerper (Masse und Lage aus dem Modell v12, mit Front / Rueckwand / Kopfplatte verschoben)
    HK = dict(col="#9FB7D1", alpha=0.3, src="Huellkoerper aus v12")
    A.add("Huelle_Kammer_aussen", "Anbauten", prism([(XF + 20, YFP - 22.5), (XB + 20, YBP + 22), (-XB - 20, YBP + 22), (-XF - 20, YFP - 22.5)], Z_FLOOR - 35.0, zt - 45.0).cut(prism([(XF + 2, YFP - 4.5), (XB + 2, YBP + 4), (-XB - 2, YBP + 4), (-XF - 2, YFP - 4.5)], Z_FLOOR - 36.0, zt - 44.0)), bez="Aussenhaut mit Daemmung 18 (buendig mit den Pfosten)", **HK)
    A.add("Huelle_Tueren", "Anbauten", box(-XF - 35, XF + 39, YFP - 64.5, YFP - 22.5, Z_FLOOR - 25.0, 803.0), bez="Tueren mit Griffen und Bedienelementen", **HK)
    A.add("Huelle_Filamentbox", "Anbauten", box(-396, 414, YFP - 272.5, YFP - 22.5, 814.0, 1098.0), bez="Filamentbox (8 Spulen)", **HK)
    A.add("Huelle_Schaltschrank", "Anbauten", box(-202, 202, YBP + 22.0, YBP + 185.0, 126.0, 1112.0), bez="Schaltschrank", **HK)
    A.add("Huelle_Abluft", "Anbauten", box(-312, -8, YBP + 22.0, YBP + 167.0, zt - 305.0, zt - 1.0), bez="Abluft / Filter", **HK)
    return A.parts
def kopfteile():
    """Kopf bei Duese im Ursprung (Welt), ohne Arme: [(name, shape)]."""
    if "kopf" not in _c:
        K = lambda sh, R=None, p=(0, 0, 0): sh.moved(loc(RZ if R is None else RZ @ R, RZ @ np.asarray(p, float))); L = [("Gelenkplatte", K(platte()))]; Bj = kopf()
        for j in range(6):
            R, t = frame(RZ @ np.array([Bj[j][0], Bj[j][1], H_J]), EZ, AX["ABC"[j // 2]]); L.append((f"Gabel_Kopf_{'ABC'[j // 2]}{j % 2 + 1}", gabel().moved(loc(R, t))))
        for nm, sh, _, _ in H.carrier_plates(): L.append((nm, K(sh)))
        hd = H.indx_head12(); L += [("INDX_Smart_Head", K(hd, H.RS, (0, 0, 31.5))), ("CPAP_Kanaele", K(H._c["cpap"], H.RS, (0, 0, 31.5))), ("CPAP_Schlauch_Kopf", K(H.hose())), ("Schlauchhalter_Kopf", K(H.hose_clip())),
                                                   ("Werkzeug_am_Kopf", K(H.indx("toolh"), H.RS, (0, 0, 31.5))), ("Fuehrungsbogen_Kopf", K(H.bow()))]
        _c["kopf"] = L
    return _c["kopf"]
def wagenteile(n):
    """Wagen am Turm n bei Wagenmitte z = 0 (Welt): [(name, shape)]."""
    if ("w", n) not in _c:
        R, t = tframe(n); L = [(f"Wagen_{n}", wagen().moved(loc(R, t)))]
        for s in (-1, 1):
            L.append((f"Fuehrungswagen_{n}{'12'[s > 0]}", N.block().moved(loc(R, tw(n, (s * RAIL_X, 20, 0))))))
            Rg, tg = frame(tw(n, (s * P_ARM, C_OFF, 0)), -EZ, AX[n]); L.append((f"Gabel_Wagen_{n}{'12'[s > 0]}", gabel().moved(loc(Rg, tg))))
        _c[("w", n)] = L
    return _c[("w", n)]
HX = hexa(L_ARM)
def lage(tcp5):
    """Kinematik in Weltkoordinaten: tK, Kopfgelenke, Wagengelenke, Wagenhoehen, Armlagen (R, t)."""
    q = HX.ik(tuple(tcp5)); Bw = (RZ @ q["Bw"].T).T; top = (RZ @ q["top"].T).T; arms = []
    for j in range(6):
        v = (top[j] - Bw[j]) / np.linalg.norm(top[j] - Bw[j]); a = AX["ABC"[j // 2]]; x = a - (a @ v) * v; x /= np.linalg.norm(x); arms.append((np.column_stack([x, np.cross(v, x), v]), Bw[j]))
    return dict(tK=RZ @ np.asarray(tcp5, float), Bw=Bw, top=top, zc=[float(q["zc"][2 * i]) for i in range(3)], arms=arms, theta=float(np.max(q["theta"])))
def beweglich(tcp5):
    """bewegte Teile in der Lage tcp5 (v5-Rahmen): Teileliste wie Asm."""
    A = F.Asm(); g = lage(tcp5)
    for nm, sh in kopfteile(): A.add(nm, "Kopf", sh, t=g["tK"], col="druck" if nm.startswith(("Gabel", "Schlauchh", "Fuehr")) else "#8395A7" if nm.startswith("Gelenkpl") else "cfk" if nm.startswith("Traeger") else "indx" if "INDX" in nm else "tool" if "Werkzeug" in nm else "#F5F5F5", key=nm)
    for i, n in enumerate("ABC"):
        for nm, sh in wagenteile(n): A.add(nm, "Wagen", sh, t=(0, 0, g["zc"][i]), col="rail" if nm.startswith("Fuehr") else "druck", key=nm)
    for j in range(6): A.add(f"Arm_{'ABC'[j // 2]}{j % 2 + 1}", "Arme", arm(), g["arms"][j][0], g["arms"][j][1], col="cfk", key="arm", bez=f"Arm: CFK-Rohr 10 x 6, 2 x igubal KCRM-06, Gelenkmitte - Gelenkmitte {L_ARM:.0f}")
    return A.parts, g
def bbox(P, flt=None):
    b = np.array([[c.xmin, c.ymin, c.zmin, c.xmax, c.ymax, c.zmax] for c in (p["shape"].BoundingBox() for p in P if flt is None or flt(p))]); return b[:, :3].min(0), b[:, 3:].max(0)
def bau(step=True):
    t0 = time.time(); P = fest(); Pm, g = beweglich((0.0, 0.0, 150.0)); P = [p for p in P if p.get("slot") != 3] + Pm; print(len(P), "Teile", round(time.time() - t0, 1), "s", flush=True)
    lo, hi = bbox(P); lo1, hi1 = bbox(P, lambda p: p["grp"] not in ("Anbauten",)); lo2, hi2 = bbox(P, lambda p: p["grp"] in ("Rahmen", "Platten"))
    m = dict(gesamt=[round(float(v)) for v in (hi - lo)], gesamt_x=[round(float(lo[0])), round(float(hi[0]))], gesamt_y=[round(float(lo[1])), round(float(hi[1]))], gesamt_z=[round(float(lo[2])), round(float(hi[2]))],
             ohne_anbauten=[round(float(v)) for v in (hi1 - lo1)], rahmen=[round(float(v)) for v in (hi2 - lo2)], XF=round(XF, 1), XB=round(XB, 1), YFP=YFP, YBP=YBP, Z_TOPP=Z_TOPP, Z_DRIVE=Z_DRIVE, ZC=[ZC_LO, ZC_HI], Z_CAST=Z_CAST,
             schiene=[RAIL_Z0, RAIL_Z0 + RAIL_L], turm_L=Z_TOPP - ZB_TOP)
    d = json.load(open(JS)); d["masse"] = m; json.dump(d, open(JS, "w"), indent=1); print(json.dumps(m), flush=True)
    if step:
        fn = os.path.join(OUT, "D5X-TC_v13m_Delta_festes_Bett_Huellmodell.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v13m_Delta_festes_Bett") / 1e6, 1), "MB", round(time.time() - t0, 1), "s")
    return P
# ---------------------------------------------------------------- Pruefung mit den Koerpern (BRepExtrema), Vorfilter ueber Huellquader
GAP = 10.0; AIR = 8.0; ZEIT = {}
FAM = ("INDX_Smart_Head", "CPAP_Kanaele", "Werkzeug_am_Kopf", "Fuehrungsbogen_Kopf", "Traeger_", "CPAP_Schlauch_Kopf", "Schlauchhalter_Kopf")      # Kopfteile wie v12 (Lage zu den Docks unveraendert)
def _bb(sh): b = sh.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax])
def _gap(a, b): return float(np.linalg.norm(np.maximum(0.0, np.maximum(a[:3] - b[3:], b[:3] - a[3:]))))
def _klasse(nm):
    for k in ("Arm", "Gabel_Kopf", "Gabel_Wagen", "Gelenkplatte", "Fuehrungswagen", "Wagen"):
        if nm.startswith(k): return k
    return "Kopf (INDX, Traeger, Schlauch)"
def _sklasse(p):
    nm = p["name"]
    if p["grp"] == "Docks": return "Docks: " + nm.split("_T")[0]
    if p["grp"] == "Antrieb": return "Antrieb: " + nm.rsplit("_", 1)[0]
    if p["grp"] == "Huelle": return nm if nm == "Kammerdecke" else "Innenhaut"
    return p["grp"]
def posen(dicht=False):
    P = []
    for z in (0.3, 125.0, 250.0, 375.0, 450.0, 500.0):
        P.append(((0.0, 0.0, z), "druck", None))
        for r, na in ((105.0, 8), (210.0, 24)) + (((175.0, 24), (195.0, 24)) if z >= 450.0 else ()):
            for ia in range(na): a = 2 * math.pi * ia / na; P.append(((r * math.cos(a), r * math.sin(a), z), "druck", None))
    for p, R in Q.DOCK:
        k = int(round((175.0 - p[1]) / 50.0)); P.append((tuple(p + np.array([DX, 0, 0])), "dock", k))
        if abs(p[0] + 186.0) < 1: P.append(((-236.0 + DX, p[1], p[2]), "dock", k)); P.append(((-266.0 + DX, p[1], p[2]), "dock", k))
    return P
def pruef(nur=None):
    t0 = time.time(); ST = [p for p in fest() if p["grp"] not in ("Anbauten", "Platten") or p["name"] == "Kopfplatte"]; sb = np.array([_bb(p["shape"]) for p in ST]); sk = [_sklasse(p) for p in ST]
    KT = kopfteile(); kb = np.array([_bb(sh) for _, sh in KT]); WT = {n: wagenteile(n) for n in "ABC"}; wb = {n: np.array([_bb(sh) for _, sh in WT[n]]) for n in "ABC"}; AR = arm(); zz = np.linspace(-10.0, L_ARM + 10.0, 28)
    res = {}; n_ex = 0; PO = posen(); print(len(ST), "feste Teile,", len(PO), "Lagen", flush=True)
    def upd(art, kl, d, txt):
        r = res.setdefault(art, {}).setdefault(kl, dict(min=9e9, bei="", eng=0, kontakt=0)); r["eng"] += d < AIR; r["kontakt"] += d < 0.05
        if d < r["min"]: r["min"] = round(d, 2); r["bei"] = txt
    for ip, (tcp, art, dk) in enumerate(PO):
        if nur and art != nur: continue
        if os.environ.get("D13M_PROF") and ip not in (0, 150, 312): continue
        g = lage(tcp); tK = g["tK"]; sh3 = np.r_[tK, tK]; MV = []; tool = 3 if dk is None else dk
        for (nm, sh), b in zip(KT, kb): MV.append((nm, sh, loc(t=tK), b + sh3, None))
        for i, n in enumerate("ABC"):
            dz = np.array([0, 0, g["zc"][i]] * 2)
            for (nm, sh), b in zip(WT[n], wb[n]):
                if not nm.startswith("Fuehrungswagen"): MV.append((nm, sh, loc(t=(0, 0, g["zc"][i])), b + dz, None))
        for j in range(6):
            R, t = g["arms"][j]; pts = t[None, :] + zz[:, None] * R[:, 2][None, :]; MV.append((f"Arm_{'ABC'[j // 2]}{j % 2 + 1}", AR, loc(R, t), np.r_[pts.min(0) - 10.5, pts.max(0) + 10.5], pts))
        ptxt = f"{art} ({tcp[0]:.0f}, {tcp[1]:.0f}, {tcp[2]:.0f})"
        def near(m, b):      # Vorfilter: Quader-Quader, fuer Arme Punkte auf der Achse gegen den Quader
            if m[4] is None: return _gap(m[3], b)
            d = np.maximum(0.0, np.maximum(b[:3][None, :] - m[4], m[4] - b[3:][None, :])); return float(np.linalg.norm(d, axis=1).min()) - 10.5
        for m in MV:
            nm = m[0]; mk = _klasse(nm); msh = None
            cand = np.where(np.all(sb[:, :3] - GAP <= m[3][3:], axis=1) & np.all(m[3][:3] - GAP <= sb[:, 3:], axis=1))[0]
            for i in cand:
                p = ST[i]; sn = p["name"]
                if p.get("slot") == tool: continue
                if nm.startswith(FAM) and (p["grp"] == "Docks" and art == "dock"): continue
                if nm == "Werkzeug_am_Kopf" and p["grp"] == "Bett": continue
                if nm.startswith("Fuehrungswagen") and sn.startswith(("Schiene", "Schienentraeger")) : continue
                if mk in ("Wagen", "Fuehrungswagen", "Gabel_Wagen") and p["grp"] in ("Tuerme", "Antrieb") and (sn.split("_")[-1][0] == nm.split("_")[-1][0]): continue      # eigener Turm: einmalig in wagen_turm()
                if nm.startswith(FAM) and p["grp"] == "Bett": continue
                if near(m, sb[i]) >= GAP: continue
                if "Seite" in sn:        # schraege Seitenwand: Quader taugt nicht als Vorfilter -> Abstand der Quaderecken zur Wandebene (Profil-Innenflaeche 20 innen von der Mittellinie)
                    sg = 1.0 if sn.endswith("R") else -1.0; a_, b_, d_ = side_line(sg); nn = np.array([d_[1], -d_[0]]) * sg; cs = np.array([(x, y) for x in (m[3][0], m[3][3]) for y in (m[3][1], m[3][4])])
                    if float((-(cs - a_[:2]) @ nn).min()) - 20.0 >= GAP: continue
                if msh is None: msh = m[1].moved(m[2])
                t1 = time.time(); d = GC._dist(msh, p["shape"]); n_ex += 1; upd(art, f"{mk} -> {sk[i]}", d, f"{nm} / {sn} bei {ptxt}"); ZEIT[f"{mk} -> {sk[i]}"] = ZEIT.get(f"{mk} -> {sk[i]}", 0.0) + time.time() - t1
        for a_ in range(len(MV)):                          # bewegt gegen bewegt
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
                t1 = time.time(); d = GC._dist(ma[1].moved(ma[2]), mb[1].moved(mb[2])); n_ex += 1; ZEIT["Arm-bewegt " + _klasse(mb[0])] = ZEIT.get("Arm-bewegt " + _klasse(mb[0]), 0.0) + time.time() - t1; upd(art, f"Arm -> {_klasse(mb[0])} (bewegt)", d, f"{ma[0]} / {mb[0]} bei {ptxt}")
        if ip % 20 == 0 or os.environ.get("D13M_PROF"): print(ip, ptxt, n_ex, "Abstaende", round(time.time() - t0), "s", {k: round(v, 1) for k, v in sorted(ZEIT.items(), key=lambda kv: -kv[1])[:6]}, flush=True)
    # Kopf in sich: neue Teile (Platte, Gabeln) gegen die Teile aus v12 - Durchdringung in mm3
    kin_ = {}
    for a_, (na, sa) in enumerate(KT):
        if not na.startswith(("Gelenkplatte", "Gabel_Kopf")): continue
        for b_, (nb, sb_) in enumerate(KT):
            if nb.startswith("Gabel_Kopf") and (na.startswith("Gelenkplatte") or b_ <= a_): continue
            if nb == na or _gap(kb[a_], kb[b_]) > 3.0: continue
            v = GC._vol(sa, sb_); d = GC._dist(sa, sb_); kin_[f"{na} / {nb}"] = dict(abstand=round(d, 2), durchdringung_mm3=round(v, 1))
    d = json.load(open(JS)); d["pruefung"] = res; d["kopf_intern"] = kin_; d["pruefung_info"] = dict(lagen=len(PO), abstaende=n_ex, vorfilter=GAP, sekunden=round(time.time() - t0)); json.dump(d, open(JS, "w"), indent=1)
    for art in res:
        print("==", art)
        for k, r in sorted(res[art].items(), key=lambda kv: kv[1]["min"]): print(f"  {r['min']:7.2f}  {k:55s} eng {r['eng']:3d} Kontakt {r['kontakt']:3d}  {r['bei']}")
    print("Kopf intern:"); [print("  ", k, v) for k, v in kin_.items()]
    return res
def wagen_turm():
    """Wagen (ohne Fuehrungswagen) gegen die Teile des eigenen Turms in der tiefsten und der hoechsten Lage - einmalig, Turm A (B gespiegelt, C gleich bis auf die Motorseite)."""
    ST = [p for p in fest() if p["grp"] in ("Tuerme", "Antrieb") and p["name"].split("_")[-1][0] in "AC" and not p["name"].startswith(("Schiene_", "Zahnriemen"))]; out = {}
    for n in "AC":
        for zc in (ZC_LO, ZC_HI):
            for nm, sh in wagenteile(n):
                if nm.startswith("Fuehrungswagen"): continue
                m = sh.moved(loc(t=(0, 0, zc))); bm = _bb(m)
                for p in ST:
                    if p["name"].split("_")[-1][0] != n or _gap(bm, _bb(p["shape"])) > 40.0: continue
                    d = GC._dist(m, p["shape"]); k = f"{_klasse(nm)} -> {_sklasse(p)}"
                    if k not in out or d < out[k][0]: out[k] = (round(d, 2), f"{nm} / {p['name']} bei Wagenmitte {zc:.0f}")
    d = json.load(open(JS)); d["wagen_turm"] = out; json.dump(d, open(JS, "w"), indent=1)
    for k, v in sorted(out.items(), key=lambda kv: kv[1][0]): print(f"  {v[0]:7.2f}  {k:45s} {v[1]}")
    return out
def turmluft():
    """Kopf dicht vor einem Turm (hinterer Rand bzw. aeussere Docks): Platte, Gabeln und Arme gegen alles Feste an den Tuermen - ohne Vorfilter."""
    ST = [p for p in fest() if p["grp"] in ("Tuerme", "Antrieb")]; sb = [_bb(p["shape"]) for p in ST]; best = (9e9, ""); n = 0; t0 = time.time()
    PO = [(210.0 * math.cos(math.radians(a)), 210.0 * math.sin(math.radians(a)), z) for a in (0.0, 7.5, 15.0, 22.5, 30.0, 120.0, 105.0, 135.0) for z in (0.3, 120.0, 170.0, 220.0, 500.0)] + [tuple(p + np.array([DX, 0, 0])) for p, R in Q.DOCK if abs(abs(p[1]) - 175.0) < 1]
    for tcp in PO:
        Pm, g = beweglich(tcp)
        for m in Pm:
            if not m["name"].startswith(("Gelenkplatte", "Gabel_Kopf", "Arm")): continue
            bm = _bb(m["shape"])
            for p, b in zip(ST, sb):
                if _gap(bm, b) > 45.0: continue
                d = GC._dist(m["shape"], p["shape"]); n += 1
                if d < best[0]: best = (d, f"{m['name']} / {p['name']} bei Duese ({tcp[0]:.0f}, {tcp[1]:.0f}, {tcp[2]:.0f})")
    d = json.load(open(JS)); d["turmluft"] = dict(min=round(best[0], 2), bei=best[1], lagen=len(PO), abstaende=n); json.dump(d, open(JS, "w"), indent=1); print(d["turmluft"], round(time.time() - t0), "s"); return d["turmluft"]
if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "kin"
    if cmd == "kin":
        for cx in (45.0, 60.0): print(json.dumps(kin(cx), indent=None))
    elif cmd == "bau": bau("--step" in sys.argv)
    elif cmd == "pruef": pruef(sys.argv[2] if len(sys.argv) > 2 else None)
    elif cmd == "wagen": wagen_turm()
    elif cmd == "turmluft": turmluft()
