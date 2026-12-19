"""D5X-TC v12 - Gesamtbaugruppe: alle Baugruppen in einer Stellung, Gesamt-STEP, Aussenmasse, Gesamtstueckliste.   D5X_VAR=v12 python3 -m v12.total12 [--step] [--xlsx]"""
import os, sys, importlib
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from . import frame12 as F
BG = (("frame", "BG1 Rahmen und Tuerme"), ("head", "BG2 Kopf, Wagen, Docks"), ("spool", "BG3 Filamentbox"), ("bed", "BG4a Rundbett"), ("chamber", "BG4b Kammer"), ("elec", "BG4c Schaltschrank, Abluft, Heizung"), ("cable", "BG5 Kabel, Fuehler, Bedienung"))
def build(pose="ref"):
    P = []
    for m, nm in BG:
        mod = importlib.import_module("v12." + m + "12"); A = mod.build(pose) if m in ("head", "bed") else mod.build()
        for p in A.parts: p["bg"] = nm; p["grp0"] = p["grp"]; p["grp"] = nm.split(" ")[0] + " " + p["grp"]
        P += A.parts
    return P
def bbox(P, flt=None):
    b = np.array([[c.xmin, c.ymin, c.zmin, c.xmax, c.ymax, c.zmax] for c in (p["shape"].BoundingBox() for p in P if flt is None or flt(p))])
    return b[:, :3].min(0), b[:, 3:].max(0)
def bom_all(P):
    rows = []
    for m, nm in BG:
        for i, (k, v) in enumerate(F.bom([p for p in P if p["bg"] == nm])): rows.append((nm, i + 1, len(v), k[0], k[1] or "", k[2] or "", k[3] or "", k[4] or ""))
    return rows
if __name__ == "__main__":
    P = build(); lo, hi = bbox(P); print(len(P), "Teile,", len({p["mkey"] for p in P}), "Koerper; aussen", np.round(lo, 1), np.round(hi, 1), "->", np.round(hi - lo, 1))
    lo2, hi2 = bbox(P, lambda p: "Scheibe_" not in p["name"]); print("Kopfplatte OK", F.Z_TOPP + F.T_TP, "Boden", F.Z_CAST)
    for m, nm in BG: print(f"{sum(1 for p in P if p['bg'] == nm):5d}  {nm}")
    if "--step" in sys.argv:
        fn = os.path.join(F.OUT, "D5X-TC_v12_Gesamt.step"); print("STEP", round(F.to_step(P, fn, "D5X-TC_v12_Gesamt") / 1e6, 1), "MB")
    if "--xlsx" in sys.argv:
        from . import xlsx12; xlsx12.write(bom_all(P))
