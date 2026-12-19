"""D5X-TC v14 - Anbauten als Detailteile: Filamentbox (spool12, vor der Frontscheibe an 2 Tragholmen), Schlauchdurchfuehrungen, Reinigungsstation mit Schacht und Schublade, 3 USB-Kameras,
24-V-Beleuchtung (4 Kanaele), 2 x BIQU Panda Breath, Abluftfilter mit Klappe, CPAP-Geblaese, Display 13,3 Zoll, Not-Halt.   python3 -m v12.anbau14"""
import math, time
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta14 as D, g14 as G, spool12 as SP, zub13j as ZU, huelle14 as HU
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
from .g14 import EZ, ZB, ZT, ZF, XS, YFP, YK, XB, YBP, T_PC, T_BAND, W, wl, wbox
EX, EY = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]); Y_FF = HU.Y_FF; Y_PF = Y_FF - T_BAND - T_PC          # Frontscheibe aussen (-438,5)
DYB = Y_PF - SP.Y_R; YH2 = SP.F.YFP + DYB                    # Verschiebung der Filamentbox gegen v12 (-17); Mitte der beiden Tragholme (-460,5)
DR = dict(col="#F0A85A", wk="druck", src="Druckteil"); KT = dict(src="Kaufteil")
Y0S, ZTS = -285.0, 14.0                                     # Reinigungsstation: Mitte y, Oberseite Halter; Duese wischt auf z 22
XST = -50.0                                                 # Station 50 nach links: Schacht und Flansch frei vom Knoten des Bodenkreuzes
CH = (-110.0 + XST, -40.0 + XST, Y0S - 30.0, Y0S + 30.0)                # Schacht (x0, x1, y0, y1)
DRW = (-300.0, -30.0, -436.0, -180.0, ZB - 60.5, ZB - 4.5)  # Schublade aussen
XW = (4.0 + XST, 36.0 + XST); XLIP = -24.5 + XST; STATION_X = (0.5 * (CH[0] + CH[1]), XLIP, XW[0], XW[1])
KAM = dict(K1=((150.0, 330.0, 1012.0), (0.0, -60.0, 150.0), "Arducam B0201 (IMX291, 120 Grad): Uebersicht Bett + Docks"), K3=((140.0, -200.0, 1308.0), (0.0, -300.0, 560.0), "Arducam B0201 (3. Kamera, Wunsch 03.12.): Docks / Werkzeugwechsel von oben, unter dem Dach-Querholm"),
           K2=(tuple(wl(1, 430.0, D.RINGS[0] + 66.0, -70.0)), (-40.0, -285.0, 20.0), "Arducam B0200 + Objektiv LN003 6 mm: Detail Reinigungsstation / erste Schichten"))
PANDA = (290.0, 220.0, 44.0)                                # ANNAHME: Aussenmass V1.1 (44 dick belegt; Breite / Hoehe aus der Verpackung 331 x 261 geschaetzt)
def led(i, u0, u1, z0, w0=-40.0):
    """LED-Leiste im 45-Grad-Eckprofil 16 x 16 (LAP-01, opal) an der Innenflaeche einer Strebe: strahlt schraeg nach unten / innen.  Wand i, u0 ... u1, Unterkante z0."""
    q = W(i); pr = cq.Workplane("XY").polyline([(-w0, z0 + 16.0), (-w0, z0), (-w0 + 16.0, z0 + 16.0)]).close().extrude(u1 - u0).val()          # lokal x = nach innen (-n), y = z, z = entlang der Wand: Rechtssystem
    return pr.moved(loc(np.column_stack([-q["n"], EZ, q["d"]]), q["o"] + q["d"] * u0))
