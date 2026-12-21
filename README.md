# Software DTC (5X)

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
