# Software (D5X-TC)

Stand 19.12.2026. Der Quellcode liegt in Zweigen (Branches) dieses Repos.

| Zweig | Inhalt | Ablage auf Toms Laptop |
| --- | --- | --- |
| `slicer` | DTC-Slicer (OrcaSlicer-Fork) | `C:\dev\D5XSlicer` |
| `twin` | Digitaler Zwilling | `C:\dev\d5x-twin` |
| `klipper` | Klipper/Kalico mit DTC-Module | `C:\dev\D5X-Klipper` |
| `arbeitsstand` | Handy-App, Kameras, Fehlererkennung, Patches, Tests | `C:\dev\d5x-jetzt` |

Auf `main` unter `werkzeuge/`: Simulations-VM (`vm`), Prüfstand, CAD-Skripte, Hub-Spezifikation.
Die übrigen Zweige sind ältere Stände und Sicherungen.

## Arbeiten

```
git clone -b slicer https://github.com/tomden234/D5X-TC-Software.git C:\dev\D5XSlicer
git clone -b twin https://github.com/tomden234/D5X-TC-Software.git C:\dev\d5x-twin
```

Die Skripte erwarten diese Ordner unter `C:\dev`. Vor jedem Download oder jeder Installation den Besitzer des Rechners fragen.

Nicht direkt auf `slicer`, `twin`, `klipper`, `arbeitsstand` oder `main` pushen: eigener Zweig (z. B. `hendrik/twin-fix`), dann Pull Request auf den passenden Zweig.

Slicer bauen: `build_win.bat` im Slicer-Ordner (erst die Abhängigkeiten, siehe `README.md` dort).

## Nicht geprüft / fehlt

- Ein Aufbau auf einem frischen PC wurde noch nicht getestet.
- `werkzeuge/vm` braucht eine Vagrant-Box `ubuntu-2404-desktop`; Python-Umgebung des Twins: `C:\dev\venvs\d5x` (siehe `pyproject.toml` im Zweig `twin`).
- Nicht im Repo: Messdaten, Modelle, Kameradaten, fremde CAD-Dateien, private Schlüssel.

---

## Planung und KI-Aufgaben

| Ordner | Inhalt |
| --- | --- |
| `00_Gemeinsam/` | Kontext, Entscheidungen von Tom (`ANTWORTEN.md`), Fragenkatalog |
| `Slicer/` | Orca-Fork `D5XSlicer`: `01_prompts/` (Aufgaben für KIs), `02_ergebnisse/` (ihre Ergebnisse) |
| `Digital Twin/` | Simulation von Mechanik, Motoren, Kollision: `01_prompts/`, `02_ergebnisse/` |
| `MASTER_PROMPT.md` | Ein Startprompt für jede KI: nimmt sich selbst das nächste freie Paket aus `AUFGABEN.md` |
| `AUFGABEN.md` | Übersicht aller Pakete mit Status; hier holen sich die KIs ihre Arbeit |

Ablauf: KI nimmt Paket aus `AUFGABEN.md`, liefert Ergebnis in `02_ergebnisse/`, Claude prüft.
