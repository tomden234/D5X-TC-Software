"""D5X-TC v7 - Stueckliste (Excel): Elektrik und Mechanik gleich detailliert, Zuschnitt, Kabel, Klemmen, Leistungsbilanz, Sicherungen.
python3 -m v7.make_bom7"""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter as CL
from openpyxl.comments import Comment
from . import machine7 as P, bom7
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); V = P.VAR
F = "Arial"; HF = PatternFill("solid", fgColor="1F3864"); GF = PatternFill("solid", fgColor="D9E2F3"); YF = PatternFill("solid", fgColor="FFFF00")
thin = Side(style="thin", color="999999"); BRD = Border(left=thin, right=thin, top=thin, bottom=thin)
def hdr(ws, row, cols, widths):
    for j, (c, w) in enumerate(zip(cols, widths), 1):
        x = ws.cell(row=row, column=j, value=c); x.font = Font(name=F, bold=True, color="FFFFFF", size=10); x.fill = HF
        x.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True); x.border = BRD; ws.column_dimensions[CL(j)].width = w
    ws.row_dimensions[row].height = 30
def cell(ws, r, c, v, bold=False, color="000000", fmt=None, wrap=True, fill=None, al="left"):
    x = ws.cell(row=r, column=c, value=v); x.font = Font(name=F, size=10, bold=bold, color=color); x.alignment = Alignment(vertical="top", wrap_text=wrap, horizontal=al); x.border = BRD
    if fmt: x.number_format = fmt
    if fill: x.fill = fill
    return x
EUR = '#,##0.00 "€"'
RATE = "'Übersicht'!$C$6"

