# Gemeinsamer Kontext für alle KIs (D5X-TC Slicer-Fork)

Diesen Text liest jede KI zuerst. Er steht auch am Anfang jedes Prompts in `Software/<Bereich>/01_prompts/`.

## Projekt
D5X-TC ist ein Delta-Toolchanger-3D-Drucker, Technikerprojekt von Hendrik Schuster und Tom Denner an der Rudolf-Diesel-Fachschule Nürnberg. Das Projekt wird Open Source. Es gibt kein Schulbudget.

- **Hexapod-Delta** (laut CAD v12): 3 Türme mit je 2 Wagen (6 Wagen), 6 Arme; der Effektor kippt selbst (Kopfneigung in der Mitte bis ca. 36°, bei Radius 175 mm ca. 22°, am Rand ca. 7°; Anforderung laut CAD-Studie). **3-PRS-Bett**: drei Kugelgewindespindeln mit Streben und Kreuzgelenken (keine kardanischen Achsen); das Bett kippt bis 30° in jede Richtung und verschiebt dabei seine Mitte um bis zu 28 mm (Ausgleich per RTCP). Quelle: Ergebnisse DT1/DT2 (`Digital Twin/02_ergebnisse/`). Entscheidungen von Tom: `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich, vor allem anderen lesen).
- Druckbereich Ø 420 mm, Höhe 500 mm, Bett bis 120 °C, beheizte geschlossene Kammer
- 8 Werkzeuge auf Basis Bondtech INDX
- Klipper auf Raspberry Pi 5 oder Mini-PC, Bondtech-Board als Controller, 2 Kameras mit Obico

## Ziel dieses Teilprojekts
Ein eigener Slicer als Fork von OrcaSlicer (AGPL-3.0, C++, wxWidgets, libslic3r). Er soll der Daily-Driver für den D5X-TC sein: Datei laden, Farben zuweisen, "Drucken" drücken. Besonders wichtig sind Farbbearbeitung für 8 Werkzeuge, KI-Teileerkennung (z. B. nur die Hand einer Minifigur auswählen), Kippbett-Unterstützung ("5 Achsen" statt Support, mit Machbarkeitsprüfung) und direkte Druckeranbindung über Moonraker.

Die vollständige Machbarkeitsstudie: Claude-Doc "D5X-TC: Machbarkeitsstudie Orca-Fork" (Link steht im Projekt-Chat). Dort stehen Arbeitspakete AP0 bis AP10 und die Schnittstellen I1 bis I5.

## Arbeitsweise (verbindlich)
1. Jede KI bearbeitet genau ein Arbeitspaket auf einem eigenen Git-Branch `ap<Nr>-<kurzname>`.
2. Alles Neue kommt in eigene Ordner, im Orca-Code nur kleine, markierte Einhängepunkte. Markierung im Code: Kommentar `// D5X:`.
3. Ergebnisse und Berichte liegen unter `Software/<Slicer oder Digital Twin>/02_ergebnisse/<Paket>/`. Jedes Paket enthält eine `ERGEBNIS.md` mit: was fertig ist, was nicht, wie man es testet, welche Schnittstellen berührt wurden, offene Fragen.
4. Schnittstellen I1 bis I5 ändert keine KI allein. Fehlt etwas oder passt etwas nicht, steht es in `ERGEBNIS.md` unter "Schnittstellenwunsch", und Tom entscheidet.
5. Nichts raten, was die Hardware betrifft. Annahmen stehen explizit in `ERGEBNIS.md`.
6. Tests: Alles, was ohne Drucker geht, bekommt automatische Tests. Was Hardware braucht, bekommt eine Testanleitung für Tom.
7. Sicherheit: Jeder Code, der den Drucker bewegt, hat einen Trockenlauf-Modus (keine Heizung, keine Extrusion) und konservative Grenzen. Kollisionsprüfung darf lieber zu streng als zu locker sein.
8. Sprache: Code und Kommentare Englisch, Berichte Deutsch.

## Schnittstellen (Entwurf)
| Nr | Name | Format |
| --- | --- | --- |
| I1 | Maschinenbeschreibung `d5x_machine.json` plus STL-Geometrien | JSON, STL |
| I2 | Segmentierungsdienst, lokaler HTTP-Dienst, `POST /segment` | JSON |
| I3 | G-Code-Dialekt fürs Kippen (Achse B, Nachführung der Werkzeugspitze) | Markdown-Spezifikation |
| I4 | Projektdatei-Erweiterung (Segmente, Farben, Kippbereiche) in 3MF | XML-Schema |
| I5 | Analysebericht (Überhang, Kippwinkel, Kollision, Urteil) | JSON |
