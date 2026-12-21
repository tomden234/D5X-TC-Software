# Temperaturen im Twin: Anzeige, Quelle, Soll/Ist (21.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Ergebnis: Die Zahlen im Twin stimmen mit Klipper überein (Abweichung höchstens 0,75 °C, Soll 0 °C Abweichung, Verzögerung bis 1 s durch das Abfragen im Sekundentakt). Falsch waren die Kästchen: „Bett außen“ ohne Quelle, die Düse fehlte beim Heizen im Dock, und es stand „-0“ da.

Gemessen in der Cloud-Simulation (Kalico + Sim-MCUs), Druck DTC_Test_Benchy_3Lagen.gcode, 192 Proben im Sekundentakt (`vergleich.py`). Die Phantom-Simulation ohne Klipper wurde mit 119 Proben gemessen (`ph_temp.py`). Das Slicer-Soll stammt aus der Datei: `PRINT_START BED_TEMP=55 CHAMBER_TEMP=0 TOOL_TEMP=220`.

| Anzeige im Twin | Quelle mit Klipper (VM) | Quelle ohne Klipper (Phantom) | Soll = Slicer? | Ist = Klipper? | vorher | nachher |
|---|---|---|---|---|---|---|
| Düse Tn (Kästchen Temperaturen) | `extruder` (Klipper hat einen Heizer für den Kopf, INDX-Platzhalter) | `extruder`…`extruder9` je Werkzeug | ja, 220 = 220 | ja, max. 0,75 °C | stimmt, aber bei leerem Kopf „Düse (Kopf leer) –“, obwohl T0 im Dock heizt | zeigt das heizende Werkzeug: „Düse T0 im Dock“ |
| Bett / Bett innen | `heater_bed` | `heater_bed` | ja, 55 = 55 | ja, max. 0,09 °C | stimmt, hieß „Bett innen“ | „Bett“, solange es keine zweite Zone gibt |
| Bett außen | **keine** (in Klipper nicht konfiguriert) | `heater_generic bed_outer` | – | – | **„– / – °C“, also falsch** | nur sichtbar, wenn die Quelle sie liefert (Phantom) |
| Kammer | `heater_generic chamber` | `heater_generic chamber` | ja, 0 = 0 | ja, max. 0,01 °C | stimmt | gleich |
| Werkzeug-Kachel Tn | wie Düse, nur das aktive Werkzeug | je Werkzeug | ja | ja | nur Ist („· 222°“) | Ist/Soll („· 222/220°“) |
| Zeile oben (Düse/Bett) | `extruder`, `heater_bed` | gleich | ja | ja | „-0“ bei Tempo/Position | kein „-0“ mehr |

Wahrscheinlich das, was Tom als „falsch“ sah:
1. „Bett außen – / –“ in jeder Klipper-Sitzung.
2. Während PRINT_START heizt die Düse, bevor das Werkzeug geholt ist. Der Twin zeigte dann „Kopf leer –“.
3. Im Simulator pendelt die Düse um 222 °C bei Soll 220 °C (nicht der Twin, das Sim-Heizmodell), und M109 wartet darauf. Das bleibt als eigene Frage offen.
