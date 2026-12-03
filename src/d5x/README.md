# src/d5x – C++-Module von D5XSlicer

Hier liegt aller neue C++-Code des D5X-TC-Forks. Im übrigen Orca-Code gibt es nur kleine,
mit `// D5X:` markierte Einhängepunkte; jeder davon steht in `docs/d5x/UPSTREAM.md`.

## Einbindung in den Build
- Der Ordner wird nur gebaut, wenn CMake mit `-DD5X_ENABLE=ON` konfiguriert wird
  (Standard `OFF`, dann ist der Build identisch zu OrcaSlicer).
- Mit `D5X_ENABLE=ON` ist zusätzlich das Präprozessor-Makro `D5X_ENABLE` in allen Zielen gesetzt.
  Orca-Einhängepunkte stehen immer in `#ifdef D5X_ENABLE … #else <Orca-Original> #endif`
  (C++) bzw. `if (D5X_ENABLE) … endif ()` (CMake); keine anderen Formen (`#if defined(…)`,
  `#ifndef`), sonst kann `tests/check_off_identical.py` sie nicht prüfen.
- Bauen siehe `docs/d5x/BUILD.md`.

## Inhalt (Stand AP0)
| Datei | Zweck |
| --- | --- |
| `CMakeLists.txt` | Bibliothek `d5x_core` (statisch) und Selbsttest `d5x_app_identity_test` |
| `AppIdentity.hpp` | Vorläufiger Name des Datenordners (`D5XSlicer`), genutzt von `GUI_App.cpp` und `utils.cpp` |
| `d5x_core.hpp/.cpp` | Platzhalter, damit die Bibliothek eine Übersetzungseinheit hat |
| `tests/test_app_identity.cpp` | Prüft, dass der Datenordner nie so heißt wie der von OrcaSlicer (CTest `d5x_app_identity`) |
| `tests/check_off_identical.py` | Prüft ohne Compiler, dass alle Eingriffe in Orca-Dateien mit `D5X_ENABLE=OFF` verschwinden: `python src/d5x/tests/check_off_identical.py v2.5.3` (erlaubt seit AP1 auch die neuen Profildateien `resources/profiles/D5X*` und `tests/d5x/`) |
| `tools/make_profile_assets.py` | AP1: erzeugt aus I1 Bettform (`printable_area`, `printable_height`), Bettmodell (STL), Textur (SVG) und Cover-Bild des Druckerprofils; `--check` prüft, ob sie aktuell sind (Python 3, für das Cover-Bild matplotlib) |
| `cmyk/` | AP12: CMYK-ähnlicher Farbdruck mit Wechselschichten – Bibliothek `d5x_cmyk` (Farbmodell, Rezeptlöser, Schichtplaner, Kosten, Kalibrierung, JSON), in libslic3r gelinkt (Einhängepunkt `ToolOrdering.cpp`), Tests `d5x_cmyk_test` (CTest `d5x_cmyk`), Kommandozeile `d5x_cmyk_cli`, Python-Werkzeuge in `cmyk/tools/`. Beschreibung: `docs/d5x/CMYK_FARBDRUCK.md` |
| `color/` | AP4: Farbwerkzeuge (CIEDE2000, Farbreduktion, Inselzusammenfassung, Wechselschätzung, Mischrezepte, Werkzeugzuordnung, Dialog „D5X colour tools“), siehe `color/README.md`; Selbsttests `d5x_color`, `d5x_color_bridge` |
| `multinozzle/MultiNozzle.hpp/.cpp` | AP11: Mehrdüsen-Slicing – Schichthöhen je Düse, welche Werkzeuge die Schichthöhe begrenzen, Grenze und Gruppen der kombinierten Füllung, Warnungen (Bibliothek `d5x_multinozzle`, reines C++17, von `libslic3r` gelinkt) |
| `multinozzle/ToolSequence.hpp/.cpp` | AP11: Werkzeugreihenfolge mit den wenigsten Wechseln (exakt, dynamische Programmierung), Zeit- und Abfallschätzung je Wechsel |
| `multinozzle/GCodeTrace.hpp/.cpp` | AP11: G-Code-Leser (Werkzeuge, Schichten, Extrusionen, Orca-Statistik) und Höhenregel-Prüfung |
| `multinozzle/OrcaAdapter.hpp` | AP11: Vorlagen, die Orcas Konfiguration in die Strukturen des Moduls übersetzen; nur von den `// D5X:`-Einhängepunkten in `PrintObject.cpp`/`Print.cpp` eingebunden |
| `tools/d5x_multinozzle_report.cpp` | AP11: `d5x_multinozzle_report <datei.gcode>` – JSON-Bericht (Wechsel, Minimum, Zeit/Abfall, kombinierte Schichten je Werkzeug, Höhenregel) |
| `tools/mn_cli_compare.py`, `tools/mn_figures.py` | AP11: Vergleich Einzeldüse/Mehrdüse über die Orca-Kommandozeile mit dem echten Profil; Bilder (Schichtplan, Vorschau-Schnitt, Vergleich) aus G-Code |

`d5x_core` wird in AP0 noch nicht in das Programm gelinkt. Das erste Paket, das Code daraus
aufruft, ergänzt die Verlinkung (eine markierte Zeile, Eintrag in `UPSTREAM.md`).

`d5x_multinozzle` (AP11) wird von `libslic3r` gelinkt (markierte Zeile in `src/libslic3r/CMakeLists.txt`);
seine Catch2-Tests liegen in `tests/d5x/multinozzle/` (Beschreibung: `docs/d5x/MEHRDUESEN.md`).

## Regeln für neue Module
- Namensraum `Slic3r::D5X`, Includes als `#include "d5x/<Datei>.hpp"` (`src/` ist globaler Include-Pfad).
- Code und Kommentare Englisch, Lizenz AGPL-3.0 (Kopfzeile wie in den vorhandenen Dateien).
- Neue Quelldateien in `CMakeLists.txt` eintragen; Tests unter `tests/`, registriert mit `add_test`
  und Namen `d5x_*`, damit `ctest -R "^d5x_"` sie findet.
- Sichtbare Texte mit `_L()`/`_u8L()` markieren und die Datei in `localization/i18n/list.txt`
  eintragen (Orca-Regel, siehe `AGENTS.md`); dieser Eintrag ist eine Änderung an einer Orca-Datei
  und kommt in `UPSTREAM.md`.
