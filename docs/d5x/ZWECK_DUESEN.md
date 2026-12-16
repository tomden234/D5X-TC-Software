# DTC (5X): Düsenwahl je Zweck, Support-Interface, Werkzeug-Ereignisse (Aufgaben 1.3 bis 1.5)

Stand 09.12.2026. Kern als reines C++17-Modul `src/d5x/purpose/` (ohne wx/Orca, mit g++ getestet: 47 Prüfungen grün).
Die GUI- und Orca-Anbindung ist unten beschrieben und **am Laptop im Slicer-Build** einzubauen: hier gab es keinen
Orca-Abhängigkeits-Build und keine Installation.

## 1.3 Düse/Farbe je Zweck (A1–A6)
- Zwecke: Außenwand, Innenwand, Füllung, Kleine Details, Stütze, Stütz-Interface (`Kind`).
- Orca-Optionen je Zweck (1-basiert): `outer_wall_filament_id`, `inner_wall_filament_id`, `sparse_infill_filament_id`,
  `support_filament`, `support_interface_filament`; „Kleine Details“ nutzt die Außenwand-Option für Bereiche, die
  die Detailerkennung meldet (`option_key`).
- Standardbestückung vom 15.12. in default_heads() und default_heads_10() ist T0 0,25 mm, T1–T3 und T6–T8 0,5 mm, T9 1,0 mm. T4 ist leer, T5 trägt den Stift. to_options() ordnet den acht Druckdüsen die Filamentnummern 1 bis 8 zu.
- Vorschlag `propose(heads, needs)`: unter 80 % Sicherheit der Detailerkennung (`kShowFrom`) bleibt der Zweck neutral.
  Fehlt die gewünschte Düse, nimmt `nearest_head` die nächste (gleicher Abstand: Wand/Füllung die größere, Details die
  kleinere) und setzt eine Warnung (A6).
- Klick bestätigt oder ändert: `apply_click(list, kind, heads, tool)` → Zustand `Confirmed`/`Changed`.
- In den G-Code: `to_options(list)` liefert die Orca-Optionen (Paare Schlüssel → 1-basierte Nummer).
- Wechsel in der Schicht nur bei Zeitgewinn oder Zwang: `change_in_layer(gespart_s, zwang)` mit 13 s pro Wechsel.

**GUI-Einbau (Laptop):** im Reiter „Werkzeugköpfe“ (`d5x_tab_toolheads`) je Zweck eine Zeile mit Farbtupfer, Düse,
Zustand (Vorschlag gestrichelt, bestätigt voll) und Warnsymbol; Klick öffnet die Kopfliste. Beim Slicen
`to_options()` in die Objekt-Konfiguration schreiben (`DynamicPrintConfig::set_key_value`).
Gegenprobe: G-Code-Kommentare `; outer_wall_filament_id = …` und die `T`-Befehle vor `;TYPE:Outer wall`.

## 1.4 Support-Interface mit anderem Material (B1–B4)
- Eigener Kopf über `support_interface_filament`; Standard-Material `default_interface_material()`: PETG, bei PETG-Teil PLA.
- Paar-Tabelle `pair_rule(teil, interface)`: Gut / Warnung / Schlecht / Unbekannt mit deutschem Grund (z. B. PLA↔PETG gut,
  gleiches Material schlecht, ABS↔PLA Warnung). **Tabelle ist eine Annahme**, an Testdrucken prüfen.
- Bündeln je Schicht: `layer_order(tools, kopf_vorher, stütze, interface)` legt Stütze und Interface zusammen und beginnt
  mit dem Werkzeug, das schon am Kopf ist; `changes_in()` zählt die Wechsel für die Anzeige.
- Löslich (PVA/BVOH): später, Tabelle hat dafür schon Einträge „Unbekannt“.

## 1.5 Werkzeug-Ereignisse (C1–C3)
- `parse_events(gcode)`: Werkzeugwechsel, Selbsttest, Wipe/Purge, Kalibrierung, Einziehen/Zurückziehen, Düsen-XY-Prüfung,
  Pause/Park mit Zeile, Schicht, Zeit (M73 R), Dauer und Position (3D-Marker). Was die Firmware von selbst macht
  (XY-Prüfung alle 10 Wechsel, Prüfung je Werkzeug beim Start), steht als `predicted`.
- `summarize()` → Anzahl und Zeitanteil je Typ; `to_json()` (Schema `d5x.tool_events`) für Twin und Druckerzentrale.
- Werkzeug `d5x_tool_events <datei.gcode>` gibt die Liste als JSON aus.
- **Twin:** zeigt die echte Bewegung: Wechsel, Wipe, XY-Prüfung am Pin (alle 10 Wechsel + `NOZZLE_XY_CHECK`), Pause/M600
  (Twin-Patch `d5x_soak/timeline.py`).

**GUI-Einbau (Laptop):** in der Vorschau (`GCodeViewer`) unter der Schichtleiste eine Zeitleiste mit farbigen Strichen
(`event_colour`), 3D-Marker an `x/y/z`, Zusammenfassung „Werkzeugzeit 14 % (32 Wechsel, 4 XY-Prüfungen …)“.
