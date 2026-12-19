"""D5X-TC v15 - Huelle und Verschraubung (Auftrag 04.12.): Waende unten doppelt Polycarbonat (aussen 4, innen 3, 40 Luft), oben Alu-Verbund 4 + 40 Steinwolle + Innenblech; Decke und Boden gedaemmt;\nEINE Tuerklappe (links angeschlagen, Silikondichtung, 2 Kompressionsverschluesse rechts).  Grundlage v14: Wandscheiben mit Dichtband und Eckleisten, Frontplatte oben, Tuer mit Scharnieren / Griff / Dichtung / Tuerkontakt,
Deckel, Boden (um Knoten, Tuerme und Pfosten ausgeschnitten - geschlossen), Schrauben + Nutensteine an Knoten, Schienen, Antrieben, Dock.   python3 -m v12.huelle15"""
import math, sys, time
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta15 as D, g15 as G, head12 as H
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
from .g15 import EZ, ZB, ZT, ZF, XS, YFP, YK, XB, YBP, T_PC, T_TUER, T_FLR, T_BAND, T_IN, T_AL, W, wl, wbox, T
EX, EY = np.array([1.0, 0, 0]), np.array([0, 1.0, 0])
Y_FF = YFP - 20.0                                   # Frontflaeche der Profile (-433,5)
Z_T0, Z_T1 = ZB + 40.0, D.Z_HOLM - 24.0             # Tuerfluegel unten / oben (-71,5 ... 781): 4 Luft unter dem Tragholm der Filamentbox
Z_FS = D.Z_HOLM - 18.0                              # Unterkante der festen Frontscheibe (787)
Y_TUER = Y_FF - 2.0                                 # Tuer-Innenflaeche (2 Dichtprofil)
PCK = dict(col="#BFE3F2", alpha=0.25, wk="pc", src="Zuschnitt")
ROWS = [(ZB + 20.0, "Grundrahmen"), (ZB + 60.0, "Grundrahmen"), (D.RINGS[0], "Ring_570"), (D.RINGS[1], "Ring_1080"), (ZT - 60.0, "Kopfrahmen"), (ZT - 20.0, "Kopfrahmen")]
def _urange(i, p):
    """Strebe p in Wand i: (u0, u1) der Strebenenden."""
    q = W(i); us = [float((np.asarray(e) - q["o"]) @ q["d"]) for e in (p["mt"], p["mt"] + p["mR"][:, 2] * p["plen"])]; return min(us), max(us)
def _reihe(u0, u1, rand=28.0, tmax=185.0):
    n = max(2, int(math.ceil((u1 - u0 - 2 * rand) / tmax)) + 1); return [u0 + rand + (u1 - u0 - 2 * rand) * k / (n - 1) for k in range(n)]
