# Prompt AP3: Theme und Branding nach gewähltem Design (versandfertig, startet erst nach Toms Auswahl in D1)

Du bist C++/wxWidgets-Entwickler mit Gespür für UI-Design. Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (v. a. Abschnitt 6 Design), `Software/Slicer/02_ergebnisse/D2/ERGEBNIS.md`, `VERGLEICH.md`, die Token-Datei der von Tom gewählten Stilrichtung (`D2/tokens/<variante>.json`) und `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` (Abschnitt Theme/Farben). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

**Voraussetzung:** Tom und Hendrik haben in `ANTWORTEN.md` eine Variante und ein Logo aus **D2** (Design-Runde 2 im Stil von Bambu Studio, Abschnitt 9 in `ANTWORTEN.md`) gewählt. Die Bronze-Richtung aus D1 ist überholt. Fehlt die Wahl, ist das Paket blockiert (nicht raten).

## Aufgaben (Branch `ap3-theme`)
1. Theme-Lader: liest die Token-JSON (hell/dunkel) aus `resources/d5x/themes/` und setzt Farben, Abstände, Schriftgrößen in Orcas Farbsystem; umschaltbar (Standard hell mit leicht gebrochenem Weiß, Akzente Petrol und Orange/Fuchsia-Orange, dunkles Thema zusätzlich; Aufbau wie Bambu Studio, keine Bambu-Assets).
2. Startseite nach dem gewählten D1-Entwurf (Basis: Druckerzentrale-Platzhalter aus AP2, wenn vorhanden).
3. Branding: Anzeigename "D5XSlicer" (vorläufig, an einer Stelle austauschbar), Programmsymbol, Splash, Logo als SVG mit austauschbarem Namen.
4. Nur kleine, markierte Eingriffe in Orca (`// D5X:`), Liste in `docs/d5x/UPSTREAM.md`.
5. Tests: Token-JSON-Validierung, Kontrastprüfung (WCAG AA) im CI, Screenshots hell/dunkel.

## Abgabe
`Software/Slicer/02_ergebnisse/AP3/` mit `ERGEBNIS.md`, Screenshots unter `bilder/`, Patch-Dateien.
