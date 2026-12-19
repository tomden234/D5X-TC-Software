"""D5X-TC v12 - Kopf / Wagen / Arme mit Kreuzgelenken: Durchdringungen je Lage + kleinste Luft der bewegten Gelenkteile.   D5X_VAR=v12 python3 -m v12.chk_kopf [lage ...]"""
import os, sys, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import head12 as H, check12 as K
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
JS = os.path.join(H.OUT, "chk_kopf.json")
def dist(a, b):
    e = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return e.Value() if e.IsDone() else -1.0
def near(a, parts, lim=6.0, skip=()):
    ba = a["shape"].BoundingBox(); best = (lim, "-")
    for p in parts:
        if p is a or any(k in p["name"] for k in skip): continue
        bb = p["bb"]
        if bb.xmin > ba.xmax + lim or bb.xmax < ba.xmin - lim or bb.ymin > ba.ymax + lim or bb.ymax < ba.ymin - lim or bb.zmin > ba.zmax + lim or bb.zmax < ba.zmin - lim: continue
        d = dist(a["shape"], p["shape"])
        if d < best[0]: best = (round(d, 1), p["name"])
    return best
RIGID = [False]
def SK(a, b):
    if RIGID[0] and a["grp"] == b["grp"] and a["grp"] in ("Kopf", "Docks"): return True          # starr zueinander: nur in der Lage ref geprueft
    if K.skip_thread(a, b): return True
    BT = ("INDX", "Fuehrungsbogen", "Dockflansch")
    if any(a["bez"].startswith(k) for k in BT) and any(b["bez"].startswith(k) for k in BT): return True      # Bondtech-Teile untereinander (wie check12)
    na, nb = a["name"], b["name"]; st = ("Werkzeug_", "Fuehrungsbogen_", "INDX_Dock", "Dock")
    return any(na.startswith(k) for k in st) and any(nb.startswith(k) for k in st)          # Docks / geparkte Werkzeuge untereinander: unveraendert seit v12, in check12 geprueft
def run(poses):
    out = {}
    for pose in poses:
        t0 = time.time(); A = H.build(pose); P = A.parts
        res, n = K.clash(P, skip=SK); t1 = time.time() - t0; real = [(round(v, 1), a, b) for v, a, b, ba, bb in res if not (K.is_fast({"bez": ba}) or K.is_fast({"bez": bb}))]
        fast = sorted({(a.split("_")[1] if a.startswith("Schraube") else a, b.split("_")[1] if b.startswith("Schraube") else b) for v, a, b, ba, bb in res if K.is_fast({"bez": ba}) or K.is_fast({"bez": bb})})
        for p in P: p["bb"] = p["shape"].BoundingBox()
        luft = {}
        for p in P:                       # bewegte Gelenkteile gegen alles ausser dem eigenen Gelenk / Arm
            if not p["name"].startswith("Armgabel_"): continue
            own = p["name"].split("_")[1]; d, nm = near(p, P, skip=(f"_{own}_", f"_{own}", "Lager_", "Schraube_", "Scheibe_")); k = p["name"].split("_")[0] + ("_" + p["name"].split("_")[2] if len(p["name"].split("_")) > 2 else "")
            if d < luft.get(k, (99, ""))[0]: luft[k] = (d, p["name"] + " / " + nm)
        ang = np.array(A.info["gelenk"]); out[pose] = dict(teile=len(P), durchdringungen=real[:10], ve=[list(x) for x in fast[:12]], luft=luft, winkel_kopf=(float(np.abs(ang[:, 0]).max()), float(np.abs(ang[:, 1]).max())), winkel_wagen=(float(np.abs(ang[:, 2]).max()), float(np.abs(ang[:, 3]).max())))
        print(pose, round(t1), round(time.time() - t0), "s | Durchdr.", real[:6], "| VE", fast[:8], "| Luft", luft, "| Winkel", out[pose]["winkel_kopf"], out[pose]["winkel_wagen"], flush=True); o = json.load(open(JS)) if os.path.exists(JS) else {}; o.update(out); json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1)
if __name__ == "__main__":
    ps = [a for a in sys.argv[1:] if not a.startswith("--")] or list(C7.POSES); RIGID[0] = "--starr" in sys.argv; run(ps)
