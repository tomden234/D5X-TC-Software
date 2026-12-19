"""D5X-TC v14 - Huelle und Verschraubung: Wandscheiben auf Gehrung mit Dichtband und Eckleisten, Frontscheibe oben, 2 Tuerfluegel mit Scharnieren / Griffen / Magneten / Dichtung / Tuerkontakten,
Deckel, Boden (um Knoten, Tuerme und Pfosten ausgeschnitten - geschlossen), Schrauben + Nutensteine an Knoten, Schienen, Antrieben, Dock.   python3 -m v12.huelle14"""
import math, sys, time
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta14 as D, g14 as G, head12 as H
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
from .g14 import EZ, ZB, ZT, ZF, XS, YFP, YK, XB, YBP, T_PC, T_TUER, T_FLR, T_BAND, W, wl, wbox, T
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
    t0 = time.time(); D.fest(); PR = D._c["PR"]; A = G.Asm(); o21, o25, o27 = G.off(20.0 + T_BAND), G.off(20.0 + T_BAND + T_PC), G.off(22.0 + T_BAND + T_PC)
    BD = dict(col="#2A2A2A", wk="epdm", src="Kaufteil (Meterware)", bez="Dichtband EPDM 15 x 1, selbstklebend")
    nsc = [0]
    def sj(size, L, o, n, along, thick, grp, typ="iso7380_1"): nsc[0] += 1; A.slot_joint(f"Schraube_{grp}_{nsc[0]:04d}", size, L, o, n, along, thick, typ=typ); A.parts[-1]["grp"] = "Schrauben"
    # ---------------- Wandscheiben: 5 Scheiben auf Gehrung (an den Knicken und hinteren Ecken Kante an Kante), vorn bis zur Frontflaeche der Pfosten
    for i in range(5):
        nm = G.SEGN[i]; q = W(i); a, b, c, e = o21[i].copy(), o21[i + 1].copy(), o25[i + 1].copy(), o25[i].copy()
        if i == 0: a[1] = e[1] = Y_FF
        if i == 4: b[1] = c[1] = Y_FF
        if i == 1: b = D.seg(1)[0] + D.seg(1)[3] * (20.0 + T_BAND) + D.seg(1)[2] * (q['L'] - 24.0); c = b + D.seg(1)[3] * T_PC      # schraege Scheibe endet 24 vor der Ecke: der hintere Pfosten steht mit seiner Kante 3,5 ueber die Wandebene
        if i == 3: a = D.seg(3)[0] + D.seg(3)[3] * (20.0 + T_BAND) + D.seg(3)[2] * 24.0; e = a + D.seg(3)[3] * T_PC
        sh = prism([a, b, c, e], ZB, ZT); sc = []
        for z, pre in ROWS:
            for pn, p in PR.items():
                if not pn.startswith(pre) or not (pn.endswith(nm[-9:]) if False else True): continue
                if nm == "Rueckwand" and "hinten" not in pn: continue
                if nm.startswith("Seite_gerade") and not ("Seite_gerade" in pn and pn.endswith(nm[-1])): continue
                if nm.startswith("Seite_schraeg") and not ("Seite_schraeg" in pn and pn.endswith(nm[-1])): continue
                u0, u1 = _urange(i, p)
                A.add(f"Dichtband_{nm}_{pn}_{z:.0f}", "Dichtung", wbox(i, u0 + 2, u1 - 2, z - 7.5, z + 7.5, 0.0, T_BAND), **BD)
                for u in _reihe(u0, u1): sc.append((u, z))
        for (u, z) in sc: sh = sh.cut(cyl(wl(i, u, z, -1.0), wl(i, u, z, 8.0), 2.9)); sj("M5", 12, wl(i, u, z), q["n"], q["d"], T_BAND + T_PC, "Wand")
        A.add(f"Wand_PC_{nm}", "Waende", sh, bez=f"Wandscheibe Polycarbonat klar {T_PC:.0f}, {len(sc)} Bohrungen D 5,8", dim=f"{q['L'] + 40:.0f} x {ZT - ZB:.0f} x {T_PC:.0f}", **PCK)
    # ---------------- Eckleisten aussen ueber den Gehrungsfugen (Knick am Turm A / B, hintere Ecken): Alu 2 gekantet, mit Dichtband geklebt
    for i in (1, 2, 3, 4):
        V5, V7 = o25[i], o27[i]; dp, dn = D.seg(i - 1)[2], D.seg(i)[2]
        l1, l2 = (48.0 if i == 2 else 20.0), (48.0 if i == 3 else 20.0); pl = [V5 - dp * l1, V5, V5 + dn * l2, V7 + dn * l2, V7, V7 - dp * l1]            # hintere Ecken: langer Schenkel ueberdeckt das Ende der schraegen Scheibe
        A.add(f"Eckleiste_{['', 'Knick_R', 'hinten_R', 'hinten_L', 'Knick_L'][i]}", "Waende", prism(pl, ZB, ZT), col="#9AA3AD", wk="alu", src="Fertigungsteil (Kantteil)", bez="Eckleiste Alu 2 gekantet (Schenkel 20 / 20, hinten 48 / 20), aussen ueber der Scheibenfuge, mit Acrylat-Klebeband", dim=f"L = {ZT - ZB:.0f}")
    # ---------------- Front oben: feste Scheibe (Holm 805 bis Kopfrahmen), verschraubt an Holm 805, Ring 1080, Kopfrahmen, Pfosten
    fs = box(-XS - 20, XS + 20, Y_FF - T_BAND - T_PC, Y_FF - T_BAND, Z_FS, ZT); sc = []
    for z, pn in ((D.Z_HOLM, "Traegerholm_Spuleneinheit_805"), (D.RINGS[1], "Ring_1080_vorn"), (ZT - 60.0, "Kopfrahmen_vorn"), (ZT - 20.0, "Kopfrahmen_vorn")):
        A.add(f"Dichtband_Front_{z:.0f}", "Dichtung", box(-XS + 22, XS - 22, Y_FF - T_BAND, Y_FF, z - 7.5, z + 7.5), **BD); sc += [(x, z, 0) for x in _reihe(-XS + 20, XS - 20, tmax=150.0)]
    for sg in (-1, 1):
        A.add(f"Dichtband_Front_Pfosten_{'LR'[sg > 0]}", "Dichtung", box(sg * XS - 7.5, sg * XS + 7.5, Y_FF - T_BAND, Y_FF, Z_FS + 2, ZT - 2), **BD); sc += [(sg * XS, z, 1) for z in (880.0, 960.0, 1180.0, 1270.0)]
    for (x, z, v) in sc: fs = fs.cut(cyl((x, Y_FF + 1, z), (x, Y_FF - 9, z), 2.9)); sj("M5", 12, (x, Y_FF, z), -EY, EZ if v else EX, T_BAND + T_PC, "Front")
    A.add("Wand_PC_Front_oben", "Waende", fs, bez=f"Frontscheibe oben Polycarbonat klar {T_PC:.0f} (fest, hinter der Filamentbox)", dim=f"{2 * XS + 40:.0f} x {ZT - Z_FS:.0f} x {T_PC:.0f}", **PCK)
    # ---------------- Tueranschlag oben: Alu-Winkel 20 x 20 x 2 unter dem Holm 805 (Schenkel nach unten in der Frontebene) + Dichtprofil ringsum
    za = D.Z_HOLM - 20.0
    A.add("Tueranschlag_oben", "Tueren", fuse(box(-XS + 52, XS - 52, Y_FF, Y_FF + 20, za - 2.0, za), box(-XS + 52, XS - 52, Y_FF, Y_FF + 2.0, za - 20.0, za)), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Tueranschlag oben: Alu-Winkel 20 x 20 x 2 unter dem Holm 805", dim=f"L = {2 * XS - 104:.0f}")
    for sg in (-1, 1): A.add(f"Tueranschlag_Ecke_{'LR'[sg > 0]}", "Tueren", box(min(sg * (XS - 52), sg * (XS - 25.4)), max(sg * (XS - 52), sg * (XS - 25.4)), Y_FF, Y_FF + 2.0, za - 20.0, za - 5.2), col="#F0A85A", wk="druck", src="Druckteil", bez="Anschlagstueck (gedruckt) unter dem Knoten am Holm 805: setzt den Tueranschlag bis zum Pfosten fort, 2 x M3 in den Knoten")
    for x in _reihe(-XS + 52, XS - 52, tmax=150.0): nsc[0] += 1; A.screw(f"Schraube_Tueranschlag_{nsc[0]:04d}", "M5", 10, (x, YFP, za - 2.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Tueranschlag_{nsc[0]:04d}_Nutenstein", "M5", (x, YFP, za), -EZ, EX)
    DP = dict(col="#1E1E1E", wk="epdm", src="Kaufteil (Meterware)", bez="Tuerdichtung EPDM-Hohlprofil 10 x 4 (auf 2 gedrueckt), selbstklebend")
    for sg in (-1, 1): A.add(f"Tuerdichtung_Pfosten_{'LR'[sg > 0]}", "Tueren", box(sg * (XS - 14) - 5, sg * (XS - 14) + 5, Y_TUER, Y_FF, ZB + 60, za - 8), **DP)          # innen an der Pfostenkante, die Scharniere sitzen aussen daneben
    A.add("Tuerdichtung_unten", "Tueren", box(-XS + 9, XS - 9, Y_TUER, Y_FF, ZB + 50, ZB + 60), **DP); A.add("Tuerdichtung_oben", "Tueren", box(-XS + 9, XS - 9, Y_TUER, Y_FF, za - 8, za - 2), **DP)
    # ---------------- 2 Tuerfluegel PC 6: aufliegend vor der Front, je 3 Aushaengescharniere am Pfosten, Buegelgriff, 2 Magnete, Mittelleiste am linken Fluegel
    ZH = (20.0, 355.0, 690.0); XH = XS + 20.0 - 7.0; YH = Y_TUER - T_TUER - 7.0                    # Scharnierachse: 7 innerhalb der Aussenkante, 7 vor der Tuerflaeche
    sa = fuse(box(-19, 3, 7.0 + T_TUER, 7.0 + T_TUER + 2.0, -30, -1), box(-6, 3, -1.0, 7.0 + T_TUER + 0.1, -30, -1), cyl((0, 0, -30), (0, 0, -1), 5.0)).cut(cyl((0, 0, -31), (0, 0, 0), 2.0))
    sb = fuse(box(-40, -4, 1.5, 7.0, 1, 30), box(-6, 0, -3, 7.0, 1, 30), cyl((0, 0, 1), (0, 0, 30), 5.0)).cut(cyl((0, 0, 0), (0, 0, 31), 2.0)); stift = cyl((0, 0, -30), (0, 0, 30), 2.0)
    gr = fuse(cyl((0, 0, -64), (0, -34, -64), 6.0), cyl((0, 0, 64), (0, -34, 64), 6.0), cyl((0, -34, -70), (0, -34, 70), 6.0))
    for sg in (-1, 1):
        sd = "LR"[sg > 0]; x0, x1 = (1.5, XS + 20.0) if sg > 0 else (-XS - 20.0, -1.5); tb = box(x0, x1, Y_TUER - T_TUER, Y_TUER, Z_T0, Z_T1); M = np.diag([float(sg), 1.0, 1.0])
        for z in ZH: tb = tb.cut(box(min(sg * (XS - 6), sg * (XS + 21)), max(sg * (XS - 6), sg * (XS + 21)), Y_TUER - T_TUER - 1, Y_TUER + 1, z - 32, z + 0.5))      # Ausschnitt fuer die Pfostenhaelfte des Scharniers
        A.add(f"Tuer_PC_{sd}", "Tueren", tb, bez=f"Tuerfluegel Polycarbonat klar {T_TUER:.0f}, 3 Ausschnitte 27 x 32 fuer die Scharniere, Bohrungen fuer Griff / Scharniere / Leiste", dim=f"{x1 - x0:.1f} x {Z_T1 - Z_T0:.1f} x {T_TUER:.0f}", **PCK)
        for k, z in enumerate(ZH):
            sA = sa if sg > 0 else sa.mirror("YZ"); sB = sb if sg > 0 else sb.mirror("YZ")
            A.add(f"Scharnier_{sd}{k + 1}_Pfosten", "Tueren", sA, t=(sg * XH, YH, z), col="#8A9099", kg=0.055, src="Kaufteil", key=("sa", sg), bez="Aushaengescharnier, Haelfte am Profil 40 (Zinkdruckguss, Stift D 4)", norm="Katalogteil, Masse am Teil pruefen")
            A.add(f"Scharnier_{sd}{k + 1}_Tuer", "Tueren", sB, t=(sg * XH, YH, z), col="#8A9099", kg=0.045, src="Kaufteil", key=("sb", sg), bez="Aushaengescharnier, Haelfte am Flaechenelement 6", norm="Katalogteil, Masse am Teil pruefen")
            A.add(f"Scharnier_{sd}{k + 1}_Stift", "Tueren", stift, t=(sg * XH, YH, z), col="#C9CDD2", wk="va", src="Kaufteil", key="stift", bez="Scharnierstift D 4 x 60 (Teil des Scharniers)")
            nsc[0] += 1; A.slot_joint(f"Schraube_Scharnier_{nsc[0]:04d}", "M5", 10, (sg * XS, Y_FF, z - 15.5), -EY, EZ, T_TUER + 4.0, typ="iso7380_1")
            for dz in (9.0, 22.0): nsc[0] += 1; A.screw(f"Schraube_Scharnier_{nsc[0]:04d}", "M4", 16, (sg * (XH - 24), Y_TUER - T_TUER - 5.5, z + dz), -EY, "iso7380_1"); A.nut(f"Mutter_Scharnier_{nsc[0]:04d}", "M4", (sg * (XH - 24), Y_TUER, z + dz), EY)
        xg = sg * 60.0
        A.add(f"Tuergriff_{sd}", "Tueren", gr, t=(xg, Y_TUER - T_TUER, 360.0), col="#1E1E1E", kg=0.085, src="Kaufteil", key="griff", bez="Buegelgriff 128, Alu schwarz eloxiert, M5 von hinten", norm="Katalogteil Lochabstand 128")
        for dz in (-64.0, 64.0): nsc[0] += 1; A.screw(f"Schraube_Griff_{nsc[0]:04d}", "M5", 16, (xg, Y_TUER, 360.0 + dz), EY, "iso7380_1")
        for k, (zm, zf_) in enumerate(((ZB + 70.0, 9.0), (za - 14.0, 4.5))):
            xm = sg * 150.0; rm = 8.0 if k == 0 else 5.0
            A.add(f"Magnethalter_{sd}{k + 1}", "Tueren", box(xm - 14, xm + 14, Y_FF - 1.6, Y_FF, zm - zf_, zm + zf_), col="#F0A85A", wk="druck", src="Druckteil", bez="Magnethalter (gedruckt, auf der Anschlagflaeche innerhalb der Dichtung, geklebt), fuer Topfmagnet D 16 (unten) / D 10 (oben)")
            A.add(f"Topfmagnet_{sd}{k + 1}", "Tueren", cyl((xm, Y_FF - 1.6, zm), (xm, Y_FF - 1.95, zm), rm), col="#C9CDD2", kg=0.006 if k == 0 else 0.003, src="Kaufteil", bez="Topfmagnet D 16 x 4,5 (unten) / D 10 x 4,5 (oben), SmCo (55 Grad C), im Halter versenkt", key=("tm", k))
            A.add(f"Haftscheibe_{sd}{k + 1}", "Tueren", cyl((xm, Y_TUER, zm), (xm, Y_TUER + 0.05, zm), rm), col="#C9CDD2", kg=0.003, src="Kaufteil", bez="Haftscheibe D 16 / D 10 selbstklebend (an der Tuer innen)", key=("hs", k))
        A.add(f"Tuerkontakt_{sd}", "Sensoren", box(sg * 250 - 14, sg * 250 + 14, Y_FF + 2.0, Y_FF + 15.0, za - 20.0, za - 9.0), col="#2E4053", kg=0.02, src="Kaufteil", bez="Tuerkontakt: Reed-Schalter im Gehaeuse 28 x 14 x 13 (am Tueranschlag innen), Betaetigungsmagnet an der Tuer", norm="Katalogteil Magnetschalter, Schliesser, bis 80 Grad C")
        A.add(f"Tuerkontakt_Magnet_{sd}", "Sensoren", box(sg * 250 - 14, sg * 250 + 14, Y_TUER + 0.1, Y_TUER + 1.9, za - 19.0, za - 10.0), col="#7D8794", kg=0.008, src="Kaufteil", bez="Betaetigungsmagnet zum Tuerkontakt (flach, geklebt)")
    A.add("Tuer_Mittelleiste", "Tueren", box(-13.5, 16.5, Y_TUER - T_TUER - 3.0, Y_TUER - T_TUER, Z_T0 + 4, Z_T1 - 4), col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Mittelleiste Alu-Flach 30 x 3 aussen am linken Fluegel, ueberdeckt den Spalt (Dichtband zum rechten Fluegel)", dim=f"L = {Z_T1 - Z_T0 - 8:.0f}")
    for z in np.linspace(Z_T0 + 40, Z_T1 - 40, 6): nsc[0] += 1; A.screw(f"Schraube_Mittelleiste_{nsc[0]:04d}", "M4", 12, (-8.0, Y_TUER - T_TUER - 3.0, float(z)), -EY, "iso7380_1"); A.nut(f"Mutter_Mittelleiste_{nsc[0]:04d}", "M4", (-8.0, Y_TUER, float(z)), EY)
    # ---------------- Deckel PC 4 auf Dichtband: verschraubt in die obere Nut des Kopfrahmens und der Dachholme
    dk = prism(G.off(26.0), ZT + T_BAND, ZT + T_BAND + T_PC); sc = []
    for pn, p in PR.items():
        if not pn.startswith(("Kopfrahmen", "Dachholm")): continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]; off_ = [0.0] if pn.startswith("Kopfrahmen") else [-20.0, 20.0]; ex = p["mR"][:, 0]
        for o_ in off_:
            if pn.startswith("Kopfrahmen") or o_ < 0: A.add(f"Dichtband_Deckel_{pn}_{o_:.0f}", "Dichtung", box(-7.5 if o_ == 0 else -27.5, 7.5 if o_ == 0 else 27.5, -0.5, 0.5, 4, L - 4).moved(loc(p["mR"], a + EZ * (ZT + 0.5 - a[2]))), **BD)
            for s_ in _reihe(0, L, rand=30.0, tmax=190.0): q_ = a + d * s_ + ex * o_; sc.append((q_[0], q_[1], d))
    for (x, y, d) in sc: dk = dk.cut(cyl((x, y, ZT - 1), (x, y, ZT + 9), 2.9)); sj("M5", 12, (x, y, ZT), EZ, d, T_BAND + T_PC, "Deckel")
    A.add("Deckel_PC", "Waende", dk, bez=f"Deckel Polycarbonat klar {T_PC:.0f}, {len(sc)} Bohrungen D 5,8", **PCK)
    # ---------------- Boden PC 5 getoent: liegt auf Grundrahmen und Bodenkreuz, um Tuerme / Pfosten / Knoten exakt ausgeschnitten (Fuge mit Silikon), verschraubt
    bo = prism(G.off(19.0), D.Z_PROF0, D.ZB_TOP); kn = [p for p in D.fest() if p["grp"] == "Verbinder"]
    for p in list(PR.values()):
        if p["name"].startswith(("Turm_", "Pfosten_")): bo = bo.cut(D._obox(p, 0.6))
    for p in kn:
        if p["shape"].BoundingBox().zmax > D.Z_PROF0 + 0.2: bo = bo.cut(p["shape"])
    SUP = [(0.0, -150.0), (-130.0, D.Y_REAR), (130.0, D.Y_REAR)]
    for (x, y) in SUP: bo = bo.cut(cyl((x, y, D.Z_PROF0 - 1), (x, y, D.ZB_TOP + 1), 7.6))
    sc = []
    for pn, p in PR.items():
        if not pn.startswith(("Grundrahmen", "Bodenholm")) or "hinten_quer" in pn: continue
        a = p["mt"]; d = p["mR"][:, 2]; L = p["plen"]
        for s_ in _reihe(0, L, rand=45.0, tmax=210.0):
            q_ = a + d * s_
            if any(np.linalg.norm(q_[:2] - np.array(c)) < 30 for c in SUP): continue
            if any(k["shape"].BoundingBox().zmax > D.Z_PROF0 + 0.2 and k["shape"].isInside(cq.Vector(q_[0], q_[1], D.Z_PROF0 - 2.0)) for k in kn): continue
            sc.append((q_[0], q_[1], d))
    for (x, y, d) in sc: bo = bo.cut(cyl((x, y, D.Z_PROF0 - 1), (x, y, D.ZB_TOP + 1), 2.9)); sj("M5", 12, (x, y, D.Z_PROF0), EZ, d, T_FLR, "Boden")
    A.add("Boden_PC_getoent", "Waende", bo.clean(), col="#2B2F36", alpha=0.85, wk="pct", src="Zuschnitt", bez=f"Bodenplatte Polycarbonat getoent {T_FLR:.0f}, um Tuerme, Pfosten und Knoten ausgeschnitten, {len(sc)} Bohrungen D 5,8")
    print("Huelle", len(A.parts), "Teile", round(time.time() - t0, 1), "s", flush=True)
    return A.parts
def schrauben():
    """Verschraubung der Mechanik: Knoten (M6 in Nutensteine), Schienen (M5 x 16 im Bohrbild 60), Antrieb, Spanner, Dockleiste."""
    t0 = time.time(); P = D.fest(); PR = D._c["PR"]; A = G.Asm(); inn = [np.array(q) for q in D._poly_off(D.CL, 19.0)]; allp = list(PR.values()); n = [0]; miss = []
    def frei(pt, own):
        if not G.pip(pt, inn) or not (ZB + 2 < pt[2] < ZT - 2): return False
        for p in allp:
            if p is own: continue
            l = p["mR"].T @ (pt - p["mt"]); hx = 40.0 if "40x80" in p["bez"] else 20.0
            if abs(l[0]) < hx + 7 and abs(l[1]) < 27 and -6 < l[2] < p["plen"] + 6: return False
        return True
    for k in [p for p in P if p["grp"] == "Verbinder"]:
        c, r = np.asarray(k["kn"]["c"], float), k["kn"]["r"]
        for nm in k["kn"]["namen"]:
            p = PR[nm]; R, t, L = p["mR"], p["mt"], p["plen"]; zl = float((R.T @ (c - t))[2]); hx = 40.0 if "40x80" in p["bez"] else 20.0; z0, z1 = max(12.0, zl - r + 14.0), min(L - 12.0, zl + r - 14.0)
            if z1 < z0: continue
            zs = [z0, z1] if z1 - z0 >= 36.0 else [0.5 * (z0 + z1)]
            faces = [((0, sy, 0), (x, sy * 20.0)) for sy in (1, -1) for x in ((0.0,) if hx < 30 else (-20.0, 20.0))] + [((sx, 0, 0), (sx * hx, 0.0)) for sx in (1, -1)]; used = []
            for z_ in zs:
                best = None
                for nl, (px, py) in faces:
                    nl = np.array(nl, float); o = R @ np.array([px, py, z_]) + t; nw = R @ nl; hp = o + nw * 8.0
                    if not frei(hp, p) or not k["shape"].isInside(cq.Vector(*(o + nw * 2.5))): continue
                    sc = (0 if tuple(nl) not in used else 1, -float(nw @ (np.r_[0.0, 0.0, o[2]] - o)) / 1000.0); best = (sc, o, nw, tuple(nl)) if best is None or sc < best[0] else best
                if best is None: miss.append((k["name"], nm)); continue
                used.append(best[3]); n[0] += 1; A.slot_joint(f"Schraube_Knoten_{n[0]:04d}", "M6", 14, best[1], best[2], R[:, 2], 5.0, typ="iso7380_1")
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
        for i, z in enumerate((-45.0, 12.0)): A.slot_joint(f"Schraube_Spanner_{tn}_{i}", "M5", 12, tw((xb, 12, D.Z_IDLER + z)), ey, EZ, 5.0, typ="iso10642")
        A.screw(f"Achse_Umlenkrolle_{tn}", "M5", 30, tw((xb, 41.0, D.Z_IDLER)), ey, wash=False)
    for i, x in enumerate((-150.0, -50.0, 50.0, 150.0)): A.slot_joint(f"Schraube_Dockleiste_{i}", "M5", 16, (x, D.Y_DH + 20.0, D.RINGS[0]), EY, EX, 10.0, typ="iso10642")
    for p in A.parts: p["grp"] = "Schrauben"
    print("Schrauben Mechanik", len(A.parts), "Teile;", nk, "Knotenschrauben; ohne Platz:", len(miss), miss[:6], round(time.time() - t0, 1), "s", flush=True)
    return A.parts
if __name__ == "__main__":
    P = build() + schrauben()
    import collections; print(collections.Counter(p["grp"] for p in P))
    for p in P: G.wk(p)
    print("Masse Huelle kg", round(sum(G.wk(p)[2] for p in P), 1), {g: round(sum(G.wk(p)[2] for p in P if p["grp"] == g), 1) for g in set(p["grp"] for p in P)})
