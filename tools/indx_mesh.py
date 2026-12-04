"""Tessellate a Bondtech INDX STEP (GPL-3.0; github.com/BondtechAB/INDX, painted copy on Printables 1637698 by Drak)
into one mesh per solid, with the colour of every face from the STEP where there is one (-1 where there is none).
Usage: python -I indx_mesh.py <step> <out.npz>"""
import sys

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.IFSelect import IFSelect_RetDone
from OCP.Quantity import Quantity_Color
from OCP.STEPCAFControl import STEPCAFControl_Reader
from OCP.TCollection import TCollection_ExtendedString
from OCP.TDocStd import TDocStd_Document
from OCP.TopAbs import TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS
from OCP.XCAFDoc import XCAFDoc_ColorType, XCAFDoc_DocumentTool

doc = TDocStd_Document(TCollection_ExtendedString("doc"))
r = STEPCAFControl_Reader()
r.SetColorMode(True)
assert r.ReadFile(sys.argv[1]) == IFSelect_RetDone
r.Transfer(doc)
st = XCAFDoc_DocumentTool.ShapeTool_s(doc.Main())
ct = XCAFDoc_DocumentTool.ColorTool_s(doc.Main())
shape = st.GetOneShape()
BRepMesh_IncrementalMesh(shape, 0.08, False, 0.35, True)


def colour(s):
    c = Quantity_Color()
    for t in (XCAFDoc_ColorType.XCAFDoc_ColorSurf, XCAFDoc_ColorType.XCAFDoc_ColorGen):
        if ct.GetColor(s, t, c):
            return (c.Red(), c.Green(), c.Blue())
    return None


solids = []
ex = TopExp_Explorer(shape, TopAbs_SOLID)
while ex.More():
    sol = ex.Current()
    V, F, C, off = [], [], [], 0
    sc = colour(sol)
    fx = TopExp_Explorer(sol, TopAbs_FACE)
    while fx.More():
        face = TopoDS.Face(fx.Current())
        loc = TopLoc_Location()
        tri = BRep_Tool.Triangulation_s(face, loc)
        if tri is not None:
            fc = colour(face) or sc or (-1.0, -1.0, -1.0)
            T = loc.Transformation()
            for i in range(1, tri.NbNodes() + 1):
                p = tri.Node(i).Transformed(T)
                V.append((p.X(), p.Y(), p.Z()))
            rev = face.Orientation() == TopAbs_REVERSED
            for i in range(1, tri.NbTriangles() + 1):
                a, b, c = tri.Triangle(i).Get()
                F.append((off + a - 1, off + c - 1, off + b - 1) if rev else (off + a - 1, off + b - 1, off + c - 1))
                C.append(fc)
            off += tri.NbNodes()
        fx.Next()
    if F:
        solids.append((np.array(V, np.float32), np.array(F, np.int32), np.array(C, np.float32)))
    ex.Next()
print("solids", len(solids))
allv = np.vstack([v for v, _, _ in solids])
print("bbox", allv.min(0).round(2), allv.max(0).round(2))
vs, fs, cs, ids, o = [], [], [], [], 0
for k, (v, f, c) in enumerate(solids):
    vs.append(v)
    fs.append(f + o)
    cs.append(c)
    ids.append(np.full(len(f), k, np.int32))
    o += len(v)
np.savez_compressed(sys.argv[2], v=np.vstack(vs), f=np.vstack(fs), col=np.vstack(cs), part=np.concatenate(ids))
for k, (v, f, c) in enumerate(solids):
    e = v.max(0) - v.min(0)
    print(k, len(f), v.min(0).round(1), v.max(0).round(1), e.round(1), np.unique(c.round(2), axis=0)[:3].tolist())
