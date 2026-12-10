# src/d5x/color – Farbwerkzeuge (AP4)

Farbeditor für die 8 Werkzeuge T0–T7, Farbreduktion (CIEDE2000), Regler „Farbtreue ↔ wenig Wechsel“
(G7) mit Wechsel-, Zeit- und Prime-Schätzung, Mischfarben-Rezepte (G8, Grundlage für AP12) und die
Werkzeugzuordnung für den Drucker (G9). Lizenz AGPL-3.0, Code und Kommentare Englisch.

## Aufbau
| Datei | Inhalt | braucht Orca? |
| --- | --- | --- |
| `ColorSpace.*` | sRGB ↔ linear ↔ CIELAB (D65), CIEDE2000 (Sharma 2005), CIE76, Hex | nein |
| `ColorReduction.*` | Zuordnung vieler Farben auf ≤ N Werkzeugfarben (gewichtet, gierige Rückwärtselimination), Palettenvorschlag (gewichtete k-Medoids) | nein |
| `LabeledMesh.*` | Dreiecksnetz mit Farbe je Dreieck, Kantennachbarschaft, Farbinseln | nein |
| `ToolChanges.*` | Schichtebenen wie Orca, Farben je Schicht, optimale Werkzeugreihenfolge (DP) → Wechsel je Schicht, Zeit, Prime | nein |
| `IslandMerge.*` | Regler: Farbinseln/Höhengruppen nach Kosten (Fläche × ΔE) je gesparten Wechsel zusammenfassen | nein |
| `MixRecipe.*` | Farbvorhersage (Yule-Nielsen, n = 3), Rezeptsuche für eine Zielfarbe, Schichtmuster, Orca-Mischfilament-Strings | nein |
| `ColorPlan.*` | Gesamtablauf Reduktion → Regler → Schätzung, Reglerkurve | nein |
| `ColorJson.*` | JSON `d5x.mix_recipes` (I4-Entwurf) und `d5x.tool_map` (G9) | nein (nlohmann/json aus `deps_src`) |
| `schema/*.schema.json` | JSON-Schemas der beiden Formate | – |
| `PaintingBridge.*` | Orca-Bemalung ↔ beschriftetes Netz, Farbzuordnung und Inselzusammenfassung zurückschreiben, Rezepte im 3MF, Orca-Mischplätze lesen | libslic3r |
| `gui/ColorToolsDialog.*` | Dialog „DTC (5X) colour tools“ (Menü Bearbeiten) | libslic3r_gui |
| `testmodels/*` | prozedurale Testmodelle: Minifigur (8 Hauptfarben + Schattierungen + Sprenkel), Farbverlauf-Vase, Würfel mit Fleck | nein |
| `tests/test_color.cpp` | Unit-Tests der Bibliothek (`ctest -R "^d5x_color$"`) | nein |
| `tests/test_painting_bridge.cpp` | Selbsttest gegen echte Orca-Objekte und 3MF (`ctest -R "^d5x_color_bridge$"`) | libslic3r |
| `tools/d5x_color_demo.cpp` | CLI: Pipeline auf den Testmodellen, JSON für die Berichtsbilder | nein |
| `tools/render_color_demo.py` | rendert die Berichtsbilder (PNG) aus dem Demo-JSON | Python, numpy, Pillow, matplotlib |

## Schnell testen ohne Orca-Build
Der Ordner lässt sich allein konfigurieren (nur die Teile ohne Orca-Ziele):
```
cmake -S <ordner mit CMakeLists: add_subdirectory(<repo>/src/d5x/color color)> -B build -G "Visual Studio 18 2026" -A x64
cmake --build build --config Release
build\color\Release\d5x_color_test.exe
build\color\Release\d5x_color_demo.exe <ausgabeordner>
python src\d5x\color\tools\render_color_demo.py <ausgabeordner> <bilderordner>
```

## Wichtige Annahmen
- Label = Orca-Filament-ID (1-basiert); Filament n = Werkzeug T(n−1) (AP1); Mischplätze sind eigene Filament-IDs.
- Ohne `mmu_segmented_region_max_width` (Orca-Standard 0) füllt eine bemalte Fläche den ganzen Querschnitt;
  das Volumenfilament wird nur dort gedruckt, wo die Oberfläche unbemalt ist.
- Wechselzeit 14 s, Prime 13 mg je Wechsel (R1 Abschnitt 6, AP1) – im Dialog änderbar.
- Farbvorhersage der Mischungen ist nicht kalibriert (AP12 misst).
