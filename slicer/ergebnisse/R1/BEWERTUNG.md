# R1 – Bewertung aller geprüften Projekte

Stand: 2026-12-02. Quellen `[Qn]` siehe `QUELLEN.md`. Aktivität = letzter Push laut GitHub-API [Q50], sofern nicht anders angegeben.

**Bezugsmaschine (CAD v12, 01.12.2026):** Hexapod-Delta (6 unabhängige Wagen, 2 je Turm, Arme 570 mm, Kopf kippt bis ca. 35° in Bettmitte, zum Rand abnehmend) + 3-PRS-Bett (3 Spindeln SFU1204, Streben 90 mm, Kippen bis 30° in jede Richtung, höhenverstellbar) + 8 INDX-Werkzeuge. Damit hat die Maschine **zwei** Möglichkeiten, die Werkzeugrichtung zum Werkstück zu ändern (Kopf und Bett) – redundant.

**Legende Lizenz:** ✓ = mit AGPL-3.0 kombinierbar (AGPL/GPL-3.0 über AGPL §13 [Q103], MIT/BSD, Apache-2.0 [Q104], LGPL-3.0); ✗ = nicht übernehmbar (nicht-kommerziell, Gebietsausschluss, Wettbewerbsverbot, keine Lizenz).
**Legende Empfehlung:** **Basis** – darauf bauen; **Code** – Code gezielt übernehmen; **Algo** – Algorithmus nachbauen/Referenz; **Nutzen** – vorhandene Funktion verwenden; **Lassen**.
**Übertragbarkeit:** hoch / mittel / gering auf „Hexapod-Kopf + 3-PRS-Bett“.

