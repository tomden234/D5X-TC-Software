"""D5X-TC v12 - Konzept (Machbarkeit) auf Basis des v11-Modells: Filamentbox mit 4 Abteilen, Spindel vor dem Turm, E-Box / Abluft hinten,
Seiten unten klar, grosse Teilewanne, INDX hoeher, Display.  Konzeptkoerper sind einfache Huellkoerper, KEINE Fertigungsgeometrie.
D5X_VAR=v11 python3 -m v12.konzept12 [pose ...]      -> Durchdringungspruefung der Konzeptkoerper gegen das uebrige v11-Modell"""
import math, os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
import cadquery as cq
from v11 import norm11 as N, frame11 as F, chamber11 as K, elec11 as E, bed11 as B, head11 as H, spool11 as S, total11 as T
from v11.norm11 import loc, box, cyl, prism, cut, fuse
from v11.frame11 import Asm, EZ, tw, tower_frame
from v7 import cad7 as C7

# ---------------------------------------------------------------- Parameter des Konzepts
Y_S = 78.0                                   # Spindelachse: Turm lokal (0, 78) = mittig vor dem Turm, R 322 (v11: (+-68, 10) seitlich)
TRAY = (-240.0, 240.0, -412.0, -170.0, 110.0)   # Teilewanne x0, x1, y0, y1, Hoehe
EBH = (400.0, 960.0, 150.0, 150.0)           # E-Box hinten: Breite, Hoehe, Tiefe, z0
FIH = (-310.0, -10.0, 1118.0, 1418.0, 140.0) # Filter hinten: x0, x1, z0, z1, Tiefe
DUCT = (-160.0, 1250.0)                      # Abluftstutzen in der Rueckwand (x, z)
HEAT_X = 170.0                               # Kammerheizer an der Rueckwand bei x +-170
# Filamentbox: Aussenmass wie v11 (780 x 280 x 235), innen 4 Abteile zu je 2 Spulen
BX = (-390.0, 390.0); BY = (S.Y_R - S.DEP, S.Y_R); BZ = (S.Z0, S.Z1); Z_TUB = S.Z0 + 110.0
CH_W, PART_T, BAY = 160.0, 12.0, 44.0        # lichte Abteilbreite, Trennwand (2 x Blech + 8 Daemmung), Endfach je Seite
CH_X0 = [-(2 * CH_W + 1.5 * PART_T) + i * (CH_W + PART_T) for i in range(4)]      # linke Innenkante der Abteile
SP_DX = (42.5, 117.5)                        # Spulenmitten im Abteil (Spule 67 breit, Teilung 75)
SP_X = [x0 + d for x0 in CH_X0 for d in SP_DX]
Y_SP, Z_SP = S.Y_SP, S.Z_SP
DISP = {"5": (143.5, 91.5, 16.0, "Raspberry Pi Touch Display 2, 5 Zoll, 720 x 1280"), "7": (189.5, 120.0, 15.0, "Raspberry Pi Touch Display 2, 7 Zoll, 720 x 1280"),
        "10": (248.1, 166.9, 15.0, "Raspberry Pi Touch Display 2, 10,1 Zoll, 1200 x 1920"), "13": (330.0, 200.0, 20.0, "13,3 Zoll HDMI-Touch 1920 x 1080 (Aussenmass geschaetzt)")}
D1 = (0.0, 1221.0)                           # Display vorn oben: Mitte (x, z) im festen Feld ueber Ring 1080
D2 = (441.75, 953.0)                         # kleines Display im rechten Fuellfeld (hochkant, aufgesetzt)
COLK = dict(neu="#E8833A", klar="#BFE3F0", wanne="#C9CDD2", heiz="#C0504D", sil="#F2C14E", feed="#2F5FB3", el="#7FBF8C", disp="#1B1B1F", spule="#3C8DBC", box="#4A4F57")

DROP = ("EBox_", "Schraube_EBox", "Filter_", "Schraube_Filter", "Abluft", "Kammerheizer", "Teilewanne", "Bettschlitten_", "Spindel_", "Mutter_SFU_", "Schraube_Mutter_", "Festlager_FK10_", "Schraube_FK10_",
        "Kupplung_", "Motor_Bett_", "Motorlaterne_", "Schraube_Motor_Bett_", "Schraube_Laterne_", "Schraube_Bettschlitten_", "Daemmplatte_rechts_1", "Daemmplatte_links_1", "Schraube_Bodenlasche_rechts", "Schraube_Bodenlasche_links",
        "Schraube_Innenblech_rechts_500", "Schraube_Innenblech_links_500", "Schraube_Aussenblech_rechts_500", "Schraube_Aussenblech_links_500", "Schraube_Aussenblech_rechts_-320", "Schraube_Aussenblech_links_-320")
