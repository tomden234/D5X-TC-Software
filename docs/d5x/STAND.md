# Stand 15.12.2026 (Slicer-Thread)

## Fertig und gepusht
- Bambu-dunkel-Design (Farben, gruener Akzent, eckige Ecken, Koepfe in einer Reihe), im echten Slicer geprueft
- Graue Teilfarbe in der 3D-Ansicht behoben (Zweckfarben-Schicht deckt nur noch Sonderflaechen)
- Vorschau: Filamentfarbe ist Standardansicht, G-Code-Seitenfenster standardmaessig aus
- Ziehen eines Kopfes auf ein Teil, neuer Stift-Cursor, Duesen-Pillen entfernt
- Duesenbelegung endgueltig: T0 0,25 / T1-T3 0,5 / T4 leer / T5 Stift / T6-T8 0,5 / T9 1,0
  (Slicer-Extruder 1-8 = Dock T0-T3, T6-T9; G-Code rechnet die Werkzeugnummer um; Infill-Duese = Extruder 8; Zeichnen nutzt T5)

## Offen
- Kalibrier-Dialog (Anteach) und Zweck-Vorschlaege (Purpose) kennen noch das alte Schema (8 Docks T0-T7)
- Bambu-Seite in der Druckerzentrale, Ziehen auf Kurven mit Detailerkennung
- Profil-Version D5X.json hochzaehlen, wenn die Profil-Aenderungen eingecheckt sind
- Tests: pytest fehlt auf dem PC, tests/d5x/*.py wurden nicht gelaufen (teils altes Schema)
- Ankreuzseite Slicer-Look: https://claude.ai/artifact/7gdHiVFKuwp6bGgyx6WKua (gewaehlt: A, B, A, A, A)

## Sicherung Laptop 16.12.2026
Alle Zweige liegen unter `sicherung-2026-12-16/...`; `main`, `twin-code` und `klipper-configs` wurden nicht veraendert.

| Repo | Zweig (unter sicherung-2026-12-16/) | Commit | Inhalt |
|---|---|---|---|
| D5XSlicer | hendrik | a93d7ea | aktueller Slicer-Stand + Test-G-Code (Belegung 15.12.), plus diese Notiz |
| D5XSlicer | wip-purpose-10-docks | 8cc900d | Purpose-Koepfe nach Belegung 10.12. (ueberholt, nicht uebernehmen ohne Anpassung) |
| D5XSlicer | ap11-mehrduesen, ap3-theme, ap4-farbwerkzeuge, vor-purpose4 | 7cdd3d2, 340844a, 3d745e7, 9ce99cf | bisher nur lokal |
| D5X-TC-Software | d5x-jetzt | dc8cd63 | Klipper-Module, Handy-App, Android-Projekt (vorher ohne GitHub) |
| D5X-TC-Software | klipper-delta-v15, klipper-ap10-wip | 854016b, 5cd168b | Firmware-Zweig, AP10-WIP |
| D5X-TC-Software | twin-vor-twinlag, twin-vor-v18 | 0791663, 1575ac0 | alte Zwischenstaende Twin |

Twin: `twin-code` war schon aktuell (fea02de).

Tests 16.12.: d5x-jetzt 88 passed; Purpose 47 + 55 ok (nur die zwei Testprogramme mit g++). Kein Slicer-Build.
Firmware-Tests test/d5x laufen unter Windows nicht (fcntl fehlt).

### Offen
- Duesenbelegung uneinheitlich: d5x-jetzt und wip-purpose nutzen den 10.12. (T9 Stift), Profil/Test-G-Code den 15.12. (T5 Stift, T9 1,0).
- Entscheiden, ob die Sicherungszweige nach main / klipper-configs uebernommen werden.
