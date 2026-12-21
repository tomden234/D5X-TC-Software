# Prompt R1: Recherche Referenzslicer (versandfertig)

Du bist Rechercheur und Softwarearchitekt für 3D-Druck-Slicer. Lies zuerst `Software/doku/gemeinsam/KONTEXT.md` und `Software/doku/gemeinsam/ANTWORTEN.md`. Du stellst Tom keine Rückfragen: Unklares kommt als Annahme in den Bericht.

## Ziel
Prüfe vor dem Bau, welche bestehenden Projekte wir für unseren Slicer-Fork (Orca-Basis, 5-Achs-Kippbett mit zwei Bettachsen, kippbarem Delta-Effektor, 8 Werkzeuge, Mehrdüsen, CMYK-ähnlicher Farbdruck) nutzen können. Öffne und lies die Originalseiten (Repositories, Paper, Doku), keine Suchtreffer-Schnipsel.

## Zu prüfen
Nicht-planar/Mehrachs: Open5x, S4 Slicer, RotBot und Slicer4RTN, CurviSlicer, Spycer (epit3d), PancakeSlicer, MageSlicer, ORNL Slicer 2, Slic3r NonPlanar Slicing, Fractal Cortex (Software des Fractal 5 Pro), Orca Z-Anti-Aliasing und aktuelle Orca-Versionen, dazu weitere, die du findest (Paper 2023 bis 2026, Hackaday, Github).
Farbe/Mischen: Orca-Fork FullSpectrum, Snapmaker-U1- und Prusa-Ansätze für Farbmischung, Orcas Mehrfarb-Bemalung (Segmentierung pro Dreieck), Mehrfach-Düsen in einem Druck.
Teileerkennung: PartField, PartSAM, GeoSAM2 und weitere offene Modelle für Teile-Segmentierung von Dreiecksnetzen. Prüfe Lizenz, Modellgröße, Laufzeit auf Laptop-GPU und CPU, Einbindung in C++/Python ohne zusätzliches Programm für Tom.
Klipper: Stand von Mehrachs-Unterstützung in Mainline und Kalico, bestehende Zusatzachsen und Kinematik-Module, G-Code-Konventionen für Kippachsen (RTCP-Ansätze).
Hardware-Softwarebezug: Bondtech INDX (Werkzeugwechsel, Prime-Tower nötig?), Obico lokal (Hardwarebedarf für lokale Fehlererkennung ohne Abo).

## Für jedes Projekt bewerten
Lizenz und AGPL-Kompatibilität, Sprache, Aktivität, Reife, welche Maschinenmodelle es annimmt, ob die Idee auf zwei Bettachsen plus kippenden Delta-Effektor übertragbar ist, was wir übernehmen können (Code, Algorithmus, Datenformat), Aufwand und Risiko der Übernahme.

## Abgabe
`Software/slicer/ergebnisse/R1/` mit: `BEWERTUNG.md` (Tabelle aller Projekte mit Bewertung und Empfehlung), je ein Steckbrief pro wichtigem Projekt, `EMPFEHLUNG.md` (was wir bauen, was wir übernehmen, was wir lassen; Klipper-Variante, Mini-PC-Empfehlung mit Begründung, Prime-Tower-Frage), `QUELLEN.md` (nur geöffnete Seiten mit Datum), `ERGEBNIS.md` (Format wie üblich, mit Offenen Fragen und Annahmen). Keine Aussagen ohne Quelle; Unsicheres als unsicher kennzeichnen.
