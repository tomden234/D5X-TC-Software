"""D5X-TC v14 - Zeichnungssatz Teil 2 (Blatt 9 - 16)."""
import os, json, math
import numpy as np
from matplotlib.patches import Polygon, Circle, Rectangle, FancyArrowPatch
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as DW, delta14 as D, g14 as G, modell14 as M, huelle14 as HU, anbau14 as AN, elek14 as EL
from .sheets_14 import Sheet, NR, TOT, c_, de, mark, opak, NOSCR
def _fr(P): return [p for p in P if p["grp"] in ("Rahmen", "Tuerme", "Verbinder")]
def blatt9(P, j):
    s = Sheet("Kameras und Beleuchtung", NR + "-09", "1 : 2 … 1 : 10", 9, TOT, "3 USB-Kameras Arducam 38 x 38 (UVC, fester M12-Fokus) im gedruckten Gehäuse; 24-V-COB-Leisten im 45°-Eckprofil auf 4 PWM-Kanälen")
    KL = [p for p in P if p["grp"] in ("Kameras", "Licht")]; FR = _fr(P); UM = FR + [p for p in P if p["grp"] in ("Bett", "Docks", "Reinigung") and "Filamentschlauch" not in p["name"]]
    V = DW.view(s, 65, 205, 0.1, "top", (0, -10, 0), 430, 460, [p for p in UM if p["shape"].BoundingBox().zmax < 1200 and not (p["grp"] == "Verbinder" and p["shape"].BoundingBox().zmin > 600)] + KL, label="① von oben")
    for nm, (pos, ziel, txt) in AN.KAM.items():
        a, b = V.p2(np.array(pos)), V.p2(np.array(ziel)); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); s.text(a[0] + 2, a[1] + 3, nm, 4.0, bold=True, color="#C0392B")
    V = DW.view(s, 165, 205, 0.1, "right", (0, -10, 620), 470, 800, UM + KL, label="② von rechts")
    for nm, (pos, ziel, txt) in AN.KAM.items():
        a, b = V.p2(np.array(pos)), V.p2(np.array(ziel)); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); s.text(a[0] + 2, a[1] + 3, nm, 4.0, bold=True, color="#C0392B")
    p1 = np.array(AN.KAM["K1"][0]); V = DW.view(s, 262, 232, 0.5, R5.iso(150, 15), p1 + np.array([0, 10, 30]), 90, 70, FR + KL + [p for p in P if p["name"].startswith(("Leitung_Kamera_K1", "Clip_Licht", "Fuehler_Kammer_oben"))], label="③ K1 unter dem Ring 1080 hinten rechts, Lichtleiste (1 : 2)")
    p2 = np.array(AN.KAM["K2"][0]); V = DW.view(s, 365, 232, 0.5, R5.iso(60, 20), p2 + np.array([0, 0, -20]), 90, 70, FR + KL + [p for p in P if p["name"].startswith(("Leitung_Kamera_K2", "Clip_Licht"))], label="④ K2 auf dem Ring 570 rechts (1 : 2)")
    p3 = np.array(AN.KAM["K3"][0]); V = DW.view(s, 262, 150, 0.5, R5.iso(30, -15), p3 + np.array([0, 0, 20]), 90, 60, FR + KL + [p for p in P if p["name"].startswith(("Leitung_Kamera_K3", "Kabelkanal_Dach"))], label="⑤ K3 unter dem Dach-Querholm, von unten gesehen (1 : 2)")
    rows = [(nm, "(%.0f / %.0f / %.0f)" % tuple(pos), "(%.0f / %.0f / %.0f)" % tuple(ziel), c_(float(np.linalg.norm(np.array(ziel) - np.array(pos))), 0), txt) for nm, (pos, ziel, txt) in AN.KAM.items()]
    s.table(14, 108, (9, 34, 30, 14, 150), rows, header=("Kam.", "Lage x / y / z", "blickt auf", "Abstand", "Typ und Aufgabe"), fs=2.9, rh=3.5, align=("left", "left", "left", "right", "left"))
    L = [p for p in P if p["grp"] == "Licht" and p["name"].startswith("Licht_")]; rows = [(de(p["name"]), p["bez"].split("Kanal ")[-1], c_(max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen), 0), c_(max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen) / 100.0, 1)) for p in L]
    s.table(14, 88, (46, 34, 16, 14), rows + [("Summe", "", c_(sum(float(r[2].replace(",", ".")) for r in rows), 0), c_(sum(float(r[3].replace(",", ".")) for r in rows), 1))], header=("Lichtleiste", "Klipper-Kanal", "Länge mm", "W bei 100 %"), fs=2.9, rh=3.5, align=("left", "left", "right", "right"))
    s.note(130, 88, ["Kameras: Platine 38 x 38 (Arducam B0201 / B0200 aus eurer Hardware-Auswahl, −20 … +70 °C) – sie dürfen deshalb in der 55-°C-Kammer sitzen. Lochbild 34 oder 32 mm am Teil messen.",
                     "Gehäuse 48 x 48 x 24 mit Blende und Kugelfuß (Nick / Gier einstellbar, klemmen), Befestigung mit Nutenstein M4 an der Innennut. Fokus mit Konterring und Lack sichern.",
                     "K3 ist die dritte Kamera (Wunsch vom 03.12.); in der Einkaufsliste stehen bisher 2 Kameras → 1 x B0201 nachtragen.",
                     "Licht: COB 24 V, 4000 K, CRI ≥ 90, 10 W/m im Eckprofil LAP-01 opal; strahlt schräg nach unten / innen, nie in eine Kamera. Zusammen 1,2 m (Bestellmenge 2 m reicht).",
                     "PWM mit Hardware-Timer ≥ 2 kHz (sonst Streifen im Kamerabild); in der heißen Kammer auf 60 … 75 % dimmen, Profile mit Clips statt Klebeband.",
                     "Leitungen: K1 und K2 am Ring / Pfosten hinten rechts zur Durchführung, K3 in den Dachkanal. USB je 2 m Verlängerung; bis zum Mini-PC im Schrank rund 2,5 … 3 m.",
                     "Geprüft: Kopf, Arme und Wagen bleiben von Kameras und Leisten frei (Blatt 14). Die Sicht ist nicht simuliert – Blickwinkel beim Einrichten mit der ChArUco-Tafel prüfen."], fs=2.9, lh=3.4)
    return s
