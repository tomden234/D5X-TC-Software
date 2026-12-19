"""D5X-TC Entwurf v13 - Kopf: gezielte Pruefung aller 33 Lagen - bewegte Gelenkteile am Kopf (Kreuz, Lager, Armgabel, Armzapfen, Armrohr) gegen die neuen Teile
(Gelenkboecke, Stifte, Schrauben, Fachwerkplatte, Traeger).  Lage ref wurde zusaetzlich vollstaendig mit chk_rev13_kopf geprueft.   D5X_VAR=v12 python3 -m v12.chk_rev13_kopf2"""
import os, sys, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import rev13_kopf as RK, check12 as K, frame12 as F
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
JS = os.path.join(F.OUT, "chk_rev13_kopf.json")
def dist(a, b):
    e = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return e.Value() if e.IsDone() else -1.0
NEWP = ("Gelenkbock_", "Stift_Gelenkbock", "Schraube_Gelenkbock", "Gelenkplatte", "Traeger_")
MOV = ("Kreuzstueck_", "Lager_MR74_", "Lager_685_", "Armgabel_", "Armzapfen_", "Armrohr_", "Distanzring_", "Sicherungsring_11_", "Schraube_Armzapfen_")
def jn(n): return n.split("_")[1] if not n.startswith(("Lager_MR74_", "Lager_685_", "Sicherungsring_11_", "Schraube_Armzapfen_", "Distanzring_aussen_", "Distanzring_innen_")) else n.split("_")[2]
def run(poses):
    out = json.load(open(JS)) if os.path.exists(JS) else {}
    for pose in poses:
        t0 = time.time(); A = RK.build(pose); P = A.parts
        new = [p for p in P if p["name"].startswith(NEWP)]; mov = [p for p in P if p["name"].startswith(MOV) and ("unten" in p["name"] or p["name"].startswith("Armrohr_"))]
        for p in new + mov: p["bb"] = p["shape"].BoundingBox(); p["asm"] = 0 if p in new else 1
        res, n = K.clash(new + mov, skip=lambda a, b: a["asm"] == b["asm"] or K.skip_thread(a, b) or (a["name"].startswith(("Kreuzstueck_", "Lager_MR74_")) and b["name"].startswith("Gelenkbock_") and jn(a["name"]) in b["name"]) or (b["name"].startswith(("Kreuzstueck_", "Lager_MR74_")) and a["name"].startswith("Gelenkbock_") and jn(b["name"]) in a["name"]))
        real = [(round(v, 1), a, b) for v, a, b, ba, bb in res]
        luft = {}
        for b in new:
            for m in mov:
                own = jn(m["name"]) in b["name"]
                if own and b["name"].startswith("Gelenkbock_") and not m["name"].startswith(("Armgabel_", "Armzapfen_", "Armrohr_")): continue
                ba, bm = b["bb"], m["bb"]; lim = 12.0
                if bm.xmin > ba.xmax + lim or bm.xmax < ba.xmin - lim or bm.ymin > ba.ymax + lim or bm.ymax < ba.ymin - lim or bm.zmin > ba.zmax + lim or bm.zmax < ba.zmin - lim: continue
                d = dist(b["shape"], m["shape"]); k = b["name"].split("_")[0] + (" eigenes Gelenk" if own else "")
                if d < luft.get(k, (lim, ""))[0]: luft[k] = (round(d, 1), m["name"] + " / " + b["name"])
        out[pose] = dict(teile=len(P), durchdringungen=real[:10], luft=luft, umfang="gezielt"); print(pose, round(time.time() - t0), "s", real[:4], luft, flush=True)
        json.dump(out, open(JS, "w"), ensure_ascii=False, indent=1)
if __name__ == "__main__": run([a for a in sys.argv[1:]] or list(C7.POSES))
