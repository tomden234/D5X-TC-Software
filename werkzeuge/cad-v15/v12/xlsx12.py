"""D5X-TC v12 - detaillierte Bauteilliste als Excel-Datei (aus dem CAD-Modell + Elektrik, Bettbelaege, Fuehler, Leitungen).   Aufruf ueber  python3 -m v12.total12 --xlsx"""
import os
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from . import frame12 as F
AR = Font(name="Arial", size=10); ARB = Font(name="Arial", size=10, bold=True); HF = PatternFill("solid", fgColor="D9E1F2"); IN = Font(name="Arial", size=10, color="0000FF")
GERAETE = [("A1", "Hauptplatine Antriebe", "BIGTREETECH Kraken V1.x (8 x TMC2160, 24 - 60 V)", 1, "6 Delta-Antriebe an 48 V"), ("A2", "Hauptplatine Bett / Kammer", "BIGTREETECH Octopus Pro V1.1", 1, "3 Bettantriebe, Bett- und Kammerheizung ueber K1 - K4, Fuehler, Luefter"),
           ("A3", "Hauptplatine Filamentbox", "BIGTREETECH Octopus V1.1", 1, "8 Einzuege, 4 Abteilheizungen 24 V, 4 Luefter, Fuehler"), ("A4", "Rechner", "Raspberry Pi 5 (8 GB) mit Active Cooler", 1, "Klipper-Host, 2 x CSI (Kameras K1 / K2), HDMI (Display)"),
           ("A5", "INDX-Elektronik", "Bondtech INDX Link Board (aus dem INDX-Kit)", 1, "USB zum Rechner, Link-Kabel XT30 2+2 zum Kopf; Platinenmass ANGENOMMEN"), ("A6", "Zusatz-Controller (optional)", "Raspberry Pi Pico als Klipper-MCU", 1, "3 Motorfuehler B12 - B14; im Schrankmodell noch nicht enthalten"),
           ("G1", "Netzteil 48 V", "MEAN WELL LRS-350-48 (48 V / 7,3 A)", 1, "Delta-Antriebe"), ("G2", "Netzteil 24 V", "MEAN WELL LRS-350-24 (24 V / 14,6 A)", 1, "Boards, Bettantriebe + Bremsen, Einzuege, INDX"),
           ("G3", "Netzteil 24 V Heizung", "MEAN WELL LRS-600-24 (24 V / 25 A)", 1, "4 Abteilheizungen je 100 W"), ("G4", "Netzteil 24 V Luefter", "MEAN WELL LRS-200-24 (24 V / 8,8 A)", 1, "Luefter, CPAP-Geblaese, Beleuchtung"),
           ("G5", "Netzteil 5 V", "MEAN WELL LRS-75-5 (5 V / 14 A)", 1, "Raspberry Pi 5, USB-Geraete"), ("G6", "Netzteil 12 V", "MEAN WELL LRS-50-12 (12 V / 4,2 A)", 1, "Display 13,3 Zoll"),
           ("Q0", "Hauptschalter", "Lasttrennschalter 2-polig 32 A, abschliessbar, Reiheneinbau 2 TE", 1, "trennt die ganze Maschine"), ("F0", "FI/LS-Schalter", "2-polig C16 / 30 mA Typ A", 1, "Gesamtschutz"),
           ("F1", "Leitungsschutzschalter", "B6, 1-polig", 1, "Bettheizung (Zone 1 + 2)"), ("F2", "Leitungsschutzschalter", "B6, 1-polig", 1, "Kammerheizer"), ("F3", "Leitungsschutzschalter", "C6, 1-polig", 1, "Netzteile G1 / G2"), ("F4", "Leitungsschutzschalter", "C6, 1-polig", 1, "Netzteile G3 - G6"),
           ("Q1", "Heizungsschuetz", "Finder 22.32.0.024.4340 (25 A, Spule 24 V DC)", 1, "trennt alle 230-V-Heizkreise (Not-Halt, Waechter, Steuerung)"), ("T1", "Einschaltstrombegrenzer", "MEAN WELL ICL-16R (16 A, begrenzt auf 23 A Spitze)", 1, "sanfter Anlauf der Netzteile"),
           ("K1 - K4", "Halbleiterrelais 230 V", "Finder 77.11.9.024.8250 (15 A, Nullpunkt schaltend); Masse am Datenblatt pruefen", 4, "Bett Zone 1 / Zone 2, Kammerheizer links / rechts"),
           ("X1 - X4", "Reihenklemmen", "WAGO TOPJOB S 2002-1201 / -1204 / -1207, Sicherungsklemmen 2002-1681", 48, "Netz, Heizkreise, DC-Abgaenge (einzeln abgesichert), Signale"),
           ("S0", "Not-Halt", "EAO Serie 84, Pilzkopf D 40, 2 Oeffner (Einbautiefe pruefen)", 1, "Fuellfeld vorn rechts"), ("K1 / K2 (Kamera)", "Kameras", "Raspberry Pi Camera Module 3 Wide / Camera Module 3", 2, "Uebersicht (Rueckwand) / Detail Druckbett (rechte Wand)"),
           ("P1", "Display", "Waveshare 13.3inch HDMI LCD (H), Touch; Aussenmass ANGENOMMEN", 1, "oben mittig in der Front")]
