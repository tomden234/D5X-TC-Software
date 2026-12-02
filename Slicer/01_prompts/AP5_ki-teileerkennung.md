# Prompt AP5: KI-Teileerkennung, im Slicer eingebaut (versandfertig)

Du bist Entwickler für 3D-Geometrie-KI (Python/PyTorch/ONNX) und OrcaSlicer-Plugins (C++/Python). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich: G2, G3, G4, G5, G10), `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Abschnitt 7) mit den Steckbriefen `geosam2.md`, `partfield-partsam.md`, `weitere-segmentierer.md`, `ki-laufzeit-amd-igpu.md`, und `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` (Mehrfarb-Bemalung: `TriangleSelector`, 3MF `paint_color`). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Vorgaben
- Klick aufs Teil plus Vorschläge zur Auswahl (G2); erkannte Teile benannt, sonst nummeriert, umbenennbar (G3); läuft lokal auf dem Laptop, **im Slicer eingebaut**, kein zusätzliches Programm für Tom (G4); Qualitätsstufe in den Einstellungen (G10).
- Modell laut R1: **GeoSAM2** (Apache-2.0) als Hauptweg, **CGAL-SDF** (CPU) als schneller Fallback. PartField/PartSAM/Hunyuan3D-Part sind lizenzrechtlich ausgeschlossen.
- Laptops ohne CUDA (Hendrik: AMD Radeon 880M, 32 GB RAM; Tom unbekannt, R1-F12): CPU-Pfad Pflicht, GPU über ONNX Runtime + DirectML/Windows ML optional.
- Einbindung: Orca-2.5-Python-Plugin mit eingebettetem CPython (R1 [Q8][Q9]); Ergebnis über einen kleinen, markierten C++-Einhängepunkt (`// D5X:`) in die Bemalung schreiben (Plugin-Host-API ist nur lesend). Schnittstelle **I2** (`POST /segment`, JSON) als Entwurf festhalten; zusätzlich In-Prozess-Aufruf (Schnittstellenwunsch).
- Modellgewichte: Download nur nach Freigabe durch Tom (Quelle, Größe, Lizenz in `ERGEBNIS.md` nennen); Gewichte nicht ins Git.

## Aufgaben (Branch `ap5-teileerkennung`)
1. Segmentierungsdienst (Python, `d5x_services/segment/`): Eingabe Dreiecksnetz + Klickpunkt(e), Ausgabe Label je Dreieck, Namen/Vorschläge, Laufzeit; Backends `geosam2`, `cgal_sdf`, Auswahl nach Qualitätsstufe.
2. Plugin "Teile erkennen" mit Klick-Auswahl und Vorschlagsliste; Übernahme als Farbsegmente (bis 8 Werkzeuge) und Speicherung in 3MF (Entwurf I4: Segmentnamen).
3. Laufzeitmessung auf Hendriks Laptop (CPU, DirectML) mit 3 Testmodellen (Minifigur, Mechanikteil, organisch); Tabelle in `ERGEBNIS.md`.
4. Tests: Dienst mit kleinen Testnetzen (Würfel + Zylinder → 2 Segmente), I2-Schema-Validierung, Plugin-Logik ohne GUI.

## Nicht machen
Keine Farbwerkzeuge (AP4), keine nicht frei lizenzierten Modelle, kein Cloud-Dienst.

## Abgabe
`Software/Slicer/02_ergebnisse/AP5/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse/Laufzeiten, Schnittstellen I2/I4, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request), Bildern unter `bilder/`.
