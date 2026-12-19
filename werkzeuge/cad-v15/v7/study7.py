"""D5X-TC v7 - Nachweisrechnung: Kinematik, Huellen, Schlauch, Neigungskarte (v5-Module, v7-Parameter)."""
import sys, os, math, json, numpy as np
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from v7 import machine7 as P
M = P.patch_v5()
from v5 import study5 as S
if P.TOP: from v7 import tube10           # v10: Schlauchmodell von oben
from v5.kin5 import rot_tilt
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); TAG = P.VAR
hx = S.hexa(); res, poses = S.kin_study()
cones = (np.array(res["axE"]), np.array(res["axC"]))
out = dict(kin={k: v for k, v in res.items()}, par=dict(ARM_L=P.ARM_L, Y_ROW=P.Y_ROW, D_S=P.D_S, D_DIAG=P.D_DIAG, N=P.N_SLOTS))
Pb, X0, info = S.parked_tube(0)
out["park"] = dict(apex=float(X0[:, 2].max()), rmin=float(info["rmin"]), X=X0.tolist(), P=np.array(Pb).tolist())
print("geparkt: Scheitel", round(X0[:, 2].max()), "Rmin", round(info["rmin"]), flush=True)
env = {}
for nm, sel in (("soll", lambda tag: True), ("senkrecht", lambda tag: tag == "eben")):
    e = {}
    for ang in (60, 300, 0, 180, 120, 240):       # v5-Rahmen: 60/300 = Seiten hinten, 0 = hinten, 180 = vorn, 120/240 = schraeg vorn
        n = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0]); m = -1e9
        for tcp, R, tag in poses:
            if tag.startswith("dock") or not sel(tag): continue
            m = max(m, (hx.ik(tcp, R)["Bw"] @ n).max() + 14.0)
        e[ang] = round(m, 1)
    env[nm] = e
out["huelle"] = env; print("Huelle Gelenke +14:", env, flush=True)
a0 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag == "eben"); a1 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag.startswith("neig"))
ad = min(S.env_air(hx, tcp, R, skip=int(tag[4:]))[0] for tcp, R, tag in poses if tag.startswith("dock"))
out["luft"] = dict(senkrecht=a0, soll=a1, dock=ad); print(f"Luft Dockseite: senkrecht {a0:.1f}, Soll-Neigung {a1:.1f}, Andocken {ad:.1f}", flush=True)
WALLS = [(np.array([math.cos(math.radians(P.FACES[i][0] - 90.0)), math.sin(math.radians(P.FACES[i][0] - 90.0)), 0]), P.FACES[i][1]) for i in (0, 2, 3, 5)]     # v7-Wand -> v5-Rahmen
def limit(x, y, z, az):
    ok = 0.0
    for t in np.arange(2.5, 35.1, 2.5):
        R = rot_tilt(az, t); a, kk = S.env_air(hx, (x, y, z), R)
        if a is None or a < 8.0 or kk["theta"].max() > M.THETA_MAX: break
        ce = max(math.degrees(math.acos(np.clip((R.T @ kk["arm"][j]) @ cones[0][j], -1, 1))) for j in range(6))
        cc = max(math.degrees(math.acos(np.clip(kk["arm"][j] @ cones[1][j], -1, 1))) for j in range(6))
        if ce > M.CONE_EFF or cc > M.CONE_CAR: break
        if any((kk["Bw"] @ n).max() + 26.0 > d for n, d in WALLS): break
        ok = t
    return ok
if "--map" in sys.argv:
    xs = np.linspace(-M.PX / 2, M.PX / 2, 5); ys = np.linspace(-M.PY / 2, M.PY / 2, 7)
    tm = dict(unten={}, oben={}, xs=list(xs), ys=list(ys))
    for x in xs:
        for y in ys[3:]:
            for nm, zz in (("unten", (0.0, 125.0, 250.0)), ("oben", (300.0, 400.0, 500.0))):
                v = min(limit(x, y, z, az) for z in zz for az in range(0, 360, 30))
                tm[nm][f"{x:.1f},{y:.1f}"] = v; tm[nm][f"{x:.1f},{-y:.1f}"] = v
        print(round(x), [tm["unten"][f"{x:.1f},{y:.1f}"] for y in ys[3:]], [tm["oben"][f"{x:.1f},{y:.1f}"] for y in ys[3:]], flush=True)
    out["tilt"] = tm
if "--tube" in sys.argv:
    tr, shapes = S.tube_study(poses)
    out["tube"] = {k: (v if not isinstance(v, tuple) else [v[0], str(v[1])]) for k, v in tr.items() if k != "print_bad"}
    out["shapes"] = shapes
json.dump(out, open(os.path.join(OUT, f"study_{TAG}{'_map' if '--map' in sys.argv else ''}{'_tube' if '--tube' in sys.argv else ''}.json"), "w"))