# ----------------------------------------------------------------------------------------------- Kabel
# Typ: (Benennung, Richtpreis je m)
KTYP = {
    "K1": ("Motorleitung LiYCY 4 × 0,75 mm² geschirmt", 2.2), "K2": ("Steuerleitung LiYY 2 × 0,5 mm²", 0.8), "K3": ("Sensorleitung LiYCY 3 × 0,25 mm² geschirmt", 0.9),
    "K4": ("Einzelader H07V-K 2,5 mm² rot / schwarz (DC-Stamm)", 1.2), "K5": ("Einzelader H07V-K 1,5 mm² schwarz / blau / grün-gelb (AC intern)", 0.7),
    "K6": ("Silikonleitung SiHF 3G1,0 mm² (180 °C, in der Kammer)", 3.0), "K7": ("Leitung LiYY 2 × 1,0 mm² (24-V-Verbraucher)", 1.0),
    "K8": ("Einzelader H05V-K 0,5 mm² dunkelblau (Steuerverdrahtung 24 V)", 0.3), "K9": ("Datenleitung LiYCY 4 × 0,25 mm² geschirmt", 1.1),
    "K10": ("Sammelleitung LiYY 10 × 0,14 mm²", 1.6), "K11": ("Einzelader H07V-K 2,5 mm² grün-gelb (Schutzleiter / Potentialausgleich)", 1.2),
}
CAB = [  # (von, nach, Typ, Laenge m, Stueck, Bemerkung)
    ("X0 Netzklemmen", "Hauptschalter, Filter, FI/LS, LS", "K5", 0.6, 9, "interne AC-Verdrahtung Einspeisung"),
    ("LS / X1", "Netzteile G1 (24 V), G2 (48 V)", "K5", 0.8, 6, "L, N, PE je Netzteil"),
    ("X1", "SSR V1 … V3, Schütz K2", "K5", 0.5, 12, "Heizkreise"),
    ("G1 24 V", "Sicherungsverteiler F1 … F10, X2", "K4", 0.6, 4, "+ / − doppelt geführt"),
    ("G2 48 V", "Schütz K1, Octopus Motorspannung", "K4", 0.8, 4, ""),
    ("X2", "PNOZ, Schütze, Koppelrelais, Taster", "K8", 0.5, 40, "Steuerverdrahtung in der E-Box"),
    ("Octopus M1 / M2", "Delta-Motor A1, A2 (Turm vorn links, oben)", "K1", 2.6, 2, "durch den Pfosten hinten rechts in die Haube"),
    ("Octopus M3 / M4", "Delta-Motor B1, B2 (Turm vorn rechts, oben)", "K1", 2.1, 2, ""),
    ("Octopus M5 / M6", "Delta-Motor C1, C2 (Turm hinten, oben)", "K1", 2.0, 2, ""),
    ("X4", "Bremsen Delta A1 … C2", "K2", 2.3, 6, "Freilaufdiode an der Bremse"),
    ("Octopus Endstops", "Lichtschranken Türme oben (6)", "K3", 2.3, 6, "Schirm einseitig an der E-Box"),
    ("Octopus M7 … M9", "Bett-Motoren U, V, W (im Grundrahmen)", "K1", 1.9, 3, ""),
    ("X4", "Bremsen Bett U, V, W", "K2", 1.9, 3, ""),
    ("Octopus Endstops", "Lichtschranken Bett unten (3)", "K3", 1.9, 3, ""),
    ("Octopus M10", "Förderband-Motor (Infinity Bed)", "K1", 2.2, 1, "bewegt mit dem Bett: Schlaufe 300 mm"),
    ("SSR V1", "Bettheizung 230 V + Bimetall 130 °C", "K6", 2.2, 1, "bewegt mit dem Bett"),
    ("Octopus TB", "NTC Bett", "K3", 2.2, 1, ""),
    ("SSR V2 / V3", "Umluftheizer rechts / links + Bimetall", "K6", 2.0, 2, "rechts 1,5 m, links 2,5 m"),
    ("Octopus T1 / T2", "PT1000 Kammer oben / unten", "K3", 1.8, 2, ""),
    ("Octopus HE0 / FAN", "Trockenbox rechts: Heizer, Lüfter", "K7", 1.6, 2, ""),
    ("Octopus T3, IO", "Trockenbox rechts: NTC, AM2302, 5 Laufsensoren", "K10", 1.6, 1, ""),
    ("Octopus HE1 / FAN", "Trockenbox links: Heizer, Lüfter", "K7", 3.0, 2, "über den Grundrahmen nach vorn links"),
    ("Octopus T4, IO", "Trockenbox links: NTC, AM2302, 5 Laufsensoren", "K10", 3.0, 1, ""),
    ("F3", "CPAP-Gebläse (Haube)", "K7", 2.0, 1, ""),
    ("Octopus FAN (PWM)", "CPAP-Treiber PWM", "K3", 2.0, 1, ""),
    ("Octopus FAN", "Abluftlüfter (hinten links oben)", "K7", 2.6, 1, ""),
    ("Octopus FAN", "Haubenlüfter (2)", "K7", 2.0, 2, ""),
    ("Octopus HE2", "LED-Kammerlicht (2 Streifen)", "K7", 2.5, 2, ""),
    ("X5", "Türschalter unten / oben (2-kanalig)", "K9", 2.6, 2, ""),
    ("X5", "Not-Halt-Taster (Front, 2 Öffner) + Reset", "K9", 2.6, 2, ""),
    ("X5", "Rauch- / Wärmemelder (Kammerdecke)", "K3", 2.4, 1, ""),
    ("F8", "DC/DC 5 V + Raspberry Pi (Haube)", "K7", 2.2, 1, ""),
    ("F2", "INDX Link Board (Haube)", "K7", 2.2, 1, "ab dort Bondtech-Kabel AWG18"),
    ("PE-Schiene", "Rahmen, Türen, Paneele, Trockenboxen, Haube", "K11", 0.8, 14, "Potentialausgleich, Zahnscheiben"),
]
# ----------------------------------------------------------------------------------------------- Elektrik
# (Baugruppe, Benennung, Spezifikation, Hersteller / Typ, Menge, Einheit, Preis, Waehrung, Status, Bemerkung)   Menge darf "=Formel" sein
N = "neu v7"; A1_ = "aus BOM v1"; TP = "Typ prüfen"; AN = "Annahme"
ELEK = [
 ("E1 Netz und Schutz", "Netzanschlussleitung mit Schukostecker", "H07RN-F 3G2,5 mm², 3 m, 16 A", "Lapp / konfektioniert", 1, "Stk", 18.0, "EUR", N, "Anschlusswert ≈ 2,4 kW → 16-A-Steckdose mit eigener Sicherung"),
 ("E1 Netz und Schutz", "Kabelverschraubung M25 mit Gegenmutter", "IP68, Klemmbereich 9 … 17 mm", "Lapp SKINTOP ST-M 25", 1, "Stk", 4.0, "EUR", N, ""),
 ("E1 Netz und Schutz", "Hauptschalter mit Not-Aus-Funktion", "3-polig, 25 A, Griff rot / gelb, abschließbar, Einbau", "Eaton P1-25/EA/SVB", 1, "Stk", 35.0, "EUR", TP, ""),
 ("E1 Netz und Schutz", "Netzfilter einphasig", "250 V, 16 A, Flachstecker 6,3", "Schaffner FN2090-16-06", 1, "Stk", 28.0, "EUR", TP, ""),
 ("E1 Netz und Schutz", "FI/LS-Schalter", "B16, 30 mA, Typ A, 1P+N", "Siemens 5SU1356-6KK16", 1, "Stk", 48.0, "EUR", A1_, ""),
 ("E1 Netz und Schutz", "Leitungsschutzschalter Netzteil 24 V", "C6, 1-polig", "Siemens 5SL6106-7", 1, "Stk", 9.0, "EUR", TP, "Q1"),
 ("E1 Netz und Schutz", "Leitungsschutzschalter Netzteil 48 V", "C4, 1-polig", "Siemens 5SL6104-7", 1, "Stk", 9.0, "EUR", TP, "Q2"),
 ("E1 Netz und Schutz", "Leitungsschutzschalter Bettheizung", "B4, 1-polig", "Siemens 5SL6104-6", 1, "Stk", 9.0, "EUR", TP, "Q3, 600 W"),
 ("E1 Netz und Schutz", "Leitungsschutzschalter Kammerheizung", "B6, 1-polig", "Siemens 5SL6106-6", 1, "Stk", 9.0, "EUR", TP, "Q4, 2 × 400 W"),
 ("E1 Netz und Schutz", "Sicherheitsrelais Not-Halt / Türen", "2-kanalig, 24 V DC, 2 Schließer", "Pilz PNOZ s3", 1, "Stk", 175.0, "EUR", A1_, "trennt Motorspannung 48 V und Heizkreise"),
 ("E1 Netz und Schutz", "Schütz K1 Motorspannung, K2 Heizung", "9 A AC-3, Spule 24 V DC, 1 Hilfsschließer", "Siemens 3RT2016-1BB41", 2, "Stk", 48.0, "EUR", A1_, "Rückführkreis über Hilfskontakte"),
 ("E1 Netz und Schutz", "Not-Halt-Taster mit Schutzkragen", "Pilz 38 mm, 2 Öffner", "Eaton M22-PVT45P + 2 × M22-K01", 1, "Satz", 38.0, "EUR", A1_, "an der Front neben der Tür"),
 ("E1 Netz und Schutz", "Reset-Leuchttaster blau", "24 V LED, 1 Schließer", "Eaton M22-DL-B + M22-K10 + M22-LED-B", 1, "Satz", 22.0, "EUR", TP, ""),
 ("E1 Netz und Schutz", "Sicherheitssensor Tür, magnetisch codiert", "2-kanalig, mit Betätiger", "z. B. Schmersal BNS 260 / Pilz PSENmag", 2, "Stk", 55.0, "EUR", TP, "untere Tür und Servicetür"),
 ("E1 Netz und Schutz", "Rauch- / Wärmemelder mit Relaisausgang", "24 V", "z. B. Hekatron / Ei Electronics", 1, "Stk", 65.0, "EUR", A1_, "an der Kammerdecke, wirkt auf PNOZ"),
 ("E2 Netzteile", "Netzteil G1, 24 V 750 W", "31,3 A, PFC, lüfterlos, Kontaktkühlung", "Mean Well UHP-750-24", 1, "Stk", 170.0, "EUR", TP, "Last siehe Blatt Leistung; v5 hatte UHP-500-24"),
 ("E2 Netzteile", "Netzteil G2, 48 V 350 W", "7,3 A, PFC", "Mean Well UHP-350-48", 1, "Stk", 78.0, "EUR", A1_, "nur Delta- und Bett-Treiber"),
 ("E2 Netzteile", "DC/DC-Wandler 24 → 5 V, 6 A", "Hutschiene", "Mean Well DDR-30G-5", 1, "Stk", 24.0, "EUR", A1_, "Raspberry Pi 5 + Display"),
 ("E2 Netzteile", "Sicherungsverteiler Flachsicherung ATO, 10-fach", "mit Minus-Sammelschiene, LED-Anzeige", "generisch (z. B. Blue Sea ST Blade)", 1, "Stk", 30.0, "EUR", N, "F1 … F10, Werte siehe Blatt Sicherungen"),
 ("E2 Netzteile", "Flachsicherungen ATO Sortiment", "2 / 3 / 4 / 5 / 7,5 / 10 A", "Littelfuse", 1, "Satz", 8.0, "EUR", N, ""),
 ("E2 Netzteile", "Sicherungshalter 48 V + Sicherung 10 A träge", "6,3 × 32, Hutschiene", "Phoenix Contact / generisch", 1, "Stk", 9.0, "EUR", TP, "F11"),
 ("E3 Steuerung", "Hauptplatine", "STM32H723, 10 Treiberplätze, Motorspannung bis 56 V", "BIGTREETECH Octopus Max EZ V1.0", 1, "Stk", 90.0, "EUR", A1_, "in der E-Box; 6 Delta + 3 Bett + Förderband"),
 ("E3 Steuerung", "Schrittmotortreiber Delta und Bett", "TMC5160, 48 V, bis 2,5 A", "BIGTREETECH EZ5160 Pro", 9, "Stk", 22.0, "EUR", A1_, ""),
 ("E3 Steuerung", "Schrittmotortreiber Förderband", "TMC2209", "BIGTREETECH EZ2209", 1, "Stk", 6.0, "EUR", A1_, ""),
 ("E3 Steuerung", "Rechner", "Raspberry Pi 5, 8 GB", "Raspberry Pi SC1112", 1, "Stk", 85.0, "EUR", A1_, "in der Haube; Klipper, Moonraker, Mainsail"),
 ("E3 Steuerung", "NVMe-Base + SSD 256 GB", "", "Pimoroni / Samsung", 1, "Satz", 50.0, "EUR", A1_, ""),
 ("E3 Steuerung", "Aktivkühler Pi 5", "", "Raspberry Pi SC1148", 1, "Stk", 6.0, "EUR", A1_, ""),
 ("E3 Steuerung", "Touch-Display 7 Zoll", "DSI, kapazitiv", "Raspberry Pi Touch Display 2", 1, "Stk", 70.0, "EUR", TP, "an der Haubenblende vorn"),
 ("E3 Steuerung", "Kamera Kammer", "Weitwinkel, Autofokus", "Raspberry Pi Camera Module 3 Wide", 1, "Stk", 40.0, "EUR", TP, "+ FFC-Kabel 500 mm für Pi 5"),
 ("E3 Steuerung", "USB-Kabel Pi → INDX Link Board", "A – C, 0,2 m", "generisch", 1, "Stk", 6.0, "EUR", N, "Bondtech: USB + Link-Kabel zusammen höchstens 2 m"),
 ("E3 Steuerung", "USB-Kabel Pi → Octopus", "A – C, 2 m, geschirmt, Ferrit", "generisch", 1, "Stk", 9.0, "EUR", N, ""),
 ("E3 Steuerung", "Koppelrelais Bremsen Delta / Bremsen Bett / Freigabe", "24 V DC, 6 A, Wechsler, Hutschiene", "Finder 38.51.7.024.0050", 3, "Stk", 9.0, "EUR", TP, "Bremsen fallen bei Not-Halt und Stromausfall ein"),
 ("E3 Steuerung", "Freilaufdiode für Bremsen", "1 A, 400 V", "1N4004", 9, "Stk", 0.1, "EUR", N, "direkt an jeder Bremse"),
 ("E4 Antriebe", "Schrittmotor Delta mit Federdruckbremse", "NEMA17, ≥ 0,55 Nm, 2,0 … 2,5 A, Bremse 24 V", "z. B. StepperOnline NEMA17 mit Bremse", 6, "Stk", 46.0, "EUR", TP, "über der Kammerdecke, außerhalb der Wärme"),
 ("E4 Antriebe", "Schrittmotor Bett mit Federdruckbremse", "wie Delta (gleiches Ersatzteil)", "z. B. StepperOnline NEMA17 mit Bremse", 3, "Stk", 46.0, "EUR", TP, "im Grundrahmen"),
 ("E4 Antriebe", "Gabellichtschranke Endlage Türme oben", "Wiederholgenauigkeit < 0,01 mm, 5 … 24 V", "Omron EE-SX672", 6, "Stk", 12.0, "EUR", A1_, "je Wagen eine"),
 ("E4 Antriebe", "Gabellichtschranke Endlage Bett unten", "", "Omron EE-SX672", 3, "Stk", 12.0, "EUR", A1_, ""),
 ("E4 Antriebe", "Anschlussstecker für Lichtschranke", "4-polig, Lötanschluss", "Omron EE-1001", 9, "Stk", 2.5, "EUR", TP, ""),
 ("E5 Heizung und Luft", "Halbleiterrelais Bett, Kammer 1, Kammer 2", "25 A, Nullspannungsschalter, Ansteuerung 3 … 32 V DC", "Crydom D2425", 3, "Stk", 45.0, "EUR", A1_, "V1 … V3"),
 ("E5 Heizung und Luft", "Kühlkörper SSR", "", "Crydom HS201", 3, "Stk", 15.0, "EUR", A1_, ""),
 ("E5 Heizung und Luft", "Umluftheizer Kammer", "PTC, 230 V, 400 W, mit Lüfter", "z. B. Stego / Pfannenberg", 2, "Stk", 120.0, "EUR", A1_, "Kammer 1,17 m³: Verlust ≈ 600 W bei 60 °C innen"),
 ("E5 Heizung und Luft", "Thermoschalter Bimetall, Öffner", "130 °C (Bett), 120 °C (2 × Heizer), 250 V 10 A", "Thermik / Klixon", 3, "Stk", 9.0, "EUR", A1_, "in Reihe im Lastkreis"),
 ("E5 Heizung und Luft", "Temperaturfühler Kammer oben / unten", "PT1000, Kabelfühler", "Heraeus", 2, "Stk", 9.0, "EUR", A1_, ""),
 ("E5 Heizung und Luft", "PTC-Heizelement Trockenbox", "24 V, 100 W, mit Alu-Lamellen", "generisch", 2, "Stk", 14.0, "EUR", N, "je Box eines"),
 ("E5 Heizung und Luft", "Radiallüfter Trockenbox", "5015, 24 V, Kugellager", "Sunon / Delta", 2, "Stk", 7.0, "EUR", N, ""),
 ("E5 Heizung und Luft", "Thermoschalter Trockenbox", "Bimetall, Öffner, 90 °C", "generisch KSD301", 2, "Stk", 2.0, "EUR", N, "in Reihe mit dem PTC"),
 ("E5 Heizung und Luft", "NTC 100 k, Trockenbox", "B3950, mit Öse M3", "generisch", 2, "Stk", 2.0, "EUR", N, ""),
 ("E5 Heizung und Luft", "Feuchte- / Temperatursensor Trockenbox", "AM2302 (DHT22), 3,3 … 5 V", "Aosong", 2, "Stk", 6.0, "EUR", N, "Klipper: sensor_type AM2302"),
 ("E5 Heizung und Luft", "Abluftlüfter", "119 × 119 × 25, 24 V DC", "ebm-papst 4414 F", 1, "Stk", 35.0, "EUR", TP, ""),
 ("E5 Heizung und Luft", "Filterkartusche Abluft", "HEPA H13 + Aktivkohle", "generisch", 1, "Satz", 45.0, "EUR", A1_, ""),
 ("E5 Heizung und Luft", "Rückschlagklappe DN100 + Abluftstutzen", "", "generisch", 1, "Stk", 25.0, "EUR", A1_, ""),
 ("E5 Heizung und Luft", "Lüfter Haube (Antriebsraum)", "92 mm, 24 V", "Noctua NF-A9 24V", 2, "Stk", 22.0, "EUR", A1_, ""),
 ("E5 Heizung und Luft", "Lüfter E-Box mit Filtergitter", "80 mm, 24 V", "generisch", 2, "Stk", 12.0, "EUR", N, ""),
 ("E5 Heizung und Luft", "CPAP-Gebläse Bauteilkühlung mit Treiber", "7040, 24 V, PWM", "WS7040-24-V200", 1, "Stk", 45.0, "EUR", TP, "in der Haube, Schlauch im Versorgungsstrang"),
 ("E5 Heizung und Luft", "LED-Streifen Kammerlicht", "24 V, CRI > 90, im Alu-Profil", "generisch", 3, "m", 9.0, "EUR", A1_, ""),
 ("E6 Filamentsensorik", "Laufsensor je Schlauch", "Mikroschalter mit Rollenhebel im Druckgehäuse", "Omron D2F-01F", 10, "Stk", 3.9, "EUR", A1_, "8 belegt + 2 für die Reserveplätze"),
 ("E7 Klemmen", "Durchgangsklemme 2,5 mm², grau", "2-Leiter, Push-in", "WAGO TOPJOB S 2002-1201", 60, "Stk", 0.9, "EUR", N, "Leisten X0 … X6, siehe Blatt Klemmen"),
 ("E7 Klemmen", "Durchgangsklemme 2,5 mm², blau", "2-Leiter", "WAGO TOPJOB S 2002-1204", 25, "Stk", 0.9, "EUR", N, "N und 0 V"),
 ("E7 Klemmen", "Schutzleiterklemme 2,5 mm²", "2-Leiter, grün-gelb", "WAGO TOPJOB S 2002-1207", 15, "Stk", 2.2, "EUR", N, ""),
 ("E7 Klemmen", "Durchgangsklemme 2,5 mm², 4-Leiter", "", "WAGO TOPJOB S 2002-1401", 10, "Stk", 1.6, "EUR", N, "Verteilung 24 V / 0 V"),
 ("E7 Klemmen", "Abschluss- und Zwischenplatte", "", "WAGO 2002-1291", 12, "Stk", 0.4, "EUR", N, ""),
 ("E7 Klemmen", "Endklammer für Hutschiene 35", "", "WAGO 249-116", 20, "Stk", 0.5, "EUR", N, ""),
 ("E7 Klemmen", "Steckbrücker 2-fach / 5-fach", "", "WAGO 2002-402 / 2002-405", 26, "Stk", 0.6, "EUR", N, ""),
 ("E7 Klemmen", "Verbindungsklemme mit Hebel, 3-Leiter / 5-Leiter", "0,14 … 4 mm²", "WAGO 221-413 / 221-415", 40, "Stk", 0.5, "EUR", N, "Abzweige in Haube, Grundrahmen, Trockenboxen"),
 ("E7 Klemmen", "Hutschiene 35 × 7,5, gelocht", "1 m", "generisch", 3, "Stk", 6.0, "EUR", N, ""),
 ("E7 Klemmen", "Verdrahtungskanal geschlitzt 25 × 40", "2 m", "generisch", 3, "Stk", 9.0, "EUR", N, ""),
 ("E7 Klemmen", "Beschriftung Klemmen und Leitungen", "", "WAGO WMB / Kabelmarkierer", 1, "Satz", 25.0, "EUR", N, ""),
 ("E8 Steckverbinder und Kleinteile", "Steckverbinder Motor-Trennstelle", "4-polig, 5 A", "Molex Micro-Fit 3.0, Paar", 12, "Paar", 2.5, "EUR", N, "Motoren ohne Löten tauschbar"),
 ("E8 Steckverbinder und Kleinteile", "Steckverbinder Platine", "JST-XH 2 / 3 / 4-polig, Sortiment + Crimpkontakte", "JST", 1, "Satz", 15.0, "EUR", N, ""),
 ("E8 Steckverbinder und Kleinteile", "Aderendhülsen-Sortiment", "0,25 … 2,5 mm², isoliert", "generisch", 1, "Satz", 15.0, "EUR", N, ""),
 ("E8 Steckverbinder und Kleinteile", "Kabelverschraubungen", "M16 (12 ×), M20 (6 ×) mit Gegenmutter", "Lapp SKINTOP ST-M", 18, "Stk", 2.0, "EUR", N, "E-Box, Haube, Trockenboxen"),
 ("E8 Steckverbinder und Kleinteile", "Silikon-Durchführungstüllen Kammerwand", "Ø 20 … 30", "generisch", 8, "Stk", 2.0, "EUR", N, ""),
 ("E8 Steckverbinder und Kleinteile", "Schrumpfschlauch, Kabelbinder, Gewebeschlauch", "", "generisch", 1, "Satz", 35.0, "EUR", N, ""),
 ("E8 Steckverbinder und Kleinteile", "Erdungsband mit Ösen", "Türen, Paneele, Haube", "generisch", 10, "Stk", 2.5, "EUR", N, ""),
]
# ----------------------------------------------------------------------------------------------- Mechanik
tot = bom7.profile_totals(); cl = bom7.cutlist(); pn = bom7.panels()
A_PAN = sum(w * h for n, w, h, q in pn[:5]) / 1e6; RAIL_L = 1550 if P.V9 else 1620; BELT = 6 * 2 * (P.Z_DRIVE - P.Z_IDLER + 40) / 1000
MECH = [
 ("M1 Rahmen", "Strebenprofil 40 × 40L, Nut 10", f"Zuschnitte laut Blatt Zuschnitt, zusammen {tot['40 × 40']/1000:.1f} m", "Bosch Rexroth 3842993120", "='Zuschnitt'!$H$3", "m", 27.0, "EUR", A1_, "Preis je m aus BOM v1 abgeleitet"),
 ("M1 Rahmen", "Strebenprofil 40 × 80L, Nut 10", f"Türme und Grundrahmen, zusammen {tot['40 × 80']/1000:.1f} m", "Bosch Rexroth 40 × 80L", "='Zuschnitt'!$H$4", "m", 45.0, "EUR", TP, "Bestellnummer beim Zuschnitt prüfen"),
 ("M1 Rahmen", "Knotenblech Ring / Pfosten", "Alu 5 mm gelasert, 4 Bohrungen, Winkel je Ecke", "Laserteil D5X7-BL-01", 70, "Stk", 4.5, "EUR", N, "35 Riegel × 2 Enden; Ecken haben 109° … 141°"),
 ("M1 Rahmen", "Eckplatte oben / unten", "Alu 8 mm gefräst, verbindet 2 Riegel + Pfosten", "CNC D5X7-CNC-13", 12, "Stk", 26.0, "EUR", N, "Kopfring und Grundrahmen"),
 ("M1 Rahmen", "Bodenplatte Sechseck", f"Alu 10 mm, {P.HO[:,0].max()-P.HO[:,0].min():.0f} × {P.HO[:,1].max()-P.HO[:,1].min():.0f}, wasserstrahlgeschnitten", "Zuschnitt D5X7-BL-02", 1, "Stk", 260.0, "EUR", N, "trägt Bettantriebe und Turmfüße"),
 ("M1 Rahmen", "Lenkrolle mit Stellfuß", "Tragkraft 150 kg, Höhe ≈ 65", "z. B. Tente / Blickle", 6, "Stk", 48.0, "EUR", A1_, "an den 6 Ecken"),
 ("M1 Rahmen", "Rollen-Adapterplatte", "Alu 8 mm", "CNC D5X7-CNC-16", 6, "Stk", 18.0, "EUR", A1_, ""),
 ("M1 Rahmen", "Abdeckkappe 40 × 40 / 40 × 80", "PA schwarz", "Bosch Rexroth 3842548774", 20, "Stk", 0.9, "EUR", A1_, ""),
 ("M2 Türme und Führungen", "Profilschiene MGN15", f"L = {RAIL_L}, einteilig, 2 je Turm", f"Hiwin MGNR15R{RAIL_L}", 6, "Stk", 150.0, "EUR", TP, "gemeinsam für Delta- und Bettschlitten"),
 ("M2 Türme und Führungen", "Führungswagen MGN15H", "Vorspannung Z1", "Hiwin MGN15H", 12, "Stk", 46.0, "EUR", A1_, "6 Delta + 6 Bett"),
 ("M2 Türme und Führungen", "Turmanker", "Alu, 80 × 36, Tiefe 25 (Turm C) / 52 (A, B)", "CNC D5X7-CNC-12", 12, "Stk", 18.0, "EUR", N, "je Turm auf z −280 / 500 / 1000 / 1434"),
 ("M2 Türme und Führungen", "Schaltfahne Endlage", "Edelstahl 1 mm", "Laserteil D5X7-BL-03", 9, "Stk", 2.0, "EUR", N, ""),
 ("M3 Delta-Antrieb", "Zahnriemen GT2, 9 mm breit", f"offen, 6 Stränge je ≈ {BELT/6:.1f} m", "Gates PowerGrip GT3 2MGT-9", "=ROUNDUP(%.2f*1.1,0)" % BELT, "m", 6.5, "EUR", N, "Riemenlänge = 2 × Achsabstand + Klemmung"),
 ("M3 Delta-Antrieb", "Zahnscheibe GT2 20 Zähne, 9 mm, Bohrung 5", "", "Gates / generisch", 6, "Stk", 6.0, "EUR", N, ""),
 ("M3 Delta-Antrieb", "Umlenk-Zahnrolle GT2 20 Zähne, 9 mm, kugelgelagert", "Bohrung 5", "generisch", 6, "Stk", 5.0, "EUR", N, ""),
 ("M3 Delta-Antrieb", "Antriebsbock mit Motorflansch", "7075, gefräst", "CNC D5X7-CNC-02", 6, "Stk", 55.0, "EUR", A1_, "über der Kammerdecke"),
 ("M3 Delta-Antrieb", "Spannrollenbock", "6082, Langloch 20 mm", "CNC D5X7-CNC-03", 6, "Stk", 38.0, "EUR", A1_, ""),
 ("M3 Delta-Antrieb", f"Delta-Wagen mit Ausleger {P.C_OFF:.0f} und Riemenklemme", "7075", "CNC D5X7-CNC-01", 6, "Stk", 60.0, "EUR", N, "Kugelbolzen auf R 290"),
 ("M4 Arme und Gelenke", "CFK-Rohr pultrudiert 10 × 8", f"L = {P.ARM_L-36:.0f} (Arm {P.ARM_L:.0f} Kugel – Kugel)", "z. B. R&G / CG-Tec", 8, "Stk", 12.0, "EUR", A1_, "6 + 2 Ersatz, Endstücke eingeklebt"),
 ("M4 Arme und Gelenke", "Arm-Endstück mit Magnetpfanne", "7075, Sitz für Ringmagnet", "CNC D5X7-CNC-09", 12, "Stk", 12.0, "EUR", A1_, ""),
 ("M4 Arme und Gelenke", "Stahlkugel Ø 12,7 mit Gewindezapfen M5", "100Cr6 gehärtet, G10", "z. B. Kugel Pompel", 12, "Stk", 3.5, "EUR", A1_, "6 am Wagen, 6 am Dreieck"),
 ("M4 Arme und Gelenke", "Ringmagnet N52 Ø 12 × 6 × 4", "", "supermagnete", 24, "Stk", 1.9, "EUR", A1_, ""),
 ("M4 Arme und Gelenke", "Zugfeder Arm-Sicherung", "Vorspannung ≈ 15 N", "Gutekunst", 12, "Stk", 1.2, "EUR", A1_, ""),
 ("M5 Kopf", "INDX Development Kit", "Smart Toolhead, Link Board, Crimp-Satz, Link-Kabel", "Bondtech BDL01IDX41841", 1, "Stk", 390.0, "USD", "Web 11/2026", "Preis laut bondtech.se, Lieferstatus dort: Rückstand"),
 ("M5 Kopf", "INDX Passive Tool", "Steel CHT, Düse nach Wahl", "Bondtech INDX Tool", P.N_TOOLS, "Stk", 45.0, "USD", "Web 11/2026", ""),
 ("M5 Kopf", "INDX Dock-Zubehör (Magnete, Federn)", "für gedruckte Docks", "Bondtech", P.N_TOOLS, "Satz", 4.9, "USD", A1_, ""),
 ("M5 Kopf", "Effektor-Dreieck", "7075-T6, 10 mm, 6 Kugelsitze, Finger mit 20 mm Spalt", "CNC D5X7-CNC-04", 1, "Stk", 140.0, "EUR", A1_, "unverändert aus v5 (CNC-10)"),
 ("M5 Kopf", "INDX-Träger", "7075, Anschraubbild wie MGN12H", "CNC D5X7-CNC-05", 1, "Stk", 90.0, "EUR", A1_, "unverändert aus v5 (CNC-11)"),
 ("M5 Kopf", "Führungsbogen am Werkzeug", "PA-CF gedruckt, R 60 / 65° + 60 gerade", "Druckteil D5X7-DR-01", P.N_TOOLS, "Stk", 0.0, "EUR", A1_, ""),
 ("M5 Kopf", "Steckverschraubung PTFE 4 mm", "am Führungsbogen", "ECAS04", P.N_TOOLS, "Stk", 2.0, "EUR", A1_, ""),
 ("M6 Bett", "Infinity Bed P1", "Förderband PEI, AC-Heizung, 254 × 235", "BIQU × FOXLT 1060000931", 1, "Stk", 259.0, "USD", A1_, "nicht vorab gekauft; Hüllmaß ist Annahme"),
 ("M6 Bett", "Bettstern", "7075, 12 mm, Mittelplatte + 3 Ausleger", "CNC D5X7-CNC-07", 1, "Satz", 380.0, "EUR", A1_, "an das echte Bettmodul anpassen"),
 ("M6 Bett", "Gelenkstrebe mit Kugelsitz", "7075, 60 lang", "CNC D5X7-CNC-08", 3, "Stk", 40.0, "EUR", A1_, ""),
 ("M6 Bett", "Stahlkugel 5/8\" mit Zapfen M8", "G10", "Kugel Pompel", 3, "Stk", 8.0, "EUR", A1_, ""),
 ("M6 Bett", "Bettschlitten mit Drehgelenk", "6082", "CNC D5X7-CNC-06", 3, "Stk", 70.0, "EUR", A1_, ""),
 ("M6 Bett", "Kugelgewindetrieb SFU1204", "L ≈ 400, C7, Enden für BK10 / BF10", "TBI / generisch", 3, "Stk", 55.0, "EUR", N, "Hub −72 … +72 um die Mittellage"),
 ("M6 Bett", "Festlager BK10 + Loslager BF10", "", "generisch", 3, "Satz", 28.0, "EUR", N, ""),
 ("M6 Bett", "Kupplung 5 / 8 mm, spielfrei", "", "z. B. R+W / Ruland", 3, "Stk", 28.0, "EUR", A1_, ""),
 ("M6 Bett", "Motorplatte Bett", "6082, im Grundrahmen", "CNC D5X7-CNC-15", 3, "Stk", 45.0, "EUR", A1_, ""),
 ("M6 Bett", "Mutternhalter Spindel", "7075", "CNC D5X7-CNC-14", 3, "Stk", 35.0, "EUR", A1_, ""),
 ("M7 Docks und Schlauch", "Dockleiste 15 × 15", f"L = {2*(P.LANE_HALF+15):.0f}", "MakerBeam XL / Misumi HFS3-1515", 1, "Stk", 14.0, "EUR", A1_, "Bondtech-Dock 1515 passt direkt"),
 ("M7 Docks und Schlauch", "Dockhalter links / rechts", "6082, zur schrägen Wand", "CNC D5X7-CNC-10", 2, "Stk", 32.0, "EUR", N, ""),
 ("M7 Docks und Schlauch", "Dock (Bondtech-Vorlage angepasst)", "ASA", "Druckteil D5X7-DR-02", P.N_SLOTS, "Stk", 0.0, "EUR", A1_, ""),
 ("M7 Docks und Schlauch", "Trennblech Schlauchgasse", f"Alu 2 mm gelasert, {P.Y_LANE-P.Y_F:.0f} × {P.Z_L1-P.Z_L0:.0f}, gestuft", "Laserteil D5X7-BL-04", P.N_SLOTS + 1, "Stk", 9.0, "EUR", N, ""),
 ("M7 Docks und Schlauch", "Deckblech Gassen", "Alu 2 mm", "Laserteil D5X7-BL-05", 1, "Stk", 8.0, "EUR", N, ""),
 ("M7 Docks und Schlauch", "Halterleiste im Türsturz", f"Alu 34 × 14 × {2*(P.LANE_HALF+15):.0f}, {P.N_SLOTS} Gewinde M6", "CNC D5X7-CNC-11", 1, "Stk", 30.0, "EUR", N, ""),
 ("M7 Docks und Schlauch", "Schlauchhalter mit Steckverschraubung", "PC4-M6 gerade", "generisch", P.N_SLOTS, "Stk", 2.0, "EUR", N, ""),
 ("M7 Docks und Schlauch", "PTFE-Schlauch 4 × 2", "8 × (0,85 frei + 0,3 … 0,7 fest + Box)", "Capricorn XS", 15, "m", 2.2, "EUR", A1_, ""),
 ("M7 Docks und Schlauch", "Teilewanne", "Edelstahl 1 mm, 380 × 340 × 78", "Kantteil D5X7-BL-06", 1, "Stk", 45.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Gehäuse Trockenbox", f"Alu-Verbund 3 mm, {P.BOX_W:.0f} × {P.BOX_DEP:.0f} × {P.BOX_H:.0f}, gekantet / verschraubt", "Zuschnitt D5X7-BL-07", 2, "Stk", 85.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Tür Trockenbox", f"Polycarbonat 6 mm, {P.BOX_W:.0f} × {P.BOX_H:.0f}", "Zuschnitt D5X7-BL-08", 2, "Stk", 40.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Isolierung innen", "10 mm, selbstklebend", "Armacell Armaflex", 1.5, "m²", 30.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Spulenachse mit 2 Lagern 608", "Alu-Rohr Ø 22, fliegend gelagert", "Drehteil D5X7-DT-01", 2 * P.BOX_N, "Stk", 14.0, "EUR", N, "alle 5 Plätze je Box bestückt"),
 ("M8 Trockenboxen", "Kugellager 608-2RS", "", "generisch", 4 * P.BOX_N, "Stk", 1.0, "EUR", A1_, ""),
 ("M8 Trockenboxen", "Scharnier / Spannverschluss / Dichtung", "3 Scharniere, 2 Verschlüsse, 3 m EPDM-Profil je Box", "generisch", 2, "Satz", 38.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Steckverschraubung PTFE 4 mm, Schott", "je Spulenplatz", "ECAS04 / PC4-M10", 2 * P.BOX_N, "Stk", 2.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Trockenmittel-Kassette", "Silicagel orange, 500 g", "generisch", 2, "Stk", 12.0, "EUR", N, ""),
 ("M8 Trockenboxen", "Konsole Box an Rahmen", "Alu-Winkel 40 × 40 × 4", "Zuschnitt", 8, "Stk", 4.0, "EUR", N, ""),
 ("M9 Kammer und Verkleidung", "Wandpaneel", f"Alu-Verbund 3 mm, 5 Stück laut Blatt Zuschnitt, {A_PAN:.1f} m²", "Zuschnitt D5X7-BL-10 … 14", "='Zuschnitt'!$H$5", "m²", 42.0, "EUR", A1_, ""),
 ("M9 Kammer und Verkleidung", "Isolierung Wände, Boden, Decke", "20 mm, λ 0,035", "Armacell Armaflex AF-19", "=ROUNDUP('Zuschnitt'!$H$5+2*%.2f,0)" % P.A_IN, "m²", 36.0, "EUR", A1_, "Wände + Boden + Decke"),
 ("M9 Kammer und Verkleidung", "Kammerboden / Kammerdecke", "Alu-Verbund 3 mm, Sechseck innen", "Zuschnitt D5X7-BL-15 / 16", 2, "Stk", 60.0, "EUR", N, "Decke mit Schlitzen für 12 Riemen"),
 ("M9 Kammer und Verkleidung", "Tür unten", f"Rahmen 20 × 20 + PC 2 × 4 mm, {pn[5][1]} × {pn[5][2]}", "Eigenbau D5X7-TR-01", 1, "Stk", 140.0, "EUR", A1_, ""),
 ("M9 Kammer und Verkleidung", "Servicetür oben", f"wie unten, {pn[6][1]} × {pn[6][2]}", "Eigenbau D5X7-TR-02", 1, "Stk", 150.0, "EUR", A1_, ""),
 ("M9 Kammer und Verkleidung", "Scharniere, Magnetschnäpper, Griffe, Dichtung", "", "Bosch Rexroth / item", 1, "Satz", 90.0, "EUR", A1_, ""),
 ("M9 Kammer und Verkleidung", "Deckel Haube", "Alu-Verbund 3 mm, Sechseck", "Zuschnitt D5X7-BL-17", 1, "Stk", 55.0, "EUR", N, "abnehmbar"),
 ("M10 Luft und Kühlung", "Filtergehäuse Abluft", f"Alu-Verbund, {P.FILT[0]:.0f} × {P.FILT[1]:.0f} × {P.FILT[3]-P.FILT[2]:.0f}", "Zuschnitt D5X7-BL-18", 1, "Stk", 35.0, "EUR", N, ""),
 ("M10 Luft und Kühlung", "Silikonschlauch CPAP, ID 15", "", "generisch", 2, "m", 8.0, "EUR", A1_, ""),
 ("M10 Luft und Kühlung", "Schutzschlauch Versorgungsstrang", "Geflecht Ø 25", "generisch", 2, "m", 5.0, "EUR", N, "Link-Kabel + CPAP-Schlauch"),
 ("M11 E-Box", "Gehäuse E-Box", f"Stahlblech 1,5 mm pulverbeschichtet, {P.EBOX[0]:.0f} × {P.EBOX[3]-P.EBOX[2]:.0f} × {P.EBOX[1]:.0f}, Tür mit Dichtung", "Kantteil D5X7-BL-19", 1, "Stk", 180.0, "EUR", N, "Sondermaß; Alternative: Schaltschrank 400 × 800 × 155"),
 ("M11 E-Box", "Montageplatte verzinkt", f"{P.EBOX[0]-30:.0f} × {P.EBOX[3]-P.EBOX[2]-40:.0f} × 2", "Zuschnitt", 1, "Stk", 40.0, "EUR", N, ""),
 ("M12 Verbindungselemente", "Hammermutter Nut 10, M8 / M6", "Stahl verzinkt", "Bosch Rexroth 3842528715", 500, "Stk", 0.55, "EUR", A1_, ""),
 ("M12 Verbindungselemente", "Nutenstein Nut 10, M3 (Schienen)", "schwenkbar", "generisch", 260, "Stk", 0.4, "EUR", TP, "6 Schienen × 41 Bohrungen; Alternative: Gewindestreifen"),
 ("M12 Verbindungselemente", "Zylinderschraube ISO 4762 M8 × 16 / × 25", "8.8 verzinkt", "generisch", 450, "Stk", 0.15, "EUR", N, ""),
 ("M12 Verbindungselemente", "Zylinderschraube ISO 4762 M3 × 10 / × 8", "A2", "generisch", 400, "Stk", 0.05, "EUR", N, "Schienen und Wagen"),
 ("M12 Verbindungselemente", "Schraubensortiment M3 … M6, Scheiben, Muttern, Stifte Ø 4", "ISO 4762 / 7380, A2", "generisch", 1, "Satz", 110.0, "EUR", A1_, ""),
 ("M12 Verbindungselemente", "Linsenkopfschraube ISO 7380 M5 × 10 + Hammermutter (Paneele)", "", "generisch", 220, "Stk", 0.25, "EUR", N, ""),
 ("M13 Druckteile und Verbrauch", "Druckteile", "Docks, Halter, Kabelführung, Sensorgehäuse, Abdeckungen", "ASA / PA-CF", 3.5, "kg", 28.0, "EUR", A1_, "Materialkosten"),
 ("M13 Druckteile und Verbrauch", "Schraubensicherung, Lagerfett, 2K-Epoxid", "", "Loctite / Klüber", 1, "Satz", 60.0, "EUR", A1_, ""),
]
if P.V8:
    def _v8(r):
        g, b, sp, h, m, e, pr, w, st, bem = r
        if b.startswith(("Zahnriemen GT2", "Zahnscheibe GT2", "Umlenk-Zahnrolle GT2")): b, sp, h, pr, st = b.replace("9 mm", "12 mm"), sp, h.replace("2MGT-9", "2MGT-12"), round(pr * 1.3, 2), N
        if b == "Deckel Haube": b, sp, h, pr, bem = "Kopfplatte", "Alu 6 mm, Sechseck, verschraubt mit Kopfring und 3 Turmköpfen", "Zuschnitt D5X8-BL-17", 190.0, "Scheibe: steift die Turmköpfe aus"
        return (g, b, sp, h, m, e, pr, w, st, bem)
    MECH = [_v8(r) for r in MECH] + [
     ("M7 Docks und Schlauch", "Abstreifer mit Silikonbürste", "vor dem Bett rechts, y −243", "Druckteil + Bürste", 1, "Stk", 12.0, "EUR", N, "v8"),
     ("M7 Docks und Schlauch", "Abfallschacht in die Teilewanne", "Edelstahl 1 mm", "Kantteil D5X8-BL-20", 1, "Stk", 18.0, "EUR", N, "v8"),
     ("M10 Luft und Kühlung", "Gehäuse Umluftfilter", "160 × 70 × 200, Aktivkohle-Schüttung 0,5 kg", "Druckteil / Blech", 1, "Stk", 25.0, "EUR", N, "v8"),
    ]
    ELEK = ELEK + [
     ("E5 Heizung und Luft", "Lüfter Umluftfilter", "5015 radial, 24 V", "Sunon / Delta", 2, "Stk", 7.0, "EUR", N, "v8"),
     ("E6 Filamentsensorik", "Düsen-Offset-Sensor", "Taster für Werkzeugversatz X / Y / Z", "z. B. INDX Offset Sensor", 1, "Stk", 40.0, "EUR", TP, "v8; Prusa nutzt dafür einen eigenen Sensor"),
    ]
