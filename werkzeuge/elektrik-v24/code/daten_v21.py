# -*- coding: utf-8 -*-
"""Daten zum Stromlaufplan DTC (5X) v21: Geräte, Kabel, Klemmen, Annahmen.
Quellen-Kürzel: CAD = modell18.schrank18 / Stückliste v21; P0812 = DTC_Stromlaufplaene.pdf vom 08.12.2026;
CFG = klipper/printer.cfg (09.12.); ANS = duesen-xy/ANSCHLUSS.md (10.12.); PL = sicherheit/PRUEFLISTE_8.csv;
BOM = bom/BOM_10_DOCKS.csv; F21 = v21_fakten.md; E15 = elek15.py; J3 = JETZT3 (Motorbremse).   * = Annahme."""

# BMK, Benennung, Typ / Hersteller, Bestell-Nr. / Bezug, Ort, Blatt, Quelle
GERAETE = [
    ("-X0", "Netzeingang Gerätestecker C20, 16 A, mit Flansch", "n. f.", "–", "Schrankboden", "3", "CAD"),
    ("-F1", "FI/LS-Schalter B16, 30 mA Typ A, 1P+N, 2 TE; zugleich Hauptschalter", "Hager ADS916D", "zaehlerschrank24 (BOM)", "Schrank, Schiene 1", "3", "CAD, BOM"),
    ("-K1", "Installationsschütz 25 A, 4 Schließer, Spule 24 V AC/DC, 2 TE", "Finder 22.34.0.024.4340", "Galaxus (BOM)", "Schrank, Schiene 1", "4, 5, 6", "CAD, BOM"),
    ("-K2", "Halbleiterrelais 40 A, Nullpunkt schaltend, Steuerung 3–32 V DC", "RS1A23D40", "RS 479-0640", "Schrank, Schiene 2", "4", "CAD, BOM"),
    ("(-K2)", "Kühlkörper für Hutschiene, 1 K/W", "Celduc WF112100", "RS 917-4872", "Schrank, Schiene 2", "4", "CAD, BOM"),
    ("-K4*", "Koppelrelais Haltebremsen, Spule 24 V DC, 1 Schließer (NEU, Annahme)", "n. f.", "–", "Schrank", "7", "J3 (Vorschlag)"),
    ("-F3", "Sicherungsklemme 5 × 20 mit T 5 A: +24 V Dauer", "Phoenix UK 5-HESI + Littelfuse T 5 A", "RS 541-2981", "Schrank, Schiene 2", "5", "CAD, BOM"),
    ("-F4", "Leitungsschutzschalter B20, 1-polig, 1 TE (DC bis 60 V laut Shop): +24V-S", "Hager MBN120", "elektrikshop (BOM)", "Schrank, Schiene 2", "5", "CAD, BOM"),
    ("-F5", "Thermoschalter Öffner in Reihe zur Bettheizung", "KSD301 NC, 125–135 °C (E-Plan) / 152 °C (CAD)", "eBay (BOM)", "an der Heizmatte", "4", "PL 2.1/2.2, BOM"),
    ("-F6", "Sicherungsklemme 5 × 20 mit T 2 A: Kammerheizer", "Phoenix UK 5-HESI + Littelfuse T 2 A", "RS 541-3495", "Schrank, Schiene 1", "4", "CAD, BOM"),
    ("-T1", "Netzteil 24 V / 27 A / 648 W, PFC, Lüfter (einziges Netzteil)", "Mean Well HRPG-600-24", "RS 705-9804", "Schrank", "4, 5", "CAD, BOM"),
    ("-X1", "Netzklemmen: 3 × N (UT 4 blau), 4 × PE (UT 4-PE)", "Phoenix UT 4 / UT 4-PE", "–", "Schrank, Schiene 1", "3, 11", "CAD (Name X1: P0812)"),
    ("-X2.1…-X2.3", "Hutschienen-Steckdosen 16 A: Mini-PC, ACE 1, ACE 2", "Phoenix EO-CF/UT 0804026", "RS 201-5195 (VPE 5)", "Schrank, Schiene 1", "4", "CAD, BOM"),
    ("-X3*", "24-V-Verteiler: 4 × +24 V (rot), 4 × +24V-S (orange), 6 × 0 V (blau)", "Phoenix UT 4", "–", "Schrank, Schiene 2", "5, 11", "CAD (Name X3 neu vergeben)"),
    ("-X4", "Klemmen Not-Halt-Kreis, 6 × UT 2,5 grau", "Phoenix UT 2,5", "–", "Schrank, Schiene 2", "6, 11", "CAD, E15 (Name X4)"),
    ("-X5*", "Feldklemmen, 24 × UT 2,5 grau", "Phoenix UT 2,5", "–", "Schrank, Schiene 3", "10, 12", "CAD, ANS (Name X5 neu vergeben)"),
    ("-X10", "Einbaubuchse M12, 8-polig, A-kodiert, Hinterwand M16 × 1,5, Litzen 0,5 m (NEU v21)", "Phoenix Contact SACC-DSI-M12FS-8CON-M16/0,5", "Art.-Nr. 1419690", "rechte Schrankseite, z 880", "6, 11", "F21, E15"),
    ("-S1", "Not-Halt-Taster, Pilz 38 rot, rastend, 1 Öffner + 1 Schließer (v21: im mobilen Bedienteil)", "Eaton C22-PV-K11-P1 in Aufbaugehäuse Eaton M22-I2", "RS 024-4537", "mobiles Bedienteil", "6", "F21, BOM"),
    ("-S2", "Start-Taster grün, 1 Schließer (v21: im mobilen Bedienteil)", "Eaton M22-D-G + M22-A + M22-K10", "RS 399-2671; M22-K10 Bürklin", "mobiles Bedienteil", "6", "F21, BOM"),
    ("-S3", "Kontakt-Pin Düsen-XY-Station (Öffner), JST-XH 2-pol", "Eigenbau (Zylinderstift Ø 3 auf Sternplatte)", "–", "Kammer, rechts neben dem Bett", "10", "ANS"),
    ("-A1", "Mini-PC (Kalico, Moonraker, Kameras), Netzteil eingebaut", "Beelink EQ14 (Intel N150, 16 GB / 500 GB)", "Geizhals (BOM)", "Schrank", "9", "CAD, BOM"),
    ("-A2", "USB-2.0-Hub 1:4 ohne Netzteil", "Hama 200121", "RS 230-6200", "Schrank", "9", "CAD, BOM"),
    ("-A2.2*", "USB-Hub aktiv 7-fach mit Netzteil (Vorschlag, offen)", "n. f.", "–", "Schrank", "9", "ANS, BOM"),
    ("-A3", "Steuerplatine, 160 × 100, Treibersockel leer", "BIGTREETECH Octopus Pro V1.1 (H723)", "3DJake (BOM)", "Schrank", "8", "CAD, BOM, P0812"),
    ("-A4", "INDX Link Board (Schalter USB/CAN auf USB), int. 4 A", "Bondtech INDX Link Board", "Bondtech (Development Kit)", "Schrank (offen: Dach)", "9", "CAD, BOM"),
    ("-A5", "INDX Smart Head (MCU SAME51, Induktionsheizung, Extruder TMC2240)", "Bondtech INDX Smart Head", "Bondtech", "Kopf", "9", "P0812, CFG"),
    ("-A6, -A7", "Filamentwechsler mit Trocknung, je 330 W, eigenes Netzteil", "Anycubic ACE 2 Pro", "eu.anycubic.com (BOM)", "ACE-Nische oben vorn", "4, 9", "CAD, BOM"),
    ("-A8", "Zusatz-MCU für 4 Fühler (aux), USB", "RP2040-Platine (RP2040-Zero o. ä.), Typ n. f.", "–", "Schrank*", "9, 10", "CFG"),
    ("-A9", "Tablet (lose, nur WLAN, lädt im Halter)", "Samsung Galaxy Tab A8", "–", "Halter linke Seitenwand", "9", "CAD"),
    ("-U1", "Pegelwandler 3,3 → 5 V auf Lochraster 100 × 64, 5 V aus Octopus", "2 × SN74HCT245N (-U1.1, -U1.2)", "RS 052-6228", "Schrank", "7", "CAD, BOM"),
    ("-G1…-G3", "Closed-Loop-Treiber Turm A / B / C, 24–50 V", "StepperOnline CL57T (F21); CAD v20: OMC CL57Y", "Kit 1-CL57Y-S30 (CAD)", "Schrank", "7", "F21, CAD"),
    ("-M1…-M3", "Schrittmotor NEMA 23 Closed Loop 2,0 Nm, Geber 1000 PPR, Haltebremse", "StepperOnline 23HS30-5004D-E1000-B280 o. gl.", "–", "Dach, Turm A / B / C", "7", "F21, Stückliste v21"),
    ("-Y1…-Y3", "Federkraft-Haltebremse 2,8 Nm / 24 V (hält stromlos), im Motor", "Teil von -M1…-M3", "–", "Dach", "7", "Stückliste v21"),
    ("-V1…-V4*", "Freilaufdioden an -Y1…-Y3 und -K4 (Annahme)", "n. f.", "–", "Schrank / Klemme", "7", "J3 (Forderung)"),
    ("-M4…-M6", "Motorlüfter 60 × 60 × 15, 24 V, Kugellager, bis 70 °C", "n. f.", "–", "Dach, an -M1…-M3", "10", "Stückliste v21, CFG"),
    ("-M7", "CPAP-Radialgebläse 24 V bürstenlos mit Regler (Bauart WM7040)", "WM7040", "–", "unter dem Dach", "10", "F21, Stückliste v21, CFG"),
    ("-M8", "Abluftlüfter 120 × 120 × 25, 24 V, geregelt", "n. f.", "–", "Abluftfilter hinten oben", "10", "Stückliste v21"),
    ("-M9", "Servo Abluftklappe, 5 V", "MG90S-Bauart", "–", "Abluftstutzen", "10", "Stückliste v21, CFG"),
    ("-M10", "Filterlüfter Schaltschrank 120 × 120 × 25, 24 V", "n. f. (E-Plan: Sunon 40 mm)", "–", "Schrankdeckel unten", "10", "CAD, CFG"),
    ("-E1", "Heizbett Silikonmatte Ø 400, 230 V, max. 800 W", "n. f. (Sponsoring offen)", "–", "Sockel, unter der Bettplatte", "4", "CAD, BOM, P0812"),
    ("-E2", "Kammerheizer mit Filter, PTC, 2 Lüfter, WLAN (ESP32-C3)", "BIQU Panda Breath", "–", "Kammer, rechte Seitenwand hinten", "4", "Stückliste v21, F21"),
    ("-E3", "LED-Leiste Dock 420, COB 24 V, 10 W/m", "n. f.", "–", "unter dem Dockholm", "10", "Stückliste v21, CFG"),
    ("-E4, -E5", "LED-Leisten Ring 570 links 190 / rechts 168, COB 24 V, 10 W/m", "n. f.", "–", "Ring 570", "10", "Stückliste v21, CFG"),
    ("-E6, -E7", "LED-Leisten Decke 2 × 334, COB 24 V, 20 W/m", "n. f.", "–", "unter dem Dach", "10", "Stückliste v21, CFG"),
    ("-B1…-B3", "Endschalter Turm A / B / C oben, Mikroschalter Öffner", "Omron D2F-01F", "RS 233-4115 (VPE 5)", "Turmköpfe", "7", "CAD, BOM, ANS"),
    ("-B4", "IR-Lichtschranke 3 mm, Becher Reinigung (NPN, 24 V)", "Adafruit Break-Beam", "–", "Reinigung links neben dem Bett", "10", "Stückliste v21, ANS"),
    ("-B5, -B6", "Kameras K1 (B0201, 120°) und K2 (B0200), USB 2.0 UVC", "Arducam B0201 / B0200", "Welectron (BOM)", "Kammer", "9", "CAD, BOM"),
    ("-B9*, -B10*", "Kameras K3 und K4 (B0201), USB 2.0 UVC (BMK neu vergeben)", "Arducam B0201", "Welectron (BOM)", "Kammer", "9", "Stückliste v21"),
    ("-B7", "Türkontakt Tür unten, Reed-Schalter 28 × 14 × 13 mit Magnet", "n. f.", "–", "Türanschlag unten", "6", "Stückliste v21, ANS"),
    ("-B8", "Türkontakt Tür oben (NEU v21), in Reihe mit -B7", "wie -B7", "–", "Türanschlag oben", "6", "F21"),
    ("-R1", "Temperaturfühler Bett, NTC 100k (Generic 3950)", "in der Heizmatte", "–", "Bett", "10", "CFG, P0812"),
    ("-R2", "Temperaturfühler Kammer oben, NTC 100k", "Prusa Thermistor NTC 100k (BOM)", "Prusa (BOM)", "unter Ring 1080 hinten", "10", "BOM, CFG"),
    ("-R3", "Temperaturfühler Dockholm, NTC 100k B3950", "n. f.", "–", "Dockholm", "10", "Stückliste v21, CFG"),
    ("-R4", "Temperaturfühler Kammer unten, NTC 100k B3950", "n. f.", "–", "neben dem Bett", "10", "Stückliste v21, CFG"),
    ("-R5…-R7", "Temperaturfühler Motor A / B / C, NTC 100k B3950", "n. f.", "–", "an -M1…-M3", "10", "Stückliste v21, CFG"),
    ("-R8", "Temperaturfühler Schaltschrank, NTC 100k B3950", "n. f.", "–", "Schrank oben rechts", "10", "CAD, CFG"),
    ("-R9", "Temperaturfühler Abluftstutzen, NTC 100k", "n. f.", "–", "Abluftstutzen", "10", "Stückliste v21"),
]

