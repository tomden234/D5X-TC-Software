"""
D5X-TC v5 - zentrale Parameter (einzige Quelle).  Stand 2026-11-29.
Koordinaten: X rechts, Y hinten, Z oben; Ursprung = Mitte der Druckflaeche auf dem Band = Delta-Mitte (Bett zentriert).
v5: symmetrisches Dreieck, Duese in der Mitte; Docks links; Schlaeuche gehen am Werkzeug nach vorn (zur Dockseite) weg,
    durch den Spalt zwischen den beiden vorderen Gelenken, und laufen als freie Boegen zu Haltern an der linken Wand (Prusa-Prinzip).
    Keine Rollen, kein Taenzer.  Z 500 ueber den Delta, Bett kippt nur.
"""
import math

# ---- Druckraum ---------------------------------------------------------------------------------
PX, PY, PZ = 254.0, 235.0, 500.0

# ---- Delta / Tuerme ----------------------------------------------------------------------------
CX = 0.0                         # v5: Delta-Mitte = Bettmitte
TOW_ANG = (120.0, 240.0, 0.0)    # A hinten links, B vorn links, C rechts
TOW_R = 400.0                    # v5: 400 (v4 350) - an den Enddocks braucht das Dreieck Platz zwischen den Tuermen A und B
C_OFF = 110.0                    # Wagengelenk 110 vor der Turmachse -> R 290 (Kinematik wie bei R 350 / 60)
P_CAR = 40.0
RAIL_T = 25.0
ARM_L = 570.0                    # v5: 570 (v4 520) - Turm C muss die Enddocks erreichen
R_EFF, P_EFF = 65.0, 65.0        # dreizaehlig symmetrisch: je Turm 2 Gelenke, R 65 radial, +-65 tangential
H_FRAME = 200.0                  # Gelenkebene ueber der Duesenspitze (Fuehrungsbogen der Nachbarwerkzeuge laeuft darunter durch)
def eff_joints():
    """A1 A2 B1 B2 C1 C2 relativ zur Duesenachse.  A2 / B1 sind die beiden vorderen Gelenke (zur Dockseite, y +-23,8)."""
    out = []
    for phi in TOW_ANG:
        u = (math.cos(math.radians(phi)), math.sin(math.radians(phi))); t = (-u[1], u[0])
        for s in (-1, 1):
            out.append((R_EFF * u[0] + s * P_EFF * t[0], R_EFF * u[1] + s * P_EFF * t[1]))
    return tuple(out)
EFF_J = eff_joints()
ZC_MIN, ZC_MAX = 520.0, 1285.0   # Wagengelenk-Hoehe (aus v5/study5.py: 527 ... 1280)
Z_IDLER = ZC_MIN - 60.0
Z_DRIVE = ZC_MAX + 92.0
CONE_EFF, CONE_CAR, THETA_MAX = 55.0, 40.0, 68.0

# ---- Kopf --------------------------------------------------------------------------------------
INDX_BOX = (-16.5, 62.0, -31.2, 31.2, 0.0, 152.5)   # x0 x1 y0 y1 z0 z1 relativ zur Duesenspitze (vorn = -x)
TOOL_H = 115.0
M_INDX, M_BALLS, M_MISC = 0.345, 0.063, 0.080
GAP = 20.0                       # Spalt zwischen den vorderen Fingern (keine Bruecke)

# ---- Docks (links) -----------------------------------------------------------------------------
N_TOOLS, N_SLOTS, PITCH = 8, 8, 50.0     # 50: Luft Kopf/Nachbarwerkzeug und Gelenkpfanne/Nachbarbogen
X_ROW = -256.0                   # Duesenachse der geparkten Werkzeuge
Z_TIP = 250.0                    # Duese geparkt; Andocken auf z 248
PRE_X = 26.0                     # Vorposition (Bondtech clearance)
SAFE_X = 125.0                   # erst ab hier (x >= X_ROW + SAFE_X) darf der Kopf quer (y) fahren
BAR_X, BAR_Z = X_ROW - 58.0, Z_TIP + 70.0
def tool_y(k): return (k - (N_TOOLS - 1) / 2.0) * PITCH

# ---- Filament: Fuehrungsbogen am Werkzeug + freier Schlauch ------------------------------------
BOW_R, BOW_ANG, BOW_STRAIGHT = 60.0, 65.0, 60.0   # Bogen R60 ueber 65 Grad nach vorn, danach 60 gerade (25 Grad ueber der Waagerechten)
def bow_end():
    """Ende des Fuehrungsbogens relativ zur Duesenspitze: (nach vorn, nach oben), Richtung (vorn, oben)."""
    a = math.radians(BOW_ANG)
    return (BOW_R * (1 - math.cos(a)) + BOW_STRAIGHT * math.sin(a), TOOL_H + BOW_R * math.sin(a) + BOW_STRAIGHT * math.cos(a)), (math.sin(a), math.cos(a))
