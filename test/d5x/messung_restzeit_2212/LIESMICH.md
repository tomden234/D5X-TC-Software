# Restzeit: Messung in der Klipper-Simulation (22.12.2026, Issue 85 Paket P)

Simuliert, kein echter Drucker. Klipper mit `printer_sim.cfg`, virtuelle Platinen, Moonraker, Zeitraffer 60×.
`probedrucke.py` schreibt die 6 Probedrucke (nachgebauter G-Code in der Form unseres Profils, nicht vom Slicer).
Fehler = angezeigte minus wahre Restzeit, geteilt durch die gesamte Druckzeit, größter Wert ab 10 % Fortschritt.

| Druck | Wechsel | wahre Druckzeit | bisher | neu |
|---|---|---|---|---|
| A | 40 | 2943 s | 10,5 % | 0,2 % |
| B | 25 | 2244 s | 32,7 % | 0,7 % |
| C | 31 | 2677 s | 127,8 % | 2,2 % |
| D | 0 | 1769 s | 14,7 % | 2,0 % |
| E | 40 | 1865 s | 33,3 % | 0,8 % |
| F | 74 | 4372 s | 31,9 % | 3,3 % |

![Vergleich](vergleich.png)

- Ein Wechsel dauert in dieser Simulation 41 bis 44 s, gezählt vom `T<n>` bis zur ersten Extrusion danach (mit Station
  und Rückweg). Er wird je 1 mm Höhe etwa 0,024 s kürzer.
- Druck F lief einmal mit falschem Startwert (25 s statt 42 s je Wechsel): ab 10 % höchstens 2,4 % daneben.
- `M220 S130`, Pause und ein Neustart von Moonraker während des Drucks: danach höchstens rund 2 % daneben an den
  Stützstellen alle 10 %. Vor `M220` kann keine Vorhersage die spätere Änderung kennen.
- 200 MB (8,0 Mio. Zeilen) einlesen: 32 s und 40 MB Speicher, eigener Prozess mit niedrigster Priorität.