# Nr, von, nach, Signal, Leitung / Querschnitt, Aderfarbe, Länge, Hinweis / Quelle
KABEL = [
    ("W01", "Netzsteckdose 16 A (bauseits)", "-X0 C20", "L, N, PE", "3G1,5 mm², Kupplung C19*", "BN / BU / GNYE", "n. b.", "Zuleitung, Stecker nach Bedarf (P0812)"),
    ("W02", "-X0", "-F1:1/N, -X1:PE1", "L, N, PE", "1,5 mm² Einzeladern", "BK / BU / GNYE", "intern", "P0812 (dort Q1 → F1 → F2); v20: ein FI/LS"),
    ("W03", "-F1:2, -X1:N1, -X1:PE2", "-T1 L, N, PE", "L, N, PE", "3 × 1,0–1,5 mm²", "BK / BU / GNYE", "intern", "P0812; nicht über Not-Halt"),
    ("W04", "-F1:2 → -K1:1-2 → -K2 L1/T1", "-F5 → -E1; N; PE", "L, N, PE", "3 × 1,5 mm², am Bett Silikon", "BK / BU / GNYE", "n. b.", "800 W ≈ 3,5 A; durch den Sockel (CAD)"),
    ("W05", "-F1:2 → -K1:3-4 → -F6", "-E2 Panda Breath", "L, N (PE*)", "3 × 1,0 mm² (P0812); Gerät: Netzleitung 3 × 0,75, 1,1 m (CAD)", "BK / BU / GNYE", "1,1 m + Verl.", "Kupplung C7/C8 oder Verlängerung (CAD): Schutzklasse des Geräts prüfen"),
    ("W06", "-F1:2, -X1:N2, PE", "-X2.1…-X2.3", "L, N, PE", "1,5 mm² Einzeladern", "BK / BU / GNYE", "intern", "nicht über Not-Halt (CAD, PL 1.8)"),
    ("W07", "-T1 +V → -F3", "-X3:1…4 (+24 V)", "+24 V Dauer", "1,5 mm²", "RD", "intern", "Board, Lüfter, Licht, Not-Halt-Kreis (CAD)"),
    ("W08", "-T1 +V → -F4 → -K1:5-6", "-X3:5…8 (+24V-S)", "+24 V geschaltet", "2,5 mm²", "OG", "intern", "Treiber, INDX; P0812: über K3, v20: über -K1 5-6"),
    ("W09", "-T1 −V", "-X3:9…14 (0 V)", "0 V", "2,5 mm²", "BU (dunkelblau*)", "intern", "P0812"),
    ("W10", "-X3:2 → -X4:1 … -X4:4", "-K1:A1; -K1:A2 → -X3:14", "Not-Halt-Kreis 24 V", "0,5 mm²", "RD / BU*", "intern", "v21: Kreis läuft über -X10 / -W40 (kein Taster mehr in der Front)"),
    ("W11", "-X3:1, -X3:9", "-A3 POWER (VIN)", "+24 V, 0 V", "1,0 mm²", "RD / BU*", "intern", "Board bleibt bei Not-Halt an (P0812)"),
    ("W12", "-X3:6, -X3:10", "-A4 Schraubklemmen", "+24V-S, 0 V", "AWG18 (0,75 mm²)", "OG / BU*", "intern", "laut Bondtech, Board hat 4-A-Sicherung (P0812)"),
    ("W13", "-A4 Link Board", "-A5 Smart Head", "24 V, GND, Daten", "Bondtech Link-Kabel XT30 2+2, geschirmt", "RD / BK / YE / WH", "178 cm", "BOM (P0812: 100 cm); USB + Link zusammen ≤ 2 m: offen"),
    ("W14", "-A1 USB 2", "-A4 USB-C", "USB 12 Mbit/s", "USB-A auf USB-C, Datenkabel", "–", "1 m (BOM)", "siehe W13: mit 178 cm Link nur 0,22 m zulässig"),
    ("W15", "-A1 USB 1", "-A3 USB-C", "USB", "USB-A auf USB-C, Datenkabel", "–", "1 m (BOM)", "P0812, BOM (Deltaco)"),
    ("W16", "-A1 USB 3 → -A2", "-A6, -A7 (ACE), -B5, -B6 (K1, K2)", "USB 2.0", "USB 2.0 geschirmt; ACE: Universal ACE USB Cable (Molex 2×2 → USB-A); Kameras: Verlängerung 2 m", "–", "2 m (Kameras)", "CAD, BOM"),
    ("W17", "-A3 HB (PA1)", "-K2 A1+ / A2−", "SSR-Steuerung", "2 × 0,5 mm²", "RD / BU*", "intern", "SSR 3–32 V DC (P0812)"),
    ("W18", "-A3 TB (PF3)", "-R1 Bett-NTC", "Fühler", "2 × 0,25 mm² Silikon", "–", "n. b.", "P0812; über -X5:7/8*"),
    ("W19", "-A3 T1 (PF5)", "-R2 Kammer-NTC oben", "Fühler", "2 × 0,25 mm²", "–", "n. b.", "P0812; über -X5:9/10*"),
    ("W20", "-A3 FAN4 (PD14)", "-M10 Filterlüfter Schrank", "24 V PWM", "2 × 0,25 mm²", "RD / BK", "intern", "CFG; P0812: FAN0 PA8, CAD v18: FAN1 (Widerspruch)"),
    ("W21", "-A3 FAN5 (PD15) / HE0 (PA0) / HE3 (PB11)", "-E3 / -E4 + -E5 / -E6 + -E7", "24 V PWM, 3 Kanäle", "2 × 0,75 mm² Silikon (CAD)", "–", "n. b.", "CFG; P0812: ein Kanal FAN1 PE5, 2 × 0,5"),
    ("W22", "-X1:PE…", "Bettplatte, Rahmen (ZEP), Schrank, Bleche, Tür oben", "PE / Potentialausgleich", "≥ 1,5 mm² (P0812); PA-Leiter 2,5 / 4 mm²*", "GNYE", "n. b.", "v21: Alu-Bleche und beide Türen einbeziehen (Blatt 3)"),
    ("W23", "-A3 MOTOR0…2 (STEP, DIR, EN)", "-U1 Klemmen ein (16-pol)", "Signal 3,3 V", "0,25 mm²", "–", "intern", "P0812, CAD"),
    ("W24", "-U1 Klemmen aus (16-pol)", "-G1…-G3 PUL+, DIR+, ENA+; PUL−/DIR−/ENA− → 0 V", "Signal 5 V", "0,25 mm² verdrillt, geschirmt", "–", "intern", "P0812; DIP S3 = 5 V"),
    ("W25", "-G1…-G3 ALM+ / ALM−", "-A3 STOP3…5 (PG11…13), 0 V", "Alarm", "2 × 0,25 mm²", "–", "0,4 m", "ANS; nie 24 V an MCU-Pin"),
    ("W26", "-X3:5 / :6 / :7, -X3:10…12", "-G1…-G3 +VDC / GND", "+24V-S, 0 V", "1,5 mm² je Treiber", "OG / BU*", "intern", "P0812; später 48 V möglich"),
    ("W27", "-G1…-G3 A+, A−, B+, B−", "-M1…-M3", "Motorphasen", "4 × 0,75 mm² geschirmt", "laut Motor", "n. b.", "Schirm einseitig am Schrank-PE (P0812, PL 3.8); Leitungsstamm Dach"),
    ("W28", "-G1…-G3 ENC", "Geber in -M1…-M3", "Geber", "Encoderkabel aus dem Kit", "–", "n. b.", "getrennt von Motorleitung führen (PL 6.12)"),
    ("W29", "-A3 STOP0…2 (PG6, PG9, PG10) über -X5:1…6", "-B1…-B3", "Endschalter NC", "2 × 0,25 mm²", "–", "n. b.", "ANS (P0812: 3 × 0,25, Hall/optisch)"),
    ("W30", "-X4:1…6", "-X10 Stifte 1…6 (7, 8 isoliert)", "Not-Halt, Start, Meldung", "Litzen der Einbaubuchse 8 × 0,25 mm²*", "WH BN GN YE GY PK BU RD*", "0,5 m", "NEU v21; Phoenix 1419690"),
    ("W31", "-A3 STOP6 (PG14) über -X5:15/16", "-B7 → -B8 (Reihe)", "Türmeldung", "2 × 0,25 mm²", "–", "2,2 m + Tür oben*", "ANS; v21: zweiter Kontakt in Reihe"),
    ("W32", "-A3 STOP7 (PG15), +24 V, 0 V über -X5:17…19", "-B4 Lichtschranke Becher", "24 V, 0 V, Signal", "3 × 0,25 mm²", "–", "2,0 m", "ANS; Signal über Diode / Teiler"),
    ("W33", "-A3 PROBE (PB7), GND über -X5:13/14", "-S3 Kontakt-Pin", "Kontakt (Öffner)", "LiYY 2 × 0,25 mm²", "–", "ca. 1,6 m", "ANS"),
    ("W34*", "-K4:14, 0 V über -X5*", "-Y1…-Y3 Haltebremsen", "+24V-S, 0 V", "2 × 0,5 mm²*", "–", "n. b.", "NEU (Annahme): Ansteuerung nach J3"),
    ("W35", "-A3 FAN1 / FAN2 / FAN3 (PE5, PD12, PD13)", "-M4 / -M5 / -M6", "24 V PWM", "2 × 0,25 mm²*", "RD / BK", "n. b.", "CFG"),
    ("W36", "-A3 FAN0 (PA8); +24V-S*, 0 V", "-M7 CPAP-Regler", "PWM; 24 V", "Signal 0,25 mm²; Leistung n. f.*", "–", "n. b.", "CFG (PWM); Speisung nicht dokumentiert"),
    ("W37", "-A3 PB6 (Servo), 5 V, GND; Lüfterausgang n. f.", "-M9 Servo; -M8 Abluftlüfter", "PWM / 24 V", "3 × 0,25 / 2 × 0,25 mm²*", "–", "n. b.", "CFG (Servo); Pin -M8 nicht dokumentiert"),
    ("W38", "-A3 T2 (PF6), T3 (PF7)", "-R3 Dock, -R4 Kammer unten", "Fühler", "2 × 0,25 mm²*", "–", "n. b.", "CFG"),
    ("W39", "-A8 gpio26…29", "-R5…-R7 Motoren, -R8 Schrank", "Fühler", "2 × 0,25 mm²*", "–", "n. b.", "CFG (Pull-up 4,7 kΩ)"),
    ("W40", "-X10 (Schrank)", "mobiles Bedienteil -S1 / -S2", "8-polig", "M12 8-pol A-kodiert, PUR, Stecker – Leitung fest am Gehäuse (M16)", "1 WH, 2 BN, 3 GN, 4 YE, 5 GY, 6 PK, 7 BU, 8 RD*", "5 m", "NEU v21 (F21); Farben = übliche M12-Belegung, am Kabel prüfen"),
    ("W41", "-A1 USB 4 (-A2.2*)", "-B9, -B10 (K3, K4), -A8, ADXL, Eddy", "USB 2.0", "USB 2.0 geschirmt; Kameras Verlängerung 2 m; Eddy ≤ 3 m", "–", "s. Hinweis", "ANS: USB-Plätze fehlen, aktiver Hub offen"),
    ("W42*", "-X4:5", "Eingang n. f. an -A3 / -A8", "Meldung Not-Halt", "0,25 mm²*", "–", "intern", "F21 fordert die Meldung; Pin nicht dokumentiert"),
]

