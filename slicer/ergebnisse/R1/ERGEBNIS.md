# R1 – Ergebnis: Recherche Referenzslicer

Paket: R1 (Recherche Referenzslicer, Klipper, Mini-PC, Prime-Tower) · Bearbeiter: Claude Opus 5.5 (Laptop Hendrik) · Datum: 2026-12-02

## Eingangsdaten
- `doku/gemeinsam/KONTEXT.md`, `doku/gemeinsam/ANTWORTEN.md`, `doku/MASTER_PROMPT.md`, Prompt `slicer/auftraege/R1_recherche-referenzslicer.md`.
- **Eingang geändert (CAD v12, 01.12.2026, vom Koordinator übergeben, noch nicht in KONTEXT.md):** Kopf ist ein **Hexapod-Delta** (6 Wagen, 2 je Turm, Arme 570 mm CFK, Kopfneigung bis ca. 35° in Bettmitte, zum Rand abnehmend; 6× NEMA 17 60 mm, AT3-Stahlcord); Bett ist eine **3-PRS-Parallelkinematik** (3× SFU1204, Streben 90 mm, Kreuzgelenke, bis 30° in jede Richtung, höhenverstellbar); Elektrik Pi 5, BTT Kraken (48 V, 6 Delta-Antriebe), Octopus Pro (3 Bettantriebe, Heizungen), Octopus (8 Einzüge, Trockenbox), INDX Link Board (USB), Pi Pico; 2 Kameras (Camera Module 3 / 3 Wide, CSI); 13,3"-HDMI-Display; Kammer bis ca. 55–60 °C. KONTEXT.md nennt noch „kardanisch, Kopf ca. 15°“ – R1 arbeitet mit dem CAD-Stand v12.

## Fertig
- `BEWERTUNG.md`: Tabelle mit 43 Einträgen (Slicer-Basis, nicht-planar/Mehrachs, Farbe/Mischen/Mehrdüsen, KI-Teileerkennung, Firmware/G-Code/Hardware) mit Lizenz/AGPL-Kompatibilität, Sprache, Aktivität, Reife, Maschinenmodell, Übertragbarkeit, Übernahme, Aufwand/Risiko, Empfehlung.
- `steckbriefe/` (18 Dateien): `orcaslicer-2.5.md`, `pancakeslicer.md`, `s3-s4-slicer.md`, `atomizer-atomslicer-3z.md`, `fractal-cortex.md`, `open5x.md`, `konische-slicer-rotbot-slicer4rtn.md`, `curvislicer-nonplanar-zaa.md`, `mageslicer.md`, `kalico-5axis.md`, `farbmischung-fullspectrum-colormix.md`, `geosam2.md`, `partfield-partsam.md`, `weitere-segmentierer.md`, `ki-laufzeit-amd-igpu.md`, `klipper-mainline-und-kalico.md`, `bondtech-indx.md`, `obico-und-rechner.md`.
- `EMPFEHLUNG.md`: bauen/übernehmen/lassen; Klipper-Variante (Kalico-Fork, mit Begründung aus dem Quelltext); Rechner (Pi 5 + Intel-Obico-Rechner); Prime-Tower (nein, feste Prime-Station); KI-Teileerkennung (GeoSAM2 + CGAL-Fallback); Farbe/Mehrdüsen; Risiken.
- `QUELLEN.md`: 104 Einträge, nur geöffnete Seiten, alle vom 2026-12-02.

### Wichtigste Befunde (neu gegenüber der Machbarkeitsstudie)
1. OrcaSlicer 2.5 (stabil seit 2026-11-07, aktuell 2.5.3) enthält Python-Plugins (eigene Reiter, Slicing-Pipeline, Printer-Agent), Farbmischung, gemischte Düsengrößen, Kollisionsvolumen und eine Belt-Transformationskette [Q1]–[Q10].
2. PancakeSlicer (AGPL-3.0, Orca-2.5.0-dev-Engine) hat einen WIP-5-Achs-Zweig mit genau der Architektur, die AP7/AP8 brauchen (Werkzeugpose ↔ Gelenkpose, Mehrrichtungs-Zerlegung, Kopf-Hüllkörper) [Q12]–[Q20].
3. In Klipper/Kalico kennt die Bewegungswarteschlange (trapq) nur x, y, z; Zusatzachsen per `GCODE_AXIS` sind nicht mit der Kinematik gekoppelt → Hexapod-Kopf und 3-PRS-Bett brauchen C-Kinematiken und für dynamisches Kippen eine Kernänderung; kalico-5axis zeigt den Weg [Q47][Q77][Q82].
4. Obico-Server läuft nicht auf dem Raspberry Pi [Q96].
5. INDX braucht keinen Prime-Tower zwingend; Prusa verzichtet ganz darauf [Q92][Q93].
6. Von den modernen 3D-Teilesegmentierern ist nur GeoSAM2 frei (Apache-2.0) lizenziert; PartField/PartSAM sind nur nicht-kommerziell, Hunyuan3D-Part schließt die EU aus [Q59][Q62][Q64][Q69].

