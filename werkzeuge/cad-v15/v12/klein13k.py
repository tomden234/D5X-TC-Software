"""D5X-TC Studie v13k - wie klein kann der Drucker werden (Druckflaeche D 420 x 500 bleibt)?  Vereinfachtes Modell: Hexapod-Kinematik (v5.kin5.Hexa) mit freien Massen
Turmradius RT, Armlaenge L, Lage der Kopfgelenke B; Bedingungen: Armwinkel <= 68 Grad, Kopfgelenke 54 vor der Turmflaeche (RT - 54), Wagen ueber dem Spannbock (ZC_MIN je Bettneigung),
Bettbein: aeusserste Wagenlage + 115 <= RT.  Aussenmasse mit den Abstaenden des Modells v12.   python3 -m v12.klein13k"""
import os, sys, math, json, itertools
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from v5.kin5 import Hexa, Bed3PRS, rot_tilt
from . import bett13j as J, kraft12 as KR
G = J.G; M = J.M; OUT = G.OUT; TH = M.THETA_MAX
B0 = np.array(M.EFF_J, float); DOCK = [(np.array(t, float), (np.eye(3) if R is None else R)) for t, R, k in KR.poses() if k == "dock"]
def u3(a): return np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0])
def bett(T, RS=240.0, ZS=J.ZS):
    """-> groesster Kugelradius, tiefste / hoechste Kugel, Wandern der Mitte bei Neigung T (ohne Anheben)"""
    bed = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RS, ls=900.0); r = []; z = []; w = 0.0
    for az in range(0, 360, 5):
        bd = bed.solve(float(az), float(T), 0.0); w = max(w, float(np.hypot(*bd["p"][:2])))
        for i in range(3): r.append(float(bd["S"][i] @ u3(M.TOW_ANG[i]))); z.append(float(bd["S"][i, 2]))
    return dict(r_max=max(r), r_min=min(r), z_min=min(z), z_max=max(z), wandern=w, bed=bed)
def pruef(RT, L, B, T=0.0, H=0.0, RS=240.0, hoehe=500.0, dx=0.0):
    hx = Hexa(tow=M.TOW_ANG, center=(M.CX, 0.0), L=L, r_car=RT - M.C_OFF, p_car=M.P_CAR, h=M.H_FRAME, B=B); bt = bett(T, RS); zc_min = bt["z_max"] + 118.4 + 183.0 if T else 300.0
    zc_min = max(zc_min, 300.0); bad = {}; zmax = 0.0; n = 0
    def one(p, R, tag):
        nonlocal zmax, n
        if bad: return
        n += 1
        try: q = hx.ik(tuple(p), R)
        except Exception: q = None
        if q is None or not np.all(np.isfinite(q["zc"])): bad[tag] = bad.get(tag, 0) + 1; return
        zc = np.asarray(q["zc"], float); Bw = np.asarray(q["Bw"], float)
        if float(np.max(q["theta"])) > TH or zc.min() < zc_min or max(float((Bw @ u3(a)).max()) for a in M.TOW_ANG) > RT - 54.0: bad[tag] = bad.get(tag, 0) + 1; return
        zmax = max(zmax, float(zc.max()))
    for p, R in DOCK: one(p + np.array([dx, 0.0, 0.0]), R, "dock")
    for z in (0.3, hoehe / 2, hoehe):
        for r in (0.0, 105.0, 175.0, 210.0):
            for ip in range(12 if r else 1): one(np.array([r * math.cos(ip * math.pi / 6), r * math.sin(ip * math.pi / 6), z]), np.eye(3), "eben")
    for ia in range(12):
        psi = 30.0 * ia
        if T:
            bd = bt["bed"].solve(psi + 180.0, float(T), 0.0)
            for h in (100.0, 150.0):
                for r in (0.0, 105.0):
                    for ip in range(12 if r else 1): one(bd["p"] + bd["R"] @ np.array([r * math.cos(ip * math.pi / 6), r * math.sin(ip * math.pi / 6), h]), np.eye(3), "bett")
        if H:
            for h in (50.0, 200.0):
                for r in (0.0, 105.0, 140.0):
                    for ip in range(12 if r else 1): one(np.array([r * math.cos(ip * math.pi / 6), r * math.sin(ip * math.pi / 6), h]), rot_tilt(psi, float(H)), "kopf")
    return dict(ok=not bad, bad=bad, zc_max=zmax, zc_min=zc_min, n=n, bett=bt)