# Klemmenleisten: Klemme, intern (Schrank), extern / Ziel, Leitung, Blatt, Bemerkung
KLEMMEN = {
    "-X1  Netz 230 V (Schiene 1: 3 × UT 4 blau, 4 × UT 4-PE)": [
        ("N1", "-F1:N (Ausgang)", "-T1:N", "W03", "3, 4", ""),
        ("N2", "Brücke N1", "-X2.1 / -X2.2 / -X2.3 :N", "W06", "4", ""),
        ("N3", "Brücke N1", "-E1 Heizbett N; -E2 Kammerheizer N", "W04, W05", "4", "2 Leiter: zulässig? prüfen"),
        ("PE1", "Tragschiene / Montageplatte", "-X0:PE (Netz)", "W02", "3", ""),
        ("PE2", "", "-T1:PE", "W03", "3, 4", ""),
        ("PE3", "", "Bettplatte (-E1)", "W04 / W22", "3, 4", ""),
        ("PE4", "", "zentraler Erdungspunkt Rahmen (ZEP)", "W22", "3", ""),
        ("PE5*…PE8*", "ergänzen", "-X2.1…2.3 PE; -E2 PE; Schrankgehäuse / Deckel; Schirmschiene", "W05, W06, W22", "3", "4 PE-Klemmen im CAD reichen nicht*"),
        ("(L)", "keine L-Klemmen im CAD", "L-Verteilung an -F1:2 / -K1:1/3 gebrückt*", "W03–W06", "3, 4", "max. Leiterzahl je Klemme prüfen"),
    ],
    "-X3*  24-V-Verteiler (Schiene 2: UT 4 rot / orange / blau)": [
        ("1 (+24 V)", "-F3 Ausgang", "-A3 POWER +", "W11", "5", ""),
        ("2 (+24 V)", "Brücke", "-X4:1 Not-Halt-Kreis", "W10", "5, 6", ""),
        ("3 (+24 V)", "Brücke", "-X5:17 → -B4 Lichtschranke +", "W32", "5, 10", ""),
        ("4 (+24 V)", "Brücke", "-K4:A1* (Spule Bremsrelais); Reserve", "–", "5, 7", "Annahme*"),
        ("5 (+24V-S)", "-K1:6", "-G1 +VDC", "W26", "5, 7", ""),
        ("6 (+24V-S)", "Brücke", "-G2 +VDC; -A4 +24 V", "W26, W12", "5, 7, 9", "2 Leiter*"),
        ("7 (+24V-S)", "Brücke", "-G3 +VDC; -A3 BED-IN +*", "W26", "5, 7, 8", "BED-IN: Annahme*"),
        ("8 (+24V-S)", "Brücke", "-K4:11* → Bremsen; -M7 CPAP +*", "W34, W36", "5, 7, 10", "Annahme*"),
        ("9 (0 V)", "-T1 −V", "-A3 POWER − / BED-IN −", "W11", "5, 8", ""),
        ("10 (0 V)", "Brücke", "-G1 GND; -A4 GND", "W26, W12", "5, 7, 9", ""),
        ("11 (0 V)", "Brücke", "-G2 GND", "W26", "5, 7", ""),
        ("12 (0 V)", "Brücke", "-G3 GND", "W26", "5, 7", ""),
        ("13 (0 V)", "Brücke", "-Y1…-Y3 Bremsen −*; -M7 CPAP −*; -X5:18", "W34, W36, W32", "5, 7, 10", "Annahme*"),
        ("14 (0 V)", "Brücke", "-K1:A2; -X4:6", "W10", "5, 6", ""),
    ],
    "-X4  Not-Halt-Kreis (Schiene 2: 6 × UT 2,5 grau)": [
        ("1", "-X3:2 (+24 V, über -F3)", "-X10:1 → -S1:11", "W10 / W30", "6", "Belegung 1…6 neu für v21*"),
        ("2", "Brücke nach 3; -K1:7", "-X10:2 ← -S1:12", "W30", "6", "nach Not-Halt"),
        ("3", "Brücke von 2", "-X10:5 → -S2:13", "W30", "6", "Start"),
        ("4", "-K1:A1; -K1:8", "-X10:6 ← -S2:14", "W30", "6", "Selbsthaltung parallel zu -S2"),
        ("5", "Eingang n. f.* (-A3 / -A8)", "-X10:3 → -S1:23", "W42 / W30", "6", "Meldung an Klipper"),
        ("6", "-X3:14 (0 V)", "-X10:4 ← -S1:24", "W30", "6", ""),
    ],
}
X5 = [  # Klemme, intern (Board), extern, Leitung, Blatt, Quelle
    ("1", "-A3 STOP0 PG6", "-B1 Endschalter Turm A", "W29", "7", "ANS"), ("2", "-A3 GND", "-B1", "W29", "7", "ANS"),
    ("3", "-A3 STOP1 PG9", "-B2 Endschalter Turm B", "W29", "7", "ANS"), ("4", "-A3 GND", "-B2", "W29", "7", "ANS"),
    ("5", "-A3 STOP2 PG10", "-B3 Endschalter Turm C", "W29", "7", "ANS"), ("6", "-A3 GND", "-B3", "W29", "7", "ANS"),
    ("7*", "-A3 TB PF3", "-R1 Bett-NTC", "W18", "10", "CAD nennt R1/R2, Nummer Annahme"), ("8*", "-A3 GND", "-R1", "W18", "10", "Annahme"),
    ("9*", "-A3 T1 PF5", "-R2 Kammer-NTC oben", "W19", "10", "Annahme"), ("10*", "-A3 GND", "-R2", "W19", "10", "Annahme"),
    ("11*", "-K4:14 (Bremse +)", "-Y1…-Y3 BK+", "W34", "7", "Annahme"), ("12*", "-X3:13 (0 V)", "-Y1…-Y3 BK−", "W34", "7", "Annahme"),
    ("13", "-A3 PROBE PB7", "-S3 Kontakt-Pin", "W33", "10", "ANS"), ("14", "-A3 GND", "-S3", "W33", "10", "ANS"),
    ("15", "-A3 STOP6 PG14", "-B7 Türkontakt unten", "W31", "6", "ANS"), ("16", "-A3 GND", "-B8 Türkontakt oben (Reihe)", "W31", "6", "ANS + F21"),
    ("17", "-X3:3 (+24 V)", "-B4 Lichtschranke +", "W32", "10", "ANS"), ("18", "-X3:13 (0 V)", "-B4 0 V", "W32", "10", "ANS"),
    ("19", "-A3 STOP7 PG15 (über Diode / Teiler)", "-B4 Signal (NPN)", "W32", "10", "ANS"),
    ("20…24", "frei / offen", "CAD: „Lüfter, Licht“ – Belegung nicht festgelegt", "–", "10", "24 Klemmen reichen nicht für alle Feldleitungen"),
]
M12 = [  # Stift, Ader (üblich), Funktion, Bedienteil, Schrank
    ("1", "WH*", "Not-Halt-Kreis hin (+24 V)", "-S1:11 (Öffner)", "-X4:1"),
    ("2", "BN*", "Not-Halt-Kreis zurück", "-S1:12 (Öffner)", "-X4:2"),
    ("3", "GN*", "Meldung Not-Halt an Klipper", "-S1:23 (Schließer)", "-X4:5"),
    ("4", "YE*", "Meldung, Bezug 0 V", "-S1:24 (Schließer)", "-X4:6"),
    ("5", "GY*", "Start hin", "-S2:13 (Schließer)", "-X4:3"),
    ("6", "PK*", "Start zurück (Selbsthaltung -K1)", "-S2:14 (Schließer)", "-X4:4"),
    ("7", "BU*", "frei", "isoliert", "isoliert"),
    ("8", "RD*", "frei", "isoliert", "isoliert"),
]
DURCHF = [  # Durchführung, Ort, Leitungen
    ("6 × Kabelverschraubung M20 × 1,5", "rechte Schrankseite: 3 oben (z 960 / 1005 / 1050), 3 unten (z 170 / 215 / 260)", "oben: Leitungen aus dem Dach (Motor, Geber, Bremse, Endschalter, Kopf, Kameras, Licht, Fühler); unten: aus dem Sockel (Bett, Kammerheizer, Station)"),
    ("Einbaubuchse -X10 (Bohrung Ø 16,2)", "rechte Schrankseite, z 880; Parkhalter z 700", "-W40 mobiles Bedienteil (steckbar, kein Brückenstecker)"),
    ("-X0 Gerätestecker C20", "Schrankboden", "-W01 Netzzuleitung"),
    ("Kabeldurchführungsrahmen geteilt 36 × 74 mit Tüllen", "Rückwand oben (z 1217), v21: Alublech statt Scheibe", "Leitungsstamm Dach → Kanal außen → Schrank"),
    ("Tüllen im Boden (2 ×) / Sockelkanal", "Bodenblech, hinterer Längsholm", "Bettheizung, Fühler, Kamera K3, Station, Kammerheizer"),
    ("Tülle im Deckenblech, Seilbuchse PTFE", "Dach", "Deckenlicht, Kamera K1; Seil des Federzugs (v21: Federzug innen)"),
]

