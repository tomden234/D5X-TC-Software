# ERGEBNIS 2.5 – Klipper-/Kalico-Config für den Delta (D1, D2, D5, D6)
Stand 2026-12-09, Nacht-Teil 2. **printer.cfg + macros.cfg fertig, Aufbau und Makros im Prüfstand getestet. Echter Start im Klipper-Simulator der VM und am Gerät = Teil 3.**

## Dateien
- `klipper/printer.cfg` – Kalico, Delta, bindet alle `d5x_*.cfg` + `macros.cfg` ein.
- `klipper/macros.cfg` – PRINT_START/PRINT_END, Bett 2 Zonen, Kammer M141/M191, Dock-Wächter, Tür, Leerlauf, Tempo-Stufen.
- Tests: `tests/test_config_25.py` (Abschnitte/Includes, Pins doppelt?, Delta-Geometrie, Druckstart, Druckende, Dock-Wächter, Tempo-Sperre).

## Kernwerte (aus CAD_AUSWAHL / fw18-geo)
| Wert | Eintrag | Herkunft |
|---|---|---|
| delta_radius | 230 | Wagengelenkkreis 280 − Kopfgelenkkreis 50 |
| arm_length | 540 | v15 |
| position_endstop | 581,43 | 1261 − 191 − √(540² − 230²), gegen fw18-geo.ik auf 0,01 mm geprüft |
| print_radius | 300 | Docks kinematisch r 290, Station bis r 298; Bett r 210 + 50 Versatz |
| Grundversatz | Y +50 (SET_GCODE_OFFSET) | Kinematik-Mitte 50 hinter Bettmitte |
| Türme | A 210° / B 330° / C 90°, MOTOR0–2 (PF13/PF12/PF14, PG0/PG1/PF15, PF11/PG3/PG5), Endschalter oben PG6/PG9/PG10 | Octopus Pro, E-Plan 1 |
| Antrieb | CL57T 3200 Pulse/U → microsteps 16, rotation_distance 66 (AT3 22 Z), step_pulse 5 µs | v15 |
| Tempo | max_velocity 1000, max_accel 12 000 (Start = Twin); `D5X_TEMPO STUFE=voll` → 20 000, gesperrt bis Input-Shaper gemessen | D2/D5, CAD_AUSWAHL |
| Kopf | Kalico-Modul `[indx]` (INDX-Toolboard SAME51, USB), `[extruder] sensor_type: indx`, TMC2240 | Kalico-Doku INDX |
| Bett | 2 Zonen über SSR: `heater_bed` (PA1/PF3) + `heater_generic bed_zone2` (PA3/PF4), M140/M190 setzen beide | elek15 |
| Kammer | `heater_generic chamber` (PB10/PF5, watermark), M141/M191 auf 55 °C begrenzt, Dock-Fühler PF6: > 55 °C Heizung aus, > 60 °C Pause | elek15 (Grenze Dockholm 55 °C) |
| Lüfter/Licht | CPAP = `[fan]` PA8; Motorlüfter A/B/C + Schranklüfter als `temperature_fan`; Licht 3 Kanäle PWM; Klappenservo PB6 | elek15 |
| Input Shaping | USB-ADXL345 (RP2040) am Kopf, `[resonance_tester]` Punkt 0/50/150 | – |
| E-Plan 2 | Treiberplätze MOTOR3–7 frei (Test prüft das) | D1 |

## Wichtig beim ersten Start
- **Delta fällt ohne Motorstrom:** kein `M84` im Leerlauf/Druckende (eingebaut). Bei Shutdown/Not-Halt rutscht der Effektor trotzdem – siehe OFFENE_ANNAHMEN (Bremse / ENA nicht anschließen).
- Über z ≈ 531 erlaubt Klipper nur r ≤ 230: Docks (z 520) und Station (z 515) liegen darunter.
- Kein Bett-Taster: `DELTA_CALIBRATE METHOD=manual` (Papier-Test).
- `INDX_CALIBRATE` + `SAVE_CONFIG` vor dem ersten Heizen (sonst heizt der Kopf nicht).
- Platzhalter mit `BITTE-EINTRAGEN`: Serien-IDs von Octopus Pro, INDX, aux-RP2040, ADXL.

## Annahmen
- Octopus Pro V1.1 mit STM32H723; Pins nach BTT-Belegung. Polarität ENA/DIR/Endschalter am Gerät prüfen.
- 4 Fühler mehr als der Octopus Pro hat (Motoren A/B/C, Schrank) → kleine RP2040-Platine `aux` (nicht bestellt, in OFFENE_ANNAHMEN).
- CPAP-Gebläse ist die Bauteilkühlung (PWM an FAN0); INDX-Thermomodell nutzt diesen Lüfter.
- Greifen/Lösen des INDX im Dock bleibt Platzhalter (`_INDX_GRAB/_INDX_RELEASE`): Kalico beschreibt Heizung/Extruder, nicht die Verriegelung.
- Lichtschranke (Reinigungsstation) auf PG15 vorgesehen, Lage der Station noch offen.
