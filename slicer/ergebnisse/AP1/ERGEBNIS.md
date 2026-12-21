# AP1 – Druckerprofil D5X-TC: ERGEBNIS

Bearbeitet: 2026-12-02, Claude Opus 5.5 (Laptop Hendrik). Status-Vorschlag: **zur Prüfung**
(`doku/AUFGABEN.md` wurde laut Auftrag nicht geändert).

| | |
| --- | --- |
| Arbeitskopie | `C:\dev\D5XSlicer` |
| Branch | `ap1-druckerprofil` (von `ap0-fork-setup`), 4 Commits, nicht gepusht |
| Commits | `f5ff8ea62` I1-Kopie · `fe7945517` Druckerprofil (Bündel D5X, Generator) · `506b8d02e` Tests, OFF-Prüfung, CI-Filter · `5c814656f` Doku |
| Branch-Spitze | `5c814656f20bd6d6d25f94b957a95ce7fb63e473` (29 Dateien, +2749/−9 gegenüber `ap0-fork-setup`) |
| Patches | `patches/0001…0004-*.patch` (`git format-patch ap0-fork-setup..ap1-druckerprofil`) |
| Sicherung | `Software/Backups/D5XSlicer_ap1-druckerprofil_2026-12-02.bundle` (nur `ap0-fork-setup..ap1-druckerprofil`, setzt `ap0-fork-setup` = `08bf20768` voraus) |
| Bilder | `bilder/AP1_bett_draufsicht.png`, `bilder/AP1_bett_textur.png`, `bilder/AP1_cover.png` |
| Doku im Repo | `docs/d5x/DRUCKERPROFIL.md` (alle Werte mit Herkunft), `docs/d5x/KLIPPER_MAKROS.md` (Makro-Vertrag) |

## 1. Fertig
- **Hersteller-Bündel `D5X`** in Orcas Profilordner (AP0-F2 Variante A, Ordnername wie im
  AP1-Auftrag): `resources/profiles/D5X.json` + `resources/profiles/D5X/`. Orca lädt Hersteller
  nur von dort; es ist reine Daten, kein Code.
  - Drucker **„D5X-TC 0.4 nozzle“** (Modell „D5X-TC“): Klipper, `printer_structure = delta`,
    **8 Werkzeuge** mit 0,4-mm-Düse, Werkzeugversätze 8 × `0x0` (Platzhalter bis AP2),
    `single_extruder_multi_material = 0` (echter Toolchanger), **rundes Bett Ø 420** als
    72-Punkte-Polygon um (0,0) – genau die Punkte, die Orcas Kreis-Dialog schreibt, damit
    `BuildVolume` es als Kreis erkennt –, **Höhe 500**, Ursprung Bettmitte.
  - Prozesse **0,12 / 0,20 / 0,28 mm** („Fine“, „Standard“, „Extra Draft“), Prime-Tower **aus**
    (R1), `exclude_object` an, Werte wie Orcas generisches Klipper-Profil, Beschleunigung ≤ 5000.
  - Filamente **PLA, PETG, ABS, ASA, PA-CF**, jeweils `Generic … @D5X-TC`, erben von Orcas
    `Generic … @System` (Temperaturen unverändert aus Orca). Kammer: PLA/PETG 0 °C,
    ABS/ASA/PA-CF **50 °C** (Untergrenze in Orcas Materialtabelle, unter der Grenze 55 °C).
  - **Start-/End-/Wechsel-G-Code nur als Makroaufrufe**: `PRINT_START` (Bett, Kammer, erstes
    Werkzeug, Temperaturen nur der benutzten Werkzeuge, Druckbereich), `T0`…`T7` (Zeile
    `T{next_extruder}`, von Orca als Werkzeugwahl erkannt → kein doppeltes `T`), `PRINT_END`,
    `PAUSE`; dazu Klippers eingebautes `SET_PRINT_STATS_INFO` für die Schichtanzeige.
    Keine Bewegungen, kein Kippen.
  - **Temperaturgrenzen im Profil**: `BED_TEMP={min(…, 120)}`, `CHAMBER_TEMP={min(…, 55)}`
    (55 = I1 `chamber.temperature_max`, wegen INDX 60 °C Umgebung, R1-F7). Orcas
    `chamber_temperature` wird genutzt; `activate_chamber_temp_control` (M141/M191) bleibt aus,
    die Kammer regelt `PRINT_START`.
  - Bettmodell `d5x_tc_buildplate_model.stl` (Scheibe Ø 440, geschlossenes Netz), Textur
    `d5x_tc_buildplate_texture.svg` (Rand Druckfläche Ø 420, Ringe 100/200/300, Mitte,
    Turmrichtungen A/B/C aus I1, Schriftzug), Cover `D5X-TC_cover.png` (240 × 240, schematisch aus I1).
