# Mehrdüsen-Slicing: verschiedene Düsengrößen in einem Druck (AP11, Basisversion)

Toms Wunsch (ANTWORTEN.md §4): „unterschiedliche Düsen in einem Druck (z. B. 1,0 mm für Füllung,
0,2 mm für Schrift) mit den 8 Werkzeugen“. Diese Seite beschreibt, was D5XSlicer dafür kann, wie
man es benutzt und was im Orca-Code geändert wurde.

## 1. Was Orca 2.5.3 schon kann („Mixed Nozzles“) und was fehlt
| Thema | Orca 2.5.3 | D5X (AP11) |
| --- | --- | --- |
| Düsendurchmesser je Werkzeug | ja (`nozzle_diameter`, `min/max_layer_height` als Vektor je Extruder) | Profil „D5X-TC Mixed nozzles“ mit T0–T5 0,4 / T6 1,0 / T7 0,2 mm |
| Werkzeug je Rolle („Filament für Features“) | ja: Außen-/Innenwand, Füllung, Massivfüllung, Ober-/Unterseite je Objekt, Teil, Höhenbereich | Prozessprofile setzen Füllung = T6 |
| Werkzeug je Bereich | ja: Teil/Modifizierer mit eigenem Werkzeug, Farbbemalung | Schrift als Teil oder bemalt mit T7 |
| Linienbreite je Rolle aus der Düse des Werkzeugs | ja, wenn die Breiten in % angegeben sind (D5X-Profile: alle in %) | unverändert genutzt, getestet |
| Schichthöhe | **eine je Objekt**; Grenzen = Schnittmenge aller benutzten Düsen | Werkzeug, das nur kombinierte Füllung druckt, begrenzt die Schichthöhe nicht mehr |
| „Infill combination“ (Füllung über mehrere Schichten) | ja, aber Grenze = **kleinere** Düse von Füllung und Massivfüllung → mit 1,0-mm-Füllung und 0,4-mm-Massivfüllung höchstens 0,4 mm | Grenze = Düse des Werkzeugs, das die kombinierte Fläche druckt, höchstens dessen `max_layer_height` |
| Werkzeugreihenfolge je Schicht | Minimierung der Spülmenge mit Vorausschau auf die nächste Schicht | geprüft: liefert für den D5X-TC das Minimum an Wechseln (Abschnitt 5) |
| Warnungen | „Layer height cannot exceed nozzle diameter“, Linienbreite zu klein | zusätzliche Warnungen je Werkzeug (Abschnitt 4) |

## 2. Prinzip: Schichtplan und Höhenregel
- Alle Werkzeuge drucken in denselben Schichten (eine Schichthöhe je Objekt, z. B. 0,20 oder 0,12 mm).
  Wände, Massivfüllung, Ober- und Unterseiten druckt das Wandwerkzeug (0,4 mm) **in jeder Schicht**.
- Die grobe Düse (T6, 1,0 mm) druckt die Füllung nur **jede n-te Schicht**: Die Füllflächen von n
  Schichten werden zu einer Fläche der Höhe n × Schichthöhe zusammengefasst (Orcas „infill
  combination“, jetzt werkzeugübergreifend). Mit dem Profil 60 % der 1,0-mm-Düse = 0,6 mm:
  3 × 0,20 mm bzw. 5 × 0,12 mm.
- **Höhenregel:** Die kombinierte Füllung wird immer in der **obersten** Schicht ihrer Gruppe
  gedruckt, also erst, wenn die Wände aller Schichten der Gruppe stehen. Dann liegt die Düsenspitze
  der groben Düse auf Höhe der frischen Wände, nie darunter – sie kann nicht in frisch gedruckte Wände
  fahren. Allgemein geprüft wird: *Ein Werkzeug extrudiert nie unterhalb von Material, das im Umkreis
  seiner Düsenspitze schon gedruckt ist* (`check_height_rule()`, Spitzenradius angenommen 1,25 × Düse,
  mindestens 0,5 mm). Gegenbeispiel im Test: Füllung am Gruppenboden nach den Wänden → erkannt.
