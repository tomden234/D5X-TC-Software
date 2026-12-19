import re
fn = "/home/claude/w/v12/sheets_15_b.py"; t = open(fn).read()
def rep(a, b, n=1):
    global t
    assert a in t, a[:90]; t = t.replace(a, b, n)
def fun(name, src):
    global t
    i = t.index(f"def {name}("); j = t.index("\ndef ", i + 5); t = t[:i] + src.strip("\n") + t[j:]
rep("import os, json, math\n", "import os, json, math, re\n")
fun("blatt9", r'''
def blatt9(P, j):
    s = Sheet("Kameras und Beleuchtung", NR + "-09", "1 : 2 … 1 : 10", 9, TOT, "3 USB-Kameras Arducam 38 x 38 im gedruckten Gehäuse, Halter verschraubt (M5 in Nutensteine); K3 tief und waagrecht hinter dem Bett; 5 COB-Leisten auf 3 PWM-Kanälen")
    KL = [p for p in P if p["grp"] in ("Kameras", "Licht")]; FR = _fr(P); UM = FR + [p for p in P if p["grp"] in ("Bett", "Docks", "Reinigung") and "Filamentschlauch" not in p["name"]]; bx = lambda p: p["shape"].BoundingBox()
    def pfeile(V):
        for nm, (pos, ziel, txt) in AN.KAM.items():
            a, b = V.p2(np.array(pos)), V.p2(np.array(ziel)); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); s.text(a[0] + 2, a[1] + 3, nm, 4.0, bold=True, color="#C0392B")
    V = DW.view(s, 58, 215, 0.09, "top", (0, -10, 0), 430, 460, [p for p in UM if bx(p).zmax < 1200 and not (p["grp"] == "Verbinder" and bx(p).zmin > 600)] + KL, label="① von oben"); pfeile(V)
    V = DW.view(s, 140, 205, 0.09, "right", (0, -10, 620), 470, 800, UM + KL, label="② von rechts"); pfeile(V)
    p1 = np.array(AN.KAM["K1"][0]); DW.view(s, 222, 236, 0.5, R5.iso(-150, 15), p1 + np.array([0, 10, 30]), 90, 66, FR + KL + [p for p in P if p["name"].startswith(("Leitung_Kamera_K1", "Innenblech_Rueckwand", "Schraube_Anbau")) and bx(p).zmin > 900 and bx(p).ymax > 280], label="③ K1 am Ring 1080 hinten rechts (1 : 2)")
    p2 = np.array(AN.KAM["K2"][0]); DW.view(s, 300, 236, 0.5, R5.iso(-60, 20), p2 + np.array([0, 0, -20]), 90, 66, [p for p in FR + KL + [q for q in P if q["name"].startswith(("Leitung_Kamera_K2", "Clip_Licht"))] if bx(p).xmax > 150 and bx(p).zmin > 400 and bx(p).zmax < 800], label="④ K2 und Lichtleiste am Ring 570 rechts (1 : 2)")
    p3 = np.array(AN.KAM["K3"][0]); Q3 = [p for p in P if (p["grp"] in ("Bett", "Kameras", "Rahmen", "Tuerme", "Verbinder") or p["name"].startswith(("Boden_PC", "Leitung_Kamera_K3", "Kabelkanal_Sockel", "Daemmung_Boden", "Bodenblech"))) and bx(p).xmin < 45 and bx(p).xmax > -45 and bx(p).ymax > 120 and bx(p).zmax < 140]
    V = DW.view(s, 370, 236, 0.4, "right", (0, 280, 0), 250, 150, Q3, label="⑤ K3 hinter dem Bett, Schnitt bei x 0 (1 : 2,5)")
    a, b = V.p2(p3), V.p2(np.array([0.0, 150.0, 12.0])); s.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="->", mutation_scale=5, lw=0.5, color="#C0392B", zorder=80)); mark(s, V, (0, 180, 12), "optische Achse waagrecht, 12 über der Druckfläche", -4, 16); mark(s, V, (0, p3[1] + 14, -18), "Sockel, 2 x M5 in den Längsholm", 6, -16)
    LD = [p for p in P if (p["name"].startswith(("Licht_Dock", "Clip_Licht", "Dockholm", "Ring_570", "Winkel_Dockholm")) or p["grp"] == "Docks") and bx(p).ymin < -300]
    V = DW.view(s, 250, 168, 0.25, R5.iso(-25, -20), (0, -340, 540), 470, 130, LD, label="⑥ Dockleiste 420 unter dem Dockholm, von unten vorn (1 : 4)")
    LC = [p for p in P if p["name"].startswith(("Licht_Decke", "Dachholm", "Deckenblech", "Kopfrahmen", "Schlauchanker"))]
    UNTEN = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]]); V = DW.view(s, 372, 160, 0.1, UNTEN, (0, -10, 0), 430, 460, LC, label="⑦ Deckenleuchte: 2 Leisten, von unten")
    rows = [(nm, "(%.0f / %.0f / %.0f)" % tuple(pos), "(%.0f / %.0f / %.0f)" % tuple(ziel), c_(float(np.linalg.norm(np.array(ziel) - np.array(pos))), 0), txt[:124]) for nm, (pos, ziel, txt) in AN.KAM.items()]
    s.table(14, 122, (9, 30, 28, 13, 160), rows, header=("Kam.", "Lage x / y / z", "blickt auf", "Abstand", "Typ und Aufgabe"), fs=2.75, rh=3.5, align=("left", "left", "left", "right", "left"))
    L = [p for p in P if p["grp"] == "Licht" and p["name"].startswith("Licht_")]; lg = lambda p: max(p["mbase"].BoundingBox().xlen, p["mbase"].BoundingBox().ylen, p["mbase"].BoundingBox().zlen); wm = lambda p: float(re.search(r"\((\d+) W/m\)", p["bez"]).group(1))
    rows = [(de(p["name"]), p["bez"].split("Kanal ")[-1], c_(lg(p), 0), c_(lg(p) / 1000.0 * wm(p), 1)) for p in L]
    s.table(14, 100, (40, 30, 16, 16), rows + [("Summe", "", c_(sum(lg(p) for p in L), 0), c_(sum(lg(p) / 1000.0 * wm(p) for p in L), 1))], header=("Lichtleiste", "Klipper-Kanal", "Länge mm", "W bei 100 %"), fs=2.9, rh=3.5, align=("left", "left", "right", "right"))
    s.note(124, 100, ["Kamerahalter v15: Fußplatte 30 x 36 x 6 auf der Innenwand, 1 x M5 durch die Innenwand in den Nutenstein der Strebe, Arm zum Kugelfuß des Gehäuses (Nick / Gier einstellen, klemmen).",
                      "K1 (Übersicht) am Ring 1080 hinten rechts, K2 (Docks / Station) am Ring 570 rechts. K3 neu: steht auf einem Sockel auf der Bodenplatte 82 mm hinter der Bettkante, 2 x M5 durch den Boden in den Längsholm;",
                      "Blick genau nach vorn, waagrecht, Achse 12 mm über der Druckfläche – sie sieht die erste Schicht flach von der Seite (Haftung, Warping, Düsenabstand). Kein Kugelfuß: Lage fest.",
                      "Licht: ① Dockleiste 420 über die ganze Dockreihe (Eckprofil 45°, 10 W/m); ② je eine Leiste 240 am Ring 570 links und rechts (flaches Profil 17 x 8 auf der Innenwand, 10 W/m);",
                      "③ Deckenleuchte aus 2 Leisten je rund 330 unter dem Dach-Längsholm (Profil 24 x 10, 20 W/m). COB 24 V, 4000 K, CRI ≥ 90; 3 Kanäle an A2 mit Hardware-PWM ≥ 2 kHz.",
                      "Kameras −20 … +70 °C (Arducam-Angabe) – dürfen in der 55-°C-Kammer sitzen. In der heißen Kammer Licht auf 60 … 75 % dimmen. Profile mit Clips (M4 in Nutensteine), nicht kleben.",
                      "Geprüft: Kopf, Arme und Wagen bleiben von Kameras, Haltern und Leisten frei (Blatt 14). Die Sicht ist nicht simuliert – beim Einrichten mit der ChArUco-Tafel prüfen. LED-Profilmaße sind Katalog-Annahmen."], fs=2.8, lh=3.3)
    return s
''')
fun("blatt10", r'''
def blatt10(P, j):
    s = Sheet("Kammerheizung, Abluft, CPAP, Wärmebilanz", NR + "-10", "1 : 2 … 1 : 8", 10, TOT, "Kammer bis 55 °C (Grenze der INDX-Werkzeuge): EIN PTC-Heizlüfter 400 W an der Rückwand; Abluft mit Klappe, HEPA und Aktivkohle; Bauteilkühlung über CPAP-Gebläse")
    H_ = [p for p in P if p["grp"] in ("Kammerheizung", "Abluft", "CPAP") or p["name"].startswith(("Fuehler_Heizer", "Fuehler_Abluft", "Fuehler_Kammer", "Leitung_Kammerheizer", "Kabeldurchfuehrung_Heizer"))]; FR = _fr(P); UNTEN = np.array([[1.0, 0, 0], [0, -1.0, 0], [0, 0, -1.0]]); bx = lambda p: p["shape"].BoundingBox()
    HZ = [p for p in H_ if p["grp"] == "Kammerheizung" or p["name"].startswith(("Fuehler_Heizer", "Leitung_Kammerheizer", "Kabeldurchfuehrung_Heizer"))]
    Q1 = [p for p in FR if bx(p).ymax > 250 and bx(p).zmin > 380 and bx(p).zmax < 760] + HZ + opak([p for p in P if p["name"].startswith(("Innenblech_Rueckwand", "Innenscheibe_Rueckwand"))], "#C9CDD2") + [p for p in P if p["grp"] in ("Antrieb", "Wagen", "Tuerme") and bx(p).ymax > 250 and bx(p).zmin > 330 and bx(p).zmax < 760]
    V = DW.view(s, 70, 215, 1 / 3.0, R5.iso(-35, 15), (100, 330, 575), 260, 200, Q1, label="① Kammerheizer an der Rückwand rechts neben Turm C, von innen (1 : 3)")
    mark(s, V, (114, 290, 640), "STEGO CSL 028, 400 W, Ausblas oben", -30, 20); mark(s, V, (160, 350, 570), "Tragschiene TS 35 am Ring 570", 16, -22); mark(s, V, (52, 345, 620), "Kabelverschraubung → Schrank", -34, -4)
    SL = lambda p: bx(p).xmin < 118 and bx(p).xmax > 110 and bx(p).ymax > 215 and bx(p).zmax > 470 and bx(p).zmin < 700
    Q2 = [dict(p, alpha=1.0, col="#D9C98A" if p["grp"] == "Daemmung" else p["col"]) for p in P if SL(p) and (p["grp"] in ("Rahmen", "Kammerheizung", "Innenwand", "Daemmung", "Waende", "Dichtung", "Schaltschrank") or p["name"].startswith("Fuehler_Heizer"))]
    V = DW.view(s, 190, 215, 0.5, "right", (114, 330, 585), 260, 200, Q2, label="② Schnitt bei x 114: Heizer, Wandaufbau, Schrank (1 : 2)")
    mark(s, V, (114, 290, 520), "Luft von unten", -10, -14); mark(s, V, (114, 290, 670), "Fühler über dem Ausblas", -16, 8); mark(s, V, (114, 378, 660), "Steinwolle 40", 6, 16); mark(s, V, (114, 410, 520), "Schaltschrank außen", 10, -16)
    V = DW.view(s, 290, 226, 1 / 3.0, R5.iso(150, 18), (-150, 440, 1250), 130, 110, [p for p in FR if bx(p).zmin > 900 and bx(p).ymax > 300] + [p for p in H_ if p["grp"] == "Abluft"] + [p for p in P if p["name"].startswith("Schrank_Gehaeuse")], label="③ Abluftfilter außen an der Rückwand oben (1 : 3)")
    V = DW.view(s, 376, 215, 0.3, "right", (-150, 450, 1250), 95, 160, [p for p in opak([q for q in P if q["name"] in ("Wand_AV_Rueckwand", "Innenblech_Rueckwand_2") or q["name"].startswith("Daemmung_Wand_Rueckwand")], "#D9C98A") + [q for q in H_ if q["grp"] == "Abluft" and q["name"] != "Abluft_Deckel"] + FR + [q for q in P if q["name"].startswith("Fuehler_Abluft")] if bx(p).xmin < -100 and bx(p).xmax > -200 or p["name"] in ("Abluft_Gehaeuse", "Filter_HEPA", "Filter_Aktivkohle")], label="④ Schnitt Abluft (1 : 3,3)")
    V = DW.view(s, 70, 110, 1 / 3.0, R5.iso(40, 25), (-60, 90, D.Z_FR + 15), 180, 100, [p for p in FR if bx(p).zmin > D.Z_FR - 100] + [p for p in H_ if p["grp"] == "CPAP"] + [p for p in P if p["name"].startswith(("Kabelkanal_Dach",))], label="⑤ CPAP-Gebläse im Dach neben dem Längsholm (ohne Deckel und Dämmung, 1 : 3)")
    w = j["waerme"]; rows = [(f["name"][:74], c_(f["m2"], 2), c_(f["U"], 2), c_(f["W_je_K"], 2)) for f in w["flaechen"]] + [("Luftwechsel 1,5 je h", "", "", c_(w["leckage_W_je_K"], 2)), ("Summe (v14: 20,6)", "", "", c_(w["UA_W_je_K"], 1))]
    s.table(244, 152, (98, 13, 15, 14), rows, header=("Wärmeverlust der Kammer", "m²", "U W/m²K", "W/K"), fs=2.6, rh=3.2, align=("left", "right", "right", "right"))
    q = w["quellen"]; rows = [("Bedarf für 55 °C / 50 °C bei 22 °C im Raum", f"{w['bedarf_55']} / {w['bedarf_50']} W"), ("Abwärme: Bett 100 °C / Motoren / Düse / Licht / Lüfter", f"{q['bett_100']} / {q['motoren']} / {q['duese']} / {q['licht']} / {q['motorluefter']} W"), ("ohne Heizer, Bett 100 °C / Bett 60 °C", f"{c_(w['ohne_heizer_bett100'])} / {c_(w['ohne_heizer_bett60'])} °C"),
                               ("mit Heizer (300 W bei 55 °C), Bett 100 °C", f"{c_(w['mit_heizer_bett100'])} °C → geregelt auf 55, Reserve {w['reserve_55_W']} W"), ("mit Heizer, Bett nur 60 °C", f"{c_(w['mit_heizer_bett60'])} °C"), ("Aufheizen auf 50 / 55 °C (Gerüst durchgewärmt)", f"rund {w['aufheizen_50_min']} / {w['aufheizen_55_min']} min"),
                               ("Wärmekapazität / Zeitkonstante", f"{c_(w['kapazitaet_kJ_je_K'], 0)} kJ/K / {w['tau_min']} min")]
    s.table(244, 106, (80, 60), rows, header=("Wärmebilanz", "Ergebnis"), fs=2.7, rh=3.3, align=("left", "left"))
    s.note(14, 74, ["Ein Heizer hinten, wie gewünscht. Der Panda Breath (290 x 220 x 44) passt dort nicht: zwischen Turm C und Eckpfosten sind 200 mm frei, er ist 220 breit. Nach eurer Regel deshalb ein anderes Gerät:",
                    "STEGO CSL 028 (Art. 02810.0-00): Schaltschrank-Heizlüfter mit PTC, 400 W, 230 V, H 129 x B 85 x T 111, Clip auf Tragschiene 35, zugelassen bis 70 °C Umgebung, Einbau senkrecht, saugt unten an, bläst oben aus.",
                    f"Reicht einer? Ja, mit der Dämmung: Verlust {c_(w['UA_W_je_K'])} W/K statt 20,6 – für 55 °C braucht die Kammer {w['bedarf_55']} W, Bett (100 °C), Motoren, Düse und Licht liefern davon schon rund {q['bett_100'] + q['motoren'] + q['duese'] + q['licht'] + q['motorluefter']} W.",
                    f"Größter Einzelposten sind die Alu-Profile als Wärmebrücken ({c_(100 * w['anteil_waermebruecken'], 0)} %). Aufheizen dauert, bis das Gerüst warm ist (rund {w['aufheizen_55_min']} min bis 55 °C mit Bett); die Luft ist früher warm.",
                    "Schaltung: F2 (C10, wegen Einschaltstrom bis 15 A) → Q1 → K3 (Halbleiterrelais) → Heizer; Zweipunktregelung nach dem Kammerfühler, Grenze hart 55 °C; Fühler über dem Ausblas erkennt Lüfterausfall.",
                    "Das Gitter oben wird über 100 °C warm: 100 mm darüber frei halten (dort ist nur Wand). Leitung: Silikon 3 x 1,0 durch eine Kabelverschraubung in der Rückwand direkt in den Schrank.",
                    "Abluft / Kühlung unverändert: Stutzen D 80 durch die Rückwand (jetzt durch Innenblech, Dämmung und Alu-Verbund), Klappe mit Servo, HEPA H13 + Aktivkohle, Lüfter 120 im Deckel.",
                    "Annahmen: Raum 22 °C; Steinwolle 0,040 W/mK; PTC bei 55 °C Ansaugluft mit 300 W angesetzt (Kennlinie prüfen); Bett gibt bei 100 °C rund 160 W ab. Nicht gemessen – nach dem Bau mit den 3 Kammerfühlern nachprüfen."], fs=2.85, lh=3.3)
    return s
''')
# ---------------- Blatt 11
rep('("G4: 24 V / 8,8 A (Lüfter, Licht)", 120, 310, 1, 4)', '("G4: 24 V / 14,6 A (Lüfter, Licht)", 120, 310, 1, 4)')
rep('("K1 – K4 (SSR)", 60, 715, 1, 0)', '("K1 – K3 (SSR)", 60, 715, 1, 0)')
i = t.index('    s.note(14, 48, ["Gegenüber v12: Kraken'); j = t.index("    return s", i)
t = t[:i] + '''    s.note(14, 48, ["v15: K4 entfällt (ein Kammerheizer an K3), F2 ist C10; G4 eine Stufe größer (LRS-350-24, gleiche Bauform) für 3 Motorlüfter und die größere Beleuchtung.",
                      "Die Leitung des Kammerheizers kommt durch eine Kabelverschraubung M20 direkt durch die Rückwand in den Verdrahtungskanal 2 (Bohrung in Schrankrückwand und Montageplatte).",
                      "Mobiler Not-Halt: Einbaubuchse M12 (8-polig) an der rechten Schrankseite, darunter die Parkbuchse des Brückensteckers, Parkhalter für das Bedienteil an der Schrankseite (Blatt 13).",
                      "Befestigung: 4 x M8 durch die Rückwand (Distanzhülsen) in die Ringe 570 und 1080; Leitungen kommen rechts durch 6 Verschraubungen M20, Netz unten über C20.",
                      "Maße von Mini-PC und USB-Hub sind Annahmen; die Lage der Geräte ist frei von Überschneidungen geprüft, die Verdrahtung selbst ist nicht modelliert (Blatt 12)."], fs=2.9, lh=3.4)
''' + t[j:]
# ---------------- Blatt 12
rep('("F2 B6", "K3 / K4 SSR", "2 x Panda Breath 660 W", "#FADBD8")', '("F2 C10", "K3 SSR", "Kammerheizer PTC 400 W", "#FADBD8")')
rep('("F4 C6", "G4 24 V 8,8 A", "CPAP, Lüfter, 4 Lichtkanäle, Servo", "#D5F5E3")', '("F4 C6", "G4 24 V 14,6 A", "CPAP, Lüfter (auch 3 Motorlüfter), 3 Lichtkanäle, Servo", "#D5F5E3")')
rep('K(14, 150, 30, 30, ["Not-Halt-Kette", "S1 Not-Halt (Front)", "S2 / S3 Türkontakte", "→ Q1: Heizkreise 230 V", "→ Q2: 48 V Antriebe", "A2 meldet an Klipper"], "#FDEDEC")', 'K(14, 146, 36, 34, ["Not-Halt-Kette (2-kanalig)", "S1 Not-Halt fest (Front)", "S4 Not-Halt mobil (M12)", "   oder Brückenstecker", "S2 Türkontakt", "→ Q1: Heizkreise 230 V", "→ Q2: 48 V Antriebe", "A2 meldet an Klipper"], "#FDEDEC")')
rep('HE0 – HE3 → Licht (Kammer, Station, K1, K2) mit Hardware-PWM;', 'HE0 – HE2 → Licht (Dock, Seite, Decke) mit Hardware-PWM;')
rep('"BED / HE-Ausgang → Eingänge K1 – K4 (SSR); FAN → CPAP-Regler, Abluft, Schrank; Servo', '"BED / HE-Ausgang → Eingänge K1 – K3 (SSR); FAN → CPAP-Regler, Abluft, Schrank, 3 Motorlüfter; Servo')
rep('Endstops → 3 Türme, Lichtschranke, Schublade, 2 Türkontakte, 3 x Alarm der Treiber.', 'Endstops → 3 Türme, Lichtschranke, Schublade, Türkontakt, 3 x Alarm der Treiber.')
rep('Kammer unten, über beiden Kammerheizern,', 'Kammer unten, über dem Kammerheizer,')
rep('"", "Dies ist eine Übersicht, kein normgerechter Stromlaufplan.', '"", "Mobiler Not-Halt: Schlegel SIL im Gehäuse, 2 Öffner, an der M12-Buchse der Schrankseite, in Reihe mit dem festen Not-Halt. Wird er abgezogen, schließt der Brückenstecker die Kette; das abgezogene Bedienteil wegschließen (EN ISO 13850).",\n                      "", "Dies ist eine Übersicht, kein normgerechter Stromlaufplan.')
# ---------------- Blatt 13
rep('("Schrank_Gehaeuse", "Abluft_Gehaeuse", "FB_Wanne", "Panda_Breath", "Motor_", "Bettplatte", "Display", "Kamera_K"))', '("Schrank_Gehaeuse", "Abluft_Gehaeuse", "FB_Wanne", "Kammerheizer", "Motor_", "Bettplatte", "Display", "Kamera_K", "Not_Halt", "Halter_Not_Halt", "Einbaubuchse", "Brueckenstecker"))')
rep('"Sockel: Kanal am hinteren Längsholm; Bett, Kammerheizer, Station gehen UNTER dem hinteren Grundrahmen nach außen und im Kanal zum Schrank rechts unten. Durch den Boden nur mit Tüllen.",', '"Sockel: Kanal am hinteren Längsholm; Bett, Station und Kamera K3 gehen UNTER dem hinteren Grundrahmen nach außen und im Kanal zum Schrank rechts unten. Durch Boden, Innenhaut und Decke nur mit Tüllen. Kammerheizer: direkt durch die Rückwand in den Schrank.",\n                    "Mobiler Not-Halt: M12-Buchse an der rechten Schrankseite (z 880), Leitung 5 m, Parkhalter an der Schrankseite (z 700); Brückenstecker in der Parkbuchse darunter. Licht: Dockleiste über den Frontpfosten rechts, Seitenleisten über die Pfosten hinten, Decke direkt in den Dachkanal.",')
# ---------------- Blatt 14
rep('"Kollision: Druckraum, 8 Docks (Weg in Schritten von 6,5), Reinigungsstation gegen ALLE festen Teile im Innenraum; Durchdringung aller Teile; Auslegung der Antriebe wie v13o")', '"Kollision: Druckraum, 8 Docks, Reinigungsstation gegen ALLE festen Teile im Innenraum (auch Innenwände, Heizer, Kameras, Leisten); Durchdringung aller Teile; Antriebe wie v13o")')
rep('Scharnier im Türausschnitt, Tülle in der Scheibe, Gebläse im Halter.",', 'Scharnier im Türausschnitt, Tülle in der Scheibe, Gebläse im Halter, Winkel in der Nut (Zentriernasen).",')
rep('Dichtbänder und die als ruhend gezeichneten Schläuche und Leitungen.",', 'Dichtbänder, die Dämmung (weich, im Modell um alle Teile ausgeschnitten) und die als ruhend gezeichneten Schläuche und Leitungen.",')
rep('"Nicht gerechnet: Steifigkeit des Rahmens mit gedruckten Knoten, Eigenformen der Türme,', '"Nicht gerechnet: Steifigkeit des Rahmens (Winkel, Stirnblöcke), Eigenformen der Türme,')
rep('Maße von Panda Breath, Düsenwischer, Mini-PC, USB-Hub, Scharnieren."]', 'Maße von Düsenwischer, Mini-PC, USB-Hub, Scharnieren, Verschlüssen, LED-Profilen, Not-Halt-Gehäuse."]')
rep('"Option, nur Zeichnung (Stand v13o, Mechanik identisch zu v14). Mehraufwand gegenüber v14:', '"Option, nur Zeichnung (Stand v13o, Mechanik identisch zu v15) – bleibt im Hinterkopf, wird jetzt nicht verfolgt. Mehraufwand gegenüber v15:')
open(fn, "w").write(t)