- **Generator** `src/d5x/tools/make_profile_assets.py`: erzeugt aus I1 `printable_area`,
  `printable_height`, STL, SVG, Cover; `--check` meldet veraltete Dateien; `--preview` die Bilder
  in `bilder/`.
- **I1-Kopie** `resources/d5x/machine/d5x_machine.json` + `schema.json` (unverändert, Hash in
  der README), damit Generator und Tests ohne Nextcloud laufen.
- **Tests** `tests/d5x/test_profiles.py` (pytest, 41 Tests, ohne Build): siehe Abschnitt 4.
- **Orcas Profilwerkzeug** (`scripts/orca_profile_tool.py`): Profile damit normalisiert, Index
  erzeugt, `setting_id` vergeben; `check` ohne Fehler (Abschnitt 4).
- **Doku**: `docs/d5x/KLIPPER_MAKROS.md` (Makronamen, Parameter, Soll-Ablauf für AP9/AP2, was
  Orca sonst ausgibt), `docs/d5x/DRUCKERPROFIL.md` (alle Werte mit Herkunft), `UPSTREAM.md`
  und die READMEs ergänzt.
- **AP0-Prüfskript** `check_off_identical.py` lässt die neuen D5X-Dateien in Orca-Ordnern zu
  (`resources/profiles/D5X*`, `tests/d5x/`); Orca-Code bleibt mit `D5X_ENABLE=OFF` identisch.
- **CI** (`d5x_build_windows.yml`): Änderungen nur an D5X-Python-Skripten unter `src/d5x/`
  starten keinen teuren Windows-Build mehr.

## 2. Nicht fertig
- **Build-Test nicht möglich** (kein C++-Compiler auf dem Laptop): Profil nicht in Orca geladen,
  kein Slicen, kein echter G-Code, keine Screenshots. Orcas `OrcaSlicer_profile_validator`
  (lädt und slict jedes Profil) braucht einen Build – nicht heruntergeladen (keine Downloads).
  Ersatz: statische Prüfungen gegen den Orca-Quelltext (Optionsnamen, Typen, Enum-Werte,
  Preset-Zugehörigkeit, Platzhalternamen) und eine Mini-Auswertung der G-Code-Vorlagen.
- Orcas CI-Prüfung `legacy-compat --check` (braucht das Profilarchiv v2.4.2 von GitHub) nicht
  ausgeführt; betrifft nur umbenannte Filamente, D5X ist neu.
- Klipper-Makros selbst (AP9/AP2), Moonraker-Adresse (AP2), Kippen (AP7/AP8): laut Auftrag nicht.
- Mehrere Düsengrößen (z. B. 0,25/0,6/1,0 mm) und High-Flow-Varianten: noch kein eigenes Profil
  (nur 0,4; AP11).

