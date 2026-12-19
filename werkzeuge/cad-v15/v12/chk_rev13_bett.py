"""D5X-TC Entwurf v13 - Pruefung Bett mit Riementrieb.   D5X_VAR=v12 python3 -m v12.chk_rev13_bett [bett|umfeld|kopf]
bett:   Baugruppe Bett (exakte Koerper) eben + 30 Grad in 12 Richtungen: Durchdringungen, kleinste Luft Schlitten / Riemenarm gegen Lagerbock, Scheiben, Spannbock.
umfeld: neuer Antrieb (feste Teile + Schlitten in tiefster / hoechster Lage) gegen Rahmen, Kammer A, Schaltschrank, Kabel.
kopf:   alle 33 Lagen des Kopfes (v12) gegen die neuen Antriebsteile (kleinster Abstand)."""
import os, sys, json, time
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from . import rev13_bett as RB, check12 as K, frame12 as F
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
JS = os.path.join(F.OUT, "chk_rev13_bett.json")
def dist(a, b):
    e = BRepExtrema_DistShapeShape(a.wrapped, b.wrapped); return e.Value() if e.IsDone() else -1.0
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(o):
    cur = load(); cur.update(o); json.dump(cur, open(JS, "w"), ensure_ascii=False, indent=1)
NEW = ("Bettschlitten_", "Klemmplatte_Bett_", "Riemen_", "Lagerbock_", "Lager_688_Welle", "Scheibe_AT3", "Scheibe_GT2", "Ritzel_GT2", "Spannbock_", "Spannschlitten_", "Umlenkrolle_Bett", "Achse_Umlenkrolle", "Querwelle_", "Motor_Bett_", "Motorwinkel_")
def is_new(p): return p["name"].startswith(NEW)
def mesh(a, b):
    """Riemen im Eingriff mit Scheibe / Rolle (Zaehne vereinfacht) - gewollt."""
    A_, B_ = a["name"], b["name"]; W = ("Scheibe_AT3", "Scheibe_GT2", "Umlenkrolle_Bett", "Ritzel_GT2")
    return (A_.startswith("Riemen_") and B_.startswith(W)) or (B_.startswith("Riemen_") and A_.startswith(W))
def skip_b(a, b): return K.skip_thread(a, b) or mesh(a, b)
def bett(step=30):
    o = load(); res = {}
    for tilt, azs in ((0.0, (0,)), (30.0, range(0, 360, step))):
        for az in azs:
            C7.POSES["_t"] = dict(C7.POSES["ref"], bed=(float(az), float(tilt))); A = RB.build("_t"); P = A.parts
            out, n = K.clash(P, skip=skip_b); real = [(round(v, 1), a, b) for v, a, b, ba, bb in out if not (K.is_fast({"bez": ba}) or K.is_fast({"bez": bb}))]
            fast = [(round(v, 1), a, b) for v, a, b, ba, bb in out if (K.is_fast({"bez": ba}) or K.is_fast({"bez": bb}))]
            D = {p["name"]: p["shape"] for p in P}; luft = {}
            for t in "ABC":
                mov = [D[f"Bettschlitten_{t}"]] + [D[k] for k in D if k.startswith(f"Klemmplatte_Bett_{t}")]
                for nm in [k for k in D if k.startswith((f"Lagerbock_unten_{t}", f"Scheibe_AT3_unten_{t}", f"Scheibe_GT2_60_{t}", f"Spannbock_{t}", f"Umlenkrolle_Bett_{t}", f"Spannschlitten_{t}"))]:
                    d = min(dist(m, D[nm]) for m in mov); kk = nm.split("_")[0] + ("_" + nm.split("_")[1] if nm.split("_")[1] in ("unten", "AT3", "GT2") else ""); luft[kk] = round(min(luft.get(kk, 99.0), d), 1)
                for nm in (f"Strebe_{t}", f"Strebengabel_{t}"):
                    d = min(dist(D[nm], D[k]) for k in D if k.startswith((f"Riemen_Bett_{t}", f"Spannbock_{t}", f"Lagerbock_unten_{t}"))); luft["Strebe/Antrieb"] = round(min(luft.get("Strebe/Antrieb", 99.0), d), 1)
            key = f"{tilt:.0f}/{az}"; res[key] = dict(teile=len(P), paare=n, durchdringungen=real[:10], verbindungselemente=fast[:10], luft=luft, hub=[round(q, 1) for q in A.info["q"]], zh=[round(z, 1) for z in A.info["zh"]])
            print(key, "Durchdr.", real[:6], "| Luft", luft, flush=True)
    save({"bett": res}); return res
