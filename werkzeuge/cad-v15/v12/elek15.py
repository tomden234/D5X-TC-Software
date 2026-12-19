"""D5X-TC v15 - Elektrik (Auftrag 04.12.): EIN Kammerheizer ueber K3 (K4 entfaellt), Leitung des Heizers durch den Boden in den Sockelkanal, 3 Lichtkanaele, 3 Motorluefter,
mobiler Not-Halt: Einbaubuchse M12 an der rechten Schrankseite, Bedienteil mit 5 m Leitung, Brueckenstecker fuer den Betrieb ohne Bedienteil.  Grundlage:
D5X-TC v14 - Schaltschrank fuer DIESEN Stand (3 Closed-Loop-Treiber NEMA 23 an 48 V, Intel-Mini-PC, Octopus Pro, Octopus fuer die Filamentbox, INDX Link, getrennte Stromkreise),
Fuehler / Endschalter, Kabelkanaele, Kabeldurchfuehrungen und Leitungswege.   python3 -m v12.elek15"""
import math, time
import numpy as np
import cadquery as cq
from . import norm12 as N, frame12 as F, delta15 as D, g15 as G, elec12 as E, huelle15 as HU, anbau15 as AN
from .norm12 import loc, frame, box, cyl, prism, fuse, cut
from .g15 import EZ, ZB, ZT, ZF, XS, YFP, YK, XB, YBP, T_PC, T_BAND, T_IN, T_AL, W, wl, wbox
EX, EY = np.array([1.0, 0, 0]), np.array([0, 1.0, 0]); KT = dict(src="Kaufteil"); DR = dict(col="#F0A85A", wk="druck", src="Druckteil")
EB = (60.0, 460.0, 130.0, 1100.0, 8.0, 158.0); T_S = 1.5              # Schrank in Wandkoordinaten der Rueckwand: u0, u1, z0, z1, w0, w1 (Welt x +200 ... -200)
PL = (EB[0] + 15, EB[1] - 15, EB[2] + 20, EB[3] - 20); PW = EB[4] + T_S + 5.5 + 2.0     # Montageplatte, Oberflaeche der Platte (w)
MNT = [(u, z) for u in (110.0, 410.0) for z in D.RINGS]
ZKD = 1217.0                                                 # Mitte des Kabeldurchfuehrungsrahmens in der Rueckwand (unter dem Winkel am Kopfrahmen)
ZM12 = 880.0                                                 # Einbaubuchse des mobilen Not-Halts an der rechten Schrankseite
# Stromkreise / Geraete: (Kennz., Bezeichnung, Typ, Eingang, Ausgang, Last W)
NETZTEILE = [("G1", "48 V / 12,5 A: Motorspannung der 3 Closed-Loop-Treiber (Delta)", "MEAN WELL LRS-600-48", 218.0, 105.0, 63.5, 600, 1.18), ("G2", "24 V / 14,6 A: Steuerung A2 / A3, INDX Link, Einzuege", "MEAN WELL LRS-350-24", 215.0, 115.0, 30.0, 350, 0.76),
             ("G3", "24 V / 25 A: Heizungen der 4 Trockenabteile (4 x 100 W)", "MEAN WELL LRS-600-24", 218.0, 105.0, 63.5, 600, 1.18), ("G4", "24 V / 14,6 A: Luefter (auch 3 Motorluefter), CPAP-Geblaese, Beleuchtung 3 Kanaele, Klappenservo (ueber 5-V-Regler)", "MEAN WELL LRS-350-24", 215.0, 115.0, 30.0, 350, 0.76),
             ("G5", "5 V / 14 A: USB-Hub, Kameras, Kleinverbraucher", "MEAN WELL LRS-75-5", 99.0, 97.0, 30.0, 75, 0.30), ("G6", "12 V / 4,2 A: Mini-PC (12 V) und Display", "MEAN WELL LRS-50-12", 99.0, 82.0, 30.0, 50, 0.23)]