def build():
    t0 = time.time(); D.fest(); PR = D._c["PR"]; A = G.Asm(); o21, o25, o27 = G.off(20.0 + T_BAND), G.off(20.0 + T_BAND + T_PC), G.off(22.0 + T_BAND + T_PC); oi20, oi23, oi21 = G.off(-20.0), G.off(-20.0 - T_IN), G.off(-20.0 - T_AL); oa20 = G.off(20.0)
    BD = dict(col="#2A2A2A", wk="epdm", src="Kaufteil (Meterware)", bez="Dichtband EPDM 15 x 1, selbstklebend"); AVK = dict(col="#3A3F47", wk="av", src="Zuschnitt"); ALK = dict(col="#C9CDD2", wk="aluin", src="Zuschnitt (Blech)"); WOK = dict(col="#D9C98A", wk="wolle", src="Zuschnitt", alpha=0.9)
    nsc = [0]; VB = [p for p in D.fest() if p["grp"] == "Verbinder"]; vbb = [np.r_[GCbb(p["shape"])] for p in VB]; ST = [p for nm, p in PR.items() if abs(p["mR"][2, 2]) > 0.9]
    def sj(size, L, o, n, along, thick, grp, typ="iso7380_1"): nsc[0] += 1; A.slot_joint(f"Schraube_{grp}_{nsc[0]:04d}", size, L, o, n, along, thick, typ=typ); A.parts[-1]["grp"] = "Schrauben"
    def frei(sh, staender=True, verb=True, g=0.4):
        """schneidet Pfosten / Tuerme und die Verbinder (Winkel, Stirnbloecke, Fussplatten) aus einer Platte aus."""
        b = GCbb(sh)
        if staender:
            for p in ST:
                ob = D._obox(p, g)
                if olap(b, GCbb(ob)): sh = sh.cut(ob)
        if verb:
            for p, bb in zip(VB, vbb):
                if olap(b, bb, 0.5): sh = sh.cut(p["shape"])
        ob = D._obox(PR["Dockholm"], g)                          # der Dockholm stoesst innen an die Seitenwand
        if olap(b, GCbb(ob)): sh = sh.cut(ob)
        return sh
    def reihen(i, nm, zr):
        """Dichtband-Streifen und Schraubpunkte (u, z) einer Wand i auf den Streben der Reihen zr."""
        sc = []
        for z, pre in zr:
            for pn, p in PR.items():
                if not pn.startswith(pre): continue
                if nm == "Rueckwand" and "hinten" not in pn: continue
                if nm.startswith("Seite_gerade") and not ("Seite_gerade" in pn and pn.endswith(nm[-1])): continue
                if nm.startswith("Seite_schraeg") and not ("Seite_schraeg" in pn and pn.endswith(nm[-1])): continue
                u0, u1 = _urange(i, p); sc += [(u, z, pn, u0, u1) for u in _reihe(u0, u1)]
        return sc
    # ---------------- Aussenhaut: je Wand unten Scheibe PC 4 klar (bis Oberkante Ring 570), oben Alu-Verbund 4; Fuge mit H-Profil.  An den Knicken und hinteren Ecken Kante an Kante + Eckleiste
    for i in range(5):
        nm = G.SEGN[i]; q = W(i); a, b, c, e = o21[i].copy(), o21[i + 1].copy(), o25[i + 1].copy(), o25[i].copy()
        if i == 0: a[1] = e[1] = Y_FF
        if i == 4: b[1] = c[1] = Y_FF
        if i == 1: ue = q["L"] - 24.0; b, c = wl(1, ue, 0.0, T_BAND)[:2], wl(1, ue, 0.0, T_BAND + T_PC)[:2]        # schraege Platten enden 24 vor der hinteren Ecke (Pfostenkante steht dort ueber die Wandebene), Eckleiste 48 / 20 schliesst
        if i == 3: a, e = wl(3, 24.0, 0.0, T_BAND)[:2], wl(3, 24.0, 0.0, T_BAND + T_PC)[:2]
        for teil, (z0, z1), zr, kw, bez in (("PC", (ZB, G.Z_SPLIT - 1.0), ROWS[:3], PCK, f"Wandscheibe aussen unten, Polycarbonat klar {T_PC:.0f}"), ("AV", (G.Z_SPLIT + 1.0, ZT), ROWS[3:], AVK, f"Wandplatte aussen oben, Alu-Verbund {T_PC:.0f} anthrazit")):
            sh = prism([a, b, c, e], z0, z1); sc = reihen(i, nm, zr); seen = set()
            for (u, z, pn, u0, u1) in sc:
                if (pn, z) not in seen: seen.add((pn, z)); A.add(f"Dichtband_{nm}_{pn}_{z:.0f}", "Dichtung", wbox(i, u0 + 2, u1 - 2, z - 7.5, z + 7.5, 0.0, T_BAND), **BD)
                sh = sh.cut(cyl(wl(i, u, z, -1.0), wl(i, u, z, 8.0), 2.9)); sj("M5", 12, wl(i, u, z), q["n"], q["d"], T_BAND + T_PC, "Wand")
            A.add(f"Wand_{teil}_{nm}", "Waende", sh, bez=f"{bez}, {len(sc)} Bohrungen D 5,8", dim=f"{q['L'] + 40:.0f} x {z1 - z0:.0f} x {T_PC:.0f}", **kw)
        us0, us1 = (54.0 if i == 3 else 26.0), q["L"] - (54.0 if i == 1 else 26.0)
        A.add(f"Stossprofil_{nm}", "Waende", fuse(wbox(i, us0, us1, G.Z_SPLIT - 10, G.Z_SPLIT + 10, T_BAND + T_PC, T_BAND + T_PC + 1.2), wbox(i, us0, us1, G.Z_SPLIT - 0.8, G.Z_SPLIT + 0.8, T_BAND + 0.2, T_BAND + T_PC)), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)",
              bez="H-Stossprofil Alu fuer Platten 4 mm in der Fuge zwischen Scheibe unten und Platte oben (haelt die Unterkante der oberen Platte, dichtet die Fuge)", dim=f"L = {us1 - us0:.0f}")
    # ---------------- Eckleisten aussen ueber den Fugen (Knick am Turm A / B, hintere Ecken): Alu 2 gekantet
    for i in (1, 2, 3, 4):
        V5, V7 = o25[i], o27[i]; dp, dn = D.seg(i - 1)[2], D.seg(i)[2]; lp, ln = (48.0 if i == 2 else 20.0), (48.0 if i == 3 else 20.0); pl = [V5 - dp * lp, V5, V5 + dn * ln, V7 + dn * ln, V7, V7 - dp * lp]
        A.add(f"Eckleiste_{['', 'Knick_R', 'hinten_R', 'hinten_L', 'Knick_L'][i]}", "Waende", prism(pl, ZB, ZT), col="#9AA3AD", wk="alu", src="Fertigungsteil (Kantteil)", bez="Eckleiste Alu 2 gekantet (Schenkel 20 / 20, an den hinteren Ecken 48 / 20: deckt das Ende der schraegen Platte), aussen ueber der Plattenfuge, mit Acrylat-Klebeband", dim=f"L = {ZT - ZB:.0f}")
    # ---------------- Innenhaut: unten Innenscheibe PC 3 klar auf den Profil-Innenflaechen (40 mm Luft zur Aussenscheibe), oben Innenblech Alu 1 vor 40 mm Steinwolle.  Beide in der Nut des Rings 570 geklemmt.
    zin0, zin1 = D.ZB_TOP, D.RINGS[0] + 18.0; zal0, zal1 = D.RINGS[0] - 18.0, ZF - T_AL; RIN = [(D.RINGS[0], f"Ring_{D.RINGS[0]:.0f}")]; RAL = [(D.RINGS[0], f"Ring_{D.RINGS[0]:.0f}"), (D.RINGS[1], f"Ring_{D.RINGS[1]:.0f}"), (ZT - 60.0, "Kopfrahmen")]
    for i in range(5):
        nm = G.SEGN[i]; q = W(i); wi = -40.0
        pin = frei(prism([oi20[i], oi23[i], oi23[i + 1], oi20[i + 1]], zin0 + 1.5, zin1)); pal = frei(prism([oi23[i], oi23[i] + (oi21[i] - oi20[i]), oi23[i + 1] + (oi21[i + 1] - oi20[i + 1]), oi23[i + 1]], zal0, zin1).fuse(prism([oi20[i], oi21[i], oi21[i + 1], oi20[i + 1]], zin1, zal1)).clean())
        if i == 2:                                               # Rueckwand: die Innenhaut endet an den Kanten von Turm C (auf seiner Innenflaeche sitzen Schiene, Riemen und Spanner)
            tc_ = box(-40.4, 40.4, YBP - 40.0, YBP - 10.0, ZB - 10.0, ZT + 10.0); pin = pin.cut(tc_); pal = pal.cut(tc_)
        wol = frei(prism([oa20[i], oa20[i + 1], oi20[i + 1], oi20[i]], G.Z_SPLIT + 1.0, ZT), g=0.0)
        for pn, p in PR.items():
            if abs(p["mR"][2, 2]) < 0.9 and olap(GCbb(wol), GCbb(D._obox(p))): wol = wol.cut(D._obox(p))
        for k_, s_ in enumerate(sorted([s for s in pin.Solids() if s.Volume() > 2e4], key=lambda s: s.Center().x * q["d"][0] + s.Center().y * q["d"][1])):
            b_ = GCbb(s_); us = [float((np.array([x_, y_, 0.0]) - q["o"]) @ q["d"]) for x_ in (b_[0], b_[3]) for y_ in (b_[1], b_[4])]; u0, u1 = max(min(us), 0.0), min(max(us), q["L"]); pts = [(u, D.RINGS[0]) for u in _reihe(u0, u1, rand=30.0, tmax=160.0)]
            for (u, z) in pts: s_ = s_.cut(cyl(wl(i, u, z, wi - 5.0), wl(i, u, z, wi + 1.0), 2.9))
            A.add(f"Innenscheibe_{nm}_{k_ + 1}", "Innenwand", s_, bez=f"Innenscheibe unten, Polycarbonat klar {T_IN:.0f}: auf den Profil-Innenflaechen, oben in der Nut des Rings 570 verschraubt, unten im U-Profil am Boden; 40 mm Luftschicht zur Aussenscheibe", dim=f"{u1 - u0:.0f} x {zin1 - zin0:.0f} x {T_IN:.0f}", **dict(PCK, alpha=0.2))
            A.add(f"U_Profil_Boden_{nm}_{k_ + 1}", "Innenwand", max(frei(wbox(i, u0 + 4, u1 - 4, zin0, zin0 + 10.0, wi - T_IN - 2.0, wi - T_IN - 0.5).fuse(wbox(i, u0 + 4, u1 - 4, zin0, zin0 + 1.2, wi - T_IN - 2.0, wi + 0.0)), g=0.2).Solids(), key=lambda s__: s__.Volume()), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", key=("upb", i, k_),
                  bez="Halteprofil der Innenscheibe am Boden: Alu-Winkel 10 x 5 x 1,2, mit Acrylat-Klebeband auf der Bodenplatte; die Scheibe steht auf dem liegenden Schenkel", dim=f"L = {u1 - u0 - 8:.0f}")
        for k_, s_ in enumerate(sorted([s for s in pal.Solids() if s.Volume() > 5e3], key=lambda s: s.Center().x * q["d"][0] + s.Center().y * q["d"][1])):
            b_ = GCbb(s_); us = [float((np.array([x_, y_, 0.0]) - q["o"]) @ q["d"]) for x_ in (b_[0], b_[3]) for y_ in (b_[1], b_[4])]; u0, u1 = max(min(us), 0.0), min(max(us), q["L"]); n_ = 0
            for z, pre in RAL:
                for u in _reihe(u0, u1, rand=30.0, tmax=160.0):
                    th = (T_IN + T_AL) if z == D.RINGS[0] else T_AL; s_ = s_.cut(cyl(wl(i, u, z, wi - 6.0), wl(i, u, z, wi + 1.0), 2.9)); sj("M5", 12 if z == D.RINGS[0] else 10, wl(i, u, z, wi), -q["n"], q["d"], th, "Innenwand"); n_ += 1
            A.add(f"Innenblech_{nm}_{k_ + 1}", "Innenwand", s_, bez=f"Innenblech oben, Alu {T_AL:.0f}: deckt die Daemmung zur Kammer, am Ring 570 ueber der Innenscheibe (gemeinsame Schraubreihe), Ring 1080 und Kopfrahmen in Nutensteine M5; {n_} Bohrungen D 5,8", dim=f"{u1 - u0:.0f} x {zal1 - zal0:.0f} x {T_AL:.0f}", **ALK)
        for k_, s_ in enumerate([s for s in wol.Solids() if s.Volume() > 2e4]): A.add(f"Daemmung_Wand_{nm}_{k_ + 1}", "Daemmung", s_, bez="Wanddaemmung oben: Steinwolle-Platte 40 mm (WLG 040, nicht brennbar A1), zwischen Aussenplatte und Innenblech eingelegt, um Streben und Verbinder ausgeschnitten", **WOK)
    # ---------------- Front oben: Platte Alu-Verbund aussen (Holm 805 bis Kopfrahmen), Innenblech und Daemmung dahinter
    fs = box(-XS - 20, XS + 20, Y_FF - T_BAND - T_PC, Y_FF - T_BAND, Z_FS, ZT); sc = []
    for z, pn in ((D.Z_HOLM, "Traegerholm_Spuleneinheit_805"), (D.RINGS[1], "Ring_1080_vorn"), (ZT - 60.0, "Kopfrahmen_vorn"), (ZT - 20.0, "Kopfrahmen_vorn")):
        A.add(f"Dichtband_Front_{z:.0f}", "Dichtung", box(-XS + 22, XS - 22, Y_FF - T_BAND, Y_FF, z - 7.5, z + 7.5), **BD); sc += [(x, z, 0) for x in _reihe(-XS + 20, XS - 20, tmax=150.0)]
    for sg in (-1, 1):
        A.add(f"Dichtband_Front_Pfosten_{'LR'[sg > 0]}", "Dichtung", box(sg * XS - 7.5, sg * XS + 7.5, Y_FF - T_BAND, Y_FF, Z_FS + 2, ZT - 2), **BD); sc += [(sg * XS, z, 1) for z in (880.0, 960.0, 1180.0, 1270.0)]
    for (x, z, v) in sc: fs = fs.cut(cyl((x, Y_FF + 1, z), (x, Y_FF - 9, z), 2.9)); sj("M5", 12, (x, Y_FF, z), -EY, EZ if v else EX, T_BAND + T_PC, "Front")
    A.add("Wand_PC_Front_oben", "Waende", fs, bez=f"Frontplatte oben, Alu-Verbund {T_PC:.0f} anthrazit (fest, hinter der Filamentbox; traegt Display, Schlauch- und Kabeldurchfuehrungen)", dim=f"{2 * XS + 40:.0f} x {ZT - Z_FS:.0f} x {T_PC:.0f}", **AVK)
    yi = YFP + 20.0; fb = frei(box(-XS + 20.5, XS - 20.5, yi, yi + T_AL, D.Z_HOLM - 18.0, zal1)); n_ = 0
    for z in (D.Z_HOLM, D.RINGS[1], ZT - 60.0):
        for x in _reihe(-XS + 20, XS - 20, rand=40.0, tmax=160.0): fb = fb.cut(cyl((x, yi - 1, z), (x, yi + 6, z), 2.9)); sj("M5", 10, (x, yi, z), EY, EX, T_AL, "Innenwand"); n_ += 1
    A.add("Innenblech_Front_oben", "Innenwand", fb, bez=f"Innenblech Front oben, Alu {T_AL:.0f}: am Holm 805, Ring 1080 und Kopfrahmen in Nutensteine M5; Durchgaenge fuer 8 Filamentschlaeuche und die Leitungen mit Tuellen; {n_} Bohrungen D 5,8", **ALK)
    wf = frei(box(-XS + 20.2, XS - 20.2, Y_FF + 0.2, yi - 0.2, D.Z_HOLM + 20.2, ZT), g=0.0)
    for pn in ("Ring_1080_vorn", "Kopfrahmen_vorn"): wf = wf.cut(D._obox(PR[pn]))
    for k_, s_ in enumerate([s for s in wf.Solids() if s.Volume() > 2e4]): A.add(f"Daemmung_Front_oben_{k_ + 1}", "Daemmung", s_, bez="Daemmung Front oben: Steinwolle-Platte 40 mm, Durchgaenge fuer Schlaeuche und Leitungen ausgestochen", **WOK)
    # ---------------- Tueranschlag oben: Alu-Winkel 20 x 20 x 2 unter dem Holm 805 + Silikon-Dichtprofil ringsum
    za = D.Z_HOLM - 20.0
    A.add("Tueranschlag_oben", "Tueren", fuse(box(-XS + 52, XS - 52, Y_FF, Y_FF + 20, za - 2.0, za), box(-XS + 52, XS - 52, Y_FF, Y_FF + 2.0, za - 20.0, za)), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Tueranschlag oben: Alu-Winkel 20 x 20 x 2 unter dem Holm 805", dim=f"L = {2 * XS - 104:.0f}")
    for sg in (-1, 1): A.add(f"Tueranschlag_Ecke_{'LR'[sg > 0]}", "Tueren", box(min(sg * (XS - 52), sg * (XS - 20.4)), max(sg * (XS - 52), sg * (XS - 20.4)), Y_FF, Y_FF + 2.0, za - 20.0, za - 0.2), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Anschlagstueck Alu-Flach 20 x 2: setzt den Tueranschlag bis zum Pfosten fort, mit dem Anschlagwinkel verklebt")
    for x in _reihe(-XS + 52, XS - 52, tmax=150.0): nsc[0] += 1; A.screw(f"Schraube_Tueranschlag_{nsc[0]:04d}", "M5", 10, (x, YFP, za - 2.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Tueranschlag_{nsc[0]:04d}_Nutenstein", "M5", (x, YFP, za), -EZ, EX)
    DP = dict(col="#B03A2E", wk="silikon", src="Kaufteil (Meterware)", bez="Tuerdichtung Silikon-Hohlprofil 10 x 4 (auf 2 gedrueckt), selbstklebend, bis 200 Grad C: umlaufend auf der Anschlagflaeche der Front")
    for sg in (-1, 1): A.add(f"Tuerdichtung_Pfosten_{'LR'[sg > 0]}", "Tueren", box(sg * (XS - 14) - 5, sg * (XS - 14) + 5, Y_TUER, Y_FF, ZB + 60, za - 8), **DP)
    A.add("Tuerdichtung_unten", "Tueren", box(-XS + 9, XS - 9, Y_TUER, Y_FF, ZB + 50, ZB + 60), **DP); A.add("Tuerdichtung_oben", "Tueren", box(-XS + 9, XS - 9, Y_TUER, Y_FF, za - 8, za - 2), **DP)
    # ---------------- EINE Tuer (v15): Fluegel PC 6 ueber die ganze Front, links 3 Aushaengescharniere, rechts 2 Kompressionsverschluesse, die den Fluegel auf die Silikondichtung ziehen; Innenscheibe PC 3 mit Abstandsrahmen (Doppelscheibe)
    ZH = (20.0, 355.0, 690.0); XH = XS + 20.0 - 7.0; YH = Y_TUER - T_TUER - 7.0; sg = -1
    sa = fuse(box(-19, 3, 7.0 + T_TUER, 7.0 + T_TUER + 2.0, -30, -1), box(-6, 3, -1.0, 7.0 + T_TUER + 0.1, -30, -1), cyl((0, 0, -30), (0, 0, -1), 5.0)).cut(cyl((0, 0, -31), (0, 0, 0), 2.0)).mirror("YZ")
    sb = fuse(box(-40, -4, 1.5, 7.0, 1, 30), box(-6, 0, -3, 7.0, 1, 30), cyl((0, 0, 1), (0, 0, 30), 5.0)).cut(cyl((0, 0, 0), (0, 0, 31), 2.0)).mirror("YZ"); stift = cyl((0, 0, -30), (0, 0, 30), 2.0)
    tb = box(-XS - 20.0, XS + 20.0, Y_TUER - T_TUER, Y_TUER, Z_T0, Z_T1)
    for z in ZH: tb = tb.cut(box(-XS - 21, -XS + 6, Y_TUER - T_TUER - 1, Y_TUER + 1, z - 32, z + 0.5))
    for k, z in enumerate(ZH):
        A.add(f"Scharnier_L{k + 1}_Pfosten", "Tueren", sa, t=(sg * XH, YH, z), col="#8A9099", kg=0.055, src="Kaufteil", key="sa", bez="Aushaengescharnier, Haelfte am Profil 40 (Zinkdruckguss, Stift D 4)", norm="Katalogteil, Masse am Teil pruefen")
        A.add(f"Scharnier_L{k + 1}_Tuer", "Tueren", sb, t=(sg * XH, YH, z), col="#8A9099", kg=0.045, src="Kaufteil", key="sb", bez="Aushaengescharnier, Haelfte am Flaechenelement 6", norm="Katalogteil, Masse am Teil pruefen")
        A.add(f"Scharnier_L{k + 1}_Stift", "Tueren", stift, t=(sg * XH, YH, z), col="#C9CDD2", wk="va", src="Kaufteil", key="stift", bez="Scharnierstift D 4 x 60 (Teil des Scharniers)")
        nsc[0] += 1; A.slot_joint(f"Schraube_Scharnier_{nsc[0]:04d}", "M5", 10, (sg * XS, Y_FF, z - 15.5), -EY, EZ, T_TUER + 4.0, typ="iso7380_1")
        for dz in (9.0, 22.0): nsc[0] += 1; A.screw(f"Schraube_Scharnier_{nsc[0]:04d}", "M4", 16, (sg * (XH - 24), Y_TUER - T_TUER - 5.5, z + dz), -EY, "iso7380_1"); A.nut(f"Mutter_Scharnier_{nsc[0]:04d}", "M4", (sg * (XH - 24), Y_TUER, z + dz), EY); tb = tb.cut(cyl((sg * (XH - 24), Y_TUER - T_TUER - 1, z + dz), (sg * (XH - 24), Y_TUER + 1, z + dz), 2.2))
    # Innenscheibe mit Abstandsrahmen (liegt in der Tueroeffnung, frei von den Winkeln in den unteren Ecken und vom Anschlag oben)
    xi, zi0, zi1, gap = XS - 60.0, Z_T0 + 84.0, Z_T1 - 46.0, 20.0; yi0 = Y_TUER + gap
    A.add("Tuer_Innenscheibe", "Tueren", box(-xi, xi, yi0, yi0 + T_IN, zi0, zi1), bez=f"Innenscheibe der Tuer, Polycarbonat klar {T_IN:.0f}, mit dem Abstandsrahmen verklebt (Doppelscheibe, {gap:.0f} mm Luft)", dim=f"{2 * xi:.0f} x {zi1 - zi0:.0f} x {T_IN:.0f}", **dict(PCK, alpha=0.2))
    ar = box(-xi, xi, Y_TUER, yi0, zi0, zi1).cut(box(-xi + 10, xi - 10, Y_TUER - 1, yi0 + 1, zi0 + 10, zi1 - 10))
    A.add("Tuer_Abstandsrahmen", "Tueren", ar, col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Abstandsrahmen der Tuer: Alu-Rechteckrohr 20 x 10 x 1,5, 4 Zuschnitte auf Stoss, beidseitig mit Acrylat-Klebeband (VHB) und Silikon verklebt; Trockenmittelbeutel im Zwischenraum", wkn="Aluminium EN AW-6060 (Rohr 20 x 10 x 1,5, wirksam)", kg=round((2 * (2 * xi) + 2 * (zi1 - zi0)) / 1000.0 * 0.23, 2))
    # Kompressionsverschluesse rechts: Drehgriff aussen, Zunge innen hinter dem Schliessblech am Pfosten
    xv = XS - 50.0
    for k, zv in enumerate((150.0, 600.0)):
        tb = tb.cut(cyl((xv, Y_TUER - T_TUER - 1, zv), (xv, Y_TUER + 1, zv), 10.2))
        vs = fuse(cyl((xv, Y_TUER - T_TUER, zv), (xv, Y_TUER - T_TUER - 3.0, zv), 16.0), box(xv - 7, xv + 7, Y_TUER - T_TUER - 26.0, Y_TUER - T_TUER - 3.0, zv - 22, zv + 22), cyl((xv, Y_TUER - T_TUER, zv), (xv, Y_TUER + 18.0, zv), 10.0), box(xv - 6, XS - 24.0, Y_TUER + 14.0, Y_TUER + 17.0, zv - 8, zv + 8))
        A.add(f"Tuerverschluss_{k + 1}", "Tueren", vs.clean(), col="#1E1E1E", kg=0.12, src="Kaufteil", key=("tv", k), bez="Kompressionsverschluss mit Knebelgriff (Vierteldrehung, zieht die Tuer 4 ... 6 mm an): Einbau in Bohrung D 20,5 der Tuer, Zunge greift hinter das Schliessblech", norm="Katalogteil, z. B. Southco E3 Vise Action oder EMKA 1000-U (Klemmbereich 6, Zungenabstand 20)")
        sb_ = fuse(box(XS - 20.0 - 3.0, XS - 20.0, Y_FF + 1.0, Y_FF + 39.0, zv - 15, zv + 15), box(XS - 20.0 - 16.0, XS - 20.0, Y_TUER + 10.0, Y_TUER + 13.0, zv - 15, zv + 15))
        A.add(f"Schliessblech_{k + 1}", "Tueren", sb_.clean(), col="#8A9099", wk="va", src="Fertigungsteil (Kantteil)", key=("sbl", k), bez="Schliessblech Edelstahl 3, gekantet 38 / 16: an der Innennut des Pfostens rechts, 1 x M6; Gegenhalt fuer die Zunge des Verschlusses")
        sj("M6", 12, (XS - 20.0, YFP, zv), -EX, EZ, 3.0, "Tuer")
    xg = XS - 32.0
    gr = fuse(cyl((0, 0, -64), (0, -34, -64), 6.0), cyl((0, 0, 64), (0, -34, 64), 6.0), cyl((0, -34, -70), (0, -34, 70), 6.0))
    A.add("Tuergriff", "Tueren", gr, t=(xg, Y_TUER - T_TUER, 375.0), col="#1E1E1E", kg=0.085, src="Kaufteil", key="griff", bez="Buegelgriff 128, Alu schwarz eloxiert, M5 von hinten (rechts zwischen den Verschluessen)", norm="Katalogteil Lochabstand 128")
    for dz in (-64.0, 64.0): nsc[0] += 1; A.screw(f"Schraube_Griff_{nsc[0]:04d}", "M5", 16, (xg, Y_TUER, 375.0 + dz), EY, "iso7380_1"); tb = tb.cut(cyl((xg, Y_TUER - T_TUER - 1, 375.0 + dz), (xg, Y_TUER + 1, 375.0 + dz), 2.75))
    A.add("Tuer_PC", "Tueren", tb, bez=f"Tuerfluegel Polycarbonat klar {T_TUER:.0f} (eine Klappe ueber die ganze Front, links angeschlagen): 3 Ausschnitte 27 x 32 fuer die Scharniere, 2 x D 20,5 fuer die Verschluesse, Bohrungen fuer Griff und Scharniere", dim=f"{2 * XS + 40:.0f} x {Z_T1 - Z_T0:.1f} x {T_TUER:.0f}", **PCK)
    A.add("Tuerkontakt", "Sensoren", box(250 - 14, 250 + 14, Y_FF + 2.0, Y_FF + 15.0, za - 20.0, za - 9.0), col="#2E4053", kg=0.02, src="Kaufteil", bez="Tuerkontakt: Reed-Schalter im Gehaeuse 28 x 14 x 13 (am Tueranschlag innen), Betaetigungsmagnet an der Tuer", norm="Katalogteil Magnetschalter, Schliesser, bis 80 Grad C")
    A.add("Tuerkontakt_Magnet", "Sensoren", box(250 - 14, 250 + 14, Y_TUER + 0.1, Y_TUER + 1.9, za - 19.0, za - 10.0), col="#7D8794", kg=0.008, src="Kaufteil", bez="Betaetigungsmagnet zum Tuerkontakt (flach, geklebt)")
    # ---------------- Decke: Deckel Alu-Verbund 4 auf Dichtband (obere Nut von Kopfrahmen und Dachholmen), darunter 40 mm Steinwolle zwischen den Holmen, Innenblech Alu 1 unter den Dachholmen
    dk = prism(G.off(26.0), ZT + T_BAND, ZT + T_BAND + T_PC); sc = []
    for pn, p in PR.items():
        if not pn.startswith(("Kopfrahmen", "Dachholm")): continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]; off_ = [0.0] if pn.startswith("Kopfrahmen") else [-20.0, 20.0]; ex = p["mR"][:, 0]
        for o_ in off_:
            if pn.startswith("Kopfrahmen") or o_ < 0: A.add(f"Dichtband_Deckel_{pn}_{o_:.0f}", "Dichtung", box(-7.5 if o_ == 0 else -27.5, 7.5 if o_ == 0 else 27.5, -0.5, 0.5, 4, L - 4).moved(loc(p["mR"], a + EZ * (ZT + 0.5 - a[2]))), **BD)
            for s_ in _reihe(0, L, rand=30.0, tmax=190.0): q_ = a + d * s_ + ex * o_; sc.append((q_[0], q_[1], d))
    for (x, y, d) in sc: dk = dk.cut(cyl((x, y, ZT - 1), (x, y, ZT + 9), 2.9)); sj("M5", 12, (x, y, ZT), EZ, d, T_BAND + T_PC, "Deckel")
    A.add("Deckel_AV", "Waende", dk, bez=f"Deckel Alu-Verbund {T_PC:.0f} anthrazit, {len(sc)} Bohrungen D 5,8", **AVK)
    db = frei(prism(oi20, ZF - T_AL, ZF)); sc = []
    for pn, p in PR.items():
        if not pn.startswith("Dachholm"): continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]; ex = p["mR"][:, 0]
        for o_ in (-20.0, 20.0):
            for s_ in _reihe(0, L, rand=45.0, tmax=200.0): q_ = a + d * s_ + ex * o_; sc.append((q_[0], q_[1], d))
    _c["decke_sc"] = sc; _c["decke"] = db
    wd = frei(prism(oi20, ZF, ZT), g=0.0)
    for pn, p in PR.items():
        if pn.startswith(("Dachholm",)): wd = wd.cut(D._obox(p))
    for k_, s_ in enumerate([s for s in wd.Solids() if s.Volume() > 2e4]): A.add(f"Daemmung_Decke_{k_ + 1}", "Daemmung", s_, bez="Deckendaemmung: Steinwolle-Platte 40 mm zwischen den Dachholmen (ueber dem Innenblech), um Kabelkanaele und Geblaese ausgeschnitten", **WOK)
    for i in range(5):
        nm = G.SEGN[i]; q = W(i)
        A.add(f"Deckenwinkel_{nm}", "Innenwand", frei(fuse(wbox(i, 24, q["L"] - 24, ZF - 26.0, ZF - T_AL, -40.0 - T_AL - 1.5, -40.0 - T_AL), wbox(i, 24, q["L"] - 24, ZF - T_AL - 1.5, ZF - T_AL, -40.0 - T_AL - 15.0, -40.0 - T_AL)), verb=False), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)",
              bez="Auflagewinkel der Decke: Alu-Winkel 25 x 15 x 1,5 an der Innennut des Kopfrahmens (Schraubreihe des Innenblechs), traegt den Rand des Deckenblechs", dim=f"L = {q['L'] - 48:.0f}")
    # ---------------- Boden: Bodenplatte PC 5 getoent auf Grundrahmen und Bodenkreuz (um Tuerme, Pfosten, Fussplatten, Verbinder ausgeschnitten), darunter 80 mm Steinwolle zwischen den Bodenholmen, Bodenblech Alu 1,5 unter dem Sockel
    bo = frei(prism(G.off(19.0), D.Z_PROF0, D.ZB_TOP), g=0.6)
    SUP = [(0.0, -150.0), (-130.0, D.Y_REAR), (130.0, D.Y_REAR)]
    for (x, y) in SUP: bo = bo.cut(cyl((x, y, D.Z_PROF0 - 1), (x, y, D.ZB_TOP + 1), 7.6))
    sc = []
    for pn, p in PR.items():
        if not pn.startswith(("Grundrahmen", "Bodenholm")) or "hinten_quer" in pn: continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]; offs = (-20.0, 20.0) if "80x80" in p["bez"] else (0.0,); ey_ = p["mR"][:, 1]
        for o_ in offs:
            for s_ in _reihe(0, L, rand=45.0, tmax=210.0):
                q_ = a + d * s_ + ey_ * o_; q3 = np.array([q_[0], q_[1], D.Z_PROF0 + 2.0])
                if any(np.linalg.norm(q_[:2] - np.array(c)) < 30 for c in SUP): continue
                if any(olap(np.r_[q3 - 9.0, q3 + 9.0], bb) for bb in vbb) or any(olap(np.r_[q3 - 9.0, q3 + 9.0], GCbb(D._obox(p2))) for p2 in ST): continue
                sc.append((q_[0], q_[1], d))
    for (x, y, d) in sc: bo = bo.cut(cyl((x, y, D.Z_PROF0 - 1), (x, y, D.ZB_TOP + 1), 2.9)); sj("M5", 12, (x, y, D.Z_PROF0), EZ, d, T_FLR, "Boden")
    A.add("Boden_PC_getoent", "Waende", max(bo.Solids(), key=lambda s: s.Volume()), col="#2B2F36", alpha=0.85, wk="pct", src="Zuschnitt", bez=f"Bodenplatte Polycarbonat getoent {T_FLR:.0f}, um Tuerme, Pfosten, Fussplatten und Verbinder ausgeschnitten (Fuge mit Silikon), {len(sc)} Bohrungen D 5,8")
    wb = prism(oi20, ZB + 0.2, D.Z_PROF0 - 0.2)
    for pn, p in PR.items():
        if pn.startswith(("Bodenholm", "Pfosten", "Grundrahmen")) and olap(GCbb(wb), GCbb(D._obox(p))): wb = wb.cut(D._obox(p, 0.2))
    _c["boden_wolle"] = [s for s in wb.Solids() if s.Volume() > 5e4]
    bb_ = prism(G.off(19.0), ZB - G.T_BB, ZB)
    for p in D.fest():
        if p["name"].startswith("Rollenplatte"): bb_ = bb_.cut(box(-58, 58, -58, 58, ZB - 3, ZB + 1).moved(loc(t=(p["shape"].Center().x, p["shape"].Center().y, 0))))
    sc = []
    for pn, p in PR.items():
        if not pn.startswith(("Grundrahmen", "Bodenholm_laengs", "Bodenholm_quer")): continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]; offs = (-20.0, 20.0) if "80x80" in p["bez"] else (0.0,); ey_ = p["mR"][:, 1]
        for o_ in offs:
            for s_ in _reihe(0, L, rand=70.0, tmax=260.0): q_ = a + d * s_ + ey_ * o_; sc.append((q_[0], q_[1], d))
    _c["bodenblech"] = bb_; _c["bodenblech_sc"] = sc
    print("Huelle", len(A.parts), "Teile", round(time.time() - t0, 1), "s", flush=True)
    return A.parts
