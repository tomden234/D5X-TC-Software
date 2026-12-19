"""D5X-TC v7 - Parameter.  Rahmen v7: Tuer / Docks vorn (-y); Tuerme C 90 (hinten), A 210 (vorn links), B 330 (vorn rechts).
Die Kinematik- und Schlauchmodule (v5) rechnen im v5-Rahmen (Docks bei -x): (x, y)_v7 = (-y, x)_v5.  patch_v5() setzt dort die v7-Werte.
Variante ueber Umgebungsvariable D5X_VAR (v7 | v8 | v9).  v9 = v8 + INDX 60 vor der Plattenmitte, Arme 570, keine Trennbleche, kleine Teilewanne."""
import os, math
import numpy as np
VAR = os.environ.get("D5X_VAR", "v7"); V8 = VAR in ("v8", "v9", "v10", "v11", "v12"); V9 = VAR in ("v9", "v10", "v11", "v12"); V10 = VAR in ("v10", "v11", "v12"); V11 = VAR in ("v11", "v12"); V12 = VAR == "v12"
# v11 (Konzept) = v10 mit gerader Front ueber die ganze Breite und einer Spuleneinheit mit 8 Spulen in einer Reihe darueber (v7/render11.py)
# v10 = v9 + Schlaeuche von den schraegen Seitenwaenden in hohen Boegen senkrecht von oben in die Tools (Skizze des Nutzers),
#       Frontwand direkt vor der Dockreihe (keine Schlaufe / Halter davor), Teilewanne steht auf dem Kammerboden.
def U(a): a = math.radians(a); return np.array([math.cos(a), math.sin(a)])
def T(a): return U(a + 90.0)

# ---- Delta ------------------------------------------------------------------------------------
TOW = dict(C=90.0, A=210.0, B=330.0)
TOW_R, C_OFF, P_CAR = 400.0, 110.0, 40.0
ARM_L = 650.0                      # v7: 650 (v5/v6 570) - Dockreihe 90 weiter vorn, theta <= 68
H_FRAME = 185.0 if VAR == "v12" else 200.0      # v12: INDX 15 hoeher in der Platte (v12/scan12.py)
PX, PY, PZ = 254.0, 235.0, 500.0   # Druckflaeche x (quer) / y (Bandrichtung, Auswurf nach vorn) / z
BED_ENV = (332.9, 377.4, 91.4)
ZC_MIN, ZC_MAX = 645.0, 1368.0     # aus v7/study7.py: 651 ... 1363
# ---- Docks / Schlauch -------------------------------------------------------------------------
N_TOOLS, N_SLOTS, PITCH = 8, 8, 50.0
D_ROW = 65.0 if V9 else 90.0                       # Reihe gegenueber v6 nach vorn: Kopf neigt am vorderen Bettrand frei (30 Grad, Luft >= 8)
Y_ROW, Z_TIP = -246.5 - D_ROW, 520.0
Y_BAR, Z_BAR = Y_ROW - 58.0, Z_TIP + 70.0
BOW_FWD, BOW_UP = 89.02, 194.74    # Ende des Fuehrungsbogens relativ zur Duesenspitze
Y_BOW, Z_BOW = Y_ROW - BOW_FWD, Z_TIP + BOW_UP
E_LOOP, TUBE_L = 120.0, 850.0
HOLD_GAP = 26.0
TRI = False                        # Turmdreiecke oben / unten (v8)
E_OFF = 0.0                        # v9: Duese / INDX um E_OFF vor der Mitte der Gelenkplatte (zur Tuer)
GASSEN = True                      # Trennbleche zwischen den freien Schlaeuchen (v9: keine, Schlaeuche haengen frei)
TRAY = None                        # v9: kleine Teilewanne (Breite, Tiefe, Hoehe innen)
if V8:
    N_SLOTS = 10                   # 8 Tools auf Platz 2 ... 9, Platz 1 und 10 frei fuer Tool 9 / 10
    ARM_L = 660.0                  # Enddocks bei x +-225: theta 68,6 nur beim Andocken
    ZC_MIN, ZC_MAX = 660.0, 1378.0 # aus study7 (v8): 665 ... 1373
    HOLD_GAP = 22.0                # E_LOOP bleibt 120: mit 100 kamen aktiver und geparkter Schlauch auf 3,9 mm zusammen
    TRI = True
    TOW_R, C_OFF = 410.0, 120.0   # Tuerme 10 weiter aussen (Wagengelenke bleiben auf R 290): Arm - Riemen am Randplatz 3,3 -> >= 8
