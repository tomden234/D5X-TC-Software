"""D5X-TC v12 - Baugruppe 4b: Kammer (Innenbleche, Daemmung, Aussenbleche, Decke, Bodendaemmung), Tuer und Zugriffsklappe.   D5X_VAR=v12 python3 -m v12.chamber12 [--step]
Wandaufbau 44: Innenblech 2 (auf den Innenflaechen der Profile), Profil / Daemmung 40, Aussenblech 2.  Wand lokal: u entlang der Wand, z, w nach aussen (w = 0 Kammer-Innenflaeche).
Front: Tuer -290 ... 480, Zugriffsklappe 520 ... 785, Spuleneinheit 825 ... 1060 (BG 3), darueber festes Feld."""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F
from .norm12 import loc, frame, box, cyl, prism, cut, fuse
from .frame12 import Asm, EZ, hole, COL, OUT
from v7 import machine7 as P7

T_I = T_O = 2.0; WD = 40.0                                   # Innenblech, Aussenblech, Profil / Daemmung
Z_FL = F.Z_FLOOR + F.T_BP                                    # OK Bodenplatte -290
Z_CE = P7.Z_CEIL                                             # UK Decke 1343
Z_TS = F.Z_TOPP - 60.0                                       # untere Innen- / Aussennut des Kopfrahmens 1361
Z_BS = F.Z_BASE + 60.0                                       # obere Nut des Grundrahmens -320
Z_IT = Z_TS + 14.0                                           # Oberkante der Wandbleche 1375
_a, _b, _d = F.side_line(1.0); _nr = np.array([_d[1], -_d[0]]); D_S = float(_nr @ _a[:2]) - 20.0 - T_I      # Innenflaeche exakt 2 vor den Seitenprofilen (361,8; Studie v7: 362)
_xs = lambda y: (D_S - _nr[1] * y) / _nr[0]
FR, RR = np.array([_xs(P7.Y_F), P7.Y_F]), np.array([_xs(P7.R_C), P7.R_C]); RL, FL = RR * (-1, 1), FR * (-1, 1)
HI = [FR, RR, RL, FL]
WALL = {}
for _k, (_a, _b) in dict(R=(FR, RR), H=(RR, RL), L=(RL, FL), V=(FL, FR)).items():
    _L = float(np.linalg.norm(_b - _a)); _t = (_b - _a) / _L
    WALL[_k] = dict(o=np.array([_a[0], _a[1], 0.0]), t=np.array([_t[0], _t[1], 0.0]), n=np.array([_t[1], -_t[0], 0.0]), L=_L)
    WALL[_k]["R"] = np.column_stack([WALL[_k]["t"], EZ, WALL[_k]["n"]])
def wl(k, u, z, w=0.0): W = WALL[k]; return W["o"] + W["t"] * u + W["n"] * w + EZ * z
def wu(k, p): W = WALL[k]; return float((np.asarray(p, float)[:2] - W["o"][:2]) @ W["t"][:2])
def member(k):
    """u-Bereich des gerade geschnittenen Seitenprofils (875) an der Wand R / L."""
    a, b, d = F.side_line(1.0 if k == "R" else -1.0); e = (np.linalg.norm(b - a) - F.L_SIDE) / 2; us = sorted((wu(k, a), wu(k, b))); return us[0] + e, us[1] - e
SIDE_U = (120.0, 330.0, 545.0, 755.0)                        # Schrauben entlang der Seitenprofile (ab Profilanfang)
REAR_X = (-230.0, -100.0, 100.0, 230.0); FRONT_X = (-400.0, -150.0, 150.0, 400.0)
def wall_u(k):
    if k in "RL": m0, m1 = member(k); return [m0 + s for s in SIDE_U]
    return [wu(k, (x, 0)) for x in (REAR_X if k == "H" else FRONT_X)]
TOWN = dict(R="B", L="A")
def anchor_u(k): return wu(k, F.tw(TOWN[k], (0, -F.TOW_SH, 0)))                   # Fusspunkt des Turms auf der Seitenwand (Turmankerplatte +-65)
def drive_u(k): return wu(k, F.bed_drive(TOWN[k])[0])
SIDE_CLEAR = os.environ.get("D5X_SIDE", "klar") != "zu"       # Variante A (Standard): Seiten unter Ring 500 als klare Doppelscheibe; Variante B (D5X_SIDE=zu): Blech + Daemmung
HU = WALL["H"]["L"] / 2                                       # Mitte der Rueckwand (Wand lokal u; Welt x = HU - u)
U_DUCT, Z_DUCT, D_DUCT = HU + 160.0, 1250.0, 82.0            # v12: Abluftdurchbruch in der RUECKWAND (Welt x -160), fuer den Filter (BG 4c)
CAM = dict(K1=("H", HU - 150.0, 900.0, 45.0), K2=("R", -WALL["R"]["o"][1] / WALL["R"]["t"][1], 650.0, 60.0))      # Kameratasche: Wand, u, z, Neigung nach unten
SHAFT = (HU - 122.0, HU - 86.0, 30.0)                         # Kabelschacht innen an der Rueckwand (Welt x 86 ... 122): u0, u1, Tiefe in die Kammer (BG 5)
CABW = (HU - 124.0, HU - 84.0, 200.0, 240.0)                  # Wanddurchfuehrung Schaltschrank -> Kabelschacht (u0, u1, z0, z1)
SH_Z = (Z_FL + 6.0, 250.0)                                    # Kabelschacht unten: Boden ... ueber die Wanddurchfuehrung (Bett, Bettantrieb, Kammerheizer, Fuehler unten)
SH_SCR = [(HU - 81.0, z) for z in (-230.0, 0.0, 230.0)] + [(HU - 127.0, z) for z in (-60.0, 100.0, 230.0)]      # Einnietmuttern M4 im Innenblech hinten
UPW = (HU - 132.0, HU - 92.0, 1285.0, 1335.0)                 # obere Wanddurchfuehrung: Aussenkanal (Schrank -> oben) -> Haube innen -> Kopfraum
HOOD = (HU - 134.0, HU - 91.0, 1277.0, 30.0)                  # Haube innen unter der Decke: u0, u1, z0, Tiefe
HOOD_SCR = [(HU - 139.0, 1300.0), (HU - 86.0, 1300.0)]
ODUCT = (HU - 142.0, HU - 82.0, 40.0)                         # Aussenkanal auf der Rueckwand ueber dem Schaltschrank: u0, u1, Tiefe
OD_SCR = [(u, z) for u in (HU - 147.0, HU - 77.0) for z in (1150.0, 1300.0)]                                      # Einnietmuttern M5 im Aussenblech hinten
CORN = (414.0, 450.0, 985.0, 30.0)                            # Eckkanal vorn rechts innen (Welt x0, x1, z0, Tiefe): Spuleneinheit / Display / Not-Halt -> Kopfraum
CORN_SCR = (409.0, (1020.0, 1150.0, 1300.0))                  # Einnietmuttern M4 in den Innenblechen vorn
ESTOP = (436.0, 900.0)                                        # Not-Halt im Fuellfeld vorn rechts (Welt x, z)
UMB = (0.0, 110.0, 40.0)                                      # Deckendurchfuehrung der Kopfversorgung: x, y, Lochkreisradius der 4 Einnietmuttern M4
FSLOT = (90.0, 118.0, 420.0, 440.0)                           # Schlitz in der Bodenplatte unter dem Kabelschacht (Welt x0, x1, y0, y1)
HEAT_U = (HU - 190.0, HU + 190.0)                             # Kammerheizer an der Rueckwand
WIN_Z = (Z_FL + 40.0, F.RINGS[0] - 40.0)                      # klare Felder der Seitenwaende
DISP = (331.0, 202.0, 15.0, 1221.0)                           # Display 13,3 Zoll: Breite, Hoehe, Tiefe (ANNAHME - am Datenblatt pruefen), Mitte z
def win_u(k): m0, m1 = member(k); return m0 + 80.0, m1 - 80.0
FLG = 15.0                                                   # Bodenlasche der Innenbleche
EB_U = (HU - 170.0, HU + 170.0)                              # Befestigung Schaltschrank an der Rueckwand (Ringe 500 / 1080): M8 durch das Aussenblech (BG 4c)
def floor_tabs(k):
    """u-Abschnitte der Bodenlasche (frei von Turm / Bettantrieb) und die M4-Positionen darin."""
    L = WALL[k]["L"]
    if k == "H": seg = [(8.0, wu("H", (62, 0))), (wu("H", (-62, 0)), L - 8.0)]; us = [60.0, 150.0, L - 150.0, L - 60.0]
    else:
        a0, a1 = (2.0, L - 30.0) if k == "R" else (30.0, L - 2.0); seg = [(a0, a1)]                 # v12: Bettantrieb steht 98 vor der Wand - Lasche laeuft durch
        us = [u for u in (80.0, 250.0, 420.0, 590.0, 760.0) if a0 + 10 < u < a1 - 10]
    return seg, us