def blatt10(P, j):
    s = Sheet("Kammerheizung, Abluft, CPAP, Wärmebilanz", NR + "-10", "1 : 3 … 1 : 8", 10, TOT, "Kammer bis 55 °C (Grenze der INDX-Werkzeuge): 2 Umluftheizer mit Filter flach unter dem Dach; Abluft mit Klappe, HEPA und Aktivkohle; Bauteilkühlung über CPAP-Gebläse")
    H_ = [p for p in P if p["grp"] in ("Kammerheizung", "Abluft", "CPAP") or p["name"].startswith(("Fuehler_Panda", "Fuehler_Abluft", "Fuehler_Kammer", "Leitung_Panda"))]; FR = _fr(P); UNTEN = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]])
    OB = [p for p in FR + [q for q in P if q["grp"] in ("Antrieb", "Kameras") or q["name"].startswith(("Kabelkanal_Dach", "Leitung_Dach", "Leitung_Motor"))] if p["shape"].BoundingBox().zmax > D.Z_FR - 110 and p["shape"].BoundingBox().zmin > 1150]
    V = DW.view(s, 62, 205, 0.125, UNTEN, (0, -10, 0), 400, 440, OB + [p for p in H_ if p["grp"] != "Abluft"], label="① Dach von unten gesehen: 2 Panda Breath, CPAP (1 : 8)")
    mark(s, V, (168, 40, D.Z_FR - 54), "Panda Breath rechts", 6, 34); mark(s, V, (-168, 40, D.Z_FR - 54), "Panda Breath links", -6, 34); mark(s, V, (0, 30, D.Z_FR - 20), "Anker: CPAP-Schlauch, Kopfleitung", 14, -30); mark(s, V, (140, -200, 1308), "Kamera K3", 16, -8)
    V = DW.view(s, 178, 222, 1 / 3.0, R5.iso(35, -22), (150, 30, D.Z_FR - 30), 170, 110, OB + H_, label="② Panda Breath rechts an 2 Traversen (von unten, 1 : 3)")
    mark(s, V, (168, -80, D.Z_FR - 4), "Traverse Alu 25 x 8", -10, 16)
    V = DW.view(s, 290, 222, 1 / 3.0, R5.iso(150, 18), (-150, 440, 1250), 130, 110, [p for p in FR if p["shape"].BoundingBox().zmin > 900 and p["shape"].BoundingBox().ymax > 300] + [p for p in H_ if p["grp"] == "Abluft"] + [p for p in P if p["name"].startswith("Schrank_Gehaeuse")], label="③ Abluftfilter außen an der Rückwand oben (1 : 3)")
    V = DW.view(s, 376, 215, 0.3, "right", (-150, 450, 1250), 95, 160, [p for p in opak([q for q in P if q["name"] in ("Wand_PC_Rueckwand",)], "#5DADE2") + [q for q in H_ if q["grp"] == "Abluft" and q["name"] != "Abluft_Deckel"] + FR + [q for q in P if q["name"].startswith("Fuehler_Abluft")] if p["shape"].BoundingBox().xmin < -100 and p["shape"].BoundingBox().xmax > -200 or p["name"] in ("Abluft_Gehaeuse", "Filter_HEPA", "Filter_Aktivkohle")], label="④ Schnitt Abluft (1 : 3,3)")
    V = DW.view(s, 180, 128, 1 / 3.0, R5.iso(40, 25), (-60, 90, D.Z_FR + 15), 180, 100, [p for p in FR if p["shape"].BoundingBox().zmin > D.Z_FR - 100] + [p for p in H_ if p["grp"] == "CPAP"] + [p for p in P if p["name"].startswith(("Kabelkanal_Dach", "Panda_Traverse_L"))], label="⑤ CPAP-Gebläse im Dach neben dem Längsholm (ohne Deckel, 1 : 3)")
    w = j["waerme"]; rows = [(f["name"][:66], c_(f["m2"], 2), c_(f["U"], 1), c_(f["W_je_K"], 1)) for f in w["flaechen"]] + [("Luftwechsel 2 je h", "", "", c_(w["leckage_W_je_K"], 1)), ("Summe", "", "", c_(w["UA_W_je_K"], 1))]
    s.table(254, 150, (88, 14, 16, 16), rows, header=("Wärmeverlust der Kammer", "m²", "U W/m²K", "W/K"), fs=2.8, rh=3.4, align=("left", "right", "right", "right"))
    q = w["quellen"]; rows = [("Bedarf für 55 °C / 50 °C bei 22 °C im Raum", f"{w['bedarf_55']} / {w['bedarf_50']} W"), ("Abwärme: Bett 100 °C / Motoren / Düse / Licht", f"{q['bett_100']} / {q['motoren']} / {q['duese']} / {q['licht']} W"), ("ohne Heizer (Bett 100 °C)", f"{c_(w['ohne_heizer'])} °C"),
                               ("mit 1 Panda Breath (300 W)", f"{c_(w['ein_panda'])} °C"), ("mit 2 Panda Breath (600 W)", f"{c_(w['zwei_panda'])} °C → geregelt auf 55, Reserve {w['reserve_55']} W"), ("mit 2 Panda Breath, Bett nur 60 °C", f"{c_(w['zwei_panda_bett60'])} °C"),
                               ("Aufheizen auf 50 / 55 °C (durchgewärmt)", f"rund {w['aufheizen_50_min']} / {w['aufheizen_55_min']} min"), ("Option Innenscheiben (2. Scheibe mit Luftschicht)", f"Bedarf {w['option_innenscheibe']['bedarf_55']} W; 1 Panda reicht")]
    s.table(254, 112, (76, 62), rows, header=("Wärmebilanz", "Ergebnis"), fs=2.8, rh=3.4, align=("left", "left"))
    s.note(14, 84, ["Ergebnis: Mit einfachen Polycarbonat-Scheiben verliert die Kammer rund 20 W je Kelvin – 1 Panda Breath reicht NICHT für 55 °C (rund 48 °C mit Bett auf 100 °C).",
                    "Deshalb 2 Geräte (je 300 W PTC, 330 W Aufnahme, 230 V). Sie laufen auf Maximum; die Steuerung schaltet sie über K3 / K4 nach dem Kammerfühler (Grenze hart 55 °C).",
                    "Lage: flach unter dem Dach (z 1309 … 1353), links und rechts der Mitte, an je 2 Alu-Traversen. Am Boden an den Wänden geht es nicht – dort streifen Kopfplatte und Arme",
                    "bei tiefen Lagen am Rand (in der Prüfung gefunden). Über z 1310 fährt nichts außer an den Türmen. Die Lüfter blasen nach unten; die Geräte saugen die warme Luft oben an.",
                    "Nachteil: Die Wärme entsteht oben – die Kammer schichtet stärker als mit Heizern am Boden. Fühler oben / am Dock / unten zeigen das; notfalls Umluft über das CPAP-Gebläse.",
                    "Außenmaß 290 x 220 x 44 ist ANGENOMMEN (BIQU nennt 44 Dicke für V1.1; Breite / Höhe aus der Verpackung 331 x 261 geschätzt) – Traversen und Bohrbild nach dem Teil anpassen.",
                    "Der Panda Breath hat eigenes WLAN / MQTT; Klipper steuert ihn heute nur von Hand – das Schalten über Halbleiterrelais ist die sichere Lösung, bis BIQU die Automatik liefert.",
                    "Abluft / Kühlung: Stutzen D 80 durch die Rückwandscheibe, Klappe mit Servo (zu beim Heizen), HEPA H13 + Aktivkohle 148 x 280 x 40, Lüfter 120 x 25 (24 V) im Deckel.",
                    "Annahmen der Rechnung: Raum 22 °C, PC 0,20 W/mK, Wärmeübergang innen 0,10 / außen 0,13 m²K/W, Bett gibt bei 100 °C rund 160 W an die Kammer. Nicht gemessen."], fs=2.9, lh=3.4)
    return s
