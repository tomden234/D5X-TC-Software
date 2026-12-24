# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Daten zum Stromlaufplan DTC (5X) v22: Fassung v21 (daten_v21.py) plus die Aenderungen der Hardware v22 (22.12.2026).
CAD22 = CAD v22; GEO = Leitungslaenge aus der CAD-Geometrie v22 gerechnet (laengen.py, 10 % Zuschlag, + 0,25 m im Schrank);
H22 = Entscheidungen vom 22.12.2026.   * = Annahme."""
import daten_v21 as _D
from daten_v21 import *
from daten_v21 import _ersetze, _nach
import laengen as _L

L_ = {k: f"{_L.L(p, bool(o)):.1f} m".replace(".", ",") for k, (p, o) in _L.P.items()}


def _feld(liste, key, **neu):
    """einzelne Felder einer Zeile aendern: f3='...' setzt Feld 3"""
    for i, r in enumerate(liste):
        if r[0] == key:
            r = list(r)
            for k, v in neu.items(): r[int(k[1:])] = v
            liste[i] = tuple(r); return
    raise KeyError(key)


def _weg(liste, key):
    i = [r[0] for r in liste].index(key); liste.pop(i)


def _texte(liste, paare):
    for i, r in enumerate(liste):
        q = []
        for s in r:
            for a, b in paare: s = s.replace(a, b)
            q.append(s)
        liste[i] = tuple(q)


# ------------------------------------------------------------------ Geraete
SCH = "Schrank, "
_feld(GERAETE, "-X0", f4="Schrankboden links")
_feld(GERAETE, "-F1", f4=SCH + "Schiene A"); _feld(GERAETE, "-K1", f4=SCH + "Schiene A")
_ersetze(GERAETE, "-K2", ("-K2", "Halbleiterrelais Bett Zone 1, 25 A, Nullpunkt schaltend, 24–280 V AC, Steuerung 3–32 V DC, flache Bauform", "Bauart 25 A flach (Puck 58 × 45), Hersteller n. f.", "–", "auf der Alu-Montageplatte oben rechts", "4", "CAD22 (statt RS1A23D40 mit Kühlkörper)"))
_weg(GERAETE, "(-K2)")
_ersetze(GERAETE, "-K4*", ("-K4*", "DC-Halbleiterrelais Haltebremsen, 25 A / 60 V DC, Steuerung 3–32 V DC, flache Bauform", "Bauart SSR-25 DD, Hersteller n. f.", "–", "auf der Alu-Montageplatte rechts Mitte", "7", "CAD22, J3 (Vorschlag)"))
_ersetze(GERAETE, "-K5*", ("-K5", "Halbleiterrelais Bett Zone 2 (wie -K2)", "wie -K2", "–", "auf der Alu-Montageplatte rechts Mitte", "4", "CAD22, CFG (HE1 PA3)"))
_feld(GERAETE, "-F3", f4=SCH + "Schiene B"); _feld(GERAETE, "-F4", f4=SCH + "Schiene B"); _feld(GERAETE, "-F6", f4=SCH + "Schiene A")
_ersetze(GERAETE, "-F8*", ("-F8", "Sicherungsklemme 5 × 20 mit T 4 A: CPAP-Gebläse -M7 an +24V-S (eigener Abzweig)", "Phoenix UK 5-HESI + Littelfuse T 4 A", "–", SCH + "Schiene A rechts", "5", "CAD22, MP"))
_feld(GERAETE, "-T1", f4="Montageplatte Mitte")
_ersetze(GERAETE, "-X1", ("-X1", "Netzklemmen: 3 × N (UT 4 blau), 4 × PE (UT 4-PE); dazu Erdungsbolzen M6 auf der Montageplatte", "Phoenix UT 4 / UT 4-PE; Bolzen M6 × 20 mit 2 Kontaktscheiben", "–", SCH + "Schiene A; Bolzen rechts Mitte", "3, 11", "CAD22"))
_feld(GERAETE, "-X2.1…-X2.3", f4=SCH + "Schiene A"); _feld(GERAETE, "-X3*", f4=SCH + "Schiene B"); _feld(GERAETE, "-X4", f4=SCH + "Schiene B"); _feld(GERAETE, "-X5*", f4=SCH + "Schiene A rechts")
_feld(GERAETE, "-X10", f1="Einbaubuchse M12, 8-polig, A-kodiert, Hinterwand M16 × 1,5, Litzen 0,5 m", f4="rechte Schrankseite, z 320", f6="CAD22, E15")
_feld(GERAETE, "-S1", f1="Not-Halt-Taster, Pilz 38 rot, rastend, 1 Öffner + 1 Schließer, im mobilen Bedienteil"); _feld(GERAETE, "-S2", f1="Start-Taster grün, 1 Schließer, im mobilen Bedienteil")
_feld(GERAETE, "-S3", f4="Kammer, vorn links vor dem Bett")
for k in ("-A1", "-A2", "-A3"): _feld(GERAETE, k, f4="Montageplatte unten")
_ersetze(GERAETE, "-A2.2*", ("-A2.2", "zweiter USB-2.0-Hub 1:4 ohne Netzteil (K3, K4, -A8, Reserve)", "Hama 200121", "RS 230-6200", "Montageplatte unten Mitte", "9", "CAD22 (statt aktivem 7-fach-Hub)"))
_ersetze(GERAETE, "-A4", ("-A4", "INDX Link Board (Schalter auf CAN*), int. 4 A, in gedruckter Box außen auf dem Dach hinten rechts", "Bondtech INDX Link Board", "Bondtech (Development Kit)", "Dach außen hinten rechts", "9", "CAD22: Link-Kabel 178 cm reicht vom Schrank nicht bis zum Kopf"))
_feld(GERAETE, "-A6, -A7", f4="auf dem Dach vorn, originale Deckel", f6="CAD22, H22")
_feld(GERAETE, "-A8", f2="RP2040-Zero auf Lochraster 50 × 40", f4="Montageplatte unten Mitte", f6="CAD22, CFG")
_feld(GERAETE, "-A9", f4="Halter in der oberen Tür außen", f6="CAD22")
_feld(GERAETE, "-U1", f4="Montageplatte unten Mitte")
_ersetze(GERAETE, "-G1…-G3", ("-G1…-G3", "Closed-Loop-Treiber Turm A / B / C, 24–48 V, 8 A Spitze, je Motor ein eigener großer Treiber, 30 mm Abstand", "StepperOnline CL57T-V41", "omc-stepperonline", "Montageplatte unten links", "7", "CAD22, H22"))
_ersetze(GERAETE, "-M1…-M3", ("-M1…-M3", "Schrittmotor NEMA 23 Closed Loop 2,0 Nm, 5 A, Geber 1000 PPR, Haltebremse (unverändert, H22)", "StepperOnline 23HS30-5004D-E1000-B280", "–", "unter dem Dach, Turm A / B / C", "7", "CAD22, H22"))
_ersetze(GERAETE, "-V1…-V4*", ("-V1…-V3*", "Freilaufdioden an -Y1…-Y3 (Annahme)", "n. f., z. B. 1N5408", "–", "Klemme / Motorstecker", "7", "J3 (Forderung)"))
_ersetze(GERAETE, "-M8", ("-M8", "Umluft-/Abluftlüfter 140 × 140 × 25, 24 V, PWM 25 kHz, 3000 1/min, IP67, bis 70 °C, 7,9 W", "Noctua NF-A14 industrialPPC-24V-3000 PWM", "alternate.de (39,90 €)", "Filterkasten hinten oben", "10", "CAD22"))
_ersetze(GERAETE, "-M9", ("-M9", "Servo Umschaltklappe Umluft / Abluft, 5 V", "MG90S-Bauart (Metallgetriebe)", "–", "Filterkasten hinten oben", "10", "CAD22, CFG"))
_feld(GERAETE, "-M10", f2="n. f., 120 × 120 × 25", f4="Schrankdeckel unten", f6="CAD22, CFG")
_feld(GERAETE, "-E1", f4="unter der Bettplatte", f6="CAD22, BOM, CFG")
_feld(GERAETE, "-E2", f1="Kammerheizer mit Filter, PTC 300 W (Betrieb 330 W), 2 Lüfter, WLAN (ESP32-C3)", f4="Kammer, hinten rechts", f6="CAD22, H22")
_feld(GERAETE, "-E4, -E5", f1="LED-Leisten Mittelring links / rechts je 190, COB 24 V, 10 W/m", f4="Mittelring (z 565)", f6="CAD22, CFG")
_feld(GERAETE, "-E6, -E7", f1="LED-Leisten Decke 2 × 220, COB 24 V, 20 W/m", f6="CAD22, CFG")
_feld(GERAETE, "-B4", f1="IR-Lichtschranke 3 mm am Fallschacht der Reinigung (NPN, 24 V)", f4="unter der Reinigungsstation vorn links", f6="CAD22, ANS")
_feld(GERAETE, "-B8", f1="Türkontakt Tür oben, in Reihe mit -B7", f6="CAD22")
_feld(GERAETE, "-R2", f4="oben hinten links"); _feld(GERAETE, "-R9", f1="Temperaturfühler Filterkasten, PT1000", f4="Filterkasten hinten oben", f6="CAD22")
_nach(GERAETE, "-B8", [("-B11*", "Mikroschalter Schublade Reinigung (Schließer)", "Bauart D2F", "–", "Ende der Schublade", "10", "CAD22; Eingang an -A8*")])

# ------------------------------------------------------------------ Kabel
_feld(KABEL, "W04", f6=L_["Bett"] + " (GEO)", f7="Zone 1; Bett gesamt 800 W ≈ 3,5 A; unter dem Bodenring zur Verschraubung unten")
_feld(KABEL, "W04.2", f4="2 × 1,5 mm² Silikon", f6=L_["Bett"] + " (GEO)", f7="Bett Zone 2")
_feld(KABEL, "W05", f7="Gerät steht hinten rechts, Weg " + L_["Panda"] + " (GEO): Geräteleitung 1,1 m reicht ohne Verlängerung; Stecker / Schutzklasse prüfen", f6="1,1 m")
_feld(KABEL, "W06", f7="nicht über Not-Halt; ACE-Netzleitungen bis aufs Dach rund 2,2 m*: Länge am Gerät prüfen, sonst Verlängerung")
_ersetze(KABEL, "W12", ("W12", "-X3:6, -X3:10", "-A4 Schraubklemmen (Dach)", "+24V-S, 0 V", "2 × 1,5 mm²", "OG / BU*", "2,4 m*", "länger als in v21, darum 1,5 statt 0,75 mm² (Abfall rund 0,3 V bei 4 A); Board hat 4-A-Sicherung"))
_ersetze(KABEL, "W13", ("W13", "-A4 Link Board (Dach)", "-A5 Smart Head", "24 V, GND, Daten", "Bondtech Link-Kabel XT30 2+2, geschirmt", "RD / BK / YE / WH", "178 cm", "Weg bis zur tiefsten Ecke 1,55 m (GEO): reicht mit 0,2 m Reserve. Vom Schrank wären es über 3 m"))
_ersetze(KABEL, "W14", ("W14", "-A3 CAN (PD0 / PD1)", "-A4 CAN", "CAN 1 Mbit/s*", "2 × 0,25 mm² verdrillt, geschirmt, 2 × 120 Ω", "GN / YE*", "2,4 m*", "Vorschlag: USB + Link sind zusammen auf 2 m begrenzt, CAN nicht. Umstellung mit Tom abstimmen (E15)"))
_ersetze(KABEL, "W16", ("W16", "-A1 USB 2 → -A2", "-A6, -A7 (ACE), -B5, -B6 (K1, K2)", "USB 2.0", "USB 2.0 geschirmt; ACE: Universal ACE USB Cable (Molex 2×2 → USB-A); Kameras: Verlängerung", "–", f"K1 {L_['K1']}, K2 {L_['K2']} (GEO); ACE rund 2,2 m*", "Kameraleitung 1 m + Verlängerung 2 bis 3 m"))
_ersetze(KABEL, "W41", ("W41", "-A1 USB 3 → -A2.2", "-B9, -B10 (K3, K4), -A8; Reserve ADXL / Eddy", "USB 2.0", "USB 2.0 geschirmt; Kameras Verlängerung", "–", f"K3 {L_['K3']}, K4 {L_['K4']} (GEO)", "zweiter Hub statt aktivem 7-fach-Hub; USB 4 bleibt frei"))
_feld(KABEL, "W17.2", f2="-K5 A1+ / A2−", f7="CFG [heater_generic bed_zone2]")
for k, q in (("W18", "Bett"), ("W18.2", "Bett"), ("W19", "Kammer_o")): _feld(KABEL, k, f6=L_[q] + " (GEO)")
_feld(KABEL, "W21", f6=f"Dock {L_['LD']}, Ring {L_['LR_R']} / {L_['LR_L']}, Decke {L_['LDecke']} (GEO)")
_feld(KABEL, "W22", f7="Alle Alu-Bleche, beide Türen, Schrank und Filterkasten einbeziehen (Blatt 3)")
_feld(KABEL, "W27", f6=f"A {L_['Motor_A']}, B {L_['Motor_B']}, C {L_['Motor_C']} (GEO)"); _feld(KABEL, "W28", f6="wie W27")
_feld(KABEL, "W29", f6=f"A {L_['End_A']}, B {L_['End_B']}, C {L_['End_C']} (GEO)"); _feld(KABEL, "W30", f7="Phoenix 1419690")
_feld(KABEL, "W31", f6=f"unten {L_['Tuer_u']}, oben {L_['Tuer_o']} (GEO)", f7="ANS; zwei Kontakte in Reihe")
_feld(KABEL, "W32", f6=L_["Lichtsch"] + " (GEO)"); _feld(KABEL, "W33", f6=L_["Station"] + " (GEO)")
_ersetze(KABEL, "W34*", ("W34*", "-K4 Ausgang −, 0 V über -X5:11/12*", "-Y1…-Y3 Haltebremsen", "+24V-S, 0 V", "2 × 0,5 mm²*", "–", "wie W27", "Relais jetzt im CAD; Steuerung von HE2 (W43*)"))
_feld(KABEL, "W35", f6="wie W27"); _feld(KABEL, "W26", f7="P0812; bleibt bei 24 V")
_feld(KABEL, "W36", f6=L_["CPAP"] + " (GEO)"); _feld(KABEL, "W40", f7="F21; Farben = übliche M12-Belegung, am Kabel prüfen")
_ersetze(KABEL, "W37", ("W37", "-A3 PB6 (Servo), 5 V, GND; -X3:3 +24 V, 0 V; -A8 gpio6 (PWM), gpio7 (Tacho)*", "-M9 Servo; -M8 Lüfter 4-polig", "PWM / 24 V", "3 × 0,25 / 4 × 0,25 mm²*", "–", "1,1 m*", "Lüfter sitzt im Filterkasten direkt über dem Schrank; PWM 25 kHz über offenen Kollektor*"))
_feld(KABEL, "W38", f6=f"Dock {L_['Dock']}, unten {L_['Kammer_u']} (GEO)"); _feld(KABEL, "W39", f6="Motoren wie W27, Schrank intern")
_ersetze(KABEL, "W42*", ("W42*", "-X4:5", "-A8 gpio8*", "Meldung Not-Halt", "0,25 mm²*", "–", "intern", "freier Eingang mit Pull-up; Vorschlag, mit Tom abstimmen"))
KABEL += [("W43*", "-A3 HE2 (PB0)", "-K4 A1+ / A2−", "Steuerung Haltebremsen", "2 × 0,5 mm²", "RD / BU*", "intern", "HE2 ist frei, weil der Kammerheizer selbst regelt (W22); Vorschlag, mit Tom abstimmen"),
          ("W44*", "-A3 MAX31865-Eingang (PT1000)", "-R9 Fühler Filterkasten", "Fühler", "2 × 0,25 mm²*", "–", "1,2 m*", "freier Eingang des Boards; Vorschlag"),
          ("W45*", "-A8 gpio9*", "-B11 Schalter Schublade", "Meldung", "2 × 0,25 mm²*", "–", L_["Schranke"] + " (GEO)", "Vorschlag, mit Tom abstimmen")]

# ------------------------------------------------------------------ Klemmen
_k = list(KLEMMEN.keys())
KLEMMEN = {"-X1  Netz 230 V (Schiene A: 3 × UT 4 blau, 4 × UT 4-PE, dazu Erdungsbolzen M6)": KLEMMEN[_k[0]], "-X3*  24-V-Verteiler (Schiene B: UT 4 rot / orange / blau)": KLEMMEN[_k[1]], "-X4  Not-Halt-Kreis (Schiene B: 6 × UT 2,5 grau)": KLEMMEN[_k[2]]}
x1, x3, x4 = KLEMMEN.values()
_ersetze(x1, "PE5*…PE8*", ("Bolzen M6", "Ringkabelschuhe", "-X2.1…2.3 PE; -E2 PE; Schrankgehäuse / Deckel; Schirme; Filterkasten", "W05, W06, W22", "3", "ersetzt PE5…PE8 aus dem Plan v21; höchstens 4 Kabelschuhe je Bolzen*"))
_ersetze(x1, "(L)", ("(L)", "keine L-Klemmen", "L-Verteilung an -F1:2 / -K1:1/3 gebrückt*", "W03–W06", "3, 4", "max. Leiterzahl je Klemme prüfen"))
_ersetze(x3, "3 (+24 V)", ("3 (+24 V)", "Brücke", "-X5:17 → -B4 Lichtschranke +; -M8 Lüfter +", "W32, W37", "5, 10", "2 Leiter*"))
_ersetze(x3, "4 (+24 V)", ("4 (+24 V)", "Brücke", "Reserve", "–", "5", "Bremsrelais wird jetzt direkt vom Board gesteuert"))
_ersetze(x3, "8 (+24V-S)", ("8 (+24V-S)", "Brücke", "-K4 Eingang + → Bremsen; -F8 → -M7 CPAP +", "W34, W36", "5, 7, 10", ""))
_ersetze(x3, "13 (0 V)", ("13 (0 V)", "Brücke", "-Y1…-Y3 Bremsen −*; -M7 CPAP −; -M8 −; -X5:18", "W34, W36, W37, W32", "5, 7, 10", "3 bis 4 Leiter: Doppelklemme setzen*"))
_ersetze(x4, "5", ("5", "-A8 gpio8*", "-X10:3 → -S1:23", "W42 / W30", "6", "Meldung an Klipper"))
_ersetze(X5, "11*", ("11*", "-K4 Ausgang (Bremse +)", "-Y1…-Y3 BK+", "W34", "7", "Annahme"))
_ersetze(X5, "15", ("15", "-A3 STOP6 PG14", "-B7 Türkontakt unten", "W31", "6", "ANS")); _ersetze(X5, "16", ("16", "-A3 GND", "-B8 Türkontakt oben (Reihe)", "W31", "6", "ANS"))
DURCHF[:] = [
    ("7 × Kabelverschraubung M20 × 1,5", "Schrank: 5 oben (x 60 / 100 / 140 / 185 / 225), 2 unten (x 60 / 105)", "oben: Leitungen aus dem Dach (Motor, Geber, Bremse, Endschalter, 24 V und CAN für -A4, Kameras, Licht, Fühler, ACE, Filterkasten); unten: Bett, Kammerheizer, Station, Kamera K3"),
    ("Einbaubuchse -X10 (Bohrung Ø 16,2)", "rechte Schrankseite, z 320; Parkhalter darüber", "-W40 mobiles Bedienteil (steckbar, kein Brückenstecker)"),
    ("-X0 Gerätestecker C20", "Schrankboden links", "-W01 Netzzuleitung"),
    ("Kabeldurchführungsrahmen geteilt 36 × 74 mit Tüllen", "Rückwand oben rechts (x 243, z 1172)", "Leitungsstamm Dach → Kanal außen → Schrank; Link-Kabel von -A4"),
    ("Verdrahtungskanal 25 × 40, L 595", "außen an der Rückwand rechts, z 590 bis 1185", "Leitungsstamm vom Dach zum Schrank"),
    ("Tülle im Bodenblech", "hinter dem Bett (x 60)", "Bettheizung 2 Zonen, 2 Fühler, Station, Kamera K3; Kammerheizer rechts daneben"),
]

# ------------------------------------------------------------------ Aenderungen v21 -> v22 (3. Feld: Schluessel der Blaetter)
AENDERUNGEN = [
    ("1", "Schaltschrank neu: Aluminium 592 × 606 × 98 mm hinten unten (v21: Stahlblech 400 × 970 × 150). Zwei Tragschienen A und B, der Rest auf der Montageplatte.", "bl_block"),
    ("2", "Bettrelais -K2 und -K5 als flache Halbleiterrelais 25 A direkt auf der Alu-Montageplatte, kein Kühlkörper mehr. Je Zone unter 2 A Dauerstrom.", "bl_230"),
    ("3", "CPAP-Sicherung -F8, Bremsrelais -K4, Zusatz-MCU -A8, zweiter USB-Hub -A2.2 und Erdungsbolzen sind jetzt im CAD eingebaut (in v21 nur im Plan).", "bl_24"),
    ("4", "Treiber entschieden: 3 × CL57T-V41, je Motor einer, 30 mm Abstand. Motoren bleiben genau das heutige Modell (2,0 Nm mit Bremse).", "bl_an"),
    ("5", "INDX Link Board -A4 sitzt auf dem Dach hinten rechts. Grund: das Link-Kabel (178 cm) reicht vom Schrank nicht bis zum Kopf, vom Dach aus schon (1,55 m). Anbindung als CAN vorgeschlagen*.", "bl_usb"),
    ("6", "Filterkasten hinten oben: Lüfter -M8 Noctua NF-A14 24 V 3000 PWM, Umschaltklappe -M9 (Umluft beim Heizen, Abluft bei Bedarf), Fühler -R9.", "bl_sen"),
    ("7", "Kammerheizer entschieden: Panda Breath 300 W (Betrieb 330 W), -F6 T 2 A ist damit richtig bemessen.", "bl_230"),
    ("8", "Bremsen: -K4 hängt an HE2 (PB0). Dieser Ausgang ist frei, weil der Panda Breath selbst regelt*.", "bl_an"),
    ("9", "ACE 1 und 2 stehen auf dem Dach vorn, mit originalen Deckeln. Die 8 Seilaufroller für die Schläuche sind rein mechanisch.", "bl_230"),
    ("10", "Leitungslängen aus dem CAD v22 gerechnet und in die Kabelliste eingetragen.", "bl_kab"),
    ("11", "10 Werkzeugplätze, Belegung (Tom, dauerhaft): " + BELEGUNG + ". Platz = Nummer + 1 von links. Werkzeuge ohne eigene Verdrahtung.", "bl_block"),
    ("12", "Unverändert aus v21: mobiler Not-Halt über -X10, zwei Türkontakte in Reihe, Bett mit zwei Zonen, Sicherheitskreis, Leistungsbilanz.", "bl_si"),
]

# ------------------------------------------------------------------ Annahmen, Widersprueche, Offen
_feld(ANNAHMEN, "A5", f1="Meldekontakt -S1 (M12 Stifte 3–4) schaltet gegen 0 V auf -A8 gpio8 mit Pull-up. Der Eingang ist ein Vorschlag, die Software kennt ihn noch nicht.")
_feld(ANNAHMEN, "A6", f1="Bremsen -Y1…-Y3: gemeinsames DC-Halbleiterrelais -K4 in +24V-S (stromlos bei Not-Halt), Steuerung von HE2 (PB0), Freilaufdioden -V1…-V3. Grundlage ist die Forderung in JETZT3; Relaistyp, Diodentyp und Makros sind Vorschläge.")
_feld(ANNAHMEN, "A7", f1="Speisung des CPAP-Gebläses -M7 aus +24V-S über -F8 (bei Not-Halt aus). Dokumentiert ist nur der PWM-Eingang an FAN0 (PA8).")
_feld(ANNAHMEN, "A10", f1="Schutzleiter: Rahmen als zentraler Erdungspunkt (ZEP), Bleche über Kontaktscheiben oder Erdungslaschen, obere Tür über Erdungsband am Scharnier; Leiter 2,5 mm² geschützt / 4 mm² ungeschützt (DIN VDE 0100-540). Erdungsbolzen M6 im Schrank ersetzt die fehlenden PE-Klemmen.")
_feld(ANNAHMEN, "A20", f1="AUX-MCU -A8 (RP2040-Zero auf Lochraster) sitzt auf der Montageplatte und hängt an -A2.2.")
ANNAHMEN += [("A21", "Leitungslängen mit „GEO“: kürzester rechtwinkliger Weg im CAD v22 über Dach, Durchführung, Kanal und Verschraubung, plus 10 % und 0,25 m im Schrank. Vor dem Ablängen am Gerät nachmessen."),
             ("A22", "Halbleiterrelais -K2, -K5 flach auf 2 mm Alu: je Zone höchstens 1,8 A, Verlust rund 2 W (1,1 V Durchlass angenommen). Wärmeleitpaste verwenden, Temperatur bei der Erstprüfung messen."),
             ("A23", "-M8 am PWM-Eingang (25 kHz, 5 V, offener Kollektor) über -A8 gpio6, Drehzahl an gpio7. Ohne PWM-Signal läuft der Lüfter mit voller Drehzahl.")]
_loesch = {"W4", "W5", "W6", "W12", "W13", "W17", "W20"}
WIDERSPRUECHE[:] = [w for w in WIDERSPRUECHE if w[0] not in _loesch]
_feld(WIDERSPRUECHE, "W7", f1="Bett: zwei Zonen laut printer.cfg, Stückliste und Messprotokoll, in v21 nur ein Relais im CAD-Schrank.", f2="ERLEDIGT in v22: -K2 und -K5 im CAD.")
_feld(WIDERSPRUECHE, "W8", f1="Thermoschutz Bett -F5 / -F7: Plan 08.12. / BOM KSD301 125–135 °C; Stückliste v22 Thermosicherung 152 °C je Zone.")
_feld(WIDERSPRUECHE, "W19", f1="ANSCHLUSS.md / OFFENE_ANNAHMEN nennen einen Becher statt Fallschacht und Schublade; das CAD hat Fallschacht, Schublade, Lichtschranke und Schubladenschalter.", f2="CAD gezeichnet: -B4 an PG15, Schubladenschalter -B11* an -A8.")
WIDERSPRUECHE += [("W25", "In v21 waren offen und sind jetzt entschieden: Treiber (CL57T-V41), Motor (2,0 Nm, heutiges Modell), Kammerheizer (300 W), USB-Plätze (zweiter Hub), Lage des Link Boards (Dach), Octopus im CAD (eingebaut).", "Alte Einträge W4, W5, W6, W12, W13, W17, W20 entfallen.")]
_feld(OFFEN, "E2", f1="Schutzleiterkonzept: Kontaktierung der eloxierten Profile und der Alu-Bleche (Kontaktscheiben, Erdungslaschen), Erdungsband der oberen Tür, Belegung des Erdungsbolzens, Querschnitte.")
_feld(OFFEN, "E6", f1="Netzstecker und Schutzklasse des Panda Breath (C7/C8 hat keinen Schutzleiter); Einschaltstrom des PTC gegen -F6 T 2 A.")
_feld(OFFEN, "E9", f1="Bremsenansteuerung festlegen: -K4 DC-Halbleiterrelais an HE2 (PB0), Dioden, Strom je Bremse laut Datenblatt, Bremsverzug; Makros mit Tom abstimmen. Ein durchlegiertes Halbleiterrelais hält die Bremsen offen, bis +24V-S abfällt: Not-Halt und Netz-Aus wirken trotzdem.")
_feld(OFFEN, "E10", f1="CPAP -M7: Stromaufnahme messen (-F8 T 4 A). Lüfter -M8 (PWM über -A8) und Fühler -R9 (PT1000-Eingang) in der Software anlegen.")
_feld(OFFEN, "E13", f1="Leistungsbilanz 230 V: Bett 800 W + Kammerheizer 330 W + Netzteil bis 648 W + 2 × ACE 330 W + Mini-PC ≈ 2,5 kW (rund 11 A) an B16; Zuleitung 3 × 1,5 mm², Länge und Verlegeart.")
_feld(OFFEN, "E14", f1="Software (Tom, nur melden): licht_ring an PA0 statt PA2 und HE2 = PB0 (Board V1.1), Kammer ohne heater_generic, HE2 für die Bremsen, -A8 mit gpio6/7/8/9 (Lüfter, Tacho, Not-Halt-Meldung, Schublade), -R9 am PT1000-Eingang.")
_feld(OFFEN, "E15", f1="INDX-Anbindung: Link Board auf dem Dach per CAN an -A3 (PD0 / PD1) oder per USB mit aktiver Verlängerung. Bondtech begrenzt USB + Link auf 2 m, das Link-Kabel allein hat schon 1,78 m. Mit Tom entscheiden, bevor die Leitung bestellt wird.")
OFFEN += [("E18", "Schrank aus 2 mm Aluminium: Schutzleiteranschluss blank, Kantenschutz, Berührschutz IP20 der Klemmen bei offenem Deckel, Kennzeichnung 230 V.")]
_feld(LEISTUNG, "Lüfter -M4…-M6, -M8, -M10", f2="1,0", f3="24", f4="-M8 Noctua 7,9 W laut Hersteller, übrige Annahme*")
_feld(LEISTUNG, "Licht -E3…-E7 (Dock 4,2 W, Ring 3,6 W, Decke 13,4 W)", f0="Licht -E3…-E7 (Dock 4,2 W, Ring 3,8 W, Decke 8,8 W)", f2="0,7", f3="17", f4="CAD v22 (W/m × Länge)")
_feld(LEISTUNG, "Summe Abzweig -F3", f2="2,3", f3="55", f4="T 5 A: 46 %")
_feld(LEISTUNG, "Summe ohne CPAP", f2="20,7", f3="497"); _feld(LEISTUNG, "Summe mit CPAP", f2="23,7", f3="569", f4="88 % der Nennleistung in der Spitze; Dauerlast deutlich darunter")
CFG_ABGLEICH += [("Haltebremsen", "d5x_bremse.cfg: DX_BREMSE_PIN offen", "-K4 an HE2 PB0 (Vorschlag)", "mit Tom abstimmen"),
                 ("Umluft / Abluft", "Servo PB6 vorhanden, Lüfter nicht belegt", "-M8 an -A8 gpio6/7, -M9 an PB6, -R9 am PT1000-Eingang", "NEU: Software ergänzen (Tom)"),
                 ("INDX", "USB", "CAN PD0 / PD1 über -A4 auf dem Dach (Vorschlag)", "mit Tom abstimmen")]
for _l in (GERAETE, KABEL, ANNAHMEN, WIDERSPRUECHE, OFFEN, LEISTUNG, CFG_ABGLEICH, X5): _texte(_l, [("Stückliste v21", "Stückliste v22"), ("E-Plan v21", "E-Plan v22"), ("NEU v21; ", ""), (" (NEU)", ""), ("NEU (MP); ", ""), ("v21: Kreis läuft", "Kreis läuft")])
_feld(WIDERSPRUECHE, "W18", f2="Eaton gezeichnet: einkanaliger Not-Halt-Kreis.")
_feld(WIDERSPRUECHE, "W21", f2="ENTSCHIEDEN (22.12.): 24 V, ein Netzteil -T1.")
_feld(WIDERSPRUECHE, "W22", f2="Panda Breath gezeichnet. HE2 ist dadurch frei und für das Bremsrelais -K4 vorgeschlagen.")
WIDERSPRUECHE += [("W26", "Heizmatte: Plan und Prüfliste nennen höchstens 800 W, das Kaufteil in der Kostenliste (Filafarm Ø 400) hat 850 W.", "800 W gezeichnet. 850 W wären 3,7 A statt 3,5 A, Relais, Leitung und -F1 reichen auch dafür.")]
