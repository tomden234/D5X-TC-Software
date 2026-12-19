"""D5X-TC v12 - Studie 01.12. (3): Bett mit groesserer Neigung (Kopf-Reichweite, Schlitten gegen Delta-Wagen, Gelenkwinkel), Kreuzgelenke am Kopf gegen die Docks.
D5X_VAR=v12 python3 -m v12.nachtrag2_12 bett|docks     ->  v12/out/nachtrag2_12.json   (NUR Rechnung, kein Eingriff in die CAD-Module)"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v7 import cad7 as C7
from v5.kin5 import Bed3PRS
from . import kraft12 as KR
M = C7.M; JS = os.path.join(os.path.dirname(__file__), "out", "nachtrag2_12.json")
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
KOPF_SENKRECHT_ZUM_BETT = False                      # False: Kopf bleibt senkrecht im Raum (Duese steht dann um die Bettneigung schraeg zum Bett)
def bett():
    """Bett um tilt geneigt (alle Richtungen), Kopf senkrecht zur Bettflaeche: erreicht der Kopf die ganze Druckflaeche D 420?  Wagenhoehen, Gelenkwinkel, Abstand Bettschlitten / Delta-Wagen."""
    _, hx = KR.D.setup(); axE, axC, _ = KR.frames(); out = {}
    for nm, ls, rr in (("Strebe 60 (v12)", 60.0, 270.0), ("Strebe 90, Drehgelenk R 262", 90.0, 262.0)):
        bed = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=M.BED_RS, zs=M.BED_ZS, rr=rr, ls=ls)
        for tilt in (15.0, 20.0, 25.0, 30.0):
            fail = 0; n = 0; zc = []; thE = thC = 0.0; gap = 9e9; q = []; lean = []; quer = []
            for az in range(0, 360, 20):
                bd = bed.solve(float(az), tilt, 0.0); R = bd["R"]; q += list(bd["q"]); lean += list(np.abs(bd["lean"]))
                for i in range(3):
                    S = bd["S"][i]; u = bed.u[i]; hp = np.array([bed.rr * u[0], bed.rr * u[1], bd["zh"][i]]); e = (S - hp) / np.linalg.norm(S - hp); quer.append(math.degrees(math.asin(abs(e @ (R @ bed.t[i])))))
                for r in (0.0, 105.0, 160.0, 210.0):
                    for ph in (range(0, 360, 30) if r else (0,)):
                        for zz in (0.3, 150.0):
                            p = bd["p"] + R @ np.array([r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)), zz]); n += 1
                            Rk = R if KOPF_SENKRECHT_ZUM_BETT else np.eye(3)
                            try: k = hx.ik(p, Rk)
                            except Exception: k = None
                            if k is None or not np.all(np.isfinite(k["zc"])): fail += 1; continue
                            zc.append(np.asarray(k["zc"]))
                            for j in range(6):
                                a = np.asarray(k["arm"][j], float); a /= np.linalg.norm(a); thE = max(thE, KR.ang(Rk.T @ a, axE[j])); thC = max(thC, KR.ang(a, axC[j]))
                                tw = j // 2; gap = min(gap, float(k["zc"][j]) - 32.0 - (float(bd["zh"][tw]) + 72.0))          # Unterkante Delta-Wagen (-32) gegen Oberkante Bettschlitten (+72 ueber dem Drehgelenk)
            zc = np.array(zc) if zc else np.zeros((1, 6))
            out[f"{nm}, Bett {tilt:.0f} Grad"] = dict(lagen=n, nicht_erreichbar=fail, wagen_z=(round(float(zc.min()), 0), round(float(zc.max()), 0)), winkel_kopf_max=round(thE, 1), winkel_wagen_max=round(thC, 1),
                                                     abstand_bettschlitten_deltawagen_mm=round(gap, 0), hub=(round(min(q), 1), round(max(q), 1)), strebe_max_grad=round(max(lean), 1), quer_max_grad=round(max(quer), 1))
            print(nm, tilt, out[f"{nm}, Bett {tilt:.0f} Grad"], flush=True)
    o = load(); o["bett_neigung"] = out; o["bett_konstanten"] = dict(Z_PL=-290.0, gewinde_SFU1204=245.0, mutter=35.0, wagen_z_v12=KR.load().get("zc_bereich")); json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1); return out
def docks(poses=("dock3", "dock0", "dockN", "vor_dock3", "leer_rand"), lim=15.0):
    """Kreuzgelenke (Option C) am Kopf gegen Docks, geparkte Werkzeuge, Boegen: kleinster Abstand in den Andocklagen (nur Teile, deren Huellquader naeher als lim liegt)."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from . import head12 as H, gelenk3d12 as G
    from .norm12 import loc
    W = json.load(open(KR.JS))["C_kreuzgelenk"]["kopf"]; Cp = G.C_parts(80.0); o = load(); out = o.get("docks", {})
    def dmin(a, parts):
        d = lim; nm = f"> {lim:.0f}"; ba = a.BoundingBox()
        for p in parts:
            bb = p["bb"]
            if bb.xmin > ba.xmax + lim or bb.xmax < ba.xmin - lim or bb.ymin > ba.ymax + lim or bb.ymax < ba.ymin - lim or bb.zmin > ba.zmax + lim or bb.zmax < ba.zmin - lim: continue
            e = BRepExtrema_DistShapeShape(a.wrapped, p["shape"].wrapped)
            if e.IsDone() and e.Value() < d: d = e.Value(); nm = p["name"]
        return (round(d, 1), nm)
    for pose in poses:
        A = H.build(pose); dk = [dict(name=p["name"], shape=p["shape"], bb=p["shape"].BoundingBox()) for p in A.parts if p["grp"] == "Docks"]; sp = C7.POSES[pose]
        Rh = C7.rot_tilt(sp["head"][0] - 90.0, sp["head"][1]); tcp5 = C7.v5(sp["tcp"]); k = C7.HX.ik(tcp5, Rh); RK = C7.RZ @ Rh; tK = C7.RZ @ tcp5; dC = (lim, f"> {lim:.0f}")
        for j in range(6):
            c = np.array([M.EFF_J[j][0], M.EFF_J[j][1], M.H_FRAME]); a = np.asarray(C7.AXE[j], float); a /= np.linalg.norm(a); u = Rh.T @ np.asarray(k["arm"][j], float); u /= np.linalg.norm(u)
            Rb, Rc, Rf, al, be = G.C_frames(a, np.asarray(W[j]["achse2"], float), u); cw = RK @ c + tK
            dC = min(dC, dmin(Cp["movc"].moved(loc(RK @ Rf, cw)), dk), dmin(Cp["fixc"].moved(loc(RK @ Rb, cw)), dk))
        out[pose] = dict(kreuzgelenk_C=dC, dockteile=len(dk)); print(pose, out[pose], flush=True); o["docks"] = out; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1)
    return out