## 1. Slicer-Basis, nicht-planar und Mehrachs
| # | Projekt | Lizenz | Sprache | Aktivität | Reife | Maschinenmodell | Übertragbar | Was übernehmen | Aufwand / Risiko | Empfehlung |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | **OrcaSlicer 2.5.3** [Q1] | AGPL-3.0 ✓ | C++, eingebettetes Python | 2026-12-02; v2.5.3 vom 2026-11-28 | hoch; Plugins/Design-Tab experimentell | 3-Achs, Delta, Toolchanger, IDEX/IQEX, Belt | Basis | Plugins (Pages, Slicing-Pipeline, Printer-Agent), Belt-Transformationskette, Mixed Filament, Mixed Nozzles, Kollisionsvolumen, ZAA | gering / 2.5 sehr jung | **Basis** |
| 2 | **PancakeSlicer** [Q12]–[Q20] | AGPL-3.0 ✓ (+MIT/BSD-Teile) | C++ (Orca 2.5.0-dev), Go, Web | 2026-11-30 | Nicht-planar experimentell, 5-Achs-Zweig WIP | 3-Achs mit Kopfmodell; dev: Tisch BC/AC, Kopf AB/BC | **hoch** | `Nonplanar/*` (Multiplanar, AutoOrient, HeadEnvelope, Conformal, DeformSlice, Atom), `ToolKinematics` (Pose↔Gelenke, Linearisierung, RTCP-Flag) | mittel–hoch / WIP, Ein-Personen-Projekt | **Code** |
| 3 | S³-Slicer [Q29] | BSD-3 ✓ | C++/Qt/MKL, Windows | 2025-04-24 | Forschung (SIGGRAPH Asia 2022) | allgemein Mehrachs | mittel | Quaternionenfeld-Deformation für gekrümmte Schichten | hoch / Portierung | **Algo** (AP10) |
| 4 | MultiAxis_3DP_MotionPlanning [Q30] | BSD-3 ✓ | C++/Qt | 2024-12-11 | Forschung (RA-L 2021) | Mehrachs, IK mit 2 Lösungen | hoch (Bahnplanung) | Singularitäts- und Kollisionsvermeidung per Graphsuche | mittel–hoch | **Algo** (AP10) |
| 5 | S4 Slicer [Q27][Q28] | GPL-3.0 ✓ | Python/Jupyter | 2025-04-26 | Prototyp | 4-Achs Core R-Theta | mittel | Verformen → planar slicen → zurückformen | mittel / rechenintensiv | **Algo** (über Pancake `DeformSlice`) |
| 6 | Atomizer / AtomSlicer [Q45][Q50] | BSD-3 ✓ / MIT ✓ | Python / C++ | 2026-04 / 2026-10 | Forschung (SIGGRAPH 2026) | Mehrachs, Werkzeugrichtungsfeld | mittel–hoch | Feld-ausgerichtete Schichten, kontinuierliche Bahnen | hoch / Forschungscode | **Code** über Pancake (dort eingebettet) |
| 7 | 3Z-Kinematik (Cocco et al.) [Q43][Q44] | MIT ✓ (Referenzdatei) | Python | 2025 | Paper SCF 2025, Drucke bis 30° | Bett kippt über 3 Z-Achsen | **hoch** (Bett) | inverse/forward-Kinematik als Muster für 3-PRS | gering–mittel / Geometrie anders | **Algo** (DT1, AP9) |
| 8 | Fractal Cortex [Q42] | GPL-3.0 ✓ | Python | 2025-07-22 | früh, keine Stützen | Fractal 5 Pro (CoreXY + Drehachsen, Details offen) | hoch (Stufe 1) | multidirektionale Zerlegung, Kollisionsreihenfolge | gering | **Algo** |
| 9 | Open5x [Q23]–[Q26] | MIT ✓ | Grasshopper, RRF-Config | 2024-04-02 | veröffentlicht (CHI 2022) | 2 Drehachsen am Bett, ohne Firmware-TCP | mittel (Konzept) | Kalibrierideen; Slicer-seitige Koordinatenrechnung | – | **Lassen** (Referenz) |
| 10 | RotBot / Transform [Q31] | GPL-3.0 ✓ | Python | 2023-10-16 | Paper 2021 | Drehachse Z + 45°-Düse | gering | – | – | **Lassen** |
| 11 | Slicer4RTN [Q32] | LGPL-3.0 ✓ | Perl | 2021-07-12 | Alpha, 5-Achs nur simuliert | 4-Achs RTN | gering | – | – | **Lassen** |
| 12 | CurviSlicer [Q33] | AGPL-3.0 ✓ | C++ | 2025-03-28 | Forschungsprototyp | 3-Achs, leicht gekrümmt (IceSL) | gering | – | IceSL-Abhängigkeit (Lizenz ungeprüft) | **Lassen** |
| 13 | Slic3r NonPlanar (Ahlers) [Q40][Q41] | AGPL-3.0 ✓ | C++/Perl | 2023-12-11 | experimentell | 3-Achs, nur Oberseiten | gering | – | veraltet | **Lassen** |
| 14 | Orca Z-Anti-Aliasing [Q1] | AGPL-3.0 ✓ | C++ | in Orca seit 2.4.0 | Release, Expert-Modus | 3-Achs | – | ist schon in der Basis | keiner | **Nutzen** |
| 15 | Spycer / FASP / goosli (epit3d) [Q34][Q50] | Spycer MIT ✓; FASP nicht offen ✗; goosli MIT ✓ | Python / Go | 2026-08-29 / 2022-11-05 | Viewer; Slicer geschlossen | epit3d-5-Achs (Bettrotation) | gering | – | – | **Lassen** |
| 16 | MAGE Slicer [Q35]–[Q37] | PolyForm Shield ✗ | C#/.NET | 2025-09-17 | früh | ≥4 Achsen, Simulator separat | mittel (Ideen) | nur Datenformat-Idee (Punkt + Normale + Dicke + Breite) | Lizenz | **Lassen** |
| 17 | ORNLSlicer (ehem. Slicer 2) [Q38][Q39] | GPL-3.0 ✓ | C++ | 2026-11-30 | reif (Industrie-AM) | FDM/DED, viele CNC-Syntaxen; Mehrachs laut README nicht beschrieben | gering | ggf. Struktur der G-Code-Writer | groß, fremde Codebasis | **Lassen** (Referenz) |
| 18 | Vector3DP [Q48] | GPL-3.0 ✓ (Komponenten einzeln, nicht geprüft) | Python/PyQt/PyTorch | 2026-12-01 | Lehr-/Forschungssoftware | Mehrachs, Postprozessor nötig | mittel | Feld-basierte Planung als Lehrbeispiel | – | **Algo** (Referenz) |
| 19 | NeuralSlicer [Q50] | GPL-3.0 ✓ | Python | 2024-10-15 | Forschung | nur Metadaten geprüft | – | – | – | **Lassen** (nicht bewertet) |
| 20 | 5-Axis-Hybrid-Printer-Klipper [Q49] | keine Lizenz ✗ | Python | 2026-07-03 | Abschlussprojekt | Polar-Bett + Kippdüse, eigenes Kinematikmodul | gering | – | Lizenz | **Lassen** |