def floor_holes():
    """Gewinde M4 in der Bodenplatte (Welt-xy) fuer die Bodenlaschen der Innenbleche - von frame12.build() gelesen (Stand C der Platte)."""
    return [tuple(wl(k, u, 0.0, -FLG / 2)[:2]) for k in "RHL" for u in floor_tabs(k)[1]]
COL.update(inner="#DADDE2", outer="#B9C0C8", wool="#E3D9A6", foam="#3B3B3F", pane="#BFE3F0", seal="#1E1E1E", hinge="#7F8A96", mag="#9C9C9C")
_c = {}
def _holes(f, k, us, zs, w0, d=5.5):
    for u in us:
        for z in zs: f = f.cut(cyl((u, z, w0 - 3), (u, z, w0 + 5), d / 2))
    return f
def innenblech(k):
    """Innenblech 2 (Wand lokal).  R / L: Seitenwand mit Schlitz fuer die Turmankerplatten, Bodenlasche; H: Rueckwand mit Schlitzen fuer die Turmanker C."""
    if ("i", k) not in _c:
        L = WALL[k]["L"]; u0, u1 = dict(R=(0.5, L - 8.0), L=(8.0, L - 0.5), H=(3.0, L - 3.0))[k]
        f = box(u0, u1, Z_FL, Z_IT, 0, T_I)
        for a, b in floor_tabs(k)[0]: f = f.fuse(box(a, b, Z_FL, Z_FL + T_I, -FLG, 0))
        f = f.clean()
        for u in floor_tabs(k)[1]: f = f.cut(cyl((u, Z_FL - 1, -FLG / 2), (u, Z_FL + 5, -FLG / 2), 2.25))
        f = _holes(f, k, wall_u(k), (F.RINGS[0], F.RINGS[1], Z_TS), 0)
        for zr in F.RINGS:
            if k == "H": f = f.cut(box(L / 2 - 42, L / 2 + 42, zr + 19, zr + 27, -1, 3))
            else:
                c = anchor_u(k); f = f.cut(box(c - 72, c + 72, zr + 19, zr + 33, -1, 3)); e0, e1 = (u1 - 28.0, u1 + 1.0) if k == "R" else (u0 - 1.0, u0 + 28.0)
                f = f.cut(box(e0, e1, zr - 62, zr + 62, -1, 3))                                    # frei von Laschen / Rippen der Eckverbinder 40 am hinteren Pfosten
        if k == "H":
            f = f.cut(cyl((U_DUCT, Z_DUCT, -1), (U_DUCT, Z_DUCT, 3), D_DUCT / 2)).cut(box(CABW[0] + 2, CABW[1] - 2, CABW[2] + 2, CABW[3] - 2, -1, 3))
            f = f.cut(box(UPW[0] + 2, UPW[1] - 2, UPW[2] + 2, UPW[3] - 2, -1, 3)).cut(box(HU - FSLOT[1] - 2, HU - FSLOT[0] + 2, Z_FL - 1, Z_FL + 3, -FLG - 1, -0.01))
            for (u, z) in SH_SCR + HOOD_SCR: f = f.cut(cyl((u, z, -1), (u, z, 3), 3.0))
            for uh in HEAT_U:
                for du in (-55.0, 55.0):
                    for z in (-125.0, -235.0): f = f.cut(cyl((uh + du, z, -1), (uh + du, z, 3), 2.25))
        for nm, (kk, uc, zc, pit) in CAM.items():
            if kk == k: f = f.cut(box(uc - 31.5, uc + 31.5, zc - 11, zc + 31.5, -1, 3))
        if k in "RL" and SIDE_CLEAR: a, b = win_u(k); f = f.cut(cq.Workplane("XY").add(box(a, b, WIN_Z[0], WIN_Z[1], -1, 3)).edges("|Z").fillet(20.0).val())
        _c[("i", k)] = f
    return _c[("i", k)]
def aussenblech(k):
    """Aussenblech 2 (Wand lokal, w 42 ... 44): R / L mit Eckausschnitten fuer die Aussenlaschen der Eckverbinder 80; H ueber die Pfosten."""
    if ("o", k) not in _c:
        L = WALL[k]["L"]; w0 = T_I + WD
        if k == "H": f = box(-40.0, L + 40.0, Z_BS - 15, Z_IT + 1, w0, w0 + T_O)
        else:
            m0, m1 = member(k); f = box(m0 + 16, m1 - 16, Z_BS - 15, Z_IT + 1, w0, w0 + T_O)
            for a, b in ((m0, m0 + 56), (m1 - 56, m1)): f = cut(f, box(a, b, Z_BS - 16, F.Z_FLOOR + 2, w0 - 1, w0 + 3), box(a, b, F.Z_TOPP - 82, Z_IT + 2, w0 - 1, w0 + 3))
        f = _holes(f, k, wall_u(k), (Z_BS, F.RINGS[0], F.RINGS[1], Z_TS), w0)
        if k == "H": f = _holes(f.cut(cyl((U_DUCT, Z_DUCT, w0 - 1), (U_DUCT, Z_DUCT, w0 + 3), D_DUCT / 2)), k, EB_U, F.RINGS, w0, 9.0).cut(box(CABW[0], CABW[1], CABW[2], CABW[3], w0 - 1, w0 + 3))
        if k == "H":
            f = f.cut(box(UPW[0], UPW[1], UPW[2], UPW[3], w0 - 1, w0 + 3))
            for (u, z) in OD_SCR: f = f.cut(cyl((u, z, w0 - 1), (u, z, w0 + 3), 3.5))
        for nm, (kk, uc, zc, pit) in CAM.items():
            if kk == k:
                f = f.cut(box(uc - 31, uc + 31, zc - 31, zc + 31, w0 - 1, w0 + 3))
                if nm == "K2": f = _holes(f, k, (uc - 38, uc + 38), (zc - 38, zc + 38), w0, 5.0)
        if k in "RL" and SIDE_CLEAR: a, b = win_u(k); f = f.cut(cq.Workplane("XY").add(box(a, b, WIN_Z[0], WIN_Z[1], w0 - 1, w0 + 3)).edges("|Z").fillet(20.0).val())
        _c[("o", k)] = f
    return _c[("o", k)]
