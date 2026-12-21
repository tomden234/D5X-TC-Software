# Entscheidungen von Tom (verbindlich für alle KIs)

Stand: 2026-12-02. Quelle: Toms Antworten im Projektchat (Text und Karten); Text gilt vor Karten. Wo Tom "entscheide du" sagte, steht die Empfehlung und ist als `[Empfehlung]` markiert. Nummern verweisen auf `FRAGENKATALOG.md`. Was hier nicht steht, ist offen und wird als Frage an Tom gemeldet, nie selbst entschieden.

## 1. Rahmen
- Abgabe in ca. 1,5 bis 2 Jahren. Basisversion des Slicers (Fork, Profil, Anbindung, Farbe, Startseite) in ca. 6 Monaten (A1).
- Dynamisches Kippen ist Pflicht, mit echtem Testdruck (A2).
- **Zeitplan-Klarstellung (Tom):** Die 6 Monate gelten für die fertige Software, getestet gegen den Digital Twin, denn der Drucker ist noch Konzept. Hardware-Tests und echte Testdrucke folgen, sobald der Drucker steht (kann deutlich später sein). Folge: Der Digital Twin (DT1) ist kritischer Pfad und muss früh stehen; alle Pakete brauchen Tests gegen den Twin statt gegen Hardware; der echte Testdruck für dynamisches Kippen bleibt Pflicht, aber nach Fertigstellung des Druckers.
- Alles wird veröffentlicht: Open Source (A3, A4). Lizenz überall AGPL-3.0 `[Empfehlung]` (A5).
- Zugriff vorerst nur Hendrik Schuster und Tom Denner, Repository privat, später öffentlich (A7). Doku und Installation trotzdem so schreiben, dass Fremde später damit arbeiten können.
- Orca-Updates: Tom entscheidet pro Update, ob es eingespielt wird (A6). Der Fork muss deshalb update-fähig bleiben (Änderungen isoliert, `UPSTREAM.md` pflegen).
- Basis ist die aktuell stabilste Orca-Version beim Start (D5).
- Name vorläufig `D5XSlicer`, endgültiger Name später (D2).

## 2. Arbeitsweise
- Entwickelt wird überwiegend in der Cloud der KIs, getestet auf Toms Laptop und am Drucker; Tests so weit wie möglich automatisiert (D7, D10).
- Ergebnisse als Git-Branch plus Dateien im Ordner `02_ergebnisse/` `[Empfehlung]` (D9).
- Quellcode: Entschieden (Karte): Git-Arbeitskopien liegen **außerhalb** von Nextcloud (z. B. `C:\dev`), GitHub privat (Konto tomden234) ist die maßgebliche Quelle. In Nextcloud liegen Doku, Prompts, Ergebnisse und wöchentliche `git bundle`-Sicherungen in `Software/Backups/`, damit alles redundant ist (D4). Grund: Der Nextcloud-Sync kann den `.git`-Ordner beschädigen.
- Claude (Projektthread) plant, schreibt Prompts und prüft Ergebnisse; große Umsetzung machen andere KIs. Claude programmiert nur Kleinigkeiten oder auf ausdrückliche Ansage.
- Die KIs stellen Tom keine Rückfragen. Fehlt etwas, schreibt die KI es unter "Offene Fragen" in `ERGEBNIS.md` und arbeitet mit der dort genannten Annahme weiter.