_c = {}
def GCbb(s): b = s.BoundingBox(); return np.array([b.xmin, b.ymin, b.zmin, b.xmax, b.ymax, b.zmax])
def olap(a, b, g=0.0): return bool(np.all(a[:3] - g <= b[3:]) and np.all(b[:3] - g <= a[3:]))
def schrauben():
    """Verschraubung der Mechanik (die Schrauben der Rahmenverbinder erzeugt knoten15 zusammen mit den Verbindern): Schienen (M5 x 16 im Bohrbild 60), Antrieb, Spanner, Dockleiste."""
    t0 = time.time(); P = D.fest(); PR = D._c["PR"]; A = G.Asm(); inn = [np.array(q) for q in D._poly_off(D.CL, 19.0)]; allp = list(PR.values()); n = [0]; miss = []
    def frei(pt, own):
        if not G.pip(pt, inn) or not (ZB + 2 < pt[2] < ZT - 2): return False
        for p in allp:
            if p is own: continue
            l = p["mR"].T @ (pt - p["mt"]); hx = 40.0 if "40x80" in p["bez"] else 20.0
            if abs(l[0]) < hx + 7 and abs(l[1]) < 27 and -6 < l[2] < p["plen"] + 6: return False
        return True
    nk = n[0]
    for tn in "ABC":
        R, t = D.tframe(tn); ex, ey = R[:, 0], R[:, 1]; s = D.SR[tn]; xr, xb = 20.0 * s, -20.0 * s; L = D.RAIL_L; nn = int((L - 40.0) // 60.0) + 1; e = (L - 60.0 * (nn - 1)) / 2.0; tw = lambda p: D.tw(tn, p)
        for i in range(nn):
            z = D.RAIL_Z0 + e + 60.0 * i; A.screw(f"Schraube_Schiene_{tn}_{i:02d}", "M5", 16, tw((xr, 12 + 9.0, z)), ey, wash=False); A.tnut(f"Schraube_Schiene_{tn}_{i:02d}_Nutenstein", "M5", tw((xr, 12, z)), ey, EZ)
        for i, z in enumerate((-32.0, 22.0)): A.slot_joint(f"Schraube_Laterne_{tn}_{i}", "M6", 16, tw((xb, 12, D.Z_DRIVE + z)), ey, EZ, 8.0)
        for i, (dx, dz) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))): A.screw(f"Schraube_Motor_{tn}_{i}", "M5", 16, tw((xb + dx * 23.57, D.Y_MOT + 5.0, D.Z_DRIVE + dz * 23.57)), ey)
        for i, dx in enumerate((-18.0, 18.0)): A.screw(f"Schraube_Flanschlager_{tn}_{i}", "M4", 12, tw((xb + dx, 50.0 + 4.5, D.Z_DRIVE)), ey)
        for i, yl in enumerate((40.0, 76.0)):                                     # Laterne oben unter den Dachholm: 2 x M6 von unten in Nutensteine
            A.screw(f"Schraube_Laterne_oben_{tn}_{i}", "M6", 14, tw((xb - 10.0 * s, yl, ZF - 8.9)), -EZ); A.tnut(f"Schraube_Laterne_oben_{tn}_{i}_Nutenstein", "M6", tw((xb - 10.0 * s, yl, ZF)), -EZ, ey)
        for i, (x_, z_) in enumerate(D.SPANN_SCR): A.slot_joint(f"Schraube_Spannanker_{tn}_{i}", "M6", 14, tw((x_ * s, 12, D.Z_IDLER + z_)), ey, EZ, 7.2)
        A.slot_joint(f"Schraube_Spannschlitten_{tn}", "M6", 14, tw((xr, 12, D.Z_IDLER)), ey, EZ, 7.0)                       # Klemmschraube im Langloch
        for i, (dx, dz) in enumerate(((-1, -1), (-1, 1), (1, -1), (1, 1))): A.screw(f"Schraube_Motorluefter_{tn}_{i}", "M4", 20, tw((xb + dx * 25.0, D.Y_MOT + 119.0, D.Z_DRIVE + dz * 25.0)), ey, "iso7380_1", False)
    for i, x in enumerate((-150.0, -50.0, 50.0, 150.0)): A.slot_joint(f"Schraube_Dockleiste_{i}", "M5", 16, (x, D.Y_DH + 20.0, D.RINGS[0]), EY, EX, 10.0, typ="iso10642")
    for p in A.parts: p["grp"] = "Schrauben"
    print("Schrauben Mechanik", len(A.parts), "Teile", round(time.time() - t0, 1), "s", flush=True)
    return A.parts