## 3. Wie prüfen (Tom)
Ohne Build (Python 3 mit pytest, im Repo-Ordner):
```powershell
cd C:\dev\D5XSlicer
git switch ap1-druckerprofil
python -m pytest -p no:cacheprovider tests/d5x                       # 41 Tests
$env:D5X_I1_SOURCE="C:\Users\<Name>\Nextcloud\Software\Digital Twin\02_ergebnisse\DT1\d5x_machine.json"
python -m pytest -p no:cacheprovider tests/d5x -k i1_copy            # I1-Kopie = Original
python scripts/orca_profile_tool.py check --vendor D5X               # Orcas Profilprüfung
python scripts/orca_profile_tool.py version-check --base ap0-fork-setup --vendor D5X
python src/d5x/tools/make_profile_assets.py --check                  # Bettform/STL/SVG aktuell
python src/d5x/tests/check_off_identical.py v2.5.3                   # Orca-Code unverändert
git bundle verify C:\Users\<Name>\Nextcloud\Software\Backups\D5XSlicer_ap1-druckerprofil_2026-12-02.bundle
```
Mit Build (nach `docs/d5x/BUILD.md`):
1. `scripts\check_profile.bat -Vendor D5X` (nutzt den lokal gebauten Validator; alle sieben
   Orca-Prüfungen inkl. Slicen jedes Profils).
2. D5XSlicer starten → Einrichtungsassistent → Hersteller „D5X“ → „D5X-TC“ wählen (Cover-Bild
   sichtbar). Erwartet: rundes Bett Ø 420 mit Textur auf Ø-440-Platte, Höhe 500, 8 Filament-Plätze,
   Prozesse 0,12/0,20/0,28, Filamente PLA/PETG/ABS/ASA/PA-CF.
3. Würfel mit zwei Farben (T0 PLA, T3 PETG) slicen, G-Code prüfen: Zeile
   `PRINT_START BED_TEMP=55 CHAMBER_TEMP=0 TOOL=0 TOOL_TEMP=220 T0_TEMP=220 T3_TEMP=255 PRINT_MIN=… PRINT_MAX=…`,
   bei jedem Wechsel genau eine Zeile `T3` bzw. `T0` (kein doppeltes `T`), `EXCLUDE_OBJECT_DEFINE`,
   `SET_PRINT_STATS_INFO`, kein Prime-Tower, am Ende `PRINT_END`.
4. Bauteil an den Bettrand schieben: Orca muss es außerhalb von Ø 420 rot markieren (Kreis, nicht Quadrat).
5. Gegenprobe Digital Twin: G-Code (ohne Makros) mit `d5x-twin simulate` prüfen – das Profil
   erzeugt nur ebene XYZ-Bahnen innerhalb Ø 420 × 500.

