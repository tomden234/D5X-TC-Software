# D5X-TC in Kalico (Fork "D5X-Klipper", Arbeitspaket AP9)

Stand 2026-12-02, Basis Kalico `main` @ `122c70c8c04bed1c97f316b76650bdfdc192b7ab`.

Dieser Fork ergänzt Kalico um die Kinematik des D5X-TC (Hexapod-Delta mit 6 Wagen,
3-PRS-Kippbett) und den G-Code-Dialekt I3 v0.1. Der Drucker existiert noch nicht;
alles ist gegen den Digital Twin (`d5x_twin`) und im Kalico-Host-Simulator
(Batch-Modus) getestet.

## Lizenz (R1-F4)
- Neue Dateien: AGPL-3.0-or-later (Kopfzeile `SPDX-License-Identifier`).
- Geänderte Kalico-Dateien bleiben GPL-3.0 (Kalico/Klipper), Änderungen sind mit
  `D5X:` markiert.

## Neue Dateien (AGPL-3.0)
| Datei | Inhalt |
| --- | --- |
| `klippy/chelper/kin_d5x.c` | C-Kinematik: Wagen- und Schlitten-Stepper (itersolve), Kopf-IK/FK, Bett-IK (geschlossen) und FK, Posen- und Segmentprüfung (Grenzen wie Twin-Reason-Codes), Kopf-Hülle gegen Bettebene |
| `klippy/kinematics/d5x.py` | Klipper-Kinematik `d5x`: Konfiguration, Grenzen, Geschwindigkeitsbegrenzung, Referenzfahrt Kopf + Bett, Zusatzachsen A/B/P/Q |
| `klippy/kinematics/d5x_geometry.py` | Geometrie (I1-Standardwerte), Wrapper der C-Funktionen (ohne Klipper-Importe, auch für Tests) |
| `klippy/extras/d5x_kinematics.py` | I3-Befehle (`D5X_TILT`, `D5X_PARK_BED`, `D5X_POSE_CHECK`, `D5X_DRY_RUN`, `D5X_SET_TOOL`, `D5X_STATUS`, `D5X_DUMP_TRAPQ`), F-Semantik (relativ zum Bett), Trockenlauf, Kammergrenze 55 °C, Statusobjekt `d5x_kinematics` |
| `config/d5x/printer.cfg`, `config/d5x/d5x_macros.cfg`, `config/d5x/head_hull_v12.json` | Beispielkonfiguration, Makros (PRINT_START, T0–T7, Prime-Station), Kopf-Hülle aus CAD |
| `scripts/d5x/*.py` | Testbahn-Generator (Twin), Simulator-Lauf mit Schrittrekonstruktion, Vergleich mit dem Twin, Hüllen-Generator |
| `test/d5x/*` | Tests C-Kinematik gegen Twin (Windows/Linux), I3-Testdateien |
| `test/klippy/d5x.cfg`, `test/klippy/d5x.test` | Simulator-Test im Kalico-Testformat |

## Geänderte Kalico-Dateien (GPL-3.0, markiert `D5X:`)
| Datei | Änderung |
| --- | --- |
| `klippy/chelper/trapq.h`, `trapq.c` | `struct coord` mit 7 Achsen (x, y, z, a, b, i, j); `trapq_append_axes()`, `trapq_set_position_axes()`; `pull_move` mit Zusatzachsen. `trapq_append()`/`trapq_set_position()` unverändert im Verhalten (Zusatzachsen 0) |
| `klippy/chelper/itersolve.h`, `itersolve.c` | Aktiv-Flags `AF_A/AF_B/AF_I/AF_J`, `itersolve_*_from_axes()` |
| `klippy/chelper/__init__.py` | `kin_d5x.c` übersetzen, cdefs |
| `klippy/toolhead.py` | optionale Kinematik-Haken `calc_trapq_pose()`, `calc_trapq_position()`, `calc_sync_move_d()` (Bewegungen nur in Winkeln); `toolhead.position` meldet Zusatzachsen; **AP10:** Haken `calc_move_length()` (Planungslänge einer Bewegung = Weg der Düse relativ zum Bett, Richtung für den Eckwinkel im Bettsystem; `Move.junction_r`) |
| `klippy/stepper.py` | `MCU_stepper.set_position_axes()`, `calc_position_from_axes()` |

Alle anderen Kinematiken verhalten sich wie vorher (Kalico-Testsuite im Simulator:
gleiche Ergebnisse wie die Basis, siehe ERGEBNIS AP9).

## AP10: dynamisches Kippen (Look-ahead über die gekoppelten Achsen)
Stand 2026-12-03, Branch `ap10-dynamisch` (Basis `ap9-kinematik` @ `6bc9fd12`).

