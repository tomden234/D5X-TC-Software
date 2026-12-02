# Prompt AP8: Kipp-Slicing und G-Code (versandfertig)

Du bist Entwickler für Slicing-Algorithmen (C++/libslic3r). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich), `Software/00_Gemeinsam/SCHNITTSTELLE_I3.md` (G-Code-Dialekt, festgelegt), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md`, `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` und das Twin-Ergebnis `Software/Digital Twin/02_ergebnisse/DT1/ERGEBNIS.md` (+ DT2). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Entscheidungen (aus ANTWORTEN.md)
Slicer gibt Maschinenposen aus (RTCP im Slicer). Bett nimmt den Hauptwinkel, der Kopf den Rest. Kippen wird direkt dynamisch gebaut, keine eigene Statikstufe. Basis ist Orca 2.5.3; geeignete Module aus PancakeSlicer (AGPL-3.0) dürfen gezielt portiert werden, Herkunft in `docs/d5x/UPSTREAM.md`.

## Ziel
Aus dem Ergebnis von AP7 (Kippbereiche und Winkel) einen druckbaren I3-G-Code erzeugen: Schichtbahnen, die zur gekippten Bettlage senkrecht stehen, mit korrekter Extrusion, Geschwindigkeit relativ zum Bett und RTCP-kompensierten Weltkoordinaten. Branch `ap8-kipp-slicing` im Repository D5XSlicer.

## Aufgaben
1. Schnittstelle zu AP7 (I5-Entwurf) lesen; fehlt AP7 noch, gegen eine Stub-Datei im selben Format arbeiten und das vermerken.
2. Slicing in gekippten Schichten: Werkzeugweg je Kippbereich aus Schnitt senkrecht zur Neigungsrichtung, Übergänge zwischen Bereichen ohne Lücken oder Doppelmaterial (Überlappung, Rampen in Winkel A/B/P/Q).
3. Verteilung der Neigung auf Bett und Kopf nach R1-F9 (Bett zuerst, Kopf ergänzt); Grenzen aus dem Twin (`/reachable_path`), Gelenkkegel konservativ.
4. RTCP im Slicer: Weltkoordinaten der Düsenspitze aus Bettlage berechnen (Kinematik 3-PRS aus I1/Twin, nicht neu erfinden; Referenzimplementierung ist die Python-Kinematik des Twins, in C++ nachbauen und gegen den Twin testen).
5. G-Code-Ausgabe genau nach I3 (`D5X_TILT`, `A B P Q`, `D5X_PARK_BED` vor Werkzeugwechseln); Prime-Station statt Prime-Tower.
6. Jede erzeugte Pose gegen den Twin prüfen (Batch); unerreichbar oder Kollision: Abschnitt zurück auf 0° mit normalem Support, im Bericht vermerken.
7. Tests: Unit-Tests der Geometrie, Rundlauftest "G-Code → Twin-Simulation → Abweichung der Düsenspitze < 0,1 mm", Beispielmodelle mit 45°-Überhang.

## Nicht machen
I3 nicht ändern (Schnittstellenwunsch schreiben), keine Firmware (AP9), kein dynamisches Verfahren über das Interpolationsverhalten aus I3 hinaus (AP10).

## Abgabe
`Software/Slicer/02_ergebnisse/AP8/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen I1/I3/I5, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request). Orca-Eingriffe mit `// D5X:` und in `UPSTREAM.md`.