def blatt11(P, j):
    s = Sheet("Schaltschrank 400 x 970 x 150 an der Rückwand", NR + "-11", "1 : 4", 11, TOT, "für diesen Stand: 3 Closed-Loop-Treiber an 48 V, Octopus Pro (A2), Octopus (A3, Filamentbox), INDX Link (A5), Intel-Mini-PC (A4), 6 Netzteile, getrennte Stromkreise")
    S_ = [p for p in P if p["grp"] in ("Schaltschrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen") or p["name"].startswith(("Fuehler_Schrank", "Schraube_Elektrik"))]
    inn = [p for p in S_ if p["name"] not in ("Schrank_Deckel", "Filterluefter", "Austrittsfilter", "Filterluefter_Gitter", "Austrittsfilter_Gitter")]
    V = DW.view(s, 96, 165, 0.2, "back", (0, 0, 615), 215, 500, inn, label="① Montageplatte von hinten, ohne Deckel (1 : 5)")
    q = G.W(2); pl = EL.PL; P3 = lambda a, b: G.wl(2, pl[0] + a, pl[2] + b, EL.PW + 40)
    for txt, a, b, li, dy in (("G3: 24 V / 25 A (Box-Heizung)", 120, 132, 1, 0), ("G1: 48 V / 12,5 A (Motoren)", 120, 212, 1, 0), ("G2: 24 V / 14,6 A (Steuerung)", 120, 270, 1, 0), ("G4: 24 V / 8,8 A (Lüfter, Licht)", 120, 310, 1, 4), ("G5: 5 V / 14 A", 300, 195, 0, -8), ("G6: 12 V / 4,2 A", 300, 240, 0, 2),
                               ("A2: Octopus Pro", 90, 395, 1, 0), ("A3: Octopus (Filamentbox)", 272, 395, 0, 0), ("U1 – U3: CL57T (Türme A, B, C)", 60, 564, 1, 0), ("A5: INDX Link", 170, 525, 0, -14), ("USB-Hub", 190, 587, 0, 16), ("A4: Mini-PC", 300, 560, 0, 0),
                               ("K1 – K4 (SSR)", 60, 715, 1, 0), ("X2, X3, X4 Klemmen", 250, 715, 0, 0), ("Q0 F0 F1 – F5 Q1 Q2 T1", 110, 850, 1, 0), ("X1 Klemmen", 290, 850, 0, 0), ("Schrankfühler", 323, 892, 0, 8), ("Verdrahtungskanal", 180, 778, 0, 0)):
        x, y = V.p2(P3(a, b)); xt = 50.0 if li else 142.0; s.ax.plot([x, xt], [y, y + dy], color="k", lw=0.25, zorder=70); s.ax.plot([x], [y], "o", ms=1.0, color="k", zorder=71); s.text(xt + (-0.8 if li else 0.8), y + dy, txt, 3.0, ha="right" if li else "left")
    DW.view(s, 215, 165, 0.2, "back", (0, 0, 615), 215, 500, S_, label="② mit Deckel: Filterlüfter unten, Austritt oben")
    DW.view(s, 330, 198, 0.11, R5.iso(150, 15), (0, 420, 700), 430, 620, [p for p in P if NOSCR(p) and p["shape"].BoundingBox().ymax > 300 and p["grp"] not in ("Waende",)], label="③ Rückseite: Schrank, Abluft, Kabelkanäle (1 : 9)")
    e = j["elektrik"]; rows = [(n["nt"], n["typ"], str(n["nenn_W"]), str(n["last_max_W"]), c_(n["auslastung"] * 100, 0) + " %", de(n["aufgabe"]).split(": ", 1)[1][:70]) for n in e["netzteile"]]
    s.table(252, 118, (8, 34, 12, 12, 11, 78), rows, header=("", "Netzteil", "Nenn W", "Last W", "Ausl.", "Aufgabe"), fs=2.6, rh=3.3, align=("left", "left", "right", "right", "right", "left"))
    s.note(14, 48, ["Gegenüber v12: Kraken (6 Achsen) entfällt – 3 externe Closed-Loop-Treiber CL57T bekommen STEP / DIR / ENA von A2; ihre Alarm-Ausgänge gehen auf X4 / A2.",
                      "G1 ist jetzt 48 V / 12,5 A (3 x NEMA 23, 2,0 Nm). Rechner: Intel-Mini-PC statt Raspberry Pi (eure Entscheidung R1-F2), Speisung 12 V aus G6 – bei stärkerem Rechner eigenes Netzteil.",
                      "Kammerheizer hängen an 230 V über K3 / K4 (statt 2 x 400 W in v12 jetzt 2 x Panda Breath). 4 Lichtkanäle, CPAP, Lüfter an G4; Heizungen der Trockenabteile allein an G3.",
                      "Befestigung: 4 x M8 durch die Rückwandscheibe (Distanzhülsen) in die Ringe 570 und 1080; Leitungen kommen rechts durch 6 Verschraubungen M20, Netz unten über C20.",
                      "Maße von Mini-PC und USB-Hub sind Annahmen; die Lage der Geräte ist frei von Überschneidungen geprüft, die Verdrahtung selbst ist nicht modelliert (Blatt 12)."], fs=2.9, lh=3.4)
    return s