if V9:
    E_OFF = 60.0                   # Platte 60 zurueck: vorn frei, Kopf greift 60 weniger weit -> Arme 570 reichen (v7/scan9.py)
    ARM_L = 570.0                  # theta 65 an den 8 Plaetzen
    N_SLOTS = 8                    # keine Reserveplaetze: an Platz 1 / 10 (x +-225) stoesst die zurueckgesetzte Platte an Turm A / B (clash7 leer_rand)
    TOW_R, C_OFF = 400.0, 110.0    # wie v7 (410 / 120 war nur fuer die Randplaetze noetig)
    ZC_MIN, ZC_MAX = 440.0, 1299.0 # aus study7 (v9): 445 ... 1294
    GASSEN = False
    TRAY = (254.0, 50.0, 50.0)
Y_HOLD, Z_HOLD = Y_BOW - E_LOOP, Z_TIP
Y_F = Y_HOLD - HOLD_GAP            # Innenkante Frontwand
TOP = False                        # v10: Schlauch senkrecht von oben ins Tool, Halter an den schraegen Waenden
Z_H, GUIDE, H_A0, H_PITCH, H_IN = 1050.0, 100.0, 60.0, 25.0, 14.0   # v10: Halterhoehe, Fuehrungsrohr ueber dem Tool-Einlauf, Lage der 4 Halter entlang der Wand ab Tuerpfosten, Abstand von der Wand
if V10:
    TOP = True
    Y_F = Y_ROW - 110.0            # vor der Reihe nur noch der kurze Fuehrungsbogen (53) + Platz zum Aufrichten: 121 kuerzer als v9
    BOW10 = (60.0, 40.0, 60.0)     # Fuehrungsbogen am Tool: R 60 ueber 40 Grad nach vorn + 60 gerade (Ende 53 vor / 200 ueber der Duese, 50 Grad steil)
    TUBE_L = 1075.0                # freie Laenge Halter -> Fuehrungsrohr (v7/tube10.py), mit Stuetzdraht 1,2 mm
Y_LANE, Y_LANE_LOW = Y_BOW - 1.0, Y_ROW - 88.8 - 11 - 14.0
Z_L0, Z_LS, Z_L1 = Z_TIP - 10.0, Z_TIP + 260.0, Z_TIP + 640.0
def xk(k): return (k - (N_SLOTS - 1) / 2.0) * PITCH
# ---- Huelle (Sechseck, ungleiche Abstaende) ---------------------------------------------------
D_S = 366.0                        # Seitenwaende hinten links / rechts: Wand begrenzt die Neigung in den hinteren Bettecken nicht mehr (350 = nur Soll 20 Grad)
R_C = TOW_R + 45.0                 # Wand hinter Turm C
LANE_HALF = N_SLOTS * PITCH / 2.0
D_DIAG = math.ceil(0.866 * (LANE_HALF + 15.0) - 0.5 * Y_F)   # schraege Seiten vorn: Gassen + 15 passen an der Frontwand
SIDE_ANG, DIAG_ANG = 30.0, 330.0   # Richtung der Wandnormalen rechts (links gespiegelt)
if V8:                             # v7/hull8.py: Wandrichtungen frei optimiert (Schwenkraum 30 Grad, Tuerme + 45, Gassen)
    SIDE_ANG, DIAG_ANG = 15.0, 337.5
    D_S, D_DIAG = 359.0, 462.0
if V9:                             # hull8 (v9, 8 Plaetze): Platte schwenkt hinten 60 weiter aus, vorn schmaler
    SIDE_ANG, DIAG_ANG = 12.5, 335.0
    D_S, D_DIAG = 362.0, 447.0
if V10:                            # hull8 (v10): Front 141 weiter hinten -> schraege Seiten 45 Grad und nur noch 288 lang
    DIAG_ANG, D_DIAG = 315.0, 451.0
if V11:                            # gerade Front: die schraegen Seiten schrumpfen auf ~1 mm (die Sechseck-Routinen laufen damit weiter)
    X_FC = (D_S - Y_F * math.sin(math.radians(SIDE_ANG))) / math.cos(math.radians(SIDE_ANG))      # Ecke Seitenwand / Frontwand (innen)
    DIAG_ANG, D_DIAG = 315.0, (X_FC - Y_F) * math.cos(math.radians(45.0)) - 0.5
AMS11 = (780.0, 280.0, Y_ROW - 22.0, 825.0, 235.0)      # v11: Spuleneinheit vorn: Laenge, Tiefe, Innenkante y, Unterkante z, Hoehe
WALL = 44.0
FACES = [(SIDE_ANG, D_S), (90.0, R_C), (180.0 - SIDE_ANG, D_S), (540.0 - DIAG_ANG, D_DIAG), (270.0, -Y_F), (DIAG_ANG, D_DIAG)]
def hexagon(off=0.0):
    L = [(U(a), d + off) for a, d in FACES]
    return np.array([np.linalg.solve(np.array([L[i][0], L[(i + 1) % 6][0]]), [L[i][1], L[(i + 1) % 6][1]]) for i in range(6)])
