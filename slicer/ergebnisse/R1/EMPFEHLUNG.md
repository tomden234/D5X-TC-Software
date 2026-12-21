# R1 – Empfehlung: bauen, übernehmen, lassen

Stand: 2026-12-02. Quellen `[Qn]` siehe `QUELLEN.md`, Einzelbewertungen in `BEWERTUNG.md` und `steckbriefe/`. Alles, was nicht durch eine Quelle belegt ist, ist als **Annahme** markiert. Tom entscheidet; die Fragen stehen in `ERGEBNIS.md`.

## 0. Kurzfassung (die wichtigsten Empfehlungen)
1. **Basis OrcaSlicer 2.5.3** (2026-11-28): bringt Python-Plugins mit eigenem Reiter, Slicing-Pipeline-Haken und Druckeranbindung, Farbmischung, gemischte Düsengrößen, Kollisionsvolumen, ZAA und eine Belt-Transformationskette mit – vieles aus AP4/AP5/AP7/AP11/AP12 wird Konfiguration oder Plugin statt Kerneingriff [Q1]–[Q10].
2. **PancakeSlicer-Code übernehmen** (AGPL-3.0, Orca-2.5.0-dev-Engine): Nicht-planar-Module, Mehrrichtungs-Zerlegung, Kopf-Hüllkörper und eine abstrakte Werkzeug-/Gelenk-Kinematik sind das passendste vorhandene Fundament für AP7/AP8/AP10; dazu schreiben wir eine eigene D5X-Kinematik (Hexapod-Kopf + 3-PRS-Bett) [Q12]–[Q20].
3. **Firmware: eigener Fork auf Kalico-Basis** statt Mainline-Modul: Weder Mainline noch Kalico können einen Hexapod-Kopf oder ein 3-PRS-Bett ohne Kernänderung (trapq kennt nur x, y, z), Kalico ist aber INDX-Referenz und es gibt mit kalico-5axis eine GPL-Vorlage für ein 3-Stützen-Kippbett [Q46][Q47][Q76]–[Q85].
4. **Rechner: Pi 5 bleibt Klipper-Host (mit den 2 CSI-Kameras und dem Display), dazu ein kleiner Intel-x86-Rechner als lokaler Obico-Server**, weil der Obico-Server den Raspberry Pi nicht unterstützt und KI-Last nicht auf den Klipper-Host gehört [Q79][Q96][Q99][Q102].
5. **Kein Prime-Tower** für INDX: Bondtech nennt ihn „not strictly required“, Prusa verzichtet ganz und nutzt Abfallbehälter + Silikonwischer (~13 mg pro Wechsel); auf dem Kippbett wäre ein Turm zusätzlich ein Kollisionsproblem → feste, angeteachte Prime-/Wischstation am Rahmen [Q91]–[Q94].
6. **KI-Teileerkennung mit GeoSAM2** (einziges gefundenes Klick-Modell mit freier Lizenz, Apache-2.0) als Prototyp im eingebetteten Orca-Python, **CGAL-SDF** als schneller CPU-Fallback; PartField/PartSAM/Hunyuan3D-Part sind lizenzrechtlich ausgeschlossen [Q58]–[Q71].
7. **Kippen in zwei Stufen**: zuerst statisch/multidirektional (feste Pose je Abschnitt – geringes Firmware-Risiko), danach dynamisch (gekoppelte Bewegung, erweiterter trapq) für den Pflicht-Testdruck (A2).

## 1. Was wir übernehmen (Code)
Jede Übernahme kommt in einen eigenen Ordner, mit Herkunft, Commit/Version und Lizenz in `docs/d5x/UPSTREAM.md`.

