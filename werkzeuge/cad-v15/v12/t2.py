import numpy as np, cadquery as cq
from v12 import delta15 as D, knoten15 as KN
from v12.norm12 import box, loc
P = D.fest(); PR = D._c["PR"]; c = PR["Turm_B"]; M = PR["Dachholm_quer_R"]; E, a = KN.ende(M, 1); print("E", E, "a", a)
blk = [p for p in P if p["name"] == "Stirnblock_Dachholm_quer_R_E"][0]; b = blk["shape"].BoundingBox(); print("Block", [round(v,1) for v in (b.xmin,b.xmax,b.ymin,b.ymax,b.zmin,b.zmax)], round(blk["shape"].Volume()))
Rc = c["mR"]; nl = Rc[:,1]; ax = Rc[:,0]
for s in (-20.0, 20.0):
    q = c["mt"] + nl*20 + ax*s; q = np.array([q[0], q[1], E[2]]); print(s, np.round(q,1), [blk["shape"].isInside(cq.Vector(*(q + nl*3.5 + ax*d))) for d in (-9.0, 0.0, 9.0)])
