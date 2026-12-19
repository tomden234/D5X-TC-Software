"""D5X-TC v12 - Zeichnungssatz Baugruppe 5 (Kabelfuehrung, Fuehler, Bedienelemente).   D5X_VAR=v12 python3 -m v12.sheets_bg5"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, chamber12 as K, elec12 as E, spool12 as S, cable12 as C, dwg12 as D
from .dwg12 import view, PM, single

TOT = 4; NR = "D5X-12-BG5"; CA = "#E0806F"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 5: Kabelführung, Fühler, Bedienelemente, Beleuchtung", **k)
def bb(p): b = p["shape"].BoundingBox(); return b
def f1(v): return f"{v:.1f}".replace(".", ",")
def hi(P): return [dict(p, col=CA) if p["grp"].startswith(("Kabelweg", "Kopfraum", "Wanddurch")) else p for p in P]
def blatt1(P, G):
    s = Sheet("Kabelwege – Übersicht", NR + "-01", "1 : 10 / 1 : 8", 1, TOT, "unten: Kabelschacht (Bett, Bettantriebe, Kammerheizer); oben: Außenkanal und Haube in den Kopfraum")
    gr = lambda nm: [dict(p, col="#D8DBDF") for p in G if p["name"] in nm]
    # Rueckwand innen, von der Tuer gesehen
    inner = gr(("Innenblech_hinten", "Turm_C", "Deckenblech")) + [dict(p, col="#C9B28A") for p in G if p["name"].startswith(("Kammerheizer", "Kamera_K1_Erker"))] + hi([p for p in P if bb(p).ymin > 380 and bb(p).ymax < 446.5 and bb(p).zmax < 1344]) + [p for p in P if p["name"] == "Schutzschlauch_Bett"]
    V = view(s, 62, 150, 0.1, "front", (0, 0, 530), 300, (-860, 860), inner, label="Rückwand innen (von der Tür gesehen), 1 : 10")
    V.leader((104, 0), 30, 16, "Kabelschacht unten 36 x 30\nz −284 … 250", fs=3.3); V.leader((104, 220), 30, 34, "Wanddurchführung in den\nSchaltschrank (z 200 … 240)", fs=3.3); V.leader((112, 1310), 30, 4, "Haube 43 x 30\n→ Kopfraum", fs=3.3)
    V.leader((60, -235), -34, -14, "Wellschlauch NW 17\nzum Bett", fs=3.3); V.leader((-20, -282), -34, -22, "Bodenkanal\n(Heizer links)", fs=3.3); V.leader((115, 100), 30, -12, "Fühler Kammer unten", fs=3.3); V.leader((-180, 1339), -8, -30, "LED-Leiste hinten", fs=3.3)
    V.leader((190, -180), 12, -30, "Kammerheizer", fs=3.3); V.leader((150, 910), 26, 12, "Kamera K1", fs=3.3)
    # Rueckseite aussen
    H_ = K.WALL["H"]; outer = gr(("Aussenblech_hinten",)) + [dict(p, col="#C3C8CF") for p in G if p["grp"] in ("Schrank", "Abluft") and ("Gehaeuse" in p["name"] or "Deckel" in p["name"])] + hi([p for p in P if bb(p).ymin > 486])
    V = view(s, 186, 150, 0.1, PM(H_["t"], F.EZ), K.wl("H", K.HU, 530, 0), 340, (-860, 860), outer, label="Rückseite außen, 1 : 10")
    uw = lambda x: -x
    V.leader((uw(112), 1230), -30, 34, "Außenkanal 60 x 40\nSchrankdach → Wanddurchführung\nz 1285 … 1335", fs=3.3); V.leader((uw(250), 650), -14, -40, "Kabelabdeckung 24 x 6\nKamera K2", fs=3.3); V.leader((uw(0), 400), 44, -60, "Schaltschrank (BG 4c)", fs=3.3); V.leader((uw(-160), 1250), 40, 30, "Abluftfilter (BG 4c)", fs=3.3)
    # Kopfraum von oben
    top = gr(("Deckenblech",)) + [dict(p, col="#C3C8CF") for p in G if p["grp"] == "Antrieb" and bb(p).zmin > 1340] + [dict(p, col="#C9B28A") for p in G if p["name"] == "CPAP_Geblaese"] + hi([p for p in P if bb(p).zmin > 1343.5])
    V = view(s, 330, 172, 0.125, "top", (0, 10, 0), 520, 500, top, label="Kopfraum von oben (ohne Kopfplatte), 1 : 8")
    V.leader((112, 150), 40, 30, "Stammkanal 25 x 40", fs=3.3); V.leader((112, 430), 30, 22, "Deckenöffnung\nüber der Haube", fs=3.3); V.leader((300, -380), 20, -24, "zum Eckkanal\nvorn rechts", fs=3.3); V.leader((-200, -60), -30, -34, "zu A1 / A2", fs=3.3); V.leader((200, -60), 40, 20, "zu B1 / B2", fs=3.3)
    V.leader((0, 110), -50, 16, "Deckendurchführung\nKopfversorgung", fs=3.3); V.leader((-150, 250), -40, 24, "CPAP-Gebläse", fs=3.3); V.leader((-60, 300), -40, 46, "zu C2 / Gebläse", fs=3.3)
    s.note(262, 96, ["Weg unten (Kammer, heiß): nur hitzefeste Leitungen – Silikon/FEP (z. B. Ölflex Heat 180), Bett im Wellschlauch NW 17.",
                     "Weg oben: Außenkanal liegt außerhalb der Dämmung; im Kopfraum halogenfreie Verdrahtungskanäle 25 x 40.",
                     "230 V (Bett, Kammerheizer) und Kleinspannung in getrennten Bündeln; Schutzleiter an Bettplatte, Schacht,",
                     "Haube, Eckkanal und Außenkanal (Ringkabelschuh M4 an je einer Befestigungsschraube).",
                     "Alle Kanäle sitzen an Einnietmuttern in den Blechen – keine Gewinde im Blech, keine Schrauben in Kunststoff."], "Hinweise", fs=3.4, lh=3.4)
    return s
def blatt2(P, G):
    s = Sheet("Kanäle, Haube, Füllfeld vorn rechts", NR + "-02", "1 : 5 / 1 : 2 / 1 : 4", 2, TOT, "Blechteile EN AW-5754 1,5 mm gekantet (Außenkanal DC01 1,5); Befestigung M4 / M5 in Einnietmuttern")
    pt = {p["name"]: p for p in P}
    def loc_view(x, y, k, name, hu, hv, ref, lab, col="#9FB4CC"):
        return view(s, x, y, k, "top", ref, hu, hv, single(pt[name]["mbase"], col, fine=False), label=lab)
    u0, u1, d = K.SHAFT; z0, z1 = K.SH_Z
    V = loc_view(40, 160, 0.2, "Kabelschacht_unten", 40, (-275, 275), ((u0 + u1) / 2, (z0 + z1) / 2, 0), "Kabelschacht unten, 1 : 5")
    V.dim((u0, z0), (u1, z0), -6, "h", text="36"); V.dim((u0 - 10, z0), (u0 - 10, z1), -8, "v", text=f1(z1 - z0)); V.leader((u1 + 5, z1 - 20), 24, 12, "Laschen 10\n(56 gesamt)", fs=3.2)
    for (u, z) in K.SH_SCR: V.dim((u1 + 10, z0), (u1 + 10, z), 8 + 5 * (z > -100) + 5 * (z > 50) + 5 * (z > 150), "v", text=f1(z - z0)) if u > u1 else None
    V.leader((K.HU - 104, -235), 24, -10, "Ø 20,6\nBettschlauch", fs=3.2); V.leader((K.HU - 115, 100), 24, 8, "Ø 5,2 Fühler", fs=3.2); V.leader((K.SH_SCR[0][0], 0), 26, 14, "6 x Ø 4,5\n(M4, Einnietmutter)", fs=3.2)
    a, b, zh, dh = K.HOOD
    V = loc_view(118, 226, 0.5, "Haube_oben", 36, (-40, 40), ((a + b) / 2, (zh + K.Z_CE) / 2, 0), "Haube oben, 1 : 2")
    V.dim((a, zh), (b, zh), -6, "h", text=f1(b - a)); V.dim((a - 10, zh), (a - 10, K.Z_CE), -6, "v", text=f1(K.Z_CE - zh)); V.leader((K.HOOD_SCR[0][0], 1300), -8, 20, "2 x Ø 4,5", fs=3.2); V.leader((K.HU - 112, 1295), 22, -16, "Ø 5,2 Fühler", fs=3.2)
    a, b, do = K.ODUCT
    V = loc_view(118, 122, 0.2, "Aussenkanal_Rueckwand", 46, (-125, 125), ((a + b) / 2, 1225, 0), "Außenkanal, 1 : 5")
    V.dim((a, 1110), (b, 1110), -6, "h", text="60"); V.dim((a - 10, 1110), (a - 10, 1340), -7, "v", text="230"); V.leader((K.OD_SCR[0][0], 1150), -10, -16, "4 x Ø 5,5\n(M5)", fs=3.2)
    for z in (1150.0, 1300.0): V.dim((b + 10, 1110), (b + 10, z), 6 + 5 * (z > 1200), "v", text=f1(z - 1110))
    a, b = K._cu(K.CORN[0], K.CORN[1]); zc = K.CORN[2]
    V = loc_view(196, 160, 0.2, "Eckkanal_vorn_rechts", 34, (-190, 190), ((a + b) / 2, (zc + K.Z_CE) / 2, 0), "Eckkanal vorn rechts, 1 : 5")
    V.dim((a, zc), (b, zc), -6, "h", text="36"); V.dim((b, zc), (b, K.Z_CE), 7, "v", text=f1(K.Z_CE - zc))
    us = K.vx(K.CORN_SCR[0]); sg = -1 if us < a else 1
    for z in K.CORN_SCR[1]: V.dim((us, zc), (us, z), sg * (7 + 5 * (z > 1100) + 5 * (z > 1200)), "v", text=f1(z - zc))
    V.leader((K.vx(432), 1200), 20, 10, "Ø 5,2 Fühler", fs=3.2)
    # Fuellfeld vorn rechts von vorn (Aussenbleche ausgeblendet)
    fill = [dict(p, col="#D8DBDF") for p in G if p["name"] in ("Fuellblech_innen_rechts", "Innenblech_vorn_oben", "Pfosten_VR", "Ring_1080_vorn", "Holm_Spuleneinheit", "Seitenwand_R")] + [dict(p, col="#3A3A3A") for p in G if p["name"].startswith("Kabelverschraubung_M20")] \
           + [p for p in P if p["name"].startswith(("Not_Halt", "Tuerkontakt_Klappe", "Schraube_Tuerkontakt_Klappe"))] + [dict(p, col="#C9CDD2") for p in G if p["name"] in ("Pfosten_VR", "Pfosten_vorn_rechts")] + hi([p for p in P if p["name"] == "Eckkanal_vorn_rechts"])
    V = view(s, 300, 178, 0.25, "front", (450, 0, 1075), (-80, 90), (-470, 290), fill, label="Füllfeld vorn rechts von vorn (Außenbleche ausgeblendet), 1 : 4")
    V.leader((K.ESTOP[0], K.ESTOP[1]), 34, -20, "Not-Halt (Ø 22,3\nim Außenblech)", fs=3.2); V.leader((402, 935), -30, 24, "2 x M20: Leitungen der\nSpuleneinheit in den Kabelraum", fs=3.2)
    V.leader((434, 1015), 36, 16, "Durchbruch 24 x 40\nzum Eckkanal (innen)", fs=3.2); V.leader((434, 1310), 36, 10, "Durchbruch 24 x 40\nDisplayleitungen", fs=3.2); V.leader((432, 1250), 36, -12, "Eckkanal (in der Kammer)", fs=3.2)
    V.leader((512, 650), 24, 14, "Türkontakt Klappe\n(Türkontakt Tür bei z 80)", fs=3.2)
    s.note(22, 44, ["Kabelschacht, Haube und Eckkanal werden mit Hochtemperatur-Silikon gegen das Innenblech abgedichtet; alle Kanten der Durchbrüche entgratet, Kantenschutzprofil an den Blechkanten.",
                    "Bodenschlitz 28 x 20 (Ecken R ≤ 3) in der Bodenplatte unter dem Kabelschacht: 3 Wellschläuche NW 7,5 der Bettantriebe; Dämmung unter dem Boden dort ausgespart; nach der Montage mit Silikon verschließen.",
                    "Deckenflansch Ø 96 mit Silikonmanschette (Blatt 1): 4 x M4 in Einnietmuttern des Deckenblechs, Lochkreis 80 um (0 / 110)."], "Hinweise", fs=3.4, lh=3.4)
    return s
FUEHLER = [("B1", "Bettplatte (radial, r 155)", "PT1000", "A2", "Regelung Bett, 120 °C"), ("B2 / B3", "Heizmatte Zone 1 / Zone 2", "NTC 100k (in der Matte)", "A2", "Übertemperatur je Zone"),
           ("S1 / S2", "Heizmatte Zone 1 / Zone 2", "Bimetall-Öffner 150 °C", "im Heizkreis", "Hardware-Abschaltung"), ("B4", "Kammer oben (Haube hinten, z 1295)", "PT1000 M5", "A2", "Regelung Kammer"),
           ("B5", "Kammer unten (Kabelschacht, z 100)", "PT1000 M5", "A2", "Schichtung, Freigabe Druck"), ("B6", "Kammer vorn (Eckkanal, z 1200)", "PT1000 M5", "A1", "Vergleich Türseite"),
           ("B7 / B8", "Ausblas Kammerheizer links / rechts", "NTC 100k", "A1", "Übertemperatur Heizer"), ("B9", "Abluftstutzen vor dem Filter", "NTC 100k", "A1", "Filterschutz, Lüfterregelung"),
           ("B10", "Schaltschrank oben", "NTC 100k", "A3", "Schranklüfter, Abschaltung 55 °C"), ("B11", "Kopfraum (auf dem Stammkanal)", "NTC 100k", "A1", "Antriebe / Gebläse"),
           ("B12 – B14", "Antriebsmotoren A1 / B1 / C1", "NTC 100k flach", "A6 (Zusatz)", "Motortemperatur, Stromabsenkung"), ("B15 – B18", "Trockenabteile 1 – 4 (Heizmodul)", "NTC 100k", "A3", "Regelung Abteilheizung"),
           ("B19 – B22", "Trockenabteile 1 – 4", "SHT31 (Feuchte + Temp., I2C)", "A3 (2 I2C-Busse)", "Feuchte, Trocknungsende"), ("—", "8 Hotends", "im INDX-Kopf", "A5 Link Board", "Düsentemperatur (Bondtech)"),
           ("S3 / S4", "Tür / Klappe (Pfosten vorn rechts)", "Reedkontakt", "A2", "Heizung + Fahrt sperren"), ("S0", "Not-Halt (Füllfeld vorn rechts)", "2 Öffner", "Q1 + A2", "Heizkreise und 48 V trennen"),
           ("S5 – S12", "8 Einzüge der Spuleneinheit", "Mikroschalter D2F-L", "A3", "Filament vorhanden")]
LEITUNG = [("W1", "Bett: 2 Heizzonen 230 V + PE", "3 x (2 x 1,0) + PE 1,5 Silikon", "unten: Schacht → Wellschlauch NW 17"), ("W2", "Bett: PT1000, 2 NTC, 2 Bimetall", "5 x 2 x 0,25 Silikon, geschirmt", "wie W1 (eigenes Bündel)"),
           ("W3", "Kammerheizer links / rechts 230 V", "je 3 x 1,0 Silikon", "unten: Schacht (links im Bodenkanal)"), ("W4", "3 Bettantriebe: Motor + Bremse", "je 4 x 0,5 + 2 x 0,5 geschirmt", "unten: Bodenschlitz → NW 7,5"),
           ("W5", "6 Antriebsmotoren 48 V", "je 4 x 0,75 geschirmt", "oben: Außenkanal → Kopfraum"), ("W6", "Kopf: INDX Link (XT30 2+2)", "Bondtech-Kabel 2 m", "oben → Kopfversorgung"),
           ("W7", "CPAP-Gebläse 24 V + PWM", "4 x 0,5", "oben → Kopfraum"), ("W8", "Spuleneinheit: 8 Einzüge", "8 x (4 x 0,34) geschirmt", "oben → Eckkanal → Füllfeld"),
           ("W9", "Spuleneinheit: 4 Heizer, 4 Lüfter, Fühler, Schalter", "2 x 2,5 + 12 x 0,5 + 16 x 0,25", "wie W8"), ("W10", "Display: HDMI, USB, 12 V", "HDMI 2 m, USB 2 m, 2 x 0,75", "oben → Eckkanal → Front"),
           ("W11", "Not-Halt, Türkontakte", "4 x 0,5 + 2 x (2 x 0,25)", "oben → Eckkanal → Füllfeld"), ("W12", "LED-Leisten 24 V", "2 x 0,5 Silikon", "oben → Haube / Eckkanal"),
           ("W13", "Kamera K1 / K2", "CSI-Flachband 0,2 m / 1 m", "K1 direkt im Schrank, K2 Abdeckung außen"), ("W14", "Fühler Kammer, Kopfraum, Motoren", "je 2 x 0,25 Silikon", "an ihrem Kanal entlang")]
def blatt3(P, G):
    s = Sheet("Fühlerliste und Leitungsliste", NR + "-03", "–", 3, TOT, "alle Temperatur- und Sicherheitsfühler der Maschine; Board-Zuordnung als Vorschlag für Klipper")
    s.text(14, 284, "Fühler und Schalter", 5.6, bold=True)
    y = s.table(14, 279, (20, 62, 46, 30, 52), FUEHLER, header=("Kz.", "Ort", "Typ", "Anschluss", "Funktion"), fs=3.3, rh=4.6)
    s.text(232, 284, "Leitungsbündel", 5.6, bold=True)
    s.table(232, 279, (11, 56, 54, 55), LEITUNG, header=("Nr.", "Verbraucher", "Leitung", "Weg"), fs=3.3, rh=4.6)
    s.note(14, 176, ["Analoge Temperaturfühler: 18 Stück (B1 – B18). Angenommen sind je 5 Thermistor-Eingänge an Kraken, Octopus Pro und Octopus, zusammen 15 (am jeweiligen Board prüfen);",
                     "für die drei Motorfühler B12 – B14 ist deshalb ein kleiner Zusatz-Controller A6 (z. B. Raspberry Pi Pico als weiterer Klipper-MCU, 3 Analogeingänge) vorgesehen –",
                     "er ist im Schaltschrank-Modell noch nicht enthalten (Platz neben A5). Alternativ entfallen die Motorfühler.",
                     "PT1000 direkt am Thermistor-Eingang (Pull-up 4,7 kΩ) – Auflösung bei 120 °C etwa 0,5 K; für genauere Messung MAX31865-Modul.",
                     "Sicherheitskette (Hardware): Not-Halt S0 und die Bimetall-Wächter S1 / S2 wirken ohne Software – S0 lässt das Schütz Q1 abfallen (alle 230-V-Heizkreise)",
                     "und trennt die 48 V der Antriebe; S1 / S2 liegen in Reihe im jeweiligen Heizkreis der Bettzone.",
                     "Türkontakte S3 / S4 werden von der Steuerung ausgewertet (Heizung reduzieren, Fahrt anhalten) – keine sicherheitsgerichtete Verriegelung."], "Hinweise", fs=3.5, lh=3.6)
    return s
def blatt4(P, G):
    s = Sheet("Stückliste Baugruppe 5", NR + "-04", "–", 4, TOT, "Kaufteile mit Typvorschlag; mit „prüfen“ / „ANGENOMMEN“ markierte Maße am Bauteil nachmessen")
    rows = [(i + 1, len(v), k[0][:150], (k[1] or k[2])[:86], k[4][:30]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 8, 212, 112, 50), rows, header=("Pos.", "St.", "Benennung", "Typ / Norm / Werkstoff", "CAD-Quelle"), fs=3.2, rh=4.9, align=("right", "right", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4]
if __name__ == "__main__":
    P = C.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    G = (F.build().parts + K.build().parts + E.build().parts + S.build().parts) if (1 in sel or 2 in sel) else []
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG5_Kabel_Fuehler_Zeichnungen.pdf" if len(sel) == TOT else "bg5_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, G).save(pdf, os.path.join(F.OUT, f"bg5_blatt{i}.png")); print("Blatt", i)
    print(fn)