## 4. Testergebnisse (2026-12-02, Laptop Hendrik, Python 3.12.10, pytest 9.2.0)
| Test | Ergebnis |
| --- | --- |
| `pytest tests/d5x` (41 Tests, mit `D5X_I1_SOURCE` auf die DT1-Datei) | **41 bestanden** (15 s). Inhalt: JSON/Index/Vererbung inkl. OrcaFilamentLibrary; Bett = Kreis Ø 420 ± 0,5 mit Orcas Kreiserkennung nachgebildet (Punktfehler ≤ 0,005 mm, Kantenmitte ≤ 3 mm, gegen den Uhrzeigersinn); Höhe 500 = I1; 8 Werkzeuge (alle Werkzeug-Vektoren 8, Maschinengrenzen 16 Werte); Klipper/Delta/kein SEMM; G-Code nur Makros, keine Bewegungen; Orca erkennt `T<n>` (Port von `custom_gcode_changes_tool`, alle 64 Wechsel); Vorlagen wohlgeformt, alle Platzhalter in Orca bekannt; `PRINT_START` gerendert (Beispiel aus `KLIPPER_MAKROS.md`, Klemmung 130 → 120 °C Bett, 70 → 55 °C Kammer); Prozesse 0,12/0,20/0,28 im Düsenbereich, Prime-Tower aus; Filamente: Temperaturen geerbt, Bett ≤ 120, Kammer ≤ 55 und in Orcas Materialbereich; alle Schlüssel sind Orca-Optionen des richtigen Preset-Typs, Werte passen zu Typ/Enum (aus `PrintConfig.cpp`/`Preset.cpp` gelesen); 12 Vendor- und 3 Baum-Prüfungen aus `orca_profile_tool.py`; IDs nach Orca-Regel; Generator `--check`; STL (Ø 440, geschlossen, Oberseite z = 0), SVG, Cover 240 × 240; I1-Kopie = DT1-Original; OFF-Prüfskript lässt nur die vorgesehenen Pfade zu |
| Mutationsprobe (12 absichtliche Fehler: Bettpunkt 0,02 mm daneben, eckiges Bett, Höhe 450, 7 Werkzeuge, ABS-Kammer 60 °C, Bewegung im End-G-Code, Kammer-Klemmung entfernt, SEMM an, Prime-Tower an, unbekannter Platzhalter, ungültiger Enum-Wert, Filament-Option im Prozess) | **12/12 erkannt**, danach wieder 40 bestanden + 1 übersprungen (ohne `D5X_I1_SOURCE`) |
| `orca_profile_tool.py check --vendor D5X` | **0 Fehler, 0 Warnungen** (Exit 0) |
| `orca_profile_tool.py check` (ganzer Baum, 73 Hersteller = CI-Aufruf) | **0 Fehler, 0 Warnungen** (Exit 0, 1:52 min) |
| `normalize` / `update-index` / `generate-id` `--vendor D5X --dry-run` | 0 Änderungen (Profile in Orcas Normalform, Index und IDs aktuell) |
| `orca_profile_tool.py check --vendor D5X --strict` | 136 Meldungen, **alle aus geerbten Arrays von `OrcaFilamentLibrary`** (z. B. `fan_min_speed` 1 Wert für 6 Varianten); Drucker und Prozesse sauber. Orcas eigene Generic-Filamente haben dieselben Meldungen (`Generic PLA @System`: 28, ganze OFL: 5268). Die CI prüft ohne `--strict`. |
| `orca_profile_tool.py version-check --base ap0-fork-setup` | OK: „D5X: new bundle -> 01.00.00.00, 16 files changed“ |
| Orcas eigene Unit-Tests `python -m unittest discover -s scripts/tests -t scripts` | 382 Tests: 379 bestanden, 2 übersprungen, **1 Fehlschlag** `TestCheck.test_obsolete_key_warnings_run_without_a_flag`: erwartet `V/filament/A.json`, unter Windows kommt `V\filament\A.json` (künstlicher Testbaum „V“, nichts mit D5X zu tun; Orca-CI läuft unter Linux). `TestRealTree` (ganzer Baum inkl. D5X) bestanden. |
| `make_profile_assets.py --check` | OK |
| `check_off_identical.py v2.5.3` | OK: 3 geänderte Orca-Dateien, identisch mit `D5X_ENABLE=OFF` |
| Patches auf `ap0-fork-setup` anwenden (temporärer Index) | alle 4 OK, Baum `f7321f0d…` = Baum von `ap1-druckerprofil` |
| `git bundle verify` | OK, enthält `refs/heads/ap1-druckerprofil` = `5c814656f…`, braucht `08bf20768…` (57 KB) |
| Orca-Build, Laden in Orca, Slicen, `OrcaSlicer_profile_validator`, Screenshots | **nicht ausgeführt** (kein Compiler; Validator-Download nicht erlaubt) |

Funde der Tests, die schon behoben sind: Die Orca-Vorlagen (Custom/FLSun) nutzen noch
`wall_infill_order` (in 2.5.3 nur noch Altname) und `enable_arc_fitting = "0"` (inzwischen Enum
`disabled`); im D5X-Profil stehen die aktuellen Namen/Werte (`wall_sequence`, `disabled`).

## 5. Berührte Schnittstellen
- **I1** nur gelesen: Druckfläche Ø 420 (`build_volume.diameter`), Höhe 500 (`build_volume.height`),
  Plattendurchmesser 440 (`bed.plate_diameter`), 8 Werkzeuge mit Versatz 0 (`tools`, `assumed`),
  Turmwinkel (Textur, Cover), Dockpositionen (Cover, Vorschau), Kammergrenze 55 °C
  (`chamber.temperature_max`). Unveränderte Kopie in `resources/d5x/machine/`.
- **I3** nicht berührt (kein Kippen; das Profil erzeugt keine A/B-Achsen).
- I2, I4, I5: nicht berührt.