if P.V9:
    def _v9(r):
        g, b, sp, h, m, e, pr, w, st, bem = r
        if b == "Teilewanne": sp, h, pr, bem = "Edelstahl 1 mm, innen 254 × 50 × 50, vorn am Bett verschraubt", "Kantteil D5X9-BL-06", 22.0, "v9: klein, kippt mit dem Bett"
        if b.startswith("Abfallschacht"): b, bem = "Abfallschacht mit Schale am Kammerboden", "v9"
        return (g, b, sp, h, m, e, pr, w, st, bem)
    MECH = [_v9(r) for r in MECH if not r[1].startswith(("Trennblech", "Deckblech Gassen"))]       # v9: keine Trennbleche
POWER = [  # (Verbraucher, Schiene, Stueck, W je Stueck, Gleichzeitigkeit, Bemerkung)
 ("Octopus Max EZ, Logik und Treiber", "24 V", 1, 12, 1.0, ""), ("Schrittmotoren Bett (Haltestrom)", "48 V", 3, 12, 1.0, ""), ("Förderband-Motor", "24 V", 1, 8, 0.2, "läuft nur beim Auswurf"),
 ("Bremsen (gelüftet)", "24 V", 9, 5, 1.0, ""), ("INDX Smart Head (Induktion, Extruder)", "24 V", 1, 96, 0.8, "Duet3D: 24 V, höchstens 4 A"), ("CPAP-Gebläse", "24 V", 1, 110, 0.7, ""),
 ("Trockenbox-Heizer", "24 V", 2, 100, 0.6, "Aufheizen 100 %, Halten ≈ 30 %"), ("Trockenbox-Lüfter", "24 V", 2, 3, 1.0, ""), ("Abluftlüfter", "24 V", 1, 6, 1.0, ""), ("Lüfter Haube + E-Box", "24 V", 4, 3, 1.0, ""),
 ("LED-Kammerlicht", "24 V", 1, 30, 1.0, ""), ("Raspberry Pi 5 + Display (über DC/DC)", "24 V", 1, 27, 1.0, ""), ("Sicherheitsrelais, Schütze, Koppelrelais", "24 V", 1, 12, 1.0, ""),
 ("Schrittmotoren Delta", "48 V", 6, 30, 0.8, "bei schneller Fahrt"), ("Bettheizung Infinity Bed", "230 V", 1, 600, 0.6, "Wert aus v1 übernommen, bei Lieferung prüfen"), ("Umluftheizer Kammer", "230 V", 2, 400, 0.8, "Aufheizen 100 %"),
]
FUSES = [("Q0", "FI/LS", "B16 / 30 mA Typ A", "gesamte Maschine", "H07V-K 2,5"), ("Q1", "LS", "C6", "Netzteil G1 (24 V 750 W)", "1,5"), ("Q2", "LS", "C4", "Netzteil G2 (48 V 350 W)", "1,5"), ("Q3", "LS", "B4", "Bettheizung 600 W über SSR V1 und K2", "SiHF 1,0"),
         ("Q4", "LS", "B6", "Umluftheizer 2 × 400 W über SSR V2 / V3 und K2", "SiHF 1,0"), ("F1", "ATO", "10 A", "Octopus Max EZ (Logik, Lüfterausgänge, Licht)", "2,5"), ("F2", "ATO", "4 A", "INDX Link Board", "1,0"), ("F3", "ATO", "7,5 A", "CPAP-Gebläse", "1,0"),
         ("F4", "ATO", "5 A", "Trockenbox links: Heizer + Lüfter, +24 V direkt, geschaltet über Octopus HE1 (Low-Side)", "1,0"), ("F5", "ATO", "5 A", "Trockenbox rechts: Heizer + Lüfter, +24 V direkt, geschaltet über Octopus HE0 (Low-Side)", "1,0"), ("F6", "ATO", "3 A", "Bremsen (über Koppelrelais)", "0,5"),
         ("F7", "ATO", "3 A", "Lüfter Haube / E-Box, Abluft", "0,5"), ("F8", "ATO", "3 A", "DC/DC 5 V, Raspberry Pi", "1,0"), ("F9", "ATO", "2 A", "Sicherheitskreis (PNOZ, Schütze, Taster)", "0,5"), ("F10", "ATO", "2 A", "Reserve / Kammerlicht", "0,5"),
         ("F11", "6,3 × 32", "10 A träge", "Motorspannung 48 V zum Octopus", "2,5")]
