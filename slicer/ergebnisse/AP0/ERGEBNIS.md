# AP0 – Fork aufsetzen, Build, Struktur, CI, Orca-Analyse: ERGEBNIS

Bearbeitet: 2026-12-02, Claude Opus 5.5 (Laptop Hendrik). Status-Vorschlag: **zur Prüfung**
(der Status in `doku/AUFGABEN.md` wurde laut Auftrag nicht geändert).

| | |
| --- | --- |
| Arbeitskopie | `C:\dev\D5XSlicer` (außerhalb von Nextcloud, D4), Blobless-Clone, Remote `upstream` |
| Orca-Basis | Tag **`v2.5.3`** = Commit **`40c05129f566f3aef354ef4f9a6b3761fc678365`** (2026-11-28) |
| Branch | `ap0-fork-setup`, 5 Commits, nicht gepusht |
| Commits | `a807f9d88` Option `D5X_ENABLE`, `src/d5x`, Datenordner · `a270ef1c1` CI-Workflow · `f64fde52a` Ordner und Doku · `0f85bcd88` OFF-Prüfskript · `08bf20768` CI ohne reine Doku-Änderungen |
| Branch-Spitze | `08bf20768f6afce3da5bfd8e4b27c87b1dc1fd8a` |
| Patches | `patches/0001…0005-*.patch` (aus `git format-patch v2.5.3..ap0-fork-setup`) |
| Sicherung | `Software/Backups/D5XSlicer_ap0-fork-setup_2026-12-02.bundle` (27 KB, nur `v2.5.3..ap0-fork-setup`, setzt Commit `40c05129f` voraus) |
| Weitere Dateien | `BUILD.md`, `ORCA_ANALYSE.md` (dieser Ordner) |

## 1. Fertig
- **Basis geprüft:** `v2.5.3` ist die neueste stabile Version. Tags: `v2.5.3` (2026-11-28) vor
  `v2.5.2`, `v2.5.1`, `v2.5.0`; Vorabversionen nur bis `v2.5.0-rc`. GitHub-Releases-API:
  „OrcaSlicer V2.5.3 Official Release“, `prerelease: false`; das jüngere `nightly-builds` ist `prerelease: true`.
