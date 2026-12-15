# Orca-Updates und geänderte Orca-Dateien (UPSTREAM.md)

Diese Datei muss bei **jedem** Eingriff in eine Orca-Datei (alles außerhalb von `src/d5x/`,
`resources/d5x/`, `d5x_services/`, `docs/d5x/`) im selben Commit ergänzt werden. Neue
D5X-eigene Dateien in Orca-Ordnern (z. B. das Druckerprofil unter `resources/profiles/D5X*`,
`tests/d5x/`) stehen in Abschnitt 5 unter „Neue Dateien in Orca-Ordnern“.

## 1. Basis und Remotes
| | |
| --- | --- |
| Orca-Basis | Tag `v2.5.3` = Commit `40c05129f566f3aef354ef4f9a6b3761fc678365` (2026-11-28, „OrcaSlicer V2.5.3 Official Release“) |
| `upstream` | `https://github.com/SoftFever/OrcaSlicer.git` (das Projekt heißt auf GitHub inzwischen `OrcaSlicer/OrcaSlicer`; die alte Adresse wird weitergeleitet) |
| `origin` | `https://github.com/tomden234/D5XSlicer.git` (privat, maßgebliche Quelle) |

`upstream` wird nur gelesen (fetch), nie beschrieben. Eingespielt werden ausschließlich
**stabile Release-Tags** (`vX.Y.Z`, kein `-alpha`, `-beta`, `-rc`, nicht `nightly-builds`,
nie `upstream/main`).

## 2. Branches
- `main`: Integrationszweig = Orca-Release plus alle freigegebenen D5X-Änderungen. Nur per Pull Request.
- `ap<Nr>-<kurzname>`: ein Arbeitspaket, Pull Request gegen `main`.
- `upstream-sync/vX.Y.Z`: ein Orca-Update, Pull Request gegen `main`.

## 3. Merge oder Rebase? Empfehlung: Merge des Release-Tags
| | Merge (`git merge vX.Y.Z`) | Rebase der D5X-Commits auf `vX.Y.Z` |
| --- | --- | --- |
| Veröffentlichte Historie | bleibt unverändert | wird umgeschrieben, Force-Push auf `main` nötig |
| Offene AP-Branches (mehrere KIs parallel) | arbeiten normal weiter, holen `main` per Merge | müssen alle neu aufgesetzt werden |
| Konflikte | einmal pro Update, im Merge-Commit | pro D5X-Commit erneut, bei jedem Update |
| Übersicht über D5X-Änderungen | `git diff vX.Y.Z main` und die Liste unten | lineare Patch-Reihe |
| Nachvollziehbarkeit | Merge-Commit „Merge OrcaSlicer vX.Y.Z“ zeigt, welche Orca-Version drin ist | nur über Basis-Commit |

**Empfehlung: Merge.** `main` ist geteilt (Tom, Hendrik, mehrere KI-Branches gleichzeitig) und
die gesicherten `git bundle`-Dateien sollen gültig bleiben; ein Rebase würde beides brechen.
Die Übersicht, die ein Rebase bieten würde, liefert die Dateiliste in Abschnitt 5 zusammen mit
`git diff`. Empfohlen: `git config rerere.enabled true`, damit Git gelöste Konflikte wiedererkennt.
Rebase nur für eigene, noch nicht gepushte AP-Branches.

## 4. Ablauf je Orca-Update (Tom entscheidet pro Update)
1. Neue Version prüfen:
   ```
   git fetch upstream --tags
   git tag --list "v*" --sort=-creatordate | Select-Object -First 10      # PowerShell
   ```
   Release-Notes auf GitHub lesen (Neuerungen, Profil- und 3MF-Änderungen, Bugfixes).
2. **Tom entscheidet**: einspielen ja/nein. Entscheidung im PR oder in `ANTWORTEN.md` festhalten.
3. Sync-Branch anlegen und Tag mergen:
   ```
   git switch main
   git pull origin main
   git switch -c upstream-sync/vX.Y.Z
   git merge --no-ff -m "Merge OrcaSlicer vX.Y.Z" vX.Y.Z
   ```
4. Konflikte lösen. Konflikte darf es nur in den Dateien aus Abschnitt 5 geben. Bei jeder Datei
   prüfen, ob der D5X-Einhängepunkt noch an der richtigen Stelle sitzt (`git grep -n "D5X:"`).
5. Prüfen, dass keine unbekannten Orca-Dateien verändert sind (Ausgabe muss der Liste in
   Abschnitt 5 entsprechen) und dass alle Eingriffe mit `D5X_ENABLE=OFF` verschwinden:
   ```
   git diff --stat vX.Y.Z HEAD -- . ":(exclude)src/d5x" ":(exclude)resources/d5x" ":(exclude)d5x_services" ":(exclude)docs/d5x"
   python src/d5x/tests/check_off_identical.py vX.Y.Z
   ```
   Das Skript löst `#ifdef D5X_ENABLE … #else … #endif` und `if (D5X_ENABLE) … endif ()` so auf,
   als wäre die Option aus, und vergleicht mit dem Orca-Tag. Erwartet: „OK, identical with
   D5X_ENABLE=OFF“. Dafür müssen Einhängepunkte genau diese einfachen Formen nutzen.
6. Neue Orca-Workflows abschalten (Abschnitt 6) und in `docs/d5x/UPSTREAM.md` die Basis
   (Abschnitt 1) auf `vX.Y.Z` setzen.