## 3. Hardware
- **Korrektur durch CAD v12 (DT1):** Der Drucker ist ein Hexapod-Delta (6 Wagen, 2 je Turm) mit 3-PRS-Bett (3 Kugelgewindespindeln, Kreuzgelenke); kein kardanisches Bett. Das Bett kippt bis 30° in jede Richtung und verschiebt seine Mitte bis 28 mm; der Kopf kippt bis ca. 36° (Mitte), am Rand ca. 7° (siehe `KONTEXT.md`). Bis zur Entscheidung von Tom gelten diese Werte aus dem CAD statt der Annahmen ±30°/±15°.
- Delta mit 3 Türmen, Bett kippt um 2 Achsen (B1). Lage der Kippachsen steht im CAD (B2). Winkelgrenzen, Aufbau (kardanisch oder Parallelkinematik) und eine mögliche Drehung um die Bettmitte liest der Digital Twin aus dem CAD; Annahme bis dahin ±30° je Achse.
- Der Delta-Effektor selbst kippt, kein eigener Kopfantrieb (B4). Erreichbare Kopfneigung (Annahme ±15°) berechnet der Digital Twin aus CAD, Armlängen und Gelenkgrenzen (B3).
- Antrieb der Kippachsen: Schrittmotor, vermutlich direkt, Getriebe als Alternative. Die KI bewertet das aus Stückliste und CAD und liefert Änderungsideen als Liste (B5).
- Genauigkeit der Kippachse und maximales Gewicht berechnet die KI aus Stückliste und CAD (B8, B9).
- Kabelführung: Schleppkette (B10).
- Nivellierung: Messung nur bei 0°; bei gekipptem Bett rechnet die Firmware aus der bekannten Kinematik um (B11).
- Werkzeugmagazin: normales INDX-Prinzip, feste Position, Maße aus CAD (B12).
- Rechner am Drucker: offen, wahrscheinlich Mini-PC; die KI gibt eine Empfehlung (C1). Controller: Bondtech-Board sicher, wahrscheinlich Zusatzboard, alles über Pi/Mini-PC (C4).
- Klipper-Variante: die KI vergleicht und empfiehlt (C2). Vorläufige Annahme: Mainline mit eigenem Modul, Kalico als Fallback.
- Kippachsen in Klipper: Zusatzachsen mit Koordinatentransformation in Python (C3).
- Web-Oberfläche am Drucker: ja, Mainsail `[Empfehlung]` (C5).
- Kameras/Obico: lokal, ohne Abo, lokale KI-Fehlererkennung; der Rechner muss das leisten (C6). Die KI prüft, welche Hardware dafür nötig ist.
- Sicherheit: Not-Aus vorhanden; Kippmotoren halten im Notfall (C7, C8).
- Anteach-/Kalibrierverfahren gewünscht: Punkte (INDX-Positionen, Abfallposition für Pellets, Silikon-Wiper u. a.) per Wizard anfahren und speichern. Ob ein Prime-Tower nötig ist, klärt die KI aus Bondtech-Doku und Tests (B13); Toms Vermutung: nein.

## 4. Slicer: Funktionen
- Eigener Reiter für 5 Achsen (E3).
- Kippwinkel: Vorschlag vom Slicer, änderbar (E5). Qualität gegen Zeit: Regler (E6).
- Überhangsgrenze fürs Kippen: Standard 45°, einstellbar, Kippen abschaltbar (E7). Normale Stützen bleiben als Option (E8).
- Automatisches Orientieren: eigener Reiter, normal und für 5 Achsen, rückgängig machbar (E9).
- Vorschau: 3D-Animation von Bett und Kopf mit Schichtvorschau und Kollisionsmarkierung `[Empfehlung]` (E10).
- Recherche vor dem Bau: ja (E11). Fremde Slicer: Algorithmen nachbauen oder Code übernehmen, wo die Lizenz es erlaubt (AGPL-kompatibel prüfen) (E12).
- **Neu: unterschiedliche Düsen in einem Druck** (z. B. 1,0 mm für Füllung, 0,2 mm für Schrift) mit den 8 Werkzeugen.
- **Neu: CMYK-ähnlicher Farbdruck** mit dünnen Wechselschichten (Referenz: Orca-Fork FullSpectrum, Prusa-/Snapmaker-Ansätze); Farben mischen ja (G8).
- Farbe: Regler zwischen Farbtreue und wenig Wechseln (G7). Filamente trägt Tom ein, die Zuordnung geht an den Drucker (G9); NFC-Erkennung später.
- KI-Teileerkennung: Klick aufs Teil plus Vorschläge zur Auswahl (G2). Erkannte Teile werden benannt, sonst nummeriert, von Tom umbenennbar (G3). Läuft lokal auf dem Laptop, **eingebaut im Slicer**, kein zusätzliches Programm für Tom (G4). Qualitätsstufe in den Slicer-Einstellungen einstellbar (G10).
- Mehrere Drucker: möglich, nicht nötig (H3).
- Druckerverbindung: erst feste Adresse, danach automatisch; kein Fernzugriff von außen, außer Tom gibt es über seinen Server frei (H4, H5).