## 2. Farbe, Mischen, Mehrfach-Düsen
| # | Projekt | Lizenz | Sprache | Aktivität | Reife | Übertragbar auf 8 INDX-Werkzeuge | Was übernehmen | Empfehlung |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 21 | Orca 2.5 Mixed Filament (aus Bambu Studio) [Q1] | AGPL-3.0 ✓ | C++ | 2.5.0 (2026-11-07) | Release | hoch | 2–3er-Mischungen, Sublayer, Gradient, Decompose Color, CMYW/RYBW-Import | **Basis** (AP4/AP12) |
| 22 | OrcaSlicer-FullSpectrum [Q51][Q52] | AGPL-3.0 ✓ | C++ | 2026-11-06 | aktiv, auf Hardware getestet | hoch | Dithering-/Kadenz-Parameter, Vorschau | **Algo** (Referenz) |
| 23 | Snapmaker Orca „Full Spectrum“ [Q55] | AGPL-3.0 ✓ | C++ | v2.4.2 (2026-11-27) | Release | hoch | „Match“-Zuordnung für >4 Farben, Ratio/Cycle/Gradient | **Code** (gezielt, AP12) |
| 24 | Prusa ColorMix (prusa-fdm-mixer) [Q53][Q54] | MIT ✓ | TypeScript + C++17 | 2026-12-01 | Release (PrusaSlicer 2.9.6) | mittel (nur Prusament PLA kalibriert) | Farbvorhersage-Modell (C++17, ohne Abhängigkeiten) | **Code** (AP4/AP12) |
| 25 | filament-mixer (Kubelka-Munk) [Q50] | MIT ✓ | Python | 2026-03-03 | klein | mittel | Vergleichsmodell | **Lassen** (Referenz) |
| 26 | Orca-/PrusaSlicer-Bemalung (pro Dreieck) [Q5][Q56] | AGPL-3.0 ✓ | C++ | Bestand | reif | hoch | Speicherort für KI-Segmente und Farben; Ausdehnung nach innen | **Nutzen** |
| 27 | Orca Mixed Nozzle Sizes [Q1][Q2] | AGPL-3.0 ✓ | C++ | seit 2.2.0-beta | Release | hoch | Linienbreite in % je Düse, Zuordnung per Feature/Bemalung | **Basis** (AP11) |

## 3. KI-Teileerkennung
| # | Projekt | Lizenz | Laufzeit / Größe | Eingabe → Ausgabe | Laptop ohne CUDA | Empfehlung |
| --- | --- | --- | --- | --- | --- | --- |
| 28 | **GeoSAM2** [Q64]–[Q66] | Apache-2.0 ✓ (Code + Gewichte) | ~30 s/Form (GPU); 154 M Parameter, 294–588 MB | Klick/Maske auf Ansicht → Per-Face-Labels | „CPU supported but slow“; Linux im README; Blender fürs Rendern | **Code** (Prototyp + Messung) |
| 29 | PartField [Q58]–[Q60] | NVIDIA, nur nicht-kommerziell ✗ | ~10 s/Form | Feature-Feld → Teilebaum | CUDA 12.4 | **Lassen** |
| 30 | PartSAM [Q61]–[Q63] | MIT + NVIDIA-Teil ✗ (Pipeline) | nicht angegeben | Punktwolke (100k) → Teile | CUDA | **Lassen** (beobachten) |
| 31 | SAMPart3D [Q67] | MIT ✓ | ~15 min/Form | Training pro Objekt | CUDA-Ops | **Lassen** |
| 32 | SAMesh [Q68] | keine ✗ | ~7 min/Form | SAM2-Mehransicht | – | **Lassen** |
| 33 | Hunyuan3D-Part [Q69] | EU ausgeschlossen ✗ | – | – | – | **Lassen** |
| 34 | CGAL SDF-Segmentierung [Q70][Q71] | GPL v3+ ✓ (Paket nicht einzeln geprüft) | Sekunden bis ~1 min auf CPU (alte Messung) | Dicke-basierte Teile, keine Namen | CPU, C++ | **Code** (Fallback „Teile vorschlagen“) |
| 35 | Laufzeiten ONNX/DirectML, Windows ML, ROCm-Windows [Q72]–[Q75] | MIT (ORT) | – | – | DirectML im Wartungsmodus; Windows ML Nachfolger; ROCm nur für gelistete Ryzen AI 9 | **Nutzen** (Windows ML/ORT als GPU-Pfad) |

