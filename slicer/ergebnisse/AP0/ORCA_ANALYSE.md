# Orca-Analyse für D5XSlicer (AP0)

Basis: OrcaSlicer `v2.5.3` (Commit `40c05129f`), Arbeitskopie `C:\dev\D5XSlicer`.
Pfade relativ zum Repo, Zeilennummern gelten für v2.5.3 und verschieben sich bei Updates.

**Methode:** Fundstellen per Codesuche (grep) und Lesen der Stellen. Ein Teil der Suche lief über
drei Such-Unteragenten mit Auftrag „nur belegen, was im Code steht“; zentrale Aussagen habe ich
danach selbst im Code nachgeprüft (u. a. `gcfKlipper`, `htMoonraker`, Moonraker-Endpunkte,
WebSocket-Abo, `ExtruderMax = Extruder32`, `paint_color`, Kreis-Erkennung `circle_ransac`,
`psDelta` nur `comDevelop`, `wipe_tower_type()`, `nozzle_diameter_for_filament()`,
Schichthöhen-Schnittmenge in `Slicing.cpp`, `use_printer_agents` Standard `false`,
INDX-Doku). Was nur geschlossen und nicht gesehen wurde, ist als *(Schluss)* markiert.

Paketbezug: **AP1** Druckerprofil, **AP2** Druckerzentrale (Moonraker, Kameras, „Drucken“,
Anteach), **AP3** Theme/Branding, **AP4** Farbwerkzeuge, **AP11** Mehrdüsen-Slicing,
dazu Hinweise für AP12 (CMYK) und AP5 (KI-Teileerkennung).

## 1. Kurzfassung je Paket
- **AP1 (Profil):** Klipper-Flavor ist voll vorhanden; Rundbett = `printable_area` als Polygon
  (72 Punkte, Mittelpunkt 0,0), wird automatisch als Kreis erkannt. `printer_structure: delta`
  existiert, ist aber in der Oberfläche versteckt und ohne Wirkung; es gibt keine Delta-Kinematik
  im Slicer (nicht nötig, Klipper rechnet). Gute Vorlagen: `FLSun S1` (Klipper, Delta, Ø 320)
  und die **Prusa CORE One INDX 8T**-Profile (8 Werkzeuge, Bondtech-INDX-Prinzip).
- **AP2 (Druckerzentrale):** Zwei Wege existieren: der alte „Print Host“-Weg (`Moonraker`-Klasse,
  nur HTTP-Upload + Start) und die neue Printer-Agent-Architektur (`MoonrakerPrinterAgent`,
  REST + WebSocket-Status, Filament-Sync), Standard aber aus (`use_printer_agents=false`).
  Eine Kamera-URL für Moonraker-Drucker gibt es in C++ nicht; der Weg führt über
  `get_camera_url()` im Agenten oder ein Python-Plugin.
- **AP3 (Theme):** Orca-Türkis `#009688` steckt verteilt: Farbtabelle `StateColor.cpp`,
  SVG-Umfärbung in `BitmapCache.cpp`, `ColorRGB::ORCA()`, ImGui-Konstanten, 107 Literale in
  54 GUI-Dateien, 502 von 1182 SVGs, 20 Web-Dateien, `global.css`. Ein Theme braucht eine
  zentrale Farbquelle plus Ersetzung zur Ladezeit (wie heute schon für Dark Mode).
- **AP4 (Farbe):** Bemalung pro Dreieck in `TriangleSelector`, harte Grenze **32 Farben**,
  Speicherung als `paint_color`-Attribut pro Dreieck im 3MF. Segmentierung in
  `MultiMaterialSegmentation.cpp`, aufgerufen in `PrintObject::slice_volumes()`.
- **AP11 (Mehrdüsen):** Pro-Extruder-Vektoren (`nozzle_diameter`, `min/max_layer_height`,
  `extruder_type`, …) existieren; Linienbreite wird je Rolle aus der Düse des zugehörigen Filaments
  bestimmt; die **Schichthöhe ist pro Objekt eine**, begrenzt auf die Schnittmenge aller
  benutzten Düsen. Unterschiedliche Düsen mit Prime-Tower: nur Warnung „sehr experimentell“.
  Für „1,0 mm Füllung + 0,2 mm Schrift“ fehlen also verschiedene Schichthöhen je Werkzeug
  (Kombinieren von Schichten) – das ist der eigentliche Kern-Eingriff.