FIELDS = ((Z_FL, F.RINGS[0] - 20.0), (F.RINGS[0] + 20.0, F.RINGS[1] - 20.0), (F.RINGS[1] + 20.0, F.Z_TOPP - 80.0))
def daemmplatte(k, i):
    """Daemmplatte 40 (Steinwolle) im Feld i der Wand k (Wand lokal, w 2 ... 42), Ausschnitte fuer Winkel, Turmanker, Abluft."""
    z0, z1 = FIELDS[i]; L = WALL[k]["L"]; w0, w1 = T_I + 0.5, T_I + WD - 0.5; z0 += 12.0 if i == 0 else 0.0      # Feld 1: ueber den Schraubenkoepfen der Bodenplatte
    if k == "H":
        xa, xb = wu("H", (F.XB - 21, 0)), wu("H", (-F.XB + 21, 0)); f = box(xa, xb, z0 + 0.5, z1 - 0.5, w0, w1)
        for a, b in ((xa - 1, xa + 46), (xb - 46, xb + 1)):
            f = f.cut(box(a, b, z1 - 46, z1 + 1, 0, 50))
            if i == 0: f = f.cut(box(a, b, z0 - 1, z0 + 24, 0, 50))
        if i > 0: f = f.cut(box(L / 2 - 46, L / 2 + 46, z0 - 1, z0 + 22, 0, 50))
    else:
        m0, m1 = member(k); f = box(m0 + 60, m1 - 60, z0 + 0.5, z1 - 0.5, w0, w1)
        if i > 0: c = anchor_u(k); f = f.cut(box(c - 76, c + 76, z0 - 1, z0 + 22, 0, 50))
    if k == "H" and i == 2: f = f.cut(cyl((U_DUCT, Z_DUCT, 0), (U_DUCT, Z_DUCT, 50), D_DUCT / 2 + 1))
    if k == "H" and i == 0: f = f.cut(box(CABW[0] - 1, CABW[1] + 1, CABW[2] - 1, CABW[3] + 1, 0, 50))
    if k == "H" and i == 2: f = f.cut(box(UPW[0] - 1, UPW[1] + 1, UPW[2] - 1, UPW[3] + 1, 0, 50))
    if k == "H":                                                                                   # Taschen fuer die Einnietmuttern der Kabelkanaele (BG 5)
        for (u, z) in SH_SCR + HOOD_SCR:
            if z0 < z < z1: f = f.cut(cyl((u, z, 0), (u, z, 16), 5.5))
        for (u, z) in OD_SCR:
            if z0 < z < z1: f = f.cut(cyl((u, z, 26), (u, z, 50), 6.5))
    for nm, (kk, uc, zc, pit) in CAM.items():
        if kk == k and z0 < zc < z1: f = f.cut(box(uc - 44, uc + 44, zc - 44, zc + 44, 0, 50))
    return f
def scheibe_seite(k, inner):
    """klare Scheibe im unteren Feld der Seitenwand (Variante A): innen PC 4 hinter dem Innenblech (w 2 ... 6), aussen PC 5 hinter dem Aussenblech (w 37 ... 42); 15 Ueberdeckung, eingeklebt."""
    a, b = win_u(k); w0, w1 = (T_I, T_I + 4.0) if inner else (T_I + WD - 5.0, T_I + WD)
    return cq.Workplane("XY").add(box(a - 15, b + 15, WIN_Z[0] - 15, WIN_Z[1] + 15, w0, w1)).edges("|Z").fillet(8.0).val()
def kamera_teile(pitch):
    """Kameratasche (Wand lokal: x = u, y = z, z = w; Ursprung = Innenflaeche der Wand in Kamerahoehe, +w nach aussen, Kammer bei w < 0):
    Erker aus Alublech 1,5 (24 in die Kammer, Fensterflaeche 45 Grad nach unten), Sichtscheibe Borosilikat 30 x 30 x 2 innen eingeklebt, Taschenrohr 60 x 60 x 1,5 durch die Wand,
    Kamerahalter (gedruckt, 4 Einschmelzgewinde M2) und Kamera (Platine 25 x 24, Objektiv 9,5).  -> dict Name -> Koerper"""
    key = ("cam", pitch)
    if key not in _c:
        ex = np.array([1.0, 0, 0]); a = np.array([0.0, -math.sin(math.radians(45.0)), -math.cos(math.radians(45.0))]); R = np.column_stack([ex, np.cross(a, ex), a]); gc = np.array([0.0, 0.0, -12.0])
        erker = cq.Workplane("YZ").polyline([(32.0, 0.0), (32.0, -24.0), (12.0, -24.0), (-12.0, 0.0)]).close().extrude(32.0, both=True).val()
        erker = erker.cut(cq.Workplane("YZ").polyline([(30.5, 1.0), (30.5, -22.5), (12.6, -22.5), (-9.9, 0.0), (-9.9, 1.0)]).close().extrude(30.5, both=True).val())
        erker = erker.cut(box(-13, 13, -13, 13, -3, 3).moved(loc(R, gc))).fuse(box(-42, 42, -20, 40, -1.5, 0.0).cut(box(-30.5, 30.5, -9.9, 30.5, -2, 1))).clean()
        for su in (-20.0, 20.0): erker = erker.cut(cyl((su, 29.0, -8.0), (su, 33.0, -8.0), 1.7))
        glas = box(-15, 15, -15, 15, -3.5, -1.5).moved(loc(R, gc))
        rohr = box(-30, 30, -30, 30, T_I, T_I + WD).cut(box(-28.5, 28.5, -28.5, 28.5, T_I - 1, T_I + WD + 1))
        pr = math.radians(pitch); ax = np.array([0.0, -math.sin(pr), -math.cos(pr)]); Rc = np.column_stack([ex, np.cross(ax, ex), ax]); L0 = gc - ax * 6.0
        HP = [(dx, dy) for dx in (-10.5, 10.5) for dy in (-2.5, 10.0)]
        cam = cut(fuse(box(-12.5, 12.5, -12.0, 12.0, -10.7, -9.5), box(-4.3, 4.3, -4.3, 4.3, -9.5, 0.0), cyl((0, 0, -3.0), (0, 0, 0.0), 3.5)), *[cyl((dx, dy, -11), (dx, dy, -9), 1.1) for dx, dy in HP]).moved(loc(Rc, L0))
        hal = cut(box(-14, 14, -18.0, 13.0, -14.2, -10.7), box(-9, 9, 8, 14, -15, -10), *[cyl((dx, dy, -15), (dx, dy, -10.2), 1.6) for dx, dy in HP]).moved(loc(Rc, L0))
        hal = hal.fuse(box(-28.5, 28.5, 24.0, 30.5, -14.0, -2.0)).clean()                         # Kopfleiste unter dem Erkerdach: 2 Einschmelzgewinde M3 (Bohrung 4,0 x 6)
        for su in (-20.0, 20.0): hal = hal.cut(cyl((su, 23.5, -8.0), (su, 31.0, -8.0), 2.0))
        _c[key] = dict(erker=erker, glas=glas, rohr=rohr, cam=cam, hal=hal, scr=[(Rc @ np.array([dx, dy, -9.5]) + L0, -Rc[:, 2]) for dx, dy in HP])
    return _c[key]