def _re(p, shape):
    p = dict(p); p["shape"] = shape
    for k in ("mkey", "mbase", "mR", "mt", "mesh"): p.pop(k, None)
    return p
def schlitten12():
    """Bettschlitten v12 (Turm lokal, z = 0 Drehgelenk): Platte auf 2 MGN15H, Arm zur Gabel, Mutter SFU1204 mittig im Arm bei y = Y_S."""
    Yh = B.Y_HNG
    f = fuse(box(-44, 44, 36, 46, -2, 72), box(-12, 12, 46, Yh - 11, -12, 12), box(-23, 23, Y_S - 23, Y_S + 23, -14, 22), box(-4, 4, 46, Y_S - 23, 12, 46),
             box(-16, 16, Yh - 16, Yh - 11, -12, 12), box(-16, -9, Yh - 11, Yh + 9, -12, 12), box(9, 16, Yh - 11, Yh + 9, -12, 12))
    return cut(f, cyl((-20, Yh, 0), (20, Yh, 0), 4.0), cyl((0, Y_S, -20), (0, Y_S, 30), 11.2))
def spule(): return fuse(cyl((-33.5, 0, 0), (-29.5, 0, 0), 100.0), cyl((29.5, 0, 0), (33.5, 0, 0), 100.0), cyl((-33.5, 0, 0), (33.5, 0, 0), 88.0)).cut(cyl((-40, 0, 0), (40, 0, 0), 26.0))

