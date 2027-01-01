# Klipper-Makros des DTC-Druckerprofils (Slicer → Firmware)

Stand: AP1 (2026-12-02). Das Druckerprofil `resources/profiles/D5X/` enthält **keine Bewegungen**:
Start, Ende, Werkzeugwechsel und Pause sind reine Makroaufrufe. Die Makros selbst schreiben
**AP9** (Firmware, Kalico/Klipper) und **AP2** (Anteach-Assistent, Druckerzentrale). Diese Datei
ist der Vertrag zwischen beiden Seiten; Änderungen an Namen oder Parametern immer hier und im
Profil gleichzeitig (Test: `tests/d5x/test_profiles.py`).

Das Profil ist ein **3-Achs-Profil mit ebenem Bett**. Es kippt weder Bett noch Kopf; Kipp-Befehle
kommen erst mit AP7/AP8 (Schnittstelle I3).

## 1. Übersicht

| Makro | Aufgerufen aus (Profil-Option) | Wann | Parameter |
| --- | --- | --- | --- |
| `PRINT_START` | `machine_start_gcode` | einmal vor der ersten Schicht | `BED_TEMP`, `CHAMBER_TEMP`, `TOOL`, `TOOL_TEMP`, `T0_TEMP` … `T7_TEMP`, `PRINT_MIN`, `PRINT_MAX` |
| `T0` … `T7` | `change_filament_gcode` (Zeile `T{next_extruder}`) | bei jedem Werkzeugwechsel **und** bei der ersten Werkzeugwahl direkt nach `PRINT_START` | keine |
| `PRINT_END` | `machine_end_gcode` | einmal nach der letzten Schicht | keine |
| `PAUSE` | `machine_pause_gcode` | bei einer in Orca gesetzten Pause | keine (Klipper `[pause_resume]`) |
| `SET_PRINT_STATS_INFO` | Start (`TOTAL_LAYER`) und `layer_change_gcode` (`CURRENT_LAYER`) | Start, jede Schicht | eingebauter Klipper-Befehl, **kein** Makro nötig |

`SELECT_TOOL` wird nicht benutzt: Orca erkennt eine eigene Werkzeugwahl nur an einer Zeile, die
mit `T<n>` beginnt (`GCode.cpp`, `custom_gcode_changes_tool`). Steht sie im Wechsel-G-Code, hängt
Orca kein zweites `T<n>` an. Deshalb ruft das Profil direkt `T0` … `T7` auf.

## 2. `PRINT_START`

Erzeugte Zeile (Vorlage im Profil, Werte setzt Orca beim Slicen ein):

```
SET_PRINT_STATS_INFO TOTAL_LAYER={total_layer_count}
PRINT_START BED_TEMP={min(bed_temperature_initial_layer_single, 120)} CHAMBER_TEMP={min(overall_chamber_temperature, 55)} TOOL={initial_tool} TOOL_TEMP={first_layer_temperature[initial_tool]}{if is_extruder_used[0]} T0_TEMP={first_layer_temperature[0]}{endif} … {if is_extruder_used[7]} T7_TEMP={first_layer_temperature[7]}{endif} PRINT_MIN={first_layer_print_min[0]},{first_layer_print_min[1]} PRINT_MAX={first_layer_print_max[0]},{first_layer_print_max[1]}
```

Beispiel (Werte von Hand eingesetzt, nicht mit Orca erzeugt – kein Build möglich): PLA auf T0, PETG auf T3:

```
SET_PRINT_STATS_INFO TOTAL_LAYER=250
PRINT_START BED_TEMP=55 CHAMBER_TEMP=0 TOOL=0 TOOL_TEMP=220 T0_TEMP=220 T3_TEMP=255 PRINT_MIN=-40.5,-35.2 PRINT_MAX=40.5,35.2
```