# ---------------------------------------------------------------- Front
XI = 463.0; X_UNIT = 392.0                                   # Innenbleche vorn bis x +-463; Fuellfelder neben der Spuleneinheit ab x 392
def vx(x): return wu("V", (x, 0))
def _cu(x0, x1): return sorted((vx(x0), vx(x1)))
def front_innen():
    f = _holes(box(vx(-XI), vx(XI), F.RINGS[1] - 18, Z_IT, 0, T_I), "V", wall_u("V"), (F.RINGS[1], Z_TS), 0); a, b = _cu(422, 446)
    return _holes(f.cut(box(a, b, 1290, 1330, -1, 3)), "V", (vx(CORN_SCR[0]),), CORN_SCR[1][1:], 0, 6.0)             # Displayleitungen in den Eckkanal; 2 Einnietmuttern M4
def front_aussen():
    w0 = T_I + WD; f = _holes(box(vx(-505), vx(505), F.RINGS[1] + 22, Z_IT + 1, w0, w0 + T_O), "V", wall_u("V"), (Z_TS,), w0)
    dw, dh, dt, dz = DISP; f = f.cut(box(vx(-dw / 2 - 2.5), vx(dw / 2 + 2.5), dz - dh / 2 - 2.5, dz + dh / 2 + 2.5, w0 - 1, w0 + 3))
    f = _holes(f, "V", (vx(-dw / 2 - 9), vx(dw / 2 + 9)), (dz - dh / 2 - 9, dz + dh / 2 + 9), w0, 6.0)             # 4 Einnietmuttern M4 fuer den Displayrahmen
    return _holes(f, "V", (vx(-F.XF), vx(F.XF)), FT_Z, w0)
def display_traeger():
    """Displaytraeger (Alu 2, Wanne mit Blendrahmen, Wand lokal): Boden w 29 ... 31, Raender bis zur Front, Blendrahmen 16 breit vor dem Aussenblech (w 44 ... 46), 4 x Senkung M4,
    Boden mit 4 x D 4,5 auf 100 x 100 (VESA, M4 in das Display) und Kabelausschnitt 60 x 25."""
    dw, dh, dt, dz = DISP; w0 = T_I + WD + T_O; a, b = vx(-dw / 2 - 2.0), vx(dw / 2 + 2.0); c, e = dz - dh / 2 - 2.0, dz + dh / 2 + 2.0
    f = fuse(box(a, b, c, e, w0 - 15.0, w0 + 2.0).cut(box(a + 2, b - 2, c + 2, e - 2, w0 - 13.0, w0 + 3)), box(a - 16, b + 16, c - 16, e + 16, w0, w0 + 2.0).cut(box(a + 2, b - 2, c + 2, e - 2, w0 - 1, w0 + 3)))
    um = (a + b) / 2
    for du in (-50.0, 50.0):
        for dzz in (-50.0, 50.0): f = f.cut(cyl((um + du, dz + dzz, w0 - 16), (um + du, dz + dzz, w0 - 12), 2.25))
    f = f.cut(box(um - 30, um + 30, e - 40, e - 15, w0 - 16, w0 - 12))
    for uu in (a - 7, b + 7):
        for zz in (c - 7, e + 7): f = f.cut(cyl((uu, zz, w0 - 1), (uu, zz, w0 + 3), 2.25))
    return f
FT_Z = (1150.0, 1290.0); FILL_X = (410.0, 450.0); FILL_Z = (850.0, 1040.0)
def fuell_innen(sx):
    a, b = sorted((vx(sx * X_UNIT), vx(sx * XI))); f = _holes(box(a, b, F.Z_HOLM - 18, F.RINGS[1] - 19, 0, T_I), "V", [vx(sx * x) for x in FILL_X], (F.Z_HOLM,), 0)
    if sx > 0: c, d = _cu(422, 446); f = _holes(f.cut(box(c, d, 995, 1035, -1, 3)), "V", (vx(CORN_SCR[0]),), CORN_SCR[1][:1], 0, 6.0)      # Leitungen der Spuleneinheit in den Eckkanal
    return f
def fuell_aussen(sx):
    w0 = T_I + WD; a, b = sorted((vx(sx * X_UNIT), vx(sx * 505))); f = _holes(box(a, b, F.Z_HOLM + 1, F.RINGS[1] + 20, w0, w0 + T_O), "V", (vx(sx * F.XF),), FILL_Z, w0)
    if sx > 0: f = f.cut(cyl((vx(ESTOP[0]), ESTOP[1], w0 - 1), (vx(ESTOP[0]), ESTOP[1], w0 + 3), 11.15))                                # Not-Halt D 22,3
    return f
def fuell_daemm(sx):
    a, b = sorted((vx(sx * (X_UNIT + 1)), vx(sx * 466))); f = box(a, b, F.Z_HOLM + 20.5, F.RINGS[1] - 20.5, T_I + 0.5, T_I + WD - 0.5)
    c, d = sorted((vx(sx * 420), vx(sx * 470))); f = f.cut(box(c, d, F.RINGS[1] - 66, F.RINGS[1], 0, 50))
    if sx > 0: c, d = _cu(393, 456); f = f.cut(box(c, d, 850, 1045, 0, 50))                              # Kabelraum: Verschraubungen der Spuleneinheit, Not-Halt, Durchbruch zum Eckkanal
    return f
def front_daemm():
    f = box(vx(-466), vx(466), FIELDS[2][0] + 0.5, FIELDS[2][1] - 0.5, T_I + 0.5, T_I + WD - 0.5)
    dw, dh, dt, dz = DISP; f = f.cut(box(vx(-dw / 2 - 20), vx(dw / 2 + 20), dz - dh / 2 - 20, dz + dh / 2 + 20, T_I + WD + T_O - 16.0, 60)).cut(box(vx(-62), vx(62), dz - 62, dz + 62, T_I + 18.0, 60)).cut(box(vx(-34), vx(34), dz + dh / 2 - 44, FIELDS[2][1] + 1, T_I + 12.0, 60))
    for a, b in ((vx(-470), vx(-420)), (vx(420), vx(470))): f = f.cut(box(a, b, FIELDS[2][1] - 46, FIELDS[2][1] + 1, 0, 50))
    a, b = _cu(0, 452); f = f.cut(box(a, b, 1286, 1334, 0, 50))                                          # Kabelweg Display -> Eckkanal
    f = f.cut(cyl((vx(CORN_SCR[0]), CORN_SCR[1][1], 0), (vx(CORN_SCR[0]), CORN_SCR[1][1], 16), 5.5))
    return f