7. Pushen, CI „D5X Windows build check“ läuft über den Pull Request; ändert das Update `deps/`,
   danach die CI einmal manuell auf `main` starten, damit der Abhängigkeits-Cache neu entsteht.
8. Pull Request `upstream-sync/vX.Y.Z` → `main`; Tom prüft und merged. Danach holen alle offenen
   AP-Branches `main` per Merge.

## 5. Geänderte Orca-Dateien (außerhalb der D5X-Ordner)
Jeder Eingriff ist mit `// D5X:` bzw. `# D5X:` markiert. Mit `D5X_ENABLE=OFF` ist jeder davon wirkungslos.

| Datei | Stelle | Änderung | Begründung | Seit |
| --- | --- | --- | --- | --- |
| `CMakeLists.txt` | nach `option(SLIC3R_ASAN …)` | `option(D5X_ENABLE … OFF)` | Schalter für alle D5X-Erweiterungen; Standard OFF = Orca-Build | AP0 |
| `CMakeLists.txt` | nach `SLIC3R_DESKTOP_INTEGRATION` | `add_definitions(-DD5X_ENABLE)` nur wenn ON | Makro für die `#ifdef`-Einhängepunkte im C++-Code | AP0 |
| `CMakeLists.txt` | nach `add_subdirectory(src)` | `add_subdirectory(src/d5x)` nur wenn ON | bindet die D5X-Module ein | AP0 |
| `src/slic3r/GUI/GUI_App.cpp` | Include-Block | `#include "d5x/AppIdentity.hpp"` nur wenn ON | Name des Datenordners | AP0 |
| `src/slic3r/GUI/GUI_App.cpp` | `GUI_App::init_app_config()` | `SetAppName(D5X::DATA_DIR_NAME)` und `SetAppDisplayName(SLIC3R_APP_NAME)` statt `SetAppName(SLIC3R_APP_KEY)` | eigener Datenordner unter Windows (`%APPDATA%\D5XSlicer`) und macOS; installiertes OrcaSlicer bleibt unberührt; Anzeigename bleibt gleich | AP0 |
| `src/libslic3r/utils.cpp` | Include-Block | `#include "d5x/AppIdentity.hpp"` nur wenn ON | wie oben | AP0 |
| `src/libslic3r/utils.cpp` | `default_data_dir()` (nur Linux) | `xdg_config_dir(D5X::DATA_DIR_NAME)` | eigener Datenordner unter Linux (`~/.config/D5XSlicer`) | AP0 |
| `src/libslic3r/GCode/ToolOrdering.cpp` | Include-Block | `#include "d5x/cmyk/MixPlanner.hpp"` nur wenn ON | Schichtplaner für Mixed-Filament-Slots (CMYK-Farbdruck) | AP12 |
| `src/libslic3r/GCode/ToolOrdering.cpp` | `ToolOrdering::resolve_mixed_filaments()`, vor der Schichtschleife | `PickPolicy` mit `default_tolerance_layers()` (Umgebungsvariable `D5X_CMYK_TOLERANCE`, Standard 1), Werkzeuge der Vorschicht | weniger Werkzeugwechsel, wenn mehrere Mischbereiche in einer Schicht liegen (`docs/d5x/CMYK_FARBDRUCK.md` 4.3) | AP12 |
| `src/libslic3r/GCode/ToolOrdering.cpp` | dieselbe Funktion, Anfang jeder Schicht | Liste der nicht gemischten Werkzeuge der Schicht | wie oben | AP12 |
| `src/libslic3r/GCode/ToolOrdering.cpp` | dieselbe Funktion, Zweig „Deficit Round-Robin“ (ohne Unterschichten) | nach Orcas Wahl `sel` → `D5X::Cmyk::pick_component(...)` (nicht für Gradient-Slots); gewähltes Werkzeug merken; nach der Schicht `lt.extruders` als Vorschicht merken. Toleranz 0 = Orcas Wahl | wie oben; Mischverhältnis bleibt (Guthaben beschränkt), nur die Streifenfolge ändert sich | AP12 |
| `src/libslic3r/FilamentMixer.cpp` | Include-Block und `blend_color_multi()`, nach Orcas Messwert-Tabelle | `D5X::Cmyk::display_color(...)` nur wenn ON, bei leerem Ergebnis weiter wie Orca | Mischfarben in Seitenleiste, 3D-Ansicht und Orcas Rezeptsuche zeigen die AP12-Vorhersage (Hybrid) statt Orcas Formel | AP12 |

