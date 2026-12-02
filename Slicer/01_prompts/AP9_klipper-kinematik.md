# Prompt AP9: Klipper-Modul für Hexapod-Delta und 3-PRS-Bett (versandfertig)

Du bist Firmware-Entwickler (C und Python, Klipper/Kalico). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich), `Software/00_Gemeinsam/SCHNITTSTELLE_I3.md`, `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Klipper-Befund) und `Software/Digital Twin/02_ergebnisse/DT1/ERGEBNIS.md` mit `d5x_machine.json` sowie DT2 (Dynamik). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Entscheidungen (aus ANTWORTEN.md)
Eigener Fork auf Kalico `main`. Kinematik als C-Modul, Python nur für Konfiguration und Grenzen. Neue Dateien AGPL-3.0, geänderte Klipper/Kalico-Dateien bleiben GPL-3.0. Ein Intel-Mini-PC für alles. Kammertemperatur hart auf 55 °C begrenzen. Werkzeugwechsel `T0` bis `T7`, Magazin radial mit Kopf 0° und Bett in Parkpose.

## Ziel
Firmware, die I3-G-Code ausführt: Weltkoordinaten der Düsenspitze plus Bettwinkel A/B und Kopfneigung P/Q werden zeitsynchron in 6 Wagenpositionen und 3 Bettspindeln umgerechnet. Alles zuerst gegen den Twin und in Simulation (Klipper-Host-Simulator), der Drucker existiert noch nicht. Eigenes Repository-Verzeichnis oder Fork `D5X-Klipper` nach Absprache mit der Aufgabenliste; ist ein Fork nicht anlegbar, Code in `Software/Slicer/02_ergebnisse/AP9/code/`.

## Aufgaben
1. Kalico-Fork klonen, Befund aus R1 nachprüfen (Bewegungswarteschlange kennt nur x/y/z) und den kleinsten Eingriff wählen, um die zusätzlichen Achsen A/B/P/Q durchzureichen.
2. C-Kinematik: Inverse Kinematik für 6 Wagen und 3-PRS-Bett nach `d5x_machine.json`; Referenz ist die Python-Kinematik des Twins, Abweichung im Test < 0,01 mm.
3. Python-Konfiguration (`printer.cfg`-Abschnitte): Maße, Endlagen (−120 bis +150,2 mm Bettschlitten), Gelenkgrenzen (Kegel Kopf 55°, Wagen 40°), Mikroschritte 16 mit Interpolation, Platzhalter-Motordaten (45 Ncm, 1,5 A, 2,8 mH, als `assumed` markiert).
4. I3-Befehle: `D5X_TILT`, `D5X_PARK_BED`, `D5X_POSE_CHECK`, `G0/G1` mit `A B P Q`, Prüfung jeder Zielpose vor der Bewegung, Fehlerverhalten nach I3 Abschnitt 3.
5. Makros: `PRINT_START` mit `CHAMBER_TEMP` (max. 55 °C), Werkzeugwechsel `T0`…`T7` (INDX, Anteach-Positionen, Prime-Station, Abfall, Wischer als Platzhalter bis Anteach), Not-Aus/Pause lässt die Kippmotoren halten.
6. Trockenlauf-Modus `D5X_DRY_RUN` und konservative Grenzen (Platzhalter XY 500 mm/s, Z 200 mm/s, 5000 mm/s²).
7. Tests: Simulation mit den G-Code-Beispielen aus AP8 und dem Twin (Host-Simulator), Grenzverletzungen müssen sicher abbrechen.

## Nicht machen
Kein Flashen echter Hardware, keine Änderung von I3 (Schnittstellenwunsch schreiben), kein Slicer-Code (AP8).

## Abgabe
`Software/Slicer/02_ergebnisse/AP9/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen I1/I3, Wünsche, Annahmen, Pull Request) und Beispielkonfiguration `printer.cfg`.
