# DTC in Kalico (Fork "D5X-Klipper", Arbeitspaket AP9)

Stand 2026-12-02, Basis Kalico `main` @ `122c70c8c04bed1c97f316b76650bdfdc192b7ab`.

Dieser Fork ergänzt Kalico um die Kinematik des DTC (Hexapod-Delta mit 6 Wagen,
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
| `klippy/extras/d5x_sicherheit.py`, `config/d5x/d5x_sicherheit.cfg`, `deploy/d5x/ui/sicherheit.js`, `deploy/d5x/ui/pdf.js` | Sicherheitstest: 7 Tests mit Messwerten, Blatt als PDF (Seite „Sicherheitstest“). Messungen und Grenzen: `test/d5x/messung_sicherheit_2312` |
| `config/d5x/d5x_abnahme.cfg`, `deploy/d5x/ui/abnahme.js`, `deploy/d5x/messkoerper.py` | Abnahmeprotokoll: Messkörper (STEP, 3MF), Werte eintippen, 50 Wechsel am Stück, Blatt als PDF (Seite „Abnahme“). Prüfung und Grenzen: `test/d5x/messung_abnahme_2312/` |
| `test/d5x/*` | Tests C-Kinematik gegen Twin (Windows/Linux), I3-Testdateien |
| `test/klippy/d5x.cfg`, `test/klippy/d5x.test` | Simulator-Test im Kalico-Testformat |

## Geänderte Kalico-Dateien (GPL-3.0, markiert `D5X:`)
| Datei | Änderung |
| --- | --- |
| `klippy/chelper/trapq.h`, `trapq.c` | `struct coord` mit 7 Achsen (x, y, z, a, b, i, j); `trapq_append_axes()`, `trapq_set_position_axes()`; `pull_move` mit Zusatzachsen. `trapq_append()`/`trapq_set_position()` unverändert im Verhalten (Zusatzachsen 0) |
| `klippy/chelper/itersolve.h`, `itersolve.c` | Aktiv-Flags `AF_A/AF_B/AF_I/AF_J`, `itersolve_*_from_axes()` |
| `klippy/chelper/__init__.py` | `kin_d5x.c` übersetzen, cdefs |
| `klippy/toolhead.py` | optionale Kinematik-Haken `calc_trapq_pose()`, `calc_trapq_position()`, `calc_sync_move_d()` (Bewegungen nur in Winkeln); `toolhead.position` meldet Zusatzachsen |
| `klippy/stepper.py` | `MCU_stepper.set_position_axes()`, `calc_position_from_axes()` |

Alle anderen Kinematiken verhalten sich wie vorher (Kalico-Testsuite im Simulator:
gleiche Ergebnisse wie die Basis, siehe ERGEBNIS AP9).

## Wechsel auf neuere Kalico/Klipper-Stände
Die Kernänderung ist klein (≈ 240 Zeilen in den 7 Dateien oben). Beim Rebase auf einen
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
python scripts/d5x/compare_sim.py out/i3_testpath --plot vergleich.png
# Läufe mit einem Firmware-Stand bis 6bc9fd12 (jedes set_position setzte das Schrittraster neu an):
python scripts/d5x/compare_sim.py out/i3_testpath --reanchor-all
```

## CAD V15 (2026-12-05, Branch `delta-v15`)
- Kopf: 3 Wagen/Motoren (je Turm ein Wagen mit paralleler Armpaar), Option `carriage_count: 3` (Standard) mit `[stepper_a]`, `[stepper_b]`, `[stepper_c]`. `carriage_count: 6` bleibt für das alte v12-Layout (`stepper_a1`..`c2`). Mit 3 Wagen ist `head_tilt_enabled: False` Pflicht.
- Neue Option `towers_center` (x, y): Turmkreis um 0, -20 verschoben. Standardwerte in `d5x_geometry.py` sind jetzt V15 (aus dem Twin, `d5x_soak/firmware`): Arm 540, Gelenkebene 191, Radius 280, Gelenkkegel 57 Grad, Wagenhub 455..1266, Kopfhülle `head_hull_v15.json`.
- Beispiel: `config/d5x/printer_v15.cfg` (max_accel 18000, Endschalter 1262). Die v12-Beispiele tragen `carriage_count: 6`.
- Tests: `test/d5x/test_v15_geometry.py`; die Twin-Vergleiche der alten Tests laufen mit `v12_params.py` gegen die archivierte v12-Kippmaschine.
