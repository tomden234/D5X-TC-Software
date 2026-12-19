"""D5X-TC v7 - STEP-Export fuer SolidCraft: Baugruppe (benannt, farbig), flache Variante (ein Verbund), Schlaeuche getrennt."""
import os, sys
import cadquery as cq
from . import cad7, machine7 as P
def main():
    parts, info = cad7.build("ref"); V = P.VAR; out = {}
    fn = os.path.join(cad7.OUT, f"D5X-TC_{V}.step"); n, sz = cad7.to_step(parts, fn, tubes=False); out["baugruppe"] = (n, sz)
    sol = [cad7.one_solid(p["shape"]) for p in parts if cad7.GRP.get(p["grp"]) not in ("Schlaeuche", "Verkleidung")]
    fn2 = os.path.join(cad7.OUT, f"D5X-TC_{V}_einfach.step"); cq.exporters.export(cq.Compound.makeCompound(sol), fn2); out["einfach"] = (len(sol), os.path.getsize(fn2))
    tb = [p for p in parts if cad7.GRP.get(p["grp"]) == "Schlaeuche"]
    fn3 = os.path.join(cad7.OUT, f"D5X-TC_{V}_Schlaeuche.step"); n3, sz3 = cad7.to_step(tb, fn3, tubes=True); out["schlaeuche"] = (n3, sz3)
    for k, (n_, s_) in out.items(): print(k, n_, "Teile", round(s_ / 1e6, 2), "MB")
    # Gegenprobe: Datei wieder einlesen
    w = cq.importers.importStep(fn2); bb = w.val().BoundingBox()
    print("Rueckimport einfach:", len(w.solids().vals()), "Koerper, Box", [round(v) for v in (bb.xlen, bb.ylen, bb.zlen)])
    w = cq.importers.importStep(fn); print("Rueckimport Baugruppe:", len(w.solids().vals()), "Koerper")
if __name__ == "__main__": main()
