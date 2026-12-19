"""D5X-TC v12 - Zeichnungssatz Baugruppe 4c (E-Box, Abluftfilter, Heizung, CPAP, Teilewanne).   D5X_VAR=v12 python3 -m v12.sheets_bg4c"""
import os, sys
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, chamber12 as K, elec12 as E, dwg12 as D
from .dwg12 import view, PM, single, hole_marks, hole_table

TOT = 4; NR = "D5X-12-BG4c"; EZ = np.array([0, 0, 1.0])
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 4c: Schaltschrank, Abluftfilter, Kammerheizung, CPAP", **k)
def zr(p): b = p["shape"].BoundingBox(); return b.zmin, b.zmax
H_ = K.WALL["H"]
def U(a): return float(K.wl("H", E.PL[0] + a, 0, 0) @ H_["t"])          # Zeichnungs-u zu einer Plattenkoordinate a
def blatt1(P, G):
    s = Sheet("Schaltschrank – Aufbau und Geräte", NR + "-01", "1 : 4", 1, TOT, "400 x 960 x 150 an der Rückwand; Ansicht von hinten ohne Deckel; Gerätetypen in der Stückliste (Blatt 4)")
    inner = [p for p in P if p["grp"] in ("Schrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen", "Verdrahtung", "Sensoren") and p["name"] not in ("Schrank_Deckel", "Filterluefter", "Austrittsfilter", "Filterluefter_Gitter", "Austrittsfilter_Gitter") and "Kammerheizer" not in p["name"] and "Abluft" not in p["name"]]
    V = view(s, 110, 150, 0.25, PM(H_["t"], EZ), K.wl("H", E.UC, 630, 0), 215, 500, inner, label="Schaltschrank ohne Deckel, von hinten gesehen, 1 : 4")
    z0 = E.PL[2]; L = lambda a, b, t, dx, dy: V.leader((U(a), z0 + b), dx, dy, t, fs=4.0)
    for (a, b, t, dx, dy) in ((40, 850, "Q0", -30, 25), (76, 850, "F0", -16, 25), (120, 850, "F1 – F4", 0, 25), (176, 850, "Q1", 12, 25), (203, 850, "T1", 24, 25), (270, 850, "X1", 46, 16),
                              (125, 715, "K1 – K4", -64, 0), (200, 715, "X2", 60, 22), (255, 715, "X3", 62, 8), (320, 715, "X4", 54, -6), (35, 730, "Kamera K1", -46, -26), (185, 778, "Kanal 25 x 40", 82, 2),
                              (110, 560, "A1", -62, 0), (275, 590, "A4", 56, 6), (262, 528, "A5", 60, -4), (90, 400, "A2", -62, 0), (272, 400, "A3", 62, 0),
                              (120, 285, "G1", -64, 6), (120, 240, "G2", -64, 0), (120, 195, "G4", -64, -6), (120, 130, "G3", -64, -10), (300, 285, "G5", 50, 6), (300, 240, "G6", 50, 0), (81, 50, "Kabelschacht", -58, -14)): L(a, b, t, dx, dy)
    side = [p for p in P if p["grp"] in ("Schrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen", "Verdrahtung")]
    V2 = view(s, 232, 150, 0.25, PM(H_["n"], EZ), K.wl("H", E.UC, 630, E.W0 + 75), 110, 500, side, flt=lambda p: p["name"] != "Schrank_Gehaeuse", label="Seitenansicht (Gehäuse ausgeblendet)")
    w = lambda x: float(K.wl("H", E.UC, 0, x) @ H_["n"])
    V2.dim((w(E.W0), 150), (w(E.W0 + 150), 150), -8, "h", text="150"); V2.leader((w(E.PL_W + 60), 300), 34, 16, "Netzteile\nhochkant", fs=3.3)
    rows = [("230 V", "F0 FI/LS C16 / 30 mA", "gesamt", "3680 VA", "Hauptschalter Q0 davor; löst bei Überlast, Kurzschluss, Fehlerstrom aus"),
            ("230 V", "F1 B6 → Q1 → K1 / K2", "Bett Zone 1 + 2", "400 + 800 W", "Halbleiterrelais schalten im Nulldurchgang; je Zone Bimetall-Wächter 150 °C in Reihe"),
            ("230 V", "F2 B6 → Q1 → K3 / K4", "Kammerheizer li / re", "2 x 400 W", "PTC begrenzt sich selbst; Q1 trennt alle Heizkreise bei Not-Halt / Fehler der Steuerung"),
            ("230 V", "F3 C6 → T1", "Netzteile G1, G2", "ca. 700 W", "T1 begrenzt den Einschaltstrom aller Netzteile auf 23 A (sanfter Anlauf)"),
            ("230 V", "F4 C6 → T1", "Netzteile G3 … G6", "ca. 925 W", ""),
            ("48 V", "G1 / X3", "6 Delta-Motoren (Kraken)", "350 W", "eigener Kreis nur für die Antriebe der Türme"),
            ("24 V", "G2 / X3", "Boards, Bettantrieb + Bremsen, Einzüge, INDX", "350 W", "INDX über Link Board, ca. 60 W"),
            ("24 V", "G3 / X3", "4 Abteilheizungen je 100 W", "600 W", "über Octopus A3 (PWM), gestaffelt zugeschaltet"),
            ("24 V", "G4 / X3", "Lüfter, CPAP-Gebläse, Beleuchtung", "200 W", "eigener Kreis für alle Lüfter"),
            ("5 V / 12 V", "G5 / G6", "Raspberry Pi 5 / Display 13,3\"", "75 / 50 W", "")]
    s.table(275, 282, (13, 30, 60, 19), [r[:4] for r in rows], header=("Kreis", "Schutz / Quelle", "Verbraucher", "Leistung"), fs=3.3, rh=4.6)
    s.note(275, 224, ["Überlastschutz und sanfter Anlauf:", "1. FI/LS C16 begrenzt den Gesamtstrom; jeder Heiz- und Netzteilkreis hat",
                      "    einen eigenen Leitungsschutzschalter, jeder DC-Abgang eine Sicherung (X3).", "2. Einschaltstrombegrenzer T1 vor allen Netzteilen (kein Auslösen beim",
                      "    Einschalten); Heizungen schalten über Halbleiterrelais im Nulldurchgang.", "3. Lastmanagement in Klipper: Aufheizen in Stufen – erst Kammer, dann",
                      "    Bett Zone 2, Zone 1, danach die Trockenabteile im Abstand von 30 s;", "    Summe der Heizleistung auf 2400 W begrenzt (Bett + Kammer + Abteile",
                      "    wären 2400 W, dazu ca. 500 W Antriebe / Elektronik = 12,6 A an 230 V).", "4. Hardware-Wächter: Bimetall am Bett (2 x), Begrenzer in den PTC-Heizern,",
                      "    Schütz Q1 fällt ab, wenn die Steuerung nicht mehr freigibt oder der", "    Not-Halt gedrückt ist.", "",
                      "Kühlung: Filterlüfter 120 unten im Deckel, Austritt oben; Schrankfühler", "regelt den Lüfter und schaltet bei 55 °C ab. Halbleiterrelais mit eigenem", "Kühlkörper auf der Tragschiene, Boards mit Kühlkörpern auf den Treibern."], "Stromkreise", fs=3.3, lh=3.4)
    return s