## Nicht fertig
- **Keine Laufzeitmessungen** (GeoSAM2, CGAL, ONNX/DirectML) auf Hendriks Laptop: Download/Ausführen fremder Software war untersagt. Alle Laptop-Laufzeiten sind Annahmen.
- Paper-PDFs nicht gelesen: Cocco 2025 (zu groß), S³-Slicer, Open5x (nur Abstract), PartSAM-Anhang zur Laufzeit (abgeschnitten).
- Artikeltexte nicht lesbar: Tom's Hardware (PancakeSlicer, Bambu), All3DP (Snapmaker, HTTP 403); Duet-RTCP-Doku ohne Inhalt geliefert; gnu.org nicht erreichbar (Lizenzaussagen stattdessen über opensource.org/apache.org).
- PancakeSlicer-5-Achs-Code nur über Header und Dateibaum geprüft, keine Qualitäts- oder Testbewertung.
- Interna der Orca-2.5-Farbmischung (Vorhersagemodell, Anzahl Komponenten) nur aus Release-Notes.
- Nicht bewertet: FullControl, NeuralSlicer (nur Metadaten), Find3D (Lizenz unbekannt), Vulkan-Laufzeiten (z. B. ncnn).
- Keine Modell- und Preisrecherche für den Obico-Rechner.
- `doku/AUFGABEN.md` und `doku/gemeinsam/FRAGEN_OFFEN.md` nicht geändert (laut Auftrag Sache des Koordinators).

## Wie prüfen
Kein Code, daher keine automatischen Tests. Prüfanleitung für Claude/Tom:
1. Stichprobe Lizenzen: [Q36] (MAGE: PolyForm Shield), [Q59] (PartField: nur nicht-kommerziell), [Q62] (PartSAM: NVIDIA-Teil), [Q64]/[Q65] (GeoSAM2: Apache-2.0), [Q69] (Hunyuan: EU ausgeschlossen) öffnen.
2. Orca-2.5-Funktionen: Release v2.5.0-alpha/-beta auf https://github.com/OrcaSlicer/OrcaSlicer/releases lesen (Plugins, Color Mixing, Mixed Nozzle Sizes, Toolhead collision volumes, Belt).
3. PancakeSlicer: Zweig `dev`, Ordner `engine/src/libslic3r/Nonplanar/` und `engine/src/libslic3r/GCode/ToolKinematics.hpp` ansehen.
4. Klipper-Befund: `klippy/chelper/trapq.h` in Klipper (nur `x, y, z`) mit `klippy/chelper/trapq.h` in HjortCreations/kalico-5axis (`x, y, z, a, b`) vergleichen.
5. Obico: https://www.obico.io/docs/server-guides/hardware-requirements/ → Raspberry Pi „not supported“.
6. INDX: https://github.com/BondtechAB/INDX → Abschnitt Slicer-Setup: „A wipe tower is recommended for best results but not strictly required.“
7. Querprüfung: Jede Aussage in `EMPFEHLUNG.md` trägt eine `[Qn]`-Kennung oder ist als Annahme markiert.

## Berührte Schnittstellen
Keine geändert. Gelesen/bewertet mit Bezug zu I1 (Maschinenbeschreibung), I2 (Segmentierungsdienst), I3 (G-Code-Dialekt Kippen), I4 (3MF-Erweiterung), I5 (Analysebericht).

