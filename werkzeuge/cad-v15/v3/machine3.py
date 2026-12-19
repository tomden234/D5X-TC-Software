"""
D5X-TC v3 - zentrale Parameter (einzige Quelle fuer v3).  Stand 2026-11-29.
Koordinaten wie v2: X rechts, Y hinten, Z oben; Ursprung = Mitte Druckflaeche, z 0 = Band bei Bett oben.
Aenderungen gegen v2 sind mit "v3:" markiert.  Alle Masse in mm.
"""
import math

# ---- Druckraum -------------------------------------------------------------------------------
PX, PY, PZ, Z_DELTA, Z_BED = 254.0, 235.0, 500.0, 100.0, 400.0

# ---- Rahmen ----------------------------------------------------------------------------------
PROF = 40.0
X_IN, Y_FRONT_IN, Y_BACK_IN = 352.0, -305.0, 385.0
Z_CASTER, Z_BASE_BOT, Z_FLOOR = -745.0, -680.0, -600.0      # Grundplatte -600..-590, Isolierung bis -570
Z_CEIL, CEIL_T, Z_TOP = 874.0, 20.0, 949.0                 # v3: +31 (groesserer Effektor, Gelenkebene 188)
X_OUT = X_IN + PROF + 4.0
Y_F = Y_FRONT_IN - PROF - 6.0
Y_B = Y_BACK_IN + PROF + 4.0
HEIGHT = Z_TOP + 3.0 - Z_CASTER
Z_LINTEL = 200.0            # v3: Querriegel vorn von z 40 auf z 200 (Schlauchweiche liegt darauf, Docks haengen darunter)
RING_Z = (-215.0, 200.0, 575.0)   # v3: Guertelringe 40x40 (Seiten + hinten), Turmanker an der Turm-Rueckseite

# ---- Tuerme / Schienen -------------------------------------------------------------------------
TOW_ANG = (210.0, 330.0, 90.0)
TOW_R = 350.0
RAIL_T = 25.0               # 2 x MGN15 je Turm, tangential +-25

# ---- Hexapod-Delta -----------------------------------------------------------------------------
ARM_L = 520.0
C_OFF = 60.0                # Wagengelenk 60 vor Turmachse -> R 290
P_CAR = 40.0
R_EFF = 65.0
P_EFF = 65.0                # v3: Gelenkabstand im Paar 130 (v2: 80)
H_FRAME = 188.0             # v3: Gelenkebene ueber Duese (v2: 178) -> Schlauchbogen R34 statt R22
ZC_MIN, ZC_MAX = 420.0, 825.0
Z_DRIVE = ZC_MAX + 92.0
Z_IDLER = ZC_MIN - 60.0
CONE_EFF, CONE_CAR, THETA_MAX = 55.0, 40.0, 65.0
DELTA_MOTOR = "NEMA17 2,0 A, 48 V, mit Federdruckbremse 24 V"   # v3: Bremse serienmaessig

# ---- Kopf --------------------------------------------------------------------------------------
INDX_BOX = (-31.2, 31.2, -16.5, 62.0, 0.0, 152.5)    # x0 x1 y0 y1 z0 z1 relativ zur Duesenspitze
TOOL_H = 115.0             # Schlaucheinlauf ueber der Duesenspitze
M_INDX, M_HANGER, M_BALLS, M_MISC = 0.345, 0.180, 0.063, 0.080   # Haenger mit Fenstern (Ziel v2)

# ---- Docks -------------------------------------------------------------------------------------
N_TOOLS, N_SLOTS, PITCH = 8, 12, 41.0
Y_TOOL = -205.0
Z_TIP = 80.0               # v3: Docks 70 hoeher (v2: z 10) -> frei ueber der gekippten Bettkante (max. z +64)
PRE_Y = 26.0
BAR_Y, BAR_Z = -263.0, Z_TIP + 70.0
def tool_x(k): return (k - (N_TOOLS - 1) / 2.0) * PITCH

# ---- Bett --------------------------------------------------------------------------------------
BED_ENV = (332.9, 377.4, 91.4)   # = PAKETMASS laut Handbuch (FCC) -> Obergrenze, Modul ist kleiner; am Geraet messen
BED_RS, BED_ZS, BED_RR, BED_LS = 270.0, -20.0, 270.0, 60.0
BED_TILT = 15.0
Q_MIN, Q_MAX = -472.0, 72.0
SCREW_T, SCREW_D = 64.0, 10.0

# ---- Filament ----------------------------------------------------------------------------------
TUBE_R = 34.0              # v3: kleinster Biegeradius im ganzen Weg (v2: R22 am Werkzeug, R15 im Speicher)
Z_TUBE = Z_TIP + TOOL_H + TUBE_R          # Ebene der Schlauchweiche (Mittellinie)
LANE_Y = (-276.0, -284.0, -292.0, -300.0) # Bahn je Werkzeug von aussen (T0/T7) nach innen (T3/T4)
Y_EXIT = Y_TOOL - TUBE_R
CONSOLE_W = 280.0
BUFFER_BOX = (110.0, 110.0, 520.0)
BUFFER_STROKE = 250.0
X_CON = X_OUT + CONSOLE_W

def chamber():
    xi, yi, zi = 2 * X_IN / 1000, (Y_BACK_IN - Y_FRONT_IN) / 1000, (Z_CEIL - (Z_FLOOR + 30)) / 1000
    dT = 40.0
    A_door = xi * zi
    A_ins = 2 * yi * zi + xi * zi + 2 * xi * yi
    U_ins = 1.0 / (0.13 + 0.020 / 0.035 + 0.04)
    U_door = 1.0 / (0.13 + 2 * 0.004 / 0.2 + 0.15 + 0.04)
    Q = U_ins * A_ins * dT + U_door * A_door * dT + 1.2 * 1005 * 5.0 / 3600 * dT + 50.0
    return dict(V=xi * yi * zi, Q60=Q, UA=Q / dT, dims=(xi * 1000, yi * 1000, zi * 1000))

if __name__ == "__main__":
    c = chamber()
    print(f"Aussen {2*X_OUT:.0f} x {Y_B-Y_F:.0f} x {HEIGHT:.0f}, mit Konsolen {2*X_CON:.0f}; Kammer {c['V']:.2f} m3, Verlust 60/20: {c['Q60']:.0f} W; Schlauchebene z {Z_TUBE:.0f}")
