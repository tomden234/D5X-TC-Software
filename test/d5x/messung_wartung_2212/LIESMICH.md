# Wartungszähler gegen den G-Code (Paket Q, 22.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

**Simuliert** (Kalico mit zwei virtuellen Platinen, Zeitfaktor 20), nicht am Drucker gemessen. Testteil: 3 Schichten, alle
8 Düsen, jede T-Zeile doppelt (die zweite ist kein Wechsel), Rückzüge und `G92 E0`. Der Sollwert kommt nur aus dem Text
der G-Code-Datei. Rohwerte: `wartung_sim.json`, Aufruf: `python wartung_sim.py HOME_DER_SIM 20`.

| Werkzeug | Wechsel G-Code | Wechsel gezählt | Filament G-Code (mm) | Filament gezählt (mm) | dazu Station (mm) |
|---|---|---|---|---|---|
| T0 | 2 | 2 | 17,634 | 17,634 | 13,095 |
| T1 | 3 | 3 | 44,669 | 44,669 | 13,095 |
| T2 | 3 | 3 | 54,073 | 54,073 | 13,095 |
| T3 | 3 | 3 | 63,478 | 63,478 | 13,095 |
| T6 | 3 | 3 | 91,688 | 91,688 | 13,095 |
| T7 | 3 | 3 | 101,092 | 101,092 | 13,095 |
| T8 | 3 | 3 | 110,497 | 110,497 | 13,095 |
| T9 | 2 | 2 | 239,803 | 239,803 | -1,905 |

- T0 bis T8: 3 × 10,5 mm³ Spülen an der Station = 13,095 mm. Bei T9 gehen 15 mm Rückzug am Druckende ab.
- Filament zusammen 812,695 mm, genauso viel meldet Klipper selbst (`print_stats.filament_used`). Druckzeit ebenso: 1160,4 s.
- Nach `RESTART` und nach hartem Beenden (SIGKILL) eine Sekunde nach Druckende sind alle Zähler gleich.
- SIGKILL mitten im Druck: Wechsel gleich, es fehlen 15,9 mm Filament und 5,1 s Druckzeit. Gesichert wird alle 10 s
  und nach jedem Wechsel.