| Parameter | Einheit | Quelle im Slicer | Grenze im Profil | Bedeutung für das Makro |
| --- | --- | --- | --- | --- |
| `BED_TEMP` | °C, ganzzahlig | `hot_plate_temp_initial_layer` des ersten Werkzeugs (Orca `bed_temperature_initial_layer_single`, Regel `bed_temperature_formula` = Standard „by_first_filament“) | `min(…, 120)` | Bett heizen und warten. 120 °C = Bettgrenze laut KONTEXT. |
| `CHAMBER_TEMP` | °C, ganzzahlig | höchste `chamber_temperature` aller benutzten Filamente (Orca `overall_chamber_temperature`) | `min(…, 55)` = I1 `chamber.temperature_max` | Kammer heizen (0 = nicht heizen). 55 °C wegen INDX-Grenze 60 °C Umgebung (R1-F7). Das Makro soll die Grenze **zusätzlich selbst** erzwingen und nicht endlos warten (Zeitlimit). |
| `CHAMBER_WAIT` | 0 oder 1 | 1, wenn `overall_chamber_temperature` mindestens 40 °C ist (ASA, ABS, PC, PA) | – | 1: vor der ersten Schicht warten, bis die Kammer warm und die Höhe ruhig ist. 0: nicht warten (PLA, PETG). Dieselbe Grenze steht in Klipper als `kammer_ab` in `d5x_warmstart.cfg`. |
| `BED_SOAK` | Minuten | 3 bei mindestens 40 °C Kammer, sonst 0 | – | So lange nach dem Aufheizen warten, bis die Bettplatte gleichmäßig warm ist. |
| `TOOL` | 0 … 7 | `initial_tool` | – | erstes Werkzeug. Das Makro darf es schon aufnehmen; das folgende `T<TOOL>` muss dann nichts mehr tun. |
| `TOOL_TEMP` | °C | `nozzle_temperature_initial_layer` des ersten Werkzeugs | – | Düsentemperatur erste Schicht für `TOOL`. |
| `T0_TEMP` … `T7_TEMP` | °C | `nozzle_temperature_initial_layer` je Werkzeug | – | **nur für benutzte Werkzeuge vorhanden.** Fehlt `Tn_TEMP`, wird Werkzeug n in diesem Druck nicht benutzt: nicht heizen, nicht kalibrieren, nicht primen. |
| `PRINT_MIN`, `PRINT_MAX` | mm, „X,Y“ | Rechteck um die erste Schicht (Bettkoordinaten, Ursprung Bettmitte) | – | z. B. adaptives Bettnetz. Nivellieren nur bei 0° Bettneigung (B11). |

Aufgaben (Soll für AP9/AP2, nicht Teil von AP1): Homing, Bett und Kammer heizen, Werkzeug-
und Dockprüfung, Bettnetz bei 0°, erstes Werkzeug holen, an der festen Prime-Station primen und
wischen, `G90`/`M83`-Zustand herstellen. Trockenlauf-Modus (keine Heizung, keine Extrusion) und
konservative Grenzen sind Pflicht (KONTEXT, Regel 7).

## 3. `T0` … `T7` (Werkzeugwechsel)

Erzeugter Wechsel-G-Code (Beispiel Wechsel T0 → T3 in Schicht 12):

```
; DTC tool change T0 -> T3, layer 12, Z 2.6
; Docking, pick-up, heating, priming and wiping at the fixed prime station are done by the Klipper
; macro of the new tool (AP9/AP2). No prime tower by default (R1).
T3
```

Was Orca **vor** dem Makro tut: eine normale Rückzugs-/Hubbewegung des alten Werkzeugs
(`retraction_length`, `z_hop`); der Werkzeugwechsel-Rückzug ist 0 (`retract_length_toolchange`),
wie im Prusa-INDX-Profil – Rückzug, Parken und Ausstoßen beim Wechsel macht das Makro.

Was das Makro tun soll (Soll für AP9/AP2):
1. Wenn das Werkzeug schon aktiv ist (z. B. erste Wahl nach `PRINT_START`): nichts tun.
2. Kopf auf 0° Neigung, Bett in sichere Lage (eben), sichere Höhe über dem Druck.
3. Altes Werkzeug ins Dock, neues aufnehmen (Dockpositionen aus Anteach/I1 `tools[].dock`).
4. Neues Werkzeug auf Solltemperatur bringen. Für die erste Schicht steht sie nur in
   `PRINT_START` (`Tn_TEMP`) – das Makro muss sie dort speichern (z. B. als Makro-Variable).
   Ab der zweiten Schicht sendet Orca `M104 S… T<n>` je Werkzeug, **aber nur, wenn sich die
   Temperatur gegenüber der ersten Schicht ändert** (`GCode.cpp`, Übergang 1./2. Schicht).
   Gilt also „letzter Wert aus `PRINT_START` oder `M104 … T<n>`“.
5. An der festen Prime-Station ausstoßen (~13 mg laut Prusa/Bondtech, R1) und am Silikonwischer abwischen.
6. Zur Position vor dem Wechsel zurückkehren (mindestens gleiche Z-Höhe); Orca fährt danach
   selbst zum nächsten Punkt und stellt Z wieder her. Zustand `G90`/`M83` erhalten.