AENDERUNGEN = [
    ("1", "Not-Halt -S1 und Start -S2 im mobilen Bedienteil (Eaton M22-I2), Leitung M12 8-polig 5 m, Einbaubuchse -X10 an der rechten Schrankseite. Kein Brückenstecker: ohne Bedienteil kein Start. Front ohne Bedienelemente.", "6, 11"),
    ("2", "Zweiter Türkontakt -B8 (obere Tür) in Reihe mit -B7 an STOP6 (PG14).", "6"),
    ("3", "Hülle aus Alublech: Potentialausgleich aller Bleche, des Dachs, des Bodens und der oberen Tür an den Rahmen (zentraler Erdungspunkt).", "3"),
    ("4", "Nur noch Plan 1 (3 Türme, 3 × NEMA 23 Closed Loop, festes Bett). Plan 2 (6 × NEMA 17, Kopf kippt) entfällt.", "–"),
    ("5", "Antriebe mit Federkraft-Haltebremse 24 V (seit v20): Bremsenansteuerung mit Freilaufdiode ergänzt (Annahme*).", "7"),
    ("6", "Schaltgeräte nach CAD v20: ein FI/LS -F1 statt Q1 + F1 + F2; -K1 mit 4 Schließern schaltet auch +24V-S (K3 entfällt); Netzteil HRPG-600-24; Steckdosen -X2.1…2.3.", "3, 4, 5"),
    ("7", "Kammerheizer Panda Breath über -K1 3-4 und -F6; Leistung 300 W (Stückliste v21) oder 450 W (Faktenblatt v21) offen, kein zweiter Heizer. CPAP-Ansaugung und Federzug v21: elektrisch unverändert.", "4, 10"),
    ("8", "10 Werkzeugplätze: T1–T4, Stift (T0), Sondermodul (T9), T5–T8 (nur Hinweis, Werkzeuge ohne eigene Verdrahtung).", "2"),
    ("9", "Pinbelegung des Octopus Pro nach printer.cfg (09.12.) und ANSCHLUSS.md (10.12.) vollständig eingetragen; 4 Kameras, AUX-MCU, 3 Lichtkanäle.", "8, 9, 10"),
]