def blatt12(P, j):
    s = Sheet("Stromkreise: Übersicht, Absicherung, Lasten", NR + "-12", "–", 12, TOT, "getrennte Kreise für Antriebe (48 V), Steuerung (24 V), Lüfter / Licht (24 V), Heizungen (230 V und 24 V); Not-Halt trennt Heizkreise und Antriebe")
    ax = s.ax
    def K(x, y, w, h, t, fc="#EEF2F7", fs=2.9): ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec="k", lw=0.35, zorder=50)); [s.text(x + 1.2, y + h - 2.6 - i * 3.1, l, fs, bold=(i == 0)) for i, l in enumerate(t)]
    def Ln(pts, c="k", lw=0.5): ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, zorder=49)
    K(14, 236, 30, 22, ["Netz 230 V", "C20, 16 A", "Q0 Hauptschalter", "F0 FI/LS C16 30 mA"], "#FDEDEC"); y0 = 247
    Z = [("F1 B6", "K1 / K2 SSR", "Bettheizung 2 Zonen 1200 W", "#FADBD8"), ("F2 B6", "K3 / K4 SSR", "2 x Panda Breath 660 W", "#FADBD8"), ("F3 C6", "G1 48 V 12,5 A", "Q2 → U1 U2 U3 (CL57T) → 3 x NEMA 23", "#D6EAF8"), ("F4 C6", "G2 24 V 14,6 A", "A2, A3, A5 INDX Link, 8 Einzüge", "#D5F5E3"),
         ("F4 C6", "G4 24 V 8,8 A", "CPAP, Lüfter, 4 Lichtkanäle, Servo", "#D5F5E3"), ("F4 C6", "G5 5 V / G6 12 V", "USB-Hub, 3 Kameras / Mini-PC, Display", "#D5F5E3"), ("F5 C6", "G3 24 V 25 A", "4 Heizmodule der Trockenabteile 400 W", "#FCF3CF")]
    Ln([(44, y0), (52, y0)]); Ln([(52, 252), (52, 252 - 6 * 17 - 6)])
    for i, (f, m, l, fc) in enumerate(Z):
        y = 248 - i * 17; Ln([(52, y), (58, y)]); K(58, y - 5, 20, 10, [f], "#FFFFFF"); Ln([(78, y), (86, y)]); K(86, y - 6, 40, 12, [m] + (["über T1 (Einschaltstrom)"] if m.startswith("G") else ["über Q1 (Not-Halt)"]), fc); Ln([(126, y), (134, y)]); K(134, y - 6, 78, 12, [l], fc)
    K(14, 150, 30, 30, ["Not-Halt-Kette", "S1 Not-Halt (Front)", "S2 / S3 Türkontakte", "→ Q1: Heizkreise 230 V", "→ Q2: 48 V Antriebe", "A2 meldet an Klipper"], "#FDEDEC")
    e = j["elektrik"]; rows = [(v["kreis"], v["schutz"], v["was"][:92], str(v["mittel_W"]), str(v["max_W"]), v["hinweis"][:62]) for v in e["verbraucher"]] + [("Summe am Netz", "", "(Netzteile mit Wirkungsgrad 0,9)", str(e["netz_mittel_W"]), str(e["netz_max_W"]), f"{c_(e['strom_mittel_A'])} A im Mittel, {c_(e['strom_max_A'])} A wenn alles gleichzeitig voll läuft")]
    s.table(222, 262, (17, 20, 86, 13, 13, 0.1), [r[:5] + ("",) for r in rows], header=("Kreis", "Schutz", "Verbraucher", "Mittel W", "Max W", ""), fs=2.6, rh=3.6, align=("left", "left", "left", "right", "right", "left"))
    s.note(222, 222, [de(e["last"]), "", "A2 Octopus Pro – Belegung (Vorschlag): MOTOR 0 – 2 als STEP / DIR / ENA an U1 – U3; HE0 – HE3 → Licht (Kammer, Station, K1, K2) mit Hardware-PWM;",
                      "BED / HE-Ausgang → Eingänge K1 – K4 (SSR); FAN → CPAP-Regler, Abluft, Schrank; Servo → Abluftklappe; T0 – T7 → Bett 1 / 2, Kammer oben / Dock / unten,",
                      "Abluft, Schrank, Motor; Endstops → 3 Türme, Lichtschranke, Schublade, 2 Türkontakte, 3 x Alarm der Treiber. Die Pinbelegung ist an der Platine zu prüfen.",
                      "A3 Octopus (Filamentbox): 8 Einzüge (TMC2209), 4 Heizmodule über G3, 4 Abteillüfter, 4 Silikagel-Lüfter, 4 x NTC, 4 x SHT31 über I²C-Multiplexer, 8 Filamentsensoren.",
                      "A5 INDX Link: USB zum Mini-PC, Link-Kabel zum Kopf (24 V / rund 60 W).  A4 Mini-PC: USB zu A2, A3, A5 und Hub (3 Kameras), HDMI + USB zum Display.",
                      "", "Fühler: Bett Zone 1 / 2 (+ Thermosicherung 152 °C in Reihe), Kammer oben (Regelgröße), Kammer am Dock (Grenze INDX), Kammer unten, über beiden Kammerheizern,",
                      "Abluft, Schaltschrank, 3 Motoren, je Trockenabteil NTC + SHT31. Endschalter je Turm oben.",
                      "", "Dies ist eine Übersicht, kein normgerechter Stromlaufplan. Vor dem Bau: Stromlaufplan mit Klemmenplan zeichnen, Schutzleiter an Rahmen, Schrank und Bett, Prüfung nach",
                      "DIN VDE 0701-0702 durch eine Elektrofachkraft. Der FI Typ A passt zu den Schaltnetzteilen; die Closed-Loop-Treiber haben keinen Netzanschluss."], fs=2.8, lh=3.3)
    return s
