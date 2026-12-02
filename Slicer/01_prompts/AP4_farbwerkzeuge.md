# Prompt AP4: Farbwerkzeuge, Farbreduktion, Mischen, Regler (versandfertig)

Du bist C++/wxWidgets-Entwickler mit Erfahrung in OrcaSlicer (Mehrfarb-Bemalung, libslic3r) und Farbmetrik. Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich: G7, G8, G9), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` (Abschnitte Mehrfarb-Bemalung und Prime-Tower), `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Abschnitt 8 Farbe, Orca 2.5 "Mixed Filament"), `Software/Slicer/02_ergebnisse/AP1/ERGEBNIS.md` (Profil mit 8 Werkzeugen) und die D1-Entwürfe "Farbeditor" (`Software/Slicer/02_ergebnisse/D1/bilder/*farbeditor*.png`, Empfehlung V1 + V3). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Fakten aus AP0/R1 (nicht neu erfinden)
- `TriangleSelector` speichert Farben pro Dreieck (harte Grenze 32), 3MF-Attribut `paint_color`; Segmentierung in `MultiMaterialSegmentation.cpp`, aufgerufen in `PrintObject::slice_volumes`.
- Orca 2.5.3 bringt Farbmischung ("Mixed Filament") und Python-Plugins mit – zuerst prüfen, was davon wiederverwendbar ist, bevor Neues gebaut wird.
- Kein Prime-Tower (R1-F3, Annahme): Spülen an der festen Prime-Station.

## Ziel (Branch `ap4-farbwerkzeuge`, Basis `ap1-druckerprofil`)
1. **Farbeditor** für 8 Werkzeuge: Palette, Zuordnung Farbe → Werkzeug, Filamente trägt Tom ein, Zuordnung geht an den Drucker (G9, Übergabe über Moonraker/AP2 als Datenformat vorbereiten).
2. **Farbreduktion**: Modell mit vielen Farben (z. B. bemaltes 3MF, OBJ mit Texturfarben) auf ≤ 8 Werkzeugfarben abbilden (Farbabstand CIEDE2000), Vorschau vorher/nachher.
3. **Regler Farbtreue ↔ wenig Wechsel** (G7): kleine Farbinseln zusammenfassen, Wechsel je Schicht zählen, Zeit- und Abfallschätzung (Spülmenge je Wechsel aus R1/Bondtech) anzeigen.
4. **Mischen** (G8): Mischfarben aus 2–3 Werkzeugen (Wechselschichten/Dithering) als Rezepte; Grundlage für AP12 (CMYK-ähnlich). Rezepte in 3MF speichern (Schnittstelle I4 als Entwurf, Wunsch an Tom/Claude).
5. Nur kleine, markierte Orca-Eingriffe (`// D5X:`), Neues unter `src/d5x/color/`, Liste in `docs/d5x/UPSTREAM.md`.

## Tests
Unit-Tests für Farbabstand, Reduktion (bekannte Paletten), Inselzusammenfassung, Wechselzählung; Testmodelle (Minifigur 8 Farben, Farbverlauf); Screenshots, sobald gebaut werden kann (AP0-F6).

## Nicht machen
Keine KI-Teileerkennung (AP5), keine Mehrdüsen-Logik (AP11), keine Kipp-Funktionen.

## Abgabe
`Software/Slicer/02_ergebnisse/AP4/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen I4, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request), Bildern unter `bilder/`, Patch-Dateien.
