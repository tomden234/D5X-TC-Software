# Twin-Patch Düsen-XY-Station (Aufgabe 2.2, F5) – Einbau in Teil 3

Der Twin-Code (`C:\dev\d5x-twin`) lag in der Nacht nicht vor. Deshalb kein Diff gegen fremden Code, sondern ein eigenständiges Modul mit festen Schnittstellen (Annahme, siehe OFFENE_ANNAHMEN.md).

## Dateien
- `duesen_xy_station.json` – Geometrie Station (Grundplatte, Ausleger, Pin, Spule), Tast-Parameter wie `[tools_calibrate]`, Grenzwerte, Simulation.
- `twin_duesen_xy.py` – `keyframes()` (Düsenbahn mit Ereignissen „Kontakt Z/+X/−X/+Y/−Y“), `simulate_check()` (Messwert, Bewertung, Anzeigetext, Farbe), `simulated_offsets()` (Versatz je Werkzeug mit Drift pro Wechsel).
- Test: `tests/test_twin_duesen_xy.py`.

## Einbau (am Laptop)
1. Beide Dateien nach `C:\dev\d5x-twin\d5x_twin\` kopieren; JSON-Block `station` zusätzlich in `data\d5x_machine.json` unter `"duesen_xy_station"` eintragen (gleiche Bett-Koordinaten wie die Docks).
2. Szene: die 3 Körper aus `station` (Box, Polylinie als Profil, Zylinder) wie die Docks laden; Spule nur zeigen, wenn `optional` eingeschaltet.
3. Ablauf „Werkzeugwechsel“: nach jedem 10. Wechsel (Zähler wie in Klipper) die Keyframes nach dem Holen abspielen, bevor der Kopf zurückfährt. Bei Ereignis „Kontakt …“ den Pin kurz rot blinken lassen.
4. Messwert-Anzeige: `simulate_check()` → Text `anzeige` in der Farbe `farbe` über der Station (2 s), außerdem in die Ereignisliste der Toolwechsel-Anzeige (C2: „Düsen-XY-Prüfung“).
5. Im echten Betrieb statt Simulation die Werte aus Moonraker lesen: `printer.d5x_duesen_xy.results[t]` (`status, dx, dy, dz, dev`).
6. Kollisionsprüfung der Stationslage mit dem Twin/CAD (Arme, Kopf, Werkzeuge T6/T7 im Dock).