ANNAHMEN = [
    ("A1", "Klemmenleisten-Namen -X3 (24 V) und -X5 (Feld) sowie alle Klemmennummern in -X1, -X3, -X4, -X5:7…12 sind neu vergeben. Das CAD nennt nur Typ und Anzahl; belegt sind Feld 1–6, 13–19 (ANSCHLUSS.md)."),
    ("A2", "-K1: Kontakt 7-8 als Selbsthaltung (Plan 08.12.: „13-14“). Belegt sind 1-2 Bett (Prüfliste 1.5), 5-6 +24V-S (CAD); 3-4 Kammerheizer folgt dem Plan 08.12."),
    ("A3", "Reihenfolge -T1 → -F4 → -K1 5-6 → +24V-S nach Kabelliste W08 vom 08.12. Die Prüfliste 1.3 misst „an -F4 Ausgang“: dann am Klemmenblock -X3:5…8 messen."),
    ("A4", "Kontaktnummern der Taster: -S1 Öffner 11-12 (Prüfliste), Schließer 23-24; -S2 13-14. Am Gerät prüfen (Eaton: .1/.2 und .3/.4)."),
    ("A5", "Meldekontakt -S1 (M12 Stifte 3–4) schaltet gegen 0 V auf einen freien Eingang mit Pull-up. Der Eingang ist nicht festgelegt: STOP0–7 sind belegt, frei wäre z. B. ein GPIO der AUX-MCU -A8."),
    ("A6", "Bremsen -Y1…-Y3: gemeinsames Koppelrelais -K4, Kontakt in +24V-S (fällt bei Not-Halt ab), Spule an einem freien Ausgang des Octopus (nicht festgelegt; HE1 PA3 ist laut printer.cfg für Bett Zone 2 vorgesehen), Freilaufdioden -V1…-V4. Quelle ist nur die Forderung in JETZT3; Relaistyp, Diodentyp, Ausgang und Makros fehlen."),
    ("A7", "Speisung des CPAP-Gebläses -M7 aus +24V-S (Leistungsverbraucher, bei Not-Halt aus). Dokumentiert ist nur der PWM-Eingang an FAN0 (PA8)."),
    ("A8", "BED-IN des Octopus aus +24V-S, damit die SSR-Steuerung bei Not-Halt spannungslos ist (abgeleitet aus Prüfliste 1.4 „Steuerung über +24V-S bzw. Octopus aus“)."),
    ("A9", "MOTOR-POWER des Octopus bleibt unbeschaltet (Treiber extern). Der Plan vom 08.12. hatte MOTOR-PWR an +24 V geschaltet gezeichnet."),
    ("A10", "Schutzleiter: Rahmen als zentraler Erdungspunkt (ZEP), Bleche über Kontaktscheiben oder Erdungslaschen, obere Tür über Erdungsband am Scharnier; Leiter 2,5 mm² geschützt / 4 mm² ungeschützt (DIN VDE 0100-540). Zusätzliche PE-Klemmen PE5…PE8."),
    ("A11", "Untere Tür aus Polycarbonat: Erdungsband nur, wenn leitfähige Teile (Rahmen, Griff, Verschlüsse) berührbar und im Fehlerfall unter Spannung geraten können. Die Prüfliste 6.1 verlangt die Messung „Tür (Scharnier)“."),
    ("A12", "0 V der 24-V-Seite ist an einer Stelle mit PE verbunden (PELV). Nicht dokumentiert; Entscheidung der Elektrofachkraft."),
    ("A13", "Netzzuleitung mit Kupplung C19 passend zum Gerätestecker C20; Länge und Steckertyp am Aufstellort."),
    ("A14", "Aderfarben der M12-Leitung nach üblicher Belegung 8-polig (WH, BN, GN, YE, GY, PK, BU, RD); Litzenquerschnitt der Einbaubuchse 0,25 mm². Am Teil prüfen."),
    ("A15", "Geberanschluss EA+/EA−/EB+/EB−/VCC/EGND und Treiberklemmen nach CL57T-Handbuch V4.0 (das CL57Y-Handbuch war laut Plan 08.12. nicht abrufbar)."),
    ("A16", "ENA der Treiber ist gezeichnet (Plan 08.12., Pegelwandler 16-polig). Die Software empfiehlt, ENA nicht anzuschließen (printer.cfg)."),
    ("A17", "Kameras K3 / K4 erhalten die neuen Kennzeichen -B9 / -B10; Lüfter und Gebläse -M4…-M9, Fühler -R3…-R9, Licht -E3…-E7 sind ebenfalls neu vergeben."),
    ("A18", "Querschnitte der neuen Kleinleitungen (W34–W39, W42) mit 0,25 / 0,5 mm² wie die vergleichbaren Leitungen im Plan 08.12."),
    ("A19", "Aderfarbe 0 V dunkelblau, +24 V rot, +24V-S orange (wie die Klemmenfarben im CAD); EN 60204-1 empfiehlt für DC-Steuerstromkreise Blau."),
    ("A20", "AUX-MCU -A8 sitzt im Schaltschrank und hängt an USB (printer.cfg nennt nur „RP2040-Zero o. ä.“)."),
]