LASTEN = [("Bett Zone 1 (innen, D 216)", 230, 400), ("Bett Zone 2 (Ring bis D 400)", 230, 800), ("Kammerheizer links", 230, 400), ("Kammerheizer rechts", 230, 400), ("4 Abteilheizungen (ueber G3)", 230, 400),
          ("Antriebe 48 V (ueber G1), Annahme Dauerlast", 230, 200), ("Boards, Bettantrieb, Einzuege, INDX (ueber G2)", 230, 200), ("Luefter, Geblaese, Licht, Rechner, Display", 230, 100)]
BELAG = [("Federstahlblech beidseitig PEI: glatt / texturiert (pulverbeschichtet)", "Standardblech 508 x 508 (Groesse RatRig V-Core 500) kaufen, D 440 ausschneiden lassen", 2, "PLA, PETG (texturiert), ABS / ASA; Grundausstattung + Reserve"),
         ("Federstahlblech PEO oder PET (glatt, glaenzend) / Rueckseite PEI texturiert", "wie oben aus 508 x 508, sofern in der Groesse lieferbar; sonst Folie auf blankes Federstahlblech D 440 kleben", 1, "PLA / PETG mit glatter Unterseite; nicht fuer 120 Grad C Betttemperatur"),
         ("Federstahlblech mit Garolite / FR4 (G10) 0,5 mm aufgeklebt", "blankes Federstahlblech 0,5 x D 440 (Laser / Wasserstrahl) + FR4-Zuschnitt D 440, Hochtemperatur-Klebefolie", 1, "PA, PA-CF, PPS-CF bei 100 - 120 Grad C"),
         ("Federstahlblech blank 0,5 mm, D 440 (Traeger fuer eigene Belaege, z. B. PEI-Folie 0,2 mm)", "Zuschnitt beim Blechbearbeiter: Federbandstahl 1.1274 (C100S) oder 1.4310 hartgewalzt - muss magnetisch haften", 2, "Sonderbelaege, Ersatz")]
def _head(ws, hd, widths):
    ws.append(hd)
    for c in ws[1]: c.font = ARB; c.fill = HF; c.alignment = Alignment(vertical="top", wrap_text=True)
    for i, w in enumerate(widths): ws.column_dimensions[chr(65 + i)].width = w
    ws.freeze_panes = "A2"
def _fmt(ws, wrap=()):
    for row in ws.iter_rows(min_row=2):
        for c in row:
            if c.font is None or not c.font.bold: c.font = AR if c.font.color is None or c.font.color.rgb != "000000FF" else c.font
            c.alignment = Alignment(vertical="top", wrap_text=c.column in wrap)
