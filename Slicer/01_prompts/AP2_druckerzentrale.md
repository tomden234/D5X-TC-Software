# Prompt AP2: Druckerzentrale – Moonraker, Kameras, "Drucken"-Knopf, Anteach-Assistent (versandfertig)

Du bist C++/wxWidgets-Entwickler mit Erfahrung in OrcaSlicer (PrintHost, Device-Seite) und Moonraker/Klipper. Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` (Fundstellen PrintHost/Moonraker/WebView), `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Rechner, Obico lokal) und `Software/Digital Twin/02_ergebnisse/DT1/ERGEBNIS.md` (Twin-Dienst, Werkzeugdocks). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Ziel
Eine eigene Seite "Druckerzentrale" im D5XSlicer (Branch `ap2-druckerzentrale`, Basis `ap0-fork-setup`): Status, Temperaturen (Bett 2 Zonen, Kammer, 8 Werkzeuge), zwei Kamerabilder (Obico lokal / Moonraker-Webcam-Streams), "Drucken"-Knopf (G-Code/3MF an Moonraker hochladen und starten) und ein Anteach-Assistent.

## Vorgaben
- Verbindung: erst feste Adresse, danach automatische Erkennung (mDNS/Zeroconf); kein Fernzugriff von außen (H4, H5). Orcas vorhandene Moonraker-PrintHost-Klasse wiederverwenden, eigene Teile in `src/d5x/printer_hub/`.
- Anteach-Assistent (B13, Basisversion): Schritt-für-Schritt-Dialog, der Punkte anfährt und speichert: 8 INDX-Dockpositionen, Abfallposition für Pellets, Silikon-Wiper, Kalibrierpunkte für Werkzeugversätze. Bewegungen nur über Klipper-Makros mit **Trockenlauf-Modus** (keine Heizung, keine Extrusion), konservativen Geschwindigkeiten und vorheriger Prüfung jedes Ziels im Digital Twin (`POST /reachable` mit `collision: true`). Ergebnisse als JSON (`d5x_anteach.json`) und als Klipper-`SAVE_VARIABLE`.
- Kameras: zwei Streams (Pi Camera Module 3 Wide + Module 3), Anzeige über Moonraker-Webcam-Liste; Obico nur lokal ohne Abo.
- Design: Platzhalter-Stil, bis Tom in D1 gewählt hat (AP3 setzt das Theme); Layout nach den D1-Entwürfen "Druckerzentrale" der gewählten Richtung.

## Tests
- Unit-Tests ohne Drucker: Moonraker-Mock (z. B. kleiner Python-Server mit den benutzten Endpunkten), Upload/Start/Status, Fehlerfälle (Drucker offline, Timeout).
- Anteach: Simulation gegen den Twin-Dienst (`d5x-twin serve`), kein echter Drucker.
- Testanleitung für Tom am echten Drucker (später).

## Nicht machen
Kein Theme (AP3), keine Farbwerkzeuge, keine Kipp-Funktionen, keine Bewegung ohne Trockenlauf und Twin-Prüfung.

## Abgabe
`Software/Slicer/02_ergebnisse/AP2/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen, Offene Fragen und Annahmen, Pull Request), Screenshots unter `bilder/`. Alle Orca-Eingriffe mit `// D5X:` und in `docs/d5x/UPSTREAM.md`.
