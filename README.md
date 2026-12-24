# d5x_twin – Digital Twin des DTC (Pakete DT1 und DT2)

Python-Paket, das den DTC mathematisch und geometrisch abbildet: Kinematik von Kopf (Hexapod-Delta mit 6 Wagen) und Bett (3-PRS, bis 30°), Umrechnung Bett ↔ Welt mit Werkzeugversatz (RTCP), Erreichbarkeit mit Begründung, Kollision mit der echten CAD-Geometrie, Auswertung der Stückliste, Bewegungssimulation und ein lokaler HTTP-Dienst für den Slicer. DT2 ergänzt Zeitplanung wie Klipper, inverse Starrkörperdynamik (Wagen-, Schlitten-, Arm- und Strebenkräfte, Motormomente gegen die Motorkennlinie), eine interaktive 3D-Vorschau als einzelne HTML-Datei und die Live-Anbindung an Moonraker (nur lesend, Schreiben nur als geprüfter Trockenlauf). Lizenz: AGPL-3.0-or-later.

## Installation (Windows, Python ≥ 3.10)

```powershell
python -m venv C:\dev\venvs\d5x-twin
C:\dev\venvs\d5x-twin\Scripts\python.exe -m pip install -e ".[cad,preview,live,test]"
```

Das venv gehört **nicht** in den Nextcloud-Ordner (zu viele Dateien für den Sync).

## Befehle

| Befehl | Zweck |
| --- | --- |
| `d5x-twin convert-cad <STEP-Ordner>` | STEP → Netze je bewegtem Körper (voll + konvexe Hüllen), ca. 2 min, Ablage in `%LOCALAPPDATA%\d5x_twin\geometry\v12` |
| `d5x-twin update-bom <Bauteilliste.xlsx>` | Stückliste lesen, Antriebe in `d5x_machine.json` aktualisieren, Kippachsen neu rechnen → `bom_derived.json` |
| `d5x-twin reach X Y Z [--normal nx ny nz] [--bed a b] [--collision]` | Erreichbarkeit eines Punkts (Bettkoordinaten) mit Grund |
| `d5x-twin tuev [--html bericht.html]` | CAD-TÜV: erreicht der Kopf jedes Dock? Ampel je Dock und wie weit ein Dock nach vorn muss (nur Geometrie) |
| `d5x-twin tilt-map [--collision]` | Karte der erreichbaren Kopfneigung |
| `d5x-twin simulate <datei.gcode/.json> [--gif anim.gif] [--collision]` | Zeitverlauf, Grenzverletzungen, Kollisionen, Animation |
| `d5x-twin serve [--allow-dry-run-send]` | HTTP-Dienst auf `127.0.0.1:8765` (OpenAPI: `/docs`), u. a. `POST /dynamics`, `GET /live/state`, `GET /live/view` |
| `d5x-twin dynamics <datei> [--payload kg x y z]` | Zeitplanung wie Klipper + inverse Dynamik → `dynamics.json` (Spitzenwerte, Grenzverletzungen, Zeitreihen) |
| `d5x-twin preview <datei> [--out vorschau.html] [--collision]` | interaktive 3D-Vorschau als eine HTML-Datei (öffnet ohne Installation und ohne Internet) |
| `d5x-twin mass-props [--write]` | Massen, Schwerpunkte, Trägheiten der bewegten Körper (CAD + Dichten aus der Stückliste) |
| `d5x-twin moonraker-mock [--port 7125]` | lokaler Moonraker-Testserver (Scheindrucker) auf 127.0.0.1 |
| `d5x-twin live [--url http://<drucker>:7125]` | Live-Zustand des Druckers im Twin anzeigen (nur lesend) |
| `d5x-twin dry-run <moves.gcode> [--url …] [--send]` | Bewegungen im Twin prüfen und nur mit `--send` als Trockenlauf senden (keine Heizung, keine Extrusion, konservative Grenzen) |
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

DT2: `massprops.py` (Massen je Körper, Ersatz `data/mass_v12.json` ohne CAD) → `planner.py` (Lookahead wie Klipper) → `dynamics.py` (inverse Dynamik, Motorprüfung) → `study.py` (Lastenstudien, Nachrechnung DYNAMIK_v12); `preview.py` (HTML-Vorschau); `live.py` (Moonraker-Client, Live-Twin, Trockenlauf) + `moonraker_mock.py` (Testserver). Bericht: `tools/make_dt2_report.py <Ergebnisordner>`.

## Sicherheit der Live-Anbindung

- Lesen ist immer erlaubt. Schreiben nur über `DryRunCommander`: Whitelist G0/G1/G4/G90/G91/M400; Heizen, jedes E-Wort, Werkzeugwechsel, Referenzfahrt und alles andere werden abgelehnt.
- Vor dem Senden: Drucker bereit, druckt nicht, alle Heizungen aus (Soll 0), referenziert; Bewegungen werden im Twin geplant und geprüft (Erreichbarkeit, Gelenkgrenzen, Tempo, optional Kollision und Motorlast).
- Gesendet wird nur das geprüfte Skript (absolute G1, Vorschub auf 50 mm/s begrenzt, vorher `SET_VELOCITY_LIMIT VELOCITY=50 ACCEL=500`), und nur mit `--send` bzw. `serve --allow-dry-run-send`.
