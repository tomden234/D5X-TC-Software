# d5x-check: G-Code vor dem Druck prüfen

```
d5x_check/d5x-check datei.gcode            (Linux)
d5x_check\d5x-check.cmd datei.gcode        (Windows)
python -m d5x_check datei.gcode            (aus dem Hauptordner, überall)
```

Fährt und heizt nichts, liest nur die Datei (`.gcode` oder `.gcode.3mf`). Rückgabewert: 0 in Ordnung, 1 Fehler gefunden,
2 Datei nicht lesbar. `--json` gibt dasselbe maschinenlesbar aus. `--klipper printer.cfg` prüft zusätzlich gegen diese
Konfiguration, siehe unten.

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm (`grenzen.py`).

## Was geprüft wird

| Punkt | Regel | Woher |
|---|---|---|
| Grenzen | jede Bahn in Radius 210 und Höhe 0 bis 500, kein Kippen, höchstens 40 mm³/s (15 % Spielraum), nicht mehr Material als Klipper annimmt | `d5x_machine.json`, Klipper |
| Docks | keine Fahrt in die Dockreihe, nach jedem Wechsel `D5X_PRIME_STATION` | `d5x_machine.json`, `head_hull_v15.json` |
| Kollision | Düse nicht ins Bett, Düse, Kopf und Arme nicht in schon Gedrucktes (beim Nacheinander-Drucken), nicht in die Station | Kopfhülle und Armgeometrie des Twins |
| Temperatur | Düse bis 300, Bett bis 120, Kammer bis 55 °C, kein Druck unter 170 °C, Bereich des Filaments aus der Datei | `printer_v15.cfg`, Profil |
| Werkzeug | T4 nie, T5 nie heizen und nie drucken, unbekannte Nummern | Belegung |
| Düse | mittlere Linienbreite je Werkzeug und Linienart 0,6 bis 1,6 × Düse, einzelne Linie bis 2,1 ×, Schicht bis 0,85 × | an echten Dateien eingestellt: gute liegen bei 0,67 bis 1,5 |
| Ablauf | nichts fährt vor `PRINT_START`, `PRINT_END` ist da, jede Zeile ist lesbar | Makros |

Innerhalb des Bauraums wird die Kinematik nicht je Bahn gerechnet. Der Test `test_ganzer_bauraum_erreichbar` prüft mit dem Twin
an Stützpunkten, dass dort alles erreichbar ist.

## Nachweis

`python -m pytest d5x_check/tests`: vier gute Dateien und eine Zeichnung ohne Meldung, zwölf kaputte Dateien je mit Zeile und Grund,
dazu die Einzelregeln.

| kaputte Datei | Meldung |
|---|---|
| ausserhalb bauraum | Zeile 441: Grenzen: X215 Y20 Z0.32: außerhalb des Bauraums (Radius 215.9 von 210 mm, Höhe 0.32 von 500 mm) |
| ins dock | Zeile 1322: Docks: X-63 Y-281.5 Z520: der Kopf fährt in die geparkten Werkzeuge (Dockreihe Y-281.5, Z520) |
| kollision bett | Zeile 319: Kollision: Z-1.5: die Düse fährt ins Bett (und 15 weitere Stellen) |
| duese zu heiss | Zeile 1380: Temperatur: M104 S350 T2: Düse 350 °C, erlaubt sind 0 bis 300 °C |
| bett zu heiss | Zeile 26: Temperatur: PRINT_START BED=135: Bett 135 °C, erlaubt sind 0 bis 120 °C |
| kalte duese | Zeile 602: Temperatur: Druck mit kalter Düse, eingestellt sind 0 °C, Klipper verlangt mindestens 170 °C (und 401 weitere Stellen) |
| t4 gewaehlt | Zeile 1372: Werkzeug: „T4“: Dock T4 ist leer, dort gibt es kein Werkzeug |
| t5 geheizt | Zeile 436: Temperatur: M104 S215 T5 heizt T5 auf 215 °C. T5 ist der Stift und darf nie heizen |
| falsche duese | Zeile 63: Düse: Linienbreite 0.60 mm (Inner wall) passt nicht zu T0 (0.25 mm Düse), passend sind 0.15 bis 0.40 mm |
| abgeschnitten | Zeile 980: Ablauf: PRINT_END fehlt, die Datei ist abgeschnitten oder unvollständig |
| kaputte zahl | Zeile 138: Unlesbar: „G1 X1.2.3 Y4 E.1“ enthält ein unlesbares Wort |
| ohne reinigung | Zeile 1092: Docks: T2 druckt direkt nach dem Wechsel, D5X_PRIME_STATION fehlt (Düse nicht gefüllt und nicht gewischt) (und 38 weitere Stellen) |

Tempo: `python -m d5x_check.tests.messung 200` (Cloud-Rechner, ein Kern): 200 MB in 13.0 s, 0 Meldungen.

Die guten Dateien stammen aus OrcaSlicer 2.3.0 (Original, nicht unser Slicer) mit unseren D5X-Profilen vom 22.12.2026. Bei `grob_T9`
wurde nach dem Slicen nur die Werkzeugnummer von T1 auf T9 geändert, weil das Original mit Slicer-Kopf 8 abstürzt.

## Was es nicht kann

- Es kennt nur die Datei, nicht die Fahrten in den Makros (Dockweg, Reinigung).
- Eine um weniger als 0,8 mm zu tiefe Höhe fällt nicht auf (schräge Nähte sehen genauso aus).
- Nach der ersten gemeldeten Fahrt durch Gedrucktes wird nicht weiter nach Kollisionen mit Gedrucktem gesucht.
- Motorlast und Schwingungen prüft weiter der Dauerlauf (`d5x_soak`).

## `--klipper`: zwei Lücken in der Klipper-Konfiguration

Mit `--klipper config/d5x/printer_v15.cfg` (Zweig `klipper`, Stand 22.12.2026) werden auch gute Dateien gemeldet. Das liegt an der
Konfiguration, nicht am G-Code. Aus Klipper-Code und Konfiguration gelesen, nicht in der Simulation gefahren:

1. **1,0-mm-Düse:** `[extruder]` hat `nozzle_diameter: 0.400` und kein `max_extrude_cross_section`. Klipper nimmt damit höchstens
   0,64 mm² je Bahn an und bricht sonst mit „Move exceeds maximum extrusion“ ab. Beide geprüften T9-Profile (0,50 Standard, 0,70 Fast)
   liegen stellenweise darüber. Vorschlag: `max_extrude_cross_section: 4`.
2. **Vorheizen:** Der Slicer schreibt vor Wechseln `M104 S220 T2 ; preheat T2`. Klipper sucht dafür `[extruder2]`, das es nicht gibt, und
   bricht mit „Extruder not configured“ ab, sobald `dry_run` aus ist. Vorschlag: `M104`/`M109` mit `T` im Modul `d5x_kinematics` abfangen
   und die Temperatur je Werkzeug merken.