def write(rows):
    from .sheets_bg5 import FUEHLER, LEITUNG
    wb = Workbook(); ws = wb.active; ws.title = "Stueckliste CAD"
    _head(ws, ("Baugruppe", "Pos.", "Stueck", "Benennung", "Typ / Norm / Bestell-Nr.", "Mass / Hinweis", "Werkstoff", "CAD-Quelle"), (30, 6, 8, 70, 46, 44, 40, 30))
    for r in rows: ws.append(r)
    n = len(rows) + 1; ws.append(("Summe Einzelteile", None, f"=SUM(C2:C{n})")); _fmt(ws, (4, 5, 6, 7))
    for c in ws[n + 1]: c.font = ARB
    ws.auto_filter.ref = f"A1:H{n}"
    w = wb.create_sheet("Baugruppen"); _head(w, ("Baugruppe", "Positionen", "Einzelteile"), (40, 14, 14)); bgs = []
    for r in rows:
        if r[0] not in bgs: bgs.append(r[0])
    for i, b in enumerate(bgs): w.append((b, f"=COUNTIF('Stueckliste CAD'!$A$2:$A${n},A{i + 2})", f"=SUMIF('Stueckliste CAD'!$A$2:$A${n},A{i + 2},'Stueckliste CAD'!$C$2:$C${n})"))
    m = len(bgs) + 1; w.append(("Summe", f"=SUM(B2:B{m})", f"=SUM(C2:C{m})")); _fmt(w)
    for c in w[m + 1]: c.font = ARB
    w = wb.create_sheet("Elektrik Geraete"); _head(w, ("Kennz.", "Geraet", "Typ (Vorschlag) / Daten", "Stueck", "Aufgabe / Hinweis"), (16, 30, 70, 8, 70))
    for g in GERAETE: w.append(g)
    _fmt(w, (3, 5))
    w = wb.create_sheet("Lasten"); _head(w, ("Verbraucher (netzseitig)", "Spannung V", "Leistung W", "Strom A"), (52, 12, 12, 12))
    for i, (t, u, p) in enumerate(LASTEN): w.append((t, u, p, f"=C{i + 2}/B{i + 2}"))
    k = len(LASTEN) + 1; w.append(("Summe, wenn alles gleichzeitig laeuft", None, f"=SUM(C2:C{k})", f"=SUM(D2:D{k})")); w.append(("Grenze Lastmanagement Heizung (Klipper), W", None, 2400, f"=C{k + 2}/230"))
    w.append(("Absicherung F0 (C16), A", None, None, 16)); w.append(("Reserve bei voller Last, A", None, None, f"=D{k + 3}-D{k + 1}"))
    w.append(("Blau = Eingabewerte (Annahmen aus dem Elektrokonzept v12, Angaben des Nutzers gibt es dazu nicht); schwarz = Formeln.",)); _fmt(w)
    for row in w.iter_rows(min_row=2, max_row=k):
        for c in row[1:3]: c.font = IN; c.number_format = "0"
        row[3].number_format = "0.0"
    for rr in (k + 1, k + 2, k + 3, k + 4):
        for c in w[rr]: c.font = ARB; c.number_format = "0.0" if c.column == 4 else "0"
    w.cell(k + 2, 3).font = Font(name="Arial", size=10, bold=True, color="0000FF"); w.cell(k + 3, 4).font = Font(name="Arial", size=10, bold=True, color="0000FF")
    w = wb.create_sheet("Bettbelaege"); _head(w, ("Belag", "Beschaffung", "Stueck", "Einsatz"), (60, 80, 8, 60))
    for b in BELAG: w.append(b)
    for t in ("", "Mass: D 440 x ca. 0,8 (Federstahl 0,4 - 0,5 + Belag); liegt auf der Bettplatte D 440, gehalten von 60 SmCo-Magneten in der Platte - keine Magnetfolie noetig.",
              "Recherche 30.11.2026: fertige runde Bleche gibt es nur klein (D 220 / 240 / 265, Delta-Drucker); grosse Bleche nur quadratisch (z. B. 410 x 410 und 508 x 508, beidseitig PEI glatt / texturiert).",
              "Quellen: https://www.phaserfpv.com.au/collections/brands/products/ratrig-410x410mm508x508mm-pei-double-sided-smoothtextured-spring-steel-sheet-with-magnetic-sticker",
              "         https://ubbcentral.com/store/item/PEO-PET-PEI-Magnetic-Build-Plate-Double-Side-Spring-Steel-Sheet-Hotbed-Sheet-New_364917559376.html",
              "Weg 1: Blech 508 x 508 kaufen und D 440 per Wasserstrahl schneiden lassen (Laser verbrennt den Belag am Rand). Weg 2: beim Hersteller (z. B. Energetic) ein Sondermass D 440 anfragen - Lieferbarkeit nicht bestaetigt.",
              "PEI glatt und texturiert vertragen 120 Grad C Betttemperatur; PEO / PET nur bis etwa 80 - 100 Grad C (Herstellerangabe des gewaehlten Blechs pruefen)."): w.append((t,))
    _fmt(w, (1, 2, 4))
    w = wb.create_sheet("Fuehler"); _head(w, ("Kennz.", "Ort", "Typ", "Anschluss (Vorschlag)", "Funktion"), (14, 44, 34, 24, 44))
    for r in FUEHLER: w.append(r)
    _fmt(w)
    w = wb.create_sheet("Leitungen"); _head(w, ("Nr.", "Verbraucher", "Leitung (Vorschlag)", "Weg"), (8, 50, 44, 50))
    for r in LEITUNG: w.append(r)
    _fmt(w)
    w = wb.create_sheet("Hinweise")
    for t in ("Detaillierte Bauteilliste D5X-TC v12 (Stand 30.11.2026), erzeugt aus dem CAD-Modell; Baugruppen wie in den Zeichnungssaetzen. Kammer: Variante A (Seiten unten klar).",
              "Blatt 'Stueckliste CAD': jede Zeile ist eine Position der Baugruppe mit Stueckzahl; filterbar. Summen sind Formeln.",
              "Typangaben bei Kaufteilen sind Vorschlaege; mit 'pruefen' oder 'ANGENOMMEN' markierte Masse am Datenblatt bzw. am Teil nachmessen.",
              "CAD-Quelle 'Huellkoerper': Bauteil nur als Platzbedarf modelliert, Typ bei der Bestellung festlegen.",
              "Bezugsquellen-Links und Preise sind noch nicht enthalten (folgt nach der Freigabe als Einkaufsliste).",
              "Nicht in der CAD-Stueckliste: Leitungen (Blatt 'Leitungen'), Kabelbinder, Aderendhuelsen, Kantenschutz, Dichtstoffe, Klebebaender, Bettbelaege (Blatt 'Bettbelaege')."): w.append((t,))
    for row in w.iter_rows():
        for c in row: c.font = AR
    w.column_dimensions["A"].width = 150
    fn = os.path.join(F.OUT, "D5X-TC_v12_Bauteilliste.xlsx"); wb.save(fn); print(fn, len(rows), "Zeilen"); return fn