Verlinkung: `d5x_cmyk` wird aus `src/d5x/cmyk/CMakeLists.txt` mit
`target_link_libraries(libslic3r PRIVATE d5x_cmyk)` an libslic3r gehängt (keine Änderung an Orcas
CMake-Dateien, nur mit `D5X_ENABLE=ON`).
| `src/slic3r/GUI/MainFrame.cpp` | Include-Block (nach `NetworkTestDialog.hpp`) | `#include "d5x/color/gui/ColorToolsDialog.hpp"` nur wenn ON | Dialog „DTC (5X) colour tools“ | AP4 |
| `src/slic3r/GUI/MainFrame.cpp` | `MainFrame::init_menubar_as_editor()`, Menü „Bearbeiten“ nach „Deselect All“ | Trenner + Eintrag „DTC (5X) colour tools…“ → `D5X::Color::ColorToolsDialog::show_dialog(this)`, dazu `schedule_screenshot(this)` (wirkt nur mit Umgebungsvariable `D5X_COLOR_TOOLS_SCREENSHOT`, Doku-/Testaufnahmen) nur wenn ON | Farbwerkzeuge (Farbreduktion, Regler Farbtreue ↔ Wechsel, Mischfarben, Werkzeugzuordnung G9); Platzhalter-Ort bis AP3 (D2: im Mal-Gizmo) | AP4 |
| `src/libslic3r/CMakeLists.txt` | nach `if(SLIC3R_PROFILE) … endif()` | `target_link_libraries(libslic3r PUBLIC d5x_multinozzle)` nur wenn ON | die Mehrdüsen-Einhängepunkte rufen das reine D5X-Modul `src/d5x/multinozzle` auf (keine Rückabhängigkeit auf libslic3r) | AP11 |
| `src/libslic3r/PrintObject.cpp` | Include-Block | `#include "d5x/multinozzle/OrcaAdapter.hpp"` nur wenn ON | Mehrdüsen-Slicing (`docs/d5x/MEHRDUESEN.md`) | AP11 |
| `src/libslic3r/PrintObject.cpp` | `PrintObject::update_slicing_parameters()` | Werkzeugliste für `SlicingParameters::create_from_config()` aus `layer_height_tools_of_object()` statt `object_extruders()` | ein Werkzeug, das nur kombinierte Füllung druckt (z. B. 1,0-mm-Düse), begrenzt die Schichthöhe nicht mehr (Orca: Schnittmenge aller Düsen) | AP11 |
| `src/libslic3r/PrintObject.cpp` | `PrintObject::slicing_parameters()` (statisch, Schichthöhen-Editor) | zusätzlicher D5X-Block nach `sort_remove_duplicates(object_extruders)`: dieselbe Regel | Editor und adaptive Schichthöhe sehen dieselben Grenzen wie das Slicen | AP11 |
| `src/libslic3r/PrintObject.cpp` | `PrintObject::combine_infill()` | Grenze der kombinierten Schicht aus `region_combination_limit()` (Düse des Werkzeugs, das die kombinierte Fläche druckt; bei grober Düse höchstens deren `max_layer_height`) und Gruppierung aus `plan_infill_combination()` (gleiche Schleife wie Orca) | „infill combination“ werkzeugübergreifend: Orca nahm die kleinere Düse von Füllung und Massivfüllung (0,4 mm) – die 1,0-mm-Füllung wurde nie kombiniert. Bei gleichen Düsen identisch mit Orca | AP11 |
| `src/libslic3r/Print.cpp` | Include-Block | `#include "d5x/multinozzle/OrcaAdapter.hpp"` nur wenn ON | wie oben | AP11 |
| `src/libslic3r/Print.cpp` | `Print::validate()` nach der Prüfung „No extrusions“ | Warnungen aus `check_assignment()` (Düse passt nicht zur Schichthöhe, grobe Füllung ohne Kombination, Kombination < 2 Schichten); nur Warnungen, kein Abbruch | Mehrdüsen-Einstellungen sichtbar prüfen | AP11 |
| `src/libslic3r/PrintConfig.cpp` | `validate(const FullPrintConfig&, bool)`, Schleife über die Linienbreiten | Obergrenze von `bridge_line_width` bei Prozentwert = größte statt kleinste Düse (hinter `#ifdef D5X_ENABLE`) | der Standardwert 100 % wird mit der Düse des druckenden Werkzeugs aufgelöst; Orca verglich ihn (größte Düse 1,0 mm) mit der kleinsten (0,2 mm), das Mehrdüsen-Profil ließ sich nicht slicen | AP11 |
| `tests/CMakeLists.txt` | nach `add_subdirectory(filament_group)` | `add_subdirectory(d5x/multinozzle)` nur wenn ON | Catch2-Tests des Mehrdüsen-Moduls mit Orcas Test-Fixtures | AP11 |
| `src/slic3r/CMakeLists.txt` | nach `target_link_libraries(libslic3r_gui …)` | `target_sources(libslic3r_gui … src/d5x/gui/FiveAxisPanel.*)` und `target_link_libraries(libslic3r_gui d5x_fiveaxis)` nur wenn ON | Reiter „5 Achsen“ und seine Algorithmenbibliothek (`src/d5x/fiveaxis`); `target_sources` statt `SLIC3R_GUI_SOURCES`, weil `source_group(TREE …)` nur Dateien unter `src/slic3r` erlaubt | AP7 |
| `src/slic3r/GUI/MainFrame.cpp` | Include-Block | `#include "d5x/gui/FiveAxisPanel.hpp"` und `#include "d5x/MachineFeatures.hpp"` nur wenn ON | Reiter „5 Achsen“ | AP7 |
| `src/slic3r/GUI/MainFrame.cpp` | `MainFrame::init_tabpanel()`, vor `//BBS add pages` (Device) | `m_tabpanel->AddPage(D5X::TAB_ID_FIVE_AXIS, new D5X::FiveAxisPanel(…), _L("5 Axes"), "d5x_tab_five_axis")` nur wenn ON, Editor und I1 Kippen erlaubt (`D5X::MachineFeatures::current().tilting()`, seit 2026-12-03 festes Bett: Reiter fehlt) | eigener Reiter (E3) | AP7 |
| `src/slic3r/GUI/MainFrame.cpp` | `MainFrame::update_layout()`, nach dem Einfügen von „Preview“ | Reiter „5 Axes“ zwischen „Prepare“ und „Preview“ verschieben, nur wenn ON | Reiterfolge (D2-F4, K14) | AP3 |
| `src/slic3r/GUI/MainFrame.cpp` | Include-Block | `#include "d5x/printer_hub/gui/PrinterHubPanel.hpp"` nur wenn ON | Reiter „Druckerzentrale“ | AP2 |
| `src/slic3r/GUI/MainFrame.cpp` | `MainFrame::init_tabpanel()`, nach dem Reiter „Project“ | `D5X::hub::gui::add_printer_hub_tab(m_tabpanel)` nur wenn ON | fügt den Reiter „Druckerzentrale“ nach Orcas Reiter „Gerät“ ein (`PositionAfter({"monitor_web", "monitor", "preview"})`); Orcas `show_device()` und die Plugin-Reiter lassen ihn unberührt | AP2 |
| `src/slic3r/GUI/MainFrame.cpp` | Include-Block (nach `d5x/MachineFeatures.hpp`) | `#include "d5x/toolheads/gui/ToolheadsPanel.hpp"` nur wenn ON | Reiter „Werkzeugköpfe“ | UI Toolheads |
| `src/slic3r/GUI/MainFrame.cpp` | `MainFrame::update_layout()`, nach dem Verschieben des Reiters „5 Axes“ | `D5X::Toolheads::insert_toolheads_tab(m_tabpanel, prepare_pos + 1)` nur wenn ON | Reiter „Werkzeugköpfe“ direkt nach „Prepare“ (Filament, Düse, Spulen, Zwecke, Detailerkennung). Der Reiter nutzt nur öffentliche Orca-Schnittstellen (u. a. `Tab::load_config`/`save_preset`, `Sidebar::combos_filament`, `PresetBundle::set_filament_preset`, `PartPlate`, `ObjectList`); weitere Orca-Dateien sind nicht geändert | UI Toolheads |
| `src/slic3r/GUI/Plater.cpp` | Include-Block | `#include "d5x/printer_hub/gui/PrinterHubPanel.hpp"` nur wenn ON | Behälterwarnung | AP13 |
| `src/slic3r/GUI/Plater.cpp` | `Plater::send_gcode_legacy()`, nach der Prüfung des PrintHost | Aufruf `confirm_station_bin()` nur wenn ON | warnt vor dem Senden, wenn der Pelletbehälter der Prime-Station nicht reicht | AP13 |
| `src/slic3r/Utils/PrintHost.hpp` | `struct PrintHostJob` | Feld `d5x_on_success` (samt Move-Konstruktor/-Zuweisung), nur wenn ON | Rückruf nach erfolgreichem Upload | UI Toolheads |
| `src/slic3r/Utils/PrintHost.cpp` | `PrintHostJobQueue::priv::perform_job()`, im Erfolgszweig | Aufruf von `d5x_on_success`, nur wenn ON | Filament wird nur nach erfolgreichem Senden abgebucht, genau einmal je Sendeauftrag | UI Toolheads |
| `src/slic3r/GUI/Plater.cpp` | Include-Block und `send_gcode_legacy()` vor `export_gcode()` | `upload_job.d5x_on_success = D5X::Toolheads::booking_for_send(…)`, nur wenn ON | merkt sich beim Senden den Verbrauch der Platte (`d5x/toolheads/gui/SpoolBooking`) | UI Toolheads |

