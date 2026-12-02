# Prompt AP0: Fork aufsetzen (versandfertig)

Du bist Softwareentwickler (C++/CMake) und setzt das Fundament für einen Fork von OrcaSlicer. Lies zuerst `Software/00_Gemeinsam/KONTEXT.md` und `Software/00_Gemeinsam/ANTWORTEN.md`.

## Aufgabe
1. Forke https://github.com/SoftFever/OrcaSlicer in das Konto/die Organisation: GitHub-Konto tomden234, privates Repository `D5XSlicer` (Arbeitsname). Zusätzlich muss es eine zweite lokale Kopie geben (siehe `ANTWORTEN.md`, Abschnitt Arbeitsweise). Arbeite auf einem Branch `ap0-fork-setup`. Nutze die jeweils aktuelle stabile Release als Basis und notiere in `ERGEBNIS.md` den genauen Tag/Commit.
2. Baue den Fork unter Windows (Visual Studio 2022, CMake) nach der offiziellen Anleitung (https://www.orcaslicer.com/wiki/developer_reference/how_to_build.html). Dokumentiere jeden Schritt, jede Stolperstelle und die Bauzeit in `Software/Slicer/02_ergebnisse/AP0/BUILD.md`, so dass Tom und andere KIs es reproduzieren können. Gib Schätzungen für Festplatten- und RAM-Bedarf an.
3. Lege die Ordnerstruktur an: `src/d5x/` (C++-Module), `resources/d5x/` (Profile, Themes, Icons), `d5x_services/` (Python-Dienste), `docs/d5x/`. Ergänze eine CMake-Option `D5X_ENABLE` und binde `src/d5x/` darüber ein. Ohne die Option muss der Build identisch zu Orca bleiben.
4. Lege eine Datei `docs/d5x/UPSTREAM.md` an: wie Orca-Updates eingespielt werden (Remote `upstream`, Rebase- oder Merge-Strategie, Liste aller Dateien außerhalb von `src/d5x/`, die verändert wurden, mit Begründung). Diese Liste muss bei jedem späteren Eingriff erweitert werden.
5. Ändere den Anzeigenamen und das Programmsymbol noch nicht (macht AP3). Ändere aber den Namen der Konfigurationsordner so, dass der Fork keine Einstellungen von installiertem OrcaSlicer überschreibt. Wähle dafür einen Platzhalternamen `D5XSlicer` und markiere ihn deutlich als vorläufig.
6. Richte eine einfache CI ein (GitHub Actions: Windows-Build mit Cache, soweit praktikabel; mindestens ein Prüflauf, dass der Fork baut).
7. Prüfe, ob und wie Orca Klipper-G-Code, Delta-/Rundbett-Profile und Moonraker-Upload schon unterstützt, und fasse in `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` zusammen, wo im Code das passiert (Dateien, Klassen). Das ist die Grundlage für AP1, AP2, AP4. Nenne ebenso den Ort der Mehrfarb-Bemalung (Segmentierungsdaten pro Dreieck) und der Prime-Tower-Logik.

## Nicht machen
Keine Funktionen bauen (Farbe, Kippen, Anbindung). Keine Änderungen am Slicing-Verhalten.

## Abgabe
`Software/Slicer/02_ergebnisse/AP0/` mit `ERGEBNIS.md`, `BUILD.md`, `ORCA_ANALYSE.md`. Der Branch ist gepusht, der Build läuft, die Anleitung funktioniert von null. Ende mit einer Liste offener Probleme.