def build():
    t0 = time.time(); A = G.Asm(); cuts = {}; n = [0]; q = W(2); R2 = q["R"]; u0, u1, z0, z1, w0, w1 = EB
    def cutp(name, tool): cuts.setdefault(name, []).append(tool)
    def dev(name, grp, shape, a, b, h=0.0, **kw): A.add(name, grp, shape, R=R2, t=wl(2, PL[0] + a, PL[2] + b, PW + h), **kw)
    def P3(a, b, h=0.0): return wl(2, PL[0] + a, PL[2] + b, PW + h)
    def scr(size, L, o, ez, typ="iso7380_1", wash=False): n[0] += 1; A.screw(f"Schraube_Elektrik_{n[0]:04d}", size, L, o, ez, typ, wash)
    # ---- Gehaeuse, Montageplatte, Deckel
    sh = wbox(2, u0, u1, z0, z1, w0, w1).cut(wbox(2, u0 + T_S, u1 - T_S, z0 + T_S, z1 - T_S, w0 + T_S, w1 + 1)).fuse(wbox(2, u0, u1, z0, z1, w1 - T_S, w1).cut(wbox(2, u0 + 14, u1 - 14, z0 + 14, z1 - 14, w1 - 3, w1 + 1)))
    for (u, z) in MNT: sh = sh.cut(cyl(wl(2, u, z, w0 - 1), wl(2, u, z, w0 + 3), 4.5))
    KV = [(u0 - 0.0, z) for z in (170.0, 215.0, 260.0, 960.0, 1005.0, 1050.0)]
    for (u, z) in KV: sh = sh.cut(cyl(wl(2, u - 1, z, w0 + 100.0), wl(2, u + 3, z, w0 + 100.0), 10.25))
    sh = sh.cut(cyl(wl(2, u0 - 1, ZM12, w0 + 100.0), wl(2, u0 + 3, ZM12, w0 + 100.0), 8.1))
    A.add("Schrank_Gehaeuse", "Schaltschrank", sh.clean(), col="#7C8794", wk="blech", src="Fertigungsteil (Blech)", bez="Schaltschrank-Gehaeuse 400 x 970 x 150, Stahlblech 1,5 geschweisst, pulverbeschichtet; 4 x D 9 (Rueckwand), 6 x D 20,5 und 1 x D 16,2 (rechte Seite), Rahmen 14 fuer den Deckel")
    cv = wbox(2, u0 - 2, u1 + 2, z0 - 2, z1 + 2, w1, w1 + T_S); fan_in, fan_out = (u0 + 300.0, z0 + 110.0), (u0 + 300.0, z1 - 100.0)
    for (fu, fz) in (fan_in, fan_out): cv = cv.cut(cyl(wl(2, fu, fz, w1 - 1), wl(2, fu, fz, w1 + 3), 58.0))
    A.add("Schrank_Deckel", "Schaltschrank", cv, col="#59626E", wk="blech", src="Fertigungsteil (Blech)", bez="Schaltschrank-Deckel 404 x 974, Stahlblech 1,5, 2 Ausschnitte D 116 (Filterluefter / Austrittsfilter), 8 x M4, Dichtung 10 x 2")
    for (u, z) in [(uu, zz) for uu in (u0 + 7, (u0 + u1) / 2, u1 - 7) for zz in (z0 + 7, z1 - 7)] + [(uu, (z0 + z1) / 2) for uu in (u0 + 7, u1 - 7)]: scr("M4", 8, wl(2, u, z, w1 + T_S), q["n"])
    A.add("Schrank_Montageplatte", "Schaltschrank", wbox(2, PL[0], PL[1], PL[2], PL[3], PW - 2.0, PW), col="#B8BCC2", wk="blech", src="Fertigungsteil (Blech)", bez="Montageplatte 370 x 930 x 2, verzinkt, Bohrbild nach STEP, auf 6 Buchsen 5,5")
    for i, (u, z) in enumerate([(uu, zz) for uu in (PL[0] + 12, PL[1] - 12) for zz in (PL[2] + 12, (PL[2] + PL[3]) / 2, PL[3] - 45)]):
        A.at(f"Schrank_Buchse_{i}", "Schaltschrank", E.buchse(), wl(2, u, z, w0 + T_S), q["n"], EZ, col="#C9CDD2", key="bu", wk="stahl", bez="Einpressbuchse M5 x 5,5", src="Kaufteil"); scr("M5", 6, wl(2, u, z, PW), q["n"])
    for i, (u, z) in enumerate(MNT):
        A.at(f"Schrank_Distanz_{i}", "Schaltschrank", cyl((0, 0, 0), (0, 0, w0), 10.0).cut(cyl((0, 0, -1), (0, 0, w0 + 1), 4.5)), wl(2, u, z, 0.0), q["n"], EZ, col="#C9CDD2", key="di6s", wk="alu", bez="Distanzhuelse D 20 x 8 (zwischen Rueckwand und Schrank)", src="Kaufteil")
        n[0] += 1; A.slot_joint(f"Schraube_Elektrik_{n[0]:04d}", "M8", 20, wl(2, u, z), q["n"], q["d"], w0 + T_S, typ="iso7380_1"); cutp("Wand_PC_Rueckwand", cyl(wl(2, u, z, -1.0), wl(2, u, z, 8.0), 10.3))
    for nm, (fu, fz), bez in (("Filterluefter", fan_in, "Filterluefter 120 x 120 x 25, 24 V, mit Filtermatte G3 - blaest unten Raumluft ein (geregelt ueber den Schrankfuehler)"), ("Austrittsfilter", fan_out, "Austrittsfilter 120 mit Filtermatte G3 (oben)")):
        A.add(nm, "Schaltschrank", wbox(2, fu - 60, fu + 60, fz - 60, fz + 60, w1 - T_S - (25.5 if nm == "Filterluefter" else 6.0), w1 - T_S - 0.5), col="#3B3F45", kg=0.24 if nm == "Filterluefter" else 0.05, bez=bez, norm="Katalogteil", **KT)
        A.add(nm + "_Gitter", "Schaltschrank", wbox(2, fu - 62, fu + 62, fz - 62, fz + 62, w1 + T_S, w1 + T_S + 8.0), col="#59626E", kg=0.06, bez="Aussengitter 124 x 124 mit Filtermatte, geklipst", **KT)
    kv = fuse(cyl((0, 0, -8), (0, 0, 0), 9.9), cyl((0, 0, 0), (0, 0, 5), 12.0), cyl((0, 0, 5), (0, 0, 24), 11.0)).cut(cyl((0, 0, -9), (0, 0, 25), 5.5))
    for i, (u, z) in enumerate(KV): A.at(f"Kabelverschraubung_Schrank_{i}", "Schaltschrank", kv, wl(2, u, z, w0 + 100.0), -q["d"], EZ, col="#3A3A3A", key="kv", kg=0.02, bez="Kabelverschraubung M20 x 1,5 mit Gegenmutter (rechte Schrankseite: oben Leitungen aus dem Dach, unten aus dem Sockel)", **KT)
    A.add("Geraetestecker_C20", "Schaltschrank", fuse(wbox(2, u0 + 252.5, u0 + 297.5, z0 + 1.5, z0 + 28.0, w0 + 82.5, w0 + 112.5), wbox(2, u0 + 245, u0 + 305, z0 - 3.0, z0, w0 + 78.0, w0 + 117.0)), col="#1E1E1E", kg=0.05, bez="Netzeingang: Geraetestecker C20 (16 A) mit Flansch, im Schrankboden", **KT)
    # ---- Platinen / Rechner
    so = E.standoff(); BO = dict(E.BOARDS)
    BO["octo_pro"] = dict(BO["octo_pro"], bez="Hauptplatine A2: BIGTREETECH Octopus Pro V1.1 - STEP / DIR / ENA der 3 Closed-Loop-Treiber, Bett- und Kammer-SSR, Luefter (auch die 3 Motorluefter), 3 Lichtkanaele (PWM), Fuehler, Endschalter, Tuerkontakte")
    BO["mini"] = dict(L=112.0, B=112.0, holes=[(6.0 + i * 100.0, 6.0 + j * 100.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="Rechner A4: Intel-Mini-PC (N100-Klasse, 12 V) auf VESA-Platte - Klipper / Kalico, Mainsail, 3 USB-Kameras, Obico lokal, HDMI + USB zum Display", norm="Intel-Mini-PC ca. 112 x 112 x 40 (Typ bei der Bestellung festlegen)")
    BO["hub"] = dict(L=100.0, B=45.0, holes=[(5.0 + i * 90.0, 5.0 + j * 35.0, 3.2) for i in (0, 1) for j in (0, 1)], bez="USB-3.0-Hub 4 Port mit eigener Speisung (5 V aus G5): A2, A3, A5, Kameras", norm="Delock 4-Port-Hub mit Netzteil-Eingang (Mass 100 x 45 x 22 ANGENOMMEN)")
    holes = []
    for key, (a, b), comp, kg in (("octo_pro", (10.0, 345.0), 12.0, 0.14), ("octo", (192.0, 345.0), 12.0, 0.14), ("link", (140.0, 505.0), 12.0, 0.03), ("hub", (140.0, 565.0), 20.0, 0.12), ("mini", (245.0, 505.0), 38.0, 0.45)):
        B = BO[key]; dev(f"Platine_{key}", "Steuerung", E.pcb(B["L"], B["B"], B["holes"], comp=comp).moved(loc(t=(0, 0, 10.0))), a, b, col="#2E7D4F" if key not in ("mini", "hub") else "#2A2A2A", bez=B["bez"], norm=B["norm"], kg=kg, **KT)
        for i, (x, y, dd) in enumerate(B["holes"]):
            A.at(f"Abstandsbolzen_{key}_{i}", "Steuerung", so, P3(a + x, b + y), q["n"], EZ, col="#C9CDD2", key="so", kg=0.002, bez="Abstandsbolzen Sechskant SW 5,5 x 10, Innengewinde M3", **KT); scr("M3", 6, P3(a + x, b + y, 11.6 + (comp - 12.0 if key in ("mini",) else 0.0) * 0), q["n"]); scr("M3", 6, P3(a + x, b + y, -2.0), -q["n"])
    for i, a in enumerate((10.0, 52.0, 94.0)):
        dev(f"Treiber_{'ABC'[i]}", "Steuerung", box(0, 34.0, 0, 118.0, 0, 75.5).cut(box(-1, 35, 4, 114, 60, 76)).fuse(box(2, 32, 8, 110, 60, 70)), a, 505.0, col="#1E1E1E", kg=0.28, key="cl57", bez=f"Closed-Loop-Treiber U{i + 1} (Turm {'ABC'[i]}): 24 - 48 V, bis 8 A, Geber-Eingang, Alarm-Ausgang", norm="STEPPERONLINE CL57T V4.1 (118 x 75,5 x 34)", **KT)
        for bb in (6.0, 112.0): scr("M4", 8, P3(a + 17.0, 505.0 + bb, 4.0), q["n"])
    # ---- Netzteile
    for (nm, bez, typ, L_, Hh, T, pw_, kg), (a, b) in zip(NETZTEILE, ((10.0, 180.0), (10.0, 255.0), (10.0, 100.0), (10.0, 295.0), (250.0, 180.0), (250.0, 225.0))):
        dev(f"Netzteil_{nm}", "Netzteile", E.psu_edge(L_, Hh, T), a, b, col="#C9A227", kg=kg, bez=f"Netzteil {nm}: {bez}", norm=f"{typ} ({L_:.0f} x {Hh:.0f} x {T:g})", **KT)
        for x in (0.2 * L_, 0.8 * L_): scr("M4", 6, P3(a + x, b + T / 2, -2.0), -q["n"])
    # ---- Tragschienen, Schaltgeraete, Klemmen
    for j, (bz, ar0, ar1) in enumerate(((850.0, 15.0, 355.0), (715.0, 15.0, 355.0))):
        dev(f"Tragschiene_{j + 1}", "Schaltgeraete", box(ar0, ar1, bz - 17.5, bz + 17.5, 0, 7.5).cut(box(ar0 - 1, ar1 + 1, bz - 12.5, bz + 12.5, 1.5, 8)), 0, 0, col="#C9CDD2", wk="stahl", bez=f"Tragschiene TS 35 x 7,5, L = {ar1 - ar0:.0f}", norm="EN 60715", **KT)
        for a in (ar0 + 20, (ar0 + ar1) / 2, ar1 - 20): scr("M4", 8, P3(a, bz, 1.5), q["n"])
    R1 = [("Q0", 36.0, 85.0, 70.0, "Hauptschalter Q0: Lasttrennschalter 2-polig 32 A, abschliessbar", 0.20), ("F0", 36.0, 85.0, 70.0, "F0: FI/LS-Schalter 2-polig C16 / 30 mA Typ A - Gesamtschutz", 0.22), ("F1", 17.6, 85.0, 70.0, "F1: Leitungsschutzschalter B6 - Bettheizung (2 Zonen, 1200 W)", 0.11),
          ("F2", 17.6, 85.0, 70.0, "F2: Leitungsschutzschalter C10 - Kammerheizung (1 Heizluefter PTC 400 W, Einschaltstrom bis 15 A)", 0.11), ("F3", 17.6, 85.0, 70.0, "F3: Leitungsschutzschalter C6 - Netzteil G1 (48 V Motoren)", 0.11), ("F4", 17.6, 85.0, 70.0, "F4: Leitungsschutzschalter C6 - Netzteile G2, G4, G5, G6 (Steuerung, Luefter)", 0.11),
          ("F5", 17.6, 85.0, 70.0, "F5: Leitungsschutzschalter C6 - Netzteil G3 (Heizungen der Filamentbox)", 0.11), ("Q1", 17.6, 84.0, 60.0, "Q1: Installationsschuetz 25 A, 2 Schliesser, Spule 24 V DC - trennt alle 230-V-Heizkreise (Not-Halt, Waechter)", 0.13),
          ("Q2", 17.6, 84.0, 60.0, "Q2: Installationsschuetz 25 A, Spule 24 V DC - trennt die 48 V der Antriebe (Not-Halt, Tuerkontakte im Einrichtbetrieb ueberbrueckbar)", 0.13), ("T1", 35.0, 90.0, 54.5, "T1: Einschaltstrombegrenzer 16 A vor den Netzteilen", 0.12)]
    a = 22.0
    for nm, w, hg, dp, bez, kg in R1: dev(f"Geraet_{nm}", "Schaltgeraete", E.din_dev(w, hg, dp).moved(loc(t=(0, 0, 7.5))), a, 850.0, col="#E8E8E4", bez=bez, kg=kg, key=("dd", w, hg, dp), norm="Reiheneinbaugeraet", **KT); a += w + 0.4
    wago = E.din_dev(5.2, 48.5, 32.9, 30.0)
    def klemmen(pref, nn, a, bz, bez, col="#8E949B"):
        for i in range(nn): dev(f"Klemme_{pref}_{i + 1:02d}", "Klemmen", wago.moved(loc(t=(0, 0, 7.5))), a + i * 5.2, bz, col=col, bez=bez, kg=0.008, key=("wago", col), norm="WAGO TOPJOB S 2002", **KT)
        return a + nn * 5.2
    a = klemmen("X1", 14, a + 5.0, 850.0, "Klemmenleiste X1 (Netz 230 V): L / N / PE Einspeisung und Abgaenge")
    a = 22.0
    for nm, bez in (("K1", "K1: Halbleiterrelais 230 V / 15 A, Nullpunkt schaltend - Bett Zone 1 (400 W)"), ("K2", "K2: Halbleiterrelais - Bett Zone 2 (800 W)"), ("K3", "K3: Halbleiterrelais - Kammerheizer (400 W), Zweipunkt ueber den Kammerfuehler; Freigabe nur mit laufendem Heizluefter und Fuehler am Ausblas")):
        dev(f"Geraet_{nm}", "Schaltgeraete", E.din_dev(22.5, 96.0, 100.0).moved(loc(t=(0, 0, 7.5))), a, 715.0, col="#3A3A3A", bez=bez + " (Reiheneinbau mit Kuehlkoerper)", kg=0.16, key="ssr", norm="Finder 77.11.9.024.8250", **KT); a += 23.0
    a = klemmen("X2", 12, a + 5.0, 715.0, "Klemmenleiste X2 (Heizkreise 230 V): Bett Zone 1 / 2, Kammerheizer, PE")
    a = klemmen("X3", 14, a + 5.0, 715.0, "Klemmenleiste X3: Sicherungsklemmen (Flachsicherung) - Abgaenge 48 V / 24 V / 12 V / 5 V einzeln abgesichert", col="#B0703A")
    a = klemmen("X4", 14, a + 5.0, 715.0, "Klemmenleiste X4: 0 V / Schirm / Signale (Not-Halt fest + mobil in Reihe, zweikanalig; Tuerkontakt, Freigabe Q1 / Q2, Alarm der Treiber)")
    for j, bz in enumerate((75.0, 477.0, 652.0, 778.0)):
        dev(f"Verdrahtungskanal_Schrank_{j + 1}", "Schaltschrank", box(8, 362, bz - 12.5, bz + 12.5, 0, 40.0).cut(box(9.5, 360.5, bz - 11, bz + 11, 1.5, 41)), 0, 0, col="#9AA3AD", wk="pvc", bez="Verdrahtungskanal 25 x 40, geschlitzt, mit Deckel, L = 354", **KT)
    dev("Fuehler_Schrank", "Sensoren", box(320, 326, 880, 905, 0, 6), 0, 0, col="#C9CDD2", kg=0.002, bez="Temperaturfuehler NTC 100k im Schaltschrank (oben): regelt den Schrankluefter, Abschaltung bei 55 Grad C", norm="NTC 100k B3950", **KT)
    # ---- Fuehler, Endschalter (an der Maschine)
    NT = dict(col="#C9CDD2", kg=0.002, norm="NTC 100k B3950, D 3 x 25", **KT)
    A.add("Fuehler_Kammer_oben", "Sensoren", cyl((-120, YBP - 26, D.RINGS[1] - 30), (-120, YBP - 26, D.RINGS[1] - 55), 1.5), bez="Temperaturfuehler Kammer oben (unter dem Ring 1080 hinten): Regelgroesse der Kammerheizung", **NT)
    A.add("Fuehler_Kammer_Dock", "Sensoren", cyl((215, D.Y_DH + 26, D.RINGS[0] + 8), (215, D.Y_DH + 26, D.RINGS[0] + 33), 1.5), bez="Temperaturfuehler am Dockholm: Umgebung der INDX-Werkzeuge (Grenze 55 Grad C, hart)", **NT)
    A.add("Fuehler_Kammer_unten", "Sensoren", cyl((-196, 262, 12), (-196, 262, 37), 1.5), bez="Temperaturfuehler Kammer unten (neben dem Bett): Schichtung / Vorheizen", **NT)
    for i, (x, y) in enumerate(((60.0, 0.0), (-120.0, 100.0))): A.add(f"Fuehler_Bett_{i + 1}", "Sensoren", cyl((x, y, D.B.Z_P1 - D.B.T_HEAT - 3.0), (x, y, D.B.Z_P1 - D.B.T_HEAT + 0.0), 2.5), bez=f"Temperaturfuehler Bett Zone {i + 1} (in der Heizmatte) + Thermosicherung 152 Grad C in Reihe", **NT)
    for tn in "ABC":
        R, t = D.tframe(tn); s = D.SR[tn]; xr = 20.0 * s; xb = -xr
        A.add(f"Endschalter_{tn}", "Sensoren", box(-10, 10, 0, 6.5, -10, 10).moved(loc(R, D.tw(tn, (xr, 30.0, D.RAIL_Z0 + D.RAIL_L - 4.0)))), col="#1E1E1E", kg=0.004, key="es", bez=f"Endschalter Turm {tn} (Mikroschalter am Schienenende oben, Referenzfahrt), auf gedrucktem Halter in der Turmnut", norm="Omron D2F-L o. gl.", **KT)
        A.add(f"Fuehler_Motor_{tn}", "Sensoren", cyl(D.tw(tn, (xb + 30.0, D.Y_MOT + 30.0, D.Z_DRIVE - 12)), D.tw(tn, (xb + 30.0, D.Y_MOT + 30.0, D.Z_DRIVE + 13)), 1.5), bez=f"Temperaturfuehler am Motor Turm {tn} (Motor sitzt in der warmen Kammer oben)", **NT)
    # ---- Kabelkanaele und Durchfuehrungen
    KK = dict(col="#8A9099", wk="pvc", bez="Verdrahtungskanal 25 x 40, geschlitzt, mit Deckel", src="Kaufteil (Meterware)"); zf = ZF
    A.add("Kabelkanal_Dach_laengs", "Kabel", box(46, 71, D.Y_CROSS + 96, D.RT + D.TC - 115, zf, zf + 40), **KK)
    for sg in (-1, 1): A.add(f"Kabelkanal_Dach_quer_{'LR'[sg > 0]}", "Kabel", box(min(sg * 100, sg * 240), max(sg * 100, sg * 240), D.Y_CROSS + 46, D.Y_CROSS + 71, zf, zf + 40), **KK)
    A.add("Kabelkanal_Seite_VR", "Kabel", box(XS - 46, XS - 21, -325.0, -300.0, 1108.0, 1284.0), **dict(KK, bez="Verdrahtungskanal 25 x 25 innen an der rechten Seitenwand vorn (Leitungen der Filamentbox, Not-Halt, Display nach oben)"))
    A.add("Kabelkanal_hinten_oben", "Kabel", wbox(2, 30, 55, 940.0, ZKD - 39.0, 6.0, 46.0), **dict(KK, bez="Verdrahtungskanal 25 x 40 aussen an der Rueckwand rechts: Durchfuehrung oben -> Schrank"))
    A.add("Kabelkanal_hinten_unten", "Kabel", wbox(2, 30, 55, ZB - 40.0, 280.0, 6.0, 46.0), **dict(KK, bez="Verdrahtungskanal 25 x 40 aussen an der Rueckwand rechts: Sockel -> Schrank"))
    A.add("Kabelkanal_Sockel", "Kabel", box(20, 45, D.Y_REAR + 80, YBP - 105, ZB, ZB + 38), **dict(KK, bez="Verdrahtungskanal 25 x 40 im Sockel am hinteren Laengsholm (Bett, Station)"))
    kd = wbox(2, 26, 62, ZKD - 37.0, ZKD + 37.0, 5.0, 11.0).fuse(wbox(2, 26, 62, ZKD - 37.0, ZKD + 37.0, -3.0, 1.0)).cut(wbox(2, 32, 56, ZKD - 29.0, ZKD + 29.0, -4.0, 12.0)); A.add("Kabeldurchfuehrung_oben", "Kabel", kd, col="#2A2A2A", kg=0.09, bez="Kabeldurchfuehrungsrahmen geteilt mit Tuellen (36 x 74) in der Rueckwandscheibe: Motor-, Geber-, Kopf-, Kamera-, Licht-, Fuehlerleitungen", norm="Katalogteil (Bauart icotek KEL)", **KT)
    A.add("Kabeldurchfuehrung_oben_Tuellen", "Kabel", wbox(2, 32, 56, ZKD - 29.0, ZKD + 29.0, -2.0, 10.0), col="#3A3A3A", wk="epdm", bez="Tuellensatz zum Durchfuehrungsrahmen", **KT); cutp("Wand_PC_Rueckwand", wbox(2, 31.5, 56.5, ZKD - 29.5, ZKD + 29.5, -1.0, 8.0))
    # ---- Leitungen (Weg als Koerper, Buendeldurchmesser): Motor + Geber je Turm, Stamm Dach -> Schrank, Kopfleitung, Filamentbox, Bett, Kammerheizer, Kameras, Licht
    LT = dict(col="#2B2B2B", wk="kupfer", src="Kaufteil (Meterware)")
    def leit(name, pts, r, bez): A.add(name, "Kabel", G.rohr(pts, r), bez=bez, **LT); A.parts[-1]["laenge"] = float(sum(np.linalg.norm(np.array(b) - np.array(a)) for a, b in zip(pts[:-1], pts[1:])))
    zk = zf + 20.0; yq = D.Y_CROSS + 58.5; xl = 58.5; ye = D.RT + D.TC - 115.0; pd = wl(2, 44, ZKD, 0.0)
    for tn, ziel in (("A", (-240.0, yq, zk)), ("B", (240.0, yq, zk)), ("C", (xl, ye - 20.0, zk))):
        s = D.SR[tn]; m = D.tw(tn, (-20.0 * s, D.Y_MOT + 60.0, D.Z_DRIVE)); m2 = np.array([m[0], m[1], zk]); leit(f"Leitung_Motor_{tn}", [m, 0.5 * (m + m2) + np.array([0, 0, 6.0]), m2, ziel], 5.0, f"Motorleitung 4 x 0,75 geschirmt + Geberleitung + Endschalter, Turm {tn} -> Dachkanal")
    leit("Leitung_Stamm_Dach", [(xl, ye, zk), (150.0, YBP - 60.0, zk), (pd[0], YBP - 36.0, zk - 30), (pd[0], YBP - 34.0, ZKD + 30.0), (pd[0], YBP - 30.0, ZKD), (pd[0], pd[1] + 24.0, ZKD), (pd[0], pd[1] + 26.0, ZKD - 75.0)], 11.0, "Leitungsstamm Dach -> Durchfuehrung -> Kanal aussen (Motoren, Geber, Kopf, Kameras, Licht, Fuehler)")
    g = D.lage((0.0, 0.0, 150.0)); tk = g["tK"]; kp = D.RZ @ np.array([D.CX, 0.0, D.H.Z_PT + 12.0]) + tk
    leit("Kopfleitung_beispielhaft", [(xl, 30.0, zk), (20.0, 30.0, zf - 12), (0.0, 30.0, zf - 30), (40.0, 80.0, 900.0), (30.0, 60.0, 520.0), tuple(kp + np.array([0, 0, 60.0])), tuple(kp)], 4.5, "Kopfleitung INDX Link (XT30 2+2, hochflexibel) vom Dachanker zum Kopf - Lage beispielhaft fuer die gezeigte Stellung")
    A.parts[-1]["beweglich"] = True
    leit("Leitung_Dach_quer_L", [(-100.0, yq, zk), (-62.0, -136.0, 1354.0), (30.0, -128.0, 1354.0), (xl, -112.0, zk)], 6.0, "Leitungen von links (Motor A, Licht links) unter dem Dach-Laengsholm hindurch in den Laengskanal")
    leit("Leitung_Filamentbox", [(337.0, HU.Y_FF + 2.0, 1163.0), (337.5, -312.5, 1163.0), (337.5, -312.5, 1290.0), (322.0, -280.0, zk - 26.0), (300.0, yq, zk), (240.0, yq, zk)], 8.0, "Leitungsbuendel Filamentbox (8 Einzuege, 4 Heizungen, Luefter, Fuehler), Not-Halt, Display -> Dachkanal")
    leit("Leitung_Bett", [(30.0, 60.0, ZB + 60.0), (32.0, D.Y_REAR + 90, ZB + 20), (32.0, YBP - 110, ZB + 20), (120.0, YBP - 30.0, ZB - 16.0), (pd[0], YBP + 10.0, ZB - 20.0), (pd[0], pd[1] + 26.0, ZB - 20.0), (pd[0], pd[1] + 26.0, 200.0)], 7.0, "Leitungen aus dem Sockel: Bettheizung 2 Zonen (Silikon 1,5 mm2), 2 Fuehler, Station (Lichtschranke, Schalter) - unter dem hinteren Grundrahmen nach aussen")
    # Kammerheizer (sitzt unten an der Rueckwand): Silikonleitung durch die Tuelle im Boden (zusammen mit der Leitung der Kamera K3) in den Sockelkanal, mit den Bettleitungen zum Schrank
    hw, hd, hh = AN.HEIZ; p3 = AN.KAM["K3"][0]; xmh = AN.XH0 + 30.0; ymh = YBP - 20.0 - T_IN - 5.0 - hw / 2
    leit("Leitung_Kammerheizer", [(xmh, ymh, AN.ZH0 + 1.0), (xmh - 20.0, ymh + 6.0, AN.ZH0 - 12.0), (92.0, p3[1] + 20.0, D.ZB_TOP + 8.0), (92.0, p3[1] + 20.0, ZB + 30.0), (44.0, YBP - 116.0, ZB + 24.0)], 4.0, "Netzleitung des Kammerheizers 3 x 1,0 (Silikon, 180 Grad C) + Fuehlerleitung: von der Klemme unten am Heizer durch eine Tuelle in der Bodenplatte in den Sockelkanal, mit den Bettleitungen zum Schrank")
    cutp("Boden_PC_getoent", cyl((92.0, p3[1] + 20.0, D.Z_PROF0 - 1.0), (92.0, p3[1] + 20.0, D.ZB_TOP + 1.0), 7.0))
    pos = AN.KAM["K1"][0]; leit("Leitung_Kamera_K1", [(pos[0] + 20.0, pos[1] + 10.0, pos[2] + 24.0), (pos[0] + 30.0, YBP - 34.0, D.RINGS[1] + 26.0), (pd[0], YBP - 34.0, D.RINGS[1] + 26.0), (pd[0], YBP - 34.0, ZKD - 13.0)], 2.5, "USB-2.0-Leitung geschirmt der Kamera K1")
    p3 = AN.KAM["K3"][0]; leit("Leitung_Kamera_K3", [(22.0, p3[1] + 27.0, p3[2]), (50.0, p3[1] + 26.0, D.ZB_TOP + 6.0), (78.0, p3[1] + 20.0, D.ZB_TOP + 5.0), (78.0, p3[1] + 20.0, ZB + 30.0), (40.0, YBP - 112.0, ZB + 20.0)], 2.5, "USB-2.0-Leitung geschirmt der Kamera K3: neben der Fussplatte von Turm C durch eine Tuelle in der Bodenplatte in den Sockelkanal, mit den Bettleitungen zum Schrank")
    cutp("Boden_PC_getoent", cyl((78.0, p3[1] + 20.0, D.Z_PROF0 - 1.0), (78.0, p3[1] + 20.0, D.ZB_TOP + 1.0), 5.0))
    p2k = AN.KAM["K2"][0]; q1 = W(1); ur = AN.LS_U[1]; wi = -40.0 - T_AL - T_IN - 5.0
    leit("Leitung_Kamera_K2", [(p2k[0] + 14.0, p2k[1] + 16.0, D.RINGS[0] + 30.0), tuple(wl(1, ur + 20.0, D.RINGS[0] + 30.0, wi)), (XB - 30.0, YBP - 38.0, D.RINGS[0] + 60.0), (pd[0] + 14.0, YBP - 34.0, ZKD - 13.0)], 3.0, "USB-2.0-Leitung der Kamera K2 + Leitung der Lichtleiste rechts, am Ring 570 und am Pfosten hinten rechts nach oben zur Durchfuehrung")
    q3 = W(3); ul = q3["L"] - AN.LS_U[1]
    leit("Leitung_Licht_Seite_L", [tuple(wl(3, ul - 4.0, D.RINGS[0] + 14.0, wi)), (-XB + 30.0, YBP - 38.0, D.RINGS[0] + 60.0), (-XB + 30.0, YBP - 38.0, 1340.0), (-330.0, -120.0, 1345.0), (-240.0, yq, zk)], 2.5, "Leitung der Lichtleiste links 2 x 0,75 Silikon (am Pfosten hinten links nach oben, unter der Decke zum Dachkanal)")
    leit("Leitung_Licht_Dock", [(212.0, D.Y_DH + 12.0, D.RINGS[0] - 26.0), (XS - 34.0, D.Y_DH + 12.0, D.RINGS[0] - 26.0), (XS - 33.5, -340.0, D.RINGS[0] + 40.0), (XS - 33.5, -312.5, 1100.0), (XS - 33.5, -312.5, 1120.0)], 2.5, "Leitung der Dockleiste 2 x 0,75 Silikon: am Ring 570 nach rechts, am Frontpfosten nach oben in den Seitenkanal")
    leit("Leitung_Licht_Decke", [(20.0, AN.LT_Y[1] + 4.0, ZF - T_AL - 5.0), (34.0, AN.LT_Y[1] + 14.0, ZF - 6.0), (xl, AN.LT_Y[1] + 30.0, zk)], 2.5, "Leitung der beiden Deckenleisten 2 x 0,75 Silikon: durch eine Tuelle im Deckenblech in den Dach-Laengskanal")
    # ---- mobiler Not-Halt: Einbaubuchse M12 an der rechten Schrankseite, Bedienteil mit Leitung, Brueckenstecker; Parkhalter an der Schrankseite
    pb = wl(2, u0, ZM12, w0 + 100.0); ex = -q["d"]
    A.at("Einbaubuchse_Not_Halt_mobil", "Bedienung", fuse(cyl((0, 0, -14.0), (0, 0, 0), 8.0), cyl((0, 0, 0), (0, 0, 3.0), 10.0), cyl((0, 0, 3.0), (0, 0, 12.0), 7.0)), pb, ex, EZ, col="#B8BCC2", kg=0.03,
         bez="Einbaubuchse M12, 8-polig A-kodiert, Hinterwandmontage M16 x 1,5, mit Litzen 0,5 m: Anschluss des mobilen Not-Halts (2 Oeffnerkreise + Meldekontakt) an X4", norm="Phoenix Contact SACC-DSI-M12FS-8CON-M16/0,5, Art.-Nr. 1419690", **KT)
    pp = wl(2, u0, 700.0, w0 + 75.0); Rp = frame(pp, ex, EZ)[0]                       # lokal: x nach oben, z von der Schrankseite weg
    A.add("Halter_Not_Halt_mobil", "Bedienung", fuse(box(-44, 40, -40, 40, 0.0, 3.0), box(-44, -40, -40, 40, 0.0, 44.0), box(-44, -28, -40, 40, 41.0, 44.0)), R=Rp, t=pp, bez="Parkhalter des mobilen Not-Halts (gedruckt ASA): Tasche an der rechten Schrankseite, 2 x M4 in Blindnietmuttern; im Betrieb liegt das Bedienteil am Arbeitsplatz", **DR)
    for dz in (-10.0, 25.0): scr("M4", 10, pp + ex * 3.0 + EZ * dz - q["n"] * 30.0 * (1 if dz < 0 else -1), ex)
    nh = fuse(box(-36, 36, -36, 36, 0.0, 36.0), cyl((0, 0, 36.0), (0, 0, 40.0), 15.0), cyl((0, 0, 40.0), (0, 0, 60.0), 19.0), cyl((36.0, 0, 18.0), (50.0, 0, 18.0), 7.5))
    A.add("Not_Halt_mobil", "Bedienung", nh, R=Rp, t=pp + ex * 3.5 - EZ * 3.5, col="#F2C200", kg=0.28, bez="Mobiler Not-Halt: Pilztaster D 38 rot im gelben Aufbaugehaeuse 72 x 72, 2 Oeffner zwangsoeffnend + 1 Schliesser, Schutzkragen, Anschluss M12 8-polig A-kodiert, IP65; liegt beim Einrichten am Arbeitsplatz, Parkplatz an der Schrankseite",
          norm="Schlegel SIL_QRSKUVOOIM12 (Not-Halt-Taste im Gehaeuse mit M12-Anschluss, 2 Oe + 1 S)", **KT)
    leit("Leitung_Not_Halt_mobil", [tuple(pb + ex * 12.0), tuple(pb + ex * 50.0 - EZ * 30.0), tuple(pp + ex * 50.0 + EZ * 110.0), tuple(pp + ex * 21.5 + EZ * 48.0)], 3.0, "Verbindungsleitung M12 Stecker / Buchse 8-polig A-kodiert, PUR, 5 m (im Modell aufgewickelt am Parkhalter): steckbar am Schrank, bei Bedarf abziehen")
    A.parts[-1]["laenge"] = 5000.0
    pk = wl(2, u0, ZM12 - 60.0, w0 + 100.0); A.at("Brueckenstecker_Not_Halt", "Bedienung", fuse(cyl((0, 0, 0), (0, 0, 4.0), 9.0), cyl((0, 0, 4.0), (0, 0, 38.0), 7.5)), pk, ex, EZ, col="#F2C200", kg=0.02,
         bez="Brueckenstecker M12 8-polig (gelb, unverlierbar an Kette, Parkbuchse unter der Einbaubuchse): schliesst die beiden Oeffnerkreise, wenn das Bedienteil abgezogen ist; abgezogenes Bedienteil wegschliessen (EN ISO 13850: kein unwirksamer Not-Halt in Reichweite)", norm="Katalogteil M12-Stecker 8-polig konfektionierbar, Bruecken je Oeffnerkreis nach Anschlussbild des Tasters", **KT)
    for p in A.parts:
        if p["name"].startswith(("Schraube_", "Mutter_")): p["grp"] = "Schrauben"
    print("Elektrik", len(A.parts), "Teile", round(time.time() - t0, 1), "s", flush=True)
    return A.parts, cuts
if __name__ == "__main__":
    P, C = build(); import collections; print(collections.Counter(p["grp"] for p in P)); bad = []
    for p in P:
        try: G.wk(p)
        except KeyError as e: bad.append(str(e))
    print(len(bad), "ohne Werkstoff", bad[:10]); print("Masse", round(sum(G.wk(p)[2] for p in P), 1), {g: round(sum(G.wk(p)[2] for p in P if p["grp"] == g), 2) for g in set(p["grp"] for p in P)})