TERM = [("X0", "1 … 3", "Netz L / N / PE", "230 V", "2,5", "2002-1201 / -1204 / -1207"), ("X1", "1 … 6", "Netzteile G1, G2: L / N / PE", "230 V", "1,5", "2002-1201 / -1204 / -1207"),
        ("X1", "7 … 9", "Bettheizung L' / N / PE (nach SSR V1)", "230 V", "1,0", "2002-1201 / -1204 / -1207"), ("X1", "10 … 15", "Umluftheizer 1 und 2: L' / N / PE", "230 V", "1,0", "2002-1201 / -1204 / -1207"),
        ("X2", "1 … 10", "+24 V Abgänge F1 … F10", "24 V", "0,5 … 2,5", "2002-1401"), ("X2", "11 … 20", "0 V", "0 V", "0,5 … 2,5", "2002-1204 mit Brücker"),
        ("X3", "1 … 4", "+48 V (nach K1 und F11) / 0 V", "48 V", "2,5", "2002-1201 / -1204"), ("X4", "1 … 12", "Bremsen Delta A1 … C2 (+ / −)", "24 V", "0,5", "2002-1201"),
        ("X4", "13 … 18", "Bremsen Bett U, V, W (+ / −)", "24 V", "0,5", "2002-1201"), ("X5", "1 … 4", "Not-Halt Kanal 1 / 2", "24 V", "0,25", "2002-1201"), ("X5", "5 … 12", "Türschalter unten / oben, je 2 Kanäle", "24 V", "0,25", "2002-1201"),
        ("X5", "13 … 16", "Reset-Taster, Meldeleuchte, Rauchmelder", "24 V", "0,25", "2002-1201"), ("X6", "1 … 8", "PT1000 Kammer oben / unten, NTC Bett, Reserve", "Signal", "0,25", "2002-1201"),
        ("X6", "9 … 20", "Trockenboxen: NTC, AM2302, Laufsensoren (Sammelleitung)", "Signal", "0,14", "2002-1201"), ("PE", "1 … 9", "Schutzleiter Abgänge, Potentialausgleich", "PE", "2,5", "2002-1207"),
        ("–", "–", "Motoren und Lichtschranken direkt auf die Platinenstecker (JST-XH), Trennstelle Micro-Fit am Motor", "", "", "")]