# ---------------------------------------------------------------- Decke / Boden
def tower_cut(n, x, y0, y1, z0, z1, belts=True):
    R, t = F.tower_frame(n); f = box(-x, x, y0, y1, z0, z1)
    if belts:
        for s in (-1, 1): f = f.fuse(box(s * 53, s * 80, F.BELT_Y - 8, F.BELT_Y + 8, z0, z1))          # Riemen AT3 auf 22 Zaehnen: Straenge bei x 55 / 77
    return f.moved(loc(R, t))
def decke():
    """Deckenblech 2 als Wanne: Boden auf z 1343, Raender 30 nach oben (an den Wandblechen, gemeinsame Schrauben M5 in der Nut 1361), Durchbrueche fuer Tuerme und Riemen."""
    if "de" not in _c:
        f = prism(HI, Z_CE, Z_CE + T_I)
        for k in "RHLV":
            W = WALL[k]; g = _holes(box(3.0, W["L"] - 3.0, Z_CE, Z_IT, -T_I, 0), k, wall_u(k), (Z_TS,), -T_I); f = f.fuse(g.moved(loc(W["R"], W["o"])))
        f = f.clean()
        for n in F.TOW: f = f.cut(tower_cut(n, 58.0, -30.0, 23.0, Z_CE - 5, Z_CE + 10))
        f = f.cut(box(UPW[0], UPW[1], Z_CE - 5, Z_CE + 10, -HOOD[3] + 2, -3.0).moved(loc(WALL["H"]["R"], WALL["H"]["o"])))                      # Haube hinten (BG 5) in den Kopfraum
        a, b = _cu(CORN[0] + 2, CORN[1] - 2); f = f.cut(box(a, b, Z_CE - 5, Z_CE + 10, -CORN[3] + 2, -3.0).moved(loc(WALL["V"]["R"], WALL["V"]["o"])))      # Eckkanal vorn rechts in den Kopfraum
        for i in range(4): q = math.radians(45 + 90 * i); f = f.cut(cyl((UMB[0] + UMB[2] * math.cos(q), UMB[1] + UMB[2] * math.sin(q), Z_CE - 5), (UMB[0] + UMB[2] * math.cos(q), UMB[1] + UMB[2] * math.sin(q), Z_CE + 10), 3.0))
        f = f.cut(cyl((0, 110.0, Z_CE - 5), (0, 110.0, Z_CE + 10), 30.0))                                                                              # Versorgung zum Kopf: CPAP-Schlauch + Kabel (Tuelle D 60)
        _c["de"] = f
    return _c["de"]
def decke_daemm():
    f = prism([(p[0] - np.sign(p[0]) * 10, p[1] - np.sign(p[1]) * 8) for p in HI], Z_CE + T_I, Z_CE + T_I + 19.0)
    for n in F.TOW: f = f.cut(tower_cut(n, 98.0, -60.0, 75.0, Z_CE - 5, Z_CE + 40, belts=False))
    f = f.cut(box(UPW[0] - 3, UPW[1] + 3, Z_CE - 5, Z_CE + 40, -HOOD[3] - 3, 5.0).moved(loc(WALL["H"]["R"], WALL["H"]["o"]))).cut(cyl((0, 110.0, Z_CE - 5), (0, 110.0, Z_CE + 40), 48.0))
    a, b = _cu(CORN[0] - 3, CORN[1] + 6); f = f.cut(box(a, b, Z_CE - 5, Z_CE + 40, -CORN[3] - 3, 5.0).moved(loc(WALL["V"]["R"], WALL["V"]["o"])))
    return f
def boden_daemm():
    f = prism([(p[0] - np.sign(p[0]) * 6, p[1] + (4 if p[1] < 0 else -1)) for p in HI], F.Z_FLOOR - 19.0, F.Z_FLOOR)
    for n in F.TOW:
        c = F.bed_drive(n)[0]; f = f.cut(cyl((c[0], c[1], -400), (c[0], c[1], -250), 50.0))
        for q in F.tower_holes(n): f = f.cut(cyl((q[0], q[1], -400), (q[0], q[1], -250), 17.0))
    return f.cut(box(FSLOT[0] - 3, FSLOT[1] + 3, FSLOT[2] - 3, FSLOT[3] + 3, -400, -250))
# ---------------------------------------------------------------- Tuer / Klappe
Y_FF = F.YFP - 20.0                                          # Rahmenfront -463,5
T_SEAL, T_PANE = 2.0, 6.0; Y_PI = Y_FF - T_SEAL; Y_PO = Y_PI - T_PANE      # Scheibe -471,5 ... -465,5
PX0, PX1 = -505.0, 526.0
LEAF = dict(Tuer=(-325.0, 499.0, (-150.0, 350.0), 100.0, (-250.0, 420.0)), Klappe=(501.0, 803.0, (570.0, 735.0), 652.0, (540.0, 765.0)))      # z0, z1, Scharniere, Griff, Magnete
XH, YH = -512.0, Y_PI - 5.0                                  # Scharnierachse
X_GR, X_MG = 440.0, 516.0
def scheibe(nm):
    z0, z1, zh, zg, zm = LEAF[nm]; f = cq.Workplane("XY").add(box(PX0, PX1, Y_PO, Y_PI, z0, z1)).edges("|Y").fillet(8.0).val()
    for z in zh:
        for dz in (-18.0, 18.0): f = cut(f, hole((-490, Y_PI, z + dz), (0, 1, 0), 5.5, 10), F.csk((-490, Y_PI, z + dz), (0, 1, 0), 5.5, 10.4))
    for dz in (-48.0, 48.0): f = cut(f, hole((X_GR, Y_PI, zg + dz), (0, 1, 0), 4.5, 10), F.csk((X_GR, Y_PI, zg + dz), (0, 1, 0), 4.5, 8.4))
    return f
def dichtung(nm):
    z0, z1 = dict(Tuer=(Z_FL - 22.0, F.RINGS[0] - 8.0), Klappe=(F.RINGS[0] + 8.0, F.Z_HOLM - 8.0))[nm]
    return box(-479, 479, Y_PI, Y_FF, z0, z1).cut(box(-469, 469, Y_PI - 1, Y_FF + 1, z0 + 10, z1 - 10))
def scharnier_a():
    """Scharnierhaelfte am Pfosten (lokal: Achse im Ursprung entlang z): Platte auf der Pfostenaussenflaeche x = -507, 2 x M8 in die Nut, Auge unten."""
    f = fuse(box(-511 - XH, -507 - XH, Y_FF - YH, Y_FF + 40 - YH, -30, 30), box(-511 - XH, -507 - XH, -1.0, Y_FF - YH, -30, -1), cyl((0, 0, -30), (0, 0, -1), 5.0))
    f = f.cut(cyl((0, 0, -31), (0, 0, 0), 2.0))
    for z in (-15.0, 15.0): f = f.cut(hole((-507 - XH, Y_FF + 20 - YH, z), (1, 0, 0), 9.0, 8))
    return f