def blatt2(P, G):
    s = Sheet("Schaltschrank – Montageplatte und Gehäuse", NR + "-02", "1 : 4", 2, TOT, "Montageplatte DX51D+Z 2 mm mit Bohrbild für alle Geräte; Gehäuse DC01 1,5 mm")
    pl = [p for p in P if p["name"] == "Schrank_Montageplatte"][0]["shape"]; V = view(s, 100, 150, 0.25, PM(H_["t"], EZ), K.wl("H", E.UC, 630, 0), 200, 480, single(pl, "#C9CDD2", fine=False), label="Montageplatte 370 x 920 x 2, von hinten, 1 : 4")
    H3 = sorted([(round(u - E.PL[0], 1), round(z - E.PL[2], 1), d) for (u, z, d) in E.PLATE_HOLES] + [(round(u - E.PL[0], 1), round(z - E.PL[2], 1), 5.5) for (u, z) in E.pl_holes()], key=lambda h: (-h[1], h[0]))
    hole_marks(V, H3, lambda a, b: K.wl("H", E.PL[0] + a, E.PL[2] + b, E.PL_W + 2.0), fs=2.6); hole_table(s, 196, 272, H3, cols=4, names=("a", "b"), fs=3.0, rh=2.75); s.text(196, 278, "Bohrtabelle – Ursprung: linke untere Ecke der Platte (von hinten gesehen); a nach rechts, b nach oben", 3.6, bold=True)
    V.dim((U(0), E.PL[2]), (U(370), E.PL[2]), -8, "h", text="370"); V.dim((U(0), E.PL[2]), (U(0), E.PL[3]), -8, "v", text="920")
    s.note(196, 62, ["Fenster 66 x 66 (Kameratasche K1) bei a 2 … 68 / b 697 … 763; Fenster 44 x 44 (Kabeldurchführung) bei a 59 … 103 / b 28 … 72.",
                     "Bohrungen Ø 3,4 / 2,9: Abstandsbolzen der Platinen (M3 / M2,5 von hinten); Ø 4,5: Netzteile (M4 x 6 von hinten in die seitlichen Gewinde) und Tragschienen (M4 x 8 + Mutter).",
                     "Gehäuseboden: 5 x Ø 20,5 (Kabelverschraubung M20) und Ausschnitt 46 x 31 für den Gerätestecker C20; Deckel mit 2 x Ø 116 (Filterlüfter unten, Austrittsfilter oben).",
                    "Gehäusedach: Ausschnitt 48 x 29 unter dem Außenkanal (BG 5) – Leitungen zum Kopfraum; Rückwand: Fenster 40 x 40 zum Kabelschacht in der Kammer (z 200 … 240)."], "Hinweise", fs=3.5, lh=3.4)
    return s
