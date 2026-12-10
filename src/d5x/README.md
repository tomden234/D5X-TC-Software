# src/d5x – C++-Module von D5XSlicer

Hier liegt aller neue C++-Code des DTC-Forks. Im übrigen Orca-Code gibt es nur kleine,
mit `// D5X:` markierte Einhängepunkte; jeder davon steht in `docs/d5x/UPSTREAM.md`.

## Einbindung in den Build
- Der Ordner wird nur gebaut, wenn CMake mit `-DD5X_ENABLE=ON` konfiguriert wird
  (Standard `OFF`, dann ist der Build identisch zu OrcaSlicer).
- Mit `D5X_ENABLE=ON` ist zusätzlich das Präprozessor-Makro `D5X_ENABLE` in allen Zielen gesetzt.
  Orca-Einhängepunkte stehen immer in `#ifdef D5X_ENABLE … #else <Orca-Original> #endif`
  (C++) bzw. `if (D5X_ENABLE) … endif ()` (CMake); keine anderen Formen (`#if defined(…)`,
  `#ifndef`), sonst kann `tests/check_off_identical.py` sie nicht prüfen.
- Bauen siehe `docs/d5x/BUILD.md`.

## Richtung seit 2026-12-03
Tom: Delta-Werkzeugwechsler auf Tempo, Bett fest, Kopf vorerst gerade (später wieder kippbar). Die Kipp-Module
(AP7 `fiveaxis/`, `gui/`, AP8 `tilt/`, `kinematics/`, AP10 `dynamics/`) bleiben im Code und in den Tests, sind aber
abgeschaltet, solange I1 kein Kippen erlaubt. Der Stand davor liegt im Branch `archiv-kippen`.

