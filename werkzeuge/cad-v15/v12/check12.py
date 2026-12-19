"""D5X-TC v12 - Pruefungen fuer die Detail-Baugruppen: Durchdringungen (Volumenschnitt aller Paare mit ueberlappenden Huellquadern) und Vorschau-Rendering.
python3 -m v12.check12 frame [--png]"""
import sys, os, time, itertools, importlib
import numpy as np
import cadquery as cq
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common
from OCP.GProp import GProp_GProps
from OCP.BRepGProp import BRepGProp

THREAD = ("schraube", "senkschraube", "linsenschraube", "nutenstein", "mutter", "hammerschraube")
def bbox(s):
    b = Bnd_Box(); BRepBndLib.AddOptimal_s(s.wrapped, b, False, False); return np.array(b.Get())
def vol(shape):
    g = GProp_GProps(); BRepGProp.VolumeProperties_s(shape, g); return g.Mass()
def clash(parts, tol=0.05, vmin=0.5, skip=None):
    """-> Liste (Volumen, Name a, Name b).  skip(a, b) -> True fuer gewollte Durchdringungen (Gewinde)."""
    B = [bbox(p["shape"]) for p in parts]; n = len(parts); out = []; order = np.argsort([b[0] for b in B]); nchk = 0
    for ii in range(n):
        i = order[ii]; bi = B[i]
        for jj in range(ii + 1, n):
            j = order[jj]; bj = B[j]
            if bj[0] > bi[3] - tol: break
            if bj[1] > bi[4] - tol or bi[1] > bj[4] - tol or bj[2] > bi[5] - tol or bi[2] > bj[5] - tol: continue
            a, b = parts[i], parts[j]
            if skip and skip(a, b): continue
            nchk += 1
            c = BRepAlgoAPI_Common(a["shape"].wrapped, b["shape"].wrapped)
            if not c.IsDone(): continue
            v = vol(c.Shape())
            if v > vmin: out.append((v, a["name"], b["name"], a["bez"], b["bez"]))
    return sorted(out, reverse=True), nchk
def is_fast(p): return any(k in p["bez"].lower() for k in ("schraube", "nutenstein", "mutter", "scheibe iso"))
def skip_thread(a, b):
    """Verbindungselemente duerfen in Gewindeteile eindringen (Gewinde sind als Kernloch / Vollkoerper modelliert) - geprueft wird nur Bauteil gegen Bauteil
    und Verbindungselement gegen Bauteile ohne Bohrung an dieser Stelle (siehe Auswertung)."""
    return is_fast(a) and is_fast(b)

def preview(parts, fn, az=-35.0, el=22.0, ppmm=0.9, flt=None):
    from v5 import rend5 as R
    Pm = R.iso(az, el); pts = np.concatenate([np.array([[b[i], b[j], b[k]] for i in (0, 3) for j in (1, 4) for k in (2, 5)]) for b in (bbox(p["shape"]) for p in parts)]) @ Pm[:2].T
    bounds = (pts[:, 0].min() - 20, pts[:, 0].max() + 20, pts[:, 1].min() - 20, pts[:, 1].max() + 20)
    img = R.render(parts, Pm, bounds, ppmm, flt); R.save_png(img, fn); return fn

if __name__ == "__main__":
    os.environ.setdefault("D5X_VAR", "v12"); t0 = time.time(); P = []; mods = sys.argv[1].split("+")
    for i, m in enumerate(mods):
        mod = importlib.import_module("v12." + m + "12"); A = mod.build(os.environ["D5X_POSE"]) if (m in ("head", "bed") and "D5X_POSE" in os.environ) else mod.build()
        for p in A.parts: p["asm"] = i
        P += A.parts
    OUTD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out")
    if "--png" in sys.argv:
        for i, (az, el) in enumerate(((-35, 22), (145, 22))): print(preview(P, os.path.join(OUTD, f"prev_{sys.argv[1]}_{i}.png"), az, el))
    else:
        last = len(mods) - 1; BT = ("INDX", "Fuehrungsbogen", "Dockflansch")
        def skip(a, b):
            if len(mods) > 1 and a["asm"] != last and b["asm"] != last: return True          # nur Paare mit der zuletzt genannten Baugruppe
            if any(a["bez"].startswith(k) for k in BT) and any(b["bez"].startswith(k) for k in BT): return True      # Bondtech-Teile untereinander (Passungen des Referenzmodells)
            return skip_thread(a, b)
        res, n = clash(P, skip=skip); print(len(P), "Teile,", n, "Paare geprueft,", len(res), "Durchdringungen > 0,5 mm3;", round(time.time() - t0), "s")
        G = {}
        for v, a, b, ba, bb_ in res: k = tuple(sorted((ba[:46], bb_[:46]))); G.setdefault(k, []).append((v, a, b))
        for k, L in sorted(G.items(), key=lambda kv: -max(x[0] for x in kv[1])): print(f"{len(L):4d} x  max {max(x[0] for x in L):9.1f} mm3  {k[0]}  <->  {k[1]}   z. B. {L[0][1]} / {L[0][2]}")
