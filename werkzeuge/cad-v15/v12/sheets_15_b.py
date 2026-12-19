"""D5X-TC v15 - Zeichnungssatz Teil 2 (Blatt 9 - 16)."""
import os, json, math, re
import numpy as np
from matplotlib.patches import Polygon, Circle, Rectangle, FancyArrowPatch
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as DW, delta15 as D, g15 as G, modell15 as M, huelle15 as HU, anbau15 as AN, elek15 as EL
from .sheets_15 import Sheet, NR, TOT, c_, de, mark, opak, NOSCR
def _fr(P): return [p for p in P if p["grp"] in ("Rahmen", "Tuerme", "Verbinder")]
def blatt9(P, j):
    s = Sheet("Kameras und Beleuchtung", NR + "-09", "1 : 2 … 1 : 10", 9, TOT, "3 USB-Kameras Arducam 38 x 38 im gedruckten Gehäuse, Halter verschraubt (M5 in Nutensteine); K3 tief und waagrecht hinter dem Bett; 5 COB-Leisten auf 3 PWM-Kanälen")
    KL = [p for p in P if p["grp"] in ("Kameras", "Licht")]; FR = _fr(P); UM = FR + [p for p in P if p["grp"] in ("Bett", "Docks", "Reinigung") and "Filamentschlauch" not in p["name"]]; bx = lambda p: p["shape"].BoundingBox()
    def pfeile(V):
        for nm, (pos, ziel, txt) in AN.KAM.items():
            a, b = V.p2(np.array(pos)), V.p2(np.array(ziel)); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); s.text(a[0] + 2, a[1] + 3, nm, 4.0, bold=True, color="#C0392B")
    V = DW.view(s, 56, 215, 0.085, "top", (0, -10, 0), 430, 460, [p for p in UM if bx(p).zmax < 1200 and not (p["grp"] == "Verbinder" and bx(p).zmin > 600)] + KL, label="① von oben"); pfeile(V)
    V = DW.view(s, 140, 200, 0.08, "right", (0, -10, 620), 470, 800, UM + KL, label="② von rechts"); pfeile(V)
    p1 = np.array(AN.KAM["K1"][0]); DW.view(s, 222, 238, 0.4, R5.iso(-35, 10), p1 + np.array([0, 10, 30]), 60, 42, FR + KL + [p for p in P if p["name"].startswith(("Leitung_Kamera_K1", "Innenblech_Rueckwand", "Schraube_Anbau")) and bx(p).zmin > 900 and bx(p).ymax > 280], label="③ K1 am Ring 1080 hinten rechts (1 : 2)")
    p2 = np.array(AN.KAM["K2"][0]); DW.view(s, 284, 238, 0.5, R5.iso(-60, 20), p2 + np.array([0, 0, -20]), 52, 34, [p for p in FR + KL + [q for q in P if q["name"].startswith(("Leitung_Kamera_K2", "Clip_Licht"))] if bx(p).xmax > 150 and bx(p).zmin > 400 and bx(p).zmax < 800], label="④ K2 und Lichtleiste am Ring 570 rechts (1 : 2)")
    p3 = np.array(AN.KAM["K3"][0]); Q3 = [p for p in P if (p["grp"] in ("Bett", "Kameras", "Rahmen", "Tuerme", "Verbinder") or p["name"].startswith(("Boden_PC", "Leitung_Kamera_K3", "Kabelkanal_Sockel", "Daemmung_Boden", "Bodenblech"))) and bx(p).xmin < 45 and bx(p).xmax > -45 and bx(p).ymax > 120 and bx(p).zmax < 140]
    V = DW.view(s, 360, 232, 0.4, "right", (0, 290, 10), 120, 70, Q3, label="⑤ K3 hinter dem Bett, Schnitt bei x 0 (1 : 2,5)")
    a, b = V.p2(p3), V.p2(np.array([0.0, 150.0, 12.0])); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); mark(s, V, (0, 180, 12), "optische Achse waagrecht, 12 über der Druckfläche", -4, 16); mark(s, V, (0, p3[1] + 14, -18), "Sockel auf der Fußplatte von Turm C", 6, -16)
    LD = [p for p in P if (p["name"].startswith(("Licht_Dock", "Clip_Licht", "Dockholm", "Ring_570", "Winkel_Dockholm")) or p["grp"] == "Docks") and bx(p).ymin < -300]
    V = DW.view(s, 256, 172, 0.25, R5.iso(-25, -20), (0, -340, 540), 230, 60, LD, label="⑥ Dockleiste 420 unter dem Dockholm, von unten vorn (1 : 4)")
    LC = [p for p in P if p["name"].startswith(("Licht_Decke", "Dachholm", "Deckenblech", "Kopfrahmen", "Schlauchanker"))]
    UNTEN = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]]); V = DW.view(s, 372, 150, 0.085, UNTEN, (0, -10, 0), 430, 460, LC, label="⑦ Deckenleuchte: 2 Leisten, von unten")
    rows = [(nm, "(%.0f / %.0f / %.0f)" % tuple(pos), "(%.0f / %.0f / %.0f)" % tuple(ziel), c_(float(np.linalg.norm(np.array(ziel) - np.array(pos))), 0), de(txt)[:124]) for nm, (pos, ziel, txt) in AN.KAM.items()]
    s.table(14, 122, (9, 30, 28, 13, 160), rows, header=("Kam.", "Lage x / y / z", "blickt auf", "Abstand", "Typ und Aufgabe"), fs=2.75, rh=3.5, align=("left", "left", "left", "right", "left"))
    L = [p for p in P if p["grp"] == "Licht" and p["name"].startswith("Licht_")]; lg = lambda p: max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen); wm = lambda p: float(re.search(r"\((\d+) W/m\)", p["bez"]).group(1))
    rows = [(de(p["name"]), p["bez"].split("Kanal ")[-1], c_(lg(p), 0), c_(lg(p) / 1000.0 * wm(p), 1)) for p in L]
    s.table(14, 100, (40, 30, 16, 16), rows + [("Summe", "", c_(sum(lg(p) for p in L), 0), c_(sum(lg(p) / 1000.0 * wm(p) for p in L), 1))], header=("Lichtleiste", "Klipper-Kanal", "Länge mm", "W bei 100 %"), fs=2.9, rh=3.5, align=("left", "left", "right", "right"))
    s.note(124, 100, ["Kamerahalter v15: Fußplatte 30 x 36 x 6 auf der Innenwand, 1 x M5 durch die Innenwand in den Nutenstein der Strebe, Arm zum Kugelfuß des Gehäuses (Nick / Gier einstellen, klemmen).",
                      "K1 (Übersicht) am Ring 1080 hinten rechts, K2 (Docks / Station) am Ring 570 rechts. K3 neu: steht auf einem Sockel auf der Fußplatte von Turm C, 84 mm hinter der Bettkante (2 x M5 in Gewinde der Platte);",
                      "Blick genau nach vorn, waagrecht, Achse 12 mm über der Druckfläche – sie sieht die erste Schicht flach von der Seite (Haftung, Warping, Düsenabstand). Kein Kugelfuß: Lage fest. Näher ans Bett geht nicht (Kopf reicht hinten bis y 272).",
                      "Licht: ① Dockleiste 420 über die ganze Dockreihe (Eckprofil 45°, 10 W/m); ② je eine Leiste am Ring 570 links (190) und rechts (168, endet vor dem Fuß von K2) im flachen Profil 17 x 8, 10 W/m – weiter vorn kämen die Arme auf 6 mm heran;",
                      "③ Deckenleuchte aus 2 Leisten je rund 330 unter dem Dach-Längsholm (Profil 24 x 10, 20 W/m). COB 24 V, 4000 K, CRI ≥ 90; 3 Kanäle an A2 mit Hardware-PWM ≥ 2 kHz.",
                      "Kameras −20 … +70 °C (Arducam-Angabe) – dürfen in der 55-°C-Kammer sitzen. In der heißen Kammer Licht auf 60 … 75 % dimmen. Profile mit Clips (M4 in Nutensteine), nicht kleben.",
                      "Geprüft: Kopf, Arme und Wagen bleiben von Kameras, Haltern und Leisten frei (Blatt 14). Die Sicht ist nicht simuliert – beim Einrichten mit der ChArUco-Tafel prüfen. LED-Profilmaße sind Katalog-Annahmen."], fs=2.8, lh=3.3)
    return s