def blatt3(P, G):
    s = Sheet("Abluftfilter, Kammerheizer, CPAP – Lage", NR + "-03", "1 : 10", 3, TOT, "Rückseite: Schaltschrank mittig, Abluftfilter darüber, Kammerheizer innen an der Rückwand")
    ALL = P + G; V = view(s, 110, 152, 0.1, PM(H_["t"], EZ), (0, 500, 560), 560, 1000, ALL, flt=lambda p: p["shape"].BoundingBox().ymax > 300, label="Ansicht von hinten, 1 : 10")
    uw = lambda x: float(np.array([x, 0, 0]) @ H_["t"])
    V.leader((uw(0), 600), -70, 30, "Schaltschrank 400 x 960 x 150\nan Ring 500 / 1080 (4 x M8)", fs=3.5); V.leader((uw(-160), 1268), 60, 40, "Abluftfilter 300 x 300 x 140\n(HEPA H13 + Aktivkohle + Lüfter 120),\n2 x M8 in die obere Nut des Kopfrahmens", fs=3.5)
    V.leader((uw(40), 1090), -60, 60, "Deckel mit Austrittsfilter", fs=3.5); V.leader((uw(40), 260), -60, -30, "Filterlüfter 120", fs=3.5)
    V = view(s, 300, 152, 0.1, "right", (0, 300, 560), 620, 1000, ALL, flt=lambda p: p["shape"].BoundingBox().xmax > 40 or p["grp"] not in ("Rahmen", "Platten", "Tuerme"), label="Ansicht von rechts, 1 : 10")
    V.leader((540, 600), 20, 40, "Schrank 150 tief", fs=3.5); V.leader((560, 1300), 20, 30, "Filter 140 tief", fs=3.5); V.leader((410, -180), 30, -30, "Kammerheizer 2 x 400 W\ninnen, x ±190", fs=3.5); V.leader((250, 1386), 24, 30, "CPAP-Gebläse im Kopfraum", fs=3.5)
    s.note(22, 40, ["Abluft: Stutzen Ø 80 durch Innenblech, Dämmung und Außenblech der Rückwand (x −160, z 1250) in das Filtergehäuse; Luftweg Kammer → HEPA → Aktivkohle → Lüfter 120 im Deckel. NTC im Stutzen überwacht die Ablufttemperatur.",
                    "Kammerheizer: zwei PTC-Umluftheizer 230 V / 400 W innen an der Rückwand (z −250 … −110), je 4 x M4 in Einnietmuttern des Innenblechs, NTC am Ausblas. Typ und genaue Maße bei der Bestellung festlegen (Hüllkörper 130 x 140 x 50).",
                    "CPAP-Gebläse (Bauart 7040, 24 V, bürstenlos) im Kopfraum über der Decke; Schlauch 15 x 2,5 durch die Deckentülle zum Kopf (BG 5)."], "Hinweise", fs=3.5, lh=3.4)
    return s
def blatt4(P, G):
    s = Sheet("Stückliste Baugruppe 4c", NR + "-04", "–", 4, TOT, "Geräte mit Hersteller-Typ; mit „prüfen“ / „ANGENOMMEN“ markierte Maße am Bauteil nachmessen")
    rows = [(i + 1, len(v), k[0][:150], (k[1] or k[2])[:100], k[4][:26]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 284, (7, 8, 196, 134, 44), rows, header=("Pos.", "St.", "Benennung", "Typ / Norm / Maß", "CAD-Quelle"), fs=3.0, rh=3.55, align=("right", "right", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4]
if __name__ == "__main__":
    P = E.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    G = [dict(p, col="#D8DBDF") for p in F.build().parts + K.build().parts] if 3 in sel else []
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG4c_Schaltschrank_Zeichnungen.pdf" if len(sel) == TOT else "bg4c_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, G).save(pdf, os.path.join(F.OUT, f"bg4c_blatt{i}.png")); print("Blatt", i)
    print(fn)