- **Werkzeugwechsel/Prime-Tower:** `change_filament_gcode` mit Platzhaltern
  (`previous_extruder`, `next_extruder`, `toolchange_z`, …), Tower Typ 2 (`WipeTower2`) für
  Nicht-Bambu-Drucker, Spülen in Infill/Objekte möglich, Tower abschaltbar. Toms Vermutung
  „kein Prime-Tower nötig“ ist mit Orca abbildbar (Tower aus, Spülen im Wechsel-Makro an der
  Abstreif-/Abfallposition wie beim INDX-Profil).

## 2. Klipper-G-Code-Flavor
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/PrintConfig.hpp:54` | `enum GCodeFlavor` → `gcfKlipper` | Klipper ist eigener Flavor; Schlüssel `"klipper"` (`PrintConfig.cpp:240`), Option `gcode_flavor` (`PrintConfig.cpp:4652`). | AP1: Profil setzt `gcode_flavor: klipper`. |
| `src/libslic3r/GCodeWriter.cpp:455-463, 475` | `GCodeWriter::set_acceleration_internal`, `append_klipper_accel_to_decel` | Beschleunigung als `SET_VELOCITY_LIMIT ACCEL=…` (optional `ACCEL_TO_DECEL`/`MINIMUM_CRUISE_RATIO`) statt `M204`. | AP1: Beschleunigungen kommen bei Klipper an; Grenzwerte in Klipper `printer.cfg`. |
| `GCodeWriter.cpp:142-157` | `GCodeWriter::apply_print_config` | Bei Klipper wird die Beschleunigungsgrenze min(Extrusion, X, Y), weil `SET_VELOCITY_LIMIT` für alle Bewegungen gilt. | AP1: Delta hat X=Y, unkritisch. |
| `GCodeWriter.cpp:491-498, 536-579` | `set_jerk_xy`, `set_accel_and_jerk` | Ruck als `SET_VELOCITY_LIMIT SQUARE_CORNER_VELOCITY=`; kombinierte Zeile nur für Klipper (aus `GCode.cpp:9491`, `10584`). | AP1. |
| `GCodeWriter.cpp:607-615` | `set_pressure_advance` | `SET_PRESSURE_ADVANCE ADVANCE=… EXTRUDER=extruder[N]` – pro Werkzeug adressiert. | AP1/AP11: Pressure Advance je Werkzeug; Extruder-Namen in Klipper müssen `extruder`, `extruder1`, … heißen *(Schluss aus Format)*. |
| `GCodeWriter.cpp:655-677` | `set_input_shaping` | `SET_INPUT_SHAPER …`. | AP1: optional. |
| `GCodeWriter.cpp:1486-1545` | `_retract` / `unretract` | Mit `use_firmware_retraction` `G10`/`G11` (flavor-unabhängig). | AP1. |
| `src/libslic3r/GCode.cpp:11552-11599`, `7665-8139` | `GCode::set_object_info`, Objekt-Start/Ende | Mit Option `exclude_object` (`PrintConfig.cpp:4715`): `EXCLUDE_OBJECT_DEFINE/START/END` für Klipper. | AP1: im Profil einschalten; AP2: Objekte in Mainsail/Druckerzentrale abbrechbar. |
| `GCode.cpp:4403-4408` | Start-G-Code | Bei Klipper fügt Orca keine eigenen Bett-/Düsentemperaturbefehle um den Start-G-Code ein. | AP1: Start-Makro (`PRINT_START`) muss Temperaturen selbst setzen. |
| `GCode.cpp:4007-4010` | Adaptive Bed Mesh | Erzwingt mindestens 4 Messpunkte je Achse bei Klipper. | AP1: Nivellierung nur bei 0° (B11). |
| `GCode.cpp:5461-5465` | `print_machine_envelope` | `M201/M203/M204`-Grenzen werden für Klipper nicht ausgegeben. | AP1: Grenzen gehören in die Klipper-Konfiguration. |
| `src/libslic3r/GCode/GCodeProcessor.cpp:4204-4212, 6681, 6933` | `process_SET_VELOCITY_LIMIT`, PA-Parser | Zeitschätzung versteht die Klipper-Befehle. | AP1: realistische Druckzeiten. |
| `src/libslic3r/GCode/WipeTower.cpp:721`, `WipeTower2.cpp:403/697/1436` | Tower-Code | Klipper: `M400` statt `G4 S0`. | – |
| – | – | **Nicht vorhanden:** `SET_RETRACTION`, `SET_PRINT_STATS_INFO` (nur in Profil-Makros unter `resources/profiles`), Klipper-eigene Vorschaubilder (Thumbnails sind generische `; thumbnail begin`-Blöcke, `GCode/Thumbnails.hpp:47-100`). | AP1: Schicht-Info per Makro `SET_PRINT_STATS_INFO` im Layer-G-Code (wie andere Profile). |

## 3. Rundbett, Delta und vorhandene Profile
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/PrintConfig.cpp:1035` | Option `printable_area` | Bett als Punkt-Polygon (`coPoints`), keine eigene Kreis-Option; dazu `printable_height` (:1156), `bed_custom_texture` (:1104), `bed_custom_model` (:1110). | AP1: Ø 420 mm als Kreis-Polygon, Höhe 500. |
| `src/libslic3r/BuildVolume.cpp:25-80` | `BuildVolume::BuildVolume` | Erkennt den Kreis aus den Punkten (`circle_ransac`, Toleranz 0,005 mm je Punkt, 3 mm je Kantenmitte) → Typ `Circle`; Kollisionsprüfung dann echt kreisförmig. | AP1: Punkte exakt auf dem Kreis erzeugen, sonst „Convex“. |
| `src/slic3r/GUI/BedShapeDialog.cpp:546-563` | `BedShapePanel::update_shape` | Kreis-Seite erzeugt 72 Punkte um (0,0); Kommentar: Anzahl muss zur Erkennung passen. Ursprung in der Bettmitte (negative Koordinaten). | AP1: 72-Punkte-Kreis, Ursprung Mitte (passt zu Klipper-Delta). |
| `src/slic3r/GUI/Plater.cpp:21822-21830`, `src/slic3r/GUI/3DBed.cpp:301-339`, `PartPlate.cpp:8204` | Bett-Modell/Textur | Bett-STL und -Textur aus Profil oder `PresetBundle::get_*_for_printer_model`. | AP1/AP3: eigenes Bettmodell (rund) und Logo-Textur. |
| `PrintConfig.hpp:563`, `PrintConfig.cpp:660, 4522-4537` | `printer_structure` / `psDelta` | Wert `delta` existiert, Option ist `comDevelop` (in der Oberfläche versteckt); Laufzeit-Abfragen prüfen nur `psI3` (z. B. `GCode.cpp:3006`). | AP1: im Profil setzen (Doku-Wert), ohne Funktion. |
| `src/libslic3r/calib.cpp:531` | `CalibPressureAdvanceLine::is_delta()` | „Delta“ = mehr als 4 Bettpunkte; Kalibrierfläche wird um 1/√2 verkleinert. | AP1: Kalibrierungen funktionieren auf Rundbett. |
| `src/slic3r/GUI/PartPlate.cpp:6436-6449` | Prime-Tower-Platzierung | Tower wird in eine Delta-/Sechseck-Kontur zurückgeschoben. | AP1/AP11. |
| `resources/profiles/FLSun/machine/FLSun S1 0.4 nozzle.json` | Profil | 72-Punkte-Kreis r=160 um 0,0, Höhe 430, `gcode_flavor: klipper`, `printer_structure: delta`, erbt `fdm_machine_common`. | **AP1: beste Vorlage** (Klipper-Delta). |
| `resources/profiles/FLSun/machine/FLSun T1 0.4 nozzle.json` | Profil | Kreis r≈130, Höhe 330, Klipper, Delta. | AP1. |
| `resources/profiles/SeeMeCNC/machine/SeeMeCNC_BOSSdelta_300_0_4mm.json` | Profil | Kreis r=150, Höhe 495 (ähnliche Bauhöhe wie D5X-TC), RepRapFirmware, eigenständig ohne `inherits`. | AP1: Vergleich große Delta. |
| `resources/profiles/DeltaMaker/machine/DeltaMaker 2 0.35 nozzle.json` | Profil | Sechseck statt Kreis → Typ „Convex“. | AP1: Gegenbeispiel. |
| `resources/profiles/FLSun.json` | Hersteller-Bündel | `name`, `version`, `force_update`, `description`, Listen `machine_model_list`, `process_list`, `filament_list`, `machine_list` (`{name, sub_path}`); Modell-Datei mit `model_id`, `family`, `bed_model`, `bed_texture`, `default_materials`; Cover-Bild `<Modell>_cover.png`. | AP1: D5X-TC als eigener Hersteller in `resources/profiles/` *(Vorschlag, siehe AP0-F2)*. |
| `src/libslic3r/PresetBundle.cpp:8145` | `load_vendor_configs_from_json` | Lädt Hersteller; ungültige `version` wirft `ConfigurationError`. | AP1: Version korrekt pflegen; Prüfskripte `scripts/check_profile.*`, `scripts/orca_profile_tool.py`. |