def blatt10(P, j):
    s = Sheet("Kammerheizung, Abluft, CPAP, Wärmebilanz", NR + "-10", "1 : 2 … 1 : 8", 10, TOT, "Kammer bis 55 °C (Grenze der INDX-Werkzeuge): EIN PTC-Heizlüfter 400 W an der Rückwand; Abluft mit Klappe, HEPA und Aktivkohle; Bauteilkühlung über CPAP-Gebläse")
    H_ = [p for p in P if p["grp"] in ("Kammerheizung", "Abluft", "CPAP") or p["name"].startswith(("Fuehler_Heizer", "Fuehler_Abluft", "Fuehler_Kammer", "Leitung_Kammerheizer", "Kabeldurchfuehrung_Heizer"))]; FR = _fr(P); UNTEN = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]]); bx = lambda p: p["shape"].BoundingBox()
    HZ = [p for p in H_ if p["grp"] == "Kammerheizung" or p["name"].startswith(("Fuehler_Heizer", "Leitung_Kammerheizer", "Kabeldurchfuehrung_Heizer"))]
    UG = [p for p in P if (p["grp"] in ("Bett", "Kameras") or p["name"].startswith(("Fussplatte_Turm_C", "Grundrahmen_hinten", "Bodenholm_laengs_hinten", "Bodenholm_hinten_quer", "Leitung_Kamera_K3", "Stirnblock_Grundrahmen", "Winkel_Grundrahmen_hinten", "Rollenplatte_H"))) and bx(p).ymax > 120 and bx(p).zmax < 320] + opak([p for p in P if p["name"] == "Boden_PC_getoent"], "#4A5560")
    V = DW.view(s, 66, 222, 1 / 3.0, R5.iso(-35, 22), (120, 290, 50), 150, 105, UG + HZ, label="① Kammerheizer unten an der Rückwand rechts neben Turm C (1 : 3)")
    mark(s, V, (168, 300, 134), "STEGO CSL 028, 400 W", 14, 10); mark(s, V, (60, 353, 100), "Konsole an Turm C", -6, 16); mark(s, V, (200, 353, 230), "Hitzeschild", 10, 6); mark(s, V, (0, 304, 20), "Kamera K3", -6, -16)
    SL = lambda p: bx(p).xmin < 172 and bx(p).xmax > 164 and bx(p).ymax > 215 and bx(p).zmax > -130 and bx(p).zmin < 330 and bx(p).zlen < 420
    Q2 = [dict(p, alpha=1.0, col="#D9C98A" if p["grp"] == "Daemmung" else p["col"]) for p in P if SL(p) and (p["grp"] in ("Rahmen", "Kammerheizung", "Innenwand", "Daemmung", "Waende", "Bett", "Verbinder") or p["name"].startswith("Fuehler_Heizer"))]
    V = DW.view(s, 182, 212, 0.5, "left", (168, 310, 60), 110, 96, Q2, label="② von links gesehen bei x 168: Heizer, Boden, Sockel (1 : 2)")
    mark(s, V, (168, 306, -8), "Luft von unten, 31 frei", 14, -6); mark(s, V, (168, 306, 160), "Fühler über dem Ausblas", 14, 8); mark(s, V, (168, 250, -70), "PC 5 + 80 Steinwolle + Bodenblech", 10, -14); mark(s, V, (168, 353, 150), "Hitzeschild Alu 4", -10, 14); mark(s, V, (168, 378, -70), "Grundrahmen hinten", -14, -14)
    V = DW.view(s, 296, 226, 1 / 3.0, R5.iso(150, 18), (-150, 440, 1250), 130, 110, [p for p in FR if bx(p).zmin > 900 and bx(p).ymax > 300] + [p for p in H_ if p["grp"] == "Abluft"] + [p for p in P if p["name"].startswith("Schrank_Gehaeuse")], label="③ Abluftfilter außen an der Rückwand oben (1 : 3)")
    V = DW.view(s, 376, 215, 0.3, "right", (-150, 450, 1250), 95, 160, [p for p in opak([q for q in P if q["name"] in ("Wand_AV_Rueckwand", "Innenblech_Rueckwand_2") or q["name"].startswith("Daemmung_Wand_Rueckwand")], "#D9C98A") + [q for q in H_ if q["grp"] == "Abluft" and q["name"] != "Abluft_Deckel"] + FR + [q for q in P if q["name"].startswith("Fuehler_Abluft")] if bx(p).xmin < -100 and bx(p).xmax > -200 or p["name"] in ("Abluft_Gehaeuse", "Filter_HEPA", "Filter_Aktivkohle")], label="④ Schnitt Abluft (1 : 3,3)")
    V = DW.view(s, 76, 118, 1 / 3.0, R5.iso(40, 25), (-60, 90, D.Z_FR + 15), 180, 100, [p for p in FR if bx(p).zmin > D.Z_FR - 100] + [p for p in H_ if p["grp"] == "CPAP"] + [p for p in P if p["name"].startswith(("Kabelkanal_Dach",))], label="⑤ CPAP-Gebläse im Dach neben dem Längsholm (ohne Deckel und Dämmung, 1 : 3)")
    w = j["waerme"]; rows = [(f["name"][:74], c_(f["m2"], 2), c_(f["U"], 2), c_(f["W_je_K"], 2)) for f in w["flaechen"]] + [("Luftwechsel 1,5 je h", "", "", c_(w["leckage_W_je_K"], 2)), ("Summe (v14: 20,6)", "", "", c_(w["UA_W_je_K"], 1))]
    s.table(244, 152, (98, 13, 15, 14), rows, header=("Wärmeverlust der Kammer", "m²", "U W/m²K", "W/K"), fs=2.6, rh=3.2, align=("left", "right", "right", "right"))
    q = w["quellen"]; rows = [("Bedarf für 55 °C / 50 °C bei 22 °C im Raum", f"{w['bedarf_55']} / {w['bedarf_50']} W"), ("Abwärme: Bett 100 °C / Motoren / Düse / Licht / Lüfter", f"{q['bett_100']} / {q['motoren']} / {q['duese']} / {q['licht']} / {q['motorluefter']} W"), ("ohne Heizer, Bett 100 °C / Bett 60 °C", f"{c_(w['ohne_heizer_bett100'])} / {c_(w['ohne_heizer_bett60'])} °C"),
                               ("mit Heizer (300 W bei 55 °C), Bett 100 °C", f"{c_(w['mit_heizer_bett100'])} °C → geregelt auf 55, Reserve {w['reserve_55_W']} W"), ("mit Heizer, Bett nur 60 °C", f"{c_(w['mit_heizer_bett60'])} °C"), ("Aufheizen auf 50 / 55 °C (Gerüst durchgewärmt)", f"rund {w['aufheizen_50_min']} / {w['aufheizen_55_min']} min"),
                               ("Wärmekapazität / Zeitkonstante", f"{c_(w['kapazitaet_kJ_je_K'], 0)} kJ/K / {w['tau_min']} min")]
    s.table(244, 106, (80, 60), rows, header=("Wärmebilanz", "Ergebnis"), fs=2.7, rh=3.3, align=("left", "left"))
    s.note(14, 74, ["Ein Heizer hinten, wie gewünscht. Der Panda Breath (290 x 220 x 44) passt dort nicht: zwischen Turm C und Eckpfosten sind 200 mm frei, er ist 220 breit. Nach eurer Regel deshalb ein anderes Gerät:",
                    "STEGO CSL 028 (Art. 02810.0-00): Heizlüfter mit PTC, 400 W, 230 V, H 129 x B 85 x T 111, bis 70 °C Umgebung, senkrecht (saugt unten an, bläst oben aus). Er sitzt QUER auf einer Alu-Konsole (ragt 90 mm in den Raum),",
                    "UNTEN an der Rückwand (z 5 … 134), 112 mm rechts der Mitte. In Ringhöhe 570 streifen ihn Kugelachse C und Arm C, weiter links der Kopfträger – beides in der Kollisionsprüfung gefunden. Engste Stelle jetzt 10,4 mm (Kopfträger, Düse bei x 75 / y 196 am hinteren Bettrand; gezielt nachgerechnet).",
                    f"Reicht einer? Ja, mit der Dämmung: Verlust {c_(w['UA_W_je_K'])} W/K statt 20,6 – für 55 °C braucht die Kammer {w['bedarf_55']} W, Bett (100 °C), Motoren, Düse und Licht liefern davon schon rund {q['bett_100'] + q['motoren'] + q['duese'] + q['licht'] + q['motorluefter']} W.",
                    f"Größter Einzelposten sind die Alu-Profile als Wärmebrücken ({c_(100 * w['anteil_waermebruecken'], 0)} %). Aufheizen dauert, bis das Gerüst warm ist (rund {w['aufheizen_55_min']} min bis 55 °C mit Bett); die Luft ist früher warm.",
                    "Schaltung: F2 (C10, wegen Einschaltstrom bis 15 A) → Q1 → K3 (Halbleiterrelais) → Heizer; Zweipunktregelung nach dem Kammerfühler, Grenze hart 55 °C; Fühler über dem Ausblas erkennt Lüfterausfall.",
                    "Das Gitter oben wird über 100 °C warm: der Wandschenkel der Konsole reicht 130 mm darüber als Hitzeschild vor der Innenscheibe. Leitung: Silikon 3 x 1,0 durch eine Tülle im Boden in den Sockelkanal, mit den Bettleitungen zum Schrank.",
                    "Abluft / Kühlung unverändert: Stutzen D 80 durch die Rückwand (jetzt durch Innenblech, Dämmung und Alu-Verbund), Klappe mit Servo, HEPA H13 + Aktivkohle, Lüfter 120 im Deckel.",
                    "Annahmen: Raum 22 °C; Steinwolle 0,040 W/mK; PTC bei 55 °C Ansaugluft mit 300 W angesetzt (Kennlinie prüfen); Bett gibt bei 100 °C rund 160 W ab. Nicht gemessen – nach dem Bau mit den 3 Kammerfühlern nachprüfen."], fs=2.85, lh=3.3)
    return s