- **Git:** repo-lokal `user.name "Claude (D5X-TC KI)"`, `user.email noreply@anthropic.com`;
  jede Commit-Nachricht endet mit `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- **Ordnerstruktur** (je mit `README.md`): `src/d5x/` (mit `CMakeLists.txt`, Platzhalter-Bibliothek
  `d5x_core`, `AppIdentity.hpp`, Tests), `resources/d5x/`, `d5x_services/`, `docs/d5x/`.
- **CMake-Option `D5X_ENABLE`** (Standard `OFF`) im Haupt-`CMakeLists.txt`: bei `ON` Makro
  `D5X_ENABLE` und `add_subdirectory(src/d5x)`; bei `OFF` wird nichts definiert und nichts
  hinzugefügt. Selbsttest `d5x_app_identity` (CTest, ohne Catch2, auch bei `BUILD_TESTS=OFF`).
- **Datenordner `D5XSlicer`** (deutlich als vorläufig markiert) bei `D5X_ENABLE=ON`, Anzeigename
  und Symbol unverändert. Begründung siehe Abschnitt 1a.
- **`docs/d5x/UPSTREAM.md`**: Remotes, Branch-Modell, Merge vs. Rebase (Empfehlung Merge der
  Release-Tags), Ablauf je Orca-Update mit Toms Entscheidung, Liste aller geänderten Orca-Dateien
  mit Begründung, CI-Kosten und Abschalten der Orca-Workflows.
- **Prüfskript `src/d5x/tests/check_off_identical.py`**: beweist ohne Compiler, dass alle Eingriffe
  in Orca-Dateien mit `D5X_ENABLE=OFF` verschwinden (Teil des Update-Ablaufs).
- **CI** `.github/workflows/d5x_build_windows.yml`: Windows-x64-Build-Prüflauf (clang-cl + Ninja
  wie die Orca-CI), `D5X_ENABLE=ON`, Abhängigkeits-Cache und ccache, Selbsttests; Auslöser nur
  manuell und Pull Requests auf `main` (keine Drafts, keine reinen `.md`-Änderungen).
  Orca-Workflows bleiben unverändert und werden im GitHub-Repo abgeschaltet (Befehle unten).
- **`BUILD.md`** (auch im Repo als `docs/d5x/BUILD.md`): vollständige Schritt-für-Schritt-Anleitung,
  Voraussetzungen, Platz-, RAM- und Zeitschätzung mit Quellen, Stolperstellen. **Lokal nicht verifiziert.**
- **`ORCA_ANALYSE.md`**: Klipper-Flavor, Rundbett/Delta-Profile, Moonraker-Upload, Geräteseite und
  Printer-Agents, Kamera, Mehrfarb-Bemalung, Prime-Tower, Werkzeugwechsel/Mehrdüsen/INDX,
  Theme/Branding, App-Identität – je mit Datei, Funktion, Bedeutung für AP1/2/3/4/11.

### 1a. Warum der Datenordner so umgestellt wurde
- Orca legt den Datenordner über den wx-App-Namen fest: `GUI_App::init_app_config()` ruft
  `SetAppName(SLIC3R_APP_KEY)`; daraus macht `wxStandardPaths::GetUserDataDir()`
  `%APPDATA%\OrcaSlicer` (macOS `~/Library/Application Support/OrcaSlicer`). Unter Linux nimmt
  `default_data_dir()` (`utils.cpp`) `xdg_config_dir(SLIC3R_APP_KEY)`. Ein Ordner `data_dir`
  neben der EXE (portabel) und `--datadir` haben Vorrang und bleiben unverändert.
- **Nicht** `SLIC3R_APP_KEY` in `version.inc` geändert, weil derselbe Wert auch den
  Übersetzungskatalog (`AddCatalog(SLIC3R_APP_KEY)` → `OrcaSlicer.mo`), den 3MF-Eintrag
  `Application` (`3mf.cpp`: `OrcaSlicer-<Version>`; `bbs_3mf.cpp` erkennt Orca-Projekte am Präfix
  `OrcaSlicer-`), den Namen der Konfigurationsdatei und temporäre Upload-Namen bestimmt. Eine
  Änderung dort hätte Übersetzungen und 3MF-Kompatibilität berührt (= Verhaltensänderung).
- Stattdessen zwei kleine Einhängepunkte hinter `#ifdef D5X_ENABLE`: `SetAppName(D5X::DATA_DIR_NAME)`
  plus `SetAppDisplayName(SLIC3R_APP_NAME)` (ohne diesen Aufruf würde wx den Anzeigenamen aus dem
  App-Namen ableiten, er bliebe so exakt „OrcaSlicer“) und unter Linux `xdg_config_dir(D5X::DATA_DIR_NAME)`.
  Der Name steht an einer Stelle: `src/d5x/AppIdentity.hpp`, mit Vermerk „PRELIMINARY NAME“.
- Folgen: Einstellungen, Profile, Logs, Plugins, Cache, Cloud-Token-Ersatzdatei
  (`OrcaCloudServiceAgent`, nutzt `GetUserDataDir()`) liegen getrennt. Die Einzelinstanz-Prüfung
  unter Windows hängt am EXE-Pfad und an `data_dir()/cache`, ist also ebenfalls getrennt.
  Die Konfigurationsdatei im neuen Ordner heißt weiter `OrcaSlicer.conf` (unkritisch).

### 1b. Geänderte und angelegte Dateien (Repo)
| Datei | Art |
| --- | --- |
| `CMakeLists.txt` | geändert (3 markierte Stellen) |
| `src/slic3r/GUI/GUI_App.cpp` | geändert (Include + `init_app_config`) |
| `src/libslic3r/utils.cpp` | geändert (Include + `default_data_dir`, nur Linux) |
| `.github/workflows/d5x_build_windows.yml` | neu |
| `src/d5x/CMakeLists.txt`, `AppIdentity.hpp`, `d5x_core.hpp`, `d5x_core.cpp`, `README.md` | neu |
| `src/d5x/tests/test_app_identity.cpp`, `src/d5x/tests/check_off_identical.py` | neu |
| `resources/d5x/README.md`, `d5x_services/README.md` | neu |
| `docs/d5x/README.md`, `docs/d5x/BUILD.md`, `docs/d5x/UPSTREAM.md` | neu |

## 2. Nicht fertig
- **Fork auf GitHub anlegen und pushen:** nicht möglich (keine GitHub-Zugangsdaten, kein `gh`).
  Befehle für Tom in Abschnitt 9.