## Inhalt (Stand AP0)
| Datei | Zweck |
| --- | --- |
| `CMakeLists.txt` | Bibliothek `d5x_core` (statisch) und Selbsttest `d5x_app_identity_test` |
| `AppIdentity.hpp` | Vorläufiger Name des Datenordners (`D5XSlicer`), genutzt von `GUI_App.cpp` und `utils.cpp` |
| `d5x_core.hpp/.cpp` | Platzhalter, damit die Bibliothek eine Übersetzungseinheit hat |
| `tests/test_app_identity.cpp` | Prüft, dass der Datenordner nie so heißt wie der von OrcaSlicer (CTest `d5x_app_identity`) |
| `tests/check_off_identical.py` | Prüft ohne Compiler, dass alle Eingriffe in Orca-Dateien mit `D5X_ENABLE=OFF` verschwinden: `python src/d5x/tests/check_off_identical.py v2.5.3` (erlaubt seit AP1 auch die neuen Profildateien `resources/profiles/D5X*` und `tests/d5x/`) |
| `printer_hub/` | AP2: Druckerzentrale – Kern ohne wx (`d5x_printer_hub`: HTTP/WebSocket-Client, Statusmodell, Twin-Client, Anteach-Daten, Sicherheitsregeln `SafeMotion`), GUI in `gui/` (in `libslic3r_gui` kompiliert), Tests `d5x_printer_hub_test` (CTest `d5x_printer_hub`) und Werkzeug `d5x_hub_cli`; siehe `docs/d5x/DRUCKERZENTRALE.md` |
| `toolheads/` | Reiter „Werkzeugköpfe“: Bibliothek `d5x_toolheads` (Detailerkennung per Strahlmessung der Wandbreiten, Düsenvorschläge, Spulenbuch `d5x_toolheads.json` im Datenordner, Tausch zweier Werkzeuge im Modell), GUI in `gui/` (in `libslic3r_gui` kompiliert), Seite `resources/d5x/web/toolheads.html`, Catch2-Test `d5x_toolheads_tests` (CTest `d5x_toolheads`) |
| `MachineFeatures.hpp` | Seit 2026-12-03: liest aus I1, ob Bett (`bed.kinematics` ≠ `fixed`) oder Kopf (`hexapod.head_tilt_enabled`) kippen dürfen. Nur dann zeigt die Oberfläche Reiter, Leistenknopf und Startseiten-Karte „5 Achsen“ und die Winkel A/B, P/Q in der Druckerzentrale. Heute: festes Bett, Kopf gerade, also alles Kippen aus; der Kipp-Code bleibt gebaut und getestet |
| `tools/update_machine.py` | Seit 2026-12-03: **ein Befehl für neue Teile.** Prüft I1 gegen das Schema, ruft `make_profile_assets.py` auf und schreibt Geschwindigkeiten, Beschleunigungen und Flussgrenzen aus I1 (`dynamics.planner`, `printing`) ins Druckerprofil; `--check` meldet veraltete Dateien (Test `tests/d5x/test_update_machine.py`) |
| `tools/make_profile_assets.py` | AP1: erzeugt aus I1 Bettform (`printable_area`, `printable_height`), Bettmodell (STL), Textur (SVG) und Cover-Bild des Druckerprofils; `--check` prüft, ob sie aktuell sind (Python 3, für das Cover-Bild matplotlib) |
| `cmyk/` | AP12: CMYK-ähnlicher Farbdruck mit Wechselschichten – Bibliothek `d5x_cmyk` (Farbmodell, Rezeptlöser, Schichtplaner, Kosten, Kalibrierung, JSON), in libslic3r gelinkt (Einhängepunkt `ToolOrdering.cpp`), Tests `d5x_cmyk_test` (CTest `d5x_cmyk`), Kommandozeile `d5x_cmyk_cli`, Python-Werkzeuge in `cmyk/tools/`. Beschreibung: `docs/d5x/CMYK_FARBDRUCK.md` |
| `color/` | AP4: Farbwerkzeuge (CIEDE2000, Farbreduktion, Inselzusammenfassung, Wechselschätzung, Mischrezepte, Werkzeugzuordnung, Dialog „DTC (5X) colour tools“), siehe `color/README.md`; Selbsttests `d5x_color`, `d5x_color_bridge` |
| `multinozzle/MultiNozzle.hpp/.cpp` | AP11: Mehrdüsen-Slicing – Schichthöhen je Düse, welche Werkzeuge die Schichthöhe begrenzen, Grenze und Gruppen der kombinierten Füllung, Warnungen (Bibliothek `d5x_multinozzle`, reines C++17, von `libslic3r` gelinkt) |
| `multinozzle/ToolSequence.hpp/.cpp` | AP11: Werkzeugreihenfolge mit den wenigsten Wechseln (exakt, dynamische Programmierung), Zeit- und Abfallschätzung je Wechsel |
| `multinozzle/GCodeTrace.hpp/.cpp` | AP11: G-Code-Leser (Werkzeuge, Schichten, Extrusionen, Orca-Statistik) und Höhenregel-Prüfung |
| `multinozzle/OrcaAdapter.hpp` | AP11: Vorlagen, die Orcas Konfiguration in die Strukturen des Moduls übersetzen; nur von den `// D5X:`-Einhängepunkten in `PrintObject.cpp`/`Print.cpp` eingebunden |
| `tools/d5x_multinozzle_report.cpp` | AP11: `d5x_multinozzle_report <datei.gcode>` – JSON-Bericht (Wechsel, Minimum, Zeit/Abfall, kombinierte Schichten je Werkzeug, Höhenregel) |
| `tools/mn_cli_compare.py`, `tools/mn_figures.py` | AP11: Vergleich Einzeldüse/Mehrdüse über die Orca-Kommandozeile mit dem echten Profil; Bilder (Schichtplan, Vorschau-Schnitt, Vergleich) aus G-Code |

### AP8: Kipp-Slicing und I3-G-Code (Beschreibung: `docs/d5x/KIPP_SLICING.md`)
| Datei | Zweck |
| --- | --- |
| `kinematics/D5XKinematics.hpp/.cpp` | Bibliothek `d5x_kinematics` (nur Eigen + nlohmann): 3-PRS-Bett geschlossen gelöst, RTCP Bett ↔ Welt, Kopfwinkel P/Q, Aufteilung Bett/Kopf (R1-F9), Lesen von I1 |
| `tilt/TiltPlan.hpp/.cpp` | Kippplan aus dem Analysebericht I5 (Stub-Schema `tilt/i5_stub/`, AP7 maßgeblich) |
| `tilt/TiltGeometry.hpp/.cpp` | Ebenenschnitte, Unterteilung, Fächer-Übergang (Scharnier, Polarabbildung), Volumen |
| `tilt/OrcaRegionRunner.hpp/.cpp` | Orca-Pipeline je Stück im eigenen System, G-Code-Parser |
| `tilt/TwinClient.hpp/.cpp` | HTTP-Client für den Twin-Dienst (`/health`, `/reachable_path`), libcurl |
| `tilt/TiltSlicer.hpp/.cpp` | Ablauf: Stücke, Posen, Unterteilung nach Interpolationsfehler, Twin-Prüfung, Rückfall, I3-Ausgabe |
| `tilt/TestModels.hpp` | Testmodell „Knie“ (Säule mit 45°-Knick) |
| `tilt/i5_stub/` | Schema-Entwurf I5 (Stub) und Beispielpläne |
| `tools/d5x_tilt_slice.cpp` | Kommandozeilenwerkzeug `d5x_tilt_slice` (liegt nach dem Build neben `orca-slicer.exe`) |
| `tools/make_kinematics_reference.py` | Referenzdaten aus dem Python-Twin für `d5x_kinematics_test` |
| `tools/make_ap8_figures.py` | Bilder (Schichten, Achsverläufe, Pose im Twin) |
| `tests/test_kinematics.cpp` | CTest `d5x_kinematics`: RTCP gegen den Twin (400 Posen, < 0,01 mm) |
| `tests/test_tilt.cpp` | CTest `d5x_tilt`: Geometrie, Zerlegung, Parser, I3-Ausgabe Ende-zu-Ende, Rückfall, Materialbilanz |
| `tests/i3_roundtrip.py` | Rundlauf I3-G-Code → Twin → Abweichung der Düsenspitze (< 0,1 mm) |
| `tests/data/` | Twin-Referenzdaten, exportierte Orca-Einstellungen des D5X-Profils (0,20 mm, PLA) |