def blatt11(P, j):
    s = Sheet("Schaltschrank 400 x 970 x 150 an der Rückwand", NR + "-11", "1 : 4", 11, TOT, "für diesen Stand: 3 Closed-Loop-Treiber an 48 V, Octopus Pro (A2), Octopus (A3, Filamentbox), INDX Link (A5), Intel-Mini-PC (A4), 6 Netzteile, getrennte Stromkreise")
    S_ = [p for p in P if p["grp"] in ("Schaltschrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen") or p["name"].startswith(("Fuehler_Schrank", "Schraube_Elektrik"))]
    inn = [p for p in S_ if p["name"] not in ("Schrank_Deckel", "Filterluefter", "Austrittsfilter", "Filterluefter_Gitter", "Austrittsfilter_Gitter")]
    V = DW.view(s, 96, 165, 0.2, "back", (0, 0, 615), 215, 500, inn, label="① Montageplatte von hinten, ohne Deckel (1 : 5)")
    q = G.W(2); pl = EL.PL; P3 = lambda a, b: G.wl(2, pl[0] + a, pl[2] + b, EL.PW + 40)
    for txt, a, b, li, dy in (("G3: 24 V / 25 A (Box-Heizung)", 120, 132, 1, 0), ("G1: 48 V / 12,5 A (Motoren)", 120, 212, 1, 0), ("G2: 24 V / 14,6 A (Steuerung)", 120, 270, 1, 0), ("G4: 24 V / 14,6 A (Lüfter, Licht)", 120, 310, 1, 4), ("G5: 5 V / 14 A", 300, 195, 0, -8), ("G6: 12 V / 4,2 A", 300, 240, 0, 2),
                               ("A2: Octopus Pro", 90, 395, 1, 0), ("A3: Octopus (Filamentbox)", 272, 395, 0, 0), ("U1 – U3: CL57T (Türme A, B, C)", 60, 564, 1, 0), ("A5: INDX Link", 170, 525, 0, -14), ("USB-Hub", 190, 587, 0, 16), ("A4: Mini-PC", 300, 560, 0, 0),
                               ("K1 – K3 (SSR)", 60, 715, 1, 0), ("X2, X3, X4 Klemmen", 250, 715, 0, 0), ("Q0 F0 F1 – F5 Q1 Q2 T1", 110, 850, 1, 0), ("X1 Klemmen", 290, 850, 0, 0), ("Schrankfühler", 323, 892, 0, 8), ("Verdrahtungskanal", 180, 778, 0, 0)):
        x, y = V.p2(P3(a, b)); xt = 50.0 if li else 142.0; s.ax.plot([x, xt], [y, y + dy], color="k", lw=0.25, zorder=70); s.ax.plot([x], [y], "o", ms=1.0, color="k", zorder=71); s.text(xt + (-0.8 if li else 0.8), y + dy, txt, 3.0, ha="right" if li else "left")
    DW.view(s, 215, 165, 0.2, "back", (0, 0, 615), 215, 500, S_, label="② mit Deckel: Filterlüfter unten, Austritt oben")
    DW.view(s, 330, 198, 0.11, R5.iso(150, 15), (0, 420, 700), 430, 620, [p for p in P if NOSCR(p) and p["shape"].BoundingBox().ymax > 300 and p["grp"] not in ("Waende",)], label="③ Rückseite: Schrank, Abluft, Kabelkanäle (1 : 9)")
    e = j["elektrik"]; rows = [(n["nt"], n["typ"], str(n["nenn_W"]), str(n["last_max_W"]), c_(n["auslastung"] * 100, 0) + " %", de(n["aufgabe"]).split(": ", 1)[1][:70]) for n in e["netzteile"]]
    s.table(252, 118, (8, 34, 12, 12, 11, 78), rows, header=("", "Netzteil", "Nenn W", "Last W", "Ausl.", "Aufgabe"), fs=2.6, rh=3.3, align=("left", "left", "right", "right", "right", "left"))
    s.note(14, 48, ["v15: K4 entfällt (ein Kammerheizer an K3), F2 ist C10; G4 eine Stufe größer (LRS-350-24, gleiche Bauform) für 3 Motorlüfter und die größere Beleuchtung.",
                      "Die Leitung des Kammerheizers kommt mit den Bettleitungen aus dem Sockel (Kanal außen an der Rückwand unten) durch eine der unteren Verschraubungen.",
                      "Mobiler Not-Halt: Einbaubuchse M12 (8-polig) an der rechten Schrankseite, darunter die Parkbuchse des Brückensteckers, Parkhalter für das Bedienteil an der Schrankseite (Blatt 13).",
                      "Befestigung: 4 x M8 durch die Rückwand (Distanzhülsen) in die Ringe 570 und 1080; Leitungen kommen rechts durch 6 Verschraubungen M20, Netz unten über C20.",
                      "Maße von Mini-PC und USB-Hub sind Annahmen; die Lage der Geräte ist frei von Überschneidungen geprüft, die Verdrahtung selbst ist nicht modelliert (Blatt 12)."], fs=2.9, lh=3.4)
    return s