def bom_sheet(wb, name, rows, prefix):
    ws = wb.create_sheet(name)
    cols = ["Pos", "Baugruppe", "Benennung", "Spezifikation", "Hersteller / Typ (Beispiel)", "Menge", "Einheit", "Richtpreis je Einheit", "Währung", "Summe €", "Status", "Bemerkung"]
    hdr(ws, 1, cols, [8, 24, 40, 44, 34, 9, 8, 12, 9, 13, 14, 50])
    for i, (g, b, s, h, m, e, p, w, st, bem) in enumerate(rows):
        r = i + 2
        cell(ws, r, 1, f"{prefix}{i+1:03d}"); cell(ws, r, 2, g); cell(ws, r, 3, b, bold=True); cell(ws, r, 4, s); cell(ws, r, 5, h)
        cell(ws, r, 6, m, color="0000FF" if not (isinstance(m, str) and m.startswith("=")) else "008000", al="right", fmt="0.##")
        cell(ws, r, 7, e); cell(ws, r, 8, p, color="0000FF", fmt='#,##0.00', al="right"); cell(ws, r, 9, w)
        cell(ws, r, 10, f'=F{r}*H{r}*IF(I{r}="USD",{RATE},1)', fmt=EUR, al="right"); cell(ws, r, 11, st); cell(ws, r, 12, bem)
    n = len(rows) + 2
    cell(ws, n, 3, "Summe", bold=True, fill=GF); cell(ws, n, 10, f"=SUM(J2:J{n-1})", bold=True, fmt=EUR, fill=GF, al="right")
    ws.freeze_panes = "D2"; ws.auto_filter.ref = f"A1:L{n-1}"
    return ws, n