def klein(B, T, H, RS=240.0, hoehe=500.0, dx=0.0):
    """Kleinster Turmradius und dazu kleinste Armlaenge, mit der alle Pflichtlagen gehen."""
    bt = bett(T, RS); e = max(float((B @ u3(a)[:2]).max()) for a in M.TOW_ANG); RT0 = math.ceil(max(bt["r_max"] + 115.0, 210.0 + e + 54.0) / 5.0) * 5.0
    for RT in np.arange(RT0, 426.0, 5.0):
        for L in np.arange(420.0, 601.0, 20.0):
            q = pruef(RT, L, B, T, H, RS, hoehe, dx)
            if q["ok"]: return dict(RT=float(RT), L=float(L), zc_max=q["zc_max"], zc_min=q["zc_min"], grenze_bett=bt["r_max"] + 115.0, grenze_kopf=210.0 + e + 54.0, z_kugel_min=bt["z_min"], wandern=bt["wandern"])
    return None
def masse(c, dx=0.0, schrank=True, box=True):
    """Aussenmasse mit den Abstaenden des Modells v12: Rahmen 1014 x 951 bei RT 400 (Front 443,5 vor der Mitte, mit dx naeher), Verkleidung + 34; Schaltschrank + 185, Filamentbox + 233 Tiefe;
    Deckel 143 + 26 Reserve ueber dem hoechsten Wagen; Boden 95 unter der tiefsten Kugel, Sockel 155."""
    RT = c["RT"]; br = 2 * (RT * math.cos(math.radians(30)) + 140.6) + 40 + 34; tf = (443.5 - dx) + RT + 67 + 40
    return dict(breite=round(br), rahmen_tief=round(tf), tief=round(tf + (185 if schrank else 0) + (233 if box else 0)), hoch=round(c["zc_max"] + 169.0 - (c["z_kugel_min"] - 250.0)))
def studie():
    out = {}; Bz = B0 - np.array([60.0, 0.0]); Bh = B0 - np.array([30.0, 0.0])
    k0 = pruef(400.0, 570.0, B0, 40.0, 20.0); print("Stand:", k0["ok"], k0["bad"], round(k0["zc_max"]), round(k0["zc_min"]), flush=True)
    for eff, B in (("jetzt", B0), ("mittig", Bz)):
        for dx in (0.0, 62.0):
            for T, H, RS in ((40, 20, 240.0), (30, 20, 215.0), (20, 10, 215.0), (0, 0, 215.0)):
                c = klein(B, T, H, RS, 500.0, dx); k = f"{eff}|{dx:.0f}|{T}|{H}|{RS:.0f}"
                if c is None: out[k] = None; print(k, "geht nicht", flush=True); continue
                c["masse"] = masse(c, dx); out[k] = c; m = c["masse"]; print(k, "RT", c["RT"], "L", c["L"], "zc", round(c["zc_max"]), "| B", m["breite"], "T", m["rahmen_tief"], m["tief"], "H", m["hoch"], "| Grenzen Bett/Kopf", round(c["grenze_bett"]), round(c["grenze_kopf"]), flush=True)
    json.dump(out, open(os.path.join(OUT, "klein13k.json"), "w"), indent=1); return out
if __name__ == "__main__":
    globals()[(sys.argv[1:] or ["studie"])[0]](*sys.argv[2:])