- **Build:** weder lokal noch in der CI ausgeführt. Auf dem Laptop fehlen MSVC-Toolset und CMake
  (nur VS 2026 Insiders ohne C++-Workload); keine Systemsoftware installiert. Damit sind auch
  `D5X_ENABLE=ON`/`OFF`-Konfiguration, Selbsttest und Datenordner zur Laufzeit **ungetestet**.
- **Bauzeit gemessen:** nein, nur Schätzungen (gekennzeichnet in `BUILD.md`).
- **CI-Lauf:** nicht ausgeführt (kein Repo); YAML nur statisch geprüft (siehe Testergebnisse).
- `d5x_core` ist absichtlich noch nicht in das Programm gelinkt (keine Funktion, AP0 ohne Funktionen).

## 3. Wie prüfen (Tom)
1. Commits ansehen: `cd C:\dev\D5XSlicer; git log --oneline v2.5.3..ap0-fork-setup` (5 Commits)
   und `git diff --stat v2.5.3 ap0-fork-setup`.
2. OFF = Orca (ohne Compiler, Python 3 genügt):
   `python src/d5x/tests/check_off_identical.py v2.5.3` → erwartet
   `3 changed Orca file(s) checked against v2.5.3: OK, identical with D5X_ENABLE=OFF`.
3. Sicherung prüfen: `git bundle verify C:\Users\hesch\Nextcloud\Software\Backups\D5XSlicer_ap0-fork-setup_2026-12-02.bundle`.
4. Repo anlegen und pushen (Abschnitt 9), Orca-Workflows abschalten, Pull Request öffnen →
   „D5X Windows build check“ muss grün werden (erster Lauf kalt, mehrere Stunden).
5. Lokal bauen nach `BUILD.md` (setzt stabile VS-Ausgabe voraus): `build_win.bat -d`, dann
   `$env:ORCA_SLICER_CMAKE_ARGS="-DD5X_ENABLE=ON"; .\build_win.bat -s --build-dir build-d5x`,
   `ctest --test-dir build-d5x -C Release -R "^d5x_"`; optional zusätzlich `.\build_win.bat -s` (OFF).
6. Datenordner: `build-d5x\src\Release\orca-slicer.exe` starten → `%APPDATA%\D5XSlicer` entsteht,
   `%APPDATA%\OrcaSlicer` bleibt unverändert, Titel/Symbol weiter „OrcaSlicer“ (`BUILD.md` Abschnitt 6).
   Ohne lokalen Build: CI manuell mit `upload_portable` starten und das ZIP testen.

## 4. Testergebnisse (2026-12-02, auf diesem Laptop)
| Test | Ergebnis |
| --- | --- |
| `check_off_identical.py v2.5.3` | **OK**: 3 geänderte Orca-Dateien, mit `D5X_ENABLE=OFF` identisch zu v2.5.3 |
| Selbsttest des Prüfskripts (6 konstruierte Fälle: Hook mit/ohne `#else`, ungeschützte Änderung, CMake-Hook, ungeschützte CMake-Zeile, auskommentierte Direktive) | alle wie erwartet |
| Workflow-YAML: eigener Teilmengen-Parser + Strukturprüfung (Jobs, `runs-on`, Steps mit genau einem `uses`/`run`, Step-IDs, `needs`-Bezüge, `${{ }}`-Klammern) | **OK**. Parser gegengeprüft an 7 Orca-Workflows (6 gelesen, 1 enthält nicht unterstützte Flow-Map `{}`); 4 eingebaute Fehler (Einrückung, offene `${{`, falsche Step-ID, Step mit `run` und `uses`) erkannt. Kein Ersatz für `actionlint` (kein YAML-Paket installiert, nichts heruntergeladen) |
| Patches auf v2.5.3 anwenden (temporärer Index) | alle 5 OK, Ergebnisbaum `efa7bb7c…` = Baum von `ap0-fork-setup` |
| Bundle `git bundle verify` + Rück-Fetch | OK, enthält `refs/heads/ap0-fork-setup` = `08bf20768…`, braucht `40c05129f…` |
| `vswhere -products * -latest` (ohne `-prerelease`) | findet **nichts**; mit `-prerelease`: „Visual Studio Community 2026“, `Insiders [12412.241]`, `isPrerelease: 1`, kein `VC\Tools\MSVC` → `build_win.bat` erkennt diese Installation nicht |
| CMake-Konfiguration, Kompilieren, CTest, Programmstart | **nicht ausgeführt** (kein Compiler, kein CMake) |