## 4. Moonraker / Print-Host-Upload
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/PrintConfig.hpp:120` | `enum PrintHostType` → `htMoonraker` | Eigener Host-Typ „Moonraker (Klipper)“; Optionen `host_type` (`PrintConfig.cpp:5773`), `print_host` (:1216), `print_host_webui` (:1228), `printhost_apikey` (:1235), `printer_agent` (:1206). | AP1: Profil kann Host-Typ vorgeben; AP2: feste Adresse (H4). |
| `src/slic3r/Utils/PrintHost.cpp:58-96, 98` | `PrintHost::get_print_host`, `get_print_host_webui` | Fabrik: `htMoonraker` → `new Moonraker(config)` (:90). | AP2. |
| `src/slic3r/Utils/Moonraker.hpp:18-63`, `Moonraker.cpp:63-281` | `class Moonraker : PrintHost` | Eigene Klasse (nicht OctoPrint): `GET /server/info` (Test), `GET /server/files/roots`, `POST /server/files/upload` (multipart, `print=true`), `POST /printer/print/start`; Header `X-Api-Key`. Nur HTTP, kein Status. | AP2: Upload + „Drucken“ ist fertig nutzbar; Status fehlt hier. |
| `src/slic3r/GUI/Plater.cpp:13843-13854, 21033-21238` | `on_action_print_plate`, `Plater::send_gcode_legacy` | Ohne Printer-Agents: Dialog `PrintHostSendDialog`, Job mit `post_action`, Export mit Upload. | AP2: „Drucken“-Knopf hängt hier. |
| `src/slic3r/GUI/PrintHostDialogs.hpp:44, 75`, `.cpp:597-604` | `PrintHostSendDialog`, `PrintHostQueueDialog` | Knopf „Upload and Print“ setzt `StartPrint`. | AP2/AP3 (Dialog-Design). |
| `src/slic3r/GUI/BackgroundSlicingProcess.cpp:801, 991-1044`; `PrintHost.cpp:240-507` | `schedule_upload`, `prepare_upload`, `PrintHostJobQueue` | Nachbearbeitung, dann Upload in Hintergrund-Thread; kann danach zum Geräte-Reiter wechseln (:495-497). | AP2. |

## 5. Geräte-/Druckerseite, Printer-Agents, Kamera
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/slic3r/GUI/MainFrame.cpp:1606-1623, 1661-1781` | `MainFrame::show_device` | Zwei Seiten: native `MonitorPanel` („Device“) und `PrinterWebView`. Alter Modus: Nicht-Bambu-Drucker bekommen die Web-Seite als „Device“-Reiter; mit `use_printer_agents` nativer Reiter plus „Device (Web)“. | AP2: Druckerzentrale = native Seite (Agent) oder eingebettetes Mainsail. |
| `MainFrame.cpp:4652-4679` | `load_printer_url()` | URL aus `print_host_webui` bzw. `print_host`, API-Key aus `printhost_apikey`. | AP2: Mainsail (C5) direkt einbettbar. |
| `src/slic3r/GUI/PrinterWebView.hpp:41`, `.cpp:291` | `PrinterWebView`, `SendAPIKey` | `wxWebView`-Panel; injiziert per JS einen `X-API-Key`-Header. | AP2. |
| `src/libslic3r/AppConfig.cpp:724-727` | `use_printer_agents` | Standard `false` (alter Print-Host-Weg). | AP2: für den Agent-Weg muss D5XSlicer das umstellen *(Entscheidung AP2)*. |
| `src/slic3r/Utils/IPrinterAgent.hpp:62, 455, 478`; `NetworkAgentFactory.cpp:185-205` | `IPrinterAgent`, Fabrik | Agent-Schnittstelle; Kamera-Methoden `get_camera_stream_mode`/`get_camera_url` liefern standardmäßig nichts; eingebaute Agenten: Orca, Qidi, Snapmaker, Creality, Moonraker, BBL. | AP2: eigener `D5XPrinterAgent` als Unterklasse von `MoonrakerPrinterAgent` wäre der natürliche Einhängepunkt *(Schluss)*. |
| `src/slic3r/Utils/MoonrakerPrinterAgent.hpp:24`, `.cpp:536-539, 1578, 1713-2020, 2371` | `MoonrakerPrinterAgent` | REST (`/server/info`, `/printer/objects/query`, `/printer/gcode/script`, Upload), Start per `SDCARD_PRINT_FILE`, **WebSocket** `/websocket` mit `printer.objects.subscribe` / `notify_status_update`, Filament-Sync (AFC/HH, MMU, Creality CFS). | AP2: Live-Status, G-Code-Befehle (Anteach-Assistent: Positionen anfahren) und Filament-Zuordnung (G9) bauen hierauf auf. |
| `docs/HLSD/printer-agent.md` | Architektur-Doku | Schichten GUI/`DeviceManager` → `NetworkAgent` → `IPrinterAgent` + `ICloudServiceAgent`; Befehle intern im Bambu-JSON-Format, Agent übersetzt; Agent je Preset; Python-Plugin-Agenten möglich. | AP2. |
| – | Kamera | **Kein** eingebauter Agent liefert eine Kamera-URL, keine `webcam`-Option, kein Aufruf von Moonrakers Webcam-Liste. Python-Agenten können Kameras liefern (`PrinterAgentPluginCapabilityTrampoline.hpp:185-192`); eigene Kameraquelle `camera/custom_source` nur für BBL (`CameraPopup.cpp:240-257`); Anzeige über WebView (`StatusPanel.cpp:2422-2440`). | AP2: 2 Kameras/Obico (C6) brauchen eigenen Code (`get_camera_url` im Agenten oder Mainsail-Seite). |

