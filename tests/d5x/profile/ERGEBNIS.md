# Druckprofile testen (Issue 85, Paket O)

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

```
python -m pytest -p no:cacheprovider tests/d5x/profile                        # Werte, ohne Slicer, unter 1 s
python tests/d5x/profile/profilslicen.py <orca-slicer> <ausgabeordner>        # slict alles, prüft den G-Code
```

Geprüft werden alle 11 wählbaren Druckprofile mit allen 13 Filamenten (143 Fälle, jeweils mit der Düse des Profils) und
das Standardprofil auf T2, T3, T6, T7, T8. Testteil: Platte, zwei Pfeiler, Brücke 24 mm, Aufsatz, 26 mm hoch.

## Ergebnis

Slicer: `389af5dce6`, unter Linux gebaut (dafür nur örtlich `#include "format.hpp"` in `Preferences.cpp` ergänzt).
Beide Läufe am 23.12.2026 mit demselben Programm und denselben Prüfungen.

| | vorher | nachher |
| --- | --- | --- |
| Fälle, die ohne Fehler slicen | 148 von 148 | 148 von 148 |
| Fälle ohne Befund im G-Code | 45 von 148 | 148 von 148 |
| schnellste erste Schicht | 250 mm/s | 120 mm/s |

## Gefundene Fehler

| Nr. | Profil | Fehler | Vorher | Nachher | Maßstab |
| --- | --- | --- | --- | --- | --- |
| 1 | Prusament PC Blend Carbon Fiber | Drucktemperatur 285 °C lag außerhalb des eigenen Bereichs | 260–280 °C | 275–295 °C | Prusa: 285 ± 10 °C |
| 2 | alle 8 Prusament | Startcode `M900` (Marlin) und `M142` (Prusa-Firmware): Klipper kennt beide nicht und meldet sie bei jedem Werkzeugwechsel als unbekannt | 2 fremde Befehle je Wechsel | keine | Zweig `klipper`: kein Makro dafür |
| 3 | 0.25mm Standard 0.5 | erste Schicht schneller als vorgesehen | 90 / Füllung 180 mm/s | 60 / 120 mm/s | `d5x_machine.json`: 60, Füllung 2 × 60 |
| 4 | 0.35mm Fast 0.5 | erste Schicht schneller als vorgesehen | 125 / Füllung 250 mm/s | 60 / 120 mm/s | wie 3 |
| 5 | 0.25mm Standard 0.5 | Oberfläche und Lücken schneller als vorgesehen | 300 mm/s | 250 mm/s | `d5x_machine.json`: 250 |
| 6 | 0.35mm Fast 0.5 | Oberfläche und Lücken schneller als vorgesehen | 400 mm/s | 250 mm/s | wie 5 |

Die Grenzen zu 3 bis 6 stehen in `d5x_machine.json` als „assumed“ (angenommen). Sie liegen weit unter dem, was die Maschine
fahren kann (800 mm/s), und dienen der Haftung und der Oberfläche.

## In Ordnung

- Erste Schicht mit 0,25: überall 0,12 mm (erlaubt 0,19). Mit 0,5: 0,2 mm. Mit 1,0: 0,4 mm.
- Schichthöhen liegen in den Grenzen jeder Düse, Linienbreiten bei 94 bis 120 % der Düse.
- Weg höchstens 800 mm/s, Beschleunigung höchstens 12 000 mm/s², Bett höchstens 115 °C, Kammer höchstens 50 °C.
- Kein Fall überschreitet den Volumenstrom seines Filaments.

## Offen: 0.12mm Mixed Detail

T9 (1,0 mm) druckt dort 9 % der Füllung in einzelnen Schichten von 0,12 mm, das Profil der Düse erlaubt mindestens 0,2 mm.
Es sind die Restflächen unter Decken, in denen sich keine fünf Schichten zusammenfassen lassen (`docs/d5x/MEHRDUESEN.md`,
Abschnitt 2). Im Profil lässt sich das nicht beheben. Im Slicer könnte das Werkzeug des Objekts diese Restflächen drucken.
Der Test meldet es als Hinweis, nicht als Fehler. „0.20mm Mixed Infill“ ist nicht betroffen (Restflächen 0,2 mm).

## Nicht belegt

- Alles gerechnet, nichts gedruckt. Volumenstrom und Tempo sind Annahmen, bis sie am Drucker gemessen sind.
- Der Volumenstrom gilt je Filament, nicht je Düse. „0.18mm Fast 0.25“ verlangt mit PLA bis 14,8 mm³/s durch die 0,25er Düse.
  Ob sie das schafft, zeigt erst eine Messung (Orca-Kalibrierung „Max flowrate“).
- Pressure Advance ist in keiner D5X-Konfiguration im Zweig `klipper` gesetzt. Die alten `M900`-Werte haben dort nie gewirkt.
