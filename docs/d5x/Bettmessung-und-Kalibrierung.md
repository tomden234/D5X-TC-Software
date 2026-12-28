# Bettmessung und Maschinenkalibrierung mit dem Bondtech INDX

Stand 2026-12-06. Anlass: Toms Wunsch "Bett-Leveling kann das INDX-Modul selbst, braucht keine Sonde".

## 1. Was das INDX wirklich kann (belegt)

**Toms Aussage stimmt, mit einer Einschränkung: Das Bett wird nicht "kontaktlos" gemessen, sondern durch Aufsetzen der Düse. Die Sonde ist die Düse selbst; sie sitzt im INDX-Smart-Head als Kraftsensor (Wägezelle).**

| Aussage | Quelle |
| --- | --- |
| Der Smart Head hat eine eingebaute Wägezelle ("Nozzle sensor: Load cell, bi-directional"), sie erkennt Werkzeug- und Düsenkontakt. | Bondtech INDX Wiki (github.com/BondtechAB/INDX, README: "Technical Specifications", "Hardware") |
| Die Wägezelle ist die Z-Sonde des Druckers. In Klipper/Kalico steht dafür ein `[load_cell_probe]`-Abschnitt (ADS131M02 auf dem INDX-Board). Es gibt keinen Abstand Sonde-Düse, die Düse ist die Sonde. | INDX Wiki, "Required Klipper sections / Load cell probe" |
| `G28 Z` und das Bettnetz (Mesh) laufen über diese Sonde: ohne weitere Angabe wird das Netz mit der Wägezelle gemessen, ein Aufsetzen pro Messpunkt. | INDX Wiki, "Eddy current scanner (optional)": "Without `PROBE=` the mesh is probed with the load cell, one touch per point." |
| Z-Versatz aller Werkzeuge: `CAL_Z` setzt jedes Werkzeug automatisch mit der Wägezelle auf (Mediane, Konvergenzschleife, Werte relativ zu T0). Deshalb wird Z immer mit T0 referenziert. | INDX Wiki, "Z auto-calibration: CAL_Z" und "Homing order" |
| Kalico hat ein eigenes `[indx]`-Modul (Hotend/Temperatur) und `[load_cell_probe]` mit Zusatzoptionen für INDX (`pullback_distance` usw.). Mainline-Klipper kennt diese Optionen nicht. | Kalico-Doku "Bondtech INDX" (docs.kalico.gg/INDX.html), INDX Wiki |
| Optional (eigenes Produkt): INDX Eddy Current Scanner. Er misst das Netz schnell im Vorbeifahren, Z0 kommt weiter von der Wägezelle. | INDX Wiki, Bondtech-Produktseite |

Was **nicht** stimmt oder nur eingeschränkt: 
* "Bett-Leveling" im Sinn von Bett ausrichten (Gantry-Level/Z-Tilt) macht das INDX nicht, es liefert nur die Messung. Beim D5X V15 steht das Bett fest, ausgeglichen wird über das Netz.
* Die Wägezelle ist laut Wiki "ein verlässlicher Kontaktmelder, aber keine verlässliche Waage": Drift mit der Temperatur. Sie muss kalibriert werden (`CALIBRATE_LOAD_CELL`), und beim Messen sollen die Düsen kalt sein (die Induktionsheizung stört Eddy-Scanner und Messung).
* Das INDX ist laut Wiki für "open-platform XY-head" Drucker gebaut. Ein Delta-Kopf wie beim D5X ist nicht belegt; Klipper-seitig ist eine Sonde kinematikunabhängig, aber ob die Wägezelle bei der Kopfmasse und den Armen sauber auslöst, zeigt erst der Aufbau. Das ist offen.

Gelesen habe ich: INDX Wiki (README des Repos BondtechAB/INDX, komplett durchsucht), Kalico-Seite "Bondtech INDX", Bondtech-Produktseite des Scanners. Nur über Suchtreffer (Titel, Auszug) gesehen: Kalico "Load Cell", Klipper "Load Cell".

## 2. Was das für den D5X ändert

* Keine separate Sonde einplanen. `d5x_mesh.cfg` wird eingebunden, sobald `d5x_indx_probe.cfg` (neu, Werte aus dem Wiki-Beispiel, "assumed") aktiv ist. Der Sonden-Versatz ist 0, der `z_offset` ist nur die Durchbiegung unter der Auslösekraft (Wiki-Beispiel -0.15, am Aufbau abstimmen).
* Der Scanner bleibt eine spätere Option, falls das Netz mit Wägezelle (ein Aufsetzen pro Punkt, langsam) zu lange dauert.
* Das Netz wird bei kalter Düse gemessen: In `PRINT_START` kommt `M109` (Düse heizen) erst nach dem Netz. Das war schon so.

## 3. Neue Kalibrierung (Tom, 06.12.2026)

Reihenfolge:

