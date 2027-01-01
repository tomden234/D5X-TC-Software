# Druckerprofil DTC (AP1)

Hersteller-Bündel `D5X` in Orcas Profilordner: `resources/profiles/D5X.json` (Index) und
`resources/profiles/D5X/`. Orca lädt Hersteller nur aus `resources/profiles/` (AP0-F2, Variante A).
Das Profil ist **reine Daten**: Es ist auch mit `D5X_ENABLE=OFF` im Programm sichtbar.

Stand: 3-Achs-Betrieb mit ebenem Bett. Kippen (Hexapod-Kopf, 3-PRS-Bett) kommt mit AP7/AP8.

## 1. Dateien

| Datei | Inhalt |
| --- | --- |
| `D5X.json` | Index: Name `D5X`, Version `01.00.01.00` (AP11), Listen aller Profile (von `orca_profile_tool.py update-index` erzeugt) |
| `D5X/machine/DTC.json` | Druckermodell `DTC` (Bettmodell, Textur, Standardmaterialien) |
| `D5X/machine/fdm_machine_d5x_common.json` | Basis: Klipper, Delta, Toolchanger, G-Code-Makros, Rückzug, Maschinengrenzen (je 8 Werkzeuge) |
| `D5X/machine/DTC 0.4 nozzle.json` | Drucker: 8 × 0,4-mm-Düse, Bett Ø 420 als 72-Punkte-Kreis, Höhe 500 |
| `D5X/machine/DTC Mixed nozzles.json` | AP11: derselbe Drucker mit Beispielbestückung T0–T5 0,4 mm, T6 1,0 mm (grobe Füllung), T7 0,2 mm (Schrift); Schichthöhen je Werkzeug 20 %/75 % der Düse (`docs/d5x/MEHRDUESEN.md`) |
| `D5X/process/fdm_process_d5x_common.json` | Basis-Prozess (Orca-Klipper-Standardwerte, kein Prime-Tower) |
| `D5X/process/0.12mm Fine @DTC.json`, `0.20mm Standard @DTC.json`, `0.28mm Extra Draft @DTC.json` | Prozesse |
| `D5X/process/0.20mm Mixed Infill @DTC.json`, `0.12mm Mixed Detail @DTC.json` | AP11, nur für „DTC Mixed nozzles“: Füllung mit T6, über 0,6 mm kombiniert (3 × 0,20 bzw. 5 × 0,12 mm); Schrift mit T7 nur im 0,12-mm-Profil |
| `D5X/filament/Generic {PLA,PETG,ABS,ASA,PA-CF} @DTC.json` | Filamente, erben von Orcas `Generic … @System`; passen zu beiden Druckern (seit AP11) |
| `D5X/d5x_tc_buildplate_model.stl` | Bettplatte Ø 440 (Darstellung) |
| `D5X/d5x_tc_buildplate_texture.svg` | Textur: Rand der Druckfläche Ø 420, Ringe 100/200/300, Mitte, Türme A/B/C, Schriftzug |
| `D5X/DTC_cover.png` | Bild in der Druckerauswahl (240 × 240, schematisch aus I1) |

Erzeugt aus I1 (`resources/d5x/machine/d5x_machine.json`) von `src/d5x/tools/make_profile_assets.py`:
`printable_area`, `printable_height`, STL, SVG, Cover. Nach einer I1-Änderung:
```
python src/d5x/tools/make_profile_assets.py          # neu erzeugen
python src/d5x/tools/make_profile_assets.py --check  # nur prüfen
```

## 2. Werte und Herkunft