WIDERSPRUECHE = [
    ("W1", "Mehrblättriger E-Plan „DTC_E-Plan_Plan1_NEMA23.pdf“ (Blatt 1–8), auf den CAD, BOM und Prüfliste verweisen, liegt nicht vor.", "Inhalt nur indirekt aus CAD v18/v20, BOM und Prüfliste übernommen."),
    ("W2", "Schutz: Plan 08.12. Q1 Hauptschalter + F1 FI + F2 LS B16; CAD v20: ein FI/LS -F1 (Hager ADS916D), zugleich Hauptschalter.", "CAD v20 gezeichnet. Trenneigenschaft / Abschließbarkeit prüfen."),
    ("W3", "+24 V geschaltet: Plan 08.12. über DC-Relais K3 30 A; CAD v20: über -K1 Kontakt 5-6, K3 gibt es nicht.", "CAD v20 gezeichnet. DC-Schaltvermögen des 22.34 bei 24 V / 20 A prüfen."),
    ("W4", "Treiber: Faktenblatt v21 „CL57T“; CAD v20/v21 (Stückliste v21) und BOM „OMC CL57Y“ (Kit 3 Nm).", "OFFEN: im Plan „CL57T / CL57Y (offen)“. Klemmenbezeichnungen nach CL57T-Handbuch (A15)."),
    ("W5", "Motor: Faktenblatt v21 / Stückliste v21 2,0 Nm mit Bremse (23HS30-5004D-E1000-B280); Plan 08.12., BOM, CL57Y-Kit und 04_ELEKTRIK.md 3 Nm.", "OFFEN: „2,0 Nm (oder 3 Nm, offen)“ eingetragen. Bremse nur beim 2,0-Nm-Motor belegt."),
    ("W6", "Kammerheizer: Stückliste v21 Panda Breath PTC 300 W (Betrieb 330 W); Faktenblatt v21 „rund 450 W nutzbar“; BOM / printer.cfg noch PTC 400 W über SSR an HE2 (in printer.cfg PB10, am Board V1.1 ist HE2 = PB0).", "OFFEN: „300 W / 450 W (offen)“. Gezeichnet über -K1 3-4 und -F6 T 2 A ohne Octopus-Ausgang. Bei 450 W rund 2,0 A: -F6 prüfen."),
    ("W7", "Bett: Stückliste v21 (Leitung_Bett, Fühler Bett Zone 1/2 je mit Thermosicherung 152 °C), printer.cfg und BOM nennen 2 Zonen (HE1 PA3, Fühler T0 PF4); im Schrank (CAD) nur ein SSR -K2, Heizmatte im CAD einteilig Ø 400.", "Eine Zone gezeichnet, Zone 2 gestrichelt als „laut Software/Stückliste, Hardware im Schrank fehlt (offen)“."),
    ("W8", "Thermoschutz Bett -F5: Plan 08.12. / BOM KSD301 125–135 °C; Stückliste v21 Thermosicherung 152 °C je Zone (einmalig auslösend oder Thermoschalter?).", "Beide Werte genannt, offen (Prüfliste 2.2)."),
    ("W9", "Schranklüfter -M10: Plan 08.12. FAN0 (PA8), CAD v18 „an FAN1“, printer.cfg FAN4 (PD14). E-Plan: Sunon 40 mm, CAD: 120 mm.", "printer.cfg gezeichnet (PA8 = CPAP-PWM, PE5 = Motorlüfter A)."),
    ("W10", "Licht: Plan 08.12. ein Kanal an FAN1 (PE5); printer.cfg drei Kanäle PD15, PA2, PB11.", "Drei Kanäle gezeichnet, der Ring aber an HE0 = PA0 (Board V1.1, siehe W11)."),
    ("W11", "licht_ring: printer.cfg (JETZT) legt den LED-Ring auf PA2 und die Kammer auf PB10. Das Board ist laut printer.cfg ein Octopus Pro V1.1 (H723). Nach der Klipper-Konfiguration generic-bigtreetech-octopus-pro-v1.1.cfg (am 15.12.2026 nachgelesen) ist dort HE0 = PA0, HE2 = PB0 und PA2 das Enable des Treibersockels MOTOR3; PA2 und PB10 gelten nur für das Board V1.0. Der Plan vom 08.12. (PA2 = Enable DRV3) war also richtig.", "Im Plan nach der Hardware V1.1 gezeichnet: LED-Ring an Klemme HE0 = PA0, HE2 = PB0. Für Tom (nur melden, nichts geändert): in printer.cfg licht_ring auf PA0 und chamber auf PB0 umstellen, sonst schaltet der Ring nicht."),
    ("W12", "USB-Hub: CAD v20 Hama 4-fach passiv (-A2); ANSCHLUSS.md / BOM: Plätze reichen nicht, aktiver 7-fach-Hub vorgeschlagen.", "Beide gezeichnet, zweiter Hub als -A2.2*."),
    ("W13", "INDX: USB-Kabel + Link-Kabel zusammen ≤ 2 m (Bondtech), Link-Kabel 178 cm nötig, USB-Kabel 1 m bestellt.", "Offen: Mini-PC / Link Board ans Dach oder CAN-Betrieb."),
    ("W14", "Bedienung: BOM nennt Touch-Display 13,3 Zoll HDMI; Stückliste v21 nennt loses Tablet im WLAN.", "Tablet gezeichnet (jüngere Hardware-Quelle)."),
    ("W15", "Endschalter: Plan 08.12. 3-adrig Hall / optisch; ANSCHLUSS.md / BOM Omron D2F-01F Öffner, 2-adrig.", "D2F-01F gezeichnet."),
    ("W16", "Türkontakt: Reed (Stückliste v21) oder Mikroschalter (ANSCHLUSS.md); nur Meldung / Pause, kein Sicherheitsschalter.", "Reed gezeichnet. Die Tür schaltet hardwareseitig nichts ab."),
    ("W17", "Werkzeugnummern: Faktenblatt v21 T0 = Stift, T9 = Sondermodul; Software teils T9 = Reserve / Ersatzkopf.", "Faktenblatt v21 übernommen (nur Hinweis auf Blatt 2)."),
    ("W18", "Mobiler Not-Halt: elek15 (v15) Schlegel-Bedienteil mit 2 Öffnern und Brückenstecker; v21: Eaton, 1 Öffner + 1 Schließer, kein Brückenstecker.", "v21 gezeichnet: einkanaliger Not-Halt-Kreis."),
    ("W19", "Stückliste v21 führt noch „Schalter Schublade“ und „Lichtschranke am Fallschacht“; laut OFFENE_ANNAHMEN entfallen Fallschacht und Schublade (Becher).", "Lichtschranke Becher an PG15 gezeichnet, Schubladenschalter nicht."),
    ("W20", "Im CAD-Stand v20/v21 gibt es kein Teil „Octopus“ (LIESMICH v21, Stückliste v21); BOM, Plan 08.12. und printer.cfg setzen den BTT Octopus Pro V1.1 voraus. BOARD_ANSCHLUSS.md: noch kein Board gekauft.", "Octopus Pro als -A3 gezeichnet und als „im CAD nicht vorhanden“ markiert."),
    ("W21", "Antriebsspannung: Faktenblatt / CAD 24 V (Treiber 24–50 V); Plan 08.12. „später 48 V möglich“, Prüfung nennt 24 V oder 48 V als offen.", "24 V gezeichnet (einziges Netzteil -T1 24 V), 48 V als offen markiert; bei 48 V eigenes Netzteil und eigene Absicherung nötig."),
    ("W22", "Kammerheizer-Steuerung: printer.cfg regelt „chamber“ über HE2 (in printer.cfg PB10, am Board V1.1 ist HE2 = PB0) + Fühler T1; v20/v21 nutzt den Panda Breath mit eigener Regelung (WLAN) an -K1 3-4, ohne Octopus-Ausgang.", "Panda Breath gezeichnet, HE2 als „laut Software, ohne Hardware“."),
]