- Feine Düse (T7, 0,2 mm): passt nur zu Schichten bis 0,15 mm (75 % der Düse). Deshalb gibt es das
  Profil „0.12mm Mixed Detail“; beim 0,20-mm-Profil warnt der Slicer, wenn T7 benutzt wird (Orca selbst
  bricht dann mit „Line width too small“ ab, weil 93,75 % × 0,2 mm Deckenlinie < 0,2 mm Schicht).
- Restflächen: Füllflächen, die nicht in allen Schichten einer Gruppe vorkommen (z. B. direkt unter
  der Decke oder bei schrägen Wänden), druckt T6 weiter in der normalen Schichthöhe (Orca-Verhalten).

Bilder (Schichtplan, Vorschau-Schnitt, Schichtansichten, Vergleich) liegen im Ergebnisordner
`Software/Slicer/02_ergebnisse/AP11/bilder/` (Nextcloud) und werden mit `src/d5x/tools/mn_figures.py`
aus dem G-Code der Tests erzeugt.

## 3. Bedienung
1. Drucker **„D5X-TC Mixed nozzles“** wählen (Hersteller D5X, Modell D5X-TC, Variante 0.4). Er ist
   bis auf die Düsen identisch mit „D5X-TC 0.4 nozzle“. Andere Bestückung: in den Druckereinstellungen
   je Extruder Düsendurchmesser und min./max. Schichthöhe ändern (Regel der Profile: 20 % / 75 % der Düse).
2. Prozess **„0.20mm Mixed Infill @D5X-TC“** (Würfel, Gehäuse: grobe Füllung, keine Schrift) oder
   **„0.12mm Mixed Detail @D5X-TC“** (mit Schrift/Feindetails durch T7).
   Beide setzen *Füllung = Filament 7 (T6)*, *Infill combination = an*, *max. Höhe = 60 %*.
3. Filamente: in die Plätze 7 (T6) und 8 (T7) das Material der jeweiligen Werkzeuge eintragen.
4. Schrift/Details: Teil oder Modifizierer auf Werkzeug 8 (T7) stellen oder die Fläche mit T7
   bemalen. Die Füllung bleibt T6, weil das Prozessprofil sie ausdrücklich setzt.
5. Slicen. Warnungen der Form „T7 (0.20 mm nozzle) prints the outer wall with 0.200 mm layers, above
   its maximum layer height …“ beachten.

Werkzeugwechsel kosten auf dem D5X-TC je ca. 14 s (Profil `machine_tool_change_time`) plus Abfall an der
Prime-Station. Mehrdüse lohnt sich deshalb nur bei viel Füllvolumen (Abschnitt 6).

## 4. Code
| Datei | Inhalt |
| --- | --- |
| `src/d5x/multinozzle/MultiNozzle.*` | Schichthöhengrenzen je Düse (Orca-Regeln), `layer_height_tools()`, `region_combination_limit()` (D5X) und `orca_combination_limit()` (Orca zum Vergleich), `plan_infill_combination()` (Orcas Gruppierung), `check_assignment()` (Warnungen) |
| `src/d5x/multinozzle/ToolSequence.*` | `minimal_change_sequence()` (exaktes Minimum der Werkzeugwechsel über den ganzen Druck), `count_tool_changes()`, `estimate_changes()` (Zeit, Abfall) |
| `src/d5x/multinozzle/GCodeTrace.*` | G-Code-Leser und `check_height_rule()` |
| `src/d5x/multinozzle/OrcaAdapter.hpp` | Übersetzung von Orcas `PrintConfig`/`PrintRegionConfig`/`PrintObject` (Vorlagen, keine Link-Abhängigkeit) |
| `src/d5x/tools/d5x_multinozzle_report.cpp` | Kommandozeilen-Bericht zu einer G-Code-Datei |
| `tests/d5x/multinozzle/` | Catch2-Tests (rein und mit Orcas Slicing-Pipeline) |

