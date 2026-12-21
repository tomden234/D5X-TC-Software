# D5XSlicer unter Windows bauen (BUILD.md)

> **Status: lokal NICHT verifiziert.** Auf dem Laptop, auf dem AP0 bearbeitet wurde, ist nur
> Visual Studio 2026 **Insiders** ohne C++-Compiler (MSVC-Toolset) und ohne CMake installiert;
> laut Auftrag wurde keine Systemsoftware installiert. Diese Anleitung folgt der offiziellen
> Orca-Anleitung, dem Skript `build_win.bat` aus v2.5.3 und der Orca-CI. Der erste echte Build
> (lokal bei Tom oder über die CI) muss sie bestätigen; Abweichungen bitte hier nachtragen.

> **Nachtrag 19./20.12.2026: lokal gebaut auf Hendriks PC** (Windows 11, Ryzen 9 9950X3D, 94 GB RAM).
> Visual Studio 2022 **Build Tools** 17.14 (MSVC 14.44, Windows SDK 10.0.26100, CMake 3.31.6 der Build Tools),
> Strawberry Perl 5.42. `build_win.bat -d -j 16`: 26 min, `build_win.bat -s --build-dir build-d5x -j 16` mit
> `D5X_ENABLE=ON`: 11 min 27 s, zusammen 37 min, 0 Fehler. Erneuter Bau nach einer Änderung: etwa 60 s.
> Das Windows-11-SDK 10.0.22621 aus der Anleitung war nicht nötig. `ctest -R "^d5x_"`: 10 von 11 bestanden
> (`d5x_theme` rot, Kontrast der Akzentfarbe). Die Schätzung in Abschnitt 2 (1,5 bis 2,5 h) galt für den Laptop.

Basis: OrcaSlicer `v2.5.3` (Commit `40c05129f566f3aef354ef4f9a6b3761fc678365`), Branch `ap0-fork-setup`.

Quellen:
- Offizielle Anleitung „Build on Windows“:
  https://www.orcaslicer.com/wiki/developer_reference/how_to_build/how_to_build_windows.html
  (Quelltext: https://github.com/OrcaSlicer/OrcaSlicer_WIKI/blob/main/developer_reference/how_to_build/how_to_build_windows.md;
  die im Auftrag genannte Adresse `.../developer_reference/how_to_build.html` liefert inzwischen 404)
- `build_win.bat` im Repo (Hilfe: `build_win.bat -h`), Orca-CI `.github/workflows/build_deps.yml` und `build_orca.yml`
- Hinweis: Das im Auftrag genannte `build_release_vs2022.bat` gibt es in v2.5.3 nicht mehr; es heißt jetzt `build_win.bat`.