def blatt12(P, j):
    s = Sheet("Stromkreise: Übersicht, Absicherung, Lasten", NR + "-12", "–", 12, TOT, "getrennte Kreise für Antriebe (48 V), Steuerung (24 V), Lüfter / Licht (24 V), Heizungen (230 V und 24 V); Not-Halt trennt Heizkreise und Antriebe")
    ax = s.ax
    def K(x, y, w, h, t, fc="#EEF2F7", fs=2.9): ax.add_patch(Rectangle((x, y), w, h, fc=fc, ec="k", lw=0.35, zorder=50)); [s.text(x + 1.2, y + h - 2.6 - i * 3.1, l, fs, bold=(i == 0)) for i, l in enumerate(t)]
    def Ln(pts, c="k", lw=0.5): ax.plot([p[0] for p in pts], [p[1] for p in pts], color=c, lw=lw, zorder=49)
    K(14, 236, 30, 22, ["Netz 230 V", "C20, 16 A", "Q0 Hauptschalter", "F0 FI/LS C16 30 mA"], "#FDEDEC"); y0 = 247
    Z = [("F1 B6", "K1 / K2 SSR", "Bettheizung 2 Zonen 1200 W", "#FADBD8"), ("F2 C10", "K3 SSR", "Kammerheizer PTC 400 W", "#FADBD8"), ("F3 C6", "G1 48 V 12,5 A", "Q2 → U1 U2 U3 (CL57T) → 3 x NEMA 23", "#D6EAF8"), ("F4 C6", "G2 24 V 14,6 A", "A2, A3, A5 INDX Link, 8 Einzüge", "#D5F5E3"),
         ("F4 C6", "G4 24 V 14,6 A", "CPAP, Lüfter (auch 3 Motorlüfter), 3 Lichtkanäle, Servo", "#D5F5E3"), ("F4 C6", "G5 5 V / G6 12 V", "USB-Hub, 3 Kameras / Mini-PC, Display", "#D5F5E3"), ("F5 C6", "G3 24 V 25 A", "4 Heizmodule der Trockenabteile 400 W", "#FCF3CF")]
    Ln([(44, y0), (52, y0)]); Ln([(52, 252), (52, 252 - 6 * 17 - 6)])
    for i, (f, m, l, fc) in enumerate(Z):
        y = 248 - i * 17; Ln([(52, y), (58, y)]); K(58, y - 5, 20, 10, [f], "#FFFFFF"); Ln([(78, y), (86, y)]); K(86, y - 6, 40, 12, [m] + (["über T1 (Einschaltstrom)"] if m.startswith("G") else ["über Q1 (Not-Halt)"]), fc); Ln([(126, y), (134, y)]); K(134, y - 6, 78, 12, [l], fc)
    K(14, 146, 36, 34, ["Not-Halt-Kette (2-kanalig)", "S1 Not-Halt fest (Front)", "S4 Not-Halt mobil (M12)", "   oder Brückenstecker", "S2 Türkontakt", "→ Q1: Heizkreise 230 V", "→ Q2: 48 V Antriebe", "A2 meldet an Klipper"], "#FDEDEC")
    e = j["elektrik"]; rows = [(v["kreis"], v["schutz"], v["was"][:92], str(v["mittel_W"]), str(v["max_W"]), v["hinweis"][:62]) for v in e["verbraucher"]] + [("Summe am Netz", "", "(Netzteile mit Wirkungsgrad 0,9)", str(e["netz_mittel_W"]), str(e["netz_max_W"]), f"{c_(e['strom_mittel_A'])} A im Mittel, {c_(e['strom_max_A'])} A wenn alles gleichzeitig voll läuft")]
    s.table(222, 262, (17, 20, 86, 13, 13, 0.1), [r[:5] + ("",) for r in rows], header=("Kreis", "Schutz", "Verbraucher", "Mittel W", "Max W", ""), fs=2.6, rh=3.6, align=("left", "left", "left", "right", "right", "left"))
    s.note(222, 222, [de(e["last"]), "", "A2 Octopus Pro – Belegung (Vorschlag): MOTOR 0 – 2 als STEP / DIR / ENA an U1 – U3; HE0 – HE2 → Licht (Dock, Seite, Decke) mit Hardware-PWM;",
                      "BED / HE-Ausgang → Eingänge K1 – K3 (SSR); FAN → CPAP-Regler, Abluft, Schrank, 3 Motorlüfter; Servo → Abluftklappe; T0 – T7 → Bett 1 / 2, Kammer oben / Dock / unten,",
                      "Abluft, Schrank, Motor; Endstops → 3 Türme, Lichtschranke, Schublade, Türkontakt, 3 x Alarm der Treiber. Die Pinbelegung ist an der Platine zu prüfen.",
                      "A3 Octopus (Filamentbox): 8 Einzüge (TMC2209), 4 Heizmodule über G3, 4 Abteillüfter, 4 Silikagel-Lüfter, 4 x NTC, 4 x SHT31 über I²C-Multiplexer, 8 Filamentsensoren.",
                      "A5 INDX Link: USB zum Mini-PC, Link-Kabel zum Kopf (24 V / rund 60 W).  A4 Mini-PC: USB zu A2, A3, A5 und Hub (3 Kameras), HDMI + USB zum Display.",
                      "", "Fühler: Bett Zone 1 / 2 (+ Thermosicherung 152 °C in Reihe), Kammer oben (Regelgröße), Kammer am Dock (Grenze INDX), Kammer unten, über dem Kammerheizer,",
                      "Abluft, Schaltschrank, 3 Motoren, je Trockenabteil NTC + SHT31. Endschalter je Turm oben.",
                      "", "Mobiler Not-Halt: Schlegel SIL im Gehäuse, 2 Öffner, an der M12-Buchse der Schrankseite, in Reihe mit dem festen Not-Halt. Wird er abgezogen, schließt der Brückenstecker die Kette; das abgezogene Bedienteil wegschließen (EN ISO 13850).",
                      "", "Dies ist eine Übersicht, kein normgerechter Stromlaufplan. Vor dem Bau: Stromlaufplan mit Klemmenplan zeichnen, Schutzleiter an Rahmen, Schrank und Bett, Prüfung nach",
                      "DIN VDE 0701-0702 durch eine Elektrofachkraft. Der FI Typ A passt zu den Schaltnetzteilen; die Closed-Loop-Treiber haben keinen Netzanschluss."], fs=2.8, lh=3.3)
    return s