| Quelle | Was | Lizenz | Ziel-Paket | Hinweise |
| --- | --- | --- | --- | --- |
| OrcaSlicer 2.5.3 [Q1] | gesamte Basis inkl. Plugin-System, Mixed Filament, Mixed Nozzles, Kollisionsvolumen, ZAA | AGPL-3.0 | AP0 | Basisversion „stabilste beim Start“ (D5) = 2.5.3 (Annahme, Frage R1-F11) |
| PancakeSlicer `dev` [Q14]–[Q20] | `libslic3r/Nonplanar/*` (Multiplanar, AutoOrient, HeadEnvelope, Conformal*, DeformSlice, OrientationField, Atom*), `libslic3r/GCode/ToolKinematics*`, `MachineKinematics*` | AGPL-3.0 (+ MIT/BSD-Teile mit Hinweisen) | AP7, AP8, AP10 | Gleiche Engine-Generation (2.5.0-dev); GUI ist Web → nicht übernehmbar; WIP-Code, Commit-Hash festhalten |
| kalico-5axis [Q46][Q47] | trapq-Erweiterung, Bett-Kinematik mit 3 Stützen, Tests, G43.4/G49-Aliase | GPL-3.0 | AP9 | Bett-Geometrie auf 3-PRS umrechnen; Entwicklung des Autors pausiert |
| Bondtech INDX / Kalico-INDX-Modul [Q85][Q92] | Toolboard-Treiber, Kalibriermakros | GPL-3.0 | AP9, AP2 | Dock-Makros für Delta neu schreiben (portal-orientiert) |
| GeoSAM2 [Q64][Q65] | Modellcode + Gewichte | Apache-2.0 (NOTICE beachten) | AP5 | Linux-README → Windows-Port; Blender durch eigenen Renderer ersetzen |
| CGAL Surface Mesh Segmentation [Q70][Q71] | SDF-Segmentierung | GPL v3+ (Annahme, Paketlizenz nicht einzeln geprüft) | AP5 | CPU, C++ |
| Prusa ColorMix C++17 [Q54] | Farbvorhersage | MIT | AP4, AP12 | Nur Prusament PLA kalibriert → eigene Messreihe |
| Snapmaker Orca [Q55] | „Match“-Zuordnung vieler Zielfarben | AGPL-3.0 | AP12 | Code gezielt lesen und portieren |
| 3Z-Kinematik [Q44] | Struktur inverse/forward für 3-Achs-Bett | MIT | DT1, AP9 | Formeln für 3-PRS neu herleiten |

## 2. Was wir als Algorithmus nachbauen (Referenz)
- **Fractal Cortex** [Q42]: Ablauf der multidirektionalen Zerlegung und Prüfungen (Stufe 1).
- **S³-Slicer + MotionPlanning** [Q29][Q30]: gekrümmte Schichten, Singularitäts- und Kollisionsvermeidung, Wahl der IK-Lösung (Stufe 2, AP10).
- **S4** [Q28]: Verformen–Slicen–Zurückformen (über Pancake `DeformSlice`).
- **Orca-Belt-Kette** [Q4]: Modell drehen → normal slicen → Bahnen zurückdrehen → Maschinenrahmen. Genau dieses Muster für **statisches Kippen**.
- **TCP-Konventionen** LinuxCNC/Marlin-Fork/kalico-5axis [Q47][Q88][Q89]: `G43.4` = Werkzeugspitzen-Nachführung an, `G49` = aus; F-Semantik bei reinen Drehbewegungen.
- **Klipper-PR #5791** [Q86]: Lehren – Winkel nicht als euklidische Achsen in die Junction-Deviation mischen, Orientierung nicht naiv linear interpolieren (fein segmentieren oder Quaternionen).

## 3. Was wir selbst bauen
- **D5X-Kinematik im Slicer**: Klasse gegen Pancakes `ToolKinematics`-Schnittstelle, aber erweitert um (a) Kopf- **und** Bettwinkel, (b) positionsabhängige Kopfneigungsgrenze (aus DT1), (c) Strategie zur Aufteilung der Neigung auf Bett und Kopf (Frage R1-F9).
- **D5X-Firmware-Kinematik (AP9)**: Hexapod-Delta (6 Wagen → Kopfpose, Gierwinkel fest 0) und 3-PRS-Bett (3 Spindeln → Höhe + 2 Winkel, inkl. parasitärer Querverschiebung) als C-Kinematik + Python-Klassen im Kalico-Fork.
- **Reiter „5 Achsen“ (AP7)**: Analyse, Orientierung, Urteil; als Orca-Pages-Plugin möglich [Q3], aber 3D-Ansicht/Animation braucht C++ (Annahme).
- **Anteach-Assistent (AP2)**: INDX-Docks, Prime-/Abfallposition, Silikonwischer; Delta-spezifische Wechselbahnen.
- **Segmentierungs-Plugin (AP5)** und **C++-Einhängepunkt**, der Labels in die Bemalung schreibt (Host-API ist nur lesend [Q10]).
- **Farbregler und CMYK-Wechselschichten (AP4/AP12)** auf Basis Orca Mixed Filament.

## 4. Klipper-Variante: Mainline oder Kalico (für 6 Wagen + 3-PRS-Bett)