OFFEN = [
    ("E1", "Gesamtprüfung nach DIN VDE 0100-600 (Schutzleiter ≤ 0,3 Ω je Punkt, Isolation ≥ 1 MΩ, FI-Auslösung ≤ 300 ms) und Abnahme mit Protokoll; Prüfliste 8, Abschnitt 6."),
    ("E2", "Schutzleiterkonzept v21: Kontaktierung der eloxierten Profile und der Alu-Bleche (Kontaktscheiben, Erdungslaschen), Erdungsband der oberen Tür, Zahl der PE-Klemmen (CAD: 4), Querschnitte."),
    ("E3", "Not-Halt: einkanalig, ohne Sicherheitsrelais und ohne Rückführkreis. Performance Level nach EN ISO 13849-1 und Eignung des Installationsschützes bewerten; Stopp-Kategorie 0. Abziehbares Bedienteil: EN ISO 13850 (unwirksamer Not-Halt darf nicht wie ein wirksamer aussehen), Parkhalter am Schrank."),
    ("E4", "-K1 Finder 22.34: DC-Schaltvermögen des Kontakts 5-6 (24 V, bis 20 A), Einschaltstrom der Treiber; Kontakt 7-8 als Selbsthaltung."),
    ("E5", "-F4 Hager MBN120 B20 an DC 24 V (laut Shop bis 60 V DC): Datenblatt prüfen. Kurzschlussstrom des HRPG-600-24 (27 A) reicht kaum zum magnetischen Auslösen eines B20."),
    ("E6", "-F6 T 2 A bei 450 W Kammerheizer (rund 2,0 A, Einschaltstrom PTC); Schutzklasse und Netzstecker des Panda Breath (C7/C8 hat keinen Schutzleiter)."),
    ("E7", "L-Verteilung ohne Durchgangsklemmen (Brücken an -F1 / -K1): Leiterzahl je Klemme, ggf. L-Klemmen ergänzen. Querschnitt 1,0 mm² hinter B16 nur mit -F6."),
    ("E8", "Thermoschalter -F5: Ansprechtemperatur festlegen (125–135 °C oder 152 °C), Schaltvermögen 230 V / 3,5 A, Befestigung an der Matte."),
    ("E9", "Bremsenansteuerung -K4 / -Y1…-Y3 festlegen (Relaistyp, Ausgang, Dioden, Strom je Bremse laut Datenblatt, Bremsverzug) und mit Tom die Makros abstimmen."),
    ("E10", "CPAP -M7: Stromaufnahme und Speisung (eigene Absicherung nötig?); Abluftlüfter -M8 und Fühler -R9: Ausgang / Eingang fehlen."),
    ("E11", "Feldklemmen -X5: 24 Klemmen reichen nicht für alle Feldleitungen (Licht, Lüfter, Fühler, Bremsen). Steckbar direkt am Board oder Leiste erweitern."),
    ("E12", "0 V / PE-Verbindung (PELV oder SELV), Schirmauflage der Motor- und Signalleitungen (Schirmschiene am Schrankeingang)."),
    ("E13", "Leistungsbilanz 230 V: Bett 800 W + Kammerheizer 450 W + Netzteil 648 W + 2 × ACE 330 W + Mini-PC ≈ 2,6 kW (rund 11–12 A) an B16; Zuleitung 3 × 1,5 mm², Länge und Verlegeart."),
    ("E14", "Software (Tom, nur melden): licht_ring in printer.cfg an PA2 statt PA0 und chamber an PB10 statt PB0 (Board V1.1, siehe W11), Eingang für die Not-Halt-Meldung, Kammer-SSR und Bett-Zone 2 ohne Hardware, Türkontakt jetzt zwei Kontakte in Reihe, Dock-Reihenfolge v21."),
    ("E15", "INDX-Leitungslänge USB + Link ≤ 2 m: Einbauort von -A1 / -A4 oder CAN-Betrieb entscheiden."),
]


# =====================================================================================
# NACHTRAG 15.12.2026 mittags: Messprotokoll DTC_v20 (Punkt 5 Elektrik) und Werkzeugbelegung (Tom, dauerhaft)
# WERKZEUG-/DUESENBELEGUNG: T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm (Platz = Nummer + 1 von links)
# MP = Messprotokoll DTC_v20 vom 15.12.2026; CFG10 = printer.cfg-Kopie vom 10.12. (Arbeitsordner dtc-arbeit2/jetzt/klipper)
# =====================================================================================
BELEGUNG = "T0 0,25 mm · T1 0,5 mm · T2 0,5 mm · T3 0,5 mm · T4 leer · T5 Stift · T6 0,5 mm · T7 0,5 mm · T8 0,5 mm · T9 1,0 mm"


def _ersetze(liste, key, neu):
    for i, r in enumerate(liste):
        if r[0] == key:
            liste[i] = neu; return
    raise KeyError(key)


def _nach(liste, key, neue):
    i = [r[0] for r in liste].index(key)
    liste[i + 1:i + 1] = list(neue)


# ---- Geräte
_ersetze(GERAETE, "-E1", ("-E1", "Heizbett Silikonmatte Ø 400, 230 V, ZWEI Heizkreise: -E1.1 Zone 1 innen, -E1.2 Zone 2 außen, zusammen max. 800 W*", "n. f. (Sponsoring offen; zweikreisig bestellen)", "–", "Sockel, unter der Bettplatte", "4", "CAD, BOM, CFG, Stückliste v21, MP"))
_nach(GERAETE, "-F6", [("-F7", "Thermoschalter Öffner in Reihe zu Bett Zone 2 (wie -F5)", "KSD301 NC (Temperatur wie -F5, E8)", "eBay (BOM)", "an der Heizmatte, Zone 2", "4", "Stückliste v21 (je Zone), MP"),
                       ("-F8*", "Sicherungsklemme 5 × 20 mit T 4 A: CPAP-Gebläse -M7 an +24V-S (eigener Abzweig)", "Phoenix UK 5-HESI + Littelfuse T 4 A", "–", "Schrank, Schiene 2", "5", "MP, WM7040-Treiber 3 A dauernd")])
_nach(GERAETE, "-X5*", [("-K5*", "Halbleiterrelais Bett Zone 2 (wie -K2), Nullpunkt, Kühlkörper", "RS1A23D40 + Kühlkörper 1 K/W (wie -K2)", "wie -K2", "Schrank, Schiene 1 neben -K2", "4", "CFG (HE1 PA3), MP")])
_ersetze(GERAETE, "-R1", ("-R1", "Temperaturfühler Bett Zone 1, NTC 100k (Generic 3950)", "in der Heizmatte, Zone 1", "–", "Bett", "10", "CFG, P0812"))
_nach(GERAETE, "-R9", [("-R10*", "Temperaturfühler Bett Zone 2, NTC 100k (Generic 3950)", "in der Heizmatte, Zone 2", "–", "Bett", "10", "CFG (T0 PF4), Stückliste v21, MP")])

# ---- Kabel
_ersetze(KABEL, "W04", ("W04", "-F1:2 → -K1:1-2 → -K2 L1/T1", "-F5 → -E1.1; N; PE", "L, N, PE", "3 × 1,5 mm², am Bett Silikon", "BK / BU / GNYE", "n. b.", "Zone 1; Bett gesamt 800 W ≈ 3,5 A; durch den Sockel (CAD)"))
_nach(KABEL, "W04", [("W04.2", "-K1:2 (Brücke) → -K5 L1/T1", "-F7 → -E1.2; N", "L, N", "2 × 1,5 mm² Silikon (im Sockel mit W04)*", "BK / BU", "n. b.", "NEU (MP): Bett Zone 2")])
_ersetze(KABEL, "W17", ("W17", "-A3 HB (PA1)", "-K2 A1+ / A2−", "SSR-Steuerung Zone 1", "2 × 0,5 mm²", "RD / BU*", "intern", "SSR 3–32 V DC (P0812); CFG [heater_bed]"))
_nach(KABEL, "W17", [("W17.2", "-A3 HE1 (PA3)", "-K5 A1+ / A2−", "SSR-Steuerung Zone 2", "2 × 0,5 mm²", "RD / BU*", "intern", "NEU (MP); CFG [heater_generic bed_zone2]")])
_ersetze(KABEL, "W18", ("W18", "-A3 TB (PF3)", "-R1 Bett-NTC Zone 1", "Fühler", "2 × 0,25 mm² Silikon", "–", "n. b.", "P0812; über -X5:7/8*"))
_nach(KABEL, "W18", [("W18.2", "-A3 T0 (PF4)", "-R10 Bett-NTC Zone 2", "Fühler", "2 × 0,25 mm² Silikon", "–", "n. b.", "NEU (MP); über -X5:20/21*; CFG bed_zone2")])
_i = [r[0] for r in KABEL].index("W25")
KABEL[_i:_i + 1] = [("W25.1", "-G1 ALM+ / ALM−", "-A3 STOP3 (PG11), 0 V", "Alarm Treiber Turm A", "2 × 0,25 mm²", "–", "0,4 m", "ANS; nie 24 V an MCU-Pin; MP: alle 3 Ziele einzeln"),
                    ("W25.2", "-G2 ALM+ / ALM−", "-A3 STOP4 (PG12), 0 V", "Alarm Treiber Turm B", "2 × 0,25 mm²", "–", "0,4 m", "ANS"),
                    ("W25.3", "-G3 ALM+ / ALM−", "-A3 STOP5 (PG13), 0 V", "Alarm Treiber Turm C", "2 × 0,25 mm²", "–", "0,4 m", "ANS")]
_ersetze(KABEL, "W36", ("W36", "-A3 FAN0 (PA8); -X3:8 (+24V-S) → -F8 T 4 A; -X3:13 (0 V)", "-M7 CPAP-Regler", "PWM; 24 V", "Signal 0,25 mm²; Leistung 2 × 0,75 mm²*", "–", "n. b.", "CFG (PWM); MP: eigener Abzweig, max. 3 A (Treiber WM7040)"))