def blatt13(P, j):
    s = Sheet("Leitungswege, Kabelkanäle, Durchführungen, Fühler", NR + "-13", "1 : 10", 13, TOT, "alle Leitungen aus dem Dach und aus dem Sockel laufen hinten rechts außen in Kanälen zum Schrank; durch die Hülle nur mit Tülle oder Verschraubung")
    KB = [p for p in P if p["grp"] == "Kabel" or p["name"].startswith(("Kabelverschraubung", "Kabelhaube", "Kabeltuelle"))]; SE = [p for p in P if p["grp"] == "Sensoren"]
    FRg = opak(_fr(P), "#D9DDE2"); KBc = opak(KB, None); [q.update(col="#C0392B") for q in KBc if q["name"].startswith(("Leitung", "Kopfleitung"))]; SEc = opak(SE, "#1E7B34")
    AB = opak([p for p in P if p["name"].startswith(("Schrank_Gehaeuse", "Abluft_Gehaeuse", "FB_Wanne", "Kammerheizer", "Motor_", "Bettplatte", "Display", "Kamera_K", "Not_Halt", "Halter_Not_Halt", "Einbaubuchse", "Brueckenstecker")) or p["grp"] == "Kopf"], "#B8C4D0")
    DW.view(s, 85, 170, 0.1, R5.iso(140, 22), (0, 60, 620), 620, 900, FRg + AB + KBc + SEc, label="① von hinten rechts")
    DW.view(s, 215, 170, 0.1, R5.iso(-40, 22), (0, -60, 620), 620, 900, FRg + AB + KBc + SEc, label="② von vorn links")
    DW.view(s, 330, 215, 0.1, "top", (0, 0, 0), 430, 470, FRg + AB + KBc + SEc, label="③ von oben")
    rows = [(de(p["name"]), c_(p.get("laenge", 0) / 1000.0, 2), c_(2 * (p["mbase"].BoundingBox().zlen if False else 0) or 0, 0) if False else "", de(p["bez"])[:112]) for p in P if "laenge" in p]
    s.table(284, 152, (36, 10, 0.1, 80), [r[:3] + (r[3][:70],) for r in rows], header=("Leitungsweg (rot)", "m", "", "Inhalt"), fs=2.4, rh=3.2, align=("left", "right", "left", "left"))
    s.note(14, 62, ["Dach: Kanal 25 x 40 längs (rechts neben dem Längsholm) und 2 Querkanäle hinter dem Querholm; Leitungen von links kreuzen unter dem Längsholm. Stamm → Durchführungsrahmen in der Rückwandscheibe (z 1275) → Kanal außen → Schrank rechts oben.",
                    "Sockel: Kanal am hinteren Längsholm; Bett, Station und Kamera K3 gehen UNTER dem hinteren Grundrahmen nach außen und im Kanal zum Schrank rechts unten. Durch Boden, Innenhaut und Decke nur mit Tüllen. Kammerheizer: durch den Boden in den Sockelkanal.",
                    "Mobiler Not-Halt: M12-Buchse an der rechten Schrankseite (z 880), Leitung 5 m, Parkhalter an der Schrankseite (z 700); Brückenstecker in der Parkbuchse darunter. Licht: Dockleiste über den Frontpfosten rechts, Seitenleisten über die Pfosten hinten, Decke direkt in den Dachkanal.",
                    "Front: Leitungen der Filamentbox, Not-Halt und Display durch 2 Verschraubungen / 1 Tülle in der Frontscheibe, innen im Kanal an der rechten Wand nach oben. Kopfleitung und CPAP-Schlauch hängen vom Anker in der Dachmitte.",
                    "Grün: Fühler, Endschalter, Lichtschranke, Türkontakte. Die Wege sind als Bündel gezeichnet und gegen Kopf, Arme und Wagen geprüft; Längen in der Stückliste sind mit Zuschlag gerechnet. Die Kopfleitung ist für eine Stellung gezeigt."], fs=2.9, lh=3.4)
    return s