## 6. Schnittstellenwünsche
| Nr | Schnittstelle | Wunsch | Grund |
| --- | --- | --- | --- |
| AP1-S1 | I1 | `bed.temperature_max` (120 °C) aufnehmen | Grenze steht bisher nur in KONTEXT; Profil und Test nutzen 120 fest |
| AP1-S2 | I1 | je Werkzeug `nozzle_diameter` und Düsenmaterial (`nozzle_type`) | Orcas Härteprüfung (PA-CF) und Mehrdüsen-Profile (AP11) |
| AP1-S3 | I1 | Bewegungsgrenzen an der Düse (`limits`: max. Geschwindigkeit, Beschleunigung, Z) | DT1 rechnet ≈ 550 mm/s; das Profil nutzt bis dahin Platzhalter |
| AP1-S4 | I1 | Kopf-Freiraum für „Nacheinander drucken“ (Radius um die Düse, Höhe bis zum ersten Hindernis) | heute 3 mm aus der DT1-Zahl „INDX-Körper 3,2–3,8 mm über der Düse“ |
| AP1-S5 | I1 | Prime-Station/Abfallposition (sobald angeteacht, AP2) | für spätere Kollisionsprüfung der Wechselwege |

## 7. Offene Fragen und Annahmen
### 7a. Offene Fragen
| Nr | Frage | Optionen | Meine Annahme | Betroffene Pakete |
| --- | --- | --- | --- | --- |
| AP1-F1 | Name des Hersteller-Bündels? | [ ] A: `D5X` (Ordner/Index wie im AP1-Auftrag, Drucker heißt „D5X-TC“) · [ ] B: `D5X-TC` (wie AP0-F2 vorgeschlagen) · [ ] Sonstiges | A | AP1, AP3 |
| AP1-F2 | Kammer-Sollwert für ABS/ASA/PA-CF? | [ ] A: 50 °C (Orcas Untergrenze, umgesetzt) · [ ] B: 45 °C (mehr Abstand zur INDX-Grenze 60 °C) · [ ] C: 55 °C (= I1-Grenze) · [ ] Sonstiges | A; Profil klemmt zusätzlich auf 55 °C | AP1, AP9 |
| AP1-F3 | Kammer über `PRINT_START` oder über Orcas M141/M191? | [ ] A: Parameter `CHAMBER_TEMP` an `PRINT_START` (umgesetzt) · [ ] B: Orca `activate_chamber_temp_control` (M191 vor dem Start, braucht Klipper-Makros M141/M191) · [ ] Sonstiges | A | AP1, AP9 |
| AP1-F4 | Düsenmaterial der INDX-Werkzeuge (Orca warnt bei abrasivem PA-CF nur, wenn das Material bekannt ist)? | [ ] A: unbekannt lassen (`undefine`, keine Warnung, umgesetzt) · [ ] B: gehärteter Stahl · [ ] C: Messing (Orca warnt bei PA-CF) · [ ] D: je Werkzeug verschieden: … · [ ] Sonstiges | A, Hinweis in den PA-CF-Notizen | AP1, AP11 |
| AP1-F5 | Maschinengrenzen im Profil (Zeitschätzung, Obergrenze der Beschleunigung)? | [ ] A: Platzhalter XY 500 mm/s, Z 200 mm/s, 5000 mm/s² (umgesetzt) bis AP9 `printer.cfg` · [ ] B: aus DT1 ableiten (≈ 550 mm/s an der Düse) · [ ] Sonstiges | A | AP1, AP9, DT1 |
| AP1-F6 | „Nacheinander drucken“ (by object) zulassen? | [ ] A: praktisch gesperrt (Freiraum 3 mm, umgesetzt) · [ ] B: mit CAD-Werten freigeben (Schnittstellenwunsch AP1-S4) · [ ] Sonstiges | A | AP1, DT1, AP7 |
| AP1-F7 | Bettoberfläche (Orca-Platten-Typ)? | [ ] A: ein Typ, Orca-Standard „High Temp Plate“ → `hot_plate_temp` (umgesetzt) · [ ] B: mehrere Platten (glatt/strukturiert PEI …) mit eigenen Temperaturen · [ ] Sonstiges | A | AP1 |
| AP1-F8 | Betttemperatur bei mehreren Filamenten? | [ ] A: vom ersten Filament (Orca-Standard, umgesetzt) · [ ] B: höchste aller Filamente (`bed_temperature_formula = by_highest_temp`) · [ ] Sonstiges | A | AP1, AP4 |
| AP1-F9 | Werkzeugwechsel-Befehl? | [ ] A: `T0`…`T7` als Klipper-Makros (umgesetzt; Orca erkennt sie und hängt kein zweites `T` an) · [ ] B: `SELECT_TOOL T=n` (dann zusätzlich `T<n>`-Zeile oder Orca-Änderung nötig) · [ ] Sonstiges | A | AP1, AP9 |
| AP1-F10 | Profil auch ohne `D5X_ENABLE` sichtbar? | [ ] A: ja, reine Daten (umgesetzt) · [ ] B: nur mit `D5X_ENABLE` installieren (CMake-Änderung) · [ ] Sonstiges | A | AP0, AP1, AP3 |
| AP1-F11 | Profilprüfung in der CI des privaten Repos? (Orcas `check_profiles.yml` wird laut AP0 abgeschaltet) | [ ] A: kleiner eigener Linux-Workflow `d5x_check_profiles.yml` (~1–2 min: `orca_profile_tool.py check --vendor D5X` + `pytest tests/d5x`) · [ ] B: nur lokal prüfen · [ ] Sonstiges | B, bis Tom entscheidet | AP0, AP1 |

