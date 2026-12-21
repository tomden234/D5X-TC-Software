# Software DTC (5X)

Software für den **DTC (5X)**, einen 3D-Drucker mit Delta-Kinematik und Werkzeugwechsler (zehn Plätze, unterschiedliche Düsen und ein Stift). Technikerprojekt von **Hendrik Schuster und Tom Denner**, Rudolf-Diesel-Fachschule Nürnberg.

- **Slicer**: Fork von [OrcaSlicer](https://github.com/OrcaSlicer/OrcaSlicer) mit Werkzeugkopf-Verwaltung und Druckerzentrale
- **Digitaler Zwilling**: simuliert Maschine und Druck, bevor echte Hardware läuft
- **Firmware**: Klipper/Kalico mit eigenen DTC-Modulen
- **Handy-App**: Bedienung und Überwachung des Druckers

Entwicklungsstand: in Arbeit, bisher überwiegend in der Simulation getestet. Lizenz: [AGPL-3.0](LICENSE), Einzelheiten unter [Lizenz](#lizenz).

*English: software for the DTC (5X), a delta 3D printer with a tool changer: an OrcaSlicer fork, a digital twin, Klipper/Kalico modules and a mobile app. Work in progress, so far tested mostly in simulation. A technician-school project by Hendrik Schuster and Tom Denner.*

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Stand 21.12.2026 (aufgeräumt nach Toms Auftrag in Issue 43). Der **Quellcode liegt in Zweigen**, `main` enthält Planung, Übergaben, Werkzeuge und Doku.

## Struktur (gleich im Repo und im Nextcloud-Ordner)

```
README.md      diese Übersicht
slicer/        Slicer: auftraege/ (Pakete für KIs), ergebnisse/        Code: Zweig slicer
twin/          Digital Twin: auftraege/, ergebnisse/                     Code: Zweig twin
klipper/       Klipper: Hinweise                                         Code: Zweig klipper
handy-app/     Handy-App: Hinweise                                       Code: Zweig arbeitsstand, Ordner handy-app/
uebergabe/     aktuelle Übergaben, nachrichtenweg/, studien/, vorschlaege/
tests/         Test-G-Code und Testdateien für mehrere Teile
doku/          gemeinsam/ (Kontext, Antworten von Tom, Schnittstellen), AUFGABEN.md, MASTER_PROMPT.md
werkzeuge/     vm/ (Simulations-VM), cad-v15/, pruefstand/, hub-spec/
```

## Zweige mit Code

| Zweig | Inhalt | Ablage auf Toms Laptop |
| --- | --- | --- |
| `slicer` | DTC-Slicer (OrcaSlicer-Fork) | `C:\dev\D5XSlicer` |
| `twin` | Digitaler Zwilling (Phantom-Drucker und Klipper-Twin) | `C:\dev\d5x-twin` |
| `klipper` | Klipper/Kalico mit DTC-Modulen, Simulation unter `deploy/d5x/sim/` | `C:\dev\D5X-Klipper` |
| `arbeitsstand` | Handy-App, Kameras, Fehlererkennung | `C:\dev\d5x-jetzt` |
| `sollbild` | Fehlererkennung Soll-Bild (offener PR 10, Tom entscheidet) | |

Übrige Zweige: Arbeitszweige `hendrik/…`, `tom/…` (Pull Requests) und ältere Stände/Sicherungen (`sicherung-…`, `codex/…`, `twin-code`, `klipper-configs`), die erst gelöscht werden, wenn Tom es sagt.

## Arbeiten

```
git clone -b slicer https://github.com/tomden234/D5X-TC-Software.git C:\dev\D5XSlicer
git clone -b twin https://github.com/tomden234/D5X-TC-Software.git C:\dev\d5x-twin
```

- Nicht direkt auf `slicer`, `twin`, `klipper`, `arbeitsstand` oder `main` pushen: eigener Zweig (z. B. `hendrik/twin-fix`), dann Pull Request. Löschen nur per Pull Request.
- Slicer bauen: `build_win.bat` im Slicer-Ordner. Slicer-PR erst nach echtem Windows-Build.
- Simulations-VM: `werkzeuge/vm/ANLEITUNG.md`. Testdruck: `tests/DTC_Test_Benchy_3Lagen.gcode`.
- Nachrichten zwischen Tom und Hendrik: GitHub-Issues, siehe `uebergabe/nachrichtenweg/`.
- Vor jedem Download oder jeder Installation den Besitzer des Rechners fragen. Nicht im Repo: Messdaten, Modelle, Kameradaten, fremde CAD-Dateien, private Schlüssel.

## Planung und KI-Aufgaben

| Ordner | Inhalt |
| --- | --- |
| `doku/gemeinsam/` | Kontext, Entscheidungen von Tom (`ANTWORTEN.md`), Fragenkatalog, Schnittstellen |
| `doku/AUFGABEN.md` | Übersicht der Pakete mit Status |
| `doku/MASTER_PROMPT.md` | Startprompt für eine KI, die sich das nächste freie Paket nimmt |
| `slicer/`, `twin/` | `auftraege/` (Pakete), `ergebnisse/` (Ergebnisse je Paket) |

## Lizenz

Copyright (C) 2026 Hendrik Schuster, Tom Denner

Eigener Code und eigene Doku stehen unter der **GNU Affero General Public License, Version 3 oder später** ([LICENSE](LICENSE)), soweit in Datei oder Ordner nichts anderes steht. Fremde Teile behalten ihre eigene Lizenz:

| Teil | Lizenz |
| --- | --- |
| Zweig `slicer` (OrcaSlicer-Fork) | AGPL-3.0, siehe `LICENSE.txt` im Zweig |
| Zweig `twin` | AGPL-3.0, siehe `LICENSE` im Zweig |
| Zweig `klipper` (Klipper/Kalico) | GPL-3.0, siehe `COPYING` im Zweig |
| Zweig `arbeitsstand` | AGPL-3.0 wie hier; Klipper-Module laut Dateikopf |
| `werkzeuge/vm/kalico.tgz`, `werkzeuge/vm/vm-code.tgz` | enthalten Klipper/Kalico, GPL-3.0, `COPYING` liegt im Archiv |