def blatt14(P, j):
    s = Sheet("Prüfung mit den Körpern, Durchdringung, Tempo", NR + "-14", "–", 14, TOT, "Kollision: Druckraum, 8 Docks, Reinigungsstation gegen ALLE festen Teile im Innenraum (auch Innenwände, Heizer, Kameras, Leisten); Durchdringung aller Teile; Antriebe wie v13o")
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
                      "", "Durchdringung – was übrig bleibt, sind gewollte Sitze: Motorwelle in der Kupplung, Werkzeug im Führungsbogen, Scharnier im Türausschnitt, Tülle in der Scheibe, Gebläse im Halter, Kugelfuß im Kamerahalter.",
                      "Ein echter Rest: der Kugelfuß der Kamera K2 taucht 24 mm³ (rund 0,3 mm) in das Innenblech rechts – Kamera noch 3 mm von der Wand abrücken (Abstand zum Arm C 15,5 mm).",
                      "Nicht geprüft werden Schrauben / Nutensteine / Muttern (Bohrungen in Druckteilen und Profilen sind nicht ausgeschnitten), Dichtbänder, die Dämmung (weich, im Modell um alle Teile ausgeschnitten) und die als ruhend gezeichneten Schläuche und Leitungen.",
                      "Die Filamentbox ist in sich nicht neu geprüft (Stand v12), nur gegen alles andere.",
                      "", "Nicht gerechnet: Steifigkeit des Rahmens (Winkel, Stirnblöcke), Eigenformen der Türme, Wärmedehnung (Polycarbonat 0,065 mm je m und K, Alu 0,023), Tragfähigkeit der Konsolen der Filamentbox im Detail.",
                      "Annahmen: Massen von INDX-Kopf (300 g), Werkzeug (30 g), Kabelanteil am Kopf (150 g); Maße von Düsenwischer, Mini-PC, USB-Hub, Scharnieren, Verschlüssen, LED-Profilen, Not-Halt-Gehäuse."], fs=2.8, lh=3.3)
    return s