## 5. Digital Twin
- Python (F1). Später live mit dem echten Drucker verbindbar, zuerst reine Simulation (F4).
- Volle CAD-Geometrie (F5); für die Kollisionsprüfung daraus automatisch vereinfachte Hüllen ableiten, damit es schnell bleibt.
- Motordaten automatisch aus der Stückliste; wird die Stückliste aktualisiert, aktualisiert sich der Twin (F6). Stückliste dafür maschinenlesbar (CSV/Excel) ablegen.
- Der Twin ist Grundlage für Erreichbarkeit, Kollision und die Kipp-Analyse im Slicer.

## 6. Design
- Komplett eigenes Design (I3), Startseite zuerst, mehr später.
- Stil umschaltbar, Standard hell mit Bronze-Tönen, augenschonend (I1). Farben und Logo vom Rendering des D5X-TC ableiten (I2).
- Für alles Visuelle erzeugt eine KI Bildvorschläge (Startseite, Reiter, Druckerzentrale, Logo, Farbpaletten), aus denen Tom auswählt.

## 7. Offen (nicht raten)
- Winkelgrenzen und Aufbau der Bettachsen, Drehung um die Bettmitte: aus CAD lesen, in `ERGEBNIS.md` melden.
- Entschieden (Karte): Anteach-Assistent, Mehrdüsen-Slicing und CMYK-ähnlicher Farbdruck kommen alle in die 6-Monats-Basisversion. Risiko ist bekannt (Mehrdüsen und CMYK greifen in den Orca-Kern ein); die Pakete werden früh und parallel gestartet, Reihenfolge innerhalb der Basis: Anteach, Mehrdüsen, CMYK.
- Rechner und Controller, Klipper-Variante: Empfehlung der KI, Tom entscheidet.
- GPU/RAM des Laptops (G5): noch nicht genannt; ein Prüfskript liest es aus.

