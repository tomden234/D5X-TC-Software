"""Tessellate the Bondtech INDX reference STEP (GPL-3.0, github.com/BondtechAB/INDX) into one mesh per leaf part.
Usage: python -I indx_mesh.py <step> <out.npz>"""
import sys

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_FACE, TopAbs_SOLID, TopAbs_REVERSED
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS

r = STEPControl_Reader()
assert r.ReadFile(sys.argv[1]) == IFSelect_RetDone
r.TransferRoots()
shape = r.OneShape()
BRepMesh_IncrementalMesh(shape, 0.08, False, 0.35, True)
solids = []
ex = TopExp_Explorer(shape, TopAbs_SOLID)
while ex.More():
    sol = ex.Current()
    V, F, off = [], [], 0
    fx = TopExp_Explorer(sol, TopAbs_FACE)
    while fx.More():
        face = TopoDS.Face(fx.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            T = loc.Transformation()
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(T)
                V.append((p.X(), p.Y(), p.Z()))
            rev = face.Orientation() == TopAbs_REVERSED
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                F.append((off + a - 1, off + c - 1, off + b - 1) if rev else (off + a - 1, off + b - 1, off + c - 1))
            off += tri.NbNodes()
        fx.Next()
    if F:
        solids.append((np.array(V, np.float32), np.array(F, np.int32)))
    ex.Next()
print("solids", len(solids))
allv = np.vstack([v for v, _ in solids])
print("bbox", allv.min(0).round(2), allv.max(0).round(2))
vs, fs, ids, o = [], [], [], 0
for k, (v, f) in enumerate(solids):
    vs.append(v)
    fs.append(f + o)
    ids.append(np.full(len(f), k, np.int32))
    o += len(v)
np.savez_compressed(sys.argv[2], v=np.vstack(vs), f=np.vstack(fs), part=np.concatenate(ids))
for k, (v, f) in enumerate(solids):
    e = v.max(0) - v.min(0)
    print(k, len(f), v.min(0).round(1), v.max(0).round(1), e.round(1))
