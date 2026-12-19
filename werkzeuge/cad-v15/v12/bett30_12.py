"""D5X-TC v12 - Studie 01.12. (4): groesste Bettneigung bei groesster Druckflaeche ohne Kollision.  NUR Rechnung, kein Eingriff in die CAD-Module.
python3 -m v12.bett30_12 mech|raum|kopf      ->  v12/out/bett30_12.json
mech: 3-PRS-Bett (Kugelkreis rs, Drehgelenk rr, Strebe ls) - Hub, Strebenneigung, Bauraum unten / oben.
raum: Duese (Kopf senkrecht) ueber dem geneigten Bett - Kinematik, Tuerme, Kammer, Docks, Wagenhub (Kapselmodell der Reichweitenstudie reach12).
kopf: wie weit darf der Kopf gegen eine ebene Flaeche unter der Duese geneigt sein (exakte Koerper des Kopfes)."""
import os, sys, json, math
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); JS = os.path.join(HERE, "out", "bett30_12.json")
def load(): return json.load(open(JS)) if os.path.exists(JS) else {}
def save(k, v): o = load(); o[k] = v; json.dump(o, open(JS, "w"), ensure_ascii=False, indent=1)
TOW = (120.0, 240.0, 0.0)                      # v5-Rechenrahmen
RS, ZS = 270.0, -20.0
Z_FK = -263.0                                  # Oberkante Festlager FK10 (Bodenplatte -290 + 27)
RAIL0 = -212.0                                 # Unterkante der Turmschienen
def mech():
    from v5.kin5 import Bed3PRS
    out = {}
    for rs in (270.0, 240.0):
        for ls, rr in ((60.0, rs), (60.0, rs - 23.0), (75.0, rs - 15.0), (90.0, rs - 8.0), (90.0, rs - 15.0), (120.0, rs - 12.0)):
            bed = Bed3PRS(tow=TOW, center=(0.0, 0.0), rs=rs, zs=ZS, rr=rr, ls=ls)
            for tmax in (20.0, 25.0, 30.0, 35.0):
                zh = []; lean = []; sh = 0.0; sz = []; quer = []
                for tilt in np.arange(0.0, tmax + 0.1, 2.5):
                    for az in range(0, 360, 5):
                        try: bd = bed.solve(float(az), float(tilt), 0.0)
                        except Exception: zh.append(float("nan")); continue
                        zh += list(bd["zh"]); lean += list(bd["lean"]); sh = max(sh, float(np.hypot(*bd["p"][:2]))); sz += list(bd["S"][:, 2])
                        for i in range(3):
                            hp = np.array([rr * bed.u[i][0], rr * bed.u[i][1], bd["zh"][i]]); e = (bd["S"][i] - hp) / ls; quer.append(math.degrees(math.asin(min(1.0, abs(e @ (bd["R"] @ bed.t[i]))))))
                zh = np.array(zh); ok = bool(np.all(np.isfinite(zh)))
                d = dict(ok=ok)
                if ok:
                    z0 = ZS - math.sqrt(ls ** 2 - (rs - rr) ** 2)                 # Drehgelenk bei ebenem Bett
                    d.update(gelenk_z=(round(float(zh.min()), 1), round(z0, 1), round(float(zh.max()), 1)), hub=(round(float(zh.min() - z0), 1), round(float(zh.max() - z0), 1)), neigung_strebe=(round(float(min(lean)), 1), round(float(max(lean)), 1)),
                             neigung_eben=round(math.degrees(math.asin((rs - rr) / ls)), 1), quer=round(max(quer), 1), mitte_wandert=round(sh, 1), kugel_z=(round(min(sz), 1), round(max(sz), 1)))
                    # Schlitten v12: Mutter unten (tiefster Punkt 56 unter dem Drehgelenk, Mutter oben bis 17 unter dem Gelenk), Wagen Mitte +35 (+-29,5)
                    d["v12_schlitten"] = dict(luft_festlager=round(float(zh.min()) - 56.0 - Z_FK, 1), gewinde_bis=round(float(zh.max()) - 17.0 + 3.0, 1), luft_schiene=round(float(zh.min()) + 5.5 - RAIL0, 1))
                    # Schlitten neu: Mutter angehoben (ZN so, dass 3 Luft zum Festlager bleiben, mindestens aber Arm -12), Wagen so hoch wie noetig
                    zn = max(-44.0, Z_FK + 3.0 + 12.0 - float(zh.min())); low = min(zn - 12.0, -12.0)
                    d["neu_schlitten"] = dict(ZN=round(zn, 1), luft_festlager=round(float(zh.min()) + low - Z_FK, 1), gewinde_bis=round(float(zh.max()) + zn + 27.0 + 3.0, 1), gewinde_L=round(float(zh.max()) + zn + 30.0 - Z_FK, 0),
                                              wagen_mitte=round(max(35.0, RAIL0 + 3.0 + 29.5 - float(zh.min())), 1), schlitten_oben=round(float(zh.max()) + max(35.0, RAIL0 + 3.0 + 29.5 - float(zh.min())) + 37.0, 1))
                out[f"rs{rs:.0f} ls{ls:.0f} rr{rr:.0f} t{tmax:.0f}"] = d
    save("mech", out)
    for k, d in out.items():
        if not d["ok"]: print(k, "NICHT LOESBAR"); continue
        print(k, "Gel", d["gelenk_z"], "Hub", d["hub"], "Str", d["neigung_strebe"], "eben", d["neigung_eben"], "quer", d["quer"], "| v12:", d["v12_schlitten"], "| neu:", d["neu_schlitten"])
    return out