def groesser():
    """Flaches Bett, Kopf senkrecht: Gelenkwinkel und Wagenhoehen, wenn die Druckflaeche ueber D 420 hinaus waechst."""
    _, hx = KR.D.setup(); axE, axC, _ = KR.frames(); out = {}
    for r in (210.0, 225.0, 240.0, 255.0):
        thE = thC = 0.0; fail = 0; zc = []
        for az in range(0, 360, 10):
            for z in (0.3, 250.0, 500.0):
                p = (r * math.cos(math.radians(az)), r * math.sin(math.radians(az)), z)
                try: k = hx.ik(p, np.eye(3))
                except Exception: k = None
                if k is None or not np.all(np.isfinite(k["zc"])): fail += 1; continue
                zc.append(np.asarray(k["zc"]))
                for j in range(6):
                    a = np.asarray(k["arm"][j], float); a /= np.linalg.norm(a); thE = max(thE, KR.ang(a, axE[j])); thC = max(thC, KR.ang(a, axC[j]))
        zc = np.array(zc); out[f"Druckflaeche D {2 * r:.0f}"] = dict(nicht_erreichbar=fail, winkel_kopf=round(thE, 1), winkel_wagen=round(thC, 1), wagen_z=(round(float(zc.min())), round(float(zc.max()))), armwinkel_theta=None)
        print(f"D {2 * r:.0f}", out[f"Druckflaeche D {2 * r:.0f}"], flush=True)
    o = load(); o["groessere_flaeche"] = out; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1); return out
if __name__ == "__main__" and sys.argv[1] == "alles": bett(); groesser(); docks()
if __name__ == "__main__" and sys.argv[1] != "alles": globals()[sys.argv[1]]()