def main():
    wb = Workbook(); ov = wb.active; ov.title = "Übersicht"
    # ---------------- Zuschnitt
    zs = wb.create_sheet("Zuschnitt")
    cell(zs, 1, 7, "Summen", bold=True, fill=GF); cell(zs, 1, 8, "Wert", bold=True, fill=GF); cell(zs, 1, 9, "Einheit", bold=True, fill=GF)
    hdr(zs, 7, ["Teil", "Profil", "Länge mm", "Stück", "Summe mm", "Lage"], [34, 12, 11, 8, 12, 58])
    for i, (nm, prof, ln, q, b) in enumerate(cl):
        r = 8 + i; cell(zs, r, 1, nm, bold=True); cell(zs, r, 2, prof); cell(zs, r, 3, ln, color="0000FF", fmt="0", al="right"); cell(zs, r, 4, q, color="0000FF", al="right"); cell(zs, r, 5, f"=C{r}*D{r}", fmt="#,##0", al="right"); cell(zs, r, 6, b)
    r1 = 8 + len(cl) - 1
    cell(zs, 3, 7, "Profil 40 × 40 gesamt (+ 3 % Verschnitt)"); cell(zs, 3, 8, f'=ROUNDUP(SUMIFS(E8:E{r1},B8:B{r1},"40 × 40")/1000*1.03,1)', fmt="0.0", al="right"); cell(zs, 3, 9, "m")
    cell(zs, 4, 7, "Profil 40 × 80 gesamt (+ 3 % Verschnitt)"); cell(zs, 4, 8, f'=ROUNDUP(SUMIFS(E8:E{r1},B8:B{r1},"40 × 80")/1000*1.03,1)', fmt="0.0", al="right"); cell(zs, 4, 9, "m")
    r2 = r1 + 3; hdr(zs, r2, ["Paneel / Tür", "Material", "Breite mm", "Höhe mm", "Fläche m²", "Bemerkung"], [34, 12, 11, 8, 12, 58]); zs.row_dimensions[7].height = 30
    for i, (nm, w, h, q) in enumerate(pn):
        r = r2 + 1 + i; cell(zs, r, 1, nm, bold=True); cell(zs, r, 2, "Alu-Verbund 3" if i < 5 else "PC 2 × 4"); cell(zs, r, 3, w, color="0000FF", al="right"); cell(zs, r, 4, h, color="0000FF", al="right"); cell(zs, r, 5, f"=C{r}*D{r}/1000000", fmt="0.00", al="right"); cell(zs, r, 6, "Höhe von Kammerboden bis Oberkante" if i < 5 else "lichtes Türmaß")
    cell(zs, 5, 7, "Wandpaneele gesamt"); cell(zs, 5, 8, f"=ROUNDUP(SUM(E{r2+1}:E{r2+5}),1)", fmt="0.0", al="right"); cell(zs, 5, 9, "m²")
    zs.column_dimensions["G"].width = 40; zs.column_dimensions["H"].width = 10; zs.column_dimensions["I"].width = 8
    cell(zs, r2 + 9, 1, "Maße stammen aus dem CAD-Modell (v7/bom7.py). Blaue Zahlen sind Eingaben, schwarze sind Formeln.", wrap=False).border = Border()
    # ---------------- Kabel
    kb = wb.create_sheet("Kabel")
    hdr(kb, 1, ["Nr", "von", "nach", "Typ", "Leitung", "Länge m", "Stück", "Summe m", "Bemerkung"], [7, 26, 44, 6, 48, 9, 7, 10, 44])
    for i, (a, b, t, ln, q, bem) in enumerate(CAB):
        r = i + 2; cell(kb, r, 1, f"W{i+1:02d}"); cell(kb, r, 2, a); cell(kb, r, 3, b, bold=True); cell(kb, r, 4, t); cell(kb, r, 5, f'=INDEX($L$3:$L${2+len(KTYP)},MATCH(D{r},$K$3:$K${2+len(KTYP)},0))')
        cell(kb, r, 6, ln, color="0000FF", fmt="0.0", al="right"); cell(kb, r, 7, q, color="0000FF", al="right"); cell(kb, r, 8, f"=F{r}*G{r}", fmt="0.0", al="right"); cell(kb, r, 9, bem)
    rk = len(CAB) + 1
    for j, (c, w) in enumerate(zip(["Typ", "Leitung", "Bedarf m", "Bestellmenge m (+ 15 %)", "Richtpreis €/m"], [6, 56, 10, 14, 12])):
        x = kb.cell(row=2, column=11 + j, value=c); x.font = Font(name=F, bold=True, color="FFFFFF", size=10); x.fill = HF; x.border = BRD; x.alignment = Alignment(wrap_text=True, vertical="center"); kb.column_dimensions[CL(11 + j)].width = w
    kb.column_dimensions["J"].width = 3; KROW = {}
    for i, (t, (nm, pr)) in enumerate(KTYP.items()):
        r = 3 + i; KROW[t] = r; cell(kb, r, 11, t, bold=True); cell(kb, r, 12, nm); cell(kb, r, 13, f'=SUMIFS($H$2:$H${rk},$D$2:$D${rk},K{r})', fmt="0.0", al="right"); cell(kb, r, 14, f"=ROUNDUP(M{r}*1.15,0)", fmt="0", al="right"); cell(kb, r, 15, pr, color="0000FF", fmt="0.00", al="right")
    kb.freeze_panes = "D2"
    elek = list(ELEK)
    for t, (nm, pr) in KTYP.items():
        elek.append(("E9 Leitungen", nm, "Länge aus Blatt Kabel + 15 %", "Lapp / Helukabel", f"='Kabel'!$N${KROW[t]}", "m", pr, "EUR", N, f"Typ {t}"))
    we, ne = bom_sheet(wb, "Elektrik", elek, "E"); wm, nm_ = bom_sheet(wb, "Mechanik", MECH, "M")
    wb.move_sheet("Elektrik", offset=-2); wb.move_sheet("Mechanik", offset=-2)
    # ---------------- Klemmen
    kl = wb.create_sheet("Klemmen"); hdr(kl, 1, ["Leiste", "Klemme", "Funktion", "Potential", "Querschnitt mm²", "Typ WAGO TOPJOB S"], [9, 10, 62, 11, 13, 30])
    for i, row in enumerate(TERM):
        for j, v in enumerate(row): cell(kl, i + 2, j + 1, v, bold=(j == 0))
    # ---------------- Sicherungen
    si = wb.create_sheet("Sicherungen"); hdr(si, 1, ["Kennz.", "Art", "Wert", "schützt", "Leitung mm²"], [9, 10, 20, 56, 14])
    for i, row in enumerate(FUSES):
        for j, v in enumerate(row): cell(si, i + 2, j + 1, v, bold=(j == 0))
    # ---------------- Leistung
    le = wb.create_sheet("Leistung"); hdr(le, 1, ["Verbraucher", "Schiene", "Stück", "Leistung je Stück W", "Gleichzeitigkeit", "Spitze W", "Mittel W", "Bemerkung"], [44, 9, 7, 12, 13, 11, 11, 46])
    for i, (nm, sch, q, w, g, bem) in enumerate(POWER):
        r = i + 2; cell(le, r, 1, nm, bold=True); cell(le, r, 2, sch); cell(le, r, 3, q, color="0000FF", al="right"); cell(le, r, 4, w, color="0000FF", al="right"); cell(le, r, 5, g, color="0000FF", fmt="0%", al="right")
        cell(le, r, 6, f"=C{r}*D{r}", fmt="#,##0", al="right"); cell(le, r, 7, f"=F{r}*E{r}", fmt="#,##0", al="right"); cell(le, r, 8, bem)
    rp = len(POWER) + 1; r = rp + 2
    hdr(le, r, ["Bilanz", "", "", "Nennwert", "", "Spitze W", "Mittel W", "Auslastung bei Spitze"], [44, 9, 7, 12, 13, 11, 11, 46])
    def bal(rr, nm, sch, rated, note):
        cell(le, rr, 1, nm, bold=True); cell(le, rr, 2, sch); cell(le, rr, 3, ""); cell(le, rr, 4, rated, color="0000FF", fmt="#,##0", al="right"); cell(le, rr, 5, "W")
        cell(le, rr, 6, f'=SUMIFS($F$2:$F${rp},$B$2:$B${rp},B{rr})', fmt="#,##0", al="right"); cell(le, rr, 7, f'=SUMIFS($G$2:$G${rp},$B$2:$B${rp},B{rr})', fmt="#,##0", al="right"); cell(le, rr, 8, f"=F{rr}/D{rr}", fmt="0%", al="left")
    bal(r + 1, "Netzteil G1 (UHP-750-24)", "24 V", 750, ""); bal(r + 2, "Netzteil G2 (UHP-350-48)", "48 V", 350, ""); bal(r + 3, "Heizkreise 230 V", "230 V", 1400, "")
    cell(le, r + 5, 1, "Wirkungsgrad Netzteile", bold=True); cell(le, r + 5, 4, 0.93, color="0000FF", fmt="0%", al="right"); cell(le, r + 5, 8, "Annahme (Datenblatt UHP: 93 … 95 %)")
    cell(le, r + 6, 1, "Netzspannung", bold=True); cell(le, r + 6, 4, 230, color="0000FF", al="right"); cell(le, r + 6, 5, "V")
    cell(le, r + 7, 1, "Anschlussleistung Spitze", bold=True); cell(le, r + 7, 6, f"=(F{r+1}+F{r+2})/D{r+5}+F{r+3}", fmt="#,##0", al="right"); cell(le, r + 7, 8, "alle Verbraucher gleichzeitig")
    cell(le, r + 8, 1, "Netzstrom Spitze", bold=True); cell(le, r + 8, 6, f"=F{r+7}/D{r+6}", fmt='0.0 "A"', al="right"); cell(le, r + 8, 8, "muss unter 16 A bleiben")
    cell(le, r + 9, 1, "Anschlussleistung im Mittel", bold=True); cell(le, r + 9, 7, f"=(G{r+1}+G{r+2})/D{r+5}+G{r+3}", fmt="#,##0", al="right")
    # ---------------- Uebersicht
    for c, w in zip("ABCDE", (34, 16, 16, 16, 60)): ov.column_dimensions[c].width = w
    ov["A1"] = f"D5X-TC {V} – Stückliste"; ov["A1"].font = Font(name=F, size=16, bold=True)
    ov["A2"] = f"Stand 2026-11-30 · Hexapod-Delta-Toolchanger, Sechseck-Rahmen, 8 INDX-Tools, 2 Trockenboxen · Mengen aus dem CAD-Modell {V}"; ov["A2"].font = Font(name=F, size=10)
    ov["A4"] = "Annahmen"; ov["A4"].font = Font(name=F, size=11, bold=True)
    cell(ov, 5, 1, "Preise", bold=True); cell(ov, 5, 2, "Richtpreise"); cell(ov, 5, 5, "Status „aus BOM v1“: Typ und Preis aus der früheren Stückliste übernommen. „Web 11/2026“: Preis von bondtech.se. Alle übrigen Preise sind geschätzt und nicht angefragt.")
    cell(ov, 6, 1, "Umrechnung USD → EUR", bold=True); cell(ov, 6, 3, 0.92, color="0000FF", fmt="0.00", fill=YF, al="right"); cell(ov, 6, 5, "Annahme, hier ändern – alle USD-Positionen rechnen damit")
    cell(ov, 7, 1, "Status „Typ prüfen“", bold=True); cell(ov, 7, 5, "Typbezeichnung ist ein Vorschlag aus dem Gedächtnis; vor der Bestellung gegen das Datenblatt prüfen.")
    cell(ov, 8, 1, "Farben", bold=True); cell(ov, 8, 5, "Blau = Eingabe, Schwarz = Formel, Grün = Wert aus einem anderen Blatt. Gelb = Annahme zum Ändern.")
    hdr(ov, 10, ["Baugruppe", "Positionen", "Summe €", "Anteil", "Inhalt"], [34, 16, 16, 16, 60]); r = 11; first = r
    groups = [("Elektrik", sorted({x[0] for x in elek}), ne), ("Mechanik", sorted({x[0] for x in MECH}, key=lambda s: int(s.split()[0][1:])), nm_)]
    desc = {"E1": "Einspeisung, FI/LS, Not-Halt, Sicherheitsrelais, Schütze", "E2": "24 V, 48 V, 5 V, DC-Absicherung", "E3": "Octopus Max EZ, Treiber, Raspberry Pi, Display", "E4": "9 Motoren mit Bremse, 9 Lichtschranken",
            "E5": "SSR, Heizer, Fühler, Lüfter, CPAP, Licht", "E6": "Laufsensoren", "E7": "Reihenklemmen, Hutschiene, Kanal", "E8": "Stecker, Verschraubungen, Kleinmaterial", "E9": "Leitungen laut Blatt Kabel",
            "M1": "Profile, Knotenbleche, Bodenplatte, Rollen", "M2": "Schienen, Wagen, Turmanker", "M3": "Riemen, Scheiben, Böcke, Delta-Wagen", "M4": "CFK-Arme, Kugeln, Magnetpfannen", "M5": "INDX-Kit, 8 Tools, Dreieck, Träger",
            "M6": "Infinity Bed, Bettstern, Spindeln", "M7": ("Dockleiste, Halter, PTFE" if P.V9 else "Dockleiste, Gassen, Halter, PTFE"), "M8": "2 Boxen mit je 5 Plätzen", "M9": "Paneele, Isolierung, Türen", "M10": "Filtergehäuse, Schläuche", "M11": "Gehäuse, Montageplatte",
            "M12": "Hammermuttern, Schrauben", "M13": "Druckteile, Klebstoff"}
    for sh, gs, nrow in groups:
        for g in gs:
            cell(ov, r, 1, g, bold=True); cell(ov, r, 2, f"=COUNTIF('{sh}'!$B$2:$B${nrow-1},A{r})", color="008000", al="right"); cell(ov, r, 3, f"=SUMIFS('{sh}'!$J$2:$J${nrow-1},'{sh}'!$B$2:$B${nrow-1},A{r})", color="008000", fmt=EUR, al="right")
            cell(ov, r, 4, f"=C{r}/$C${{TOT}}", fmt="0.0%", al="right"); cell(ov, r, 5, desc.get(g.split()[0], "")); r += 1
    last = r - 1
    for rr in range(first, r): ov.cell(row=rr, column=4).value = ov.cell(row=rr, column=4).value.replace("{TOT}", str(r + 2))
    cell(ov, r, 1, "Summe Elektrik", bold=True, fill=GF); cell(ov, r, 3, f"='Elektrik'!$J${ne}", bold=True, color="008000", fmt=EUR, fill=GF, al="right"); cell(ov, r, 2, f"=COUNTA('Elektrik'!$A$2:$A${ne-1})", color="008000", fill=GF, al="right")
    cell(ov, r + 1, 1, "Summe Mechanik", bold=True, fill=GF); cell(ov, r + 1, 3, f"='Mechanik'!$J${nm_}", bold=True, color="008000", fmt=EUR, fill=GF, al="right"); cell(ov, r + 1, 2, f"=COUNTA('Mechanik'!$A$2:$A${nm_-1})", color="008000", fill=GF, al="right")
    cell(ov, r + 2, 1, "Gesamt (Richtwert)", bold=True, fill=GF); cell(ov, r + 2, 3, f"=C{r}+C{r+1}", bold=True, fmt=EUR, fill=GF, al="right"); cell(ov, r + 2, 2, f"=B{r}+B{r+1}", fill=GF, al="right")
    cell(ov, r + 4, 1, "Blätter", bold=True)
    for i, t in enumerate(["Elektrik: Netz, Netzteile, Steuerung, Antriebe, Heizung / Luft, Sensorik, Klemmen, Stecker, Leitungen", "Mechanik: Rahmen bis Verbrauchsmaterial",
                           "Zuschnitt: Profile und Paneele aus dem CAD-Modell", "Kabel: Leitungsliste mit Längen, Bedarf je Typ", "Klemmen: Belegung der Leisten X0 … X6", "Sicherungen: Q0 … Q4, F1 … F11", "Leistung: Bilanz 24 V / 48 V / 230 V"]):
        cell(ov, r + 5 + i, 1, t.split(":")[0], bold=True); cell(ov, r + 5 + i, 5, t.split(": ")[1])
    ov.freeze_panes = "A11"
    for ws in wb.worksheets:
        ws.sheet_view.zoomScale = 100; ws.page_setup.orientation = "landscape"; ws.page_setup.fitToWidth = 1
    fn = os.path.join(OUT, f"D5X-TC_{V}_Stueckliste.xlsx"); wb.save(fn); print(fn, "Elektrik", len(elek), "Mechanik", len(MECH), "Kabel", len(CAB))
if __name__ == "__main__": main()
