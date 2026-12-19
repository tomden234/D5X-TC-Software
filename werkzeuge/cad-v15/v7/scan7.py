"""v7-Auslegung: Dockreihe nach vorn (d), Armlaenge, Anzahl Dockplaetze -> Kinematik + Neigung im vorderen Bettstreifen.  v5-Rechenrahmen (Docks bei -x)."""
import sys, os, math, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v5 import machine5 as M
d, L, NT = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
ZT = float(sys.argv[4]) if len(sys.argv) > 4 else 520.0
M.PX, M.PY = 235.0, 254.0; M.N_TOOLS = M.N_SLOTS = NT; M.ARM_L = L
M.X_ROW = -246.5 - d; M.Z_TIP = ZT; M.BAR_X, M.BAR_Z = M.X_ROW - 58.0, M.Z_TIP + 70.0
be = M.bow_end()[0]
M.X_HOLD = M.X_ROW - be[0] - 120.0; M.Z_HOLD = ZT; M.X_BAY = M.X_HOLD - 25.0; M.TUBE_L = 850.0
M.X_LANE, M.X_LANE_LOW = M.X_ROW - be[0] - 1.0, M.X_ROW - 88.8 - 11 - 14.0
M.Z_LANE0, M.Z_LANE_STEP, M.Z_LANE1 = ZT - 10.0, ZT + 260.0, ZT + 640.0
M.ZC_MAX = 1500.0; M.Z_CEIL = 1544.0; M.Y_IN = NT * 25.0 + 15.0
from v5 import study5 as S
from v5.kin5 import rot_tilt
hx = S.hexa(); r = S.kin_study(verbose=False)
if r is None: print(f"d {d:.0f} L {L:.0f} NT {NT}: nicht erreichbar"); sys.exit()
res, poses = r
cones = (np.array(res["axE"]), np.array(res["axC"]))
print(f"d {d:.0f} L {L:.0f} NT {NT} zt {ZT:.0f}: zc {res['zc'][0]:.0f}..{res['zc'][1]:.0f} theta {res['theta']:.1f} Kegel {res['coneE']:.1f}/{res['coneC']:.1f} Verst {res['amp_med']:.2f}/{res['amp_max']:.2f} Neigefehler {res['tilt_err']:.2f}", flush=True)
if "--kin" in sys.argv: sys.exit()
stat = S.static_env
far = (np.array([[9e3, 0, 0.0]]), np.array([[9e3, 1, 0.0]]), np.array([1.0]))
def row(x, free):
    S.static_env = (lambda skip=None: far) if free else stat
    out = []
    for y in (0.0, 42.33, 84.67, 127.0):
        out.append(min(S.tilt_limit(hx, x, y, z, az, cones) for z in (0.0, 125.0, 250.0, 300.0, 400.0, 500.0) for az in range(0, 360, 30)))
    return out
for x in (-117.5, -58.75):
    print("   x", x, "mit Docks", row(x, False), "frei", row(x, True), flush=True)
S.static_env = stat
a0 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag == "eben"); a1 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag.startswith("neig"))
print(f"   Luft Dockseite: senkrecht {a0:.1f}, Soll-Neigung {a1:.1f}")
