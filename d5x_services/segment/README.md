# d5x_segment – KI-Teileerkennung für D5XSlicer (AP5, Schnittstelle I2)

Lokaler Segmentierungsdienst und Slicer-Plugin „D5X Teile erkennen“. Läuft komplett auf dem
Laptop, ohne Cloud. Lizenz AGPL-3.0-or-later (fremde Teile siehe unten).

## Was es kann
- **Klick aufs Teil** (G2): ein Klick auf das Modell liefert das Teil darunter (z. B. nur die Hand
  einer Minifigur). Umschalt+Klick erweitert, Alt+Klick verkleinert das zuletzt erkannte Teil.
- **Teile vorschlagen** (G2): automatische Zerlegung in bis zu `max_parts` Teile.
- **Namen** (G3): einfache Formen werden benannt (Quader, Platte, Zylinder, Stift, Kugel, Fläche,
  Stab), sonst nummeriert („Teil 3“); im Plugin umbenennbar.
- **Werkzeuge T0–T7**: je Teil wählbar oder automatisch; „Übernehmen“ schreibt die Teile als
  Farbbemalung (Orca-`paint_color`) in das Objekt – braucht den D5X-Build (C++-Einhängepunkt
  `orca.host.d5x.apply_segment_labels`, `src/d5x/plugin/`).
- **Qualitätsstufe** (G10) in den Plugin-Einstellungen des Slicers (Plugins → Config):
  `fast` (CGAL-SDF, Sekunden), `normal` (GeoSAM2 für Klicks bzw. mit CUDA, sonst CGAL-SDF),
  `high` (GeoSAM2 immer, auf CPU langsam).

## Backends
| Backend | Verfahren | Gerät | Modell/Lizenz |
| --- | --- | --- | --- |
| `geosam2` | GeoSAM2 (CVPR 2026): 12 Ansichten (Normalen + Positionen), SAM2-Propagation, Rückprojektion auf Dreiecke | CUDA (bf16) oder CPU (fp32) | Code + Gewichte Apache-2.0 (VAST-AI-Research, enthält Meta SAM2, siehe NOTICE von GeoSAM2) |
| `cgal_sdf` | Shape Diameter Function + GMM + Graph-Cut (Verfahren von CGAL *Surface_mesh_segmentation*, Shapira et al. 2008), eigene numpy/scipy-Umsetzung | CPU | kein Modell; Embree (`embreex`, Apache-2.0) für Strahlen |

Der GeoSAM2-Code wird **nicht** kopiert, sondern als Checkout (fester Commit
`b5de23c60ab487d407b623d394a1614f9714761c`) geladen; der Adapter (`backends/geosam2.py`) ersetzt
nur Blender (eigener Strahlen-Renderer `render.py`), Datei-Ein/Ausgabe und die C++-JIT-Erweiterung
der Rückprojektion. Gewichte: `geosam2.pt`, 615 627 435 Bytes, SHA-256 `2e391c0d…6de0`, von
`huggingface.co/VAST-AI/GeoSAM2` (Revision `ba92f5f5…`). Nie ins Git, nie nach Nextcloud.

## Schnittstelle I2 (Entwurf 0.1)
Schema: `d5x_segment/schemas/i2_segment.schema.json` (JSON Schema 2020-12).
- HTTP auf `127.0.0.1` (Port frei, Token im Header `X-D5X-Token`): `GET /health`,
  `GET /backends`, `POST /segment`, `POST /prepare`, `POST /shutdown`.
- In-Prozess: `from d5x_segment import segment; segment(request_dict) -> response_dict`.
- Labels: eine Teil-ID je Eingabedreieck in Eingabereihenfolge (0 = kein Teil).

## Benutzen (Entwicklung)
```powershell
$py = "C:\dev\venvs\d5x-seg\Scripts\python.exe"
cd d5x_services\segment
& $py -m d5x_segment info                       # Backends, Geräte
& $py -m d5x_segment run modell.stl --quality fast
& $py -m d5x_segment run modell.stl --mode click --face 1234 --quality high
& $py -m d5x_segment serve --port 8770 --token geheim
& $py -m d5x_segment bench --out bench.json     # Laufzeiten (3 Testmodelle)
& $py -m pytest -p no:cacheprovider tests        # Tests; GeoSAM2-Ende-zu-Ende: $env:D5X_RUN_SLOW=1
& $py tools\build_plugin.py                     # dist\D5X-Teile-erkennen(.zip) für Orca
```
Pfade: `D5X_GEOSAM2_REPO` (Checkout), `D5X_GEOSAM2_CKPT` (Gewichte), `D5X_SEGMENT_HOME`
(Datenordner, Standard `%APPDATA%\D5XSlicer\d5x\segment`), `D5X_SEGMENT_PYTHON` (Python für den
Dienst), `D5X_UV` (uv).

## Im Slicer (G4: kein Zusatzprogramm)
1. Plugin-Ordner bzw. Zip aus `tools/build_plugin.py` in Orca installieren (Plugins → Installieren).
2. Plugin „D5X Teile erkennen“ ausführen → Fenster mit 3D-Ansicht. Der Dienst startet als
   Kindprozess mit dem Python des Slicers und endet mit dem Fenster.
3. Ohne KI-Pakete läuft sofort CGAL-SDF. „KI einrichten“ lädt PyTorch (CPU oder CUDA laut
   Einstellung `device`), den GeoSAM2-Code und die Gewichte in den Datenordner (≈0,9 GB CPU,
   ≈3,5 GB CUDA), alles geprüft (Größe, SHA-256).