HI, HO = hexagon(0.0), hexagon(WALL)     # Ecken: 0 R2 (hinten rechts), 1 L2, 2 L1 (links), 3 F1, 4 F2, 5 R1
def face_frame(i, off=0.0):
    """Flaeche i (0 rechts hinten, 1 hinten, 2 links hinten, 3 vorn links, 4 Front, 5 vorn rechts): Mitte, Normale, Tangente, Laenge (bei Versatz off)."""
    H = hexagon(off); a, b = H[(i - 1) % 6], H[i]
    return (a + b) / 2, U(FACES[i][0]), (b - a) / np.linalg.norm(b - a), float(np.linalg.norm(b - a))
# ---- Hoehen -----------------------------------------------------------------------------------
Z_CAST, Z_BASE, Z_FLOOR = -445.0, -380.0, -300.0
Z_CEIL, CEIL_T = ZC_MAX + 44.0, 20.0
Z_DRIVE = ZC_MAX + 92.0; Z_IDLER = ZC_MIN - 60.0
Z_TOP = Z_DRIVE + 33.0
HEIGHT = Z_TOP + 3.0 - Z_CAST
Z_DOOR = (-290.0, 480.0, 520.0, Z_CEIL - 10.0)      # untere Tuer, Sturz 480..520, obere Servicetuer
RING_Z = (Z_FLOOR + 20.0, 500.0, Z_CEIL + 22.0)     # Ringe 40x40: Boden, Guertel (= Tuersturz), Decke
# ---- Trockenboxen (Eigenbau) an den schraegen Seiten vorn links / rechts ------------------------
SPOOL_D, SPOOL_W = 200.0, 67.0
BOX_N, BOX_USED = 5, 4             # 5 Plaetze, 4 belegt
BOX_W, BOX_DEP, BOX_PITCH = 244.0, 118.0, 216.0
BOX_Z0 = -270.0; BOX_HEAT = 150.0
BOX_H = BOX_HEAT + BOX_N * BOX_PITCH + 24.0
BOX_SHIFT = 8.0 if V10 else 61.0 if V9 else (67.0 if V8 else 105.0)     # entlang der Wand nach vorn geschoben (Schlauch kurz, Breite klein)
def spool_z(i): return BOX_Z0 + 12.0 + BOX_HEAT + BOX_PITCH * (i + 0.5)
# ---- Elektrik / Kammer --------------------------------------------------------------------------
EBOX = (400.0, 120.0, 150.0, 1050.0)   # Breite entlang der Wand, Tiefe, z0, z1 (Seite hinten rechts)
EBOX_SHIFT = 110.0 if V8 else 70.0
FILT = (300.0, 140.0, 1000.0, 1300.0)  # Abluftfilter HEPA + Aktivkohle (Seite hinten links, oben)
BED_RS, BED_ZS, BED_RR, BED_LS, BED_TILT, Q_MAX = 270.0, -20.0, 270.0, 60.0, 15.0, 72.0

def patch_v5():
    """setzt die v7-Werte im v5-Parametermodul (v5-Rahmen) und gibt es zurueck."""
    from v5 import machine5 as M
    M.PX, M.PY = PY, PX; M.ARM_L = ARM_L; M.N_TOOLS, M.N_SLOTS, M.PITCH = N_SLOTS, N_SLOTS, PITCH       # v5-Module rechnen alle Plaetze als belegt
    M.TOW_R, M.C_OFF = TOW_R, C_OFF
    M.EFF_J = tuple((x + E_OFF, y) for x, y in M.eff_joints()); M.E_OFF = E_OFF; M.GASSEN = GASSEN       # v5-Rahmen: +x = weg von den Docks
    if TOP: M.BOW_R, M.BOW_ANG, M.BOW_STRAIGHT = BOW10                                                     # v10: kurzer, steiler Bogen (senkrecht nach oben stuenden die Schlaeuche den vorderen Armen beim Andocken im Weg)
    M.X_ROW, M.Z_TIP = Y_ROW, Z_TIP; M.BAR_X, M.BAR_Z = Y_BAR, Z_BAR
    M.X_HOLD, M.Z_HOLD, M.X_BAY, M.TUBE_L = Y_HOLD, Z_HOLD, Y_F, TUBE_L
    M.X_LANE, M.X_LANE_LOW, M.Z_LANE0, M.Z_LANE_STEP, M.Z_LANE1 = Y_LANE, Y_LANE_LOW, Z_L0, Z_LS, Z_L1
    M.H_FRAME = H_FRAME; M.ZC_MIN, M.ZC_MAX, M.Z_CEIL = ZC_MIN, ZC_MAX, Z_CEIL; M.Z_DRIVE, M.Z_IDLER, M.Z_TOP = Z_DRIVE, Z_IDLER, Z_TOP
    M.Y_IN = LANE_HALF + 15.0; M.Z_FLOOR, M.Z_CASTER, M.Z_BASE_BOT = Z_FLOOR, Z_CAST, Z_BASE
    if VAR == "v12": M.BED_RR, M.BED_LS, M.BED_TILT, M.Q_MAX = 262.0, 90.0, 30.0, 150.0      # v12 (01.12.): Bett bis 30 Grad - Strebe 90, Drehgelenk R 262, Hub -120 ... +150 (v12/bett30_12.py)
    return M

