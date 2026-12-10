# Einspielen am Laptop – Teil 2 aus der Cloud (2.1–2.5), unverändert. Gesamtliste: EINSPIELEN_AM_LAPTOP.md
Reihenfolge von oben nach unten. „VM“ = Linux-VM mit Kalico (Klipper-Thread). Was eine Installation oder einen Download braucht, ist mit **[Ja nötig]** markiert. Ohne Toms Ja wird es nicht gemacht.

## 0. Ablage holen
1. Ordner `Übergabe fable/JETZT/ergebnisse/` auf den Laptop kopieren. Zusammenführen mit `klipper-konzept/` (Laptop-Stand hat Vorrang, die neuen `d5x_*`-Dateien gibt es dort noch nicht).
2. Tests in der Projekt-Umgebung: `pip install pytest jinja2 numpy pillow pyserial`. Dann im Ordner `ergebnisse/`: `python3 -m pytest -q tests` → erwartet **65 passed** (62 aus der Cloud + 3 aus dem Abgleich).

## 1. Kalico in der VM (2.1, 2.2, 2.3, 2.5)
| Datei | Ziel in der VM |
|---|---|
| `klipper/extras/d5x_ace.py`, `d5x_ace_mock.py`, `d5x_duesen_xy.py`, `d5x_eddy_xy.py`, `d5x_filament_wechsel.py`, `d5x_fehlererkennung.py`, Ordner `d5x_multiace/` | `~/klipper/klippy/extras/` (Kalico-Checkout; Alternative: `klippy/plugins/`) |
| `klipper/printer.cfg`, `macros.cfg`, `d5x_*.cfg` | `~/printer_data/config/` |
| `moonraker/d5x_komfort.py`, `moonraker/d5x_fehler.py` | `~/moonraker/moonraker/components/` |
| `klipper/moonraker_d5x.conf` | `~/printer_data/config/`, in `moonraker.conf` `[include moonraker_d5x.conf]` |

3. **[Ja nötig]** `tools_calibrate` aus klipper-toolchanger (GPL-3) nach `klippy/extras/` (für `NOZZLE_XY_CHECK`). Ohne das: in `printer.cfg` die Zeile `[include d5x_duesen_xy.cfg]` auskommentieren.
4. VM ohne Hardware: in `d5x_ace.cfg` `backend: mock` lassen.
   - `printer.cfg` erst im Batch-Modus prüfen: `~/klippy-env/bin/python ~/klipper/klippy/klippy.py ~/printer_data/config/printer.cfg -i test.gcode -o /dev/null -d out/klipper.dict` (je MCU ein `-d name=datei.dict`).
   - Danach mit Simulator-MCU starten, so wie im Klipper-Thread schon eingerichtet.
5. Prüfen in der VM:
   - `G28`, `NOZZLE_XY_CHECK CALIBRATE=1` (Testplan `duesen-xy/TESTPLAN.md`).
   - `PRINT_START BED=60 EXTRUDER=220 TOOL=0 TOOLS=0,3`, dann `T3`, `D5X_ACE_TEST_RUNOUT` (Ersatzkopf bzw. Pause + Park + nach 2 min alles runter), `RESUME`.
   - `D5X_NOCHMAL`, `D5X_VORHEIZEN AT=06:30`, `D5X_FILAMENT_WECHSEL_DIALOG HEAD=2` (Mainsail-Dialoge).
   - `D5X_ERROR_DETECT_MODE MODE=pause_2cam`, Bewertungen von Hand: `D5X_ERROR_SCORE CAM=K1 SCORE=0.9` und `D5X_ERROR_SCORE CAM=K2 SCORE=0.9` je 3× (nach 2 min Startzeit) → Pause.
6. Slicer-Startcode (Orca/Druckerzentrale) eintragen:
   `PRINT_START BED=[bed_temperature_initial_layer_single] CHAMBER=[chamber_temperature] EXTRUDER=[nozzle_temperature_initial_layer] TOOL=[initial_tool] TOOLS=<benutzte Werkzeuge>`, Endcode `PRINT_END`. Sperrfläche vorn (Filamentweg) bleibt im Slicer.

## 2. Twin (2.2, F5)
7. Twin: Bewegung ist schon im Twin-Patch (siehe EINSPIELEN_AM_LAPTOP.md A); offen nur Station sichtbar + Messwert-Anzeige (EINBAU_TWIN.md Schritt 2/4).

## 3. Slicer-Druckerzentrale / Touch (2.3)
8. Ankreuzseite auswerten: https://claude.ai/artifact/GpywEFPVQWgUowX4XBC5hP. Die gewählten Entwürfe A, B und C einbauen. Die Endpunkte stehen in `ERGEBNIS_2.3.md` (`/server/d5x/...`, Status `printer.d5x_filament_wechsel`).

## 4. Fehlererkennung (2.4)
9. Daten: Twin-Renderbilder (vorhanden) und freie Datensätze (**Download erlaubt**, J), sortiert nach Klasse.
10. `python3 fehlererkennung/train_cpu.py train daten modell.npz` (CPU, nice 19) oder heutiges Modell nehmen. Danach `score …` und `python3 fehlererkennung/auswertung.py --csv bewertungen.csv --json ergebnis.json`. Die besten Schwellen in `d5x_fehlererkennung.cfg` eintragen.
11. **[Ja nötig]** Obico-ML-API (Docker) auf Mini-PC/VM für den Live-Betrieb (`[d5x_fehler] backend: obico`).

## 5. Am Gerät (später, Inbetriebnahme)
12. Serien-IDs (`BITTE-EINTRAGEN`) in `printer.cfg`. INDX: Kalico-Firmware flashen (`bondtech_indx_usb.config`), dann `INDX_CALIBRATE` + `SAVE_CONFIG`.
13. Polarität ENA/DIR/Endschalter der CL57T prüfen. Effektor gegen Herunterfallen sichern (siehe OFFENE_ANNAHMEN).
14. `DELTA_CALIBRATE METHOD=manual`, dann `SHAPER_CALIBRATE` (ADXL am Kopf) + `SAVE_CONFIG`, dann `D5X_TEMPO STUFE=voll` (20 000 mm/s²).
15. ntfy-Thema in `moonraker_d5x.conf` setzen (`ntfy_topic`), Spoolman-URL eintragen.
16. Eddy-Spule: nur Entwurf, **nicht bestellt** (`duesen-xy/BESTELLUNG_ENTWURF.md`).