## 6. Mehrfarb-Bemalung
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/TriangleSelector.hpp:24-67, 70` | `enum class EnforcerBlockerType` | Zustände `NONE`, `Extruder1` … `Extruder32`, `ExtruderMax = Extruder32` → **höchstens 32 Farben**. | AP4: 8 Werkzeuge passen; CMYK-Mischfarben (AP12) dürfen nicht als zusätzliche Zustände angelegt werden, wenn sie 32 überschreiten. |
| `TriangleSelector.hpp:511, 529, 470` | `Triangle::state`, `m_triangles` | Ein Zustand pro Dreieck, Dreiecke werden rekursiv unterteilt. | AP4/AP5: KI-Segmente landen als Zustände pro (Teil-)Dreieck. |
| `TriangleSelector.cpp:301, 386, 547` | `select_patch`, `seed_fill_select_triangles`, `bucket_fill_select_triangles` | Pinsel, Smart-Fill, Bucket-Fill. | AP4/AP5: „Klick aufs Teil“ (G2) kann auf Seed-/Bucket-Fill aufsetzen. |
| `TriangleSelector.cpp:1717, 1813` | `serialize` / `deserialize` | Präfix-Code (0–2: 2 Bit; 3–17: `11`+Nibble; 18–32: `11`+`1111`+Nibble). | AP4/I4: Format nicht ändern, sonst 3MF-Inkompatibilität. |
| `src/libslic3r/Model.hpp:913, 1155`; `Model.cpp:4120, 4146` | `ModelVolume::mmu_segmentation_facets`, `FacetsAnnotation` | Bemalung pro Volumen; als Hex-String je Ursprungsdreieck. | AP4. |
| `src/slic3r/GUI/Gizmos/GLGizmoMmuSegmentation.hpp:91`, `.cpp:56-70, 516, 555-638, 699, 778` | `GLGizmoMmuSegmentation` | Werkzeuge Kreis, Kugel, Dreieck, Höhenbereich, Füllen, Lückenfüllen; `EXTRUDERS_LIMIT = 32`; schreibt/liest Bemalung. | AP4: Farbwerkzeuge erweitern hier oder als eigenes Gizmo. |
| `src/slic3r/GUI/Gizmos/GLGizmoPainterBase.hpp:274` | `ToolType` | `BRUSH`, `BUCKET_FILL`, `SMART_FILL`, `GAP_FILL`. | AP4. |
| `src/libslic3r/MultiMaterialSegmentation.cpp:2188, 2471` | `segmentation_by_painting`, `multi_material_segmentation_by_painting` | Wandelt bemalte Dreiecke in Flächen pro Schicht und Farbe. | AP4/AP12: Farbreduktion/Wechselschichten setzen nach diesem Schritt an *(Schluss)*. |
| `src/libslic3r/PrintObjectSlice.cpp:1346, 1406-1423, 1070` | `PrintObject::slice_volumes`, `apply_mm_segmentation` | Bei >1 Filament und Bemalung werden die Schichtflächen den Regionen zugeordnet; XY-Kompensation wird dann abgeschaltet. | AP4. |
| `src/libslic3r/Format/bbs_3mf.cpp:358, 4043, 5927, 7790-7797` | `MMU_SEGMENTATION_ATTR = "paint_color"` | Bemalung als Attribut `paint_color` am `<triangle>` im 3MF (Orca/Bambu-Format). | AP4/I4: D5X-Erweiterungen (Segmente, Namen) als **zusätzliche** Metadaten, `paint_color` unverändert lassen. |
| `src/libslic3r/Format/3mf.cpp:142, 2224, 2898` | `slic3rpe:mmu_segmentation` | Prusa-3MF-Format. | AP4: Import aus PrusaSlicer. |

## 7. Prime-Tower / Wipe-Tower
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/Print.hpp:1353` | `Print::wipe_tower_type()` | Bambu-Drucker immer Typ 1, sonst Option `wipe_tower_type`, Standard **Typ 2** (`PrintConfig.cpp:7177-7186`). | AP1/AP11: D5X nutzt `WipeTower2`. |
| `src/libslic3r/GCode/WipeTower2.hpp:28`, `WipeTower2.cpp:1045, 2194` | `WipeTower2`, `extract_wipe_volumes` | Prusa-artiger Tower für Multi-Tool/MMU; Spülmengen aus `flush_volumes_matrix` je Düse. | AP11/AP4. |
| `src/libslic3r/Print.cpp:5265-5274, 5317-5597` | `has_wipe_tower`, `_make_wipe_tower` | Tower nur mit `enable_prime_tower` (Standard aus); baut `ToolOrdering` und den Tower. | AP1: Tower aus, falls B13 „nicht nötig“ bestätigt. |
| `Print.cpp:2556-2569, 2575` | Validierung | Verschiedene Düsen-/Filamentdurchmesser mit Tower: Warnung „very experimental“; Tower braucht relative E-Werte. | **AP11: Risiko**. |
| `src/libslic3r/GCode/ToolOrdering.cpp:453, 791, 1056, 1797, 2903, 3439, 3474` | `ToolOrdering`, `WipingExtrusions` | Werkzeugreihenfolge je Schicht (minimale Spülmenge), Tower-Schichten, Filament→Düse-Gruppierung, Spülen in Infill/Support/Objekte (`flush_into_*`, `PrintConfig.cpp:8493-8505`). | AP4/AP12: Wechselzahl-Regler (G7) setzt hier an *(Schluss)*. |
| `src/libslic3r/GCode.cpp` (`GCode.hpp:103`), `:1102, 1683, 2086, 2098, 2187, 4768, 7564` | `WipeTowerIntegration` | `append_tcr`/`append_tcr2`, `prime`, `tool_change`, `finalize`; aufgerufen aus `process_layer`. | AP11. |
| `docs/HLSD/prime-tower-sparse-layers.md`; `WipeTower.hpp:709-747` | Sparse-Layer | Tower-Schichten ohne Wechsel weglassen (`wipe_tower_no_sparse_layers`) oder zusammenfassen (`wipe_tower_sparse_layers_combination`). | AP1. |
| `PrintConfig.cpp:7200, 7210` | `tool_change_on_wipe_tower`, `wait_for_temp_on_wipe_tower` | Für Mehr-Werkzeug-Drucker mit Tower Typ 2. | AP1/AP11. |

