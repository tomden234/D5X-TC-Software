"""D5X-TC v12-Vorstudie Rundbett: Randlagen der Duese am exakten v11-Modell (Kopf H 200) gegen Rahmen + Kammer + Docks pruefen.
D5X_VAR=v11 python3 -m v12.chk_reach R [cy]      Duese auf dem Kreis R um (0, cy) (Welt), 12 Richtungen, z 0,3 und 500"""
import sys, os, time, math, json
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from v7 import cad7 as C7
from v11 import frame11 as F, chamber11 as K, head11 as H, check11 as CK
R = float(sys.argv[1]); cy = float(sys.argv[2]) if len(sys.argv) > 2 else 0.0
stat = []
for mod in (F, K):
    for p in mod.build().parts: p["asm"] = 0; stat.append(p)
print("statisch", len(stat), flush=True)
BT = ("INDX", "Fuehrungsbogen", "Dockflansch"); out = {}
def skip(a, b):
    if a["asm"] == 0 and b["asm"] == 0: return True
    if any(a["bez"].startswith(k) for k in BT) and any(b["bez"].startswith(k) for k in BT): return True
    return CK.skip_thread(a, b)
for az in range(0, 360, 30):
    for z in (0.3, 500.0):
        nm = f"rund_{az}_{z:.0f}"; t0 = time.time()
        C7.POSES[nm] = dict(tcp=(R * math.cos(math.radians(az)), cy + R * math.sin(math.radians(az)), z), head=(0.0, 0.0), bed=(0.0, 0.0), tool=3)
        try: A = H.build(nm)
        except Exception as e: print(nm, "FEHLER", repr(e)[:200], flush=True); out[nm] = "Fehler"; continue
        for p in A.parts: p["asm"] = 1
        res, n = CK.clash(stat + A.parts, skip=skip)
        out[nm] = [(round(v, 1), a, b) for v, a, b, _, _ in res[:8]]
        print(nm, f"zc {min(A.info['zc']):.0f}..{max(A.info['zc']):.0f}", n, "Paare,", len(res), "Durchdringungen", [(round(v), a, b) for v, a, b, _, _ in res[:4]], round(time.time() - t0), "s", flush=True)
json.dump(out, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"chk_reach_R{R:.0f}_{cy:.0f}.json"), "w"), indent=1)