def blatt13(P, j):
    s = Sheet("Leitungswege, Kabelkanäle, Durchführungen, Fühler", NR + "-13", "1 : 10", 13, TOT, "alle Leitungen aus dem Dach und aus dem Sockel laufen hinten rechts außen in Kanälen zum Schrank; durch die Hülle nur mit Tülle oder Verschraubung")
    KB = [p for p in P if p["grp"] == "Kabel" or p["name"].startswith(("Kabelverschraubung", "Kabelhaube", "Kabeltuelle"))]; SE = [p for p in P if p["grp"] == "Sensoren"]
    FRg = opak(_fr(P), "#D9DDE2"); KBc = opak(KB, None); [q.update(col="#C0392B") for q in KBc if q["name"].startswith(("Leitung", "Kopfleitung"))]; SEc = opak(SE, "#1E7B34")
    AB = opak([p for p in P if p["name"].startswith(("Schrank_Gehaeuse", "Abluft_Gehaeuse", "FB_Wanne", "Panda_Breath", "Motor_", "Bettplatte", "Display", "Kamera_K")) or p["grp"] == "Kopf"], "#B8C4D0")
    DW.view(s, 85, 170, 0.1, R5.iso(140, 22), (0, 60, 620), 620, 900, FRg + AB + KBc + SEc, label="① von hinten rechts")
    DW.view(s, 215, 170, 0.1, R5.iso(-40, 22), (0, -60, 620), 620, 900, FRg + AB + KBc + SEc, label="② von vorn links")
    DW.view(s, 330, 215, 0.1, "top", (0, 0, 0), 430, 470, FRg + AB + KBc + SEc, label="③ von oben")
    rows = [(de(p["name"]), c_(p.get("laenge", 0) / 1000.0, 2), c_(2 * (p["mbase"].BoundingBox().zlen if False else 0) or 0, 0) if False else "", de(p["bez"])[:112]) for p in P if "laenge" in p]
    s.table(284, 152, (36, 10, 0.1, 80), [r[:3] + (r[3][:70],) for r in rows], header=("Leitungsweg (rot)", "m", "", "Inhalt"), fs=2.4, rh=3.2, align=("left", "right", "left", "left"))
    s.note(14, 62, ["Dach: Kanal 25 x 40 längs (rechts neben dem Längsholm) und 2 Querkanäle hinter dem Querholm; Leitungen von links kreuzen unter dem Längsholm. Stamm → Durchführungsrahmen in der Rückwandscheibe (z 1275) → Kanal außen → Schrank rechts oben.",
                    "Sockel: Kanal am hinteren Längsholm; Bett, Kammerheizer, Station gehen UNTER dem hinteren Grundrahmen nach außen und im Kanal zum Schrank rechts unten. Durch den Boden nur mit Tüllen.",
                    "Front: Leitungen der Filamentbox, Not-Halt und Display durch 2 Verschraubungen / 1 Tülle in der Frontscheibe, innen im Kanal an der rechten Wand nach oben. Kopfleitung und CPAP-Schlauch hängen vom Anker in der Dachmitte.",
                    "Grün: Fühler, Endschalter, Lichtschranke, Türkontakte. Die Wege sind als Bündel gezeichnet und gegen Kopf, Arme und Wagen geprüft; Längen in der Stückliste sind mit Zuschlag gerechnet. Die Kopfleitung ist für eine Stellung gezeigt."], fs=2.9, lh=3.4)
    return s
