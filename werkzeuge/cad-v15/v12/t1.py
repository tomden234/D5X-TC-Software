import time, numpy as np, collections
t0=time.time()
from v12 import delta15 as D
P = D.fest(); print(len(P), "Teile", round(time.time()-t0,1), "s"); print("XB", D.XB, "YBP", D.YBP, "Z_CAST", D.Z_CAST)
print(collections.Counter(p["grp"] for p in P))
for l in D._c["stoesse"]: print(l)
PR = D._c["PR"]
for nm in ("Grundrahmen_Seite_gerade_R","Ring_570_Seite_gerade_R","Ring_570_Seite_schraeg_R","Grundrahmen_Seite_schraeg_R","Bodenholm_hinten_quer_R","Dachholm_quer_R","Kopfrahmen_hinten_R"):
    p=PR[nm]; print(nm, round(p["plen"],1), np.round(p["mt"],1), np.round(p["mt"]+p["mR"][:,2]*p["plen"],1))