def scharnier_b():
    """Scharnierhaelfte an der Scheibe: Platte 6 auf der Scheibenaussenseite, 2 x Gewinde M5, Auge oben."""
    f = fuse(box(PX0 - XH, -474 - XH, Y_PO - 6 - YH, Y_PO - YH, -30, 30), box(-5.0, PX0 - XH + 1, Y_PO - 6 - YH, Y_PO - YH, 1, 30), cyl((0, 0, 1), (0, 0, 30), 5.0))
    f = f.cut(cyl((0, 0, 0), (0, 0, 31), 2.0))
    for z in (-18.0, 18.0): f = f.cut(hole((-490 - XH, Y_PO - YH, z), (0, 1, 0), 4.2, 8))
    return f
def magnethalter():
    """Magnethalter am rechten Pfosten (lokal: Magnetmitte x = 0 auf der Laschenvorderseite y = 0, nach -y): Platte an der Pfostenaussenflaeche, Lasche mit Gewinde M3."""
    f = fuse(box(507 - X_MG, 511 - X_MG, 0, 35.5, -12, 12), box(507 - X_MG, 10, 0, 4, -12, 12))
    return cut(f, hole((507 - X_MG, 15.5, 0), (1, 0, 0), 9.0, 8), cyl((0, -1, 0), (0, 5, 0), 1.25))
def topfmagnet(): return cut(cyl((0, 0, 0), (0, -4.5, 0), 8.0), cyl((0, 1, 0), (0, -5, 0), 1.7), cyl((0, -1.5, 0), (0, -5, 0), 3.3))
def haftscheibe(): return cyl((0, 0, 0), (0, -2.0, 0), 8.0)
def griff():
    """Buegelgriff 96 (lokal: Auflage y = 0, nach -y; Bohrungen z +-48, Gewinde M4)."""
    f = fuse(cyl((0, 0, -48), (0, -32, -48), 5.0), cyl((0, 0, 48), (0, -32, 48), 5.0), cyl((0, -32, -53), (0, -32, 53), 5.0))
    for z in (-48.0, 48.0): f = f.cut(cyl((0, 1, z), (0, -10, z), 1.65))
    return f