def blatt14(P, j):
    s = Sheet("Prüfung mit den Körpern, Durchdringung, Tempo", NR + "-14", "–", 14, TOT, "Kollision: Druckraum, 8 Docks (Weg in Schritten von 6,5), Reinigungsstation gegen ALLE festen Teile im Innenraum; Durchdringung aller Teile; Auslegung der Antriebe wie v13o")
    pr = j.get("pruefung", {}); info = j.get("pruefung_info", {}); rows = []
    for art, nm in (("druck", "Druckraum"), ("dock", "Docks"), ("station", "Station")):
        for k_, r in sorted(pr.get(art, {}).items(), key=lambda kv: kv[1]["min"])[:(13 if art == "druck" else 8 if art == "dock" else 4)]: rows.append((nm, de(k_.replace("->", "→").replace(" (bewegt)", "")).replace("Achsabstand - 21", "Achsen")[:58], c_(r["min"], 1), str(r["kontakt"]), de(r["bei"])[:76]))
    s.table(14, 262, (16, 78, 11, 13, 104), rows, header=("Bereich", "Paarung (bewegt → fest)", "mm", "Kontakte", "engste Stelle"), fs=2.55, rh=3.05, align=("left", "left", "right", "right", "left"))
    nk = sum(r["kontakt"] for a in pr.values() for r in a.values())
    s.text(14, 267, f"Kollisionsprüfung: {info.get('lagen', '–')} Lagen, {info.get('abstaende', '–')} Körperabstände gerechnet, {'kein Kontakt' if nk == 0 else str(nk) + ' KONTAKTE'}", 3.4, bold=True)
    du = j.get("durch", {}); tr = du.get("treffer", []); rows = [(de(t["a"])[:44], de(t["b"])[:44], c_(t["mm3"], 0)) for t in tr[:16]]
    s.table(244, 262, (62, 62, 16), rows or [("–", "–", "0")], header=("Durchdringung: Teil", "mit Teil", "mm³"), fs=2.55, rh=3.05, align=("left", "left", "right"))
    s.text(244, 267, f"Durchdringung: {du.get('teile', '–')} Teile, {du.get('paare', '–')} Paare, {len(tr)} mit gemeinsamem Volumen (alles Sitze / Passungen, siehe Text)", 3.2, bold=True)
    d = j["dyn"]; rows = []
    for r in d["motoren"]:
        nm = r["motor"].replace(" - nur zum Vergleich", "")
        for zn in ("Mitte (R 105)", "R 175", "ganz (R 210)"): rows.append((nm[:46] if zn.startswith("Mitte") else "", zn, c_(r[f"a_max {zn}"] / 1000.0, 0), *[("–" if r[f"v {zn} a{a}"] < 1 else f"{r[f'v {zn} a{a}']:.0f}") for a in (10, 20)]))
    s.table(14, 132, (70, 22, 12, 18, 18), rows, header=("Motor an 48 V, Scheibe 22 Zähne", "Bereich", "a max", "v bei 10", "v bei 20"), fs=2.7, rh=3.3, align=("left", "left", "right", "right", "right"))
    st = d["stabkraft"]; fr = st["ruhe_N"] + 20.0 * st["je_ms2_N"]
    s.note(160, 132, [f"Bewegte Massen unverändert (Kopf {c_(d['masse_kopf_kg'], 2)} kg, Wagen {c_(d['masse_wagen_kg'], 2)} kg): a max in m/s², v in mm/s bei 10 bzw. 20 m/s² (starre Körper, Sicherheit 2).",
                      f"Stabkraft {c_(st['ruhe_N'])} N in Ruhe + {c_(st['je_ms2_N'], 2)} N je m/s² → bei 20 m/s² {c_(fr, 0)} N; Zugfeder je Armpaar-Ende mindestens {c_(0.83 * fr, 0)} N, gewählt 45 N.",
                      f"Riemen-Eigenfrequenz {c_(d['eigenfrequenz_Hz']['min'], 0)} … {c_(d['eigenfrequenz_Hz']['max'], 0)} Hz (EA 70 kN ANGENOMMEN) → Input Shaper.",
                      "Drucken begrenzt die Schmelzleistung des INDX (ANGABE rund 40 mm³/s): rund 440 mm/s bei 0,2 x 0,45; 800 … 1000 mm/s sind Verfahrtempo.",
                      "", "Durchdringung – was übrig bleibt, sind gewollte Sitze: Motorwelle in der Kupplung, Werkzeug im Führungsbogen, Scharnier im Türausschnitt, Tülle in der Scheibe, Gebläse im Halter.",
                      "Nicht geprüft werden Schrauben / Nutensteine / Muttern (Bohrungen in Druckteilen und Profilen sind nicht ausgeschnitten), Dichtbänder und die als ruhend gezeichneten Schläuche und Leitungen.",
                      "Die Filamentbox ist in sich nicht neu geprüft (Stand v12), nur gegen alles andere.",
                      "", "Nicht gerechnet: Steifigkeit des Rahmens mit gedruckten Knoten, Eigenformen der Türme, Wärmedehnung (Polycarbonat 0,065 mm je m und K, Alu 0,023), Tragfähigkeit der Konsolen der Filamentbox im Detail.",
                      "Annahmen: Massen von INDX-Kopf (300 g), Werkzeug (30 g), Kabelanteil am Kopf (150 g); Maße von Panda Breath, Düsenwischer, Mini-PC, USB-Hub, Scharnieren."], fs=2.8, lh=3.3)
    return s