## Schnittstellenwünsche
- **I1 (Maschinenbeschreibung):** (a) Kinematik-Parameter für Hexapod-Delta (6 Wagen, Arm 570 mm, Gelenkpunkte an Wagen und Gelenkplatte, Gelenkwinkelgrenzen) und 3-PRS-Bett (Spindellagen, Strebe 90 mm, Kreuzgelenkgrenzen, parasitäre Querbewegung); (b) **positionsabhängige** Kopfneigungsgrenze (Tabelle oder Funktion über XY); (c) Kopf-Hüllkörper als Boxenliste (Vorbild Pancake `HeadEnvelope` [Q18]) und Hindernisse im Format der Orca-Kollisionsvolumen (Prismen mit Z-Bereich [Q1]) für INDX-Magazin, Prime-Station, Silikonwischer; (d) Werkzeugwechselzeit und Prime-Menge je Wechsel; (e) Dock- und Prime-Positionen aus dem Anteach-Assistenten.
- **I2 (Segmentierung):** Zusätzlich zum HTTP-Dienst einen **In-Prozess-Aufruf** im Orca-2.5-Plugin zulassen (gleiches JSON), damit für Tom kein Zusatzprogramm entsteht (G4). Prompt als Klickpunkt (Modellraum) + Flächenindex; Antwort Per-Face-Labels + Konfidenz + Qualitätsstufe.
- **I3 (G-Code Kippen):** posenbasiert festlegen: Werkzeugspitze XYZ, Kopfwinkel (2) und Bettpose (Höhe + 2 Winkel), Einheiten Grad; Modusbefehle `G43.4` (Nachführung an) / `G49` (aus) als Aliase wie in kalico-5axis/Marlin-Fork [Q47][Q89]; F-Semantik für reine Drehbewegungen (Grad/min wie [Q47]); maximale Segmentlänge und Winkelschritt (lineare Winkelinterpolation nur in kleinen Schritten [Q86]); eigener Befehl für Posenwechsel im Stillstand (Stufe 1); Achsbuchstaben gegen Klipper-Reservierungen prüfen (nicht geprüft).
- **I4 (3MF):** KI-Segmente als Orca-Bemalung (pro Dreieck) speichern plus Liste mit Segment-ID, Name, Farbe – so bleiben Projekte mit Orca lesbar.
- **I5 (Analysebericht):** Felder „Anzahl Werkzeugwechsel“ und „geschätzte Wechselzeit“ (für Farbe/CMYK), „Grund für nicht fertigbar“ (Vorbild AtomSlicer [Q45]).

## Offene Fragen und Annahmen
Format: `R1-Fn | Frage | Optionen | Annahme | betroffene Pakete`