X_HOLD, Z_HOLD = -500.0, 450.0   # Schlauchhalter an der linken Wand, zeigen nach oben
TUBE_L = 850.0                   # freie Schlauchlaenge Halter -> Bogenende
X_BAY = X_HOLD - 25.0            # Innenwand des Schlauchschachts
Z_BAY0, Z_BAY1 = 340.0, 1020.0    # Schachtboden / Schachtdecke
X_LANE, Z_LANE0, Z_LANE1 = -346.0, 440.0, 880.0   # Trennbleche der 8 Schlauchgassen: von der Schachtwand bis x -346, z 440..880
X_LANE_LOW, Z_LANE_STEP = -370.0, 500.0   # unter z 500 nur bis x -370 (dort fahren die vorderen Gelenkpfannen beim Andocken ein)
LANE_HW = 19.0                   # halbe lichte Gassenbreite fuer die Schlauchmitte (Teilung 50, Blech 2, Schlauch 4, Luft)
DRYER = (218.0, 458.0, 312.0)    # Trockner (z. B. Sunlu S4, 4 Spulen), x y z
DRY_Z = (-415.0, -85.0)          # zwei Trockner uebereinander auf Auszuegen im Schrank unter dem Schlauchschacht
X_CAB = -610.0                   # Innenkante der aeusseren Pfosten (Schrank + Schacht)

# ---- Rahmen ------------------------------------------------------------------------------------
PROF = 40.0
XL_IN, XR_IN, Y_IN = -345.0, CX + TOW_R + 35.0, 395.0     # XL_IN: Kammerwand links unten (hinter der Dockleiste)
XL_OUT, XR_OUT = X_CAB - PROF - 4.0, XR_IN + PROF + 4.0   # links: Aussenkante Schacht = Aussenkante Trocknerschrank
XL_MAIN = XL_IN - PROF - 4.0     # Aussenkante der Kammerwand links (ohne Schacht)
Y_F, Y_B = -Y_IN - PROF - 6.0, Y_IN + PROF + 4.0
Z_CASTER, Z_BASE_BOT, Z_FLOOR = -445.0, -380.0, -300.0
Z_CEIL, CEIL_T = ZC_MAX + 44.0, 20.0
Z_TOP = Z_DRIVE + 33.0
HEIGHT = Z_TOP + 3.0 - Z_CASTER
RING_Z = (150.0, 600.0, 1050.0)  # Guertelringe 40x40; z 600 = Tuerteilung vorn; links innen nur 150 und 1050 (Schachtoeffnung)
X_DOORPOST = -100.0              # Tuerpfosten: links davon festes Feld (Turm B dahinter), rechts die Tueren

# ---- Bett --------------------------------------------------------------------------------------
BED_ENV = (332.9, 377.4, 91.4)   # ANNAHME = Paketmass (Obergrenze); Geraet wird nicht vorab gekauft -> Bettstern verstellbar
BED_RS, BED_ZS, BED_RR, BED_LS = 270.0, -20.0, 270.0, 60.0
BED_TILT = 15.0
Q_MAX = 72.0
SCREW_T, SCREW_D = 64.0, 10.0

# ---- Kammer / Elektrik -------------------------------------------------------------------------
EBOX = (XR_OUT, XR_OUT + 110.0, 30.0, 390.0, 300.0, 1000.0)
FILTER = (XR_IN - 60.0, XR_IN, -290.0, -140.0, 1080.0, 1230.0)
HEATER = ((130.0, 235.0), (245.0, 350.0))
X_UMB = 110.0                    # Deckendurchfuehrung Versorgungsstrang (Link-Kabel + CPAP)

def chamber():
    xi, yi, zi = (XR_IN - XL_IN) / 1000, 2 * Y_IN / 1000, (Z_CEIL - (Z_FLOOR + 30)) / 1000
    bay = (XL_IN - X_BAY) / 1000 * yi * (Z_BAY1 - Z_BAY0) / 1000
    dT = 40.0
    A_door = (XR_IN - X_DOORPOST) / 1000 * zi
    A_bay = 2 * (XL_IN - X_BAY) / 1000 * (yi + (Z_BAY1 - Z_BAY0) / 1000)
    A_ins = 2 * yi * zi + 2 * xi * zi - A_door + 2 * xi * yi + A_bay
    U_ins = 1.0 / (0.13 + 0.020 / 0.035 + 0.04)
    U_door = 1.0 / (0.13 + 2 * 0.004 / 0.2 + 0.15 + 0.04)
    Q = U_ins * A_ins * dT + U_door * A_door * dT + 1.2 * 1005 * 6.0 / 3600 * dT + 60.0
    return dict(V=xi * yi * zi + bay, Q60=Q, UA=Q / dT, dims=(xi * 1000, yi * 1000, zi * 1000), A_ins=A_ins, A_door=A_door, bay=bay)

if __name__ == "__main__":
    c = chamber()
    print(f"Aussen {XR_OUT-XL_OUT:.0f} x {Y_B-Y_F:.0f} x {HEIGHT:.0f}; mit E-Box {XR_OUT-XL_OUT+110:.0f} breit")
    print(f"Kammer {c['dims']} + Schacht {c['bay']:.3f} = {c['V']:.2f} m3, Verlust 60/20: {c['Q60']:.0f} W; Decke z {Z_CEIL}, Top {Z_TOP}")
    print("Gelenke", [(round(a, 1), round(b, 1)) for a, b in EFF_J], "Bogenende", bow_end())
