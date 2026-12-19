"""v9-Vorstudie: INDX aussermittig auf der Gelenkplatte (e nach vorn), Delta-Mitte c nach hinten, Dockreihe d nach vorn, Armlaenge L.
python3 v7/scan9.py d L e c [NT] [--kin]      v5-Rechenrahmen (Docks bei -x, hinten = +x)."""
import sys, os, math, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v5 import machine5 as M
arg = [a for a in sys.argv[1:] if not a.startswith("--")]
d, L, e, c = (float(a) for a in arg[:4]); NT = int(arg[4]) if len(arg) > 4 else 8
ZT = 520.0
M.PX, M.PY = 235.0, 254.0; M.N_TOOLS = M.N_SLOTS = NT; M.ARM_L = L
M.CX = c                                                    # Delta-Mitte hinter der Bettmitte
M.EFF_J = tuple((x + e, y) for x, y in M.eff_joints())      # Platte um e nach hinten = Duese um e nach vorn
M.X_ROW = -246.5 - d; M.Z_TIP = ZT; M.BAR_X, M.BAR_Z = M.X_ROW - 58.0, M.Z_TIP + 70.0
be = M.bow_end()[0]
M.X_HOLD = M.X_ROW - be[0] - 120.0; M.Z_HOLD = ZT; M.X_BAY = M.X_HOLD - 25.0; M.TUBE_L = 850.0
M.X_LANE, M.X_LANE_LOW = M.X_ROW - be[0] - 1.0, M.X_ROW - 88.8 - 11 - 14.0
M.Z_LANE0, M.Z_LANE_STEP, M.Z_LANE1 = ZT - 10.0, ZT + 260.0, ZT + 640.0
M.ZC_MAX = 1500.0; M.Z_CEIL = 1544.0; M.Y_IN = NT * 25.0 + 15.0
from v5 import study5 as S
from v5.kin5 import rot_tilt
hx = S.hexa(); r = S.kin_study(verbose=False)
tag0 = f"d {d:.0f} L {L:.0f} e {e:.0f} c {c:.0f}"
if r is None: print(tag0 + ": nicht erreichbar"); sys.exit()
res, poses = r
cones = (np.array(res["axE"]), np.array(res["axC"]))
env = {}
for ang in (0, 60, 120, 180):
    n = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0])
    env[ang] = max((hx.ik(tcp, R)["Bw"] @ n).max() + 14.0 for tcp, R, tag in poses if not tag.startswith("dock"))
# Luft zur Schiene von Turm C (Innenflaeche TOW_R - 30 vor der Delta-Mitte), nur Gelenke im Schienenbereich |y| < 60
railC = c + M.TOW_R - 30.0
print(f"{tag0}: zc {res['zc'][0]:.0f}..{res['zc'][1]:.0f} theta {res['theta']:.1f} Kegel {res['coneE']:.1f}/{res['coneC']:.1f} Verst {res['amp_med']:.2f}/{res['amp_max']:.2f} Nf {res['tilt_err']:.2f}"
      f" | Huelle hinten {env[0]:.0f} (Schiene C {railC:.0f}) seitl.hinten {env[60]:.0f} seitl.vorn {env[120]:.0f} vorn {env[180]:.0f}", flush=True)
if "--kin" in sys.argv: sys.exit()
stat = S.static_env
far = (np.array([[9e3, 0, 0.0]]), np.array([[9e3, 1, 0.0]]), np.array([1.0]))
def row(x, free):
    S.static_env = (lambda skip=None: far) if free else stat
    return [min(S.tilt_limit(hx, x, y, z, az, cones) for z in (0.0, 125.0, 250.0, 300.0, 400.0, 500.0) for az in range(0, 360, 30)) for y in (0.0, 42.33, 84.67, 127.0)]
out = dict(d=d, L=L, e=e, c=c, kin={k: res[k] for k in ("zc", "theta", "coneE", "coneC", "amp_med", "amp_max", "tilt_err")}, env=env, rows={})
for x in (-117.5, -58.75, 0.0, 58.75, 117.5):
    a = row(x, False); b = row(x, True) if x < 0 else a
    out["rows"][x] = (a, b)
    print("   x", x, "mit Docks", a, "frei", b, flush=True)
S.static_env = stat
a0 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag == "eben"); a1 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag.startswith("neig"))
ad = min(S.env_air(hx, tcp, R, skip=int(tag[4:]))[0] for tcp, R, tag in poses if tag.startswith("dock"))
out["luft"] = dict(senkrecht=a0, soll=a1, dock=ad)
print(f"   Luft Dockseite: senkrecht {a0:.1f}, Soll-Neigung {a1:.1f}, Andocken {ad:.1f}")
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "out", "scan", f"s9_{d:.0f}_{L:.0f}_{e:.0f}_{c:.0f}.json"), "w"))