### 7b. Annahmen
- Alle 8 Werkzeuge sind „Direct Drive Standard“ (Orca-Variante), keine High-Flow-Düsen.
- Rückzug (0,8 mm, 30 mm/s, Z-Hub 0,4 Slope) und Prozesswerte (Geschwindigkeiten, Linienbreiten
  in % der Düse, 3 Wände, 15 % Crosshatch) aus Orcas generischen Klipper-Profilen; nicht gemessen.
- Werkzeugwechsel-Rückzug 0 (wie Prusa INDX 8T): Rückzug/Parken/Ausstoßen macht das Makro.
- Wechselzeit 14 s (R1: 12–14 s inkl. Aufheizen) – nur Zeitschätzung.
- Plattendicke im Bettmodell 2 mm – nur Darstellung, keine Maschinenangabe.
- Cover-Bild und Textur sind schematisch (Türme, Docks, Platte aus I1), kein Rendering.
- Extruder-Farben im Profil sind nur Anzeigefarben.
- `host_type = moonraker` ohne Adresse (Adresse und Anbindung: AP2).
- Klipper-Namen der Werkzeuge: `extruder`, `extruder1` … `extruder7` = T0 … T7 (Orca-Konvention
  für `SET_PRESSURE_ADVANCE`, `M104 T<n>`).
- Kein Abluft-/Filter-Lüfter (`support_air_filtration = 0`), kein Zusatzlüfter.
- Vendor-Version `01.00.00.00`; bei jeder Profiländerung erhöhen (Orca-Regel).
- Hinweis zum Auftrag: Er nennt `scripts/orca_extra_profile_check.py`; in v2.5.3 heißt Orcas
  Prüfwerkzeug `scripts/orca_profile_tool.py` (Befehle `check`, `normalize`, `update-index`,
  `generate-id`, `version-check`).

## 8. Pull Request
**Nicht möglich – keine GitHub-Zugangsdaten.** Vorschlag nach dem Push (siehe AP0, Abschnitt 9):
```powershell
git push -u origin ap1-druckerprofil
gh pr create --repo tomden234/D5XSlicer --base main --head ap1-druckerprofil --title "AP1: Druckerprofil D5X-TC (Klipper, 8 INDX-Werkzeuge, Rundbett Ø 420)" --body "Siehe Software/slicer/ergebnisse/AP1/ERGEBNIS.md"
```
Der Branch baut auf `ap0-fork-setup` auf; zuerst AP0 mergen (oder AP1 nach dem AP0-Merge auf `main` mergen).