## 1. Überblick
Der Build hat zwei Stufen, beide über `build_win.bat`:
1. **Abhängigkeiten** (`-d`): Boost, wxWidgets, TBB, OpenCV, OCCT, OpenSSL u. a. werden aus
   `deps/` gebaut und nach `deps\build\OrcaSlicer_dep\` installiert. Einmalig, dauert am längsten.
2. **Slicer** (`-s`): OrcaSlicer bzw. D5XSlicer wird gegen diese Abhängigkeiten gebaut.

Mit der CMake-Option `D5X_ENABLE=ON` wird D5XSlicer gebaut (eigener Datenordner, `src/d5x/`).
Ohne sie entsteht ein unverändertes OrcaSlicer.

## 2. Ressourcenbedarf
| Größe | Wert | Quelle |
| --- | --- | --- |
| RAM | mindestens 16 GB | offizielle Anleitung („Minimum 16 GB RAM“) |
| Freier Plattenplatz | mindestens 23 GB | offizielle Anleitung („Minimum 23 GB free disk space“) |
| Plattenplatz, realistisch | ca. 40 GB für Release (Abhängigkeiten + ein Slicer-Baum mit PDB-Dateien), ca. 80 GB wenn zusätzlich Debug und ein zweiter Baum (`build` und `build-d5x`) | **eigene Schätzung**, nicht gemessen: Debug braucht einen eigenen Abhängigkeitsbaum (`deps\build-dbg`), PDBs sind in Release eingeschaltet (`SLIC3R_MSVC_PDB`) |
| Bauzeit | Beispiel-Log der offiziellen Anleitung: `0h 33m 4s`; ohne Angabe von Hardware und Stufe | offizielle Anleitung |
| Bauzeit, dieser Laptop (20 Threads, 32 GB) | erster Build gesamt ca. 1,5–2,5 h (Abhängigkeiten 45–90 min, Slicer 30–60 min); danach Änderungen in wenigen Minuten | **eigene Schätzung**, nicht gemessen |
| Bauzeit CI (privates Repo, 2 Kerne) | kalt ca. 3–5 h, mit warmen Caches ca. 0,5–1,5 h | **eigene Schätzung**, nicht gemessen |

Dieser Laptop hat 677 GB frei, 32 GB RAM, 20 Threads: ausreichend. Bei Speichermangel
(Fehler wie `C1060`, `C1076`, `C3859` oder „out of heap space“) die Parallelität begrenzen,
z. B. `-j 12` (bei MSBuild begrenzt das die Compiler pro Projekt, siehe `build_win.bat`).

## 3. Voraussetzungen (einmalig, installiert Tom)
| Werkzeug | Anforderung |
| --- | --- |
| Windows | 10 oder 11, 64 Bit |
| Visual Studio | 2026 (18), 2022 (17) oder 2019 ab 16.8, **stabile Ausgabe**, mit Workload „Desktopentwicklung mit C++“ (MSVC, Windows-11-SDK 10.0.22621, „C++-CMake-Tools“). Für den schnelleren clang-cl-Build zusätzlich „C++-Clang-Compiler für Windows“ und „MSBuild-Unterstützung für LLVM (clang-cl)“. |
| CMake | ab 3.13; Orca-CI nutzt 4.3.x. CMake 4 funktioniert (`build_win.bat` setzt `CMAKE_POLICY_VERSION_MINIMUM=3.5`). |
| Strawberry Perl | für den Bau von OpenSSL in den Abhängigkeiten |
| Git | vorhanden |
| optional | Ninja (VS bringt eines mit), NSIS (nur für den Installer), GitHub Desktop |

**Achtung, auf diesem Laptop:** Es ist nur „Visual Studio Community 2026 **Insiders**“
installiert (geprüft mit `vswhere -prerelease`: `isPrerelease: 1`, ohne `VC\Tools\MSVC`).
`build_win.bat` sucht Visual Studio mit `vswhere` **ohne** `-prerelease` und findet Insiders
deshalb nicht (geprüft: `vswhere -products * -latest` liefert hier nichts). Empfehlung: eine
stabile Ausgabe zusätzlich installieren. Am einfachsten aus dem Repo-Ordner:

```powershell
cd C:\dev\D5XSlicer
.\build_win.bat --install-vs ide      # VS 2026 Community (stabil) + CMake + Strawberry Perl + Git per winget
# für clang-cl zusätzlich:  .\build_win.bat --install-vs ide -l
# danach die Konsole neu öffnen (neuer PATH)
```

Alternativ von Hand (entspricht der offiziellen Anleitung):
```powershell
winget install --id=Microsoft.VisualStudio.Community -e --override "--add Microsoft.VisualStudio.Workload.NativeDesktop --includeRecommended --passive --wait"
winget install --id=Kitware.CMake -e
winget install --id=StrawberryPerl.StrawberryPerl -e
winget install --id=Git.Git -e
```

Notlösung ohne stabile Ausgabe (nicht getestet): in VS Installer bei Insiders die Workload
„Desktopentwicklung mit C++“ ergänzen und den Generator-Pfad fest vorgeben:
```powershell
$inst = "-DCMAKE_GENERATOR_INSTANCE=`"C:/Program Files/Microsoft Visual Studio/18/Insiders`""
$env:ORCA_DEPS_CMAKE_ARGS   = $inst
$env:ORCA_SLICER_CMAKE_ARGS = "$inst -DD5X_ENABLE=ON"
.\build_win.bat -d --vs 2026
.\build_win.bat -s --vs 2026 --build-dir build-d5x
```
(`--vs 2026` überspringt die Erkennung; der Ninja-/clang-cl-Weg `-l -x` funktioniert mit
Insiders nicht, weil auch dort `vswhere` ohne `-prerelease` gerufen wird.)

Prüfen, ob alles da ist (neue Konsole):
```powershell
cmake --version          # muss C:\Program Files\CMake\bin\cmake.exe sein, nicht Strawberry
where.exe cmake
perl -v
git --version
& "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -products * -latest -property displayName
```