## 5. Berührte Schnittstellen
Keine der Schnittstellen I1–I5 wurde geändert. Indirekt relevant: **I4 (3MF)** – `SLIC3R_APP_KEY`
blieb bewusst unverändert, damit der 3MF-Eintrag `Application` und die Orca-Erkennung beim Import
gleich bleiben. `ORCA_ANALYSE.md` Abschnitt 6 beschreibt das vorhandene Format (`paint_color`).

## 6. Schnittstellenwünsche
Keine. Hinweis für die Festlegung von I4: D5X-Daten (Segmente, Namen, Kippbereiche) als
**zusätzliche** Metadaten speichern und `paint_color` sowie die `TriangleSelector`-Kodierung
unverändert lassen, sonst werden D5X-Projekte für Orca/Bambu unlesbar (Analyse Abschnitt 6).

## 7. Offene Fragen und Annahmen
### 7a. Offene Fragen
| Nr | Frage | Optionen | Meine Annahme | Betroffene Pakete |
| --- | --- | --- | --- | --- |
| AP0-F1 | Bleibt der Datenordner-Name `D5XSlicer` bis zum endgültigen Programmnamen? | [ ] A: ja, Umbenennung zusammen mit dem Namen (AP3) · [ ] B: schon jetzt anderer Name: … · [ ] Sonstiges | A | AP3, AP2 |
| AP0-F2 | Wo liegt das D5X-TC-Druckerprofil? | [ ] A: als eigener Hersteller in `resources/profiles/D5X-TC/` + `D5X-TC.json` (Orca-Mechanismus, neue Dateien im Orca-Ordner, in `UPSTREAM.md` gelistet) · [ ] B: in `resources/d5x/` mit eigenem Ladecode · [ ] Sonstiges | A (Orca lädt Hersteller nur aus `resources/profiles/`) | AP1 |
| AP0-F3 | Wann soll die CI laufen? | [ ] A: manuell + PR auf `main` (umgesetzt) · [ ] B: zusätzlich günstiger Linux-Prüflauf · [ ] C: nur manuell · [ ] Sonstiges | A | alle Code-Pakete |
| AP0-F4 | Ist im GitHub-Konto eine Zahlungsmethode hinterlegt bzw. welches Budget gilt für Actions? | [ ] A: keine (Sperre bei Kontingentende, 12 USD/Monat bei Free) · [ ] B: Budget … USD · [ ] C: GitHub Pro (18 USD) · [ ] Sonstiges | A | CI |
| AP0-F5 | Orca-Updates per Merge oder Rebase? | [ ] A: Merge des Release-Tags (Empfehlung) · [ ] B: Rebase · [ ] Sonstiges | A | alle |
| AP0-F6 | Wie wird lokal gebaut? | [ ] A: stabile VS 2026 Community installieren (`build_win.bat --install-vs ide`) · [ ] B: nur CI-Artefakte nutzen · [ ] C: Insiders + C++-Workload (ungetestete Notlösung) · [ ] Sonstiges | A, bis dahin B | alle C++-Pakete |
| AP0-F7 | Sprache der Doku im Repo (`docs/d5x`, READMEs)? | [ ] A: Deutsch · [ ] B: Englisch (für spätere Veröffentlichung) · [ ] C: beides · [ ] Sonstiges | A (Berichte Deutsch, Code/Kommentare Englisch) | alle |
| AP0-F8 | Dateizuordnung (ProgID ` Orca.Slicer.1`) und Orca-Update-Hinweis im Fork: wann trennen? | [ ] A: mit dem Branding in AP3 · [ ] B: sofort, hinter `D5X_ENABLE` · [ ] Sonstiges | A (beides nur bei aktiver Option bzw. nur Hinweis) | AP3 |
| AP0-F9 | Basis der Druckerzentrale: Printer-Agent-Weg (`MoonrakerPrinterAgent`, WebSocket-Status) oder alter Print-Host-Weg mit eingebettetem Mainsail? | [ ] A: Agent-Weg (`use_printer_agents` für D5X an) · [ ] B: Print-Host + WebView · [ ] C: beides · [ ] Sonstiges | AP2 entscheidet nach eigener Prüfung; Tendenz A | AP2 |

