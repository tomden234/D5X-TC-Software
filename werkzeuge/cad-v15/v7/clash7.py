"""D5X-TC v7 - Abstandspruefung am CAD-Zwilling (OCC BRepExtrema) in allen Posen.  python3 -m v7.clash7 [pose,pose]"""
import json, os, sys, time
import numpy as np
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from . import cad7, machine7 as P
LIMIT = 8.0
def bb(s): b = s.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin]), np.array([b.xmax, b.ymax, b.zmax])
def gap(b1, b2): return float(np.linalg.norm(np.maximum(0, np.maximum(b1[0] - b2[1], b2[0] - b1[1]))))
def check(pose):
    parts, info = cad7.build(pose, full=False)
    tool = info["tool"]; docking = isinstance(pose, str) and ("dock" in pose or pose.startswith("leer"))
    S = {p["name"]: p["shape"] for p in parts}; B = {n: bb(s) for n, s in S.items()}; G = {p["name"]: p["grp"] for p in parts}
    names = list(S)
    head = [n for n in names if G[n] == "kopf"] + [n for n in names if n.startswith(("Arm_", "Pfannen_"))]
    bedm = [n for n in names if n in ("Infinity_Bed_Huellraum", "Foerderband_PEI", "Bettstern") or (n.startswith("Teilewanne_") and G[n] == "bett")]
    car = [n for n in names if n.startswith(("Wagen_", "Fuehrungswagen_")) and "Bett" not in n]                 # v9: Wagen fahren bis z 445 herunter -> gegen Docks / Schlaeuche pruefen
    env_car = [n for n in names if G[n] in ("dock", "bogen", "tube", "halter", "tube_fest", "kammer", "bett")]
    stat = ("dock", "tube", "bogen", "gasse", "halter", "tube_fest", "turm", "antrieb", "rahmen", "ring", "anker", "kammer", "heizung")
    env_head = [n for n in names if G[n] in stat + ("bett",) or n.startswith(("Wagen_", "Fuehrungswagen_"))]
    env_bed = [n for n in names if G[n] in stat or n.startswith(("Spindel_", "BK10_", "Bettschlitten_", "Fuehrungswagen_Bett", "Mutter_"))]
    res = []
    def pair(a, b, kind="k"):
        if gap(B[a], B[b]) > 40.0: return
        res.append((round(BRepExtrema_DistShapeShape(S[a].wrapped, S[b].wrapped).Value(), 1), a, b, kind))
    sidx = int(round(info["tcp7"][0] / P.PITCH + (P.N_SLOTS - 1) / 2.0)); kk = sidx - (P.N_SLOTS - P.N_TOOLS) // 2
    skip = {f"Dock_Platz{sidx+1}"} if docking else set()
    if tool is not None: skip.add(f"Schlauch_frei_T{tool+1}")
    if docking and tool is None and 0 <= kk < P.N_TOOLS: skip |= {f"Werkzeug_T{kk+1}", f"Fuehrungsbogen_T{kk+1}", f"Fuehrungsrohr_T{kk+1}", f"Schlauch_frei_T{kk+1}"}
    for a in head:
        for b in env_head:
            if a.startswith(("Arm_", "Pfannen_")) and b.startswith(("Wagen_", "Fuehrungswagen_")) and b.split("_")[1][:2] == a.split("_")[1][:2]: continue
            if b in skip: continue
            if a.startswith("Kugel_Effektor") and b.startswith(("Arm_", "Pfannen_")): continue
            pair(a, b)
    for a in bedm:
        for b in env_bed: pair(a, b, "b")
    for a in car:
        for b in env_car: pair(a, b, "w")
    if P.V9:        # v9: je Pose den Wert der bewegten Gruppe melden (Kopf / Wagen, bei Bettposen das Bett), nicht ein ruhendes Paar
        bed_pose = isinstance(pose, str) and pose.startswith("bett")
        res.sort(key=lambda r: ((r[3] == "b") != bed_pose, r[0]))
        return res, info
    res.sort()
    return res, info
def main():
    out = {}; t0 = time.time()
    poses = sys.argv[1].split(",") if len(sys.argv) > 1 else list(cad7.POSES)
    for pose in poses:
        res, info = check(pose); crit = sorted(r for r in res if r[0] < LIMIT)
        out[pose] = dict(min=res[0] if res else None, unter_limit=crit[:12], n=len(res), theta_max=max(info["theta"]), zc=[min(info["zc"]), max(info["zc"])], q=[min(info["q"]), max(info["q"])])
        print(f"{pose:16s} min {res[0][0]:6.1f}  {res[0][1]} / {res[0][2]}   (< {LIMIT:.0f} mm: {len(crit)})", flush=True)
        for r in crit[:5]: print("      ", r, flush=True)
    json.dump(out, open(os.path.join(cad7.OUT, f"clash_report_{P.VAR}.json"), "w"), indent=1)
    print("fertig", round(time.time() - t0), "s")
if __name__ == "__main__": main()