def umfeld():
    from . import chamber12 as KM, elec12 as E, cable12 as CB
    o = load(); ctx = []
    for nm, mod in (("Rahmen", F), ("Kammer", KM), ("Schaltschrank", E), ("Kabel", CB)):
        t0 = time.time(); A = mod.build()
        for p in A.parts: p["asm"] = nm
        ctx += A.parts; print(nm, len(A.parts), round(time.time() - t0), "s", flush=True)
    res = {}
    for pose, bed in (("tief_C", (0.0, 30.0)), ("tief_A", (240.0, 30.0)), ("tief_B", (120.0, 30.0)), ("hoch_C", (180.0, 30.0)), ("hoch_A", (60.0, 30.0)), ("hoch_B", (300.0, 30.0)), ("eben", (0.0, 0.0))):
        C7.POSES["_t"] = dict(C7.POSES["ref"], bed=bed); A = RB.build("_t"); new = [p for p in A.parts if is_new(p)]
        for p in new: p["asm"] = "neu"
        P = ctx + new
        def skip(a, b):
            if a["asm"] != "neu" and b["asm"] != "neu": return True
            if a["asm"] == "neu" and b["asm"] == "neu": return True
            return K.skip_thread(a, b)
        out, n = K.clash(P, skip=skip); real = [(round(v, 1), a, b) for v, a, b, ba, bb in out]
        res[pose] = dict(paare=n, durchdringungen=real[:20], zh=[round(z, 1) for z in A.info["zh"]]); print(pose, A.info["zh"], real[:12], flush=True)
    # kleinste Luft der neuen Teile zur Kammer / zum Schaltschrank / Kabel (ohne Rahmen)
    C7.POSES["_t"] = dict(C7.POSES["ref"]); A = RB.build("_t"); new = [p for p in A.parts if is_new(p) and not p["name"].startswith(("Riemen_GT2",))]
    for p in ctx: p["bb"] = p["shape"].BoundingBox()
    luft = {}
    for p in new:
        b = p["shape"].BoundingBox()
        for q in ctx:
            if q["asm"] == "Rahmen" and q["name"].startswith(("Turm_", "Bodenplatte", "Schienentraeger", "Schiene_", "Schraube_Turm", "Schraube_Schiene", "Nutenstein_Schienen", "Schraube_Schienen")): continue
            bb = q["bb"]; lim = 25.0
            if bb.xmin > b.xmax + lim or bb.xmax < b.xmin - lim or bb.ymin > b.ymax + lim or bb.ymax < b.ymin - lim or bb.zmin > b.zmax + lim or bb.zmax < b.zmin - lim: continue
            d = dist(p["shape"], q["shape"]); k = p["name"].split("_")[0]
            if d < luft.get(k, (lim, ""))[0]: luft[k] = (round(d, 1), q["name"])
    res["luft_ref"] = luft; print(luft)
    save({"umfeld": res}); return res
def kopf():
    from . import head12 as H
    o = load(); A0 = RB.build("ref"); new = [p for p in A0.parts if is_new(p) and not p["name"].startswith("Bettschlitten_")]     # feste Antriebsteile (Schlitten bewegt sich mit dem Bett)
    for p in new: p["bb"] = p["shape"].BoundingBox()
    res = {}; best = (99.0, "", "")
    for pose in C7.POSES:
        A = H.build(pose); hp = [p for p in A.parts if p["grp"] in ("Kopf", "Arme")]; m = (99.0, "", "")
        for p in hp:
            b = p["shape"].BoundingBox()
            for q in new:
                bb = q["bb"]; lim = 40.0
                if bb.xmin > b.xmax + lim or bb.xmax < b.xmin - lim or bb.ymin > b.ymax + lim or bb.ymax < b.ymin - lim or bb.zmin > b.zmax + lim or bb.zmax < b.zmin - lim: continue
                d = dist(p["shape"], q["shape"])
                if d < m[0]: m = (round(d, 1), p["name"], q["name"])
        res[pose] = m; best = min(best, m); print(pose, m, flush=True)
    save({"kopf": dict(lagen=res, kleinster=best)}); return res
if __name__ == "__main__":
    w = sys.argv[1] if len(sys.argv) > 1 else "bett"
    dict(bett=bett, umfeld=umfeld, kopf=kopf)[w]()
