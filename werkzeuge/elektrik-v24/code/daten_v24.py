# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Daten zum Stromlaufplan DTC (5X) v24: Fassung v23 plus Heizmatte aus Punkt 6 und Hardware v24 (23.12.2026).
CAD24 = CAD-Code v24 und masse_v24.md; GEO = Laenge aus laengen24.py; AUSL = Auslegung_Heizmatte_230V.pdf;
EP08 = DTC_E-Plan_Plan1_NEMA23.pdf vom 08.12.2026.   * = Annahme oder Vorschlag."""
import daten_v23 as _D
from daten_v23 import *
from daten_v23 import _ersetze, _nach, _feld, _weg, _texte
import laengen24 as _L

L_ = {k: f"{_L.laenge(k):.1f} m".replace(".", ",") for k in _L.SCHLUESSEL}
G = " (GEO)"

for _l in (GERAETE, KABEL, ANNAHMEN, WIDERSPRUECHE, OFFEN, LEISTUNG, CFG_ABGLEICH, X5):
    _texte(_l, [("CAD v23", "CAD v24"), ("E-Plan v23", "E-Plan v24"), ("auf der Alu-Montageplatte", "auf der Schrankrückwand"), ("Montageplatte", "Schrankrückwand")])

# ------------------------------------------------------------------ Geraete
_ersetze(GERAETE, "-K2", ("-K2", "Halbleiterrelais Heizbett, 25 A AC-51, 42–265 V AC, Nullpunkt schaltend, Steuerung 3–32 V DC", "Carlo Gavazzi RS1A23D25", "RS 857-7236", "auf der Schrankrückwand oben rechts, Wärmeleitpaste", "4", "AUSL (ein Heizkreis, kein Kühlkörper)"))
_weg(GERAETE, "-K5"); _weg(GERAETE, "-R10*")
_ersetze(GERAETE, "-K4*", ("-K4*", "Koppelrelais Haltebremsen, 1 Wechsler 6 A, Spule 24 V DC, 6,2 mm", "Finder 38.51.7.024.0050", "elektromax24", "Schrank, Schiene B", "7", "Vorschlag: statt DC-Halbleiterrelais, günstiger und belegt"))
_ersetze(GERAETE, "-F5", ("-F5", "Thermosicherung 152 °C, einmalig, 10 A / 250 V, in Reihe zur Heizmatte (letzte Stufe)", "Thermodisc 770152", "Bürklin 30G4554", "freier Rand der Bettplatte, unten", "4", "AUSL (EN 60691)"))
_ersetze(GERAETE, "-F7", ("-F7", "Thermoschalter Öffner 130 °C ± 5 K, Gewinde M4, in Reihe vor dem Not-Halt-Kreis (erste Stufe, wirkt auf -K1)", "KSD301 M4 NC, 130 °C; Ausweich: ESKA 261-Ö130", "ampul.eu", "freier Rand der Bettplatte, unten, M4 in die Platte", "6", "AUSL"))
_nach(GERAETE, "-F8", [("-F9", "Sicherungsklemme 5 × 20 mit FF 6,3 A: Heizmatte, schützt -K2 bei Kurzschluss", "Phoenix UK 5-HESI + ESKA 520125", "elektromax24; Conrad 524188", "Schrank, Schiene A", "4", "AUSL")])
_feld(GERAETE, "-E1", f1="Heizbett Silikonmatte Ø 400 × 1,5, 230 V, 850 W, EIN Heizkreis, NTC 100k eingebaut, 3 Aussparungen Ø 18 für die Stellschrauben", f2="Filafarm Silikonheizmatte rund, 230 V", f3="filafarm.de", f6="AUSL")
_feld(GERAETE, "-R1", f1="Temperaturfühler Bett, NTC 100k (Generic 3950)", f2="in der Heizmatte -E1")
_feld(GERAETE, "-X0", f2="Schurter 6163.0014 (Schnappmontage, Flachstecker 6,3)", f3="Bürklin 41F2155", f6="CAD24; Ausschnitt an den Typ anpassen")
_feld(GERAETE, "-X1", f1="Netzklemmen: 3 × N (UT 4 blau), 4 × PE (UT 4-PE); dazu Erdungsbolzen M6 im Schrank")
_feld(GERAETE, "-X4", f1="Klemmen Not-Halt-Kreis, 8 × UT 2,5 grau (7 und 8 neu für -F7)")
_feld(GERAETE, "-X10", f4="Schrankoberseite, x 20", f6="CAD24")
_feld(GERAETE, "-S1", f2="Eaton M22-PV/K11 in Aufbaugehäuse M22-I2", f3="elektromax24", f4="mobiles Bedienteil, Dauerplatz hinten über dem Schrank an Turm C")
_feld(GERAETE, "-S2", f2="Eaton M22-D-G + M22-AK10", f3="elektromax24", f4="mobiles Bedienteil")
_feld(GERAETE, "-A6, -A7", f4="auf dem Alublech vorn auf dem Dach")
_feld(GERAETE, "-M10", f2="RS PRO 787-4019, 3 W, 34 dB", f3="RS 787-4019")
_feld(GERAETE, "-M4…-M6", f1="Motorlüfter 60 × 60 × 15, 24 V, 1,8 W", f2="Sunon MF60152V1-1000U-A99 (70 °C nachweisen lassen)", f3="Bürklin 90B463")
_feld(GERAETE, "-E3", f1="LED-Leiste Dock 336, COB 24 V, 10 W/m", f6="CAD24, CFG")
_feld(GERAETE, "-A1", f2="Beelink EQ14 (Intel N150, 12 bis 16 GB / 500 GB), gebraucht geplant", f3="Gebrauchtmarkt")
_feld(GERAETE, "-A9", f2="Samsung Galaxy Tab A8, gebraucht geplant", f3="Gebrauchtmarkt")
_feld(GERAETE, "-B7", f1="Türkontakt Tür unten, Reed-Schließer mit Magnet 27 × 14 × 10", f2="Reed-Türkontakt (buyzero)")
_feld(GERAETE, "-V1…-V3*", f4="Klemme -X5 / Motorstecker")

# ------------------------------------------------------------------ Kabel
_ersetze(KABEL, "W01", ("W01", "Netzsteckdose 16 A (bauseits)", "-X0 C20", "L, N, PE", "3G1,5 mm², Schutzkontaktstecker auf Kupplung C19", "BN / BU / GNYE", "2 m", "InLine C19, 1,5 mm²; Länge nach Aufstellort"))
_ersetze(KABEL, "W04", ("W04", "-F1:2 → -K1:1-2 → -F9 → -K2 L1/T1", "-F5 → -E1; N; PE Bettplatte", "L, N, PE", "bis -F9 2,5 mm² H07V2-K, dahinter 1,5 mm²; zum Bett SiHF-J 3G1,5 mm² (bis 180 °C)", "BK / BU / GNYE; SiHF-J BN / BU / GNYE", L_["Bett"] + G, "850 W = 3,7 A, höchstens 4,1 A bei 253 V; Zugentlastung an der Tülle; PE als Ringkabelschuh M5 an der Bettplatte"))
_weg(KABEL, "W04.2"); _weg(KABEL, "W17.2"); _weg(KABEL, "W18.2")
_feld(KABEL, "W05", f7="Weg " + L_["Panda"] + G + " mit 10 % und 0,25 m Zuschlag: Geräteleitung 1,1 m reicht gerade; Stecker / Schutzklasse prüfen")
_ersetze(KABEL, "W10", ("W10", "-X3:2 → -X4:7 … -X4:8 → -X4:1 … -X4:4", "-K1:A1; -K1:A2 → -X3:14", "Not-Halt-Kreis 24 V", "0,5 mm²", "RD / BU*", "intern", "neu: der Kreis läuft zuerst über -F7 am Bett (W46), dann über -X10 / -W40"))
_feld(KABEL, "W17", f3="SSR-Steuerung Heizbett", f7="RS1A23D25: 3–32 V DC, höchstens 12 mA; CFG [heater_bed]")
_feld(KABEL, "W18", f2="-R1 NTC der Heizmatte", f6=L_["Bett"] + G)
_feld(KABEL, "W19", f6=L_["Kammer_o"] + G)
_feld(KABEL, "W21", f6=f"Dock {L_['LD']}, Ring {L_['LR_R']} / {L_['LR_L']}, Decke {L_['LDecke']}" + G)
_feld(KABEL, "W22", f4="im Bettkabel 1,5 mm²; einzeln verlegt 2,5 mm² geschützt oder 4 mm²", f7="zusätzlich eine zweite, einzelne PE-Leitung an der Bettplatte*; alle Alu-Bleche, ACE-Trägerblech, beide Türen, Schrank, Filterkasten (Blatt 3)")
_feld(KABEL, "W27", f6=f"A {L_['Motor_A']}, B {L_['Motor_B']}, C {L_['Motor_C']}" + G)
_feld(KABEL, "W29", f6=f"A {L_['End_A']}, B {L_['End_B']}, C {L_['End_C']}" + G)
_feld(KABEL, "W31", f6=f"unten {L_['Tuer_u']}, oben {L_['Tuer_o']}" + G)
_feld(KABEL, "W32", f6=L_["Lichtsch"] + G); _feld(KABEL, "W33", f6=L_["Station"] + G); _feld(KABEL, "W45*", f6=L_["Schranke"] + G)
_feld(KABEL, "W34*", f1="-K4:14, 0 V über -X5:11/12*", f7="Relais -K4 auf Schiene B; Steuerung von HE2 (W43*)")
_feld(KABEL, "W36", f6=L_["CPAP"] + G); _feld(KABEL, "W38", f6=f"Dock {L_['Dock']}, unten {L_['Kammer_u']}" + G)
_feld(KABEL, "W16", f6=f"K1 {L_['K1']}, K2 {L_['K2']}" + G + "; ACE rund 1,6 m*"); _feld(KABEL, "W41", f6=f"K3 {L_['K3']}, K4 {L_['K4']}" + G)
_feld(KABEL, "W13", f7="durch das Dach bei (+94; −54), Schlaufe auf dem Dach: Weg 1,62 bis 1,65 m (CAD v24), 178 cm reichen mit rund 0,13 m Reserve. Verlängern ist laut Bondtech nicht erlaubt")
_nach(KABEL, "W45*", [("W46", "-X4:7, -X4:8", "-F7 Thermoschalter am Bett", "24 V, Not-Halt-Kreis", "SiHF 2 × 0,75 mm² (bis 180 °C, 300/500 V)", "BN / BU", L_["Bettrand"] + G, "neben der 230-V-Leitung nur mit eigener Mantelisolierung für 230 V verlegen")])

# ------------------------------------------------------------------ Klemmen
_k = list(KLEMMEN.keys())
KLEMMEN = {_k[0]: KLEMMEN[_k[0]], _k[1]: KLEMMEN[_k[1]], "-X4  Not-Halt-Kreis (Schiene B: 8 × UT 2,5 grau)": KLEMMEN[_k[2]]}
x1, x3, x4 = KLEMMEN.values()
_ersetze(x3, "2 (+24 V)", ("2 (+24 V)", "Brücke", "-X4:7 → -F7 → Not-Halt-Kreis", "W10", "5, 6", ""))
_ersetze(x3, "8 (+24V-S)", ("8 (+24V-S)", "Brücke", "-K4:11 → Bremsen; -F8 → -M7 CPAP +", "W34, W36", "5, 7, 10", ""))
_ersetze(x4, "1", ("1", "Brücke von 8", "-X10:1 → -S1:11", "W30", "6", "Belegung 1…6 wie v23"))
x4 += [("7", "-X3:2 (+24 V, über -F3)", "-F7 Thermoschalter Bett", "W10 / W46", "6", "NEU v24"), ("8", "Brücke nach 1", "-F7 zurück", "W46", "6", "NEU v24")]
_ersetze(x1, "PE3", ("PE3", "", "Bettplatte (Alu) über die gelb-grüne Ader von -W04", "W04", "3, 4", "eigene Schraube M5 mit Zahnscheibe, nicht mit anderen Teilen klemmen"))
_ersetze(X5, "11*", ("11*", "-K4:14 (Bremse +)", "-Y1…-Y3 BK+", "W34", "7", "Annahme"))
_weg(X5, "20*"); _weg(X5, "21*"); _ersetze(X5, "22…24", ("20…24", "frei", "Reserve (Fühler Zone 2 entfallen)", "–", "10", ""))
DURCHF[:] = [
    ("7 × Kabelverschraubung M20 × 1,5", "Schrank: 5 oben (x 84 / 124 / 164 / 209 / 249), 2 unten (x −150 / −110)", "oben: Leitungen aus dem Dach (Motor, Geber, Bremse, Endschalter, 24 V und USB für -A4, Kameras, Licht, Fühler, ACE, Filterkasten); unten: Bett, -F7, Kammerheizer, Station, Kamera K3"),
    ("Einbaubuchse -X10 (Bohrung Ø 16,2)", "Schrankoberseite, x 20", "-W40 mobiles Bedienteil (steckbar, kein Brückenstecker)"),
    ("-X0 Gerätestecker C20", "Schrankboden links", "-W01 Netzzuleitung"),
    ("Kabeldurchführungsrahmen geteilt 36 × 74 mit Tüllen", "Rückwand oben rechts (x 225, z 1132)", "Leitungsstamm Dach → Haube außen → Schrank; Link-Kabel von -A4"),
    ("Kabelhaube 40 × 40, L 257", "außen an der Rückwand rechts, z 916 bis 1173", "Leitungsstamm vom Dach zum Schrank"),
    ("Tülle in der Rückwand unten (TPU, geteilt)", "unter dem Schrank (x −190…−110, z 247)", "Bettheizung -W04, Thermoschalter -W46, Bettfühler, Station, Kamera K3; Kammerheizer"),
]

# ------------------------------------------------------------------ Aenderungen v23 -> v24 (3. Feld: Schluessel der Blaetter)
AENDERUNGEN = [
    ("1", "Heizbett mit EINEM Heizkreis 850 W statt zwei Zonen. Das Halbleiterrelais -K5, Heizkreis 2, Fühler -R10 und die Leitungen W04.2, W17.2, W18.2 entfallen. Grund: Die belegte Matte und Toms Konfiguration haben nur einen Kreis, der Randabfall ist auch so klein.", "bl_230"),
    ("2", "Übertemperaturschutz neu, zwei Stufen ohne Software: -F7 (130 °C) schaltet -K1 ab, -F5 (152 °C, einmalig) trennt die Heizmatte direkt.", "bl_si"),
    ("3", "Neue Sicherung -F9 (FF 6,3 A) vor dem Halbleiterrelais -K2, damit es einen Kurzschluss übersteht.", "bl_230"),
    ("4", "-K2 festgelegt: Carlo Gavazzi RS1A23D25, ohne Kühlkörper auf der Schrankrückwand.", "bl_230"),
    ("5", "Klemmenleiste -X4 um 7 und 8 erweitert, neue Leitung W46 zum Thermoschalter.", "bl_kl"),
    ("6", "-K4 (Haltebremsen) ist jetzt ein Koppelrelais auf der Schiene statt eines DC-Halbleiterrelais (Vorschlag*).", "bl_an"),
    ("7", "Schaltschrank 592 × 606 × 90,5 ohne eigene Montageplatte: Die Geräte sitzen auf der blanken Schrankrückwand. Er bleibt hinten.", "bl_block"),
    ("8", "Einbaubuchse -X10 sitzt jetzt oben im Schrank, das Bedienteil parkt hinten über dem Schrank.", "bl_si"),
    ("9", "8 Werkzeugplätze: T4 und T5 haben in v24 keinen Platz, die Nummern bleiben. Elektrisch ändert sich nichts, die Werkzeuge haben keine eigene Verdrahtung.", "bl_block"),
    ("10", "Vorn trägt ein 3-mm-Alublech die ACE: kommt in den Potentialausgleich. LED-Leiste am Dock 336 statt 420 mm.", "bl_pe"),
    ("11", "Leitungslängen für v24 mit geraden Seiten neu gerechnet.", "bl_kab"),
    ("12", "Lichtschranke -B4 jetzt an 5 V statt 24 V: Der belegte Typ (Adafruit 2167) verträgt höchstens 5,5 V. Diode und Teiler entfallen.", "bl_sen"),
    ("13", "Der Plan vom 08.12. (DTC_E-Plan_Plan1_NEMA23.pdf) liegt vor und ist abgeglichen. In v21 bis v23 stand hier fälschlich, er fehle.", "bl_wid"),
]

# ------------------------------------------------------------------ Annahmen, Widersprueche, Offen
_feld(ANNAHMEN, "A3", f1="Reihenfolge -T1 → -F4 → -K1 5-6 → +24V-S wie im Plan vom 08.12. (Blatt 3, W08). Die Prüfliste 1.3 misst „an -F4 Ausgang“: dann am Klemmenblock -X3:5…8 messen.")
_feld(ANNAHMEN, "A6", f1="Bremsen -Y1…-Y3: gemeinsames Koppelrelais -K4 in +24V-S (stromlos bei Not-Halt), Spule an HE2 (PB0), Freilaufdioden -V1…-V3. Strom rund 0,6 A (3 × 4,5 W). Relais, Dioden und Makros sind Vorschläge.")
_feld(ANNAHMEN, "A21", f1="Leitungslängen mit „GEO“: rechtwinkliger Weg aus den Hauptmaßen v24 (laengen24.py) über Dach, Durchführung, Haube und Verschraubung, plus 10 % und 0,25 m im Schrank. Vor dem Ablängen am Gerät nachmessen.")
_feld(ANNAHMEN, "A22", f1="Halbleiterrelais -K2 flach auf 2 mm Alu mit Wärmeleitpaste: Verlust höchstens 6,5 W (1,6 V Durchlass, 4,1 A bei 253 V). Die Rückwand wird dort rund 10 K wärmer als die Schrankluft (überschlägig gerechnet). Temperatur bei der Erstprüfung messen.")
ANNAHMEN += [("A24", "Aufheizzeit, Haltebedarf und Fehlerfall sind gerechnet, nicht gemessen (heizmatte_rechnung.py). Annahmen: Dämmung 6 mm mit 0,045 W/mK, Übergang Platte zu PEI-Blech 400 W/m²K, Thermoschalter mit 40 s Verzug."),
             ("A25", "Einbau von -F7 und -F5 auf dem 20 mm breiten Rand der Bettplatte, den die Matte frei lässt. Bohrungen (M4 und Klemmbügel M3, höchstens 6 mm tief) muss das CAD noch bekommen."),
             ("A26", "I²t der FF-Sicherung -F9 ist im Handel nicht angegeben. Eine flinke 6,3-A-Sicherung gleicher Größe hat rund 53 A²s, -K2 verträgt 525 A²s. Datenblatt vor dem Kauf anfordern.")]
_feld(WIDERSPRUECHE, "W3", f2="CAD gezeichnet. Kontakt des 22.34 laut Händlerangabe 25 A bei 30 V DC (ohmsche Last), das reicht für 18 A Spitze.")
_feld(OFFEN, "E4", f1="-K1 Finder 22.34: Kontakt 5-6 laut Händlerangabe 25 A bei 30 V DC (ohmsche Last). Einschaltstrom der Treiber (Kondensatoren) und Kontakt 7-8 als Selbsthaltung prüfen.")
_ersetze(WIDERSPRUECHE, "W1", ("W1", "In v21 bis v23 stand, der mehrblättrige E-Plan „DTC_E-Plan_Plan1_NEMA23.pdf“ (Blatt 1–8, 08.12.) liege nicht vor.", "ERLEDIGT: gefunden im Übergabe-Paket (STAND/elektronik) und abgeglichen. Unterschiede heute: -K2 25 A ohne statt 40 A mit Kühlkörper, zwei statt einer Schutzstufe am Bett, -F9 neu, Treiber CL57T-V41 statt CL57Y, Lüfter -M10 120 statt 40 mm, Aufbau in einem Alu-Schrank statt zwei Kleinverteilern."))
_feld(WIDERSPRUECHE, "W7", f1="Bett: v22/v23 zwei Zonen (Messprotokoll 15.12., ältere printer.cfg), angebotene Matte und Toms heutige printer_v15.cfg nur eine.", f2="EINE Zone gezeichnet. Zwei Zonen bleiben möglich: Sondermatte, zweites -K2 und -F9, freier Ausgang HE1 nur, wenn der Kammerheizer dort nicht liegt.")
_feld(WIDERSPRUECHE, "W8", f1="Thermoschutz Bett: Plan 08.12. / BOM KSD301 125–135 °C im Laststromkreis; Stückliste v23 Thermosicherung 152 °C.", f2="ENTSCHIEDEN: beides, aber getrennt. 130 °C schaltet über -K1 ab, 152 °C trennt den Laststromkreis.")
_feld(WIDERSPRUECHE, "W26", f1="Heizmatte: Plan 08.12. und Prüfliste nennen höchstens 800 W, das Kaufteil (Filafarm Ø 400) hat 850 W.", f2="850 W gezeichnet (3,7 A). Alle Teile sind dafür und für 253 V ausgelegt.")
WIDERSPRUECHE += [("W27", "Toms heutige printer_v15.cfg rechnet mit zwei Boards (Kraken H723 und Octopus F446, beide „assumed“). CAD, Plan 08.12. und dieser Plan haben ein Octopus Pro H723 mit drei externen Treibern.", "Hardware gezeichnet. An Tom gemeldet, in der Software nichts geändert."),
                  ("W28", "Kammerheizer: printer_v15.cfg schaltet ihn an PA3 (HE1), Hardware ist der Panda Breath mit eigener Regelung an -K1 3-4.", "Panda gezeichnet, HE1 bleibt frei. An Tom gemeldet.")]
_feld(OFFEN, "E8", f1="Thermoschutz Bett prüfen: Einbau und Wärmekontakt von -F7 und -F5, Auslösung von -F7 durch Erwärmen nachweisen, -F5 nicht löten (nur crimpen). Nach dem Auslösen von -F5 Heizmatte und Leitung prüfen, bevor eine neue Sicherung eingesetzt wird.") if "E8" in [o[0] for o in OFFEN] else None
_feld(OFFEN, "E9", f1="Bremsenansteuerung festlegen: -K4 Koppelrelais an HE2 (PB0), Dioden, Strom je Bremse laut Datenblatt, Bremsverzug; Makros mit Tom abstimmen. Ein verklebter Kontakt hält die Bremsen offen, bis +24V-S abfällt: Not-Halt und Netz-Aus wirken trotzdem.")
_feld(OFFEN, "E13", f1="Leistungsbilanz 230 V: Bett 850 W + Kammerheizer 330 W + Netzteil bis 736 W Aufnahme + 2 × ACE 330 W + Mini-PC 36 W = 2612 W (11,4 A) an B16, nur beim Aufheizen; danach hält das Bett mit rund 280 W, zusammen höchstens rund 2040 W (8,9 A). Beide ACE bleiben an -X2.2 / -X2.3. Ein Stromzähler vor -X0 muss 16 A dürfen und kein Relais haben (Shelly Plug S mit 2500 W reicht nicht, Vorschlag Shelly Plug PM Gen3). Zuleitung 3G1,5 mm², Länge und Verlegeart prüfen. Keine weiteren großen Verbraucher an derselben Haussicherung.")
_feld(OFFEN, "E14", f1="Software (Tom, nur melden): ein Heizkreis bestätigt [heater_bed] PA1 / PF3; HE2 = PB0 für die Bremsen, -A8 mit gpio6/7/8/9 (Lüfter, Tacho, Not-Halt-Meldung, Schublade), -R9 am PT1000-Eingang, Pins der vier Lichtkanäle eintragen (W11).")
_feld(OFFEN, "E18", f1="Schrank aus 2 mm Aluminium: Rückwand an den Auflageflächen blank, Schutzleiteranschluss, Kantenschutz, Berührschutz IP20 der Klemmen bei offenem Deckel, Kennzeichnung 230 V.")
OFFEN += [("E19", "Kurzschlussstrom an der Steckdose messen: -F9 (FF 6,3 A, Glas) schaltet nur 1,5 kA sicher ab. Liegt er höher, Keramiksicherung mit größerem Ausschaltvermögen nehmen oder Rückschutz durch -F1 nachweisen."),
          ("E20", "Ableitströme zusammen messen: Netzteil unter 1,2 mA, dazu ACE, Mini-PC, Panda und Heizmatte (Silikon kalt und warm). Ziel unter 9 mA (0,3 × 30 mA), sonst löst -F1 ungewollt aus."),
          ("E21", "-T1 hat einen Ausgang „DC OK“. Toms Software (d5x_bremse.cfg) braucht dafür noch einen Eingang. Eingang und Pegel gemeinsam festlegen."),
          ("E22", "Schutzkontaktstecker sind verdrehbar: L und N können vertauscht sein. -F1 trennt beide, -K1 und -K2 nur einen Leiter. Vor Arbeiten am Bett immer den Netzstecker ziehen.")]
_feld(LEISTUNG, "-Y1…-Y3 Haltebremsen gelüftet", f2="0,6", f3="14", f4="3 × 4,5 W laut Motordatenblatt*")
_feld(LEISTUNG, "Summe Abzweig -F4", f2="18,1", f3="434", f4="B20: 91 % Auslastung in der Spitze")
_feld(LEISTUNG, "Licht -E3…-E7 (Dock 4,2 W, Ring 3,8 W, Decke 8,8 W)", f0="Licht -E3…-E7 (Dock 3,4 W, Ring 3,8 W, Decke 8,8 W)", f3="16", f4="CAD v24 (W/m × Länge)")
_feld(LEISTUNG, "Summe Abzweig -F3", f3="54")
_feld(LEISTUNG, "Summe ohne CPAP", f2="20,4", f3="488"); _feld(LEISTUNG, "Summe mit CPAP", f2="23,4", f3="560", f4="86 % der Nennleistung in der Spitze; Dauerlast deutlich darunter")
_ersetze(CFG_ABGLEICH, "Bett Zone 1", ("Heizbett", "[heater_bed] PA1 / PF3, max_temp 125", "-K2 an HB PA1, -R1 an TB PF3, ein Heizkreis", "gleich; max_temp 125 passt unter -F7 (130 °C ± 5)"))
_ersetze(CFG_ABGLEICH, "Bett Zone 2", ("Bett Zone 2", "in printer_v15.cfg nicht mehr vorhanden", "entfällt", "gleich"))
_ersetze(CFG_ABGLEICH, "Kammerheizung", ("Kammerheizung", "[heater_generic chamber] PA3 / PF5", "Panda Breath an -K1 3-4 / -F6, eigene Regelung; -R2 an T1 PF5", "ABWEICHUNG: an Tom gemeldet (W28)"))
CFG_ABGLEICH.insert(0, ("Boards", "printer_v15.cfg: Kraken H723 + Octopus F446 (angenommen)", "ein Octopus Pro V1.1 H723, 3 externe Treiber", "ABWEICHUNG: an Tom gemeldet (W27)"))
CFG_ABGLEICH.append(("Netzausfall", "d5x_bremse.cfg: DX_DC_OK_PIN offen", "Signal „DC OK“ von -T1 vorhanden, noch nicht verdrahtet", "Eingang mit Tom festlegen (E21)"))

# --- Lichtschranke -B4: Adafruit 2167 verträgt nur 3,3-5,5 V (adafruit.com/product/2167); v23 speiste sie mit 24 V
_feld(GERAETE, "-B4", f1="IR-Lichtschranke 3 mm am Fallschacht der Reinigung, 5 V, offener Kollektor", f2="Adafruit 2167 Break-Beam 3 mm (3,3 bis 5,5 V)", f6="CAD22; Datenblatt Adafruit")
_feld(KABEL, "W32", f1="-A3 STOP7 (PG15), 5 V, GND über -X5:17…19", f3="5 V, GND, Signal", f7="5 V vom Board wie -U1; Sensor verträgt höchstens 5,5 V; offener Kollektor, Pull-up im Board")
_ersetze(x3, "3 (+24 V)", ("3 (+24 V)", "Brücke", "-M8 Lüfter +", "W37", "5, 10", ""))
_ersetze(x3, "13 (0 V)", ("13 (0 V)", "Brücke", "-Y1…-Y3 Bremsen −*; -M7 CPAP −; -M8 −", "W34, W36, W37", "5, 7, 10", "3 Leiter: Doppelklemme setzen*"))
_ersetze(x1, "PE1", ("PE1", "Tragschiene / Schrankrückwand", "-X0:PE (Netz)", "W02", "3", ""))
_ersetze(X5, "17", ("17", "-A3 5 V", "-B4 Lichtschranke +", "W32", "10", "NEU: 5 V statt 24 V"))
_ersetze(X5, "18", ("18", "-A3 GND", "-B4 GND", "W32", "10", ""))
_ersetze(X5, "19", ("19", "-A3 STOP7 PG15 (Pull-up)", "-B4 Signal (offener Kollektor)", "W32", "10", ""))
# --- Leitungsschutz: hinter B16 2,5 mm² bis zur nächsten kleineren Sicherung (-F9, -F6), hinter B20 (24 V) 4 mm² bis zu den Klemmen; Rechnung in A27
_feld(KABEL, "W02", f4="2,5 mm² H07V2-K (90 °C)")
_feld(KABEL, "W03", f4="2,5 mm² H07V2-K (90 °C)")
_feld(KABEL, "W05", f4="bis -F6 2,5 mm² H07V2-K; Gerät: Netzleitung 3 × 0,75, 1,1 m (CAD)")
_feld(KABEL, "W06", f4="2,5 mm² H07V2-K (90 °C)")
_feld(KABEL, "W08", f4="4 mm² H07V2-K (90 °C)")
_feld(KABEL, "W09", f4="4 mm² H07V2-K (90 °C)", f7="trägt den ganzen 24-V-Strom, in der Spitze 23,4 A; P0812")
ANNAHMEN.append(("A27", "Strombelastbarkeit der Adern im Schrank (Verlegeart B2, 3 belastete Adern). PVC 70 °C nach EN 60204-1 bei 40 °C: 1,5 mm² 13,1 A, 2,5 mm² 17,4 A; bei 50 °C 10,7 A und 14,3 A, also zu wenig für B16. H07V2-K (90 °C) nach DIN VDE 0298-4 bei 55 °C: 2,5 mm² 19,8 A, 4 mm² 26,6 A. Damit passen B16 zu 2,5 mm² und B20 zu 4 mm². PE darf normales PVC sein."))
AENDERUNGEN.append(("16", "Dickere Adern im Schrank: 230 V bis zu den kleineren Sicherungen 2,5 statt 1,5 mm², 24 V hinter -F4 und die 0-V-Leitung 4 statt 2,5 mm², alles wärmebeständig (H07V2-K).", "bl_kab"))
OFFEN += [("E24", "Einschaltstrom: Das Netzteil -T1 zieht beim Einschalten kurz rund 70 A (Datenblatt, 230 V, kalt), ein B16 löst magnetisch ab 48 bis 80 A aus. Beim ersten Einschalten prüfen. Löst -F1 aus, Typ C16 nehmen, dann darf die Fehlerschleife höchstens 1,44 Ω haben (B16: 2,88 Ω)."),
          ("E25", "Dünnere Abzweige hinter -F4 B20 prüfen: W12 und W26 (1,5 mm²), W34 (0,5 mm²). Sie sind gegen Überlast nur durch ihre Verbraucher begrenzt, und -T1 liefert im Kurzschluss kaum genug Strom zum schnellen Auslösen (E5). Vorschlag: für die Bremsen (W34, 0,6 A) eine eigene Sicherungsklemme T 1 A. Fällt sie aus, schließen die Bremsen."),
          ("E26", "Schranktemperatur im Betrieb messen: -F1 ist üblich nur bis 40 °C Umgebung zugelassen, -K1 bis 50 °C. Der Schrank sitzt an der Rückwand der warmen Kammer. -M10 muss ihn unter 40 °C halten.")]
_feld(OFFEN, "E7", f1="L-Verteilung ohne Durchgangsklemmen (Brücken an -F1 / -K1): Leiterzahl je Klemme prüfen, ggf. L-Klemmen ergänzen.")

# --- Umgebungstemperatur der Turmmotoren (Datenblatt files.omc-stepperonline.com/23HS30-5004D-E1000-B280_Full_Datasheet.pdf)
OFFEN += [("E23", "Turmmotoren -M1…-M3: Datenblatt erlaubt −10 bis +50 °C Umgebung, Eigenerwärmung höchstens 80 K, Klasse B (130 °C). Die Kammer wird bis 55 °C warm. ENTSCHIEDEN (Tom 23.12.): 4,5 A statt 5 A einstellen, rund 10 % weniger Moment. Gesucht wurde ein gleicher Motor mit Zulassung ab 55 °C: keiner gefunden (Motorsuche_55C.md). ENTSCHIEDEN: Der heutige Motor bleibt, die Kammer darf bis 55 °C, also bis 5 K über dem Datenblatt. PRÜFEN bei 55 °C warmer Kammer: Bremse hält, Geber ohne Fehler, Motorlüfter laufen.")]
_feld(GERAETE, "-M1…-M3", f1="Schrittmotor NEMA 23 Closed Loop 2,0 Nm, Nennstrom 5 A, eingestellt 4,5 A, Geber 1000 PPR, Haltebremse (Modell unverändert)")
_feld(GERAETE, "-G1…-G3", f1="Closed-Loop-Treiber Turm A / B / C, 24–48 V, 8 A Spitze, Motorstrom 4,5 A einstellen, je Motor ein eigener Treiber, 30 mm Abstand")
AENDERUNGEN.append(("14", "Turmmotoren auf 4,5 A statt 5 A eingestellt (Tom 23.12.), weil die Kammer bis 55 °C warm wird. Der Motor bleibt, Prüfung bei warmer Kammer (E23).", "bl_an"))

# --- Licht: Stand Toms config/d5x/d5x_lights.cfg (Zweig klipper, 23.12.2026)
_ersetze(WIDERSPRUECHE, "W11", ("W11", "Licht: Toms d5x_lights.cfg hat vier Kanäle (light_station, light_cam_k1, light_cam_k2, light_chamber), alle Pins sind noch Platzhalter. Der Plan hat drei: Dock, Mittelring, Decke.",
    "Vorschlag: light_station = PD15 (-E3), light_chamber = PB11 (-E6/-E7), Mittelring = PA0 (-E4/-E5). Für k1 und k2 getrennt braucht -E5 einen zweiten Ausgang, z. B. HE1 PA3, falls der Kammerheizer dort wegfällt. Tom entscheidet. Die alten Namen licht_… gelten nicht mehr."))
_ersetze(CFG_ABGLEICH, "Licht Dock / Ring / Decke", ("Licht Dock / Ring / Decke", "d5x_lights.cfg: 4 Kanäle light_…, Pins offen", "PD15 / HE0 PA0 / HE3 PB11", "Pins eintragen, Aufteilung k1/k2 klären (W11)"))
_ersetze(WIDERSPRUECHE, "W24", ("W24", "Schranklüfter / Licht (MP W20/W21): -M10 an FAN4 PD14, Licht Dock PD15, Ring HE0 PA0, Decke HE3 PB11.", "E-Plan gilt. Licht in der Software: siehe W11."))

# --- INDX per USB statt CAN (Bondtech README, github.com/BondtechAB/INDX: "CAN is currently only supported on RRF; USB is used for Klipper/Kalico", USB + Link zusammen höchstens 2 m)
_ersetze(GERAETE, "-A4", ("-A4", "INDX Link Board (Schalter auf USB), int. 4 A, in gedruckter Box außen auf dem Dach vorn rechts hinter dem ACE", "Bondtech INDX Link Board", "Bondtech (Development Kit)", "Dach außen, rund x 250 / y −40", "9", "CAD v24: Link-Kabel braucht dort 1,62 bis 1,65 m"))
_nach(GERAETE, "-A2.2", [("-A2.3*", "USB-2.0-Hub 1:4 im Metallgehäuse, −40 bis +85 °C, nur für das INDX Link Board", "Waveshare USB-HUB-4U", "welectron.com", "Dach außen, direkt neben -A4", "9", "Vorschlag: teilt den USB-Weg, damit hinter dem Hub höchstens 2 m liegen (E15)")])
_ersetze(KABEL, "W12", ("W12", "-X3:6, -X3:10", "-A4 Schraubklemmen (Dach vorn rechts)", "+24V-S, 0 V", "2 × 1,5 mm²", "OG / BU*", L_["Link"] + G, "Abfall rund 0,1 V bei 4 A; Board hat 4-A-Sicherung"))
_ersetze(KABEL, "W14", ("W14", "-A2.3*", "-A4 USB-C", "USB 2.0, 12 Mbit/s", "USB-A auf USB-C, Datenkabel geschirmt", "–", "0,15 m", "höchstens 0,2 m: mit 1,78 m Link-Kabel zusammen 1,93 m, Bondtech erlaubt 2 m"))
_nach(KABEL, "W14", [("W47", "-A1 USB 4", "-A2.3*", "USB 2.0", "USB-A auf USB-B, geschirmt", "–", "2 m*", "Weg bis zum Schrank " + L_["Link"] + G + ", Rest im Schrank; USB erlaubt je Abschnitt 5 m")])
_feld(OFFEN, "E15", f1="INDX-Anbindung: Bondtech lässt mit Klipper / Kalico nur USB zu, CAN nur mit RepRapFirmware. USB-Kabel und Link-Kabel dürfen zusammen höchstens 2 m lang sein. Vorschlag: Hub -A2.3 direkt neben -A4. Ein Hub beginnt nach der USB-Norm einen neuen Abschnitt, Bondtech nennt Hubs aber nicht. OFFEN: vor dem Kauf bei Bondtech nachfragen. Ausweg ohne Hub: Mini-PC neben -A4 auf das Dach setzen.")
_ersetze(CFG_ABGLEICH, "INDX", ("INDX", "USB", "USB über -A2.3 und -A4 auf dem Dach", "gleich; beide Schalter (Link Board und Kopf) auf USB"))
AENDERUNGEN.append(("15", "INDX per USB statt CAN: Bondtech unterstützt CAN nur mit RepRapFirmware. Link Board -A4 sitzt vorn rechts auf dem Dach, neuer USB-Hub -A2.3 direkt daneben*. Leitungen W12, W14 geändert, W47 neu.", "bl_usb"))
_feld(KABEL, "W41", f7="zweiter Hub statt aktivem 7-fach-Hub")

OFFEN.sort(key=lambda r: int(r[0][1:].rstrip("*")))