- **Planung entlang der Bahn relativ zum Bett** (`kinematics/d5x.py: calc_move_length`, Toolhead-Haken
  `kin_move_length`): I3 legt fest, dass `F` die Düsengeschwindigkeit relativ zum Bett ist. AP9 hat dafür
  F in eine Weltgeschwindigkeit umgerechnet, das Trapezprofil lief aber über den Weltweg. Seit AP10 ist die
  Länge einer Bewegung `move_d` = Weg relativ zum Bett (L_rel); X/Y/Z (Welt) und A/B/i/j werden weiter
  linear im selben Parameter interpoliert (trapq unverändert). Folgen:
  - Geschwindigkeit relativ zum Teil ist an den Übergängen stetig (Look-ahead), auch wenn das Bett dreht;
  - **Extrusion relativ zum Bett**: `E` pro mm (`axes_r[3]`), Pressure Advance (Extruder-trapq mit
    `start_v·axes_r[3]` …), `instantaneous_corner_velocity` und die Prüfung `max_extrude_cross_section`
    beziehen sich auf den Weg auf dem Teil. Mit der AP9-Semantik sprang die Extrusionsrate an jedem Übergang
    mit dem Verhältnis Weltweg/Bettweg, und eine Bewegung mit sehr kleinem Weltweg (Bett dreht unter der
    Düse) brach mit „Move exceeds maximum extrusion“ ab;
  - Eckwinkel (Junction Deviation) aus den Richtungen im Bettsystem;
  - die Weltgeschwindigkeit der Düse bleibt durch `max_velocity`/`max_accel` begrenzt (`check_move`:
    Verhältnis Weltweg/Bettweg), Winkel-, Schlitten-, Wagen- und z-Grenzen wie in AP9 (Verhältnisse zu `move_d`);
  - Bewegungen ohne Weg relativ zum Bett (Bett kippt um die Düsenspitze) haben wie bisher eine virtuelle
    Länge in Grad, dann gelten nur die Kippgrenzen (AP9-F4).
- `extras/d5x_kinematics.py`: die F-Umrechnung `_world_speed` wird nur noch ohne `calc_move_length` benutzt.
- **Verlangsamung vor Grenzen**: Klippers Look-ahead (Rückwärts-/Vorwärtsdurchlauf, verzögertes Abarbeiten)
  bremst vor Bewegungen, deren Kippanteil die Geschwindigkeit oder Beschleunigung begrenzt (`check_move`:
  Kipprate/-beschleunigung skaliert wie z bei Klipper); der Sprung der Winkelrate an Übergängen ist durch
  `angular_corner_velocity` begrenzt (AP9). Tests: `test/d5x/test_ap10_lookahead.py`.
- `scripts/d5x/plan_i3.py`: plant eine I3-Datei mit Kalicos `Move`/`LookAheadQueue` (wie `ToolHead.move`,
  inkl. verzögertem Abarbeiten), den D5X-Prüfungen, den Extruderregeln und `SET_VELOCITY_LIMIT`, Ausgabe
  der geplanten Bewegungen (trapq-Inhalt) für die Twin-Auswertung des Slicers (`--ap9` = alte Semantik).

## Wechsel auf neuere Kalico/Klipper-Stände
Die Kernänderung ist klein (≈ 240 Zeilen in den 7 Dateien oben, AP10: + ≈ 20 Zeilen in `toolhead.py`). Beim Rebase auf einen
neuen Kalico-Stand: die Dateien der zweiten Tabelle prüfen; `trapq_append` darf nur
aus dem Toolhead mit dem Toolhead-trapq aufgerufen werden, sonst gehen die Zusatzachsen
verloren (aktuell erfüllt).

## Tests
```bash
# Linux (VM): Kalico-Simulator, Wörterbuch atmega2560 (test/configs/atmega2560.config)
DICTDIR=~/dict pytest test/klippy/d5x.test
python scripts/d5x/run_sim.py test/d5x/i3_testpath.gcode ~/dict/atmega2560.dict out/
# Bettschlitten > 268 s still (32-Bit-MCU-Takt, Rekonstruktion des Fernschritts)
python scripts/d5x/run_sim.py test/d5x/sim_idle_bed.gcode ~/dict/atmega2560.dict out/
# Windows oder Linux: C-Kinematik gegen den Twin (gcc, cffi, numpy, d5x_twin)
python -m pytest test/d5x -p no:cacheprovider --noconftest
# AP10: I3-Datei mit dem Kalico-Look-ahead planen (Windows/Linux, venv mit jinja2/greenlet/cffi)
python scripts/d5x/plan_i3.py teil.gcode teil_plan.json      # --ap9: alte Semantik zum Vergleich
python scripts/d5x/compare_sim.py out/i3_testpath --plot vergleich.png
# Läufe mit einem Firmware-Stand bis 6bc9fd12 (jedes set_position setzte das Schrittraster neu an):
python scripts/d5x/compare_sim.py out/i3_testpath --reanchor-all
```