def holder7(slot):
    """v10: Schlauchhalter von Dockplatz slot (v7-Rahmen) an der Innenseite der schraegen Wand, zeigt nach oben.  Aeusserstes Tool = naechster Halter am Tuerpfosten."""
    if V11: return np.array([(slot - (N_SLOTS - 1) / 2.0) * float(os.environ.get('D5X_HP', '92')), Y_F + H_IN, Z_H])      # v11: Halter = Umlenkboegen an der Rueckwand der Spuleneinheit (Teilung 92, 14 vor der Wand, z 1050)
    right = xk(slot) > 0; i = (N_SLOTS - 1 - slot) if right else slot
    a, b = (HI[4], HI[5]) if right else (HI[3], HI[2]); t = (b - a) / np.linalg.norm(b - a); n = U(FACES[5 if right else 3][0])
    p = a + t * (H_A0 + i * H_PITCH) - n * H_IN
    return np.array([p[0], p[1], Z_H])

def rect_on_face(i, depth, half, z=None, shift=0.0, gap=0.0):
    c, n, t, L = face_frame(i, WALL + gap); c = c + t * shift + n * depth / 2
    return np.array([c + n * sx * depth / 2 + t * sy * half for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
def area(P): x, y = P[:, 0], P[:, 1]; return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))
BOX_L, BOX_R = rect_on_face(3, BOX_DEP, BOX_W / 2, shift=BOX_SHIFT), rect_on_face(5, BOX_DEP, BOX_W / 2, shift=-BOX_SHIFT)
EB = rect_on_face(0, EBOX[1], EBOX[0] / 2, shift=EBOX_SHIFT); FILT_SHIFT = -150.0 if V8 else -90.0
FL = rect_on_face(2, FILT[1], FILT[0] / 2, shift=FILT_SHIFT)
AMS_R = np.array([(-AMS11[0] / 2, AMS11[2] - AMS11[1]), (AMS11[0] / 2, AMS11[2] - AMS11[1]), (AMS11[0] / 2, AMS11[2]), (-AMS11[0] / 2, AMS11[2])])
ALL = np.vstack([HO, AMS_R, EB, FL] if V11 else [HO, BOX_L, BOX_R, EB, FL]); BB = (ALL[:, 0].min(), ALL[:, 0].max(), ALL[:, 1].min(), ALL[:, 1].max())
A_HEX = area(HO) / 1e6; A_ALL = (area(HO) + ((AMS11[0] * (-(AMS11[2] - AMS11[1]) + HO[:, 1].min())) if V11 else (area(BOX_L) + area(BOX_R))) + area(EB) + area(FL)) / 1e6; A_IN = area(HI) / 1e6

if __name__ == "__main__":
    print(VAR, "D_DIAG", D_DIAG, "Y_ROW", Y_ROW, "Y_F", Y_F, "innen", np.round(HI).tolist())
    print("Huelle aussen", round(HO[:, 0].max() - HO[:, 0].min()), "x", round(HO[:, 1].max() - HO[:, 1].min()), "gesamt", [round(b) for b in BB], round(BB[1] - BB[0]), "x", round(BB[3] - BB[2]), "Hoehe", HEIGHT)
    print("Flaechen innen:", [round(face_frame(i)[3]) for i in range(6)], "aussen:", [round(face_frame(i, WALL)[3]) for i in range(6)])
    print("A_hex", round(A_HEX, 3), "A_all", round(A_ALL, 3), "Kammer", round(A_IN * (Z_CEIL - Z_FLOOR) / 1000, 2), "m3; Box H", BOX_H, "z", BOX_Z0, BOX_Z0 + BOX_H, "Spulen z", [round(spool_z(i)) for i in range(BOX_N)])
    print("Box L Ecken", np.round(BOX_L).tolist(), "EB", np.round(EB).tolist())