| `fiveaxis/` | AP7: Bibliothek `d5x_fiveaxis` (Überhanganalyse, Kippwinkel-Vorschlag je Abschnitt, Aufteilung Bett/Kopf nach R1-F9 → I3-Wörter A/B/P/Q, automatisches Orientieren, Prüfung im Digital Twin, Analysebericht I5), Kommandozeile `d5x_fiveaxis_cli`, Catch2-Tests (`d5x_fiveaxis`), Twin-Integrationstest `tests/test_twin_integration.py`, Bilder `tools/make_ap7_images.py`. Baut auch eigenständig in wenigen Minuten (siehe `fiveaxis/CMakeLists.txt`) |
| `gui/FiveAxisPanel.*` | AP7: Reiter „5 Achsen“ (Platzhalter-Stil), in `libslic3r_gui` über einen markierten Eintrag in `src/slic3r/CMakeLists.txt`, eingehängt in `MainFrame::init_tabpanel()` |

Die I5-Schnittstelle (Entwurf) liegt als JSON Schema in `resources/d5x/i5/analysis_report.schema.json`.

| `segmentation/SegmentPaint.hpp/.cpp` | AP5: Teil-Labels je Dreieck → Farbbemalung (`TriangleSelector` → `mmu_segmentation_facets`, Orca-3MF `paint_color` unverändert). In `libslic3r_gui` kompiliert. **Noch nicht gebaut** |
| `plugin/D5XHostBindings.hpp/.cpp` | AP5: Python-Modul `orca.host.d5x` (`api_version`, `max_tools`, `selected_object`, `apply_segment_labels`) für das Plugin „D5X Teile erkennen“ (`d5x_services/segment/plugin/`). Registriert über einen Einhängepunkt in `PluginHost.cpp`. **Noch nicht gebaut** |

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

### AP10: dynamisches Kippen (Beschreibung: `docs/d5x/KIPP_SLICING.md`, Abschnitt AP10)
| Datei | Zweck |
| --- | --- |
| `dynamics/TiltDynamics.hpp/.cpp` | Bibliothek `d5x_dynamics` (nur Eigen + nlohmann): Glättung der Winkelkanäle A/B/I/J über der Druckzeit (dreifacher gleitender Mittelwert), Grenzen (I1 + Zuladungstabelle), Abweichungskontrolle, Verlangsamung, Regler E6 |
| `tilt/TiltSlicer.cpp` | Emitter zeichnet auf und schreibt in `finalize()` – AP8 unverändert oder dynamisch (RTCP neu, Unterteilung nach Interpolationsfehler) |
| `tools/make_tilt_limits.py` | Zuladungstabelle des Twins → `resources/d5x/machine/d5x_tilt_limits.json` |
| `tools/ap10_twin_eval.py` | Auswertung eines mit der Firmware geplanten Drucks im Twin (Düsenabweichung, Raten, Ruck, Fluss, Motorlast, Kollision) |
| `tools/make_ap10_figures.py` | Bilder des AP10-Ergebnisses |
| `tools/make_ap10_testbody.py` | Prüfkörper PK-AP10 (Säule, 45°-Knie, Kuppel) + I5-Plan |
| `tests/test_dynamics.cpp` | CTest `d5x_dynamics`: Glättung, Grenzen, Regler, harte Grenzen, Verlangsamung, Zuladungstabelle |
| `tests/test_tilt.cpp` | zusätzlich: AP8- gegen AP10-Ausgabe (Kippen beim Drucken, gleiche Bahn/gleiches Material, Grenzen, Regler) |