def build(pose="ref", display="10"):
    """-> (alt, neu): v11-Teile, die bleiben (teils angepasst), und die Konzeptkoerper v12."""
    P = T.build(pose); zh = None
    for p in P:
        if p["name"].startswith("Strebe_Auge_"): pass
    bd = C7.BED.solve(C7.POSES[pose]["bed"][0] - 90.0, C7.POSES[pose]["bed"][1], 0.0); zh = [float(z) for z in bd["zh"]]
    alt = []
    WR, WL, WH, WV = (K.WALL[k] for k in "RLHV")
    cutlow = box(-2000, 2000, -2000, 2000, -1000, F.RINGS[0] - 2.0)                       # Seitenwaende unter Ring 500 -> klare Scheiben
    duct = cyl((DUCT[0], 380, DUCT[1]), (DUCT[0], 700, DUCT[1]), 41.0)
    dw, dh, dt, _ = DISP[display]; pocket = box(D1[0] - dw / 2 - 1, D1[0] + dw / 2 + 1, K.Y_FF - 3.0, K.Y_FF + dt, D1[1] - dh / 2 - 1, D1[1] + dh / 2 + 1)
    for p in P:
        n = p["name"]
        if p["bg"].startswith("BG3") or n.startswith(DROP): continue
        if n in ("Innenblech_rechts", "Innenblech_links", "Aussenblech_rechts", "Aussenblech_links"): p = _re(p, p["shape"].cut(cutlow))
        elif n in ("Innenblech_hinten", "Aussenblech_hinten", "Daemmplatte_hinten_3"): p = _re(p, p["shape"].cut(duct))
        elif n in ("Aussenblech_vorn_oben", "Daemmplatte_vorn_oben"): p = _re(p, p["shape"].cut(pocket))
        elif n in ("Bodenplatte", "Bodendaemmung"):
            sh = p["shape"]
            for t in "ABC": c = tw(t, (0, Y_S, 0)); sh = sh.cut(cyl((c[0], c[1], -500), (c[0], c[1], 0), 7.0 if n == "Bodenplatte" else 50.0))
            p = _re(p, sh)
        alt.append(p)
    A = Asm(); A.COL = COLK
    def add(name, grp, shape, col, alpha=1.0, bez=None): A.add(name, grp, shape, col=COLK.get(col, col), alpha=alpha, bez=bez or name, src="Konzeptkoerper v12")
    def wadd(k, name, grp, u0, u1, z0, z1, w0, w1, col, alpha=1.0, bez=None):
        W = K.WALL[k]; A.add(name, grp, box(u0, u1, z0, z1, w0, w1), W["R"], W["o"], col=COLK.get(col, col), alpha=alpha, bez=bez or name, src="Konzeptkoerper v12")
    # ---- 1) Seiten unten klar: Doppelscheibe PC 4 innen / PC 5 aussen im Feld Boden ... Ring 500
    for k, nm in (("R", "rechts"), ("L", "links")):
        L = K.WALL[k]["L"]; m0, m1 = K.member(k)
        wadd(k, f"Scheibe_innen_{nm}", "Seiten klar", 8.0 if k == "R" else 38.0, L - 38.0 if k == "R" else L - 8.0, K.Z_FL, F.RINGS[0] - 2.5, -2.0, 2.0, "klar", 0.35, "Seitenscheibe innen, PC 4 klar")
        wadd(k, f"Scheibe_aussen_{nm}", "Seiten klar", m0 + 16, m1 - 16, F.Z_FLOOR + 2.5, F.RINGS[0] - 2.5, 42.0, 47.0, "klar", 0.35, "Seitenscheibe aussen, PC 5 klar")
    # ---- 2) E-Box, Abluftfilter, Kammerheizer an der Rueckwand
    Lh = WH["L"]; uc = Lh / 2; w, h, d, z0 = EBH
    A.add("EBox_hinten_Gehaeuse", "Rueckwand", E.shell(uc - w / 2, uc + w / 2, z0, z0 + h, d, [(uc + s * 160, z) for s in (-1, 1) for z in F.RINGS]), WH["R"], WH["o"], col=COLK["box"], bez="E-Box 400 x 960 x 150 an der Rueckwand", src="Konzeptkoerper v12")
    A.add("EBox_hinten_Deckel", "Rueckwand", E.cover(uc - w / 2, uc + w / 2, z0, z0 + h, d), WH["R"], WH["o"], col="#59626E", bez="E-Box Deckel", src="Konzeptkoerper v12")
    fu0, fu1 = uc - FIH[1], uc - FIH[0]; ud = uc - DUCT[0]
    A.add("Filter_hinten_Gehaeuse", "Rueckwand", E.shell(fu0, fu1, FIH[2], FIH[3], FIH[4], [(fu0 + 40, K.Z_TS), (fu1 - 40, K.Z_TS)], (ud, DUCT[1])), WH["R"], WH["o"], col=COLK["box"], bez="Abluftfilter 300 x 300 x 140 an der Rueckwand", src="Konzeptkoerper v12")
    A.add("Filter_hinten_Deckel", "Rueckwand", E.cover(fu0, fu1, FIH[2], FIH[3], FIH[4], ((fu0 + fu1) / 2, FIH[2] + 150.0)), WH["R"], WH["o"], col="#59626E", bez="Filterdeckel mit Luefter 120", src="Konzeptkoerper v12")
    A.at("Abluftstutzen_hinten", "Rueckwand", E.stutzen(), K.wl("H", ud, DUCT[1], 0), WH["n"], EZ, col="#9AA3AD", bez="Abluftstutzen D 80 durch die Rueckwand", src="Konzeptkoerper v12")
    for s in (-1, 1): wadd("H", f"Kammerheizer_hinten_{'LR'[s > 0]}", "Rueckwand", uc - s * HEAT_X - 65, uc - s * HEAT_X + 65, -250.0, -110.0, -56.0, -6.0, "heiz", 1.0, "PTC-Umluftheizer 400 W an der Rueckwand")
    # ---- 3) Teilewanne gross
    x0, x1, y0, y1, th = TRAY
    add("Teilewanne_gross", "Wanne", box(x0, x1, y0, y1, K.Z_FL, K.Z_FL + th).cut(box(x0 + 1.5, x1 - 1.5, y0 + 1.5, y1 - 1.5, K.Z_FL + 1.5, K.Z_FL + th + 5)), "wanne", 1.0, "Teilewanne 480 x 242 x 110, Edelstahl 1,5")
    # ---- 4) Bettantrieb: Spindel mittig vor dem Turm
    sc = schlitten12()
    for i, n in enumerate("ABC"):
        R, _ = tower_frame(n); c = tw(n, (0, Y_S, 0))[:2]; pz = lambda z, c=c: np.array([c[0], c[1], z])
        A.add(f"Bettschlitten12_{n}", "Bettantrieb", sc, R, tw(n, (0, 0, zh[i])), col=COLK["neu"], key="bs12", bez="Bettschlitten v12 mit Mutter im Arm", src="Konzeptkoerper v12")
        A.add(f"Spindel12_{n}", "Bettantrieb", B.spindel(), R, pz(B.Z_PL), col="#9AA3AD", key="spi", bez="Kugelgewindespindel SFU1204 mittig vor dem Turm", src="Konzeptkoerper v12")
        A.add(f"Mutter12_{n}", "Bettantrieb", B.sfu_nut(), R, pz(zh[i] + 22.0), col="#6E7780", key="sfun", bez="Kugelgewindemutter SFU1204", src="Konzeptkoerper v12")
        A.add(f"FK10_12_{n}", "Bettantrieb", B.fk10(), R, pz(B.Z_PL), col="#59626E", key="fk", bez="Festlager FK10", src="Konzeptkoerper v12")
        A.add(f"Laterne12_{n}", "Bettantrieb", B.laterne(), R, pz(F.Z_FLOOR), col=COLK["neu"], key="lat", bez="Motorlaterne (nicht mehr gedreht)", src="Konzeptkoerper v12")
        A.at(f"Motor12_{n}", "Bettantrieb", N.nema17(48.0, 24.0).fuse(cyl((0, 0, -78), (0, 0, -48), 20.0)), pz(F.Z_FLOOR - 40.0), EZ, R[:, 0], col="#3A3D42", key="mbr", bez="NEMA 17 mit Bremse", src="Konzeptkoerper v12")
    # ---- 5) Filamentbox: 4 Abteile zu je 2 Spulen
    sx0, sx1 = BX; y0, y1 = BY; z0, z1 = BZ
    tub = box(sx0, sx1, y0, y1, z0, Z_TUB).cut(box(sx0 + 8, sx1 - 8, y0 + 3, y1 - 3, z0 + 3, Z_TUB + 5)).fuse(box(sx0, sx1, y1 - 3, y1, Z_TUB, z1))
    for cx in CH_X0: tub = tub.cut(box(cx + 4, cx + 156, y0 - 1, y0 + 4, z0 + 3.5, z0 + 47))
    for x in SP_X: tub = tub.cut(cyl((x, y1 - 4, S.Z_OUT), (x, y1 + 1, S.Z_OUT), 4.2))
    add("Filamentbox_Wanne", "Filamentbox", tub, "box", 1.0, "Wanne 780 x 280 x 110 (Alu, aussen gedaemmt)")
    ends = (CH_X0[0] - PART_T, CH_X0[3] + CH_W)
    for j, x in enumerate([ends[0]] + [CH_X0[i] - PART_T for i in (1, 2, 3)] + [ends[1]]):
        add(f"Trennwand_{j}", "Filamentbox", box(x, x + PART_T, y0 + 3, y1 - 3, z0 + 3, z1 - (4.5 if 0 < j < 4 else 0.0)), "#8E949B", 1.0, "Trennwand 12 (2 x Blech 2 + Daemmung 8)")
    add("Elektronikfach_Platine", "Filamentbox", box(ends[1] + PART_T + 4, sx1 - 12, y0 + 30, y1 - 30, z0 + 20, z1 - 30), "el", 1.0, "Endfach rechts: Treiberplatine 8 Einzuege, 4 Heizkreise, Sensoren")
    sp = spule()
    for i, cx in enumerate(CH_X0):
        add(f"Deckel_{i + 1}", "Filamentbox", box(cx, cx + CH_W, y0, y1 - 3.2, Z_TUB, z1).cut(box(cx + 4, cx + CH_W - 4, y0 + 4, y1, Z_TUB - 1, z1 - 4)), "klar", 0.3, "Klappdeckel je Abteil, PC 4 klar, eigene Dichtung")
        add(f"Heizmodul_{i + 1}", "Filamentbox", box(cx + 30, cx + 130, y1 - 74, y1 - 6, z0 + 5, z0 + 51), "heiz", 1.0, "Heizmodul je Abteil: PTC 100 W + Luefter 40, Uebertemperaturschutz")
        add(f"Silikagel_{i + 1}", "Filamentbox", box(cx + 5, cx + 155, y0 - 4, y0 + 52, z0 + 4, z0 + 46), "sil", 1.0, "Silikagel-Schublade 150 x 52 x 42 (ca. 0,3 l), von vorn")
        for s in (-1, 1): add(f"Rolle_{i + 1}_{'vh'[s > 0]}", "Filamentbox", cyl((cx + 3, Y_SP + s * 50, S.Z_SH), (cx + CH_W - 3, Y_SP + s * 50, S.Z_SH), 9.0), "#9AA3AD", 1.0, "Laufrollenwelle je Abteil")
        for d in SP_DX:
            x = cx + d; k = SP_X.index(x)
            A.add(f"Spule_{k + 1}", "Filamentbox", sp, None, (x, Y_SP, Z_SP), col=COLK["spule"], alpha=0.45, key="sp12", bez="Spule D 200 x 67", src="Konzeptkoerper v12")
            add(f"Einzug_{k + 1}", "Filamentbox", fuse(box(x - 20, x + 20, y1 - 62, y1 - 6, 978.0, 1040.0), cyl((x + 20, y1 - 34, 1000.0), (x + 38, y1 - 34, 1000.0), 18.0)), "feed", 1.0, "Motorisierter Einzug: NEMA 14 flach (Klasse H) + Doppelrad, Filamentsensor")
            add(f"Auslass_{k + 1}", "Filamentbox", fuse(cyl((x, y1 - 6, S.Z_OUT), (x, y1 + 14, S.Z_OUT), 4.0), cyl((x, y1 + 14, S.Z_OUT), (x, y1 + 14, 1050.0), 4.0)), "#F5F5F5", 1.0, "Wanddurchfuehrung + Umlenkbogen zum Schlauchhalter")
    # ---- 6) Display
    dw, dh, dt, nm = DISP[display]
    add("Display_vorn_oben", "Display", box(D1[0] - dw / 2, D1[0] + dw / 2, K.Y_FF - 2.5, K.Y_FF - 2.5 + dt, D1[1] - dh / 2, D1[1] + dh / 2), "disp", 1.0, nm + " - buendig im festen Feld vorn oben")
    w5, h5, t5, n5 = DISP["5"]
    add("Display_Fuellfeld", "Display", box(D2[0] - h5 / 2, D2[0] + h5 / 2, K.Y_FF - 2.0 - t5 - 4.0, K.Y_FF - 2.0, D2[1] - w5 / 2, D2[1] + w5 / 2), "disp", 1.0, n5 + " - hochkant, aufgesetzt im rechten Fuellfeld")
    return alt, A.parts

