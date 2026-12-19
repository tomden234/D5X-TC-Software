"""D5X-TC v12 - Bett 30 Grad: Durchdringungspruefung der Baugruppe Bett in allen Neigerichtungen + Abstaende im Kreuzgelenk.   D5X_VAR=v12 python3 -m v12.chk_bett30 [tilt ...]"""
import os, sys, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import bed12 as B, check12 as K
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
def dist(a, b):
    e = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return e.Value() if e.IsDone() else -1.0
def run(tilts=(30.0,), step=30):
    JS = os.path.join(B.OUT, "chk_bett30.json"); out = json.load(open(JS)) if os.path.exists(JS) else {}
    for tilt in tilts:
        for az in (range(0, 360, step) if tilt else (0,)) if step > 0 else (-step,):
            C7.POSES["_t"] = dict(C7.POSES["ref"], bed=(float(az), float(tilt))); A = B.build("_t"); P = A.parts
            res, n = K.clash(P, skip=K.skip_thread); real = [(round(v, 1), a, b) for v, a, b, ba, bb in res if not (K.is_fast({"bez": ba}) or K.is_fast({"bez": bb}))]
            fast = sorted({(ba[:30], bb[:30]) for v, a, b, ba, bb in res if K.is_fast({"bez": ba}) or K.is_fast({"bez": bb})})
            D = {p["name"]: p["shape"] for p in P}; gl = {}
            for n_ in "ABC":            # Luft im Gelenk: Strebengabel / Strebe gegen Gabelbock, Stern, Platte, Schlitten, Spindel
                mov = [D[f"Strebengabel_{n_}"], D[f"Strebe_{n_}"]]
                for nm in (f"Gabelbock_{n_}", "Bettstern", "Bettplatte", "Bettdaemmung", f"Bettschlitten_{n_}", f"Spindel_{n_}", f"Mutter_SFU_{n_}"):
                    d = min(dist(m, D[nm]) for m in mov); k = nm.replace(f"_{n_}", ""); gl[k] = round(min(gl.get(k, 9e9), d), 1)
                gl["Kreuz/Gabelbock"] = round(min(gl.get("Kreuz/Gabelbock", 9e9), dist(D[f"Kreuzstueck_{n_}"], D[f"Gabelbock_{n_}"])), 1)
            out[f"{tilt:.0f}/{az}"] = dict(teile=len(P), paare=n, durchdringungen=real[:8], verbindungselemente=len(fast), gelenkwinkel=A.info["gelenk"], hub=[round(q, 1) for q in A.info["q"]], luft=gl)
            print(tilt, az, "Durchdr.", real[:6], "| VE", fast[:4], "| Winkel", A.info["gelenk"], "| Luft", gl, flush=True); json.dump(out, open(JS, "w"), ensure_ascii=False, indent=1)
    return out
if __name__ == "__main__": run([float(a) for a in sys.argv[2:]] or (30.0,), int(sys.argv[1]))