def _kipp(nr):
    from . import sheets_13o as S13, sheets_13o_b as SB
    SB.Sheet = lambda *a, zusatz=False, **k: Sheet(a[0].replace("ZUSATZ (Skizze)", "OPTION Kippkopf"), NR + f"-{nr}", a[2], nr, TOT, *a[5:], zusatz=True, **k)
    if "p13" not in _c: _c["p13"] = (S13.teile(), S13.J())
    return SB, _c["p13"]
_c = {}
def blatt15(P, j):
    SB, (P13, j13) = _kipp(15); s = SB.blatt7(P13, j13)
    s.note(14, 34, ["Option, nur Zeichnung (Stand v13o, Mechanik identisch zu v15) – bleibt im Hinterkopf, wird jetzt nicht verfolgt. Mehraufwand gegenüber v15: je Turm 2 Schienen HGR15 + 2 Wagen, 2 Riemen, 2 Motoren, 2 Spanner (statt je 1);",
                    "im Schrank 6 statt 3 Treiber (Platz neben U1 – U3 reicht für 3 weitere nur, wenn der USB-Hub auf den Mini-PC wandert) und G1 mit 48 V / 20 A; Firmware: Kinematik mit 6 Wagen (euer Zweig archiv-kippen)."], fs=2.9, lh=3.4)
    return s
def blatt16(P, j):
    SB, (P13, j13) = _kipp(16); return SB.blatt8(P13, j13)