### 7b. Annahmen
- `main` des neuen Repos beginnt exakt bei `v2.5.3` (`40c05129f`); AP0 kommt per Pull Request dazu.
- Das private Repo ist ein **neues** Repository mit Orca-Historie, kein GitHub-„Fork“
  (Forks öffentlicher Repos können auf GitHub nicht privat sein). Lizenz AGPL-3.0 bleibt (`LICENSE.txt` unverändert).
- Anzeigename und Symbol bleiben „OrcaSlicer“ (AP3); der EXE-Name bleibt `orca-slicer.exe`.
- `resources/d5x/` wird von Orcas `install(DIRECTORY resources/)` auch ohne `D5X_ENABLE` mit
  installiert (nur eine README); das Programm selbst ist identisch.
- CI baut mit clang-cl wie die heutige Orca-CI (`build_all.yml`: `"compiler":"clang"`); lokal ist
  MSVC Standard. Die offizielle Anleitung sagt noch „official builds and CI use MSVC“ – der
  Workflow-Code sagt clang; ich bin dem Code gefolgt.
- CI-Preise und Runner-Daten: GitHub-Doku, abgerufen am 2026-12-02 (Windows 2 Kerne 0,010 USD/min,
  Linux 0,006 USD/min, also ca. Faktor 1,7 statt früher 2; privat: 2 Kerne, 8 GB RAM, 14 GB SSD; Job max. 6 h; Cache 10 GB).
- Laufzeitschätzungen für Build und CI sind Schätzungen ohne Messung.
- Die im Auftrag genannten Quellen `build_release_vs2022.bat` und `…/how_to_build.html` sind
  veraltet; verwendet wurden `build_win.bat` und die neue Wiki-Seite „Build on Windows“.

## 8. Pull Request
**Nicht möglich, Push-Befehle siehe unten** (Abschnitt 9). Vorgeschlagener PR:
`ap0-fork-setup` → `main`, Titel „AP0: Fork-Grundgerüst (D5X_ENABLE, Datenordner, CI, Doku)“.

## 9. Befehle für Tom: Repo anlegen und pushen
Voraussetzung: GitHub-Konto `tomden234`, angemeldetes `gh` (oder Browser), PowerShell.

```powershell
# 1) Leeres privates Repo anlegen (ohne README, .gitignore, Lizenz):
gh repo create tomden234/D5XSlicer --private --description "D5X-TC slicer, fork of OrcaSlicer (AGPL-3.0)"
#    oder im Browser: github.com/new -> Owner tomden234, Name D5XSlicer, Private, nichts vorbelegen.

# 2) Actions VOR dem ersten Push abschalten (sonst starten Orcas Workflows und verbrauchen das Kontingent):
gh api -X PUT repos/tomden234/D5XSlicer/actions/permissions -F enabled=false
#    Browser: Settings -> Actions -> General -> "Disable actions" -> Save

# 3) Remote origin setzen und pushen
cd C:\dev\D5XSlicer
git remote add origin https://github.com/tomden234/D5XSlicer.git
git push origin 40c05129f566f3aef354ef4f9a6b3761fc678365:refs/heads/main   # main = Orca v2.5.3 (zuerst -> Standard-Branch)
git push -u origin ap0-fork-setup
#    Hinweis: Die Arbeitskopie ist ein Blobless-Clone. Der erste Push holt fehlende Dateiinhalte
#    automatisch von upstream nach und lädt die ganze Orca-Historie hoch (GitHub nennt ca. 1,6 GB).
#    Das kann je nach Leitung lange dauern. Die lokale Branch "main" zeigt auf upstream/main
#    (Entwicklungsstand), NICHT pushen; nach dem Push lokal angleichen:
git fetch origin
git branch -f main origin/main
git branch -u origin/main main

# 4) Actions wieder erlauben und sofort alle Orca-Workflows abschalten
gh api -X PUT repos/tomden234/D5XSlicer/actions/permissions -F enabled=true -f allowed_actions=all
Get-ChildItem .github/workflows/*.yml | Where-Object { $_.Name -notlike 'd5x_*' } |
  ForEach-Object { gh workflow disable $_.Name --repo tomden234/D5XSlicer }
gh workflow list --all --repo tomden234/D5XSlicer      # alle Orca-Workflows: disabled_manually
#    (Fehlermeldungen bei reinen workflow_call-Workflows sind unkritisch. Erscheinen die
#     Workflows nicht in der Liste, Actions wieder abschalten und im Browser unter
#     Actions -> <Workflow> -> "..." -> "Disable workflow" prüfen.)

# 5) Pull Request öffnen (startet "D5X Windows build check"; erster Lauf ohne Cache dauert Stunden)
gh pr create --repo tomden234/D5XSlicer --base main --head ap0-fork-setup --title "AP0: Fork-Grundgerüst (D5X_ENABLE, Datenordner, CI, Doku)" --body "Siehe Software/slicer/ergebnisse/AP0/ERGEBNIS.md"

# 6) Nach dem Merge: CI einmal manuell auf main starten (füllt den Abhängigkeits-Cache für alle PRs)
gh workflow run d5x_build_windows.yml --repo tomden234/D5XSlicer --ref main
```