Zusätzlich hängt `src/d5x/printer_hub/CMakeLists.txt` (D5X-Ordner) die GUI-Quellen `src/d5x/printer_hub/gui/*`
mit `target_sources(libslic3r_gui …)` an Orcas GUI-Bibliothek und linkt die Kernbibliothek `d5x_printer_hub` hinein
(AP2, nur bei `D5X_ENABLE=ON`). Bei Orca-Updates prüfen (Signaturen/Verhalten): `Notebook::InsertPage/PositionAfter/
SelectPageByName`, Reiter-Namen `monitor`/`monitor_web`/`preview`, `Plater::send_gcode_legacy`, `PrintHost::get_print_host`,
`Moonraker::upload` (Antwortformat, `print=true`), `PhysicalPrinterDialog`, `WebView::CreateWebView/LoadUrl`,
`GUI_App::current_language_code_safe`, Optionen `print_host`, `printhost_apikey`, `host_type`.
| `src/slic3r/plugin/host/PluginHost.cpp` | Include-Block | `#include "d5x/plugin/D5XHostBindings.hpp"` nur wenn ON | Python-Modul `orca.host.d5x` | AP5 |
| `src/slic3r/plugin/host/PluginHost.cpp` | Ende von `PluginHost::RegisterBindings()` | `D5X::register_host_bindings(host)` nur wenn ON | einzige Schreib-Operation für Plugins: KI-Teileerkennung schreibt Teile als Farbbemalung (`apply_segment_labels`), dazu `selected_object()`; Orcas Host-API ist sonst nur lesend. **Noch nicht kompiliert** (Stand 2026-12-02) | AP5 |