## 8. Werkzeugwechsel, Multi-Extruder, Mehrdüsen, INDX
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/libslic3r/PrintConfig.cpp:8115` | `change_filament_gcode` | Wechsel-Makro, Platzhalter `previous_extruder`, `next_extruder`, `toolchange_z` (`GCode.cpp:11251-11252, 11384`), mit Tower zusätzlich `current/next_hotend`, `current/next_nozzle_id`, `nozzle_diameter_at_nozzle_id`, `layer_z` (`GCode.cpp:1285-1309`). | AP1: Werkzeugwechsel-Makro ruft Klipper-Makro (z. B. `T0`…`T7` bzw. INDX-Makro). |
| `GCode.cpp:11011, 11383, 11423, 455` | `GCode::set_extruder`, `custom_gcode_changes_tool` | Wechsel ohne Tower; eigenes `T` nur, wenn das Makro keins enthält. | AP1. |
| `src/libslic3r/GCodeWriter.cpp:793, 803` | `toolchange_prefix`, `toolchange()` | Gibt `T<n>` aus (Sonderfälle MakerWare/Sailfish/manuell). | AP1. |
| `PrintConfig.cpp:7029` | `single_extruder_multi_material` | **Standard `true`** (ein Extruder, mehrere Filamente). | **AP1: für den Toolchanger auf `false` setzen** (INDX-Profile tun das). |
| `PrintConfig.cpp:7169` | `manual_filament_change` | Überspringt `T`-Befehle. | AP1: aus. |
| `PrintConfig.cpp:3210, 3219, 3228` | `machine_load/unload_filament_time`, `machine_tool_change_time` | Nur für die Zeitschätzung. | AP1: Werte aus INDX-Messung. |
| `PrintConfig.cpp:5755, 2925, 5737, 5641, 6285, 6298, 6340` | `nozzle_diameter`, `extruder_offset`, `min/max_layer_height`, `extruder_type`, `nozzle_volume_type`, `extruder_variant_list` | Vektoren je Extruder bzw. Düsenvariante. | AP1/AP11: 8 Einträge; Düsen-Offsets der 8 Werkzeuge (Anteach, AP2). |
| `PrintConfig.cpp:148` | `nozzle_diameter_for_filament()` | Filament→Düse über `filament_map` nur bei Bambu-Druckern; sonst Filament-Index = Extruder-Index. | AP11: auf D5X 1:1-Zuordnung Filament = Werkzeug. |
| `src/libslic3r/PrintRegion.cpp:33, 60`; `LayerRegion.cpp:65`; `Flow.cpp:246-276`; `Fill.cpp:1109` | `PrintRegion::flow()` u. a. | Linienbreite je Rolle aus der Düse des Filaments der Rolle. | **AP11: verschiedene Düsen pro Rolle gehen schon.** |
| `src/libslic3r/Slicing.cpp:46-51, 71, 145-151` | `SlicingParameters::create_from_config` | Eine Schichthöhe pro Objekt, Bereich = Schnittmenge der `min/max_layer_height` aller benutzten Düsen. | **AP11: Kern-Lücke** – 1,0-mm-Füllung mit dicken Schichten neben 0,2-mm-Details braucht neue Logik (z. B. Infill nur jede n-te Schicht, ähnlich „infill combination“). |
| `src/libslic3r/MultiNozzleUtils.hpp`; `PrintConfig.cpp:3109-3165, 8956`; `Print.cpp:4737-5189` | `NozzleInfo`, `filament_map`, `physical_extruder_map` | Bambu-Mehrdüsen-Modell (H2D): Filamente auf Düsen verteilen. | AP11: wiederverwendbar *(Schluss)*. |
| `docs/HLSD/per-nozzle-settings.md`; `PrintConfig.cpp:10650, 10846, 11648`; `Preset.cpp:313`; `ParameterUtils.cpp:97` | Per-Nozzle-Settings | Einstellungen pro Düsenvariante (Extrudertyp + Volumentyp) in vier Spaltensätzen; Reduktion auf einen Wert je Extruder vor dem Slicen. | AP11: Prozess-Werte je Düse sind möglich. |
| `docs/HLSD/prusa-indx-profiles.md`; `resources/profiles/Prusa/machine/fdm_machine_common_coreone_indx.json` | **Prusa CORE One INDX 4T/8T** | Nur Profile, keine Slicer-Funktion: 4- und 8-Werkzeug-Drucker (0,4-HF-Düsen), Start-Skript mit `tool_init`, Wechsel-Skript mit Prusa-Sequenz (`G27`, `P0`, `T`, `G12`, `G750`, `M906`), Standard Spülen an der Reinigungsstation (kein Tower), Werkzeugwechselzeit 12,5 s, Filamentvorlage `fdm_filament_template_indx`. | **AP1: Vorlage für Ablauf und Zeiten**; Makros müssen auf Klipper übersetzt werden (Prusa-Firmware-Befehle). Bestätigt Toms Vermutung, dass INDX ohne Tower arbeiten kann. |

## 9. Theme, Farben, Branding (AP3)
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `src/slic3r/GUI/Widgets/StateColor.cpp:13-50, 219` | `gDarkColors`, `StateColor::darkModeColorFor` | Tabelle Hell→Dunkel, beginnt mit `#009688`→`#00675b`. | AP3: zentraler Ansatzpunkt für Paletten. |
| `src/slic3r/GUI/GUI_App.cpp:4547, 4583, 4603, 4656, 4783`; `GUI_App.hpp:522-532` | `dark_mode()`, `init_label_colours()`, `UpdateDarkUI`, `UpdateDlgDarkUI` | Dark Mode aus App-Config `dark_color_mode`; Label-Farben. | AP3: „Stil umschaltbar“ (I1) erweitert das. |
| `GUI_App.cpp:452, 490, 495` | `SplashScreen` | Splash mit `#009688` und `splash_logo[_dark].svg`. | AP3. |
| `src/slic3r/GUI/BitmapCache.cpp:342-367, 586` | `BitmapCache::load_svg` | Ersetzt SVG-Farben beim Laden (Dark Mode `#009688`→`#00675b`). | AP3: SVGs nicht einzeln umfärben, sondern hier Palette tauschen *(Schluss)*. |
| `src/libslic3r/Color.hpp:71, 143`; `src/slic3r/GUI/ImGuiWrapper.cpp:203, 213-216, 2854-2945`; `PartPlate.hpp:311-321`; `GLCanvas3D.cpp:1813` | `ColorRGB::ORCA()`, `COL_ORCA*`, Platten-Farben | Farbkonstanten für 3D-Ansicht und ImGui. | AP3. |
| `src/` gesamt | Literal `009688` | 107 Vorkommen in 54 GUI-Dateien (am meisten `Plater.cpp`, `BBLTopbar.cpp`, `SwitchButton.cpp`). | AP3: Aufwand und Konfliktrisiko bei Updates; besser zentralisieren. |
| `resources/images/`, `resources/web/` | SVG, CSS | 502 von 1182 SVGs mit `#009688`, 151 `*_dark.svg`; `resources/web/include/global.css:19-60` (`--main-color`, hell/dunkel), `homepage/css/home.css`, `guide/css/common.css`, `*/css/dark.css`; `include/globalapi.js:401-427` schaltet Dark-CSS; `Widgets/WebView.cpp:149, 308, 348`. | AP3: Startseite (I3) ist eine Web-Seite → eigenes CSS. |
| `resources/images/OrcaSlicer*.{ico,icns,png,svg}`, `splash_logo*.svg`; `src/dev-utils/platform/msw/OrcaSlicer.rc.in:24`; `MainFrame.cpp:392, 511, 4885`; `AboutDialog.cpp:41, 253` | Symbol, Logos | Programmsymbol und Logos. | AP3: Symbol und Name tauschen (in AP0 bewusst nicht). |

