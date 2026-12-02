# d5x_twin – Digital-Twin-Kern des D5X-TC (Paket DT1)

Python-Paket, das den D5X-TC mathematisch und geometrisch abbildet: Kinematik von Kopf (Hexapod-Delta mit 6 Wagen) und Bett (3-PRS, bis 30°), Umrechnung Bett ↔ Welt mit Werkzeugversatz (RTCP), Erreichbarkeit mit Begründung, Kollision mit der echten CAD-Geometrie, Auswertung der Stückliste, Bewegungssimulation und ein lokaler HTTP-Dienst für den Slicer. Lizenz: AGPL-3.0-or-later.

## Installation (Windows, Python ≥ 3.10)

```powershell
python -m venv C:\dev\venvs\d5x-twin
C:\dev\venvs\d5x-twin\Scripts\python.exe -m pip install -e ".[cad,test]"
```

Das venv gehört **nicht** in den Nextcloud-Ordner (zu viele Dateien für den Sync).

## Befehle

| Befehl | Zweck |
| --- | --- |
| `d5x-twin convert-cad <STEP-Ordner>` | STEP → Netze je bewegtem Körper (voll + konvexe Hüllen), ca. 2 min, Ablage in `%LOCALAPPDATA%\d5x_twin\geometry\v12` |
| `d5x-twin update-bom <Bauteilliste.xlsx>` | Stückliste lesen, Antriebe in `d5x_machine.json` aktualisieren, Kippachsen neu rechnen → `bom_derived.json` |
| `d5x-twin reach X Y Z [--normal nx ny nz] [--bed a b] [--collision]` | Erreichbarkeit eines Punkts (Bettkoordinaten) mit Grund |
| `d5x-twin tilt-map [--collision]` | Karte der erreichbaren Kopfneigung |
| `d5x-twin simulate <datei.gcode/.json> [--gif anim.gif] [--collision]` | Zeitverlauf, Grenzverletzungen, Kollisionen, Animation |
| `d5x-twin serve` | HTTP-Dienst auf `127.0.0.1:8765` (OpenAPI: `/docs`) |
| `d5x-twin export-machine`, `export-openapi` | Schnittstellendateien neu erzeugen |

Standardpfade: Projektordner `C:\Users\tomde\Nextcloud\Projektarbeit`; die CAD-Dateien liegen in `D5X-TC_v12_Detail-CAD_komplett_Stand_0112\STEP`.

## Tests

```powershell
python -m pytest -q
```

Alle Tests laufen ohne Drucker. Der Test mit der echten CAD-Geometrie läuft nur, wenn `convert-cad` vorher ausgeführt wurde.

## Koordinaten (Schnittstelle I1, `d5x_twin/data/d5x_machine.json`)

- Welt: Ursprung = Mitte der Druckfläche bei ebenem Bett, x rechts, y hinten (Tür bei −y), z oben, mm/Grad.
- Bett: Ursprung = Bettmitte auf der Druckfläche, z senkrecht zum Bett, fest mit dem Bett verbunden.
- Kopf: Ursprung = Düsenspitze des Referenzwerkzeugs, z entlang der Werkzeugachse nach oben.
- Bettwinkel (vorläufig bis I3): a um Welt-X, danach b um Welt-Y; Bettnormale n = Ry(b)·Rx(a)·ez.

## Aufbau

`machine_v12.py` (CAD-Werte mit Quelle) → `data/d5x_machine.json` + `schema.json` → `machine.py` → `kinematics.py` → `reach.py`, `geometry.py` (+ `cad_import.py`), `bom.py`, `simulate.py` → `service.py`, `cli.py`.