Zusätzlich hängt `src/d5x/CMakeLists.txt` (D5X-Ordner, keine Orca-Datei) mit `target_sources(libslic3r_gui …)`
die AP5-Quellen `src/d5x/segmentation/SegmentPaint.*` und `src/d5x/plugin/D5XHostBindings.*` an Orcas
GUI-Bibliothek; das passiert nur bei `D5X_ENABLE=ON`. Bei Orca-Updates prüfen: `TriangleSelector::set_facet`,
`FacetsAnnotation::set`, `Plater::TakeSnapshot`, `Plater::changed_object`, `ObjectList::update_info_items`,
`GLGizmosManager::reset_all_states`, `PluginHostUi::run_on_ui_thread` (Signaturen/Verhalten).
| `src/slic3r/GUI/Widgets/StateColor.cpp` | Include-Block, vor und in `darkModeColorFor2()`, in `lightModeColorFor()` | erst D5X-Farbtabelle (`src/d5x/theme`), dann Orcas Tabelle | Farben des D5X-Themes hell und dunkel; Werte aus `resources/d5x/themes/d5x_theme.json` | AP3 |
| `src/slic3r/GUI/Widgets/TabCtrl.cpp` | `doRender()`, Unterstrich des aktiven Reiters | Farbe über `StateColor::darkModeColorFor()` | Petrol statt Türkis | AP3 |
| `src/slic3r/GUI/BitmapCache.cpp` | Include-Block, `load_svg()` vor `new_color` | `D5X::Theme::add_svg_replacements()` | Akzentfarben in den Symbolen | AP3 |
| `src/libslic3r/Color.hpp` | `ColorRGB::ORCA()`, `ColorRGBA::ORCA()` | Petrol statt Türkis | Akzent im 3D-Fenster | AP3 |
| `src/slic3r/GUI/ImGuiWrapper.cpp` | `COL_GREEN_LIGHT`, `COL_ORCA_DARK`, `COL_ORCA_HOVER`, `COL_ORCA_HOVER_DARK` | Petrol statt Türkis | Akzent in den Fenstern über der 3D-Ansicht | AP3 |
| `src/libslic3r/utils.cpp` | `var()` | Bild aus `resources/d5x/images/` hat Vorrang vor `resources/images/` | Logo und Startbild, ohne Orca-Dateien zu ändern | AP3 |
| `src/slic3r/GUI/Widgets/Label.cpp` | `sysFont()`, `initSysFont()` | Schrift Source Sans statt HarmonyOS Sans | D2-F6 | AP3 |
| `src/slic3r/GUI/ImGuiWrapper.cpp` | `init_font()` | Source Sans mit Orcas Schrift als Ersatz für fehlende Zeichen | D2-F6 | AP3 |
| `src/slic3r/GUI/Plater.cpp` | Include-Block, Ende von `Sidebar::Sidebar()`, Titelleisten, `set_project_name()`, `update_title_dirty_status()` | `D5X::Theme::setup_sidebar()`, Kartenfarbe, Fenstertitel | V3-Layout (D2-F1), Name | AP3 |
| `src/slic3r/GUI/MainFrame.cpp`, `src/slic3r/GUI/AboutDialog.cpp` | Include-Block, Hilfe-Menü „Über“, Datei-Menü „Beenden“, `SettingsDialog`, `AboutDialog::AboutDialog()` | `D5X_MENU_APP_NAME` / `D5X_ABOUT_APP_NAME` = `D5X::DISPLAY_NAME` nur wenn ON, sonst wie Orca | Name „DTC (5X)“ in Menüs und Dialogtiteln | AP3 |
| `src/slic3r/GUI/AuiMgr.cpp` | `sidebar_pane_info()` | Seitenleiste 47 statt 39 em breit | Platz für die Symbolleiste | AP3 |
| `src/slic3r/GUI/ParamsPanel.cpp` | `m_top_panel` | Titelleiste in Kartenfarbe | V3-Layout | AP3 |
| `src/slic3r/GUI/OG_CustomCtrl.cpp` | `m_v_gap` (2 Stellen) | 1,6 statt 1,2 em | größere Zeilen (D2-F1) | AP3 |
| `src/slic3r/GUI/GLCanvas3D.cpp` | `DEFAULT_BG_LIGHT_COLOR(_DARK)` | Hintergrund der 3D-Ansicht | Farben aus V3 | AP3 |
| `src/slic3r/GUI/MainFrame.cpp` | `update_side_button_style()` | Druckknopf orange | D2-F3 | AP3 |
| `src/slic3r/GUI/AMSDryControl.cpp` | Fenstersymbol | `d5x/images/D5XSlicer.ico` statt `images/OrcaSlicerTitle.ico`, nur wenn ON | eigenes Programmsymbol | AP3 |
| `src/slic3r/GUI/AmsMappingPopup.cpp` | Fenstersymbol | `d5x/images/D5XSlicer.ico` statt `images/OrcaSlicerTitle.ico`, nur wenn ON | eigenes Programmsymbol | AP3 |
| `src/slic3r/GUI/DeviceErrorDialog.cpp` | Fenstersymbol | `d5x/images/D5XSlicer.ico` statt `images/OrcaSlicerTitle.ico`, nur wenn ON | eigenes Programmsymbol | AP3 |
| `src/slic3r/GUI/SafetyOptionsDialog.cpp` | Fenstersymbol | `d5x/images/D5XSlicer.ico` statt `images/OrcaSlicerTitle.ico`, nur wenn ON | eigenes Programmsymbol | AP3 |
| `src/slic3r/GUI/Widgets/WebView.cpp` | Include-Block, `CreateWebView()` | `add_web_theme()` | Farben und Startseite (D2-F7) | AP3 |
| `src/slic3r/GUI/GUI_App.cpp` | Include-Block, `handle_web_request()` | `handle_web_command()` | Karten der Startseite öffnen Reiter | AP3 |
| `src/slic3r/GUI/GUI_App.cpp` | Include-Block, `GUI_App::on_init_inner()` vor `preset_updater = new PresetUpdater()` | `#include "d5x/DefaultPrinter.hpp"` und `D5X::ensure_default_printer(*app_config)` nur wenn ON | DTC immer installiert; fehlte er, wird er Standarddrucker (rundes Delta-Bett statt Orcas eckigem Standarddrucker), Tom 2026-12-03 | Delta-Tempo |
| `src/slic3r/GUI/GUI_App.cpp` (WM_INPUT), `src/slic3r/GUI/Mouse3DController.cpp` | D5X: 3D mouse raw input reads the whole block (several reports per message), redraws at once, logs detection and the first report | Tom 2026-12-03, SpaceMouse |
| `src/slic3r/GUI/PrinterWebView.cpp/.hpp`, `MainFrame.cpp` (RegisterRawInputDevices), `GUI_App.cpp` (WM_INPUT) | D5X: SpaceMouse reaches the device page as `window.d5xSpaceMouse(t, r)` while it is shown; raw input also while the WebView2 page has the focus (RIDEV_INPUTSINK) | Tom 2026-12-03, twin 3D view |
| `src/slic3r/GUI/PrinterWebView.cpp/.hpp` (OnError) | D5X: the printer page is reloaded every 5 s while the printer is offline, so the device tab connects by itself | Tom 2026-12-03, phantom printer always connected |
| `src/slic3r/GUI/Plater.cpp` | `Sidebar::Sidebar()`, `update_filaments_area_height()`, `update_mixed_filament_list()`, `msw_rescale()`, Layout-Aktualisierung nach dem Andocken | `setup_sidebar()` mit `SidebarSections`, `refit_sidebar()`, Mindestbreite 45 em, `d5x_limit_sidebar_width()` | Seitenleiste passt sich der Fenstergröße an | UI |
| `src/slic3r/GUI/AuiMgr.cpp/.hpp` | neue Methode `d5x_limit_sidebar_width()` | Breite der Seitenleiste: Mindestbreite, höchstens 45 % des Fensters, gezogene Breite wird gemerkt (`d5x_sidebar_width`) | Seitenleiste ziehbar ohne Abschneiden | UI |
| `src/slic3r/GUI/ParamsPanel.cpp/.hpp` | `create_layout()`, `msw_rescale()`, Mode-Zeile | Modus-Auswahl in voller Breite, Tempo-Leiste (`d5x/speed`, vier Kacheln mit Druckzeit; liest nur `PartPlate::get_slice_result()`, keine weitere Orca-Änderung), Mindestbreite 30 statt 40 em | Bedienbarkeit | UI |
| `src/slic3r/GUI/Widgets/SwitchButton.cpp`, `Tab.cpp`, `ParamsPanel.cpp`, `GUI_App.cpp` | `ModeSwitchButton`, `mode_to_selection`, `saved_mode_from_string`, `get_saved_mode` | Segmentschalter „Einfach / Experte“ (zwei Stufen; „Einfach“ = Orca-Stufe „Erweitert“, Start auf „Einfach“; Entwicklermodus: „Entwickler“) statt Punkt-Schieber | Toms Wahl 2026-12-15 (Menü 8) | UI |
| `src/libslic3r/PrintConfig.cpp` | `PrintConfigDef::PrintConfigDef()` | Liste `to_simple` / `to_expert`: wichtige Experten-Optionen (Tempo erste Schicht, Stütz-Interface, Kühlung) in „Einfach“, übrige Experten-Optionen nur in „Experte“ | Toms Wahl 2026-12-15 (Teil 2) | UI |
| `src/slic3r/GUI/Widgets/TabCtrl.cpp/.hpp` | `SetWrapRows()`, `relayout()`, `doRender()` | Reiter brechen in weitere Zeilen um | kein Reiter wird abgeschnitten | UI |
| `src/slic3r/GUI/Tab.cpp` | Aufbau der Prozessseite, Entwicklermodus | Umbruch der Reiter, altes Modus-Symbol entfällt, Schalter bleibt im Entwicklermodus bedienbar | wie oben | UI |
| `src/slic3r/GUI/Widgets/Label.cpp` | Include-Block, `sysFont()` | Schriftgröße mal Oberflächengröße (`d5x/theme/UiScale.hpp`) | Oberfläche 90/100/115/130 % | UI |
| `src/slic3r/GUI/GUI_Utils.hpp` | Include-Block, `update_em_unit()` | em-Einheit mal Oberflächengröße | wie oben | UI |
| `src/slic3r/GUI/GUI_App.cpp` | Include-Block, `on_init_inner()` vor `Label::initSysFont()` und nach `mainframe->Show(true)` | Einstellung `d5x_ui_scale` lesen; `ensure_twin_running()` | Oberflächengröße; Digital Twin startet selbst | UI |
| `src/slic3r/GUI/PrinterWebView.cpp/.hpp` | `Show()`, neue Methode `d5x_reload_if_offline()` | startet den Digital Twin beim Öffnen des Geräte-Reiters und lädt die Seite, sobald er antwortet | Digital Twin startet selbst | UI |
| `tests/CMakeLists.txt` | D5X-Block | `add_subdirectory(d5x/speed)` nur wenn ON | Catch2-Test der Tempo-Stufen | UI |
| `src/CMakeLists.txt` | nach `configure_file(… OrcaSlicer.rc.in …)` | eigene `.rc`-Datei nur wenn ON | Programmsymbol | AP3 |

