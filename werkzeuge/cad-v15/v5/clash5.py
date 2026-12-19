"""D5X-TC v5 - Abstandspruefung am CAD-Zwilling (OCC BRepExtrema) in allen Posen.  python3 -m v5.clash5"""
import json, os, sys, time
import numpy as np
import cadquery as cq
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from . import cad5 as cad4
from . import machine5 as M

LIMIT = 8.0


def envshape(p):
    if "env" in p:
        e = p["env"]; R, t = p["envloc"]
        return cad4.box(*e).moved(cad4.loc(R, t))
    return p["shape"]


def bb(s):
    b = s.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin]), np.array([b.xmax, b.ymax, b.zmax])


def gap(b1, b2):
    d = np.maximum(0, np.maximum(b1[0] - b2[1], b2[0] - b1[1])); return float(np.linalg.norm(d))


def check(pose):
    parts, info = cad4.build(pose, full=False)
    tool = info["tool"]; docking = isinstance(pose, str) and pose.startswith("dock")
    S = {p["name"]: envshape(p) for p in parts}; B = {n: bb(s) for n, s in S.items()}; G = {p["name"]: p["grp"] for p in parts}
    X = {p["name"]: p["shape"] for p in parts if "env" in p}          # exakte Form (INDX, Werkzeuge) fuer den Dockbereich
    names = list(S)
    head = [n for n in names if G[n] == "kopf"] + [n for n in names if n.startswith(("Arm_", "Pfannen_"))]
    bedm = [n for n in names if n in ("Infinity_Bed_Huellraum", "Foerderband_PEI", "Bettstern")]
    stat = ("dock", "tube", "bogen", "schacht", "gasse", "turm", "antrieb", "rahmen", "ring", "anker", "kammer", "heizung", "abluft")
    env_head = [n for n in names if G[n] in stat + ("bett",) or n.startswith(("Wagen_", "Fuehrungswagen_"))]
    env_bed = [n for n in names if G[n] in stat or n.startswith(("Spindel_", "BK10_", "Bettschlitten_", "Fuehrungswagen_Bett", "Mutter_"))]
    res = []
    def pair(a, b):
        if gap(B[a], B[b]) > 40.0: return
        d = BRepExtrema_DistShapeShape(S[a].wrapped, S[b].wrapped).Value()
        if d < LIMIT and (a in X or b in X) and (G[a] in ("dock", "tube", "bogen") or G[b] in ("dock", "tube", "bogen")):
            d = BRepExtrema_DistShapeShape(X.get(a, S[a]).wrapped, X.get(b, S[b]).wrapped).Value()      # Huelle zu grob -> exakte Form
        res.append((round(d, 1), a, b))
    for a in head:
        for b in env_head:
            if a.startswith(("Arm_", "Pfannen_")) and b.startswith(("Wagen_", "Fuehrungswagen_")) and b.endswith(a.split("_")[1][:2]): continue
            if tool is not None and b == f"Schlauch_T{tool}": continue
            if docking and b in (f"Dock_T{tool}",): continue
            if a.startswith("Kugel_Effektor") and b.startswith(("Arm_", "Pfannen_")): continue
            pair(a, b)
    for a in bedm:
        for b in env_bed:
            if a == "Bettstern" and b.startswith("Kammerboden"): pass
            pair(a, b)
    res.sort()
    return res, info


def main():
    out = {}; t0 = time.time()
    poses = sys.argv[1].split(",") if len(sys.argv) > 1 else list(cad4.POSES)
    for pose in poses:
        res, info = check(pose)
        crit = [r for r in res if r[0] < LIMIT]
        out[pose] = dict(min=res[0] if res else None, unter_limit=crit, n=len(res), theta_max=max(info["theta"]), zc=[min(info["zc"]), max(info["zc"])], q=[min(info["q"]), max(info["q"])])
        print(f"{pose:13s} min {res[0][0]:6.1f}  {res[0][1]} / {res[0][2]}   (< {LIMIT:.0f} mm: {len(crit)})", flush=True)
        for r in crit[:6]: print("      ", r)
    json.dump(out, open(os.path.join(cad4.OUT, "clash_report_v5.json"), "w"), indent=1)
    print("fertig", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