def _rc():
    av = sys.argv[:]; sys.argv = sys.argv[:1]
    from . import reach12 as RC
    sys.argv = av; return RC
def raum(zc_min="425", dz_spann="0", tilts="0,15,20,25,30", tag=""):
    """Duese ueber dem geneigten Bett (Kopf senkrecht im Raum).  Je Neigung: alle Neigerichtungen (30 Grad Schritt) x Bettpunkte (r, phi, h).
    Frei = Armwinkel, Luft >= 8 zu Tuermen / Kammer / Docks, Wagenhub >= zc_min.  dz_spann: Spannbock / Umlenkrolle um diesen Betrag tiefer.
    Auswertung je Lage des Punktes zur Neigerichtung: 0 = Punkt liegt auf der angehobenen Seite, 90 = seitlich, 180 = auf der abgesenkten Seite."""
    RC = _rc(); from v5.kin5 import Bed3PRS
    zc_min = float(zc_min); dz = float(dz_spann); M = RC.M
    if dz:
        for i in range(len(RC.TR)):
            if RC.TR[i] == 22.0: RC.TA[i, 2] -= dz; RC.TB[i, 2] -= dz
            elif RC.TR[i] == 9.0 and RC.TA[i, 2] == 330.0: RC.TA[i, 2] -= dz          # Riemen laeuft tiefer
    bed = Bed3PRS(tow=M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=262.0, ls=90.0)
    HS = (0.3, 25.0, 50.0, 100.0, 150.0, 200.0, 250.0, 300.0, 350.0, 400.0, 450.0, 500.0); RR = (0.0, 60.0, 105.0, 140.0, 175.0, 190.0, 200.0, 210.0); REL = (0, 30, 60, 90, 120, 150, 180); out = {}
    for tilt in [float(t) for t in tilts.split(",")]:
        G = np.zeros((len(HS), len(RR), len(REL)), int); why = {}; zmin = 9e9; n = 0
        for az in (range(0, 360, 30) if tilt else (0,)):
            bd = bed.solve(float(az), tilt, 0.0); R = bd["R"]; up = math.degrees(math.atan2(R[2, 1], R[2, 0])) if tilt else 0.0       # Richtung (im Bett-System), die nach oben geht
            for ih, h in enumerate(HS):
                for ir, r in enumerate(RR):
                    for ph in (range(0, 360, 30) if r else (0,)):
                        p = bd["p"] + R @ np.array([r * math.cos(math.radians(ph)), r * math.sin(math.radians(ph)), h]); n += 1
                        q = RC.pose(tuple(p)); g = 0
                        if q is None or q["theta"] > M.THETA_MAX: g = 1
                        elif q["tow"] < RC.AIR: g = 2
                        elif q["wall"] < RC.AIR: g = 6
                        elif q["dock"] < RC.AIR: g = 3
                        elif q["zc"][1] > M.ZC_MAX: g = 4
                        elif q["zc"][0] < zc_min: g = 5
                        if q is not None and g in (0, 5): zmin = min(zmin, q["zc"][0])
                        if g:
                            why[g] = why.get(g, 0) + 1
                            if r == 0.0: G[ih, ir, :] += 1
                            else:
                                d = abs((ph - up + 180.0) % 360.0 - 180.0); G[ih, ir, int(round(d / 30.0))] += 1
        def rfree(sel):
            o = []
            for ih in range(len(HS)):
                k = 0
                while k < len(RR) and G[ih, k][sel].sum() == 0: k += 1
                o.append(RR[k - 1] if k else -1.0)
            return o
        res = dict(alle=rfree(slice(0, 7)), angehoben=rfree(slice(0, 3)), seitlich=rfree(slice(3, 4)), abgesenkt=rfree(slice(4, 7)))
        out[f"{tilt:.0f}"] = dict(lagen=n, r_frei=res, gruende={str(k): v for k, v in why.items()}, wagen_z_min=round(zmin, 0), gesperrt=G.tolist())
        print(tilt, {k: [int(x) for x in v] for k, v in res.items()}, "Gruende", why, "zc_min", round(zmin), flush=True)
        save(f"raum_zc{zc_min:.0f}_dz{dz:.0f}{tag}", dict(HS=HS, RR=RR, REL=REL, erg=out, legende="1 Armwinkel / unerreichbar, 2 Turm, 6 Kammerwand, 3 Dockseite, 4 Wagen oben, 5 Wagen unten"))
    return out