## 4. Quellcode holen
Der Quellcode liegt **außerhalb** von Nextcloud (Entscheidung D4), z. B. `C:\dev\D5XSlicer`.
Kurzer Pfad ohne Leerzeichen, wegen der langen Pfade im Abhängigkeitsbaum.
```powershell
git clone https://github.com/tomden234/D5XSlicer.git C:\dev\D5XSlicer
cd C:\dev\D5XSlicer
git switch ap0-fork-setup          # bis der Pull Request in main ist
```
(Solange das GitHub-Repo noch nicht existiert: die vorhandene Arbeitskopie `C:\dev\D5XSlicer` nutzen.)

## 5. Bauen, Schritt für Schritt (PowerShell, im Repo-Ordner)
Keine „Developer Command Prompt“ nötig; `build_win.bat` sucht Visual Studio selbst.

1. **Abhängigkeiten** (einmalig, danach nur nach Orca-Updates, die `deps/` ändern):
   ```powershell
   .\build_win.bat -d
   ```
   Ergebnis: `deps\build\OrcaSlicer_dep\`.
2. **D5XSlicer bauen** (`D5X_ENABLE=ON`, eigener Baum `build-d5x`):
   ```powershell
   $env:ORCA_SLICER_CMAKE_ARGS = "-DD5X_ENABLE=ON"
   .\build_win.bat -s --build-dir build-d5x
   Remove-Item Env:\ORCA_SLICER_CMAKE_ARGS
   ```
   Ergebnis: `build-d5x\src\Release\orca-slicer.exe` (der Dateiname bleibt bis AP3 unverändert).
   In `cmd.exe` geht auch `build_win.bat -s --build-dir build-d5x --slicer-args "-DD5X_ENABLE=ON"`.
   Aus PowerShell **nicht** `--slicer-args`, weil PowerShell die Anführungszeichen entfernt und
   `cmd` das Argument am `=` trennt („Unknown argument“); deshalb die Umgebungsvariable.
3. **Selbsttest der D5X-Module:**
   ```powershell
   ctest --test-dir build-d5x -C Release -R "^d5x_" --output-on-failure
   ```
   Erwartet: `d5x_app_identity ... Passed`.
4. **Optional: unverändertes OrcaSlicer** zum Vergleich (Baum `build`, ohne Option):
   ```powershell
   .\build_win.bat -s
   ```
5. **Optional: Orca-Unit-Tests** im D5X-Baum:
   ```powershell
   $env:ORCA_SLICER_CMAKE_ARGS = "-DD5X_ENABLE=ON"
   .\build_win.bat -s --build-dir build-d5x --run-tests
   ```
6. **Nach Code-Änderungen** schneller neu bauen: `.\build_win.bat -s --build-dir build-d5x --no-configure`
   (die Option `D5X_ENABLE` bleibt im CMake-Cache von `build-d5x` gespeichert).
   **Deutsche D5X-Texte:** Der Bau schreibt am Ende die Sprachkataloge neu (`scripts/run_gettext.bat`).
   Die deutschen D5X-Texte stehen nicht in Orcas `.po`-Dateien, sondern in `resources/d5x/i18n/de.json`,
   und kommen erst durch `python src/d5x/tools/build_translations.py` in `resources/i18n/de/OrcaSlicer.mo`.
   `build_win.bat` ruft das Skript bei einem D5X-Baum selbst auf (`py -3`, sonst `python`). Mit
   `--no-gettext` oder ohne Python muss es von Hand laufen, sonst steht im Slicer z. B. „Toolheads“
   statt „Werkzeugköpfe“. Fehlende deutsche Texte listet das Skript auf, die Kataloge schreibt es trotzdem.
7. **In Visual Studio öffnen:** `build-d5x\OrcaSlicer.slnx` (VS 2026) bzw. `OrcaSlicer.sln`,
   Konfiguration `Release`, Startprojekt `OrcaSlicer_app_gui`.

Schneller (laut offizieller Anleitung „deutlich schneller“, aber Orca-Releases nutzen MSVC):
clang-cl mit Ninja, eigene Bäume `deps\build-clang` und `build-clang`:
```powershell
.\build_win.bat -d -l -x
$env:ORCA_SLICER_CMAKE_ARGS = "-DD5X_ENABLE=ON"
.\build_win.bat -s -l -x --build-dir build-d5x-clang
```

## 6. Prüfen, dass der Datenordner getrennt ist
1. OrcaSlicer (falls installiert) einmal starten und schließen; Änderungszeit merken:
   `Get-Item $env:APPDATA\OrcaSlicer | Select-Object LastWriteTime`
2. `build-d5x\src\Release\orca-slicer.exe` starten, Einrichtungsassistent durchklicken, schließen.
3. Erwartet: `Test-Path $env:APPDATA\D5XSlicer` ist `True`, darin `OrcaSlicer.conf` und `log\`;
   `%APPDATA%\OrcaSlicer` unverändert. Fenstertitel und Symbol zeigen weiter „OrcaSlicer“.
4. Gegenprobe: der Baum `build` (ohne Option) benutzt weiter `%APPDATA%\OrcaSlicer`.

## 7. Ohne lokalen Build: Programm aus der CI holen
Im GitHub-Repo: Actions → „D5X Windows build check“ → „Run workflow“, Haken bei
`upload_portable`. Nach dem Lauf das Artefakt `D5XSlicer_Windows_x64_portable_<commit>`
herunterladen (3 Tage verfügbar), entpacken, `OrcaSlicer\orca-slicer.exe` starten.
Kosten siehe `docs/d5x/UPSTREAM.md`, Abschnitt 6.

## 8. Stolperstellen
| Problem | Lösung |
| --- | --- |
| D5X-Texte im Slicer englisch („Toolheads“, „Parameters“) | `python src/d5x/tools/build_translations.py` laufen lassen und den Slicer neu starten (Abschnitt 5, Schritt 6) |
| VS Insiders wird nicht gefunden | stabile VS-Ausgabe installieren (Abschnitt 3); `vswhere` ohne `-prerelease` |
| `cmake --version` zeigt die CMake aus Strawberry Perl | in den System-Umgebungsvariablen `C:\Program Files\CMake\bin` vor `C:\Strawberry\c\bin` setzen (`build_win.bat` umgeht das selbst, direkte CMake-Aufrufe nicht) |
| „Unknown argument“ bei `--slicer-args` | Umgebungsvariable `ORCA_SLICER_CMAKE_ARGS` nutzen (Abschnitt 5) |
| `patch does not apply` beim Abhängigkeitsbau | `.\build_win.bat -d -c` (Abhängigkeitsbaum neu) |
| Build aus dem Nichts schlägt fehl | `.\build_win.bat -ds -c` (beide Bäume neu) |
| ON- und OFF-Build vermischt | getrennte Bäume (`build` und `build-d5x`) oder `-c` |
| Speicherfehler beim Kompilieren | `-j 12` oder kleiner |
| VS meldet „Build failed“ | laut offizieller Anleitung oft Fehlalarm, im Ausgabefenster nach einem Dateinamen mit Fehler suchen |
| ZLIB-Fehler beim Konfigurieren | ZLIB aus einer vcpkg-Installation entfernen (offizielle Anleitung) |
| Kontextmenü „Fix model“ fehlt | Windows-SDK wurde nicht gefunden (offizielle Anleitung, Abschnitt Troubleshooting) |
| Leere Seiten (Assistent, Startseite) | Microsoft WebView2 Runtime fehlt; Orca versucht sie zu installieren (`GUI_App.cpp`), sonst von Microsoft installieren |
| Repo in Nextcloud | nie im Nextcloud-Ordner bauen oder klonen (D4); Nextcloud kann `.git` beschädigen |
| Langsamer Build | Tipp (nicht geprüft): Virenscanner-Ausnahme für `C:\dev` |

## 9. Was AP0 nicht prüfen konnte
- Ob Konfiguration und Build mit `D5X_ENABLE=ON` und `OFF` fehlerfrei durchlaufen (kein Compiler, kein CMake auf dem Laptop).
- Die echten Bauzeiten und den echten Plattenbedarf.
- Ob die CI im privaten Repo in der Zeit- und Cache-Grenze bleibt.
Die Prüfschritte dafür stehen im AP0-Ergebnis (`Software/Slicer/02_ergebnisse/AP0/ERGEBNIS.md`,
Abschnitt „Wie prüfen“). Die Kopie dieser Anleitung im Repo liegt unter `docs/d5x/BUILD.md`.
