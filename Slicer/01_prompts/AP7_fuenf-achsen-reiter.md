# Prompt AP7: Reiter "5 Achsen" – Analyse, Orientierung, Urteil (versandfertig)

Du bist Entwickler für Geometrieverarbeitung (C++/libslic3r) und Slicer-Oberflächen (wxWidgets). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich, v. a. E3–E10), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md`, `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (übernehmbare Algorithmen) und das Twin-Ergebnis `Software/Digital Twin/02_ergebnisse/DT1/ERGEBNIS.md` mit `openapi.json` und `d5x_machine.json`. Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Maschine (aus DT1, nicht raten)
- Bett: 3-PRS, kippt bis 30° in jede Richtung, hebt/senkt; parasitäre Verschiebung der Bettmitte bis 28 mm und kleine Drehung – der Twin rechnet das (RTCP).
- Kopf: Hexapod-Delta, der Effektor selbst kippt (in der Mitte bis ca. 35°, zum Rand weniger; Karte in DT1).
- INDX: direkt auf der Platte nur ca. 9–18° Relativneigung Düse/Fläche, volle 30° erst ab ca. 24 mm Bauteilhöhe (BETT_30GRAD).

## Ziel
Eigener Reiter "5 Achsen" im D5XSlicer (Branch `ap7-fuenf-achsen`): Überhanganalyse, Vorschlag von Kippwinkeln (änderbar), Machbarkeitsurteil mit Begründung, Animation von Bett und Kopf. Noch kein G-Code (AP8).

## Aufgaben
1. Überhanganalyse je Dreieck/Region (Grenze Standard 45°, einstellbar, Kippen abschaltbar; normale Stützen bleiben Option).
2. Kippwinkel-Vorschlag je Schicht/Bereich (Bett a/b und Kopfneigung), Regler Qualität gegen Zeit; manuelle Änderung möglich, rückgängig machbar.
3. Machbarkeit: jede vorgeschlagene Lage über den Twin-Dienst prüfen (`/reachable_path`, mit Kollision gegen das bereits gedruckte Teil); Urteil grün/gelb/rot mit Gründen (Codes aus DT1).
4. Analysebericht als Schnittstelle I5 (JSON) – Entwurf des Schemas, Wunsch an Tom/Claude zur Festlegung.
5. Automatisches Orientieren (normal und 5 Achsen) als eigener Reiter, rückgängig machbar (E9).
6. Vorschau: Animation von Bett und Kopf mit Kollisionsmarkierung (E10), Daten aus dem Twin.
7. Tests: Algorithmen als Unit-Tests (C++ oder Python-Referenz), Integration gegen `d5x-twin serve`.

## Nicht machen
Kein Kipp-G-Code (AP8), keine Klipper-Änderungen (AP9), I3 nicht allein festlegen.

## Abgabe
`Software/Slicer/02_ergebnisse/AP7/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen I1/I5, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request), Screenshots unter `bilder/`. Orca-Eingriffe mit `// D5X:` und in `UPSTREAM.md`.