## 10. App-Identität und Datenordner (Grundlage der AP0-Änderung)
| Datei:Zeile | Klasse/Funktion | Was passiert | Bedeutung |
| --- | --- | --- | --- |
| `version.inc:4-5` | `SLIC3R_APP_NAME`, `SLIC3R_APP_KEY` | Beide „OrcaSlicer“. | AP3: Anzeigename. |
| `src/slic3r/GUI/GUI_App.cpp:2750` (v2.5.3) | `GUI_App::init_app_config` | `SetAppName(SLIC3R_APP_KEY)` → `wxStandardPaths::GetUserDataDir()` = `%APPDATA%\OrcaSlicer`; portabler Ordner `data_dir` neben der EXE hat Vorrang. | AP0: hier umgestellt (mit `D5X_ENABLE`). |
| `src/libslic3r/utils.cpp:432-440` | `default_data_dir()` (Linux) | `xdg_config_dir(SLIC3R_APP_KEY)`. | AP0: umgestellt. |
| `src/libslic3r/AppConfig.cpp:1927` | `AppConfig::config_path` | Dateiname `OrcaSlicer.conf` aus `SLIC3R_APP_KEY`. | bleibt (liegt im eigenen Ordner). |
| `GUI_App.cpp:8785`; `3mf.cpp:2636`; `bbs_3mf.cpp:4172-4182` | Übersetzung, 3MF | `AddCatalog(SLIC3R_APP_KEY)`; 3MF-Export schreibt `SLIC3R_APP_KEY-<Version>`, Import erkennt `OrcaSlicer-`. | Grund, warum `SLIC3R_APP_KEY` nicht geändert wurde. |
| `GUI_App.cpp:10360-10420` | `associate_files` | Dateizuordnung in `HKCU\Software\Classes` mit ProgID ` Orca.Slicer.1` (nur wenn in den Einstellungen eingeschaltet, Standard aus). | Offenes Problem: D5XSlicer würde Orcas Zuordnung überschreiben, falls aktiviert (AP3). |
| `GUI_App.cpp:1150, 6632` | `check_new_version_sf` | Prüft beim Start auf neue Orca-Versionen. | Offenes Problem: Hinweis auf Orca-Updates im Fork (AP3). |
