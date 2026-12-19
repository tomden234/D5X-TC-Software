"""D5X-TC v12-Vorstudie: Gelenkebene H ueber der Duesenspitze (INDX hoeher in der Platte).  D5X_VAR=v11 python3 -m v12.scan12 H
v5-Rechenrahmen.  Ausgabe: Kinematik (Wagenhub, theta, Gelenkkegel, Verstaerkung), Luft Dockseite, Neigungsgrenzen ueber dem Bett."""
import sys, os, json, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from v7 import machine7 as P
M = P.patch_v5()
H = float(sys.argv[1]); M.H_FRAME = H
from v5 import study5 as S
from v7 import tube10
from v5.kin5 import rot_tilt
hx = S.hexa(); r = S.kin_study(verbose=False)
if r is None: print(f"H {H:.0f}: nicht erreichbar"); sys.exit()
res, poses = r; cones = (np.array(res["axE"]), np.array(res["axC"]))
out = dict(H=H, kin={k: res[k] for k in ("zc", "theta", "coneE", "coneC", "amp_med", "amp_max", "tilt_err")})
print(f"H {H:.0f}: zc {res['zc'][0]:.0f}..{res['zc'][1]:.0f} theta {res['theta']:.1f} Kegel {res['coneE']:.1f}/{res['coneC']:.1f} Verst {res['amp_med']:.2f}/{res['amp_max']:.2f} Nf {res['tilt_err']:.2f}", flush=True)
a0 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag == "eben"); a1 = min(S.env_air(hx, tcp, R)[0] for tcp, R, tag in poses if tag.startswith("neig"))
ad = min(S.env_air(hx, tcp, R, skip=int(tag[4:]))[0] for tcp, R, tag in poses if tag.startswith("dock"))
out["luft"] = dict(senkrecht=a0, soll=a1, dock=ad); print(f"   Luft Dockseite: senkrecht {a0:.1f}, Soll-Neigung {a1:.1f}, Andocken {ad:.1f}", flush=True)
# tiefster Punkt der Gelenke (Pfanne R 11) ueber der Druckebene bei Soll-Neigung, Duese auf z 0
lo = min(float(hx.ik(tcp, R)["Bw"][:, 2].min()) - tcp[2] for tcp, R, tag in poses if tag.startswith("neig")); out["gelenk_tief"] = lo - 11.0
print(f"   tiefstes Gelenk (Pfannenrand) ueber der Duesenebene bei Soll-Neigung: {lo - 11.0:.1f}", flush=True)
rows = {}
for x in (-117.5, 0.0, 117.5):
    rows[x] = [min(S.tilt_limit(hx, x, y, z, az, cones) for z in (0.0, 250.0, 500.0) for az in range(0, 360, 30)) for y in (0.0, 63.5, 127.0)]
    print("   x5", x, "Neigungsgrenze y5 0 / 63,5 / 127:", rows[x], flush=True)
out["rows"] = rows
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"scan12_H{H:.0f}.json"), "w"))
