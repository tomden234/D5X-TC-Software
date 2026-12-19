"""D5X-TC v15 - Anbauten (Auftrag 04.12.): Deckel der Filamentbox mit Friktionsscharnieren und Griff; Reinigungsstation am alten Platz mit kuerzerem Schacht (Querholm 80 x 80);
3 Kameras mit verschraubten Haltern, K3 neu tief und waagrecht hinter dem Bett; Licht: Dock ueber die volle Breite, 2 Leisten am Ring 570, 2 Leisten unter der Decke;
EIN Kammerheizer an der Rueckwand (Panda Breath passt dort nicht: 220 breit, frei sind 200); mobiler Not-Halt (elek15).  Grundlage:
D5X-TC v14 - Anbauten als Detailteile: Filamentbox (spool12, vor der Frontscheibe an 2 Tragholmen), Schlauchdurchfuehrungen, Reinigungsstation mit Schacht und Schublade, 3 USB-Kameras,
24-V-Beleuchtung (4 Kanaele), 2 x BIQU Panda Breath, Abluftfilter mit Klappe, CPAP-Geblaese, Display 13,3 Zoll, Not-Halt.   python3 -m v12.anbau15"""
import math, time
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta15 as D, g15 as G, spool12 as SP, zub13j as ZU, huelle15 as HU
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
from .g15 import EZ, ZB, ZT, ZF, XS, YFP, YK, XB, YBP, T_PC, T_BAND, T_IN, T_AL, W, wl, wbox
EX, EY = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]); Y_FF = HU.Y_FF; Y_PF = Y_FF - T_BAND - T_PC          # Frontscheibe aussen (-438,5)
DYB = Y_PF - SP.Y_R; YH2 = SP.F.YFP + DYB                    # Verschiebung der Filamentbox gegen v12 (-17); Mitte der beiden Tragholme (-460,5)
DR = dict(col="#F0A85A", wk="druck", src="Druckteil"); KT = dict(src="Kaufteil")
Y0S, ZTS = -285.0, 14.0                                     # Reinigungsstation: Mitte y, Oberseite Halter; Duese wischt auf z 22
XST = -50.0                                                 # Station 50 nach links: Schacht und Flansch frei vom Knoten des Bodenkreuzes
CH = (-110.0 + XST, -40.0 + XST, Y0S - 30.0, min(Y0S + 30.0, D.Y_CROSS - 40.0 - 12.0))                # Schacht (x0, x1, y0, y1): hinten 12 vor dem Querholm 80 x 80 (Flansch 11)
DRW = (-256.0, -30.0, -436.0, -180.0, ZB - 60.5, ZB - 4.5)  # Schublade aussen (v15: links schmaler - frei von Rollenplatte und Heberolle vorn links)
XW = (4.0 + XST, 36.0 + XST); XLIP = -24.5 + XST; STATION_X = (0.5 * (CH[0] + CH[1]), XLIP, XW[0], XW[1])
Y_IN = D.YBP - 20.0                                          # Innenflaeche der Rueckwand-Profile
KAM = dict(K1=((150.0, Y_IN - 50.0, 1012.0), (0.0, -60.0, 150.0), "Arducam B0201 (IMX291, 120 Grad): Uebersicht Bett + Docks"),
           K2=(tuple(wl(1, 455.0, D.RINGS[0] + 66.0, -84.0)), (-40.0, -285.0, 20.0), "Arducam B0200 + Objektiv LN003 6 mm: Docks / Reinigungsstation"),
           K3=((0.0, 304.0, 12.0), (0.0, -200.0, 12.0), "Arducam B0201 (3. Kamera): tief hinter dem Bett, optische Achse waagrecht 12 mm ueber der Druckflaeche, ohne Neigung - erste Schicht"))
