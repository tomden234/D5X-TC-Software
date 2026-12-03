# docs/d5x – Dokumentation des D5XSlicer-Forks

D5XSlicer ist der Slicer des D5X-TC (Delta-Toolchanger-3D-Drucker, Technikerprojekt von
Hendrik Schuster und Tom Denner, Rudolf-Diesel-Fachschule Nürnberg). Er ist ein Fork von
OrcaSlicer und steht wie dieser unter der AGPL-3.0. „D5XSlicer“ ist ein vorläufiger Name.

| Datei | Inhalt |
| --- | --- |
| `BUILD.md` | Bauen unter Windows, mit und ohne `D5X_ENABLE` |
| `UPSTREAM.md` | Orca-Updates einspielen, Liste aller geänderten Orca-Dateien, CI-Hinweise |
| `DRUCKERPROFIL.md` | Druckerprofil D5X-TC (AP1): Dateien, Werte mit Herkunft, Prüfung |
| `KLIPPER_MAKROS.md` | Makronamen und Parameter, die das Profil aufruft (Vertrag mit AP9/AP2) |
| `CMYK_FARBDRUCK.md` | CMYK-ähnlicher Farbdruck mit Wechselschichten (AP12): Farbmodell, Rezepte, Schichtplaner, Kalibrierung Schritt für Schritt |
| `DRUCKERZENTRALE.md` | Druckerzentrale und Anteach-Assistent (AP2): Verbindung, Sicherheitsregeln, `d5x_anteach.json`, Tests, Testanleitung am Drucker |

## Ordnerstruktur des Forks
| Ordner | Inhalt |
| --- | --- |
| `src/d5x/` | C++-Module (nur mit `-DD5X_ENABLE=ON` gebaut) |
| `resources/d5x/` | Profile-Hilfsdaten (z. B. Kopie von I1 in `machine/`), Themes, Icons |
| `resources/profiles/D5X.json`, `resources/profiles/D5X/` | Druckerprofil D5X-TC (Orca lädt Hersteller nur von dort) |
| `tests/d5x/` | Python-Tests der D5X-Daten (`python -m pytest -p no:cacheprovider tests/d5x`) |
| `d5x_services/` | Python-Dienste (z. B. Segmentierung, Schnittstelle I2) |
| `docs/d5x/` | diese Dokumentation |
| `.github/workflows/d5x_*.yml` | eigene CI (die Orca-Workflows sind im GitHub-Repo abgeschaltet) |

## Arbeitsregeln (Kurzfassung)
- Ein Arbeitspaket = ein Branch `ap<Nr>-<kurzname>` = ein Pull Request gegen `main`.
- Neues in die D5X-Ordner. Eingriffe in Orca-Dateien klein halten, mit `// D5X:` (C++) bzw.
  `# D5X:` (CMake, YAML) markieren, hinter `#ifdef D5X_ENABLE` legen, wo das geht, und in
  `UPSTREAM.md` eintragen.
- Ohne `D5X_ENABLE` muss der Build identisch zu OrcaSlicer bleiben.
- Code und Kommentare Englisch, Doku für das Team Deutsch.