def build(front=None):
    t0 = time.time(); A = G.Asm(); cuts = {}; n = [0]
    def cutp(name, tool): cuts.setdefault(name, []).append(tool)
    def scr(size, L, o, ez, typ="iso7380_1", wash=False): n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", size, L, o, ez, typ, wash)
    def sj(size, L, o, nn, along, thick, typ="iso7380_1"): n[0] += 1; A.slot_joint(f"Schraube_Anbau_{n[0]:04d}", size, L, o, nn, along, thick, typ=typ)
    # ================= Filamentbox (Aufbau wie v12 / spool12), 17 nach vorn: sitzt vor der Frontscheibe auf 2 eigenen Holmen 40 x 40 (805 traegt, 1080 traegt die Deckelscharniere)
    S = SP.build(); nsp = 0
    for p in S.parts:
        nm = p["name"]
        if p["grp"] == "Abgang" or nm.startswith(("Schraube_Umlenkbogen", "Kabeltuelle_Abteil")) or "Kabelverschraubung" in nm: continue
        q = dict(p); q["shape"] = p["shape"].moved(loc(t=(0, DYB, 0))); q["mt"] = p["mt"] + np.array([0, DYB, 0]); q["grp"] = "Filamentbox" if p["grp"] != "Schrauben" else "Schrauben"; q["ug"] = p["grp"]; q["name"] = "FB_" + nm; A.parts.append(q); nsp += 1
        if p["grp"] == "Spulen": q["src"] = "Huellkoerper"; q["bez"] = "Filamentspule 1 kg (Referenz, kein Bauteil)"
    zbx = SP.Z0 + SP.T_B
    for i in range(4):                                   # Ideenliste 1 + 2: Luefter fuers Silikagel (Sunon MF40202V2, drueckt Abteilluft von oben durch die Schublade), Deckelstuetze mit 2 Rasten
        xc = SP.CH_X0[i] + SP.CH_W / 2; yv = SP.Y_V + DYB
        A.add(f"Silikagel_Luefter_{i + 1}", "Filamentbox", box(xc - 20, xc + 20, yv + 4, yv + 44, zbx + SP.DR_H + 2, zbx + SP.DR_H + 22).cut(cyl((xc, yv + 24, zbx + SP.DR_H + 1), (xc, yv + 24, zbx + SP.DR_H + 23), 18.5)), col="#3B3F45", kg=0.027, key="sfan",
              bez="Axialluefter 40 x 40 x 20, 24 V, MagLev (Silikagel-Umluft je Abteil; ab 65 Grad C Abteiltemperatur aus)", norm="Sunon MF40202V2-1000U-A99", **KT)
        A.add(f"Luefterhalter_Silikagel_{i + 1}", "Filamentbox", box(xc - 24, xc + 24, yv + 3.0, yv + 48, zbx + SP.DR_H + 0.2, zbx + SP.DR_H + 2).cut(cyl((xc, yv + 24, zbx + SP.DR_H), (xc, yv + 24, zbx + SP.DR_H + 5), 18.5)), bez="Luefterhalter ueber der Silikagel-Schublade (gedruckt PC-CF), mit Lochboden", **DR)
        xl = SP.CH_X0[i] + 3.0; yh = SP.Y_HINGE + DYB
        A.add(f"Deckelstuetze_{i + 1}", "Filamentbox", fuse(box(xl, xl + 6, yh - 150, yh - 6, SP.Z1 - 16, SP.Z1 - 6), cyl((xl, yh - 10, SP.Z1 - 11), (xl + 6, yh - 10, SP.Z1 - 11), 5.0)), bez="Deckelstuetze (gedruckt PA-CF): klappbarer Aufstellarm am Trennblech, Rasten bei ca. 30 und 85 Grad, U-Klammer am Deckel ohne Bohren", **DR)
    for zc, nm in ((D.Z_HOLM, "Tragholm_Filamentbox_805"), (D.RINGS[1], "Scharnierholm_Filamentbox_1080")):
        L = F.prof(A, nm, "40x40L", (-XS - 20, YH2, zc), (XS + 20, YH2, zc), EZ, grp="Filamentbox"); A.parts[-1].update(plen=L, src="Zuschnitt")
        for sg in (-1, 1):
            xk = sg * XS; ob = zc > 1000.0
            if ob: A.add(f"Konsole_Scharnierholm_{'LR'[sg > 0]}", "Filamentbox", fuse(box(xk - 12, xk + 20, Y_PF - 44.0, Y_PF, zc + 20.2, zc + 46), box(xk - 12, xk + 20, YH2 + 20.2, Y_PF, zc + 20.2, zc + 46)), bez="Konsole (gedruckt) ueber dem Scharnierholm: 1 x M8 x 60 durch die Scheibe in den Pfosten", **DR)
            A.add(f"Beilage_{nm[:9]}_{'LR'[sg > 0]}", "Filamentbox", box(xk - 20, xk + 20, YH2 + 20.2, Y_PF - 0.2, zc - 19, zc + 19), col="#C9CDD2", wk="alu", src="Kaufteil (Zuschnitt)", key="beil", bez="Beilage Alu 40 x 38 x 1,5 zwischen Holm und Frontscheibe")
            for zs, yk in (((zc + 33.0, Y_PF - 44.0), (zc, YH2 - 20.0)) if ob else ((zc - 10.0, YH2 - 20.0), (zc + 10.0, YH2 - 20.0))):                # Holm 805: 2 x M8 durch den Holm (Tuer darunter, Box darueber); Holm 1080: Konsole oben + 1 x durch den Holm
                n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", "M8", 60, (xk, yk, zs), -EY, "iso4762", True); A.tnut(f"Schraube_Anbau_{n[0]:04d}_Nutenstein", "M8", (xk, Y_FF, zs), -EY, EZ); cutp("Wand_PC_Front_oben", cyl((xk, Y_FF + 1, zs), (xk, Y_PF - 1, zs), 4.5))
    # ---- Schlauchweg: Schott-Steckverschraubung in der Frontscheibe, Schlauch im Bogen nach innen / oben, Halter an der Innennut des Rings 1080 (dort beginnt der grosse Bogen zum Werkzeug)
    for k in range(8):
        xs = SP.SP_X[k]; X0 = D.S.parked_tube(7 - k)[1]; e = D.RZ @ np.asarray(X0[-1], float) + np.array([0.0, D.DX, 0.0]); xh, yh, zh = float(e[0]), float(e[1]), float(e[2]); zo = SP.Z_OUT
        A.add(f"Schottverschraubung_T{k + 1}", "Filamentbox", cyl((xs, Y_PF, zo), (xs, Y_FF + 9, zo), 5.0).fuse(cq.Workplane("XZ").polygon(6, 16.2).extrude(5.0).val().translate((xs, Y_FF - T_BAND + 5.0, zo))).cut(cyl((xs, Y_PF - 10, zo), (xs, Y_FF + 8, zo), 2.1)), col="#B8860B", kg=0.012, key="schott",
              bez="Schott-Steckverschraubung fuer PTFE-Schlauch 4, M10 x 1 mit Kontermutter (Durchfuehrung der Frontscheibe)", norm="Katalogteil PC4 Schott", **KT)
        cutp("Wand_PC_Front_oben", cyl((xs, Y_FF + 1, zo), (xs, Y_PF - 1, zo), 5.1)); cutp("FB_Wanne", cyl((xs, Y_PF + 1, zo), (xs, Y_PF - 6, zo), 2.3))
        A.add(f"Schlauchbogen_innen_T{k + 1}", "Filamentbox", G.rohr([(xs, Y_FF + 9, zo), (xs, Y_FF + 20, zo), (0.5 * (xs + xh), yh - 22, zo + 6), (xh, yh - 5, zo + 20), (xh, yh, zh - 8)], 2.0), col="#F5F5F5", wk="ptfe", bez="PTFE-Schlauch 4 x 2, Stueck Durchfuehrung -> Halter", **KT)
        if abs(xh) < 310.0:
            hb = fuse(box(xh - 9, xh + 9, Y_FF + 40.0, Y_FF + 46.0, D.RINGS[1] - 16, D.RINGS[1] + 14), box(xh - 9, xh + 9, Y_FF + 40.0, yh + 9.0, zh - 12, D.RINGS[1] - 16)).cut(cyl((xh, yh, zh - 13), (xh, yh, zh + 30), 2.1))
            A.add(f"Schlauchhalter_T{k + 1}", "Filamentbox", hb, bez="Schlauchhalter innen (gedruckt) an der Innennut des Rings 1080, Steckhuelse fuer PTFE 4", **DR); sj("M5", 12, (xh, Y_FF + 40.0, D.RINGS[1]), EY, EX, 6.0)
        else:                                              # aeussere Schlaeuche: der Halter haengt unter dem Knoten am Frontpfosten (Einschmelzgewinde im Knoten)
            hb = box(xh - 9, xh + 9, Y_FF + 38.0, yh + 9.0, zh - 14, D.RINGS[1] - 25.4).cut(cyl((xh, yh, zh - 15), (xh, yh, zh + 30), 2.1))
            A.add(f"Schlauchhalter_T{k + 1}", "Filamentbox", hb, bez="Schlauchhalter innen (gedruckt) unter dem Knoten am Frontpfosten, 1 x M4 in den Knoten, Steckhuelse fuer PTFE 4", **DR); scr("M4", 16, (xh + (-5.0 if xh > 0 else 5.0), Y_FF + 44.0, zh - 14.0), -EZ)
    xg = 337.0                                            # Leitungen der Filamentbox: aus dem rechten Endfach oben heraus, unter einer Haube ueber dem Scharnierholm durch 2 Kabelverschraubungen in der Frontscheibe (neben dem Pfosten)
    for i, zg in enumerate((1124.0, 1150.0)):
        A.add(f"Kabelverschraubung_Filamentbox_{i + 1}", "Filamentbox", cyl((xg, Y_PF - 14, zg), (xg, Y_PF, zg), 9.5).fuse(cyl((xg, Y_PF, zg), (xg, Y_FF + 5.0, zg), 8.0)).cut(cyl((xg, Y_PF - 15, zg), (xg, Y_FF + 1, zg), 5.5)), col="#3A3A3A", kg=0.015, key="kvfb",
              bez="Kabelverschraubung M16 x 1,5 (Leitungen der Filamentbox durch die Frontscheibe)", norm="Katalogteil PA, IP68", **KT); cutp("Wand_PC_Front_oben", cyl((xg, Y_FF + 1, zg), (xg, Y_PF - 1, zg), 8.1))
    A.add("Kabelhaube_Filamentbox", "Filamentbox", box(318, 356, Y_PF - 34.0, Y_PF, 1100.2, 1168).cut(box(320.5, 353.5, Y_PF - 31.5, Y_PF + 1, 1099, 1165.5)), bez="Kabelhaube (gedruckt) ueber dem Scharnierholm: deckt den Leitungsbogen vom Endfach zu den Kabelverschraubungen", **DR)
    # ================= Display 13,3 Zoll vorn oben mittig auf der Frontscheibe (hinter den aufgeklappten Deckeln 46 Platz), Not-Halt an der Front des rechten Endfachs
    dw, dh, dt, dz = 331.0, 202.0, 15.0, 1222.0
    A.add("Display_13_3", "Bedienung", box(-dw / 2, dw / 2, Y_PF - 4.0 - dt, Y_PF - 4.0, dz - dh / 2, dz + dh / 2), col="#1E1E1E", kg=0.95, bez="Touch-Display 13,3 Zoll IPS 1920 x 1080, HDMI + USB-Touch, 12 V, VESA 100 x 100 (M4)", norm="Waveshare 13.3inch HDMI LCD (H), Aussenmass 331 x 202 x 15 (am Datenblatt pruefen)", **KT)
    A.add("Displayhalter", "Bedienung", box(-62, 62, Y_PF - 4.0, Y_PF, dz - 62, dz + 62).cut(box(-30, 30, Y_PF - 5, Y_PF + 1, dz - 12, dz + 12)), bez="Displayhalter (gedruckt, 4 dick): VESA 100, auf der Frontscheibe, Kabelfenster", **DR)
    for du in (-50.0, 50.0):
        for dv in (-50.0, 50.0): scr("M4", 16, (du, Y_PF + T_PC + 0.0, dz + dv), EY); cutp("Wand_PC_Front_oben", cyl((du, Y_FF + 1, dz + dv), (du, Y_PF - 1, dz + dv), 2.25))
    cutp("Wand_PC_Front_oben", cyl((0, Y_FF + 1, dz), (0, Y_PF - 1, dz), 10.0))
    A.add("Kabeltuelle_Display", "Bedienung", cyl((0, Y_PF - 2, dz), (0, Y_FF + 3, dz), 12.0).cut(cyl((0, Y_PF - 3, dz), (0, Y_FF + 4, dz), 7.0)).cut(box(-13, 13, Y_PF, Y_FF - 1.0, dz - 13, dz + 13).cut(cyl((0, Y_PF - 3, dz), (0, Y_FF + 4, dz), 10.0))), col="#2A2A2A", wk="silikon", bez="Kabeltuelle D 20 (HDMI, USB, 12 V des Displays)", **KT)
    xe, ye, ze = 368.0, SP.Y_V + DYB - 2.0, 990.0; cutp("FB_Enddeckel_R", cyl((xe, ye - 5, ze), (xe, ye + 40, ze), 11.3))
    A.add("Not_Halt", "Bedienung", fuse(cyl((xe, ye, ze), (xe, ye - 4, ze), 15.0), cyl((xe, ye - 4, ze), (xe, ye - 24, ze), 19.0), cyl((xe, ye, ze), (xe, ye + 38, ze), 11.0)), col="#C0392B", kg=0.09, bez="Not-Halt-Taster D 22, Pilz 38, 2 Oeffner, zwangsoeffnend (Front des rechten Endfachs der Filamentbox)", norm="Katalogteil nach EN ISO 13850", **KT)
    # ================= Reinigungsstation (Reinigungsturm am Boden, vorn unter der Dockreihe): 2 Silikonwischer, Abstreiflippe, Schacht durch Boden und Sockel, Schublade unter dem Grundrahmen
    zb0 = D.ZB_TOP; pad = ZU.PAD
    hal = box(-122 + XST, 16, Y0S - 34, Y0S + 34, zb0, ZTS).cut(box(CH[0], CH[1], CH[2], CH[3], zb0 - 1, ZTS + 1))
    for xc in XW: hal = hal.fuse(box(xc - 13.5, xc + 13.5, Y0S - 10, Y0S + 10, ZTS, ZTS + 4).cut(box(xc - pad[0] / 2 - 0.2, xc + pad[0] / 2 + 0.2, Y0S - pad[1] / 2 - 0.2, Y0S + pad[1] / 2 + 0.2, ZTS, ZTS + 5)))
    hal = hal.fuse(box(XLIP - 5.5, XLIP + 6.5, Y0S - 30, Y0S + 30, ZTS, ZTS + 6).cut(box(XLIP - 1.1, XLIP + 1.1, Y0S - 31, Y0S + 31, ZTS, ZTS + 7))).cut(box(-121 + XST, 15, Y0S - 33, Y0S + 33, zb0 + 3, ZTS - 4).cut(box(CH[0] - 3, CH[1] + 3, CH[2] - 3, CH[3] + 3, zb0, ZTS)).cut(box(XLIP + 2.5, 16, Y0S - 34, Y0S + 34, zb0, ZTS)))
    A.add("Station_Halter", "Reinigung", hal.clean(), bez="Halter der Reinigungsstation (gedruckt PC-CF / PA-CF): Sitze fuer 2 Wischer, Klemmnut der Lippe, Schachtoeffnung; 2 x M5 durch den Boden in den Laengsholm", **DR)
    for ys in (Y0S - 22.0, Y0S + 22.0): sj("M5", 50, (0.0, ys, D.Z_PROF0), EZ, EY, ZTS - D.Z_PROF0); cutp("Boden_PC_getoent", cyl((0, ys, D.Z_PROF0 - 1), (0, ys, zb0 + 1), 2.9))
    for i, xc in enumerate(XW): A.add(f"Duesenwischer_{i + 1}", "Reinigung", box(xc - pad[0] / 2, xc + pad[0] / 2, Y0S - pad[1] / 2, Y0S + pad[1] / 2, ZTS, ZTS + pad[2]), col="#7D8794", kg=0.004, key="pad", bez="Duesenwischer Silikon (Bambu Lab A1 Heatbed Nozzle Wiper), Mass 22 x 15 x 10 ANGENOMMEN", norm="Bambu Lab A1 Nozzle Wiper", **KT)
    A.add("Abstreiflippe", "Reinigung", box(XLIP - 1.0, XLIP + 1.0, Y0S - 26, Y0S + 26, ZTS, ZTS + 10.5), col="#C0392B", wk="silikon", bez="Abstreiflippe Silikon VMQ 60 Shore, 2 x 52 x 16,5 (1,5 Ueberdeckung zur Duese, schert das Pellet in den Schacht)", src="Zuschnitt")
    sch = box(CH[0] - 3, CH[1] + 3, CH[2] - 3, CH[3] + 3, ZB - 3.0, D.Z_PROF0).fuse(box(CH[0] - 11, CH[1] + 11, CH[2] - 11, CH[3] + 11, D.Z_PROF0 - 3.0, D.Z_PROF0)).cut(box(CH[0], CH[1], CH[2], CH[3], ZB - 4, D.Z_PROF0 + 1))
    A.add("Station_Schacht", "Reinigung", sch.clean(), bez="Fallschacht (gedruckt, innen PTFE-Folie): vom Boden durch den Sockel bis ueber die Schublade, Flansch unter der Bodenplatte", **DR)
    cutp("Boden_PC_getoent", box(CH[0], CH[1], CH[2], CH[3], D.Z_PROF0 - 1, zb0 + 1))
    for i, (dx, dy) in enumerate(((-9, -9), (9, -9), (-9, 9), (9, 9))):
        xq, yq = (CH[0] if dx < 0 else CH[1]) + dx * 0.75, (CH[2] if dy < 0 else CH[3]) + dy * 0.75
        scr("M4", 16, (xq, yq, zb0), EZ, "iso10642"); n[0] += 1; A.nut(f"Mutter_Anbau_{n[0]:04d}", "M4", (xq, yq, D.Z_PROF0 - 3.0), -EZ); cutp("Boden_PC_getoent", cyl((xq, yq, D.Z_PROF0 - 1), (xq, yq, zb0 + 1), 2.25))
    for i, ys in enumerate((CH[2] - 3.0, CH[3] + 3.0)):
        sg = -1 if i == 0 else 1; A.add(f"Lichtschranke_{'Sender' if i == 0 else 'Empfaenger'}", "Sensoren", cyl((-75 + XST, ys, ZB + 22), (-75 + XST, ys + sg * 8.0, ZB + 22), 2.5).fuse(box(-79 + XST, -71 + XST, ys + sg * 3.0, ys + sg * 11.0, ZB + 16, ZB + 28)), col="#2E4053", kg=0.003,
                                bez="IR-Lichtschranke 3 mm (Adafruit Break-Beam): Fuellstand der Schublade, fest am Schacht", norm="Adafruit 2167", **KT)
    x0, x1, y0, y1, z0, z1 = DRW; w = 3.0
    A.add("Station_Schublade", "Reinigung", box(x0, x1, y0, y1, z0, z1).cut(box(x0 + w, x1 - w, y0 + w, y1 - w, z0 + w, z1 + 1)).fuse(box(x0 - 6, x1 + 6, y0 - 4, y0, z0 - 2, z1 + 2)).fuse(box(-190, -140, y0 - 16, y0 - 4, z0 + 20, z0 + 32).cut(box(-180, -150, y0 - 12, y0 - 3, z0 + 19, z0 + 33))).clean(), col="#5DADE2", wk="asa", src="Druckteil",
          bez=f"Auffangschublade (gedruckt PETG / ASA), innen {x1 - x0 - 2 * w:.0f} x {y1 - y0 - 2 * w:.0f} x {z1 - z0 - w:.0f} = {(x1 - x0 - 2 * w) * (y1 - y0 - 2 * w) * (z1 - z0 - w) / 1e6:.1f} l, von vorn unter dem Rahmen herausziehbar")
    for sg, xr in ((-1, x0 - 1.0), (1, x1 + 1.0)):
        rl = fuse(box(min(xr, xr + sg * 18), max(xr, xr + sg * 18), y0 + 6, y1 + 8, ZB - 5.0, ZB), box(min(xr, xr + sg * 4), max(xr, xr + sg * 4), y0 + 6, y1 + 8, z0 - 6.0, ZB), box(min(xr - sg * 12, xr + sg * 4), max(xr - sg * 12, xr + sg * 4), y0 + 6, y1 + 8, z0 - 6.0, z0 - 1.5))
        A.add(f"Schubladenschiene_{'LR'[sg > 0]}", "Reinigung", rl.clean(), bez="Schubladenschiene (gedruckt), unter Grundrahmen vorn und Querholm geschraubt (2 x M5 in Nutensteine)", **DR)
        for ys in (YFP, D.Y_CROSS): n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", "M5", 12, (xr + sg * 10.0, ys, ZB - 5.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Anbau_{n[0]:04d}_Nutenstein", "M5", (xr + sg * 10.0, ys, ZB), -EZ, EX)
    A.add("Schalter_Schublade", "Sensoren", box(x1 - 24, x1 - 4, y1 + 1, y1 + 7.5, ZB - 22, ZB - 10), col="#1E1E1E", kg=0.003, bez="Mikroschalter: Schublade eingesetzt (verhindert Reinigen ins Leere)", norm="Omron D2F o. gl.", **KT)
    # ================= 3 USB-Kameras im gedruckten Gehaeuse (Nick / Gier am Kugelfuss), an den Innennuten der Ringe
    for nm, (pos, ziel, txt) in KAM.items():
        for q in ZU.kamera(np.array(pos), np.array(ziel) - np.array(pos), up=(0, 0, -1.0) if nm == "K2" else (0, 0, 1.0), name=nm):
            pl = "Platine" in q["name"]
            A.add("Kamera_" + q["name"], "Kameras", q["shape"], col=q["col"], bez=(txt + " - Platine 38 x 38, M12, USB 2.0 UVC, -20 ... +70 Grad C") if pl else "Kameragehaeuse 48 x 48 x 24 (gedruckt ASA schwarz) mit Blende und Kugelfuss, 4 Einschmelzgewinde M2", norm="Arducam " + ("B0200 + LN003" if nm == "K2" else "B0201") if pl else "",
                  **(dict(kg=0.025, src="Kaufteil") if pl else dict(wk="asa", src="Druckteil")))
    # ================= Beleuchtung 24 V: COB 4000 K CRI 90 im 45-Grad-Eckprofil (LAP-01), 4 Kanaele an A2 (Hardware-PWM)
    LD = dict(col="#E8E8E4", wk="led", src="Kaufteil (Zuschnitt)")
    q1, q3 = W(1), W(3)
    for nm, i, u0, u1, z0, w0, kan in (("Licht_Kammer_R", 1, 200.0, 500.0, D.RINGS[1] - 20, -40.0, "light_chamber"), ("Licht_Kammer_L", 3, 72.0, 372.0, D.RINGS[1] - 20, -40.0, "light_chamber"), ("Licht_Kamera_K1", 2, 60.0, 176.0, D.RINGS[1] - 20, -40.0, "light_cam_k1"),
                                       ("Licht_Kamera_K2", 1, 180.0, 390.0, D.RINGS[0] + 20, -24.0, "light_cam_k2")):
        A.add(nm, "Licht", led(i, u0, u1, z0, w0), bez=f"LED-Leiste {u1 - u0:.0f}: COB 24 V 4000 K CRI 90 (10 W/m) im Eckprofil 45 Grad mit opaler Abdeckung, Kanal {kan}", norm="COB 320 LED/m IP65 + Profil LAP-01", **LD)
        for uu in (u0 + 25.0, u1 - 25.0): n[0] += 1; A.tnut(f"Clip_Licht_{n[0]:04d}", "M4", wl(i, uu, z0 + 20.0, w0) if w0 < -30 else wl(i, uu, z0, -20.0), -W(i)["n"] if w0 < -30 else EZ, W(i)["d"]); A.parts[-1].update(bez="Halteclip des LED-Profils mit Nutenstein M4", grp="Licht")
    A.add("Licht_Station", "Licht", cq.Workplane("YZ").polyline([(D.Y_DH + 20.0, D.RINGS[0] - 20.0), (D.Y_DH + 20.0, D.RINGS[0] - 36.0), (D.Y_DH + 4.0, D.RINGS[0] - 20.0)]).close().extrude(250.0).val().translate((-200.0, 0, 0)),
          bez="LED-Leiste 250 unter dem Dockholm: strahlt auf die Reinigungsstation, Kanal light_station", norm="COB 320 LED/m IP65 + Profil LAP-01", **LD)
    # ================= Kammerheizung: 2 x BIQU Panda Breath (300 W PTC, HEPA + Aktivkohle, Umluft) flach UNTER dem Dach, links und rechts der Mitte, blasen nach unten.
    # (An den Waenden am Boden geht es nicht: dort streifen Kopfplatte und Arme bei tiefen Lagen am Rand - Pruefung.)  Ueber z 1310 faehrt nichts ausser an den Tuermen.
    pw, ph, pt = PANDA; zp1 = ZF - 10.0; zp0 = zp1 - pt; xin = lambda y: XS - 20.0 - (y - YK) * (XS - XB) / (YBP - YK) - 1.0
    for sd, sg in (("R", 1), ("L", -1)):
        x0, x1 = (55.0, 55.0 + ph) if sg > 0 else (-55.0 - ph, -55.0); y0, y1 = -105.0, -105.0 + pw; xm = 0.5 * (x0 + x1)
        b = box(x0, x1, y0, y1, zp0, zp1); gr = [box(xm - 37.5, xm + 37.5, yc - 37.5, yc + 37.5, zp0 - 1.5, zp0) for yc in (y0 + 65.0, y0 + 150.0)] + [box(xm - 60, xm + 60, y1 - 70, y1 - 15, zp0 - 1.5, zp0)]
        A.add(f"Panda_Breath_{sd}", "Kammerheizung", fuse(b, *gr), col="#2C3E50", kg=1.6, bez="BIQU Panda Breath V1.1: PTC 300 W (330 W Aufnahme, 230 V), 2 Luefter 75 x 75 x 30, HEPA + Aktivkohle, WLAN / MQTT; Aussenmass 290 x 220 x 44 ANGENOMMEN", norm="BIQU Panda Breath V1.1", **KT)
        for j, yt in enumerate((y0 + 25.0, y1 - 25.0)):
            xa, xb2 = sg * 8.0, sg * (xin(yt) - 2.8); tr = box(min(xa, xb2), max(xa, xb2), yt - 12.5, yt + 12.5, ZF - 8.0, ZF).fuse(box(min(xb2 - sg * 3.0, xb2), max(xb2 - sg * 3.0, xb2), yt - 12.5, yt + 12.5, ZF - 30.0, ZF))
            A.add(f"Panda_Traverse_{sd}{j + 1}", "Kammerheizung", tr, col="#9AA3AD", wk="alu", src="Kaufteil (Zuschnitt)", bez="Traverse Alu-Flach 25 x 8 unter dem Dach (Laengsholm -> Kopfrahmen), Ende 30 abgewinkelt; traegt den Kammerheizer", dim=f"L = {abs(xb2 - xa):.0f}")
            n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", "M5", 16, (sg * 20.0, yt, ZF - 8.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Anbau_{n[0]:04d}_Nutenstein", "M5", (sg * 20.0, yt, ZF), -EZ, EY)
            iw = 1 if sg > 0 else 3; uu = float((np.array([xb2, yt, 0.0]) - W(iw)["o"]) @ W(iw)["d"]); sj("M5", 10, wl(iw, uu, ZT - 60.0, -40.0), -W(iw)["n"], W(iw)["d"], 3.0)
            for xq in (x0 + 20.0, x1 - 20.0): scr("M4", 12, (xq, yt, zp1 - 2.0 + 0.0 - 8.0 + 8.0 - 2.0 + 2.0), -EZ) if False else A.add(f"Panda_Distanz_{sd}{j + 1}_{int(xq)}", "Kammerheizung", cyl((xq, yt, zp1), (xq, yt, ZF - 8.0), 5.0), col="#C9CDD2", wk="alu", key="pdist", src="Kaufteil", bez="Distanzhuelse D 10 x 2 zwischen Kammerheizer und Traverse (M4 von oben in das Geraet)")
        A.add(f"Fuehler_Panda_{sd}", "Sensoren", cyl((xm, y0 + 150.0, zp0 - 30.0), (xm, y0 + 150.0, zp0 - 5.0), 1.5), col="#C9CDD2", kg=0.002, key="ntc", bez="Temperaturfuehler NTC 100k unter dem Ausblas des Kammerheizers (Uebertemperatur)", norm="NTC 100k B3950, D 3 x 25", **KT)
    # ================= Abluft / Kammerkuehlung: Gehaeuse aussen an der Rueckwand oben links, Stutzen D 80 durch die Scheibe mit Klappe (Servo), HEPA H13 + Aktivkohle, Luefter 120
    u0, u1, z0, z1, w0, w1 = 330.0, 490.0, 1104.0, 1396.0, 6.0, 146.0; ud, zd = 410.0, 1210.0
    gh = wbox(2, u0, u1, z0, z1, w0, w1).cut(wbox(2, u0 + 2.5, u1 - 2.5, z0 + 2.5, z1 - 2.5, w0 + 2.5, w1 + 1)).cut(cyl(wl(2, ud, zd, w0 - 1), wl(2, ud, zd, w0 + 4), 40.5))
    A.add("Abluft_Gehaeuse", "Abluft", gh, col="#7C8794", wk="asa", src="Druckteil", bez="Filtergehaeuse 160 x 292 x 140 (gedruckt ASA, 2 Haelften) an den Nuten des Kopfrahmens hinten, Einschub fuer 2 Filterkassetten")
    A.add("Abluft_Deckel", "Abluft", wbox(2, u0 - 2, u1 + 2, z0 - 2, z1 + 2, w1, w1 + 3.0).cut(cyl(wl(2, ud, 1300.0, w1 - 1), wl(2, ud, 1300.0, w1 + 4), 58.0)), col="#59626E", wk="asa", src="Druckteil", bez="Filterdeckel mit Luefteroeffnung D 116, 6 x M4 in Einschmelzgewinde")
    A.add("Abluftstutzen", "Abluft", fuse(cyl(wl(2, ud, zd, -44.0), wl(2, ud, zd, w0 + 6.0), 40.0), cyl(wl(2, ud, zd, -44.0), wl(2, ud, zd, -41.0), 52.0)).cut(cyl(wl(2, ud, zd, -45.0), wl(2, ud, zd, w0 + 7.0), 38.0)), bez="Abluftstutzen D 80 mit Flansch innen (gedruckt PC-CF), Dichtung zur Scheibe", **DR)
    cutp("Wand_PC_Rueckwand", cyl(wl(2, ud, zd, -1.0), wl(2, ud, zd, 8.0), 40.3))
    A.add("Abluftklappe", "Abluft", cyl(wl(2, ud, zd, -30.0), wl(2, ud, zd, -28.0), 37.5), col="#9AA3AD", wk="alu", bez="Abluftklappe D 75 (Alu 2) auf Welle, dicht bei geheizter Kammer", src="Fertigungsteil"); A.add("Klappenservo", "Abluft", wbox(2, ud - 66, ud - 43.5, zd - 20, zd + 20, -38.0, -6.0), col="#1E1E1E", kg=0.06, bez="Servo MG90S-Bauart (Metallgetriebe) fuer die Abluftklappe", norm="Katalogteil 23 x 12 x 29", **KT)
    A.add("Filter_HEPA", "Abluft", wbox(2, u0 + 6, u1 - 6, z0 + 6, z1 - 6, w0 + 22, w0 + 62), col="#E9E4D4", wk="filter", bez="Filterkassette HEPA H13 148 x 280 x 40 (einsetzbar)", norm="Kaufteil nach Mass", src="Kaufteil")
    A.add("Filter_Aktivkohle", "Abluft", wbox(2, u0 + 6, u1 - 6, z0 + 6, z1 - 6, w0 + 64, w0 + 104), col="#3A3A3A", wk="filter", bez="Filterkassette Aktivkohle 148 x 280 x 40 (einsetzbar)", norm="Kaufteil nach Mass", src="Kaufteil")
    A.add("Abluft_Luefter", "Abluft", wbox(2, ud - 60, ud + 60, 1240.0, 1360.0, w1 - 26.5, w1 - 0.5), col="#3B3F45", kg=0.24, bez="Axialluefter 120 x 120 x 25, 24 V (Abluft, geregelt)", norm="Katalogteil, z. B. ebm-papst 4414 F", **KT)
    A.add("Fuehler_Abluft", "Sensoren", cyl(wl(2, ud, zd - 30, 8.0), wl(2, ud, zd - 30, 26.0), 1.5), col="#C9CDD2", kg=0.002, key="ntc2", bez="Temperaturfuehler NTC 100k im Abluftstutzen", norm="NTC 100k B3950, D 3 x 25", **KT)
    for uu in (u0 + 30.0, u1 - 30.0):
        for zz in (ZT - 60.0, ZT - 20.0): sj("M6", 20, wl(2, uu, zz), W(2)["n"], W(2)["d"], w0 + 2.5, typ="iso7380_1"); cutp("Wand_PC_Rueckwand", cyl(wl(2, uu, zz, -1.0), wl(2, uu, zz, 8.0), 5.0)); A.add(f"Abluft_Distanz_{n[0]}", "Abluft", cyl(wl(2, uu, zz, 0.0), wl(2, uu, zz, w0), 4.8).cut(cyl(wl(2, uu, zz, -1), wl(2, uu, zz, w0 + 1), 3.2)), col="#C9CDD2", wk="alu", key="dist6", bez="Distanzhuelse D 9,6 x 6 (durch die Scheibe)", src="Kaufteil")
    # ================= CPAP-Geblaese fuer die Bauteilkuehlung: im Dach neben dem Laengsholm, Schlauch zum Kopf
    xb_, yb_ = -86.0, 110.0
    A.add("CPAP_Geblaese", "CPAP", fuse(cyl((xb_, yb_, ZF + 1), (xb_, yb_, ZF + 39), 36.0), box(xb_ - 4, xb_ + 35, yb_ - 36, yb_ - 12, ZF + 8, ZF + 32)), col="#3B3F45", kg=0.14, bez="Radialgeblaese 24 V buerstenlos mit Regler (CPAP, Bauart 7040) fuer die Bauteilkuehlung", norm="Katalogteil WS7040-24", **KT)
    A.add("CPAP_Halter", "CPAP", box(-48, -40, yb_ - 40, yb_ + 30, ZF + 2, ZF + 38).fuse(box(-90, -48, yb_ - 40, yb_ - 36.5, ZF + 2, ZF + 38)), bez="Halter des Geblaeses (gedruckt) an der Seitennut des Dach-Laengsholms, 2 x M5", **DR)
    for dy in (-22.0, 22.0): sj("M5", 14, (-40.0, yb_ + dy, ZF + 20), -EX, EY, 8.0)
    A.add("CPAP_Schlauch_fest", "CPAP", G.rohr([(xb_ + 35, yb_ - 24, ZF + 20), (xb_ + 37, yb_ - 60, ZF + 4), (-30, 40, ZF - 12), (-19, 30, ZF - 12)], 8.0), col="#D9D4C5", wk="silikon", bez="Silikonschlauch 13 x 16 vom Geblaese zum Schlauchanker in der Dachmitte", src="Kaufteil (Meterware)")
    A.add("Schlauchanker_Dach", "CPAP", box(-18, 18, 12, 48, ZF - 22, ZF), bez="Schlauch- und Leitungsanker (gedruckt) unter dem Dach-Laengsholm: fuehrt CPAP-Schlauch und Kopfleitung", **DR)
    for dy in (-10.0, 10.0): n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", "M5", 30, (20.0 if dy > 0 else -20.0, 30.0, ZF - 22.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Anbau_{n[0]:04d}_Nutenstein", "M5", (20.0 if dy > 0 else -20.0, 30.0, ZF), -EZ, EY)
    for p in A.parts:
        if p["grp"] == "Schrauben" or p["name"].startswith(("Schraube_", "Mutter_")): p["grp"] = "Schrauben"
    print("Anbauten", len(A.parts), "Teile (Filamentbox", nsp, ")", round(time.time() - t0, 1), "s", flush=True)
    return A.parts, cuts
if __name__ == "__main__":
    P, C = build(); import collections; print(collections.Counter(p["grp"] for p in P)); bad = []
    for p in P:
        try: G.wk(p)
        except KeyError as e: bad.append(str(e))
    print(len(bad), "ohne Werkstoff"); [print("  ", b[:150]) for b in sorted(set(b.split("|")[1] if "|" in b else b for b in bad))[:60]]