### Technischer Befund (für beide gleich)
- Klipper-Delta kennt genau 3 Türme mit je einem Arm [Q76]; ein Hexapod-Delta mit 6 Wagen ist nicht vorhanden. Auch kein Forum-/GitHub-Projekt mit veröffentlichtem Code gefunden (HEXA-Drucker: Code privat [Q87]).
- Stepper-Positionen werden in C (`klippy/chelper/kin_*.c`) aus der trapq-Koordinate berechnet; diese hat nur **x, y, z** [Q78][Q82].
- `MANUAL_STEPPER … GCODE_AXIS=` macht Zusatzachsen in `G1` möglich, aber jede Zusatzachse hat ihren eigenen trapq und läuft linear für sich – **nicht** gekoppelt mit der Kinematik [Q77][Q82].
- Folge: Für **dynamisches** Kippen (Kopf- und Bettwinkel ändern sich während einer Extrusionsbewegung) braucht es eine Kernänderung: trapq-Koordinate um Winkel erweitern und neue C-Kinematiken. kalico-5axis zeigt genau das für (x, y, z, a, b) mit 3 Z-Stützen [Q47].
- **Stufe 1 (statisch)** geht ohne trapq-Erweiterung (Annahme, aus dem Quelltextbefund abgeleitet): Kopfneigung als Zustand der Hexapod-Kinematik, der nur im Stillstand geändert wird; Bett-Pose im Stillstand über ein eigenes Bett-Modul. Die C-Kinematik liest die Neigung aus ihrer eigenen Struktur. Das senkt das Risiko für die 6-Monats-Basis deutlich.

### Vergleich
| Kriterium | Mainline + eigenes Modul | Kalico-Fork |
| --- | --- | --- |
| INDX | Zusatzmodul `indx_klipper`, folgt Kalico [Q85][Q92] | nativ, Referenzimplementierung [Q85] |
| Hexapod-Kopf, 3-PRS-Bett | Kernänderung (chelper, toolhead) | Kernänderung; Vorlage kalico-5axis (GPL-3.0) [Q47] |
| Eigene Python-Teile | `klippy/extras` | Plugin-Ordner ohne „dirty tree“, Override erlaubt [Q84] |
| Temperatur (beheizte Kammer, Bett 120 °C) | PID | zusätzlich MPC, Dual-Loop-PID fürs Bett [Q84] |
| Community / Stabilität | größte | kleiner, bewusst „risky“ [Q83] |
| Rückweg | – | Git-Remote, Wechsel zu Mainline möglich [Q83] |

### Empfehlung
**Eigener Firmware-Fork „D5X-Firmware“ auf Kalico `main`**, mit
- neuen Dateien statt Änderungen, wo möglich: `kin_d5x_hexapod.c`, `kin_d5x_bed3prs.c`, `kinematics/d5x.py`, `extras/d5x_*.py`;
- minimalem, markiertem Patch an `trapq`/`toolhead` (erst für Stufe 2);
- Liste aller Kernänderungen (wie `UPSTREAM.md`), damit ein Wechsel zu Mainline möglich bleibt;
- Trockenlauf-Modus (keine Heizung/Extrusion) und konservativen Grenzen (KONTEXT Regel 7).

Das weicht von der vorläufigen Annahme „Mainline mit eigenem Modul, Kalico als Fallback“ (C2) ab und berührt C3 („Zusatzachsen mit Koordinatentransformation in Python“): Die Echtzeit-Schrittberechnung liegt in Klipper/Kalico in C; Python übernimmt Konfiguration, Grenzen, Homing und Rückwärtskinematik. Eine reine Python-Variante wäre nur als „Gelenkraum-G-Code“ möglich (Slicer rechnet alle 9 Antriebswerte, Firmware bewegt sie als Zusatzachsen) – mit Nachteilen: keine kartesischen Geschwindigkeitsgrenzen an der Düse, sehr große G-Code-Dateien, Interpolationsfehler, begrenzte Achsbuchstaben (Annahme; nicht getestet). → Fragen R1-F1 und R1-F13.

### Lizenz der Firmware
Klipper und Kalico sind GPL-3.0 [Q50]. Änderungen an deren Dateien bleiben GPL-3.0; neue Dateien können AGPL-3.0 sein (GPLv3/AGPLv3 §13 erlauben die Kombination [Q103]). Für spätere Weitergabe an Kalico/Klipper wäre GPL-3.0 einfacher → Frage R1-F4.

## 5. Rechner: Raspberry Pi 5 oder Mini-PC (inkl. lokaler Obico-Fehlererkennung für 2 Kameras)