def nach(P):
    """Abschluss der Huelle, wenn alle Anbauten stehen: Deckenblech, Bodendaemmung, Bodenblech; Daemmung um alles ausgeschnitten, was in ihr liegt; Durchgaenge fuer Leitungen / Schlaeuche / Stutzen in Innenscheiben und Innenblechen.
    -> (neue Teile, Liste der Durchgaenge)"""
    t0 = time.time(); A = G.Asm(); ALK = dict(col="#C9CDD2", wk="aluin", src="Zuschnitt (Blech)"); WOK = dict(col="#D9C98A", wk="wolle", src="Zuschnitt", alpha=0.9); nsc = [0]; durch = []
    def sj(size, L, o, n, along, thick, grp): nsc[0] += 1; A.slot_joint(f"Schraube_{grp}_{nsc[0]:04d}", size, L, o, n, along, thick, typ="iso7380_1"); A.parts[-1]["grp"] = "Schrauben"
    hart = [p for p in P if p["grp"] not in ("Schrauben", "Dichtung", "Huelle", "Daemmung", "Innenwand", "Waende") and not p.get("beweglich")]; hb = [GCbb(p["shape"]) for p in hart]
    hb2 = [bb for p, bb in zip(hart, hb) if p["grp"] not in ("Rahmen", "Tuerme")]            # fuer die Schraubpunkte von Decken- und Bodenblech: die Streben selbst sind kein Hindernis (dort sitzt die Schraube), alles andere schon
    DURCH = ("Leitung_", "Schlauchbogen", "Abluftstutzen", "Kabeldurchfuehrung", "Schottverschraubung", "Kabelverschraubung_Filamentbox", "Abluft_Distanz", "Schrank_Distanz", "CPAP_Schlauch", "Kopfleitung", "Station_Schacht", "Kabeltuelle", "Schlauchanker", "Laterne_", "Leitung")
    def aus(sh, namen=None, g=0.0, weich=True):
        b = GCbb(sh); n_ = []; tools = []
        for p, bb in zip(hart, hb):
            if not olap(b, bb): continue
            if not weich:
                if not p["name"].startswith(DURCH): continue
                try: v = sh.intersect(p["shape"]).Volume()
                except Exception: v = 0.0
                if v < 1.0: continue
            tools.append(p["shape"]); n_.append(p["name"])
        if tools:
            try: sh = sh.cut(*tools)
            except Exception:
                for t_ in tools: sh = sh.cut(t_)
        return sh, n_
    # Daemmung (weich): alles ausschneiden, was darin liegt
    for p in P:
        if p["grp"] == "Daemmung":
            sh, n_ = aus(p["shape"]); p["shape"] = max(sh.Solids(), key=lambda s: s.Volume()) if n_ else sh; p["mbase"] = p["shape"]; p["mR"] = np.eye(3); p["mt"] = np.zeros(3)
        elif p["grp"] == "Innenwand" and p["name"].startswith(("Innenscheibe", "Innenblech", "Deckenwinkel")):
            sh, n_ = aus(p["shape"], weich=False)
            if n_: p["shape"] = sh; p["mbase"] = sh; p["mR"] = np.eye(3); p["mt"] = np.zeros(3); durch.append((p["name"], n_))
    # Ecken: Innenblech Front gegen die Seitenbleche, Deckenwinkel gegeneinander
    def setz(p, sh): p["shape"] = sh; p["mbase"] = sh; p["mR"] = np.eye(3); p["mt"] = np.zeros(3)
    ib = {p["name"]: p for p in P if p["grp"] == "Innenwand"}; dw = [p for p in P if p["name"].startswith("Deckenwinkel")]
    if "Innenblech_Front_oben" in ib:
        sh = ib["Innenblech_Front_oben"]["shape"]
        for nm_, p in ib.items():
            if nm_.startswith("Innenblech_Seite_gerade") and olap(GCbb(sh), GCbb(p["shape"])): sh = sh.cut(p["shape"])
        setz(ib["Innenblech_Front_oben"], sh)
    for k_, p in enumerate(dw):
        sh = p["shape"]
        for q_ in dw[:k_]:
            if olap(GCbb(sh), GCbb(q_["shape"])): sh = sh.cut(q_["shape"])
        setz(p, max(sh.Solids(), key=lambda s_: s_.Volume()))
    # Deckenblech
    db, n_ = aus(_c["decke"], weich=False); durch.append(("Deckenblech", n_)); m = 0
    for (x, y, d) in _c["decke_sc"]:
        q3 = np.array([x, y, ZF - 3.0])
        if any(olap(np.r_[q3 - np.array([7.0, 7.0, 9.0]), q3 + np.array([7.0, 7.0, 2.4])], bb) for bb in hb2) or not db.isInside(cq.Vector(x, y, ZF - 0.5)): continue
        db = db.cut(cyl((x, y, ZF - 2), (x, y, ZF + 1), 2.9)); sj("M5", 10, (x, y, ZF), -EZ, d, T_AL, "Decke"); m += 1
    A.add("Deckenblech", "Innenwand", db, bez=f"Deckenblech Alu {T_AL:.0f} unter den Dachholmen ({m} x M5 in Nutensteine), Rand auf den Auflagewinkeln; um Tuerme und Antriebslaternen ausgeschnitten, Durchgaenge fuer Leitungen und den CPAP-Schlauch mit Tuellen", **ALK)
    # Bodendaemmung
    for k_, s_ in enumerate(_c["boden_wolle"]):
        sh, n_ = aus(s_); sh = max(sh.Solids(), key=lambda s: s.Volume()); A.add(f"Daemmung_Boden_{k_ + 1}", "Daemmung", sh, bez="Bodendaemmung: Steinwolle-Platte 80 mm (2 x 40) im Sockel zwischen den Bodenholmen, liegt auf dem Bodenblech; um Kabelkanal, Fallschacht und Winkel ausgeschnitten", **WOK)
    # Bodenblech
    bb_, n_ = aus(_c["bodenblech"]); bb_ = max(bb_.Solids(), key=lambda s: s.Volume()); m = 0
    for (x, y, d) in _c["bodenblech_sc"]:
        q3 = np.array([x, y, ZB - 4.0])
        if any(olap(np.r_[q3 - np.array([8.0, 8.0, 8.0]), q3 + np.array([8.0, 8.0, 3.4])], bb) for bb in hb2) or not bb_.isInside(cq.Vector(x, y, ZB - 0.5)): continue
        bb_ = bb_.cut(cyl((x, y, ZB - 3), (x, y, ZB + 1), 2.9)); sj("M5", 10, (x, y, ZB), -EZ, d, G.T_BB, "Bodenblech"); m += 1
    A.add("Bodenblech", "Waende", bb_, col="#9AA3AD", wk="alu", src="Zuschnitt (Blech)", bez=f"Bodenblech Alu {G.T_BB:.1f} unter dem Sockel: traegt die Bodendaemmung und schliesst den Sockel nach unten, {m} x M5 in die unteren Nuten; um Rollenplatten, Schubladenschienen und Fallschacht ausgeschnitten")
    print("Huelle Abschluss", len(A.parts), "Teile,", sum(len(n_) for _, n_ in durch), "Durchgaenge", round(time.time() - t0, 1), "s", flush=True)
    return A.parts, durch
if __name__ == "__main__":
    P = build() + schrauben()
    import collections; print(collections.Counter(p["grp"] for p in P))
    for p in P: G.wk(p)
    print("Masse Huelle kg", round(sum(G.wk(p)[2] for p in P), 1), {g: round(sum(G.wk(p)[2] for p in P if p["grp"] == g), 1) for g in set(p["grp"] for p in P)})
