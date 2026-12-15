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