def _kipp(nr):
    from . import sheets_13o as S13, sheets_13o_b as SB
    SB.Sheet = lambda *a, zusatz=False, **k: Sheet(a[0].replace("ZUSATZ (Skizze)", "OPTION Kippkopf"), NR + f"-{nr}", a[2], nr, TOT, *a[5:], zusatz=True, **k)
    if "p13" not in _c: _c["p13"] = (S13.teile(), S13.J())
    return SB, _c["p13"]
_c = {}
def blatt15(P, j):
    SB, (P13, j13) = _kipp(15); s = SB.blatt7(P13, j13)
    s.note(14, 34, ["Option, nur Zeichnung (Stand v13o, Mechanik identisch zu v14). Mehraufwand gegenüber v14: je Turm 2 Schienen HGR15 + 2 Wagen, 2 Riemen, 2 Motoren, 2 Spanner (statt je 1);",
                    "im Schrank 6 statt 3 Treiber (Platz neben U1 – U3 reicht für 3 weitere nur, wenn der USB-Hub auf den Mini-PC wandert) und G1 mit 48 V / 20 A; Firmware: Kinematik mit 6 Wagen (euer Zweig archiv-kippen)."], fs=2.9, lh=3.4)
    return s
def blatt16(P, j):
    SB, (P13, j13) = _kipp(16); return SB.blatt8(P13, j13)