### Fakten
- Obico-Server: **Raspberry Pi nicht unterstützt**; PC ab 4 GB RAM; Beschleunigung nur unter Linux mit NVIDIA CUDA, Intel OpenVINO (iGPU/Arc, amd64) oder RK3588-NPU; AMD nicht in den Images [Q96][Q99][Q101].
- Obico wertet ein Bild etwa alle 30–60 s aus [Q100] und nutzt dafür nur die **Primärkamera** [Q98].
- Pi 5 hat 2× MIPI für die beiden CSI-Kameras aus dem CAD [Q102]; ein x86-Mini-PC hat kein CSI.
- Klipper empfiehlt Pi 3/4/5; schwere Zusatzlast auf dem Host kann Druckfehler verursachen [Q79]; mehrere MCUs werden synchronisiert [Q81] (bei D5X: Kraken, Octopus Pro, Octopus, INDX Link, Pico).

### Varianten
| Variante | Aufbau | Vorteile | Nachteile |
| --- | --- | --- | --- |
| **A (Empfehlung)** | Pi 5 (8 GB, Annahme): Klipper/Kalico, Moonraker, Mainsail, KlipperScreen am 13,3"-Display, camera-streamer für 2 CSI-Kameras. **Zusätzlich** kleiner Intel-x86-Rechner mit iGPU (Linux, Docker, OpenVINO, ≥8 GB RAM, Annahme 16 GB) nur für den Obico-Server, im Elektronikraum, per Ethernet | Entspricht CAD v12; KI-Last getrennt vom Echtzeit-Host; Obico offiziell unterstützt; Pi-Ökosystem für CSI-Kameras | zwei Rechner, mehr Platz/Strom/Kabel |
| B | Ein Intel-x86-Mini-PC für alles, USB-Kameras statt CSI | ein Gerät, mehr Rechenreserve für die eigene Kinematik | CSI-Kameras aus CAD ersetzen; KI und Klipper auf demselben Host (Risiko laut Klipper-FAQ, durch niedrige Priorität minderbar – nicht geprüft) |
| C | Pi 5 + RK3588-Board (NPU) als Obico-Server | kompakt, ARM | eigenes Basis-Image bauen nötig [Q101] |
| D | Pi 5 allein, Obico auf Toms Heimserver | kein Zusatzgerät | verletzt „der Rechner muss das leisten“ (C6) |

**Empfehlung Variante A.** Sie hält das CAD, trennt Echtzeit und KI und ist die einzige Variante, die laut Obico-Doku direkt unterstützt ist und die CSI-Kameras behält. Kamera-Zuordnung (Annahme): Camera Module 3 **Wide** als Raum-/Primärkamera für die Fehlererkennung, Camera Module 3 als Detail-/Düsenkamera (ob Obicos „First Layer AI“ self-hosted läuft, ist unklar). Konkrete Modelle und Preise sind nicht recherchiert.

## 6. Prime-Tower für Bondtech INDX
- **Quellen:** Bondtech: Prime-Tower „recommended for best results but not strictly required“, klein halten, für stringende Materialien behalten [Q92]; Produktseite: nur „priming, not purging“ [Q91]. Prusa: kein Wischturm (bei so kleinen Mengen instabil), stattdessen Abfallbehälter mit Silikon-Düsenreiniger, ~13 mg pro Wechsel [Q93][Q94].
- **Empfehlung:** Toms Vermutung stimmt – **kein Prime-Tower im Normalfall.** Stattdessen feste Prime-Station am Rahmen (Abfallbehälter + Silikonwischer), per Anteach-Assistent gespeichert. Ablauf je Wechsel (Annahme, für AP2/AP9): Kopf auf 0° Neigung → Bett in sichere Pose → Werkzeug tauschen (~12–14 s inkl. Aufheizen [Q91][Q94]) → an Prime-Station ~13 mg ausstoßen → wischen → zurück. Prime-Tower in Orca bleibt als abschaltbare Option für planare Drucke (Bett 0°) mit stringenden Materialien.
- **Begründung D5X:** Ein Turm auf dem kippenden Bett müsste jede Bettpose mitmachen, wäre ein zusätzliches Kollisionsobjekt und kostet Platz auf dem runden Bett.
- **Folge für AP12:** Wechselzeit dominiert: Beispiel 500 Schichten × 1 Wechsel × 14 s ≈ 1,9 h zusätzlich (Annahme, ohne Wege). Der Regler „Farbtreue gegen Wechsel“ (G7) muss die Wechselanzahl sichtbar machen.