- R1-F1 | Welche Klipper-Variante wird Basis der D5X-Firmware? | [ ] A Eigener Fork auf Kalico `main` (INDX-Referenz, Vorlage kalico-5axis) [ ] B Eigener Fork auf Klipper-Mainline + Modul `indx_klipper` [ ] C Mainline unverändert mit Gelenkraum-G-Code (Slicer rechnet alle 9 Antriebe) [ ] Sonstiges | A (weicht von der vorläufigen Annahme C2 „Mainline, Kalico Fallback“ ab) | AP9, AP2, AP8, I3
- R1-F2 | Welches Rechnerkonzept am Drucker? | [ ] A Pi 5 (Klipper, 2 CSI-Kameras, Display) + kleiner Intel-x86-Rechner nur für den Obico-Server [ ] B Ein Intel-x86-Mini-PC für alles, USB- statt CSI-Kameras [ ] C Pi 5 + RK3588-Board (NPU) für Obico [ ] Sonstiges | A | AP2, Elektrik/CAD, Stückliste
- R1-F3 | Prime-Tower für INDX? | [ ] A Kein Turm; feste Prime-Station (Abfallbehälter + Silikonwischer) am Rahmen; Turm nur als abschaltbare Option bei Bett 0° [ ] B Immer kleiner Prime-Tower [ ] C Turm automatisch nur bei stringenden Materialien [ ] Sonstiges | A | AP1, AP2, AP9, AP12
- R1-F4 | Unter welcher Lizenz stehen die Firmware-Änderungen? | [ ] A GPL-3.0 (wie Klipper/Kalico, später upstream-fähig) [ ] B Neue Dateien AGPL-3.0 (A5), geänderte Klipper-Dateien GPL-3.0 [ ] Sonstiges | B (folgt A5), bis Tom entscheidet | AP9
- R1-F5 | PancakeSlicer als zweite Upstream-Quelle übernehmen? | [ ] A Module gezielt portieren, Commit in `UPSTREAM.md`, Verbesserungen zurückgeben [ ] B Nur als Algorithmus-Referenz, eigener Code [ ] C Nicht nutzen [ ] Sonstiges | A | AP0, AP7, AP8, AP10
- R1-F6 | Mit welchem Modell startet die KI-Teileerkennung? | [ ] A GeoSAM2 als Plugin-Prototyp + CGAL-SDF-Fallback, Laufzeit auf beiden Laptops messen [ ] B Nur klassische Segmentierung (CGAL-SDF) [ ] C Auf ein neueres frei lizenziertes Modell warten [ ] Sonstiges | A | AP5, I2
- R1-F7 | Wie wird die Kammertemperatur gegen die INDX-Grenze (60 °C Umgebung) abgesichert? | [ ] A Kammer-Sollwert in der Firmware auf 50 °C begrenzen [ ] B 60 °C zulassen [ ] C Smart Head zusätzlich kühlen, dann bis 60 °C [ ] Sonstiges | A | AP1, AP9, Hardware
- R1-F8 | Wie fährt der Delta-Kopf das INDX-Magazin an? | [ ] A Radiale Anfahrt, Kopf 0° geneigt, Bett in Parkpose, eigene Makros statt Portal-Makros [ ] B Andere Bahn laut CAD (z. B. Magazin oben/seitlich) [ ] Sonstiges | A; Maße liefert DT1 aus CAD | AP2, AP9, DT1
- R1-F9 | Wie wird die Werkzeugneigung auf Bett und Kopf verteilt (Redundanz)? | [ ] A Bett übernimmt den Hauptwinkel, Kopf nur Rest und Feinnachführung [ ] B Kopf zuerst (leichter, schneller), Bett nur bei großen Winkeln [ ] C Optimierer entscheidet je Abschnitt (Zeit, Kollision) [ ] Sonstiges | A (Kopfgrenze nimmt zum Rand ab) | AP7, AP8, AP9, AP10, I3
- R1-F10 | Wer rechnet die Kinematik für den Kipp-G-Code (I3)? | [ ] A Slicer gibt Werkzeugspitze + Kopfwinkel + Bettpose in Maschinenkoordinaten aus, Firmware rechnet nur Antriebe (RTCP im Slicer) [ ] B Slicer gibt Werkstückkoordinaten + Werkzeugrichtung, Firmware macht RTCP (`G43.4`) [ ] Sonstiges | A für Stufe 1 und 2, B später optional | AP8, AP9, I3
- R1-F11 | Welche Orca-Version ist Basis? | [ ] A 2.5.3 (2026-11-28) [ ] B 2.4.2 (2026-07-07, ohne Plugins/Mischung) [ ] Sonstiges | A | AP0
- R1-F12 | Welche GPU, wie viel RAM und welche CPU hat Toms Laptop (G5)? | [ ] A Prüfskript ausführen lassen [ ] B Tom nennt die Daten [ ] Sonstiges | Wie Hendriks Laptop: keine CUDA → CPU- und DirectML/Windows-ML-Pfad sind Pflicht | AP5
- R1-F13 | Darf C3 angepasst werden: Kippachsen als C-Kinematik statt nur Python-Transformation? | [ ] A Ja: C-Kinematik (chelper) + Python für Konfiguration, Grenzen, Homing [ ] B Nein: reine Python-/Gelenkraum-Lösung trotz Nachteilen [ ] Sonstiges | A | AP9
- R1-F14 | Stufenplan für das Kippen? | [ ] A Stufe 1 statisch/multidirektional in der 6-Monats-Basis, Stufe 2 dynamisch danach (Pflicht-Testdruck bleibt) [ ] B Direkt dynamisch [ ] Sonstiges | A | AP7, AP8, AP9, AP10
- R1-F15 | Welche Kamera ist Obico-Primärkamera (nur sie wird für die Fehlererkennung ausgewertet)? | [ ] A Camera Module 3 Wide (Raum) = Primär, zweite Kamera = Detail/Düse [ ] B Umgekehrt [ ] Sonstiges | A | AP2

### Weitere Annahmen (ohne Frage)
- Obico-Rechner: Intel-x86 mit iGPU, Linux, ≥8 GB RAM (Annahme 16 GB); Pi 5 mit 8 GB. Keine Leistungsdaten von Obico veröffentlicht.
- Werkzeugwechsel D5X ~12–14 s wie bei INDX-Referenzsystemen; am Delta evtl. länger (Wege) – DT1 rechnet.
- KI-Laufzeit auf CPU/iGPU: Größenordnung Minuten möglich (unsicher), daher CGAL-Fallback.
- Stufe 1 des Kippens ist ohne trapq-Erweiterung umsetzbar (abgeleitet aus dem Quelltext, nicht erprobt).
- CGAL-Segmentierungspaket ist GPL v3+ (Gesamtaussage der CGAL-Lizenzseite, Paket nicht einzeln geprüft).

## Pull Request
Nicht möglich – keine GitHub-Zugangsdaten auf dem Laptop; Ablage über Nextcloud (`Software/slicer/ergebnisse/R1/`).