1. **Oben** (Endschalter oben an den Türmen): Turm 1, Turm 2, Turm 3 jeweils einzeln antasten, dann alle drei zusammen (`G28`). Ergebnis: Abstand jedes Turms zur gemeinsamen Referenz und der Unterschied zwischen den Türmen (Grenze 0,15 mm, angenommen). "Oben kalibriert", wenn der Unterschied unter der Grenze liegt.
2. **Unten, Düse auf dem Bett**: T0 auf dem Kopf, Düse kalt, fünfmal in der Mitte aufsetzen, Median = Betthöhe = Z 0 (über den G-Code-Offset).
3. **Netz**: einmal in der Mitte aufsetzen, dann Netz messen, mit `zero_reference_position: 0, 0`. Das Netz hängt damit an dem Punkt, an dem die Düse das Bett berührt hat.

Befehle (ohne Ziffern im Namen, weil Klipper Namen an der ersten Ziffer abschneidet): `DX_CALIBRATE` (alles), `DX_CAL_TOP`, `DX_CAL_TOWER TOWER=1|2|3`, `DX_CAL_BED`, `DX_CAL_CENTER`, `DX_CAL_MESH`, `DX_CAL_STATUS`. Datei: `config/d5x/d5x_calibrate.cfg`. `PRINT_START` setzt vor dem Netz einmal in der Mitte auf (`DX_CAL_CENTER`).

Einzelner Turm: Klipper kennt keine Referenzfahrt für einen einzelnen Wagen. Das Makro fährt den Wagen mit `FORCE_MOVE` 3 mm nach unten und in 0,2-mm-Schritten wieder hoch, fragt nach jedem Schritt `QUERY_ENDSTOPS` ab, geht dann 0,8 mm zurück und tastet mit 0,02 mm nach. Auflösung also 0,02 mm. Annahmen: positive `DISTANCE` heißt nach oben; Endschalter heißen `stepper_a/b/c`. **Nicht am echten Klipper getestet, der Drucker existiert noch nicht. Die Makros sind auf Jinja-Syntax geprüft; der Twin spielt den Ablauf nach.**

## 4. Wartezeit, Stop

* `PRINT_START` wartet auf `M190` (Bett innen), auf `TEMPERATURE_WAIT` für die äußere Bettzone (falls vorhanden) und optional `BED_SOAK=<min>`, bevor Netz, Düsenheizen und Druck beginnen. Der Twin hält die Wiedergabe jetzt an, bis Bett und Düse wirklich warm sind (vorher lief nur eine feste Pause von 20 s).
* `CANCEL_PRINT` ist wie `PAUSE`: erst hoch, dann nach hinten (Parkposition Y 150, Z mindestens 150), dann Heizungen aus. Ein Werkzeugwechsel ist eine Zeile der Datei und wird nie in der Mitte abgebrochen. `PAUSE` senkt die Düse auf Standby (150 °C), `RESUME` heizt wieder, reinigt an der Station und fährt zurück.

## 5. Neue Startfolge (Tom, 06.12.2026, später am Tag)

`PRINT_START` macht jetzt in dieser Reihenfolge:

1. Bettheizung starten (ohne zu warten, das Bett ist langsam).
2. **Oben:** `DX_CAL_TOP` fährt erst alle drei Türme zusammen nach oben (G28), dann jeden Turm einzeln an seinen Endschalter.
3. **Kreis:** `DX_CAL_RIM` fährt einmal rund um die Platte am äußeren Durchmesser (Radius = `print_radius`, Höhe 10 mm, 48 Segmente). So fällt auf, wenn etwas im Weg ist oder Schritte fehlen.
4. Werkzeug holen (`T<n>`, sonst T0).
5. Warten, bis Bett (innen und außen) und Platte warm sind. Bei Material mit warmer Kammer vorher auf die Kammer und danach auf eine ruhige Höhe warten ([Warmstart](Warmstart.md)).
6. Erst dann das Werkzeug aufheizen (`M109`).
7. Werkzeug säubern: `_PRIME_STATION` (ausdrücken, über den Abstreifer fahren).
8. [Turm-Check](Turm-Check.md): Bett in der Mitte und vor jedem Turm antippen, ein verrutschter Endschalter wird genannt.
9. Bed Leveling: einmal in der Mitte aufsetzen, dann das Netz.

Geändert gegenüber vorher: Die Düse wird beim Aufsetzen nicht mehr kalt gemacht (`_DX_CAL.cold_probe: 0`), weil das Werkzeug vorher aufgeheizt und gesäubert wird. Das INDX-Wiki rät zum Messen mit kalter Düse, weil die Induktionsheizung die Wägezelle stört. Wenn die Messung am Aufbau streut, `cold_probe: 1` setzen; dann kühlt die Düse vor dem Aufsetzen ab. Nicht am echten Drucker getestet, der Twin spielt die Folge nach.