XH0 = 112.5                                                  # linke Kante des Kammerheizers (Welt x)
ZH0 = 5.0                                                    # Unterkante des Kammerheizers: 31 ueber dem Boden (Ansaugung von unten)
_c = {}
HEIZ = (85.0, 111.0, 129.0)                                  # Kammerheizer STEGO CSL 028, 400 W (Breite laengs der Wand, Tiefe ab Tragschiene, Hoehe) - Katalogmass H 129 x B 85 x T 111, Einbau senkrecht
LS_U = (300.0, 490.0)                                       # Lichtleisten am Ring 570: Bereich an der schraegen Wand (u ab dem Knick)
LT_Y = (YFP + 60.0, -20.0)                                  # Deckenleisten: von vorn bis vor den Schlauchanker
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
        if nm.startswith("Scharnier_"):                      # v15: Friktionsscharnier GN 437-40 (40 x 40, Reibmoment bis 2 Nm einstellbar) statt des losen Scharniers
            xh = 0.5 * (p["shape"].BoundingBox().xmin + p["shape"].BoundingBox().xmax); yf = SP.F.YFP - 20.0 - 0.3; yh = SP.Y_HINGE; z1 = SP.Z1
            hg = fuse(box(xh - 20, xh + 20, yf - 5.0, yf, z1 + 4, z1 + 40), cyl((xh - 20, yh - 2.6, z1 + 6.75), (xh + 20, yh - 2.6, z1 + 6.75), 6.75), box(xh - 20, xh + 20, yh - 42, yh - 2.6, z1, z1 + 5.0)).cut(cyl((xh, yf - 6.0, z1 + 20), (xh, yf + 1.0, z1 + 20), 2.75))
            p = dict(p, shape=hg, mbase=hg, mR=np.eye(3), mt=np.zeros(3), mkey=("fsch", round(xh)), kg=0.075, src="Kaufteil", norm="Ganter GN 437-ZD-40-40-A-SW (Zink-Druckguss schwarz, 2 x 2 Senkbohrungen M5, Lochbild 25 x 25, -20 ... +80 Grad C)",
                     bez="Friktionsscharnier 40 x 40 mit einstellbarem Reibmoment (bis 2 Nm): haelt den Deckel in jeder Stellung offen; ein Fluegel an der Front des Scharnierholms 1080, einer auf dem Deckel")
        q = dict(p); q["shape"] = p["shape"].moved(loc(t=(0, DYB, 0))); q["mt"] = p["mt"] + np.array([0, DYB, 0]); q["grp"] = "Filamentbox" if p["grp"] != "Schrauben" else "Schrauben"; q["ug"] = p["grp"]; q["name"] = "FB_" + nm; A.parts.append(q); nsp += 1
        if p["grp"] == "Spulen": q["src"] = "Huellkoerper"; q["bez"] = "Filamentspule 1 kg (Referenz, kein Bauteil)"
    zbx = SP.Z0 + SP.T_B
    for i in range(4):                                   # Ideenliste 1 + 2: Luefter fuers Silikagel (Sunon MF40202V2, drueckt Abteilluft von oben durch die Schublade), Deckelstuetze mit 2 Rasten
        xc = SP.CH_X0[i] + SP.CH_W / 2; yv = SP.Y_V + DYB
        A.add(f"Silikagel_Luefter_{i + 1}", "Filamentbox", box(xc - 20, xc + 20, yv + 4, yv + 44, zbx + SP.DR_H + 2, zbx + SP.DR_H + 22).cut(cyl((xc, yv + 24, zbx + SP.DR_H + 1), (xc, yv + 24, zbx + SP.DR_H + 23), 18.5)), col="#3B3F45", kg=0.027, key="sfan",
              bez="Axialluefter 40 x 40 x 20, 24 V, MagLev (Silikagel-Umluft je Abteil; ab 65 Grad C Abteiltemperatur aus)", norm="Sunon MF40202V2-1000U-A99", **KT)
        A.add(f"Luefterhalter_Silikagel_{i + 1}", "Filamentbox", box(xc - 24, xc + 24, yv + 3.0, yv + 48, zbx + SP.DR_H + 0.2, zbx + SP.DR_H + 2).cut(cyl((xc, yv + 24, zbx + SP.DR_H), (xc, yv + 24, zbx + SP.DR_H + 5), 18.5)), bez="Luefterhalter ueber der Silikagel-Schublade (gedruckt PC-CF), mit Lochboden", **DR)
        zg = 0.5 * (SP.Z1 + SP.Z_LIP) + 10.0; yg = yv - SP.T_L                                   # Griff vorn am Deckel (Front des gekanteten Deckels)
        A.add(f"Deckelgriff_{i + 1}", "Filamentbox", fuse(cyl((xc - 32, yg, zg), (xc - 32, yg - 22, zg), 4.0), cyl((xc + 32, yg, zg), (xc + 32, yg - 22, zg), 4.0), cyl((xc - 36, yg - 22, zg), (xc + 36, yg - 22, zg), 4.0)), col="#1E1E1E", kg=0.03, key="dgr",
              bez="Buegelgriff 64, Alu schwarz eloxiert, 2 x M4 von innen durch die Deckelfront (Dichtscheiben)", norm="Katalogteil Lochabstand 64", **KT)
        for dx in (-32.0, 32.0): scr("M4", 10, (xc + dx, yg + SP.T_L, zg), EY)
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
            hb = fuse(box(xh - 9, xh + 9, Y_FF + 41.0, Y_FF + 47.0, D.RINGS[1] - 16, D.RINGS[1] + 14), box(xh - 9, xh + 9, Y_FF + 41.0, yh + 9.0, zh - 12, D.RINGS[1] - 16)).cut(cyl((xh, yh, zh - 13), (xh, yh, zh + 30), 2.1))
            A.add(f"Schlauchhalter_T{k + 1}", "Filamentbox", hb, bez="Schlauchhalter innen (gedruckt) an der Innennut des Rings 1080, Steckhuelse fuer PTFE 4", **DR); sj("M5", 12, (xh, Y_FF + 40.0, D.RINGS[1]), EY, EX, 7.0)
        else:                                              # aeussere Schlaeuche: der Halter haengt unter dem Knoten am Frontpfosten (Einschmelzgewinde im Knoten)
            hb = fuse(box(xh - 9, xh + 9, Y_FF + 41.0, Y_FF + 47.0, D.RINGS[1] - 16, D.RINGS[1] + 14), box(xh - 9, xh + 9, Y_FF + 41.0, yh + 9.0, zh - 12, D.RINGS[1] - 16)).cut(cyl((xh, yh, zh - 13), (xh, yh, zh + 30), 2.1))
            A.add(f"Schlauchhalter_T{k + 1}", "Filamentbox", hb, bez="Schlauchhalter innen (gedruckt) an der Innennut des Rings 1080, Steckhuelse fuer PTFE 4", **DR); sj("M5", 12, (xh, Y_FF + 40.0, D.RINGS[1]), EY, EX, 7.0)
    xg = 337.0                                            # Leitungen der Filamentbox: aus dem rechten Endfach oben heraus, unter einer Haube ueber dem Scharnierholm durch 2 Kabelverschraubungen in der Frontscheibe (neben dem Pfosten)
    for i, zg in enumerate((1150.0, 1176.0)):                    # v15: ueber dem Winkel am Ring 1080
        A.add(f"Kabelverschraubung_Filamentbox_{i + 1}", "Filamentbox", cyl((xg, Y_PF - 14, zg), (xg, Y_PF, zg), 9.5).fuse(cyl((xg, Y_PF, zg), (xg, Y_FF + 5.0, zg), 8.0)).cut(cyl((xg, Y_PF - 15, zg), (xg, Y_FF + 1, zg), 5.5)), col="#3A3A3A", kg=0.015, key="kvfb",
              bez="Kabelverschraubung M16 x 1,5 (Leitungen der Filamentbox durch die Frontscheibe)", norm="Katalogteil PA, IP68", **KT); cutp("Wand_PC_Front_oben", cyl((xg, Y_FF + 1, zg), (xg, Y_PF - 1, zg), 8.1))
    A.add("Kabelhaube_Filamentbox", "Filamentbox", box(318, 356, Y_PF - 34.0, Y_PF, 1100.2, 1194).cut(box(320.5, 353.5, Y_PF - 31.5, Y_PF + 1, 1099, 1191.5)), bez="Kabelhaube (gedruckt) ueber dem Scharnierholm: deckt den Leitungsbogen vom Endfach zu den Kabelverschraubungen", **DR)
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
    for ys in (Y0S - 24.0, Y0S + 8.0): sj("M5", 50, (0.0, ys, D.Z_PROF0), EZ, EY, ZTS - D.Z_PROF0); cutp("Boden_PC_getoent", cyl((0, ys, D.Z_PROF0 - 1), (0, ys, zb0 + 1), 2.9))
    for i, xc in enumerate(XW): A.add(f"Duesenwischer_{i + 1}", "Reinigung", box(xc - pad[0] / 2, xc + pad[0] / 2, Y0S - pad[1] / 2, Y0S + pad[1] / 2, ZTS, ZTS + pad[2]), col="#7D8794", kg=0.004, key="pad", bez="Duesenwischer Silikon (Bambu Lab A1 Heatbed Nozzle Wiper), Mass 22 x 15 x 10 ANGENOMMEN", norm="Bambu Lab A1 Nozzle Wiper", **KT)
    A.add("Abstreiflippe", "Reinigung", box(XLIP - 1.0, XLIP + 1.0, Y0S - 26, Y0S + 26, ZTS, ZTS + 10.5), col="#C0392B", wk="silikon", bez="Abstreiflippe Silikon VMQ 60 Shore, 2 x 52 x 16,5 (1,5 Ueberdeckung zur Duese, schert das Pellet in den Schacht)", src="Zuschnitt")
    sch = box(CH[0] - 3, CH[1] + 3, CH[2] - 3, CH[3] + 3, ZB - 3.0, D.Z_PROF0).fuse(box(CH[0] - 11, CH[1] + 11, CH[2] - 11, CH[3] + 11, D.Z_PROF0 - 3.0, D.Z_PROF0)).cut(box(CH[0], CH[1], CH[2], CH[3], ZB - 4, D.Z_PROF0 + 1))
    A.add("Station_Schacht", "Reinigung", sch.clean(), bez="Fallschacht (gedruckt, innen PTFE-Folie): vom Boden durch den Sockel bis ueber die Schublade, Flansch unter der Bodenplatte", **DR)
    cutp("Boden_PC_getoent", box(CH[0], CH[1], CH[2], CH[3], D.Z_PROF0 - 1, zb0 + 1))
    for i, (dx, dy) in enumerate(((-9, -9), (9, -9), (-9, 9), (9, 9))):
        xq, yq = (CH[0] if dx < 0 else CH[1]) + dx * 0.75, (CH[2] if dy < 0 else CH[3]) + dy * 0.75
        scr("M4", 16, (xq, yq, zb0), EZ, "iso10642"); n[0] += 1; A.nut(f"Mutter_Anbau_{n[0]:04d}", "M4", (xq, yq, D.Z_PROF0 - 3.0), -EZ); cutp("Boden_PC_getoent", cyl((xq, yq, D.Z_PROF0 - 1), (xq, yq, zb0 + 1), 2.25))
    ymc = 0.5 * (CH[2] + CH[3])
    for i, xs_ in enumerate((CH[0] - 3.0, CH[1] + 3.0)):                 # v15: Lichtschranke quer (links / rechts am Schacht) - hinten liegt jetzt der Querholm 80 x 80
        sg = -1 if i == 0 else 1; A.add(f"Lichtschranke_{'Sender' if i == 0 else 'Empfaenger'}", "Sensoren", cyl((xs_, ymc, ZB + 22), (xs_ + sg * 8.0, ymc, ZB + 22), 2.5).fuse(box(min(xs_ + sg * 3.0, xs_ + sg * 11.0), max(xs_ + sg * 3.0, xs_ + sg * 11.0), ymc - 4, ymc + 4, ZB + 16, ZB + 28)), col="#2E4053", kg=0.003,
                                bez="IR-Lichtschranke 3 mm (Adafruit Break-Beam): Fuellstand der Schublade, fest am Schacht", norm="Adafruit 2167", **KT)
    x0, x1, y0, y1, z0, z1 = DRW; w = 3.0
    A.add("Station_Schublade", "Reinigung", box(x0, x1, y0, y1, z0, z1).cut(box(x0 + w, x1 - w, y0 + w, y1 - w, z0 + w, z1 + 1)).fuse(box(x0 - 6, x1 + 6, y0 - 4, y0, z0 - 2, z1 + 2)).fuse(box(-190, -140, y0 - 16, y0 - 4, z0 + 20, z0 + 32).cut(box(-180, -150, y0 - 12, y0 - 3, z0 + 19, z0 + 33))).clean(), col="#5DADE2", wk="asa", src="Druckteil",
          bez=f"Auffangschublade (gedruckt PETG / ASA), innen {x1 - x0 - 2 * w:.0f} x {y1 - y0 - 2 * w:.0f} x {z1 - z0 - w:.0f} = {(x1 - x0 - 2 * w) * (y1 - y0 - 2 * w) * (z1 - z0 - w) / 1e6:.1f} l, von vorn unter dem Rahmen herausziehbar")
    for sg, xr in ((-1, x0 - 1.0), (1, x1 + 1.0)):
        rl = fuse(box(min(xr, xr + sg * 18), max(xr, xr + sg * 18), y0 + 6, y1 + 8, ZB - 5.0, ZB), box(min(xr, xr + sg * 4), max(xr, xr + sg * 4), y0 + 6, y1 + 8, z0 - 6.0, ZB), box(min(xr - sg * 12, xr + sg * 4), max(xr - sg * 12, xr + sg * 4), y0 + 6, y1 + 8, z0 - 6.0, z0 - 1.5))
        A.add(f"Schubladenschiene_{'LR'[sg > 0]}", "Reinigung", rl.clean(), bez="Schubladenschiene (gedruckt), unter Grundrahmen vorn und Querholm geschraubt (2 x M5 in Nutensteine)", **DR)
        for ys in (YFP, D.Y_CROSS): n[0] += 1; A.screw(f"Schraube_Anbau_{n[0]:04d}", "M5", 12, (xr + sg * 10.0, ys, ZB - 5.0), -EZ, "iso7380_1"); A.tnut(f"Schraube_Anbau_{n[0]:04d}_Nutenstein", "M5", (xr + sg * 10.0, ys, ZB), -EZ, EX)
    A.add("Schalter_Schublade", "Sensoren", box(x1 - 24, x1 - 4, y1 + 1, y1 + 7.5, ZB - 22, ZB - 10), col="#1E1E1E", kg=0.003, bez="Mikroschalter: Schublade eingesetzt (verhindert Reinigen ins Leere)", norm="Omron D2F o. gl.", **KT)
    # ================= 3 USB-Kameras im gedruckten Gehaeuse; Halter v15: Fussplatte auf der Innenwand, 1 x M5 durch die Innenwand in den Nutenstein der Strebe, Arm zum Kugelfuss des Gehaeuses
    def kam(nm, up, halter):
        pos, ziel, txt = KAM[nm]
        for q in ZU.kamera(np.array(pos), np.array(ziel) - np.array(pos), up=up, name=nm):
            if q["name"].endswith("_Fuss") and halter is None: continue
            pl = "Platine" in q["name"]
            A.add("Kamera_" + q["name"], "Kameras", q["shape"], col=q["col"], bez=(txt + " - Platine 38 x 38, M12, USB 2.0 UVC, -20 ... +70 Grad C") if pl else "Kameragehaeuse 48 x 48 x 24 (gedruckt ASA schwarz) mit Blende und Kugelfuss, 4 Einschmelzgewinde M2", norm="Arducam " + ("B0200 + LN003" if nm == "K2" else "B0201") if pl else "",
                  **(dict(kg=0.025, src="Kaufteil") if pl else dict(wk="asa", src="Druckteil")))
        z = np.array(ziel, float) - np.array(pos, float); z /= np.linalg.norm(z); x = np.cross(np.asarray(up, float), z); x /= np.linalg.norm(x); R = np.column_stack([x, np.cross(z, x), z]); return R
    R1 = kam("K1", (0, 0, 1.0), True); fe = np.array(KAM["K1"][0]) + R1 @ np.array([0.0, 49.0, -12.0]); ys = Y_IN - T_AL; pm = np.array([fe[0], ys, D.RINGS[1]])
    A.add("Kamerahalter_K1", "Kameras", fuse(box(pm[0] - 15, pm[0] + 15, ys - 6.0, ys, pm[2] - 18, pm[2] + 18), G.rohr([pm + np.array([0, -3.0, -14.0]), fe], 6.5)).cut(cyl((pm[0], ys - 7, pm[2]), (pm[0], ys + 1, pm[2]), 2.75)).intersect(box(pm[0] - 200, pm[0] + 200, ys - 300, ys, pm[2] - 200, pm[2] + 200)),
          bez="Kamerahalter K1 (gedruckt ASA): Fussplatte 30 x 36 x 6 auf dem Innenblech am Ring 1080 hinten rechts, 1 x M5 in den Nutenstein, Arm zum Kugelfuss (Klemmschraube M4)", **DR)
    sj("M5", 16, (pm[0], Y_IN, pm[2]), -EY, EX, 6.0 + T_AL)
    R2 = kam("K2", (0, 0, -1.0), True); fe = np.array(KAM["K2"][0]) + R2 @ np.array([0.0, 49.0, -12.0]); q1 = W(1); u2 = float((fe - q1["o"]) @ q1["d"]); _c["u2"] = u2; ws = -40.0 - T_AL - T_IN; pm = wl(1, u2, D.RINGS[0], ws)
    A.add("Kamerahalter_K2", "Kameras", fuse(wbox(1, u2 - 15, u2 + 15, D.RINGS[0] - 18, D.RINGS[0] + 18, ws - 6.0, ws), G.rohr([pm - q1["n"] * 3.0 + EZ * 14.0, fe], 6.5)).cut(cyl(pm - q1["n"] * 7.0, pm + q1["n"] * 1.0, 2.75)).intersect(wbox(1, u2 - 200, u2 + 200, D.RINGS[0] - 200, D.RINGS[0] + 200, ws - 300.0, ws)),
          bez="Kamerahalter K2 (gedruckt ASA): Fussplatte 30 x 36 x 6 auf der Innenwand am Ring 570 rechts, 1 x M5 in den Nutenstein, Arm zum Kugelfuss (Klemmschraube M4)", **DR)
    sj("M5", 20, wl(1, u2, D.RINGS[0], -40.0), -q1["n"], q1["d"], 6.0 + T_AL + T_IN)
    kam("K3", (0, 0, 1.0), None); p3 = KAM["K3"][0]; zs0 = D.Z_PROF0 + D.T_FP                      # K3 steht auf der Fussplatte von Turm C (Stahl 8): naeher am Bett geht nicht - der Kopf reicht am hinteren Bettrand bis y 272
    A.add("Kamerasockel_K3", "Kameras", box(-30, 30, p3[1], p3[1] + 30.0, zs0, p3[2] - 24.0),
          bez="Kamerasockel K3 (gedruckt ASA): auf der Fussplatte von Turm C, 2 x M5 x 16 in Gewinde M5 der Fussplatte; das Kameragehaeuse liegt waagrecht darauf (2 x M3 in Einschmelzgewinde)", **DR)
    for dx in (-25.0, 25.0): scr("M5", 16, (dx, p3[1] + 15.0, p3[2] - 24.0), EZ); cutp("Fussplatte_Turm_C", cyl((dx, p3[1] + 15.0, D.Z_PROF0 - 1), (dx, p3[1] + 15.0, zs0 + 1), 2.1)); cutp("Kamerasockel_K3", cyl((dx, p3[1] + 15.0, zs0 - 1), (dx, p3[1] + 15.0, p3[2] - 23.0), 2.75))
    # ================= Beleuchtung 24 V (v15): COB 4000 K CRI 90 in Alu-Profilen mit opaler Abdeckung, 3 Kanaele an A2 (Hardware-PWM): light_dock, light_side, light_top
    LD = dict(col="#E8E8E4", wk="led", src="Kaufteil (Zuschnitt)"); xd = 210.0
    A.add("Licht_Dock", "Licht", cq.Workplane("YZ").polyline([(D.Y_DH + 20.0, D.RINGS[0] - 20.0), (D.Y_DH + 20.0, D.RINGS[0] - 36.0), (D.Y_DH + 4.0, D.RINGS[0] - 20.0)]).close().extrude(2 * xd).val().translate((-xd, 0, 0)),
          bez=f"LED-Leiste {2 * xd:.0f} unter dem Dockholm ueber die ganze Dockreihe (Dockleiste 400): COB 24 V 4000 K CRI 90 (10 W/m) im Eckprofil 45 Grad, strahlt auf Werkzeuge, Bett und Reinigungsstation; Kanal light_dock", norm="COB 320 LED/m IP65 + Profil LAP-01", **LD)
    for xx in (-xd + 30.0, 0.0, xd - 30.0): n[0] += 1; A.tnut(f"Clip_Licht_{n[0]:04d}", "M4", (xx, D.Y_DH, D.RINGS[0] - 20.0), -EZ, EX); A.parts[-1].update(bez="Halteclip des LED-Profils mit Nutenstein M4", grp="Licht")
    for sd, i_, (u0, u1) in (("R", 1, (LS_U[0], min(LS_U[1], _c["u2"] - 22.0))), ("L", 3, (W(3)["L"] - LS_U[1], W(3)["L"] - LS_U[0]))):         # rechts endet die Leiste vor dem Fuss des Kamerahalters K2
        ws = -40.0 - T_AL - T_IN; zc = D.RINGS[0]
        A.add(f"Licht_Seite_{sd}", "Licht", wbox(i_, u0, u1, zc - 8.5, zc + 8.5, ws - 8.0, ws), bez=f"LED-Leiste {u1 - u0:.0f} am Ring 570 {'rechts' if sd == 'R' else 'links'} (untere Querstrebe): COB 24 V 4000 K CRI 90 (10 W/m) im flachen Aufbauprofil 17 x 8 mit opaler Abdeckung, auf der Innenwand, 3 Halteclips mit M4 in die Innennut; Kanal light_side",
              norm="COB 320 LED/m IP65 + Aufbauprofil 17 x 8", **LD)
        for uu in (u0 + 25.0, 0.5 * (u0 + u1), u1 - 25.0): n[0] += 1; A.tnut(f"Clip_Licht_{n[0]:04d}", "M4", wl(i_, uu, zc, -40.0), -W(i_)["n"], W(i_)["d"]); A.parts[-1].update(bez="Halteclip des LED-Profils mit Nutenstein M4", grp="Licht")
    for sg in (-1, 1):
        y0, y1 = LT_Y; zc = ZF - T_AL
        A.add(f"Licht_Decke_{'LR'[sg > 0]}", "Licht", box(sg * 20.0 - 12.0, sg * 20.0 + 12.0, y0, y1, zc - 10.0, zc), bez=f"LED-Leiste {y1 - y0:.0f} unter der Decke (eine von zwei nebeneinander = grosse Deckenleuchte): COB 24 V 4000 K CRI 90 (20 W/m) im breiten Aufbauprofil 24 x 10 mit opaler Abdeckung, unter dem Dach-Laengsholm, 3 x M4 in dessen untere Nut; Kanal light_top",
              norm="COB 528 LED/m + Aufbauprofil 24 x 10", **LD)
        for yy in (y0 + 30.0, 0.5 * (y0 + y1), y1 - 30.0): n[0] += 1; A.tnut(f"Clip_Licht_{n[0]:04d}", "M4", (sg * 20.0, yy, ZF), -EZ, EY); A.parts[-1].update(bez="Halteclip des LED-Profils mit Nutenstein M4", grp="Licht")
    # ================= Kammerheizung (v15): EIN Heizluefter an der Rueckwand, unten rechts neben Turm C.  Der Panda Breath (290 x 220 x 44) passt dort nicht: zwischen Turm C und Eckpfosten sind 200 mm frei.
    # Schaltschrank-Heizluefter mit PTC (selbstbegrenzend), QUER auf einer Konsole: sein Ruecken (85 x 129) sitzt auf einem Blech rechtwinklig zur Wand, die Tiefe 111 laeuft an der Wand entlang -
    # so ragt er nur 91 mm in den Raum.  Lage aus der Kollisionspruefung: in Ringhoehe 570 streifen ihn die Kugelachse C des Kopfes und der Arm C (sie reichen dort bis y 270), am Boden reicht nur der
    # Kopftraeger bis y 270 und nur fuer |x| < 96 - deshalb sitzt der Heizer tief (z 5 ... 134) und beginnt bei x 112.
    hw, hd, hh = HEIZ; ys = Y_IN - T_IN; zc = ZH0 + hh / 2; xk = XH0 + hd + 7.5; y1 = ys - 5.0; y0 = y1 - hw
    kon = fuse(box(2.0, xk + 4.0, ys - 4.0, ys, zc - 50.0, zc + 50.0), box(XH0 - 8.0, xk + 4.0, ys - 4.0, ys, zc - 62.0, zc + hh / 2 + 130.0), box(xk, xk + 4.0, y0 - 2.0, ys, zc - 62.0, zc + 62.0))
    for zz in (zc - 30.0, zc + 30.0): kon = kon.cut(cyl((20.0, ys - 5.0, zz), (20.0, ys + 1.0, zz), 2.75))
    A.add("Heizerkonsole", "Kammerheizung", kon.clean(), col="#C9CDD2", wk="alu", src="Fertigungsteil (Kantteil)", bez=f"Heizerkonsole: Alu-Blech 4, gekantet 90 Grad (Schenkel {xk + 2:.0f} x 100 vor der Innenscheibe der Rueckwand, Schenkel {ys - y0 + 2:.0f} x 124 in den Raum); 2 x M5 in die Innennut von Turm C (unter dem Riemenspanner); traegt die Tragschiene des Heizers; der Wandschenkel reicht 130 mm ueber den Ausblas und schirmt die Innenscheibe (Polycarbonat) gegen die heisse Abluft")
    for zz in (zc - 30.0, zc + 30.0): sj("M5", 12, (20.0, Y_IN, zz), -EY, EZ, T_IN + 4.0)
    A.add("Tragschiene_Heizer", "Kammerheizung", box(xk - 7.5, xk, y0 + 2.0, y1 - 2.0, zc - 17.5, zc + 17.5).cut(box(xk - 8.0, xk - 1.5, y0 + 1.0, y1 - 1.0, zc - 12.5, zc + 12.5)), col="#C9CDD2", wk="stahl", bez=f"Tragschiene TS 35 x 7,5, L = {hw - 4:.0f}: waagrecht auf der Heizerkonsole, 2 x M5 mit Mutter", norm="EN 60715", **KT)
    for yy in (y0 + 14.0, y1 - 14.0): scr("M5", 12, (xk - 1.5, yy, zc), -EX); n[0] += 1; A.nut(f"Mutter_Anbau_{n[0]:04d}", "M5", (xk + 4.0, yy, zc), EX)
    hz = box(XH0, XH0 + hd, y0, y1, zc - hh / 2, zc + hh / 2).cut(box(XH0 + 14.0, XH0 + hd - 8.0, y0 + 8.0, y1 - 8.0, zc + hh / 2 - 3, zc + hh / 2 + 1)).cut(cyl((XH0 + hd / 2, 0.5 * (y0 + y1), zc - hh / 2 - 1), (XH0 + hd / 2, 0.5 * (y0 + y1), zc - hh / 2 + 3), 30.0))
    A.add("Kammerheizer", "Kammerheizung", hz, col="#2C3E50", kg=0.5, bez="Kammerheizer: Schaltschrank-Heizluefter mit PTC, 400 W bei 20 Grad C (selbstbegrenzend, bei 55 Grad C Ansaugluft mit rund 300 W gerechnet), Axialluefter 45 m3/h, Clip fuer Tragschiene 35, senkrecht, saugt 31 mm ueber dem Boden an, Luftaustritt oben (Gitter wird ueber 100 Grad C warm: darueber frei halten); Zweipunktregelung ueber K3",
          norm="STEGO CSL 028, Art.-Nr. 02810.0-00: 400 W, AC 230 V, Clip TS 35, H 129 x B 85 x T 111, Betrieb -45 ... +70 Grad C, Einschaltstrom max. 15 A", **KT)
    xm, ym = XH0 + hd / 2, 0.5 * (y0 + y1)
    A.add("Fuehler_Heizer", "Sensoren", cyl((xm, ym, zc + hh / 2 + 12.0), (xm, ym, zc + hh / 2 + 37.0), 1.5), col="#C9CDD2", kg=0.002, key="ntc", bez="Temperaturfuehler NTC 100k ueber dem Ausblas des Kammerheizers (Uebertemperatur, Luefterausfall)", norm="NTC 100k B3950, D 3 x 25", **KT)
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