Neue Dateien in Orca-Ordnern (erzeugen beim Merge keine Konflikte, aber hier gelistet, damit nichts übersehen wird):

| Datei | Zweck | Seit |
| --- | --- | --- |
| `.github/workflows/d5x_build_windows.yml` | eigene CI: Windows-Build-Prüflauf mit Cache | AP0 |
| `resources/profiles/D5X.json` | Index des Hersteller-Bündels D5X (Druckerprofil DTC). Bei jeder Profiländerung `version` erhöhen (Orca-Regel, sonst übernimmt ein installiertes Programm die Änderung nicht) | AP1 |
| `resources/profiles/D5X/**` | Drucker-, Prozess-, Filamentprofile, Bettmodell, Textur, Cover (`docs/d5x/DRUCKERPROFIL.md`). Reine Daten: auch bei `D5X_ENABLE=OFF` im Programm sichtbar | AP1 |
| `tests/d5x/**` | Python-Tests der D5X-Daten (pytest), nicht Teil des CMake-Builds; seit AP12 auch `test_cmyk_tools.py` | AP1 |

Hinweise zu AP4 (Farbwerkzeuge, `src/d5x/color`):
- Kein Eingriff in libslic3r: Die Bemalung wird nur über öffentliche Orca-APIs gelesen und geschrieben
  (`TriangleSelector::get_facets_strict`, `remap_triangle_state`, `bucket_fill_select_triangles`,
  `seed_fill_apply_on_triangles`, `ModelVolume::mmu_segmentation_facets`). Ändert Orca diese Funktionen,
  meldet es der Selbsttest `ctest -R "^d5x_color_bridge$"`.