## 8. Kartenantworten vom 2026-12-02 (Abend)
- AP0-F6 (Fork-Build): "Beides" (lokal auf Toms Laptop und in CI/Cloud bauen).
- G-F1 (Upload auf GitHub): Claude lädt hoch; Tom legt zwei leere private Repos `D5XSlicer` und `d5x-twin` an.
- R1-F1 (Klipper-Variante): Eigener Fork auf Kalico main (ersetzt die frühere Annahme "Mainline mit eigenem Modul").
- R1-F10 (Kinematik für Kipp-G-Code): Der Slicer gibt Maschinenposen aus (Slicer rechnet die Kinematik, Firmware setzt sie um). Wirkt auf I3, AP8, AP9.
- R1-F9 (Neigungsverteilung): Das Bett übernimmt den Hauptwinkel, der Kopf (Effektor) den Rest. Wirkt auf AP7, AP8, AP10.
- R1-F14 (Kippen in Stufen): Direkt dynamisch, ohne statische Vorstufe (ersetzt "erst statisch, dann dynamisch"). Wirkt auf AP8, AP9, AP10: AP10 rückt in den kritischen Pfad.
- DT1-F1 (Bettwinkel im G-Code): Als Winkel A und B um die Achsen X und Y angegeben. Wirkt auf I3.
- R1-F6 (KI-Teileerkennung): GeoSAM2 mit CGAL als CPU-Fallback. Wirkt auf AP5 und I2.
- R1-F2 (Rechner am Drucker): Ein Intel-Mini-PC für alles (Klipper, Mainsail, Kameras, Obico); kein Pi 5 als Host.
- R1-F13 (Firmware-Kinematik): Ja, Kinematik als C-Modul plus Python-Konfiguration (ersetzt "Koordinatentransformation in Python" aus C3, wegen Echtzeit). Wirkt auf AP9.
- Repo-Struktur (Tom, 19:39): Alles möglichst im vorhandenen Repo `D5X-TC-Software`; der Digital Twin kommt als Unterordner `Digital Twin/code/` dorthin. Nur der Orca-Fork bekommt wegen der großen Orca-Historie ein eigenes privates Repo `D5XSlicer` (Tom legt es leer an). Ein Repo `d5x-twin` ist nicht nötig.
- G-F2 (Pfade in Prompts): Allgemein "Nextcloud-Projektordner", keine festen Laufwerkspfade.
- G-F3 (CAD-Erzeugungscode): Zip `D5X-TC_v12_Code_Stand_0112.zip` kommt nach Nextcloud neben das CAD (Hendrik/Claude legt ihn ab).
- DT1-F2 (Bettmotoren): Typischer NEMA 17 vorerst (45 Ncm, 1,5 A, 2,8 mH), `assumed: true`; echte Werte später nachtragen.
- DT1-F3 (Mikroschritte): 16 mit Interpolation für Delta und Bett.
- DT1-F4 (Endlagen Bettschlitten): Studienwerte −120 bis +150,2 mm übernehmen.
- DT1-F5 (Gelenkgrenzen Arme): Strenge Kegel (Kopf 55°, Wagen 40°) bis ein Gelenktest vorliegt.
- DT1-F6 (Mindestabstand Kollision): 2 mm (plus 0,3 mm Netzfehler), einstellbar.
- DT1-F7 (Kammer-Variante Twin): Variante A (Seiten klar), wie Gesamt-CAD.
- DT1-F8 (Kopfschlauch/Bettkabel): Vorerst aus der Kollisionsprüfung ausgeschlossen, in DT2 als bewegliche Führung modellieren.
- DT1-F9 (Kopfneigung-Anforderung): CAD-Soll (35° Mitte, 30° bis r90, 20° bis r175, 0° Rand) ist die Anforderung, ersetzt ±15°.
- AP0-F1 (Datenordner-Name): `D5XSlicer`, Umbenennung mit AP3.
- AP0-F2 (Ort Druckerprofil): Eigener Hersteller in `resources/profiles/`.
- AP0-F3 (CI-Auslöser): Manuell und bei Pull Request auf main.
- AP0-F5 (Orca-Updates): Merge des Release-Tags.
- AP0-F7 (Doku-Sprache): Deutsch; Code und Kommentare Englisch.
- AP0-F8 (Dateizuordnung/Update-Hinweis): Mit dem Branding in AP3 trennen.
- AP0-F9 (Basis Druckerzentrale): Orcas Moonraker-Agent (REST + WebSocket); AP2 entscheidet Details.
- R1-F11 (Orca-Basisversion): 2.5.3 (Python-Plugins, Farbmischung, gemischte Düsen).
- R1-F5 (PancakeSlicer): Module gezielt portieren (AGPL-3.0), Commits in UPSTREAM.md vermerken.
- R1-F4 (Firmware-Lizenz): Neue Dateien AGPL-3.0, geänderte Klipper/Kalico-Dateien bleiben GPL-3.0.
- R1-F3 (Prime-Tower): Kein Turm; feste angeteachte Prime-Station mit Abfallbehälter und Silikonwischer, Turm nur als Option bei Bett 0°.
- R1-F7 (Kammertemperatur): 55 °C wie im CAD-Protokoll (Abweichung von der Empfehlung 50 °C). Wirkt auch auf AP1-F2 (Kammer-Sollwert) und AP9; Sollwert hart auf 55 °C begrenzen.
- R1-F8 (Anfahrt INDX-Magazin): Radial, Kopf 0°, Bett in Parkpose, eigene Makros (Maße aus DT1/I1).
- R1-F12 / G5 (Toms Laptop): NVIDIA RTX 4070 Mobile, Intel i7 (Tom schrieb 14700K, vermutlich HX-Mobilvariante), 40 GB RAM, Windows 11. CUDA-Pfad für die KI-Teileerkennung ist verfügbar; CPU-Fallback (CGAL) bleibt Pflicht, weil Hendriks Laptop (AMD, kein CUDA) ebenfalls laufen soll.
- D1-F5 (Variante je Bildschirm): Wie empfohlen: Start V1; Arbeitsansicht V1 mit KI-Auswahl-Popup aus V2; 5 Achsen V1; Farbeditor V1 + V3 als Unterreiter "Teile & Düsen"; Druckerzentrale V1 + V3; Anteach V1.
- D1-F6 (Endname): D5XSlicer bleibt vorerst; Name überall austauschbar halten.
- D1-F7 (Schrift): Freie OFL-Schrift je Stil (Source Sans 3 bzw. Barlow, dazu JetBrains Mono).
- D1-F10 (Hell/Dunkel): Standard hell, Umschalter in der Titelleiste.
- D1-F9 (13,3-Zoll-Display am Drucker): Mainsail; Touch-Druckerzentrale V3 optional als Vollbild.
- D1-F3 (Renderings): CAD-Farben reichen vorerst (PEI-Gold #D2B563, Bronze #BA8246, Alu #A1AAB4, CFK #181818); Renderings können später nachgelegt werden.
- D1-F4 (Werkzeugnummern): T0–T7 überall; die Dock-Zeichnung (BG2 Blatt 6, T1–T8) wird angepasst.
- D1-F11 (Kammerform in Schemata): Nach CAD (Trapez); das Logo darf stilisieren.
- D1-F12 (Kameralagen K1/K2): Aus CAD-Protokoll/I1 übernehmen (K1 Rückwand x +150 / z 900 / 45°, K2 rechte Wand y 0 / z 650 / 60°).
- AP1-F1 (Herstellername im Slicer): `D5X`.
- AP1-F2 (Kammer-Sollwert ABS/ASA/PA-CF): 50 °C Profilwert, harte Klemme bei 55 °C (passt zu R1-F7).
- AP1-F3 (Kammerheizung starten): Parameter `CHAMBER_TEMP` an `PRINT_START`.
- AP1-F4 (Düsenmaterial INDX): Unbekannt (`assumed: true`), Hinweis in den PA-CF-Notizen; Tom kann es nachtragen.
- AP1-F5 (Bewegungsgrenzen im Profil): Platzhalter XY 500 mm/s, Z 200 mm/s, 5000 mm/s² bis zur `printer.cfg` aus AP9.
- AP1-F6 (Nacheinander drucken): Praktisch gesperrt (nur 3 mm Freiraum über der Düse laut DT1); Freigabe später mit CAD-Werten möglich.
- AP1-F7 (Bettoberflächen): Mehrere Platten im Profil (PEI glatt/texturiert, PEO, Garolite laut Stückliste "Bettbeläge"); weicht von der Empfehlung (ein Typ) ab.
- AP1-F8 (Betttemperatur bei mehreren Filamenten): Vom ersten Filament (Orca-Standard).
- AP1-F10 (Profil ohne D5X_ENABLE): Ja, reine Daten, immer installiert.
- AP1-F9 (Werkzeugwechsel-Befehl): Makros `T0` bis `T7`.
- AP1-F11 (Profilprüfung in CI): Vorerst nur lokal prüfen.
- AP0-F4 (GitHub-Actions-Budget): Kein Budget. Sind die Freiminuten aufgebraucht, wird der Rest lokal auf Toms Laptop gebaut und geprüft.
- R1-F15 (Obico-Kameras): Obico wertet beide Kameras aus (nicht nur die Primärkamera). Wirkt auf AP2 und die Rechnerwahl (R1-F2).
- D1-F8 (Abfallposition, Silikonwischer): Kommen später; werden per Mischung aus Koordinaten und Anteach eingelernt.

## 9. Neue Design-Vorgabe (Tom, 2026-12-02 20:22, ersetzt Bronze-Richtung und D1-F1/D1-F2)
- **Aufbau und Bedienlogik wie Bambu Studio** (Tom und Hendrik sind Bambu-gewohnt): vertraute Anordnung von Werkzeugleiste, Reitern (Vorbereiten, Vorschau, Gerät), Objektliste links, 3D-Ansicht in der Mitte, Einstellungen rechts. Nur Aufbau und Logik nachempfinden, **keine Bambu-Logos, -Icons oder -Assets kopieren**, eigenes Branding.
- **Farbe:** hell, **leicht gebrochenes Weiß** (nicht beige, nicht grell), dazu Akzente in **Grün-Blau (Petrol/Teal)** und **Orange bis Fuchsia-Orange**. **Dunkles Thema zusätzlich**, umschaltbar (Standard hell).
- Die früheren D1-Stilrichtungen (Bronze & Papier, Aluminium & Carbon, Werkstatt) und deren Logoauswahl sind überholt. Logo wird in der neuen Bildrunde (Paket D2) neu ausgewählt.
- Tom und Hendrik wählen die Bilder morgen (2026-12-03) aus. AP3 bleibt bis dahin gesperrt.
- Orca-Updates: Bei jedem offiziellen Orca-Update soll ein Hinweis mit Zusammenfassung kommen (was ist für uns wichtig, welche Bugfixes betreffen uns, Änderungen an Oberfläche), Tom und Hendrik entscheiden pro Update. Umsetzung in einem eigenen Thread.
