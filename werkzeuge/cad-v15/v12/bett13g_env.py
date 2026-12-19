"""Hilfsmodul: Umgebung (Rahmen, Kammer, Schaltschrank, Kabel) als Liste exakter Koerper mit Bounding-Box."""
import os, importlib
os.environ.setdefault("D5X_VAR", "v12")
from . import gelenk13c as GC
_E = None
def env():
    global _E
    if _E is None:
        _E = []
        for m in ("frame", "chamber", "elec", "cable"):
            A = importlib.import_module("v12." + m + "12").build()
            for p in A.parts: _E.append(dict(name=m + ":" + p["name"], shape=p["shape"], bb=GC._bb(p["shape"])))
    return _E
def nearest(shape, lim=40.0, skip=(), n=4):
    b = GC._bb(shape); out = []
    for q in env():
        if any(k in q["name"] for k in skip) or not GC._near(b, q["bb"], lim): continue
        d = GC._dist(shape, q["shape"])
        if d < lim: out.append((round(d, 1), q["name"]))
    return sorted(out)[:n]