- Mischfarben nutzen Orcas „Mixed Filament“-Plätze (`filament_is_mixed`, `filament_mixed_components`,
  `filament_mixed_sublayer_ratios`, `Sidebar::ensure_mixed_filament`) unverändert.
- Rezept-Metadaten (I4-Entwurf) liegen als Modell-Metadatum `D5X_MixRecipes` in `3D/3dmodel.model`;
  `bbs_3mf.cpp` schreibt/liest beliebige `model_info->metadata_items` schon heute (keine Änderung nötig).
- Die Texte des Dialogs (`_L(...)`) stehen noch nicht in `localization/i18n/list.txt` (Orca-Datei; das
  OFF-Prüfskript würde die Änderung melden). Nachtragen zusammen mit den deutschen Übersetzungen (AP3).
| `tests/d5x/**` | Python-Tests der D5X-Daten (pytest), nicht Teil des CMake-Builds | AP1 |
| `tests/d5x/speed/**` | UI: Catch2-Tests der Tempo-Stufen (`d5x_speed_tests`, CTest `d5x_speed`), nur mit `D5X_ENABLE=ON` gebaut | UI |
| `tests/d5x/multinozzle/**` | AP11: Catch2-Tests (`d5x_multinozzle_tests`, CTest `d5x_multinozzle`), nur mit `D5X_ENABLE=ON` gebaut; nutzt `tests/fff_print/test_helpers.cpp` | AP11 |
| `tests/d5x/test_multinozzle_profiles.py` | AP11: pytest der Mehrdüsen-Profile (`DTC Mixed nozzles`, `0.20mm Mixed Infill`, `0.12mm Mixed Detail`) | AP11 |
| `src/slic3r/GUI/Plater.cpp` | `Sidebar::Sidebar()` (Klapp-Funktionen der Titel Drucker und Filament), `add_mixed_filament()`, `jump_to_option()`, `jump_to_object()`, `can_search()` | kein Einklappen mehr; passende Seite der Seitenleiste zeigen; Mischfilamente nach dem Anlegen aufklappen | Seitenleiste mit Reitern Drucker / Filament / Prozess, Mischfilamente sonst eingeklappt | UI |
| `src/slic3r/GUI/ParamsPanel.cpp` | Include-Block, `switch_to_object()` | `D5X::Theme::show_sidebar_tab(PROCESS_TAB)` | Objekteinstellungen liegen auf der Seite Prozess | UI |
| `src/slic3r/GUI/GLCanvas3D.cpp/.hpp` | `get_top_toolbar_width/height()`, `get_main_toolbar_height()`, neu `get_gizmo_toolbar_left/top()`, `_check_and_update_toolbar_icon_scale()`, Trennlinien, Montage-Leiste, `_is_mouse_over_top_toolbar()`, Fenster unter der Leiste, `_overlay_signature()` | zwei Zeilen (oben Hauptleiste, darunter Gizmos), wenn die Symbole sonst unter 90 % ihrer Größe schrumpfen würden | keine winzigen Symbole in schmalen Fenstern | UI |
| `src/slic3r/GUI/Gizmos/GLGizmosManager.cpp` | `get_gizmo_from_mouse()`, `do_render_overlay()` | Lage der Gizmo-Leiste aus `GLCanvas3D`; Eingabefenster unter beiden Zeilen | zweizeilige Werkzeugleiste | UI |
| `src/slic3r/GUI/GUI_App.cpp` | Include-Block, `on_init_inner()` (vor `init_label_colours()` und vor der zweiten Prüfung des Dunkelmodus) | `D5X::Theme::apply_color_mode_at_start()` | Vorgabe „wie Windows“, wählbar immer hell / immer dunkel (`d5x_color_mode`; `dark_color_mode` bleibt der wirksame Wert) | UI |
| `src/slic3r/GUI/Preferences.cpp` | Include-Block, `create_item_darkmode()` | Auswahlliste mit drei Einträgen statt Häkchen „Dunkelmodus“ | wie oben; auch über die Symbolleiste links erreichbar, Wechsel von Windows wird im Betrieb übernommen | UI |