def kopf():
    """Kopf (exakte Koerper v12: INDX mit Werkzeug, CPAP-Kanaele, Traeger, Platte, Schlauchstueck) gegen eine ebene Flaeche, die um th gegen die Duese geneigt ist:
    kleinster Abstand Duesenspitze - Flaeche (= Bauteilhoehe an dieser Stelle), ab dem nichts anstoesst (2 mm Luft)."""
    os.environ["D5X_VAR"] = "v12"
    from v7 import cad7 as C7
    from . import head12 as H
    A = H.build("ref"); sp = C7.POSES["ref"]; tK = C7.RZ @ C7.v5(sp["tcp"]); V = []; names = []
    for p in A.parts:
        if p["grp"] != "Kopf": continue
        if any(k in p["name"] for k in ("Schraube", "Scheibe", "Mutter", "Kugelbolzen", "Stift")): continue
        sh = p["shape"]; vs, _ = sh.tessellate(0.3); v = np.array([[q.x, q.y, q.z] for q in vs]) - tK; V.append(v); names.append((p["name"], round(float(v[:, 2].min()), 1)))
    V = np.vstack(V); V = V[V[:, 2] > 1.0]; out = dict(teile=names); DIR = dict(hinten_Turm_C=90.0, vorn_Tuer=270.0, seitlich=0.0)
    tab = {}
    for th in (5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 35.0, 45.0, 55.0, 65.0):
        s, c = math.sin(math.radians(th)), math.cos(math.radians(th)); row = {}
        hall = [float((s * (V[:, 0] * math.cos(math.radians(a)) + V[:, 1] * math.sin(math.radians(a))) - c * V[:, 2]).max()) + 2.0 for a in range(0, 360, 5)]
        for nm, a in DIR.items(): row[nm] = round(max(0.0, hall[int(a) // 5], hall[(int(a) + 180) % 360 // 5] if nm == "seitlich" else -9), 1)
        row["schlechteste_Richtung"] = round(max(0.0, max(hall)), 1); row["beste_Richtung"] = round(max(0.0, min(hall)), 1); tab[f"{th:.0f}"] = row; print(th, row, flush=True)
    out["hoehe_min_mm"] = tab; save("kopf_gegen_flaeche", out); print(names); return out
LS_N, RR_N, ZN_N, WM_N, L_SCR_N = 90.0, 262.0, -18.0, 50.0, 316.0          # Vorschlag: Strebe, Drehgelenk-Radius, Mutternsitz, Wagenmitte, Gewindelaenge
def gelenk(tmax="30"):
    """Kreuzgelenk am Bettstern (feste Achse tangential am Stern, Strebe mit Drehlager): Winkel um die feste Achse (alpha) und um die zweite Achse (beta)."""
    from v5.kin5 import Bed3PRS
    bed = Bed3PRS(tow=TOW, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RR_N, ls=LS_N); al = []; be = []
    for tilt in np.arange(0.0, float(tmax) + 0.1, 2.5):
        for az in range(0, 360, 5):
            bd = bed.solve(float(az), float(tilt), 0.0)
            for i in range(3):
                hp = np.array([RR_N * bed.u[i][0], RR_N * bed.u[i][1], bd["zh"][i]]); e = bd["R"].T @ ((hp - bd["S"][i]) / LS_N)          # Strebe (Kugel -> Drehgelenk) im Bett-System
                be.append(math.degrees(math.asin(e @ bed.t[i]))); al.append(math.degrees(math.atan2(e @ bed.u[i], -e[2])))
    o = dict(alpha=(round(min(al), 1), round(max(al), 1)), beta=(round(min(be), 1), round(max(be), 1))); save(f"bettgelenk_{tmax}", o); print(o); return o
def umfeld(tilt="30", lb="25", la="15"):
    """Exakte Koerper: geneigtes Bett (Platte, Stern, Daemmung ...) und neuer Bettantrieb (Huelle Schlitten, laengere Spindel, Strebe) gegen Rahmen, Kammer, Schaltschrank, Kabel (alles Feste)."""
    os.environ["D5X_VAR"] = "v12"
    import importlib, cadquery as cq
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from v7 import cad7 as C7
    from v5.kin5 import Bed3PRS
    from . import bed12 as B, frame12 as F
    from .frame12 import tw
    tilt = float(tilt); env = []
    for m in ("frame", "chamber", "elec", "cable"):
        A = importlib.import_module("v12." + m + "12").build()
        for p in A.parts: env.append(dict(name=m + ":" + p["name"], shape=p["shape"], bb=p["shape"].BoundingBox()))
        print(m, len(A.parts), flush=True)
    def dmin(a, lim=25.0, skip=()):
        ba = a.BoundingBox(); best = []
        for p in env:
            bb = p["bb"]
            if any(k in p["name"] for k in skip): continue
            if bb.xmin > ba.xmax + lim or bb.xmax < ba.xmin - lim or bb.ymin > ba.ymax + lim or bb.ymax < ba.ymin - lim or bb.zmin > ba.zmax + lim or bb.zmax < ba.zmin - lim: continue
            e = BRepExtrema_DistShapeShape(a.wrapped, p["shape"].wrapped)
            if e.IsDone() and e.Value() < lim: best.append((round(e.Value(), 1), p["name"]))
        return sorted(best)[:6]
    box = lambda x0, x1, y0, y1, z0, z1: cq.Workplane("XY").box(x1 - x0, y1 - y0, z1 - z0, centered=False).translate((x0, y0, z0)).val()
    bedN = Bed3PRS(tow=C7.M.TOW_ANG, center=(0.0, 0.0), rs=RS, zs=ZS, rr=RR_N, ls=LS_N); out = {}; zmn, zmx = 9e9, -9e9
    for az in range(0, 360, 30):
        C7.POSES["_t"] = dict(C7.POSES["ref"], bed=(float(az), tilt)); A = B.build("_t"); bedp = [p["shape"] for p in A.parts if p["grp"] == "Bett"]; comp = cq.Compound.makeCompound(bedp)
        bd = bedN.solve(float(az) - 90.0, tilt, 0.0); r = dict(bett_gegen_fest=dmin(comp, float(lb), skip=("cable:",))[:3], bett_gegen_kabel=dmin(comp, 5.0)[:3]); zmn = min(zmn, float(bd["zh"].min())); zmx = max(zmx, float(bd["zh"].max()))
        sl = []
        for i, n in enumerate("ABC"):                                     # neuer Schlitten in dieser Lage (Huellkoerper) gegen das geneigte Bett
            R, _ = F.tower_frame(n); zh = float(bd["zh"][i]); S = C7.RZ @ bd["S"][i]
            assert abs(np.linalg.norm(S - tw(n, (0, 400.0 - RR_N, zh))) - LS_N) < 1e-3
            hull = cq.Compound.makeCompound([box(-44, 44, 36, 46, WM_N - 37, WM_N + 37), box(-12, 12, 46, 400.0 - RR_N + 9, -12, 12), box(-23, 23, 78 - 23, 78 + 23, ZN_N - 12, ZN_N + 30)])
            from .norm12 import loc
            hull = hull.moved(loc(R, tw(n, (0, 0, zh)))); e = BRepExtrema_DistShapeShape(hull.wrapped, comp.wrapped); sl.append(round(e.Value(), 1))
            c = tw(n, (0, 78.0, 0)); spi = cq.Solid.makeCylinder(6.0, L_SCR_N + 6.0, cq.Vector(float(c[0]), float(c[1]), Z_FK), cq.Vector(0, 0, 1)); e = BRepExtrema_DistShapeShape(spi.wrapped, comp.wrapped); sl.append(round(e.Value(), 1))
        r["schlitten_spindel_gegen_bett"] = min(sl); out[str(az)] = r; print(az, r, flush=True); save(f"umfeld_{tilt:.0f}_{lb}", out)
    dr = {}
    for n in "ABC":                                                       # ueberstrichener Raum des neuen Antriebs gegen alles Feste
        R, _ = F.tower_frame(n); c = tw(n, (0, 78.0, 0)); from .norm12 import loc
        sw = cq.Compound.makeCompound([box(-44, 44, 36, 46, zmn + WM_N - 37, zmx + WM_N + 37), box(-12, 12, 46, 400.0 - RR_N + 9, zmn - 12, zmx + 12), box(-23, 23, 55, 101, zmn + ZN_N - 12, zmx + ZN_N + 30)]).moved(loc(R, tw(n, (0, 0, 0))))
        spi = cq.Solid.makeCylinder(6.0, L_SCR_N + 6.0, cq.Vector(float(c[0]), float(c[1]), Z_FK), cq.Vector(0, 0, 1))
        dr[n] = dict(schlitten=dmin(sw, float(la), skip=("Schiene", "Fuehrungswagen"))[:4], spindel=dmin(spi, float(la))[:3]); print(n, dr[n], flush=True)
    out["antrieb_neu"] = dr; out["gelenk_z"] = (round(zmn, 1), round(zmx, 1)); save(f"umfeld_{tilt:.0f}_{lb}", out); return out
if __name__ == "__main__": globals()[sys.argv[1]](*sys.argv[2:])