def build():
    A = Asm(); AL = "EN AW-5754 H22"; M5 = dict(typ="iso7380_1")
    def sj(name, k, u, z, w, n, thick, L=10):
        W = WALL[k]; A.slot_joint(name, "M5", L, wl(k, u, z, w), n, W["t"], thick, typ="iso7380_1")
    # ---- Waende hinten / seitlich
    for k, nm in (("R", "rechts"), ("H", "hinten"), ("L", "links")):
        W = WALL[k]; kw = dict(R=W["R"], t=W["o"])
        A.add(f"Innenblech_{nm}", "Kammer innen", innenblech(k), col="inner", bez=f"Innenblech {nm} 2 mm, Bodenlasche 15 gekantet", mat=AL + ", 2 mm", dim=f"{W['L']:.0f} x {Z_IT - Z_FL:.0f}; Laserteil + 1 Kantung", **kw)
        A.add(f"Aussenblech_{nm}", "Kammer aussen", aussenblech(k), col="outer", bez=f"Aussenblech {nm} 2 mm", mat=AL + ", 2 mm, pulverbeschichtet", dim=f"H {Z_IT + 1 - Z_BS + 15:.0f}; Laserteil", **kw)
        for i in range(3):
            if i == 0 and k in "RL" and SIDE_CLEAR:
                A.add(f"Scheibe_Seite_{nm}_innen", "Seitenscheiben", scheibe_seite(k, True), col="pane", alpha=0.4, bez="Seitenscheibe innen, Polycarbonat klar 4, mit Hochtemperatur-Silikon hinter das Innenblech geklebt", mat="PC klar 4 mm (bis 115 Grad C)", dim=f"{win_u(k)[1] - win_u(k)[0] + 30:.0f} x {WIN_Z[1] - WIN_Z[0] + 30:.0f}, Ecken R 8", **kw)
                A.add(f"Scheibe_Seite_{nm}_aussen", "Seitenscheiben", scheibe_seite(k, False), col="pane", alpha=0.4, bez="Seitenscheibe aussen, Polycarbonat klar 5, hinter das Aussenblech geklebt (31 Luft zwischen den Scheiben)", mat="PC klar 5 mm", dim=f"{win_u(k)[1] - win_u(k)[0] + 30:.0f} x {WIN_Z[1] - WIN_Z[0] + 30:.0f}, Ecken R 8", **kw)
                continue
            A.add(f"Daemmplatte_{nm}_{i + 1}", "Daemmung", daemmplatte(k, i), col="wool", alpha=1.0, bez=f"Daemmplatte Steinwolle 40, Wand {nm}, Feld {i + 1}", mat="Steinwolle 40 mm, alukaschiert, A1, bis 250 Grad C", src="Zuschnitt", dim="Zuschnitt nach STEP", **kw)
        for j, u in enumerate(wall_u(k)):
            for z in F.RINGS: sj(f"Schraube_Innenblech_{nm}_{z:.0f}_{j}", k, u, z, T_I, -W["n"], T_I)
            sj(f"Schraube_Decke_{nm}_{j}", k, u, Z_TS, T_I, -W["n"], 2 * T_I, 12)
            for z in (Z_BS, F.RINGS[0], F.RINGS[1], Z_TS): sj(f"Schraube_Aussenblech_{nm}_{z:.0f}_{j}", k, u, z, T_I + WD, W["n"], T_O)
        for j, u in enumerate(floor_tabs(k)[1]): A.screw(f"Schraube_Bodenlasche_{nm}_{j}", "M4", 8, wl(k, u, Z_FL + T_I, -FLG / 2), EZ, "iso7380_1")
    # ---- Kamerataschen K1 (Rueckwand, Uebersicht mit Docks) und K2 (Seitenwand rechts, Detail Druckbett)
    for nm, (k, uc, zc, pit) in CAM.items():
        W = WALL[k]; T = kamera_teile(pit); kw = dict(R=W["R"], t=wl(k, uc, zc, 0.0)); typ = "Wide (102 x 67 Grad)" if nm == "K1" else "Standard (66 x 41 Grad)"
        A.add(f"Kamera_{nm}_Erker", "Kameras", T["erker"], col="inner", key=("ke", pit), bez="Kamera-Erker, Alu 1,5 gekantet und verschweisst, Fenster 26 x 26 unter 45 Grad; Flansch mit 4 Blindnieten 3,2 am Innenblech, Silikon abgedichtet", mat="EN AW-5754, 1,5 mm", dim="84 x 60 x 25,5; 2 x D 3,4 im Dach", **kw)
        A.add(f"Kamera_{nm}_Sichtscheibe", "Kameras", T["glas"], col="pane", alpha=0.5, key=("kg", pit), bez="Sichtscheibe Borosilikatglas 30 x 30 x 2, mit Hochtemperatur-Silikon eingeklebt", norm="Kaufteil / Zuschnitt", mat="Borosilikatglas", src="Massbild modelliert", **kw)
        A.add(f"Kamera_{nm}_Taschenrohr", "Kameras", T["rohr"], col="steel", key="kr", bez="Taschenrohr 60 x 60 x 1,5, L 40 (durch die Wanddaemmung, " + ("offen in den Schaltschrank)" if nm == "K1" else "aussen mit Deckel verschlossen)"), mat="EN AW-6060 Vierkantrohr 60 x 60 x 1,5", dim="L = 40", **kw)
        A.add(f"Kamera_{nm}_Halter", "Kameras", T["hal"], col="druck", key=("kh", pit), bez=f"Kamerahalter {pit:.0f} Grad (haengt mit 2 x M3 x 8 unter dem Erkerdach)", mat="PA-CF gedruckt", src="Fertigungsteil (3D-Druck)", dim="Einschmelzgewinde 4 x M2 (Bohrung 3,2 x 3,5) fuer die Kamera, 2 x M3 (Bohrung 4,0 x 6) oben", **kw)
        A.add(f"Kamera_{nm}", "Kameras", T["cam"], col="pcb" if "pcb" in COL else "#2E7D4F", key=("kc", pit), bez=f"Kamera {nm}: Raspberry Pi Camera Module 3 {typ}, 12 MP, Autofokus, CSI" + ("" if nm == "K1" else ", Flachbandkabel 1 m"), norm="Raspberry Pi Camera Module 3" + (" Wide" if nm == "K1" else ""), src="Massbild modelliert (25 x 24 x 12,4)", **kw)
        for j, (p, d) in enumerate(T["scr"]): A.screw(f"Schraube_Kamera_{nm}_{j}", "M2", 5, wl(k, uc, zc, 0.0) + W["R"] @ p, W["R"] @ (-d), wash=False, grp="Kameras")
        for su in (-20.0, 20.0): A.screw(f"Schraube_Kamerahalter_{nm}_{su:.0f}", "M3", 8, wl(k, uc + su, zc + 32.0, -8.0), EZ, "iso7380_1", grp="Kameras")
        if nm == "K2":
            w0 = T_I + WD + T_O; A.add("Kamera_K2_Deckel", "Kameras", cut(box(-45, 45, -45, 45, w0, w0 + 2.0), *[cyl((du, dz, w0 - 1), (du, dz, w0 + 3), 1.7) for du in (-38, 38) for dz in (-38, 38)]), col="outer", bez="Deckel der Kameratasche K2, Alu 2, pulverbeschichtet wie das Aussenblech, mit Lueftungsschlitzen", mat=AL + ", 2 mm", dim="90 x 90; 4 x D 3,4 (M3 in Einnietmuttern des Aussenblechs)", **kw)
            for du in (-38, 38):
                for dz in (-38, 38): A.screw(f"Schraube_Kameradeckel_{du}_{dz}", "M3", 6, wl(k, uc + du, zc + dz, w0 + 2.0), W["n"], "iso7380_1", grp="Kameras")
    # ---- Display 13,3 Zoll vorn oben mittig
    W = WALL["V"]; kw = dict(R=W["R"], t=W["o"]); dw, dh, dt, dz = DISP; w0 = T_I + WD + T_O
    A.add("Displaytraeger", "Display", display_traeger(), col="outer", bez="Displaytraeger, Alu 2 (Wanne 15 tief mit Blendrahmen 16), pulverbeschichtet", mat=AL + ", 2 mm", dim=f"{dw + 36:.0f} x {dh + 36:.0f} x 17; 4 x D 4,5 (VESA 100), 4 x D 4,5 gesenkt (Rahmen)", **kw)
    A.add("Display_13_3", "Display", cut(box(vx(-dw / 2), vx(dw / 2), dz - dh / 2, dz + dh / 2, w0 - 13.0, w0 + 2.0), *[cyl((vx(0) + du, dz + dzz, w0 - 14), (vx(0) + du, dz + dzz, w0 - 8), 1.65) for du in (-50.0, 50.0) for dzz in (-50.0, 50.0)]), col="#1E1E1E", bez="Touch-Display 13,3 Zoll IPS 1920 x 1080, HDMI + USB-Touch, 12 V / 0,5 A, VESA 100 x 100 (M4)", norm="Waveshare 13.3inch HDMI LCD (H) (Aussenmass 331 x 202 x 15 ANGENOMMEN - am Datenblatt pruefen)", src="Huellkoerper", **kw)
    for du in (-50.0, 50.0):
        for dzz in (-50.0, 50.0): A.screw(f"Schraube_Display_{du:.0f}_{dzz:.0f}", "M4", 6, wl("V", vx(0) + du, dz + dzz, w0 - 15.0), -W["n"], "iso7380_1", grp="Display")
    for uu in (vx(-dw / 2 - 9), vx(dw / 2 + 9)):
        for zz in (dz - dh / 2 - 9, dz + dh / 2 + 9): A.screw(f"Schraube_Displayrahmen_{uu:.0f}_{zz:.0f}", "M4", 8, wl("V", uu, zz, w0 + 2.0), W["n"], "iso7380_1", grp="Display")
    # ---- Front oben + Fuellfelder neben der Spuleneinheit
    W = WALL["V"]; kw = dict(R=W["R"], t=W["o"])
    A.add("Innenblech_vorn_oben", "Kammer innen", front_innen(), col="inner", bez="Innenblech vorn oben 2 mm", mat=AL + ", 2 mm", dim=f"{2 * XI:.0f} x {Z_IT - F.RINGS[1] + 18:.0f}", **kw)
    A.add("Aussenblech_vorn_oben", "Kammer aussen", front_aussen(), col="outer", bez="Aussenblech vorn oben 2 mm", mat=AL + ", 2 mm, pulverbeschichtet", dim=f"1010 x {Z_IT + 1 - F.RINGS[1] - 22:.0f}", **kw)
    A.add("Daemmplatte_vorn_oben", "Daemmung", front_daemm(), col="wool", bez="Daemmplatte Steinwolle 40, Front oben", mat="Steinwolle 40 mm, alukaschiert, A1, bis 250 Grad C", src="Zuschnitt", dim="Zuschnitt nach STEP", **kw)
    for j, u in enumerate(wall_u("V")):
        sj(f"Schraube_Innenblech_vorn_1080_{j}", "V", u, F.RINGS[1], T_I, -W["n"], T_I); sj(f"Schraube_Decke_vorn_{j}", "V", u, Z_TS, T_I, -W["n"], 2 * T_I, 12); sj(f"Schraube_Aussenblech_vorn_{j}", "V", u, Z_TS, T_I + WD, W["n"], T_O)
    for sx, sd in ((-1, "links"), (1, "rechts")):
        for z in FT_Z: A.slot_joint(f"Schraube_Aussenblech_vorn_Pfosten_{sd}_{z:.0f}", "M5", 10, wl("V", vx(sx * F.XF), z, T_I + WD), W["n"], EZ, T_O, typ="iso7380_1")
        A.add(f"Fuellblech_innen_{sd}", "Kammer innen", fuell_innen(sx), col="inner", bez="Fuellblech innen neben der Spuleneinheit 2 mm", mat=AL + ", 2 mm", dim="71 x 274", key=("fi", sx), **kw)
        A.add(f"Fuellblech_aussen_{sd}", "Kammer aussen", fuell_aussen(sx), col="outer", bez="Fuellblech aussen neben der Spuleneinheit 2 mm", mat=AL + ", 2 mm, pulverbeschichtet", dim="113 x 294", key=("fa", sx), **kw)
        A.add(f"Daemmplatte_Fuellfeld_{sd}", "Daemmung", fuell_daemm(sx), col="wool", bez="Daemmplatte Steinwolle 40, Fuellfeld", mat="Steinwolle 40 mm, alukaschiert, A1, bis 250 Grad C", src="Zuschnitt", dim="73 x 234", key=("fd", sx), **kw)
        for x in FILL_X: sj(f"Schraube_Fuellblech_innen_{sd}_{x:.0f}", "V", vx(sx * x), F.Z_HOLM, T_I, -W["n"], T_I)
        for z in FILL_Z: A.slot_joint(f"Schraube_Fuellblech_aussen_{sd}_{z:.0f}", "M5", 10, wl("V", vx(sx * F.XF), z, T_I + WD), W["n"], EZ, T_O, typ="iso7380_1")
    # ---- Decke / Boden
    A.add("Deckenblech", "Decke", decke(), col="inner", bez="Deckenblech 2 mm (Wanne, Raender 30 hoch), 3 Turmdurchbrueche", mat=AL + ", 2 mm", dim="Laserteil + 4 Kantungen; von oben eingesetzt, vor Antriebsboecken und Kopfplatte")
    A.add("Deckendaemmung", "Daemmung", decke_daemm(), col="foam", bez="Daemmung Decke, Elastomerschaum 19 selbstklebend", mat="Kautschuk-Daemmplatte HT (bis 150 Grad C), 19 mm", src="Zuschnitt", dim="Zuschnitt nach STEP")
    A.add("Bodendaemmung", "Daemmung", boden_daemm(), col="foam", bez="Daemmung unter der Bodenplatte, Elastomerschaum 19 selbstklebend", mat="Kautschuk-Daemmplatte HT (bis 150 Grad C), 19 mm", src="Zuschnitt", dim="Zuschnitt nach STEP, 3 x D 100, 6 x D 34")
    # ---- Tuer und Klappe
    for nm, (z0, z1, zh, zg, zm) in LEAF.items():
        A.add(f"Scheibe_{nm}", "Tueren", scheibe(nm), col="pane", alpha=0.45, bez=f"Scheibe {nm}, Polycarbonat klar 6", mat="PC klar 6 mm (bis 115 Grad C)", dim=f"{PX1 - PX0:.0f} x {z1 - z0:.0f}, Ecken R 8; 4 x D 5,5 + 2 x D 4,5 gesenkt")
        A.add(f"Dichtung_{nm}", "Tueren", dichtung(nm), col="seal", bez=f"Dichtung {nm}, Silikon-Moosgummi 10 x 3 selbstklebend (auf 2 gedrueckt)", mat="Silikonschaum, bis 200 Grad C", src="Meterware", dim=f"Umfang {2 * (958 + (dict(Tuer=F.RINGS[0] - 8 - Z_FL + 22, Klappe=F.Z_HOLM - F.RINGS[0] - 16)[nm])):.0f}")
        for i, z in enumerate(zh):
            A.add(f"Scharnier_{nm}_{i + 1}_Pfosten", "Tueren", scharnier_a(), t=(XH, YH, z), col="hinge", key="scha", bez="Scharnierhaelfte Pfosten", mat="EN AW-6082 T6, gefraest", dim="4 x 40 x 60 + Auge D 10, 2 x D 9")
            A.add(f"Scharnier_{nm}_{i + 1}_Scheibe", "Tueren", scharnier_b(), t=(XH, YH, z), col="hinge", key="schb", bez="Scharnierhaelfte Scheibe", mat="EN AW-6082 T6, gefraest", dim="6 x 31 x 60 + Auge D 10, 2 x M5")
            A.at(f"Scharnier_{nm}_{i + 1}_Stift", "Tueren", N.pin(4.0, 58.0), (XH, YH, z - 29.0), EZ, (1, 0, 0), col="steel", bez="Zylinderstift 4 m6 x 58 (Scharnierachse)", norm="ISO 2338 4 m6 x 58 A2", mat="Edelstahl", src="Normmass modelliert")
            for dz in (-15.0, 15.0): A.slot_joint(f"Schraube_Scharnier_{nm}_{i + 1}_Pfosten_{dz:.0f}", "M8", 16, (-507, Y_FF + 20, z + dz), (-1, 0, 0), EZ, 4.0, typ="iso7380_1")
            for dz in (-18.0, 18.0): A.screw(f"Schraube_Scharnier_{nm}_{i + 1}_Scheibe_{dz:.0f}", "M5", 12, (-490, Y_PI, z + dz), (0, 1, 0), "iso10642")
        for i, z in enumerate(zm):
            A.add(f"Magnethalter_{nm}_{i + 1}", "Tueren", magnethalter(), t=(X_MG, Y_FF + 4.5, z), col="hinge", key="magh", bez="Magnethalter", mat="EN AW-6082 T6, gefraest", dim="Winkel 4 x 35,5 x 24 / Lasche 19, D 9, M3")
            A.add(f"Topfmagnet_{nm}_{i + 1}", "Tueren", topfmagnet(), t=(X_MG, Y_FF + 4.5, z), col="mag", key="magt", bez="Topfmagnet D 16 x 4,5 mit Senkbohrung, SmCo (bis 200 Grad C), ca. 40 N", norm="Katalogteil D 16 x 4,5, Senkung M3", src="Massbild modelliert")
            A.add(f"Haftscheibe_{nm}_{i + 1}", "Tueren", haftscheibe(), t=(X_MG, Y_PI + 2.0, z), col="steel", key="hafs", bez="Haftscheibe D 16 x 2, selbstklebend", norm="Katalogteil D 16 x 2", mat="Stahl verzinkt", src="Massbild modelliert")
            A.screw(f"Schraube_Topfmagnet_{nm}_{i + 1}", "M3", 6, (X_MG, Y_FF + 4.5 - 3.3, z), (0, -1, 0), "iso10642")
            A.slot_joint(f"Schraube_Magnethalter_{nm}_{i + 1}", "M8", 16, (507, Y_FF + 20, z), (1, 0, 0), EZ, 4.0, typ="iso7380_1")
        A.add(f"Griff_{nm}", "Tueren", griff(), t=(X_GR, Y_PO, zg), col="motor", key="griff", bez="Buegelgriff 96, Alu schwarz, Gewinde M4", norm="Katalogteil, Lochabstand 96", src="Massbild modelliert")
        for dz in (-48.0, 48.0): A.screw(f"Schraube_Griff_{nm}_{dz:.0f}", "M4", 12, (X_GR, Y_PI, zg + dz), (0, 1, 0), "iso10642")
    return A

if __name__ == "__main__":
    import time; t0 = time.time(); A = build(); P = A.parts
    print(len(P), "Teile,", len({p["mkey"] for p in P}), "verschiedene Koerper;", round(time.time() - t0, 1), "s")
    for (k, v) in F.bom(P): print(f"{len(v):4d}  {k[0]} | {k[1]} | {k[2]}")
    if "--step" in sys.argv:
        nm = "D5X-TC_v12_BG4b_Kammer_Variante_" + ("A_Seiten_klar" if SIDE_CLEAR else "B_Seiten_gedaemmt"); fn = os.path.join(OUT, nm + ".step"); print("STEP", round(F.to_step(P, fn, nm) / 1e6, 2), "MB")