Hinweise zu den Profildateien bei Orca-Updates:
- Orca prüft Profile mit `scripts/orca_profile_tool.py check` (und in der Orca-CI zusätzlich mit
  dem gebauten `OrcaSlicer_profile_validator`). Nach jedem Update `python scripts/orca_profile_tool.py
  check --vendor D5X` und `python -m pytest -p no:cacheprovider tests/d5x` laufen lassen: Die Tests
  lesen Optionsnamen, Enum-Werte und Profil-Optionslisten direkt aus `PrintConfig.cpp`/`Preset.cpp`
  und melden so umbenannte oder entfernte Orca-Optionen.
- Die D5X-Filamente erben von `OrcaFilamentLibrary` (`Generic … @System`); ändert Orca dort
  Temperaturen, ändern sie sich auch für den DTC (gewollt: „Werte aus den Orca-Generic-Profilen“).

Bewusst **nicht** geändert:
- `version.inc` (`SLIC3R_APP_KEY`, `SLIC3R_APP_NAME`): `SLIC3R_APP_KEY` benennt auch den
  Übersetzungskatalog (`OrcaSlicer.mo`, `GUI_App.cpp` `AddCatalog(SLIC3R_APP_KEY)`), den
  `Application`-Eintrag beim 3MF-Export (`3mf.cpp`, `SLIC3R_APP_KEY-<Version>`; der Import in
  `bbs_3mf.cpp` erkennt Orca-Projekte am Präfix `OrcaSlicer-`) und den Namen der
  Konfigurationsdatei (`AppConfig::config_path`). Eine Änderung dort hätte Übersetzungen und
  3MF-Kompatibilität berührt.
- Die Orca-Workflows (`.github/workflows/*.yml` außer `d5x_*`): unverändert, aber im GitHub-Repo
  abgeschaltet (Abschnitt 6). So entstehen beim Update keine Konflikte.

## 6. CI im privaten Repository
Private Repositories zahlen Runner-Zeit aus einem Monatskontingent. Stand der GitHub-Doku am
2026-12-02: Kontingent als Geldbetrag (GitHub Free 12 USD, Pro/Team 18 USD pro Monat), Preise
pro Minute Linux 2 Kerne 0,006 USD, **Windows 2 Kerne 0,010 USD** (also rund 1,7-fach Linux;
früher galt der Faktor 2), macOS 0,062 USD. Ohne hinterlegte Zahlungsmethode wird die Nutzung
gesperrt, sobald das Kontingent verbraucht ist (kein Geldrisiko, aber dann keine CI bis Monatsende).
Private Windows-Runner haben 2 Kerne, 8 GB RAM, 14 GB SSD; ein Job darf höchstens 6 h laufen.
Quellen: docs.github.com „GitHub Actions billing“, „GitHub-hosted runners“, „Actions limits“.

Die Orca-Workflows würden bei jedem Pull Request Windows-, Linux-, macOS- und Flatpak-Builds
starten (z. B. `build_all.yml`, `clang_tidy.yml`, `check_profiles.yml`, `shellcheck.yml`) und
das Kontingent sofort aufbrauchen. Deshalb:

1. Vor dem ersten Push: Settings → Actions → General → „Disable actions“.
2. Nach dem ersten Push: Actions wieder erlauben und sofort alle Orca-Workflows abschalten
   (PowerShell, im Repo-Ordner, `gh` angemeldet):
   ```
   Get-ChildItem .github/workflows/*.yml | Where-Object { $_.Name -notlike 'd5x_*' } |
     ForEach-Object { gh workflow disable $_.Name --repo tomden234/D5XSlicer }
   gh workflow list --all --repo tomden234/D5XSlicer
   ```
   Alle Orca-Workflows müssen danach als `disabled_manually` erscheinen, nur
   „D5X Windows build check“ als `active`. (Workflows, die nur per `workflow_call` aufgerufen
   werden, können eine Fehlermeldung liefern; das ist unkritisch.)
3. Nach jedem Orca-Update Schritt 2 wiederholen (neue Orca-Workflows sind sonst aktiv).

Eigene CI `.github/workflows/d5x_build_windows.yml`:
- Auslöser: manuell (Actions → „D5X Windows build check“ → Run workflow) und Pull Requests auf
  `main`, die Build-Dateien ändern (`src/`, `deps/`, `cmake/`, `CMakeLists.txt`, `version.inc`,
  `build_win.bat`, die Workflow-Datei; reine `.md`-Änderungen und die D5X-Python-Hilfsskripte
  `src/d5x/**/*.py` ausgenommen, seit AP1), nicht für Entwürfe
  (Draft-PRs). Kein Lauf bei Pushes.
- Job „deps“: Abhängigkeiten aus dem Cache (Schlüssel = Hash über `deps/**`) oder neu bauen und
  speichern. Job „build“: `build_win.bat -s -l -x` mit `-DD5X_ENABLE=ON`, ccache-Compilercache
  (ein Eintrag pro Ref, ältere werden gelöscht), Prüfung `D5X_ENABLE=ON` im CMake-Cache,
  Selbsttest `ctest -R "^d5x_"`. Optional (manuell) ein portables ZIP als Artefakt (3 Tage).
- Kostenschätzung (nicht gemessen): kalter Lauf (ohne Caches) etwa 3–5 h Windows-Zeit
  ≈ 1,80–3,00 USD; Lauf mit warmen Caches etwa 0,5–1,5 h ≈ 0,30–0,90 USD.
  Mit 12 USD also grob 10–30 Läufe pro Monat.
| `src/libslic3r/AppConfig.cpp` | `AppConfig::set_defaults()` | `default_page` = 1 (öffnet auf Vorbereiten, keine Startseite) | Toms Wahl Startseite C, 2026-12-15 | UI |