## 7. KI-Teileerkennung (AP5)
- **Modell:** GeoSAM2 (Apache-2.0, Klick → Per-Face-Labels, ~30 s/Form auf GPU laut Paper) [Q64]–[Q66]. Ausgeschlossen: PartField (NVIDIA, nur nicht-kommerziell) [Q59], PartSAM (enthält PartField-Code) [Q62], Hunyuan3D-Part (EU ausgeschlossen) [Q69], SAMesh (keine Lizenz) [Q68]; SAMPart3D zu langsam (~15 min) [Q66].
- **Fallback:** CGAL-SDF (CPU, C++, Sekunden bis ~1 min) für „Teile vorschlagen“ [Q70].
- **Einbindung ohne Zusatzprogramm (G4):** Orca-2.5-Plugin mit eingebettetem CPython und automatischer Abhängigkeitsinstallation [Q8][Q9]; Ergebnis per kleinem C++-Einhängepunkt in die Bemalung schreiben (Host-API nur lesend [Q10]).
- **Laufzeit ohne CUDA:** zuerst PyTorch-CPU messen; GPU-Pfad über ONNX + Windows ML / `onnxruntime-directml` (DirectML im Wartungsmodus) [Q72][Q73][Q75]; ROCm-PyTorch nur, wenn der Prozessor gelistet ist (Ryzen AI 9 HX 375/370/365) [Q74]. Keine eigenen Messungen (Ausführen fremder Software nicht erlaubt) – Zahlen für die Laptops sind offen.
- **Schnittstelle I2:** HTTP-Dienst bleibt möglich (vom Plugin im Slicer gestartet), zusätzlich ein In-Prozess-Aufruf wünschenswert → Schnittstellenwunsch in `ERGEBNIS.md`.

## 8. Farbe/CMYK und Mehrfach-Düsen
- **AP4/AP12:** auf Orca-2.5-Mixed-Filament aufbauen [Q1]; Prusa ColorMix (MIT, C++17) als Farbvorhersage [Q54]; „Match“-Logik von Snapmaker Orca für >4 Zielfarben [Q55]; FullSpectrum als Referenz für Dithering [Q51]. Schichthöhe 0,08–0,12 mm [Q52] bzw. ≤0,1 mm bei ≤0,4-mm-Düse [Q55].
- **AP11:** Orca „mixed nozzle sizes“ (Linienbreite in % je Düse, Zuordnung per „Filament for Features“/Bemalung, PA je Extruder) existiert seit 2.2.0-beta [Q2]; INDX-Düsen 0,25–1,0 mm [Q91]. Offen: Schichthöhen-Kopplung bei sehr unterschiedlichen Düsen (Wiki schweigt) – in AP11 prüfen.

## 9. Was wir lassen
Konische Slicer (RotBot, Slicer4RTN), CurviSlicer, Slic3r NonPlanar (durch ZAA/Pancake ersetzt), MAGE Slicer (PolyForm Shield), Spycer/FASP (Slicer nicht offen), ORNLSlicer (andere Zielgruppe), PartField, PartSAM, SAMesh, Hunyuan3D-Part (Lizenz), SAMPart3D (Laufzeit), Projekte ohne Lizenz.

## 10. Risiken
| Risiko | Wirkung | Gegenmaßnahme |
| --- | --- | --- |
| Hexapod-Kinematik ohne Vorbild in Klipper/Kalico | AP9 groß, kritischer Pfad für dynamisches Kippen | Stufe 1 ohne trapq-Patch; Kinematik zuerst in DT1 (Python) verifizieren, dann C |
| Redundanz Kopf + Bett (4 Winkel für 2 Freiheitsgrade) | unklare Bahnen, Singularitäten | feste Aufteilungsstrategie (Frage R1-F9), Singularitätsbehandlung nach [Q30] |
| Pancake-Code ist WIP | Fehler, Umbrüche | festen Commit übernehmen, eigene Tests gegen DT1 |
| INDX 60 °C Umgebung vs. Kammer 55–60 °C | Ausfall Smart Head | Kammer-Sollwert begrenzen (Frage R1-F7) |
| INDX-Makros portal-orientiert | Kollision beim Wechsel am Delta | eigene Wechselbahnen, Anteach, Trockenlauf |
| KI-Laufzeit auf iGPU/CPU unbekannt | AP5 zu langsam | CGAL-Fallback, Qualitätsstufe (G10), früh messen |
| Orca 2.5 jung (3 Bugfix-Releases in 3 Wochen) | Basis wandert | Tom entscheidet je Update (A6), Fork isoliert halten |
| Lizenzmischung (Apache-NOTICE, MIT/BSD-Hinweise) | Veröffentlichung | `THIRD_PARTY.md` mit allen Hinweisen pflegen |
