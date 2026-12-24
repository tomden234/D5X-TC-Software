# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Einkaufsliste Elektrik v24 -> xlsx mit Formeln. Prueft, dass jedes Betriebsmittel aus daten_v24.GERAETE vorkommt.
Aufruf: python3 einkauf_v24.py <Zielordner>"""
import sys, re, json
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from daten_v24 import GERAETE, BELEGUNG
ZIEL = sys.argv[1] if len(sys.argv) > 1 else "."
STAND = "23.12.2026"; KURS = 0.85; MWST = 1.19
B, S = "belegt", "Schätzung"
RS = "de.rs-online.com"; EM = "elektromax24.de"; BU = "buerklin.com"
def usd(x): return round(x * KURS * MWST, 2)
# Gruppe, BMK, Bauteil, Typ, Menge, Einheit, Einzelpreis brutto, Preisart, Anbieter, Link, Bemerkung, P6 (x = gehoert zu Punkt 6)
P = []
def g(name): P.append([name])
def z(*a): P.append(list(a) + [""] * (11 - len(a)))
g("A  Heizmatte, Schutz und Schalten 230 V")
z("-E1, -R1", "Heizmatte Ø 400, 230 V, 850 W, mit NTC 100k", "Filafarm Silikonheizmatte rund, 3 Aussparungen Ø 18", 1, "St.", 173.90, B, "filafarm.de", "https://www.filafarm.de/en/products/silikonheizmatten", "Aussparungen auf Anfrage, ein Aufpreis ist nicht enthalten", "x")
z("-F7", "Thermoschalter Öffner 130 °C ± 5, M4", "KSD301 NC 250 V 10 A, IP65", 1, "St.", 12.53, B, "ampul.eu", "https://ampul.eu/en/thermostats/4961-threaded-thermostat-ksd301-250v-10a-nc", "erste Stufe, schaltet -K1 ab", "x")
z("-F5", "Thermosicherung 152 °C, 10 A / 250 V", "Thermodisc 770152", 3, "St.", 0.9639, B, BU, "https://www.buerklin.com/en/p/thermodisc/temperature-fuses/770152/30G4554", "1 im Gerät, 2 Ersatz; nur crimpen, nicht löten", "x")
z("-F9", "Sicherungsklemme 5 × 20 für die Heizmatte", "Phoenix UK 5-HESI", 1, "St.", 7.69, B, EM, "https://www.elektromax24.de/phoenix-sicherungsklemme-uk-5-hesi-fuer-sicherungen-5x20mm", "", "x")
z("-F9", "Feinsicherung FF 6,3 A, 10 Stück", "ESKA 520125", 1, "Pack", 8.49, B, "conrad.com", "https://www.conrad.com/p/eska-520125-micro-fuse-x-l-5-mm-x-20-mm-63-a-250-v-very-quick-acting-ff-content-10-pcs-524188", "Schmelzwert I²t vor dem Kauf anfordern (A26)", "x")
z("-K1", "Schütz 25 A, 4 Schließer, Spule 24 V", "Finder 22.34.0.024.4340", 1, "St.", 30.35, B, "galaxus.de", "https://www.galaxus.de/en/s1/product/finder-installation-contactor-series-22-25-a-223400244340-4-no-contacts-30110220-v-2551-a-relays-17529509", "schaltet auch Kammerheizer und +24V-S", "x")
z("-K2", "Halbleiterrelais 25 A, Nullpunkt", "Carlo Gavazzi RS1A23D25", 1, "St.", 58.90, B, RS, "https://de.rs-online.com/web/p/halbleiterrelais/8577236", "in v23 zweimal, jetzt einmal", "x")
z("-F1", "FI/LS-Schalter B16, 30 mA, Typ A", "Hager ADS916D", 1, "St.", 43.67, B, "zaehlerschrank24.de", "https://www.zaehlerschrank24.de/hager-fi-ls-schalter-ads916d-b16-0-03a-1p-n.html", "schützt die ganze Maschine", "x")
z("-W04", "Silikonleitung zum Bett 3G1,5", "SiHF-J 3 × 1,5 mm²", 2, "m", 1.99, B, "elektrikshop.de", "https://www.elektrikshop.de/sihf-j-3x1-5-mm-silikon-schlauchleitung.html", "gebraucht rund 1,3 m", "x")
z("-W46", "Silikonleitung zum Thermoschalter 2 × 0,75", "LAPP ÖLFLEX HEAT 180 SIHF 0046001", 2, "m", 3.1416, B, BU, "https://buerklin.com/en/p/lapp/control-cables/0046001-100/94F800", "gebraucht rund 1,1 m", "x")
z("Bett-PE", "Zweite Schutzleiterverbindung am Bett, Crimpteile, Klemmbügel", "4 mm² gnye 1,5 m, Ringkabelschuhe M5, Zahnscheiben, Hochtemperatur-Verbinder", 1, "Satz", 12.00, S, "Elektrohandel", "", "", "x")
g("B  Einspeisung und 24 V")
z("-X0", "Gerätestecker C20, 16 A", "Schurter 6163.0014", 1, "St.", 4.96, B, BU, "https://www.buerklin.com/en/p/schurter/device-connectors/6163-0014/41F2155", "Schnappmontage, Ausschnitt im Schrankblech anpassen")
z("-W01", "Netzkabel Schutzkontakt auf C19, 2 m, 3G1,5", "InLine C19 16 A", 1, "St.", 13.90, B, "caseking.de", "https://www.caseking.de/inline-netzkabel-c19-16a-schutzkontakt-gerade-2m-schwarz/NEDE-048.html", "Länge nach Aufstellort")
z("-T1", "Netzteil 24 V, 27 A, 648 W", "Mean Well HRPG-600-24", 1, "St.", 142.67, B, "voelkner.de", "https://www.voelkner.de/products/767596/Mean-Well-MW-HRPG-600-24-Schaltnetzteil-24-V-DC-27A-648W.html", "lieferbar ab 03.02.2027; bei RS 260,49 €")
z("-F4", "Leitungsschutzschalter B20, 1-polig", "Hager MBN120", 1, "St.", 5.90, B, "elektrikshop.de", "https://www.elektrikshop.de/hager-mbn120-20a-sicherungsautomat.html", "Eignung für 24 V DC prüfen (E5)")
z("-F3, -F6, -F8", "Sicherungsklemme 5 × 20", "Phoenix UK 5-HESI", 3, "St.", 7.69, B, EM, "https://www.elektromax24.de/phoenix-sicherungsklemme-uk-5-hesi-fuer-sicherungen-5x20mm", "")
z("-F3", "Feinsicherung T 5 A, 10 Stück", "ESKA 522.024", 1, "Pack", 1.28, B, EM, "https://www.elektromax24.de/10-st.-eska-feinsicherung-5a-traege-5x20mm-glasrohr-522.024", "lieferbar ab 03.05.2027")
z("-F6", "Feinsicherung T 2 A, 10 Stück", "ESKA", 1, "Pack", 2.85, B, EM, "https://www.elektromax24.de/10-st.-eska-feinsicherung-2a-traege-5x20mm-glasrohr", "")
z("-F8", "Feinsicherung T 4 A", "ESKA 8522723", 2, "St.", 2.29, B, "conrad.de", "https://www.conrad.de/de/p/eska-8522723-8522723-feinsicherung-o-x-l-5-mm-x-20-mm-4-a-250-v-traege-t-inhalt-1-st-537316.html", "1 im Gerät, 1 Ersatz")
z("-X2.1…-X2.3", "Hutschienen-Steckdosen 16 A, 5 Stück", "Phoenix EO-CF/UT 0804026", 1, "Pack", 52.22, B, RS, "https://de.rs-online.com/web/p/netzstecker/2015195", "3 gebraucht, nur als 5er-Pack")
g("C  Klemmen, Schrank, Erdung")
z("-X1, -X3*", "Durchgangsklemme UT 4 blau", "Phoenix UT 4 BU", 9, "St.", 0.85, B, EM, "https://www.elektromax24.de/phoenix-durchgangsklemme-ut-4-bu-blau", "3 × N und 6 × 0 V")
z("-X1", "Schutzleiterklemme UT 4-PE", "Phoenix UT 4-PE", 4, "St.", 2.50, B, EM, "https://elektromax24.de/phoenix-schutzleiterklemme-ut-4-pe", "")
z("-X3*", "Durchgangsklemme UT 4 (+24 V, +24V-S)", "Phoenix UT 4", 8, "St.", 0.85, B, EM, "https://www.elektromax24.de/phoenix-durchgangsklemme-ut-4-bu-blau", "4 rot und 4 orange, Preis wie UT 4 blau; sonst grau mit Farbschild")
z("-X4, -X5*", "Durchgangsklemme UT 2,5", "Phoenix UT 2,5", 32, "St.", 0.74, B, EM, "https://www.elektromax24.de/phoenix-durchgangsklemme-ut-2-5", "8 für den Not-Halt-Kreis, 24 Feldklemmen")
z("Zubehör -X", "Brücken, Endhalter, Deckel, Schilder", "Phoenix FBS, E/UK, D-UT", 1, "Satz", 15.00, S, "Elektrohandel", "", "")
z("Schrank", "Schaltschrank 592 × 606 × 90,5", "Alublech 2 mm gelasert und gekantet, Deckel 1,5 mm, ohne Montageplatte", 1, "St.", 150.00, S, "Laserbetrieb", "", "v23: 170 € mit Montageplatte. Form steht fest (gerade Seiten), Angebot noch einholen")
z("Schrank", "Tragschiene 35 × 7,5, 1 m", "Niedax 2933/1 GL", 2, "St.", 7.30, B, EM, "https://www.elektromax24.de/niedax-tragschiene-hut-profil-35x7-5x1000mm-gelocht-2933-1gl", "")
z("Schrank", "Verdrahtungskanal 25 × 40, 2 m", "Hager BA725040", 1, "St.", 10.43, B, EM, "https://www.elektromax24.de/2m-hager-25x40mm-verdrahtungskanal-aus-pvc-steingrau-ba725040", "")
z("Schrank", "Kabelverschraubung M20 mit Gegenmutter", "Spelsberg KVR M20-MGM", 7, "St.", 2.12, B, EM, "https://www.elektromax24.de/spelsberg-kabelverschraubung-kvr-m20-mgm-sw", "5 oben, 2 unten")
z("Schrank", "Geteilter Kabeldurchführungsrahmen 36 × 74 mit Tüllen", "Bauart icotek KEL", 1, "Satz", 25.00, S, "Elektrohandel", "", "")
z("PE", "Erdungsbänder für Türen und Deckel, 10 Stück", "nVent 556910", 1, "Pack", 91.45, B, "Elektrohandel", "", "lieferbar ab 11.02.2027. Rund 5 gebraucht; einzeln etwa 9 € je Stück, das spart rund 45 €")
z("PE", "Ringkabelschuhe, Kontaktscheiben, Erdungsbolzen M6, Leitung 4 mm² gnye", "", 1, "Satz", 35.00, S, "Elektrohandel", "", "Potentialausgleich Rahmen und Bleche (Blatt 3)")
g("D  Not-Halt und mobiles Bedienteil")
z("-S1", "Not-Halt-Taster, 1 Öffner + 1 Schließer", "Eaton M22-PV/K11", 1, "St.", 30.60, B, EM, "https://elektromax24.de/eaton-m22-pv-k11-not-halt-aus-taste-d-38-mm-zugentriegelt-unbeleuchtet-1-oeffner-1-schliesser", "")
z("-S1, -S2", "Aufbaugehäuse, 2 Plätze", "Eaton M22-I2", 1, "St.", 17.50, B, EM, "https://www.elektromax24.de/eaton-m22-i2-aufbaugehaeuse-2-einbaustellen", "")
z("-S2", "Start-Taster grün", "Eaton M22-D-G", 1, "St.", 5.30, B, EM, "https://www.elektromax24.de/eaton-m22-d-g-drucktaste-flach-gruen-tastend", "")
z("-S2", "Kontakt 1 Schließer mit Adapter", "Eaton M22-AK10", 1, "St.", 7.25, B, EM, "https://www.elektromax24.de/eaton-m22-ak10-kontaktelement-1-schliesser-inklusive-befestigungsadapter-frontbefestigung", "")
z("-W40", "M12-Leitung 8-polig, 5 m, geschirmt, Stecker", "Phoenix 1522833", 1, "St.", 41.14, B, "benl.rs-online.com", "https://benl.rs-online.com/web/p/sensor-actuator-cables/8634648", "lieferbar ab 04.01.2027; Preis der belgischen RS-Seite")
z("-X10", "M12-Einbaubuchse 8-polig, Litzen 0,5 m", "Phoenix 1419690", 1, "St.", 17.67, B, BU, "https://www.buerklin.com/en/p/phoenix-contact/sensor-actuator-connectors/1419690/61P8655", "")
g("E  Antriebe")
z("-M1…-M3, -Y1…-Y3", "Schrittmotor NEMA 23, 2,0 Nm, Geber und Bremse", "23HS30-5004D-E1000-B280", 3, "St.", usd(68.10), B, "omc-stepperonline.com", "https://www.omc-stepperonline.com/de/23hs30-5004d-e1000-b280", "68,10 $; Versand und Zoll nicht enthalten. Datenblatt nur bis 50 °C Umgebung, Kammer bis 55 °C: 4,5 statt 5 A einstellen (entschieden), Motor und 55 °C Kammer entschieden (E23, Motorsuche_55C.md)")
z("-G1…-G3", "Closed-Loop-Treiber", "CL57T-V41", 3, "St.", usd(36.39 + 6.92), B, "omc-stepperonline.com", "https://www.omc-stepperonline.com/de/", "36,39 $ + 6,92 $ Zuschlag laut Händlerseite; Versand und Zoll nicht enthalten")
z("-K4*", "Koppelrelais für die Haltebremsen", "Finder 38.51.7.024.0050", 1, "St.", 8.49, B, EM, "https://www.elektromax24.de/finder-koppelrelais-38.51.7.024.0050-24vdc-1wechsler", "Vorschlag, ersetzt das DC-Halbleiterrelais")
z("-V1…-V3*", "Freilaufdioden", "1N5408", 3, "St.", 0.30, S, "Elektronikhandel", "", "")
z("-B1…-B3, -B11*", "Mikroschalter, 5 Stück", "Omron D2F-01F", 1, "Pack", 6.81, B, RS, "https://de.rs-online.com/web/p/mikroschalter/2334115", "4 gebraucht, 1 Ersatz")
g("F  Steuerung, Rechner, Kameras")
z("-A3", "Steuerplatine Octopus Pro V1.1, H723", "BIGTREETECH", 1, "St.", usd(80.16), B, "3djake.com", "https://www.3djake.com/bigtreetech/octopus-pro", "80,16 $ ohne Steuer; lieferbar ab 11.01.2027")
z("-U1", "Pegelwandler-IC SN74HCT245N", "Texas Instruments", 2, "St.", 0.5831, B, BU, "https://buerklin.com/en/p/texas-instruments/logic-devices/sn74hct245n/62S8876", "")
z("-A8", "Zusatz-MCU RP2040-Zero", "Waveshare", 1, "St.", 4.90, B, "berrybase.de", "https://www.berrybase.de/waveshare-rp2040-zero-dual-core-133mhz-2mb-flash-usb-c-gpio-pins-mcu-board-ohne-header", "")
z("-U1, -A8", "Lochraster, Klemmen, Sockel, Widerstände 4,7 kΩ", "", 1, "Satz", 15.00, S, "reichelt.de", "", "Lochraster allein 4,21 €")
z("-A1", "Mini-PC gebraucht (Intel N100 / N150, ab 256 GB)", "höchstens 126 × 126 × 40 mm, z. B. Beelink EQ14", 1, "St.", 200.00, S, "Kleinanzeigen", "https://www.kleinanzeigen.de/s-pcs/mini-pc-n100/k0c228", "Angebote am 23.12.2026 von 199 bis 300 €, gerechnet am unteren Ende. Vor dem Kauf Gehäusemaß und eingebautes 230-V-Netzteil prüfen. Neu zuletzt 359 €")
z("-A2, -A2.2", "USB-2.0-Hub, 4 Plätze, passiv", "Hama 200121", 2, "St.", 5.66, B, "heise Preisvergleich", "https://preisvergleich.heise.de/hama-usb-hub-200121-a3479213.html", "")
z("-A2.3*", "USB-2.0-Hub im Metallgehäuse, neben dem INDX Link Board", "Waveshare USB-HUB-4U", 1, "St.", 17.90, B, "welectron.com", "https://welectron.com/Waveshare-USB-HUB-4U", "ohne Netzteil; erst kaufen, wenn Bondtech den Hub bestätigt (E15)")
z("-W14", "USB-Kabel A auf C, 0,15 m, geschirmt", "Lindy Anthra Line", 1, "St.", 18.80, B, "galaxus.de", "https://www.galaxus.de/en/s1/product/lindy-015m-usb-20-type-c-to-a-anthra-line-015-m-usb-20-usb-cables-10122789", "darf höchstens 0,2 m lang sein")
z("-A9", "Tablet Samsung Galaxy Tab A8", "gebraucht, 10,5 Zoll", 1, "St.", 90.00, S, "Kleinanzeigen", "https://www.kleinanzeigen.de/s-galaxy-tab-a8/k0", "Angebote am 23.12.2026 von 50 bis 129 €, Mitte rund 90 €")
z("-B5, -B6, -B9*, -B10*", "USB-Kameras K1 bis K4", "Arducam B0201 (3 ×), B0200 (1 ×)", 4, "St.", 63.90, B, "welectron.com", "https://welectron.com/Arducam-B0201-1080P-Low-Light-Wide-Angle-USB-Camera-Module-with-Microphone-for-Computer", "Preis aus der bisherigen Einkaufsliste, Wechselobjektive nicht enthalten")
g("G  Bondtech INDX und Filamentwechsler")
z("-A4, -A5", "INDX Toolhead (Smart Head mit Link Board)", "Bondtech", 1, "St.", usd(390), B, "bondtech.se", "https://www.bondtech.se/product/bondtech-indx-toolhead/", "390 $ ohne Steuer; Link Board laut Produktseite dabei")
z("INDX", "INDX Passive Tool", "T0 0,25 · T1, T2, T3, T6, T7, T8 0,5 · T9 1,0", 8, "St.", usd(45), B, "bondtech.se", "https://www.bondtech.se/product/indx-passive-tool-0-4mm-flexibles/", "8 Köpfe; passende Düsen beim Kauf wählen")
z("INDX", "INDX Tool Dock", "Bondtech", 8, "St.", usd(14.90), B, "bondtech.se", "https://www.bondtech.se/product/indx-tool-holder-2020/", "v23: 10 Plätze, v24: 8")
z("-W13", "INDX Link-Kabel 178 cm", "Bondtech XT30 2+2", 1, "St.", usd(24.90), B, "bondtech.se", "https://www.bondtech.se/product/indx-cable-harness-short/", "24,90 $ für 178 cm")
z("-A6, -A7", "Filamentwechsler ACE 2 Pro", "Anycubic", 2, "St.", 249.00, B, "eu.anycubic3d.com", "https://eu.anycubic3d.com/products/ace-2-pro", "Aktionspreis, regulär 329 €")
z("-W16", "USB-Kabel für ACE (Molex auf USB-A)", "Universal ACE USB Cable", 2, "St.", 22.00, B, "eBay", "", "Preis kann schwanken")
g("H  Kammer, Lüfter, Licht, Sensoren")
z("-E2", "Kammerheizer Panda Breath", "BIQU V1.1.2", 1, "St.", usd(145), B, "biqu.equipment", "https://biqu.equipment/products/biqu-panda-breath-v1-1-2", "145 $; Versand und Zoll nicht enthalten")
z("-M4…-M6", "Motorlüfter 60 × 60 × 15, 24 V", "Sunon MF60152V1-1000U-A99", 3, "St.", 7.83, B, BU, "https://www.buerklin.com/en/p/90B463/", "Temperaturbereich beim Händler nicht genannt")
z("-M7", "CPAP-Gebläse 24 V mit Regler", "WM7040", 1, "St.", 23.80, S, "Fachhandel", "", "20 € netto geschätzt")
z("-M8", "Umluftlüfter 140 mm, 24 V, IP67", "Noctua NF-A14 industrialPPC-24V-3000 PWM", 1, "St.", 39.90, B, "alternate.de", "https://www.alternate.de/Noctua/NF-A14-industrialPPC-24V-3000-SP-IP67-PWM-G", "")
z("-M9", "Servo mit Metallgetriebe", "MG90S", 1, "St.", 6.00, S, "Elektronikhandel", "", "")
z("-M10", "Schranklüfter 120 × 120 × 25, 24 V", "RS PRO 787-4019", 1, "St.", 27.70, B, RS, "https://de.rs-online.com/web/p/axiallufter/7874019", "")
z("Schrank", "Filtermatte mit Gitter 120 mm", "RS 737-4103 (nur 10er-Pack 96,00 €)", 1, "St.", 9.60, B, RS, "", "Anteil je Stück; einzeln anderswo kaufen")
z("-E3, -E4, -E5, -E6, -E7", "LED COB 24 V, 4000 K, CRI 90, 5 m, mit Profilen", "V-TAC", 1, "Satz", 63.87, B, "galaxus.de", "", "Artikel 37260650; Bedarf rund 1,2 m, kürzere Rolle spart")
z("-B4", "Lichtschranke 3 mm, 5 V", "Adafruit 2167 Break-Beam", 1, "St.", 5.05, B, "opencircuit.shop", "https://opencircuit.shop/product/ir-break-beam-sensors-premium-wire-header-ends", "nur bis 5,5 V, im Plan v24 berichtigt")
z("-B7, -B8", "Türkontakt Reed mit Magnet", "buyzero", 2, "St.", 2.99, B, "buyzero.de", "https://buyzero.de/products/turschalter-reedrelais-mit-magnet", "zurzeit ausverkauft")
z("-R2, -R3, -R4, -R5…-R7, -R8", "Temperaturfühler NTC 100k B3950", "", 7, "St.", 3.00, S, "3D-Druck-Handel", "", "-R1 steckt in der Heizmatte")
z("-R9", "Temperaturfühler PT1000", "", 1, "St.", 8.00, S, "Elektronikhandel", "", "")
z("-S3", "Kontakt-Pin der Düsen-Station", "Eigenbau, Zylinderstift Ø 3", 1, "St.", 2.00, S, "Normteilehandel", "", "")
g("I  Leitungen und Kleinmaterial")
z("-W27", "Motorleitung 4 × 0,75 geschirmt", "CY-JZ 4 × 0,75", 5, "m", 2.22, B, "zaehlerschrank24.de", "https://www.zaehlerschrank24.de/steuerleitung-geschirmt-cy-jz-4x0-75-1m-meterware.html", "Bedarf 4,1 m")
z("-W28", "Geberleitungen", "Kabel zum Motorsatz", 3, "St.", 10.00, S, "omc-stepperonline.com", "", "")
z("-W18, -W19, -W25, -W29, -W31, -W33, -W35, -W38, -W39, -W44, -W45", "Signalleitung 2 × 0,25", "LiYY 2 × 0,25", 32, "m", 0.714, B, BU, "https://www.buerklin.com/en/p/-/control-cables/liyy-02x0-25-grau/92F6751", "Preis ab 10 m; Bedarf rund 29 m nach Kabelliste")
z("-W24, -W32, -W37", "Signalleitung 4 × 0,25 geschirmt", "LiYCY 4 × 0,25", 10, "m", 1.7493, B, BU, "https://www.buerklin.com/en/p/-/control-cables/liycy-04x0-25-grau/94F3234", "Preis ab 10 m")
z("-W21, -W34, -W36", "Silikonleitung 2 × 0,75 für Licht, Bremsen, CPAP", "LAPP ÖLFLEX HEAT 180 SIHF 0046001", 14, "m", 2.7608, B, BU, "https://buerklin.com/en/p/lapp/control-cables/0046001-100/94F800", "Preis ab 10 m; Bedarf rund 13 m")
z("-W02…-W06", "Einzelader 2,5 mm² wärmebeständig, schwarz und blau", "H07V2-K 2,5 mm², HELU 64139 / 64141", 10, "m", 1.29, B, "conrad.at", "https://www.conrad.at/de/p/helu-64139-einzelader-h07v2-k-1-x-2-50-mm-schwarz-meterware-1524771.html", "je 5 m; Preis aus Österreich")
z("-W02…-W06", "Einzelader 2,5 mm² grün-gelb", "H07V-K 2,5 mm², HELU 29146", 5, "m", 1.79, B, "conrad.at", "https://www.conrad.at/de/p/helu-29146-einzelader-h07v-k-1-g-2-50-mm-gelb-gruen-meterware-1524361.html", "Schutzleiter, normales PVC reicht")
z("-W09", "Einzelader 4 mm² wärmebeständig, dunkelblau (0 V)", "H07V2-K 4 mm², HELU 64167", 5, "m", 2.29, B, "conrad.at", "https://www.conrad.at/de/p/helu-64167-einzelader-h07v2-k-1-x-4-mm-dunkelblau-meterware-1524751.html", "Mindestmenge 5 m")
z("-W08", "Einzelader 4 mm² wärmebeständig, orange (+24V-S)", "H07V2-K 4 mm²", 5, "m", 2.29, S, "Elektrohandel", "", "Preis wie dunkelblau angenommen; andere Farbe nur mit Kennzeichnung")
z("-W07…-W12", "Einzeladern 0,5 bis 1,5 mm² in kleinen Ringen", "H05V-K / H07V-K", 1, "Satz", 30.00, S, "Elektrohandel", "", "100-m-Ringe kosten 36 bis 54 € je Farbe, unnötig viel")
z("-W47", "USB-Kabel A auf B, 2 m, geschirmt", "", 1, "St.", 6.00, S, "Handel", "", "dem Hub liegt nur rund 1,2 m bei")
z("-W15, -W16, -W41", "USB-Leitung A auf C und 4 Verlängerungen", "RS 276-7733 und Handel", 1, "Satz", 35.00, S, "Handel", "", "USB A auf C allein 7,46 €")
z("Kleinteile", "Aderendhülsen, Wärmeleitpaste, Kabelbinder, Schrumpfschlauch, Beschriftung", "", 1, "Satz", 30.00, S, "Elektrohandel", "", "")

if __name__ == "__main__":
    # Vollstaendigkeit
    def expand(t):
        out = set()
        for teil in t.replace("*", "").split(","):
            m = re.match(r"\s*-([A-Z]+)([\d.]+)…-\1([\d.]+)", teil)
            if m:
                a, b = m[2], m[3]
                if "." in a:
                    p = a.split(".")[0]; out |= {f"-{m[1]}{p}.{i}" for i in range(int(a.split(".")[1]), int(b.split(".")[1]) + 1)}
                else: out |= {f"-{m[1]}{i}" for i in range(int(a), int(b) + 1)}
            else: out.add(teil.strip())
        return out
    hat = set().union(*[expand(p[0]) for p in P if len(p) > 1])
    fehlt = sorted(set().union(*[expand(q[0]) for q in GERAETE]) - hat)
    print("fehlende Betriebsmittel:", fehlt or "keine"); assert not fehlt

    wb = Workbook(); u = wb.active; u.title = "Übersicht"; w = wb.create_sheet("Einkaufsliste")
    PET, WS = "0F4C5C", "FFFFFF"; fk = Font(name="Arial", bold=True, color=WS, size=10); fn = Font(name="Arial", size=10); fb = Font(name="Arial", bold=True, size=10)
    ln = Side(style="thin", color="C9D1D6"); rd = Border(bottom=ln); wrap = Alignment(wrap_text=True, vertical="top")
    KOPF = ["Kennzeichen", "Bauteil", "Typ", "Menge", "Einheit", "Einzelpreis € brutto", "Gesamt € brutto", "Preisart", "Preisstand", "Anbieter", "Link", "Bemerkung", "Punkt 6"]
    w["A1"] = "Einkaufsliste Elektrik v24"; w["A1"].font = Font(name="Arial", bold=True, size=14, color=PET)
    w["A2"] = "Belegung (Tom, dauerhaft): " + BELEGUNG; w["A2"].font = fb
    for i, k in enumerate(KOPF, 1):
        c = w.cell(4, i, k); c.font = fk; c.fill = PatternFill("solid", fgColor=PET); c.alignment = Alignment(wrap_text=True, vertical="center")
    r = 5; grp = []; start = None
    for p in P:
        if len(p) == 1:
            if grp: grp[-1][2] = r - 1
            c = w.cell(r, 1, p[0]); c.font = fb
            for i in range(1, 14): w.cell(r, i).fill = PatternFill("solid", fgColor="E3EEF1")
            grp.append([p[0], r + 1, None]); r += 1; continue
        vals = p[:6] + [f"=D{r}*F{r}", p[6], STAND if p[6] == B else "", p[7], p[8], p[9], p[10]]
        for i, v in enumerate(vals, 1):
            c = w.cell(r, i, v); c.font = fn; c.alignment = wrap; c.border = rd
            if i in (6, 7): c.number_format = '#,##0.00'
        if p[6] == S: w.cell(r, 8).fill = PatternFill("solid", fgColor="FFF4D6")
        if p[8]: w.cell(r, 11).hyperlink = p[8]; w.cell(r, 11).alignment = Alignment(vertical="top"); w.cell(r, 12).value = p[9] or None; w.cell(r, 11).font = Font(name="Arial", size=10, color="1F5FBF", underline="single")
        r += 1
    grp[-1][2] = r - 1; last = r - 1
    w.cell(r, 1, "Summe").font = fb; c = w.cell(r, 7, f"=SUM(G5:G{last})"); c.font = fb; c.number_format = '#,##0.00'
    for i, b in enumerate([18, 40, 36, 7, 8, 12, 12, 11, 11, 20, 44, 46, 8], 1): w.column_dimensions[get_column_letter(i)].width = b
    w.freeze_panes = "C5"; w.auto_filter.ref = f"A4:M{last}"
    w.page_setup.orientation = "landscape"; w.page_setup.paperSize = 8; w.page_setup.fitToWidth = 1; w.page_setup.fitToHeight = 0; w.sheet_properties.pageSetUpPr.fitToPage = True; w.print_title_rows = "4:4"
    # Uebersicht
    u["A1"] = "Einkaufsliste Elektrik v24, Stand " + STAND; u["A1"].font = Font(name="Arial", bold=True, size=14, color=PET)
    u["A2"] = "Belegung (Tom, dauerhaft): " + BELEGUNG; u["A2"].font = fb
    for i, k in enumerate(["Gruppe", "Summe € brutto", "davon belegt €", "davon Schätzung €"], 1):
        c = u.cell(4, i, k); c.font = fk; c.fill = PatternFill("solid", fgColor=PET); c.alignment = Alignment(wrap_text=True)
    q = 5
    for n, a, e in grp:
        for i, v in enumerate([n, f"=SUM(Einkaufsliste!G{a}:G{e})", f'=SUMIF(Einkaufsliste!H{a}:H{e},"belegt",Einkaufsliste!G{a}:G{e})', f'=SUMIF(Einkaufsliste!H{a}:H{e},"Schätzung",Einkaufsliste!G{a}:G{e})'], 1):
            c = u.cell(q, i, v); c.font = fn; c.border = rd
            if i > 1: c.number_format = '#,##0.00'
        q += 1
    for i in range(1, 5):
        c = u.cell(q, i, "Summe Elektrik v24" if i == 1 else f"=SUM({get_column_letter(i)}5:{get_column_letter(i)}{q-1})"); c.font = fb; c.number_format = '#,##0.00'; c.fill = PatternFill("solid", fgColor="E3EEF1")
    q += 1
    u.cell(q, 1, "davon Punkt 6 (Heizmatte mit Schutz)").font = fb; c = u.cell(q, 2, f'=SUMIF(Einkaufsliste!M5:M{last},"x",Einkaufsliste!G5:G{last})'); c.font = fb; c.number_format = '#,##0.00'
    q += 2
    hin = ["Lesart",
        "Alle Preise brutto mit 19 % Mehrwertsteuer. Versand und Zoll sind nicht enthalten.",
        "„belegt“ heißt: am 23.12.2026 oder in der v23-Kostenliste auf einer Händlerseite gefunden. „Schätzung“ ist gelb.",
        "Dollarpreise: umgerechnet mit 0,85 € je $ (Annahme wie in v23) und 19 % Einfuhrumsatzsteuer.",
        "Mini-PC und Tablet werden gebraucht gekauft und sind mit Preisen aus Kleinanzeigen gerechnet (Schätzung). Ein neuer Mini-PC (zuletzt 359 €) wäre rund 160 € teurer.",
        "Nicht enthalten: Bettplatte, PEI-Bleche, Rahmen, Hülle, Druckteile, Filterkasten. Diese stehen in der Gesamtkostenliste.",
        "Die Leitungslängen gelten für v24 mit geraden Seiten.",
        "Vergleich mit v23: Dort sind Schätzungen netto und viele Teile als Satz zusammengefasst. Ein Vergleich der Summen wäre deshalb nicht ehrlich.",
        "Unterschied zu v23 an Teilen: ein Halbleiterrelais für das Bett weniger, das zweite durch ein Koppelrelais ersetzt, 2 Docks weniger; neu sind -F7, -F9 und ihre Leitung.",
        "Den Aufbau muss eine Elektrofachkraft vor der ersten Inbetriebnahme prüfen. Bestellt wurde nichts."]
    for i, h in enumerate(hin):
        c = u.cell(q, 1, h); c.font = fb if i == 0 else fn; c.alignment = wrap; u.merge_cells(start_row=q, start_column=1, end_row=q, end_column=4); u.row_dimensions[q].height = 15 if i == 0 or len(h) < 105 else 29; q += 1
    u.column_dimensions["A"].width = 52
    for k in "BCD": u.column_dimensions[k].width = 19
    wb.save(f"{ZIEL}/DTC5X_v24_Einkaufsliste_Elektrik.xlsx")
    zl = [p for p in P if len(p) > 1]; f = lambda c: round(sum(p[3] * p[5] for p in zl if c(p)), 2)
    res = dict(summe=f(lambda p: 1), belegt=f(lambda p: p[6] == B), schaetz=f(lambda p: p[6] == S), punkt6=f(lambda p: p[10] == "x"), positionen=len(zl)); print(res); json.dump(res, open("einkauf.json", "w"))