Zeit je Wechsel im Profil: `machine_tool_change_time` = 35 s (nur für die Zeitschätzung;
in der Simulation gemessen: `T<n>`, `D5X_PRIME_STATION` und Rückfahrt; am echten Drucker nachmessen).

## 3a. `D5X_PRIME_STATION` (AP13)

Steht im Wechsel-G-Code direkt nach `T<n>`:

```
D5X_PRIME_STATION TOOL=3 TEMP=215 MM3=10.5 TYPE=PETG
```

`TOOL` Werkzeug im Kopf, `TEMP` Drucktemperatur in °C, `MM3` Prime-Menge (Filamentwert
`filament_minimal_purge_on_wipe_tower`), `TYPE` Material (Wischstriche, Bürste). Nutzt der Druck nur
ein Werkzeug, ruft Orca den Wechsel-G-Code nicht auf; dann steht der Aufruf am Ende des Start-G-Codes.
Klipper-Seite: `d5x_station.cfg` (AP13), das alte `_PRIME_STATION` aus AP9 ist dort abgeschaltet.

## 4. `PRINT_END` und `PAUSE`

- `PRINT_END`: Werkzeug ablegen, Kopf parken, alle Heizungen (Düsen, Bett, Kammer) aus, Lüfter
  nachlaufen lassen. Orca sendet danach keine eigenen Abschaltbefehle (Klipper-Flavor).
- `PAUSE`: Standard von Klipper (`[pause_resume]`); das D5X-Makro muss sicher parken
  (Bett eben, Kopf 0°) und beim `RESUME` dieselbe Werkzeugtemperatur wiederherstellen.

## 5. Was Orca sonst noch ausgibt (muss Klipper verstehen)

| Befehl | Wann | Klipper-Voraussetzung |
| --- | --- | --- |
| `G90`, `G21`, `M83`, `G92 E0` | Dateianfang, Schichtwechsel | Standard. `G21` ist in Klipper evtl. unbekannt → nur Hinweis „Unknown command“, kein Abbruch (in AP9 prüfen). |
| `G0`/`G1`/`G2`/`G3` | Druckbahnen | Standard (`G2`/`G3` nur mit `[gcode_arcs]`; im Profil aus: `enable_arc_fitting = disabled`). |
| `M104 S… T<n>`, `M109 S… T<n>` | Temperatur je Werkzeug (ab Schicht 2, nur bei Änderung) | Extruder-Objekte `extruder`, `extruder1` … `extruder7` = T0 … T7. Laut R1 wird ein INDX-Werkzeug erst nach dem Aufnehmen aufgeheizt (12–14 s inkl. Aufheizen); Klipper/INDX-Modul muss die Solltemperatur je Werkzeug merken, auch für abgelegte Werkzeuge. |
| `M140 S…` | Betttemperatur ab Schicht 2 | wird vom Profil **nicht** begrenzt (nur `PRINT_START` klemmt auf 120 °C) → `max_temp` von `[heater_bed]` in Klipper ist die eigentliche Grenze. Die D5X-Filamente liegen bei ≤ 100 °C (Test). |
| `M106 S…`, `M107` | Bauteillüfter | `[fan]` (Lüfter im INDX-Kopf) |
| `SET_VELOCITY_LIMIT ACCEL=…` | je Bahnart | Standard; Orca begrenzt auf die Profilgrenzen (5000 mm/s², Platzhalter) |
| `SET_PRESSURE_ADVANCE ADVANCE=…` | nur wenn im Filament aktiviert | gilt für das aktive Werkzeug |
| `EXCLUDE_OBJECT_DEFINE/START/END` | `exclude_object = 1` in allen Prozessen | `[exclude_object]` |
| `M73 P… R…` | Fortschritt | `[display_status]` (sonst nur Hinweis) |
| `; thumbnail begin …` | Vorschaubilder 48×48 und 300×300 | Moonraker/Mainsail lesen sie |

## 6. Was das Profil bewusst **nicht** tut
- keine Kipp- oder Achsbefehle (A/B, `G43.4`, …) – AP7/AP8, Schnittstelle I3;
- keine Moonraker-Adresse (nur `host_type = moonraker`, Adresse leer) – AP2;
- kein Prime-Tower (`enable_prime_tower = 0`); als Option einschaltbar für ebene Drucke mit
  stark fädenziehenden Materialien (R1, Abschnitt 6);
- keine Kammer-Steuerung über `M141`/`M191` (`activate_chamber_temp_control` bleibt aus);
  die Kammer regelt `PRINT_START` über `CHAMBER_TEMP`.