| Einstellung | Wert | Herkunft |
| --- | --- | --- |
| `printable_area` | Kreis Ø 420, 72 Punkte, Ursprung Bettmitte, gegen den Uhrzeigersinn | I1 `build_volume.diameter`; Punkte exakt wie Orcas Kreis-Dialog (`BedShapePanel`), damit `BuildVolume` „Circle“ erkennt |
| `printable_height` | 500 | I1 `build_volume.height` |
| `printer_structure` | `delta` | Orca-Option (nur Information, ohne Wirkung) |
| `gcode_flavor` | `klipper` | KONTEXT |
| Werkzeuge | 8 (`nozzle_diameter` 8 × 0,4) | I1 `tools`, AP1-Auftrag |
| `extruder_offset` | 8 × `0x0` | I1 (`assumed: true`), Kalibrierung in AP2 |
| `single_extruder_multi_material` | `0` | echter Werkzeugwechsler (ORCA_ANALYSE) |
| Start/Ende/Wechsel/Pause | `PRINT_START …`, `PRINT_END`, `T{next_extruder}`, `PAUSE` | AP1-Auftrag, siehe `KLIPPER_MAKROS.md` |
| Kammer | `PRINT_START CHAMBER_TEMP={min(…, 55)}`; ABS/ASA/PA-CF 50 °C, PLA/PETG 0 | I1 `chamber.temperature_max` = 55 (INDX 60 °C Umgebung, R1-F7); 50 °C = Untergrenze in Orcas Materialtabelle (`MaterialType.cpp`) |
| Bett | `PRINT_START BED_TEMP={min(…, 120)}`; Filamentwerte aus Orca-Generic (55–105 °C) | KONTEXT (Bett bis 120 °C) |
| Prime-Tower | aus (`enable_prime_tower = 0`, `purge_in_prime_tower = 0`) | R1 Abschnitt 6 |
| `machine_tool_change_time` | 35 s | gemessen in der Klipper-Simulation (35,8 s je warmem Wechsel mit `D5X_PRIME_STATION` und Rückfahrt), nur Zeitschätzung; am echten Drucker nachmessen (Druckereinstellung „Werkzeugwechselzeit“) |
| `extruder_clearance_height_to_rod/lid` | 3 mm | DT1: INDX-Körper 3,2–3,8 mm über der Düse → „Nacheinander drucken“ nur für sehr flache Teile (streng = sicher) |
| `nozzle_type` | `brass` (alle 8) | AP1-F4: Messing (ANTWORTEN.md §10); Orca warnt damit bei abrasiven Filamenten wie PA-CF |
| Rückzug | 0,8 mm, 30 mm/s, Z-Hub 0,4 (Slope), beim Wechsel 0 | Orca-Klipper-Standard; Wechsel-Rückzug 0 wie Prusa INDX |
| Maschinengrenzen | XY 1000 mm/s, Beschl. 12 000 mm/s² (Twin-Motorprüfung, Tom 2026-12-03), Eckengeschwindigkeit 8 mm/s, Z 200 mm/s | I1 `dynamics.planner` (seit 2026-12-03, Tom P2; **angenommen**), geschrieben von `update_machine.py`; maßgeblich ist Klipper `printer.cfg` |
| Tempo | Leerfahrt 1000 mm/s; Innenwand und Füllung 450 mm/s, Außenwand 300, Oberfläche 250, erste Schicht 60; Beschl. 6000 (Außenwand und Oberfläche 3000, Leerfahrt 10 000) | aus I1 `printing`: Orca bremst jede Linie auf `filament_max_volumetric_speed` (PLA 28, PETG 20, ABS 24, ASA 22, PA-CF 14 mm³/s, INDX höchstens 40), also **Drucken nach Materialfluss** |
| Prozesswerte | Linienbreiten wie Orca `fdm_process_klipper_common`/`fdm_process_common` (Custom-Bündel); Geschwindigkeiten und Beschleunigungen siehe „Tempo“ | Orca-Standard, Tempo aus I1 |
| `host_type` | `moonraker`, Adresse leer | Anbindung in AP2 |

## 3. Prüfen
```
python src/d5x/tools/update_machine.py --check          # Profil passt zu I1 (ohne --check: neu schreiben)
python -m pytest -p no:cacheprovider tests/d5x            # eigene Tests (I1, Kreis, 8 Werkzeuge, Makros, Grenzen …)
python scripts/orca_profile_tool.py check --vendor D5X    # Orcas Profilprüfung (wie die Orca-CI)
python src/d5x/tests/check_off_identical.py v2.5.3        # Orca-Code mit D5X_ENABLE=OFF unverändert
```
Nicht ohne Build möglich: Orcas `OrcaSlicer_profile_validator` (lädt und slict jedes Profil)
und ein echter Testdruck-G-Code. Anleitung für den Build-Test: `ERGEBNIS.md` von AP1.