## 4. Firmware, G-Code-Konventionen, Hardware-Software
| # | Projekt | Lizenz | Aktivität | Stand für D5X | Empfehlung |
| --- | --- | --- | --- | --- | --- |
| 36 | Klipper Mainline [Q76]–[Q82] | GPL-3.0 | 2026-11-30 | Delta nur 3 Türme; `GCODE_AXIS`-Zusatzachsen nicht kinematisch gekoppelt; trapq nur xyz → Kernänderung nötig; INDX nur über Zusatzmodul | **Lassen** als Basis (Fallback) |
| 37 | Kalico [Q83]–[Q85] | GPL-3.0 | 2026-12-01 | INDX-Referenz, Plugins, MPC; Mehrachs ebenfalls Kernänderung | **Basis** für D5X-Firmware-Fork |
| 38 | kalico-5axis [Q46][Q47] | GPL-3.0 | 2026-10-25, pausiert | trapq (x,y,z,a,b), 3-Stützen-Kippbett, G43.4/G49-Aliase | **Code** (Vorlage AP9) |
| 39 | Klipper-PR #5791 / HEXA [Q86][Q87] | – | 2022 geschlossen | Erfahrungen: lineare Winkelinterpolation, Junction-Deviation mit Winkeln problematisch | **Algo** (Lehren) |
| 40 | LinuxCNC 5-Achs, Marlin-Fork PENTA_AXIS_TRT [Q88][Q89] | GPL | – | TCP/RTCP-Konventionen (`G43.4` TCP an, `G49` aus), Postprozessor-Ansatz | **Algo** (für I3) |
| 41 | Bondtech INDX [Q85][Q91]–[Q94] | GPL-3.0 (Repo) | – | Prime-Tower nicht zwingend; 60 °C Umgebung; Docking-Makros portal-orientiert | **Nutzen** (Kalico-Modul), Makros anpassen |
| 42 | Obico Server [Q95]–[Q101] | AGPL-3.0 | 2026-11-29 | Pi nicht unterstützt; x86 + Intel-iGPU (OpenVINO), Jetson, RK3588; Primärkamera | **Nutzen** auf Zusatzrechner |
| 43 | Raspberry Pi 5 [Q102] | – | – | 2× MIPI für die 2 CSI-Kameras, Klipper-Host | **Nutzen** (Klipper-Host) |

## Zusammenfassung
- **Bauen auf:** OrcaSlicer 2.5.3 (Slicer), Kalico (Firmware), Pi 5 + Obico-Zusatzrechner (Hardware).
- **Code übernehmen:** PancakeSlicer-Module, kalico-5axis, GeoSAM2, CGAL-SDF, Prusa ColorMix, Snapmaker-Orca-Match.
- **Algorithmen nachbauen:** S³/MotionPlanning, S4, Fractal Cortex, 3Z-Kinematik, LinuxCNC/Marlin-TCP-Konventionen.
- **Lassen:** konische Slicer, CurviSlicer, Slic3r NonPlanar, MAGE (Lizenz), PartField/PartSAM/SAMesh/Hunyuan (Lizenz), SAMPart3D (Laufzeit), Spycer/FASP, ORNL.
