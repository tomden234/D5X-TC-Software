# Prompt AP1: Druckerprofil D5X-TC (versandfertig)

Du bist Entwickler für OrcaSlicer-Profile (JSON, Vendor-Profile, G-Code-Makros für Klipper). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` und `Software/Digital Twin/02_ergebnisse/DT1/d5x_machine.json` (Schnittstelle I1: Maschinendaten). Du stellst Tom keine Rückfragen: Was fehlt, steht in `ERGEBNIS.md` unter "Offene Fragen" mit einer klar benannten Annahme.

## Ziel
Ein vollständiges Vendor-Profil "D5X-TC" im Fork `D5XSlicer` (Branch `ap1-druckerprofil`, Basis `ap0-fork-setup`), mit dem man heute schon für den D5X-TC slicen kann – vorerst ohne Kippen (3-Achs-Betrieb, Bett eben).

## Maschinendaten (aus I1, nichts erfinden)
- Rundes Bett, Druckfläche Ø 420 mm, Höhe 500 mm; Ursprung in der Bettmitte (Delta). Bettform als Kreis in `printable_area` (Polygon, ≥ 72 Punkte) und `printable_height` 500.
- 8 Werkzeuge (Bondtech INDX), Düsen anfangs alle 0,4 mm; Werkzeugversätze 0 (Platzhalter bis Kalibrierung, AP2).
- Kinematik intern: Hexapod-Delta (6 Wagen) und 3-PRS-Bett. Für Orca ist der Drucker ein Delta mit rundem Bett; Kipp-Funktionen kommen in AP7/AP8.
- Firmware Klipper (G-Code-Flavor Klipper), Druckerzentrale über Moonraker (AP2).
- Bett bis 120 °C, beheizte Kammer bis 55 °C (INDX max. 60 °C Umgebung) – Kammertemperatur als Grenze im Profil, `chamber_temperature` nutzen, wo Orca das kann.

## Aufgaben
1. Vendor-Ordner `resources/profiles/D5X/` (oder wie in ORCA_ANALYSE beschrieben) mit `machine`, `process`, `filament`-Profilen: Drucker D5X-TC 0,4; Prozesse 0,12/0,20/0,28 mm; Filamente PLA, PETG, ABS/ASA, PA-CF (Temperaturen aus den Orca-Generic-Profilen, Kammer-/Betttemperatur passend). Vendor-Eintrag in `resources/profiles/D5X.json`.
2. Start-, End- und Werkzeugwechsel-G-Code als Klipper-Makroaufrufe (`PRINT_START`, `PRINT_END`, `T0`…`T7` bzw. `SELECT_TOOL`), keine eingebetteten Bewegungen; Makronamen in `docs/d5x/KLIPPER_MAKROS.md` dokumentieren (die Makros selbst schreibt AP9/AP2).
3. Prime-Tower: Standard nach Ergebnis von R1 (`Slicer/02_ergebnisse/R1/EMPFEHLUNG.md`); Toms Vermutung: nicht nötig.
4. Bettmodell und -textur: einfache runde STL/SVG Ø 440 mit markierter Druckfläche Ø 420 unter `resources/profiles/D5X/`.
5. Nur `resources/` ändern; wenn Orca-Code berührt werden muss, nur mit `// D5X:` und Eintrag in `docs/d5x/UPSTREAM.md`.
6. Tests: Orcas Profilprüfung (`scripts/orca_extra_profile_check.py` o. ä. laut ORCA_ANALYSE) laufen lassen; zusätzlich ein eigenes Python-Prüfskript `tests/d5x/test_profiles.py` (JSON gültig, Vererbung auflösbar, `printable_area` ist ein Kreis Ø 420 ± 0,5, 8 Extruder, Flavor Klipper). Falls Orca nicht gebaut werden kann: Profil per Skript prüfen und den Build-Test als offen melden.

## Nicht machen
Keine Kipp-Funktionen, keine Theme-Änderungen, keine Moonraker-Anbindung (AP2), keine echten Klipper-Makros.

## Abgabe
`Software/Slicer/02_ergebnisse/AP1/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, berührte Schnittstellen I1, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request), Patch-Dateien des Branches und Screenshots, falls ein Build möglich war. Lizenz AGPL-3.0, Code/Kommentare Englisch, Berichte Deutsch.