Orca-Eingriffe (alle `#ifdef D5X_ENABLE … #else <Orca> #endif`, Liste in `UPSTREAM.md`):
`PrintObject::combine_infill()` (Grenze + Gruppierung), `PrintObject::update_slicing_parameters()` und
`PrintObject::slicing_parameters()` (Schichthöhen-Werkzeuge), `Print::validate()` (Warnungen),
`src/libslic3r/CMakeLists.txt` (Link), `tests/CMakeLists.txt` (Tests). Bei gleichen Düsen rechnet der
D5X-Weg exakt dasselbe wie Orca (Test „single nozzle: identical to Orca for every setting“ und
zufällige Schichtfolgen gegen Orcas Original-Schleife).

## 5. Werkzeugwechsel-Optimierung
Orca ordnet die Werkzeuge je Schicht nach minimaler Spülmenge mit Vorausschau. Für den D5X-TC (kein
Prime-Tower) setzt Orca jede Spülmenge auf `prime_volume`; dann ist jeder Wechsel gleich teuer und die
Optimierung entspricht der Minimierung der Wechsel. `minimal_change_sequence()` berechnet das exakte
Minimum (dynamische Programmierung über das letzte Werkzeug jeder Schicht, gegen Brute Force getestet).
Ergebnis der Tests: siehe Abschnitt 6.

## 6. Messwerte
Siehe `Software/Slicer/02_ergebnisse/AP11/ERGEBNIS.md` (Abschnitt Testergebnisse).

Ab welcher Größe sich Mischdüsen lohnen, misst `src/d5x/tools/mn_speed_study.py` (Quader, 15 und 40 % Füllung). Kurz: mit gleichem
Materialfluss für alle Düsen und Gitterfüllung nie gegen „0,4 mm mit Füllung jede zweite Schicht“. Mit doppeltem Fluss der
1,0-mm-Düse (angenommen) ab 120 × 120 mm bei 15 % und ab 80 × 80 mm bei 40 % Füllung.

## 7. Prüfen
```powershell
# ohne Build
python -m pytest -p no:cacheprovider tests/d5x
python src/d5x/tests/check_off_identical.py v2.5.3
# mit Build (-DD5X_ENABLE=ON, BUILD_TESTS=ON)
ctest --test-dir build -C Release -R "^d5x_multinozzle" --output-on-failure
build\tests\d5x\multinozzle\Release\d5x_multinozzle_tests.exe "[compare]"   # Vergleichstabelle
python src/d5x/tools/mn_cli_compare.py build <ausgabeordner>                 # echtes Profil über die CLI
build\src\d5x\Release\d5x_multinozzle_report.exe <datei.gcode>               # Bericht zu einem G-Code
python src/d5x/tools/mn_figures.py build\tests\d5x\multinozzle\report <bilderordner>
```

## 8. Grenzen der Basisversion
- Eine Schichthöhe je Objekt für alle Werkzeuge (Orca-Grundprinzip). Feinere Schichten nur dort, wo
  T7 druckt, gehen mit Orcas Höhenbereichs-Modifizierer, werden aber nicht automatisch gesetzt.
- Restflächen der Füllung (nicht in allen Schichten einer Gruppe) druckt T6 in normaler Schichthöhe.
- Düsenmaterial Messing (AP1-F4); Düsenspitzen-Geometrie und maximaler Volumenstrom der INDX-Werkzeuge
  sind unbekannt; die Zeitschätzung nutzt denselben Volumenstrom (12 mm³/s Generic PLA) für alle Düsen.
- Kein eigener Bedienreiter („Teile & Düsen“, D1-F5) – Bedienung über die Orca-Felder.
