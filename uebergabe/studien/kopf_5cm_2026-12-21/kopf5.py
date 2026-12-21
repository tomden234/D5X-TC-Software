"""Studie Issue 17 Punkt 14: Druckkopf 5 cm hoeher (Gelenkebene 191 -> 241 mm ueber der Duese). Vereinfachtes Modell wie
fwstudie/geo.py (v15/v21: Arme 540, Turmkreis 390 mit -20, Wagengelenk 280, +-40), Wagenhub 455..1266 (printer_v15.cfg)."""
import sys, json, math
sys.path.insert(0, "/home/user/fwstudie/code")
import numpy as np, geo as G
ZMIN, ZMAX = 455.0, 1266.0
def wagen(p, hj):
    G.H_J = hj; q = G.ik(p)
    return None if q is None else q["zc"]
def zmax_print(r, hj, ang=24):
    best = 1e9
    for i in range(ang):
        a = 2*math.pi*i/ang; lo, hi = 0.0, 900.0
        for _ in range(40):
            m = (lo+hi)/2; zc = wagen((r*math.cos(a), r*math.sin(a), m), hj)
            if zc is not None and max(zc.values()) <= ZMAX: lo = m
            else: hi = m
        best = min(best, lo)
    return best
def dock_pts():
    P = []
    for T in range(10):
        x = -189.0 + 42.0*T
        for k in range(11): P.append(("dock T%d" % T, (x, -281.5 + 125.0*(1-k/10), 520.0)))
    return P
def station(): return [("station", (x, -140.0, z)) for x in (-195.0, -175.0, -159.0) for z in (23.0, 30.0, 80.0)]
res = {}
for hj in (191.0, 241.0):
    r = {"zmax_print": {str(rr): round(zmax_print(rr, hj), 1) for rr in (0, 105, 157.5, 210)}}
    worst = {}
    for name, p in dock_pts() + station():
        zc = wagen(p, hj)
        if zc is None: worst[name] = "nicht erreichbar"; continue
        m = max(zc.values()); n = min(zc.values())
        w = worst.get(name.split()[0] + (" " + name.split()[1] if " " in name else ""), None)
        key = name
        hi_, lo_ = (m, n) if not isinstance(worst.get(key), dict) else (max(m, worst[key]["max"]), min(n, worst[key]["min"]))
        worst[key] = {"max": round(hi_, 1), "min": round(lo_, 1)}
    r["anfahrten"] = worst
    r["dock_max"] = max(v["max"] for v in worst.values() if isinstance(v, dict))
    r["dock_min"] = min(v["min"] for v in worst.values() if isinstance(v, dict))
    res[str(int(hj))] = r
print(json.dumps(res, indent=1, ensure_ascii=False)[:3000])
json.dump(res, open("kopf5_ergebnis.json", "w"), indent=1, ensure_ascii=False)