def check(pose="ref", vmin=0.5):
    alt, neu = build(pose); out = []
    bb = lambda p: p["shape"].BoundingBox()
    ok_pairs = (("Mutter12_", "Spindel12_"), ("Spindel12_", "FK10_12_"))
    allp = [(p, bb(p)) for p in neu] + [(p, bb(p)) for p in alt]
    for i, (a, ba) in enumerate(allp[:len(neu)]):
        for j, (b, b2) in enumerate(allp):
            if j <= i: continue
            if ba.xmax < b2.xmin or b2.xmax < ba.xmin or ba.ymax < b2.ymin or b2.ymax < ba.ymin or ba.zmax < b2.zmin or b2.zmax < ba.zmin: continue
            if any(a["name"].startswith(x) and b["name"].startswith(y) or a["name"].startswith(y) and b["name"].startswith(x) for x, y in ok_pairs): continue
            try: v = a["shape"].intersect(b["shape"]).Volume()
            except Exception: v = -1.0
            if v > vmin or v < 0: out.append((round(v, 1), a["name"], b["name"]))
    return len(neu), len(alt), sorted(out, reverse=True)
if __name__ == "__main__":
    for pose in ([a for a in sys.argv[1:] if a in C7.POSES] or ["ref"]):
        n, m, out = check(pose); print(f"{pose}: {n} Konzeptkoerper gegen {m} v11-Teile: {len(out)} Durchdringungen > 0,5 mm3", flush=True)
        agg = {}
        for v, a, b in out:
            k = (a.rstrip("0123456789_ABCLRvh"), b.rstrip("0123456789_ABCLRvh")); agg.setdefault(k, []).append((v, a, b))
        for k, L in sorted(agg.items(), key=lambda t: -t[1][0][0]): print(f"   {len(L):3d} x max {L[0][0]:9.1f}  {L[0][1]}  <->  {L[0][2]}")