# ---- Klemmen -X5
_i = [r[0] for r in X5].index("20…24")
X5[_i:_i + 1] = [("20*", "-A3 T0 PF4", "-R10 Bett-NTC Zone 2", "W18.2", "10", "NEU (MP)"), ("21*", "-A3 GND", "-R10", "W18.2", "10", "NEU (MP)"),
                 ("22…24", "frei / offen", "CAD: „Lüfter, Licht“ – Belegung nicht festgelegt", "–", "10", "24 Klemmen reichen nicht für alle Feldleitungen")]

# ---- Änderungen, Widersprüche, Offen
_ersetze(AENDERUNGEN, "8", ("8", "10 Werkzeugplätze, Belegung (Tom 15.12., dauerhaft): " + BELEGUNG + ". Platz = Nummer + 1 von links. Werkzeuge ohne eigene Verdrahtung.", "2"))
AENDERUNGEN += [("10", "Nachtrag 15.12. (Messprotokoll DTC_v20): Bett zweikreisig wie printer.cfg und Stückliste: -K5, -F7, -R10, -E1.2, -W04.2, -W17.2, -W18.2.", "4"),
                ("11", "Treiber-Alarme als drei Leitungen -W25.1…3 (STOP3…5); CPAP -M7 eigener Abzweig -F8 T 4 A; Leistungsbilanz 24 V und Abgleich mit printer.cfg als eigene Blätter.", "5")]
_ersetze(WIDERSPRUECHE, "W7", ("W7", "Bett: Stückliste v21 (Fühler Bett Zone 1/2 je mit Thermosicherung), printer.cfg und BOM nennen 2 Zonen (HE1 PA3, Fühler T0 PF4); im Schrank (CAD) nur ein SSR -K2, Heizmatte im CAD einteilig Ø 400.", "ENTSCHIEDEN 15.12. (Messprotokoll): zwei Zonen gezeichnet (-K5, -F7, -R10). CAD-Schrank: -K5 neben -K2 nachtragen."))
_ersetze(WIDERSPRUECHE, "W17", ("W17", "Werkzeugnummern: Faktenblatt v21 (Nacht 14./15.12.) T0 = Stift, T9 = Sondermodul.", "ERSETZT durch Toms Belegung vom 15.12.: " + BELEGUNG + "."))
WIDERSPRUECHE += [("W23", "Kammerheizer (MP W04/W05): printer.cfg regelt [heater_generic chamber] über HE2 (PB10, Board V1.1: PB0) mit SSR; Hardware v21 ist der Panda Breath mit eigener Regelung an -K1 3-4 / -F6, kein Octopus-Ausgang.",
                   "Hardware bleibt (Panda Breath, nur Netz über -K1). printer.cfg ändern (Tom): kein heater_generic an HE2, Kammer über die Panda-Schnittstelle (WLAN, z. B. Projekt pandabreath-klipper) oder nur als temperature_sensor; HE2 frei."),
                  ("W24", "Schranklüfter / Licht (MP W20/W21): E-Plan -M10 an FAN4 PD14, Licht Dock PD15, Ring HE0 PA0, Decke HE3 PB11; printer.cfg (10.12.) licht_ring an PA2.",
                   "E-Plan gilt (Board V1.1: PA2 = Enable MOTOR3). Weicht Toms aktuelle printer.cfg weiter ab, nach Tabelle „Abgleich printer.cfg“ nachziehen (Toms Bereich).")]
OFFEN += [("E16", "Messprotokoll W08/W10: Abschaltung +24V-S (-F4 → -K1 5-6) und Bremsen (-K4, -Y1…-Y3) GEMEINSAM vor dem Aufbau prüfen: fällt -K1 ab, müssen Treiber stromlos sein UND die Bremsen einfallen, bevor die Wagen fallen können (Bremsverzug gegen Abfallzeit -K1, Freilaufdioden, Ausgang für -K4 festlegen)."),
          ("E17", "Leistungsbilanz 24 V (Blatt „Leistungsbilanz“): 487 W ≈ 20,3 A ohne CPAP (Messprotokoll), mit CPAP rund 560 W von 648 W. -F4 B20 trägt Treiber, INDX und Bremsen; CPAP über -F8. Messung am Gerät (Strom je Abzweig im Druck und beim Beschleunigen) vor der Freigabe.")]

# ---- Leistungsbilanz 24 V (Nennwerte; Quelle je Zeile; * = Annahme)
LEISTUNG = [  # Verbraucher, Abzweig, Strom A, Leistung W, Quelle
    ("-G1…-G3 Treiber + Motoren NEMA 23 2,0 Nm (3 × 4,5 A Spitze*)", "-F4 B20 (+24V-S)", "13,5", "324", "Annahme*: Treiber-Eingangsstrom beim Beschleunigen; Mittelwert deutlich niedriger"),
    ("-A4/-A5 INDX Link Board + Smart Head (Induktionsheizung, Extruder)", "-F4 B20 (+24V-S)", "4,0", "96", "Sicherung im Link Board 4 A (Bondtech, P0812) als Obergrenze"),
    ("-Y1…-Y3 Haltebremsen gelüftet", "-F4 B20 (+24V-S) über -K4", "0,9", "22", "Annahme* 0,3 A je Bremse; Datenblatt Motor"),
    ("Summe Abzweig -F4", "", "18,4", "442", "B20: 92 % Auslastung in der Spitze"),
    ("-A3 Octopus, -U1, -K1-Spule, Servo", "-F3 T 5 A (+24 V)", "0,6", "14", "Annahme*"),
    ("Lüfter -M4…-M6, -M8, -M10", "-F3 T 5 A über -A3", "0,7", "17", "Annahme* 60/120-mm-Lüfter 0,1–0,2 A"),
    ("Licht -E3…-E7 (Dock 4,2 W, Ring 3,6 W, Decke 13,4 W)", "-F3 T 5 A über -A3", "0,9", "21", "Stückliste v21 (W/m × Länge)"),
    ("Summe Abzweig -F3", "", "2,2", "52", "T 5 A: 44 %"),
    ("Summe ohne CPAP", "-T1", "20,6", "494", "Messprotokoll: 487 W / 20,3 A (gleiche Größenordnung)"),
    ("-M7 CPAP-Gebläse WM7040 (Treiber max. 3 A dauernd)", "-F8* T 4 A (+24V-S)", "3,0", "72", "Datenblatt WM7040 / Treiber (24 V, 3 A dauernd)"),
    ("Summe mit CPAP", "-T1 HRPG-600-24 (27 A / 648 W)", "23,6", "566", "87 % der Nennleistung in der Spitze; Dauerlast deutlich darunter"),
]

# ---- Abgleich mit printer.cfg (Kopie 10.12.; Toms aktuelle Fassung lag nicht vor)
CFG_ABGLEICH = [  # Funktion, printer.cfg (10.12.), E-Plan v21 (Nachtrag 15.12.), Bewertung / wer
    ("Bett Zone 1", "[heater_bed] PA1 / PF3", "-K2 an HB PA1, -R1 an TB PF3", "gleich"),
    ("Bett Zone 2", "[heater_generic bed_zone2] PA3 / PF4", "-K5 an HE1 PA3, -R10 an T0 PF4 (NEU)", "gleich (vorher fehlte die Hardware)"),
    ("Kammerheizung", "[heater_generic chamber] PB10 / PF5, watermark", "Panda Breath an -K1 3-4 / -F6, eigene Regelung; -R2 an T1 PF5", "ABWEICHUNG: Config ändern (Tom), siehe W23"),
    ("Treiber-Alarme", "(in Toms Fassung prüfen)", "-G1/-G2/-G3 ALM an STOP3/4/5 PG11/12/13, ^!", "E-Plan vollständig (W25.1…3)"),
    ("Schranklüfter", "[temperature_fan schrank] PD14", "-M10 an FAN4 PD14", "gleich"),
    ("Licht Dock / Ring / Decke", "PD15 / PA2 / PB11", "PD15 / HE0 PA0 / HE3 PB11", "ABWEICHUNG Ring: PA2 ist am Board V1.1 Enable MOTOR3 → Config auf PA0 (Tom)"),
    ("Motorlüfter A/B/C", "PE5 / PD12 / PD13", "FAN1 / FAN2 / FAN3 = PE5 / PD12 / PD13", "gleich"),
    ("CPAP-PWM", "[fan] PA8", "FAN0 PA8, Speisung -F8", "gleich"),
]