Notweg, falls der Push aus dem Blobless-Clone scheitert (vollständiger Klon + Bundle):
```powershell
git clone --no-checkout --branch v2.5.3 https://github.com/SoftFever/OrcaSlicer.git C:\dev\D5XSlicer_full
cd C:\dev\D5XSlicer_full
git fetch C:\Users\hesch\Nextcloud\Software\Backups\D5XSlicer_ap0-fork-setup_2026-12-02.bundle ap0-fork-setup:ap0-fork-setup
git remote add origin https://github.com/tomden234/D5XSlicer.git
git push origin 40c05129f566f3aef354ef4f9a6b3761fc678365:refs/heads/main
git push -u origin ap0-fork-setup
```

Empfohlen danach: Branch-Schutz für `main` (nur per Pull Request), `git config rerere.enabled true`.

## 10. Liste offener Probleme
1. **Build unbestätigt:** Kein Compiler/CMake auf dem Laptop, kein GitHub-Repo → weder lokaler
   Build noch CI-Lauf; erste echte Prüfung beim ersten PR oder lokalen Build (Abschnitt 3).
2. **VS Insiders nicht nutzbar:** `build_win.bat` ruft `vswhere` ohne `-prerelease` und findet die
   installierte Insiders-Ausgabe nicht; sie hat zudem keinen C++-Compiler. Stabile Ausgabe nötig (AP0-F6).
3. **Orca-Workflows müssen von Hand abgeschaltet werden** (nach dem ersten Push und nach jedem
   Orca-Update). Vergessen = Linux-, macOS-, Flatpak- und Windows-Builds pro PR, Kontingent schnell weg.
4. **CI-Laufzeit und Cache-Größe unbekannt:** private Windows-Runner haben 2 Kerne; ein kalter
   Abhängigkeitsbau könnte nahe an das 6-h-Limit kommen; Abhängigkeiten + ccache müssen in 10 GB passen.
5. **Compiler-Unterschied:** CI prüft clang-cl (wie Orca-CI), lokal ist MSVC Standard;
   MSVC-spezifische Fehler fängt die CI nicht.
6. **Push aus Blobless-Clone** überträgt ca. 1,6 GB und lädt vorher fehlende Inhalte nach; Notweg steht in Abschnitt 9.
7. **Gemeinsame Windows-Dateizuordnung:** Aktiviert man in D5XSlicer die Zuordnung für 3MF/STL/STEP,
   überschreibt sie Orcas Eintrag (gleiche ProgID ` Orca.Slicer.1`, `GUI_App::associate_files`). Standard aus. → AP3 (AP0-F8).
8. **Orca-Versionshinweis:** `check_new_version_sf()` meldet neue OrcaSlicer-Versionen auch im Fork. → AP3 (AP0-F8).
9. **Linux:** Die D-Bus-Namen der Einzelinstanz-Prüfung (`com.orcaslicer.OrcaSlicer.InstanceCheck…`,
   `InstanceCheck.cpp:254-256`) sind mit Orca gleich; nur relevant, falls je unter Linux gebaut wird.
10. **Paketinhalt bei OFF:** `resources/d5x/README.md` wird auch ohne Option mit installiert (harmlos, siehe Annahmen).
11. **Auftrag veraltet:** `build_release_vs2022.bat` und die Wiki-Adresse `how_to_build.html` existieren
    nicht mehr; Prompt-Vorlage für spätere Pakete anpassen.
