# R1 – Quellen (nur wirklich geöffnete Seiten)

Alle Seiten wurden am **2026-12-02** geöffnet und gelesen (WebFetch bzw. HTTP-Abruf von Rohtext/JSON). Quelltexte wurden nur gelesen, nichts wurde installiert oder ausgeführt. Die Kennungen `[Qn]` werden in `BEWERTUNG.md`, `EMPFEHLUNG.md` und den Steckbriefen verwendet.

Nicht aufgeführt sind Seiten, die beim Öffnen scheiterten (gnu.org: Verbindungsabbruch; all3dp.com Snapmaker-Artikel: HTTP 403; Inria-PDF Cocco 2025: zu groß; orcaslicer.com `color_mixing`: HTTP 404; obico.io `platform-specific`: HTTP 404). Reine Suchtreffer-Listen (Websuche) sind ebenfalls nicht als Quelle aufgeführt.

## A. OrcaSlicer (Basis)
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q1 | https://api.github.com/repos/OrcaSlicer/OrcaSlicer/releases?per_page=30 | Release-Liste und Release-Notes (v2.4.0-alpha, v2.4.0, v2.5.0-alpha, -beta, -rc, v2.5.0, v2.5.3 vom 2026-11-28): Plugins, Belt, Farbmischung, Mixed Nozzles, Kollisionsvolumen, ZAA, Prime-Tower-Änderungen |
| Q2 | https://www.orcaslicer.com/wiki/guides/mixed_nozzle_sizes.html | Gemischte Düsengrößen (seit v2.2.0-beta), Linienbreite in % der Düse |
| Q3 | https://www.orcaslicer.com/wiki/plugins/plugins_types.html | Plugin-Typen Script, Slicing Pipeline, Pages, Resource Texture |
| Q4 | https://www.orcaslicer.com/wiki/guides/belt_printing.html | Belt-Druck: Modell vor dem Slicen drehen, normal slicen, beim Schreiben zurücktransformieren, Maschinenrahmen-Transformation |
| Q5 | https://www.orcaslicer.com/wiki/print_prepare/prepare_color_painting.html | Farb-Bemalwerkzeuge (Kreis, Kugel, Dreieck, Höhenbereich, Füllen, Lücken füllen) |
| Q6 | https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer_WIKI/main/developer_reference/plugin_development/api_reference/slicing.md | Slicing-Pipeline-API (Schritte posSlice … psGCodePostProcess, Zugriff auf Slicing-Graph) |
| Q7 | https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer_WIKI/main/developer_reference/plugin_development/api_reference/printer_agent.md | Printer-Agent-Plugins (Device-Seite, Moonraker eingebaut, experimenteller Schalter) |
| Q8 | https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer_WIKI/main/developer_reference/plugin_development/plugin_system.md | Plugin-Architektur: eingebettetes CPython, pybind11, Abhängigkeiten über mitgeliefertes `uv` |
| Q9 | https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer_WIKI/main/developer_reference/plugin_development/plugin_development.md | Plugin-Entwicklung: PEP-723-Abhängigkeiten, Wheels, Mesh-Zugriff als numpy-Array |
| Q10 | https://raw.githubusercontent.com/OrcaSlicer/OrcaSlicer_WIKI/main/developer_reference/plugin_development/api_reference/host.md | Host-API ist **nur lesend** („nothing here mutates the model“) |
| Q11 | https://api.github.com/repos/OrcaSlicer/OrcaSlicer_WIKI/git/trees/main?recursive=1 | Seitenliste des Orca-Wikis (zum Auffinden der Rohseiten) |

## B. Nicht-planar / Mehrachs
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q12 | https://github.com/ZimengXiong/PancakeSlicer | README: Web-UI, Orca-Engine, Nicht-planar-Modi, Kopf-Kollisionsmodell, AGPL-3.0, WIP-5-Achs-Zweig `dev` |
| Q13 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/main/README.md und …/dev/README.md | README-Rohtext (Hinweis auf 5-Achs-Zweig, Architektur) |
| Q14 | https://api.github.com/repos/ZimengXiong/PancakeSlicer (+ `/branches`, `/contents/`, `/contents/engine`, `/git/trees/dev?recursive=1`, `/commits?sha=dev`) | Metadaten, Zweige, Dateibaum (Nonplanar-Module, ToolKinematics), letzte Commits 2026-11-19 |
| Q15 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/src/libslic3r/GCode/MachineKinematics.hpp | Schnittstelle `MachineKinematics` |
| Q16 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/src/libslic3r/GCode/ToolKinematics.hpp | `ToolPose`, `JointPose`, `RotaryTableBC/AC`, `RotaryHeadAB/BC`, `firmware_rtcp`, `linearize` |
| Q17 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/src/libslic3r/Nonplanar/Multiplanar.hpp | Mehrrichtungs-Zerlegung (Chunks mit Baurichtung, Halbräume) |
| Q18 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/src/libslic3r/Nonplanar/HeadEnvelope.hpp | Kopf-Hüllkörper aus Boxen, Steigungsgrenzen |
| Q19 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/version.inc | Engine-Basis `2.5.0-dev` |
| Q20 | https://raw.githubusercontent.com/ZimengXiong/PancakeSlicer/dev/engine/src/libslic3r/Nonplanar/Atom/LICENSE.txt und …/Nonplanar/LICENSE-Atomizer.txt | Eingebettete Fremdcodes: MIT (Cocco/Inria 2026), BSD (Chermain/Inria 2025) |
| Q21 | https://api.github.com/search/repositories?q=pancakeslicer | Auffinden des PancakeSlicer-Repositories |
| Q22 | https://tomshardware.com/3d-printing/3d-printing-developer-creates-self-hostable-non-planar-printing-slicer-pancakeslicer-makes-non-planar-3d-printing-accessible-potentially-leading-to-rapid-community-development | Nur Überschrift lesbar (Artikeltext nicht geliefert) |
| Q23 | https://github.com/FreddieHong19/Open5x | README: 5-Achs-Umbau, MIT, Duet2, Grasshopper-Ordner |
| Q24 | https://raw.githubusercontent.com/FreddieHong19/Open5x/main/README.md | README-Rohtext |
| Q25 | https://raw.githubusercontent.com/FreddieHong19/Open5x/main/Duet2_Configuration/sys/config.g, https://raw.githubusercontent.com/FreddieHong19/Open5x/main/3D_Model/Voron_0/DuetConfig/sys/config.g, https://api.github.com/repos/FreddieHong19/Open5x/git/trees/main?recursive=1 | RRF-Konfiguration: Drehachsen als einfache Zusatzachsen (U/V bzw. B/C), kein Firmware-TCP |
| Q26 | https://www.microsoft.com/en-us/research/?p=833749 | Open5x-Paper (CHI 2022), Abstract |
| Q27 | https://github.com/jyjblrd/S4_Slicer | S4 Slicer, GPL-3.0, Jupyter, 4-Achs Core R-Theta |
| Q28 | https://hackaday.com/2025/04/20/non-planar-slicing-is-for-the-birds | S4-Verfahren: Tetraedernetz, Deformation, Cura, Rücktransformation |
| Q29 | https://github.com/zhangty019/S3_DeformFDM | S³-Slicer, BSD-3-Clause, Qt/VS, Quaternionenfelder |
| Q30 | https://github.com/zhangty019/MultiAxis_3DP_MotionPlanning | Singularitäts- und kollisionsfreie Bewegungsplanung, BSD-3-Clause |
| Q31 | https://github.com/RotBotSlicer/Transform | RotBot: konische Transformation + G-Code-Rücktransformation, GPL-3.0 |
| Q32 | https://github.com/Spiritdude/Slicer4RTN | Slicer4RTN: konisches Slicen mit planaren Slicern, LGPL-3.0 |
| Q33 | https://github.com/mfx-inria/curvislicer | CurviSlicer: leicht gekrümmte Schichten, AGPL-3.0, IceSL, OSQP/Gurobi |
| Q34 | https://github.com/epit3d/spycer | Spycer: G-Code-Viewer (MIT), Slicer FASP nicht offen |
| Q35 | https://github.com/gear2nd-droid/MageSlicer | MAGE Slicer: Verfahren, CSV-Zwischenformat, Windows/.NET |
| Q36 | https://raw.githubusercontent.com/gear2nd-droid/MageSlicer/main/LICENSE.txt | PolyForm Shield License 1.0.0 (Wettbewerbsverbot) |
| Q37 | https://api.github.com/repos/gear2nd-droid/MageSlicer | Metadaten (C#, letzter Push 2025-09-17) |
| Q38 | https://github.com/ORNLSlicer/Slicer-2 (leitet auf ORNLSlicer um) | ORNLSlicer: GPL-3.0, FDM/DED, Baseline 2.0.0 |
| Q39 | https://api.github.com/repos/ORNLSlicer/ORNLSlicer/git/trees/develop?recursive=1 | Dateibaum: viele Industrie-G-Code-Writer |
| Q40 | https://github.com/Zip-o-mat/Slic3r/tree/nonplanar | Slic3r-Nonplanar-Zweig: „EXPERIMENTAL“, AGPL-3.0 laut GitHub |
| Q41 | https://tams-www.informatik.uni-hamburg.de/research/3d-printing/nonplanar_printing/ | Ahlers' nicht-planare Oberflächen, Slic3r, GPLv3 |
| Q42 | https://github.com/fractalrobotics/Fractal-Cortex | Fractal Cortex: multidirektionales 5-Achs-Slicen, GPL-3.0, Python |
| Q43 | https://xavierchermain.github.io/publications/threez | 3Z-Kinematik (Cocco et al., SCF 2025): Bettkippen mit 3 Z-Achsen bis 30° |
| Q44 | https://xavierchermain.github.io/data/code/Cocco2025Towards.py | Referenz-Implementierung 3Z-Kinematik (MIT), inverse/forward |
| Q45 | https://xavierchermain.github.io/publications/atom-slicer | AtomSlicer (SIGGRAPH 2026), Repository-Link |
| Q46 | https://github.com/HjortCreations/kalico-5axis | Kalico-Fork XYZAB mit 3 Z-Stützen, GPL-3.0, experimentell/pausiert |
| Q47 | https://raw.githubusercontent.com/HjortCreations/kalico-5axis/main/docs/5axis.md, …/klippy/chelper/trapq.h, https://api.github.com/repos/HjortCreations/kalico-5axis/git/trees/HEAD?recursive=1 | trapq auf x,y,z,a,b erweitert; G43.4/G49-Aliase; Grenzen |
| Q48 | https://github.com/RyanTaoLiu/Vector3DP | Vector3DP (Manchester), GPL-3.0, Mehrachs-Planung, Kurs 2026-12-02 |
| Q49 | https://github.com/panditsaurabh4044-svg/5-Axis-Hybrid-Printer-Klipper | Eigenes Klipper-Kinematikmodul `xby.py`, keine Lizenzangabe |
| Q50 | GitHub-REST-API-Metadaten `https://api.github.com/repos/<owner>/<repo>` für: FreddieHong19/Open5x, jyjblrd/S4_Slicer, RotBotSlicer/Transform, Spiritdude/Slicer4RTN, mfx-inria/curvislicer, epit3d/spycer, epit3d/goosli, ORNLSlicer/ORNLSlicer, Zip-o-mat/Slic3r, DrEricEbert/Slic3r_NonPlanar_Slicing, fractalrobotics/Fractal-Cortex, OrcaSlicer/OrcaSlicer, ratdoux/OrcaSlicer-FullSpectrum, Snapmaker/OrcaSlicer, prusa3d/PrusaSlicer, prusa3d/prusa-fdm-mixer, rvanwijnen/spectral.js, justinh-rahb/filament-mixer, nv-tlabs/PartField, czvvd/PartSAM, VAST-AI-Research/GeoSAM2, Pointcept/SAMPart3D, gtangg12/samesh, Tencent-Hunyuan/Hunyuan3D-Part, Klipper3d/klipper (+`/tags`), KalicoCrew/kalico (+`/releases`), TheSpaghettiDetective/obico-server, zhangty019/S3_DeformFDM, zhangty019/MultiAxis_3DP_MotionPlanning, Liech/Farfalle, FullControlXYZ/fullcontrol, iota97/AtomSlicer, xavierchermain/atomizer, VincentBELLEI/3Zkinematic-Ratcurve, HjortCreations/kalico-5axis; dazu GitHub-Suche (`/search/repositories`) nach „NeuralSlicer“, „multi-axis 3D printing slicer“, „5-axis slicer fdm“, „klipper 5 axis“ | Lizenz-SPDX, Sprache, Erstellungs- und letztes Push-Datum, Sterne |

## C. Farbe / Mischen / Bemalung
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q51 | https://github.com/ratdoux/OrcaSlicer-FullSpectrum | FullSpectrum: virtuelle Mischfilamente, AGPL-3.0, Basis Snapmaker Orca |
| Q52 | https://hackaday.com/2026/03/17/fullspectrum-is-like-hueforge-for-3d-models-but-bring-your-toolchanger | Schichthöhen 0,08–0,12 mm, Toolchanger besser als MMU |
| Q53 | https://blog.prusa3d.com/our-new-open | Prusa ColorMix (MIT), PrusaSlicer 2.9.6, Dank an FullSpectrum |
| Q54 | https://github.com/prusa3d/prusa-fdm-mixer | ColorMix: TypeScript + C++17 ohne Abhängigkeiten, Yule-Nielsen + Korrekturen |
| Q55 | https://api.github.com/repos/Snapmaker/OrcaSlicer/releases?per_page=15 | Snapmaker Orca: Full Spectrum ab v2.3.3 (2026-06-01), Match-Modus (v2.3.6), v2.4.2 (2026-11-27) |
| Q56 | https://help.prusa3d.com/article/multi-material-painting_262620 | PrusaSlicer-Bemalung: Ausdehnung nach innen, max. 16 Extruder |
| Q57 | https://www.tomshardware.com/3d-printing/bambu-updates-its-3d-printers-to-print-unique-hues-or-gradients-using-two-or-three-filaments-company-acknowledges-orcaslicer-fullspectrum-fork-as-the-basis-for-the-color-prediction-part-of-the-new-feature | Nur Überschrift lesbar: Bambu nennt FullSpectrum als Basis der Farbvorhersage |

## D. KI-Teileerkennung und Laufzeit
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q58 | https://github.com/nv-tlabs/PartField | PartField README: Feature-Feld, Clustering, PyTorch 2.4/CUDA 12.4 |
| Q59 | https://raw.githubusercontent.com/nv-tlabs/PartField/main/LICENSE | NVIDIA License: nur nicht-kommerzielle Forschung/Lehre |
| Q60 | https://arxiv.org/abs/2504.11451 | PartField-Paper (Abstract, „orders of magnitude faster“) |
| Q61 | https://github.com/czvvd/PartSAM | PartSAM README |
| Q62 | https://raw.githubusercontent.com/czvvd/PartSAM/main/LICENSE.md | Mehrfachlizenz: MIT + NVIDIA-Lizenz für `partfield/` |
| Q63 | https://arxiv.org/html/2509.21965v3 | PartSAM-Paper (Eingabe 100.000 Punkte, Labels auf Flächen) |
| Q64 | https://github.com/VAST-AI-Research/GeoSAM2 | GeoSAM2 README: Apache-2.0, Klick/Maske, Per-Face-Labels, Linux, CPU langsam |
| Q65 | https://huggingface.co/VAST-AI/GeoSAM2 | Gewichte Apache-2.0, 588 MB (fp32) / 294 MB (bf16), ca. 154 M Parameter |
| Q66 | https://arxiv.org/html/2508.14036v2 | GeoSAM2-Paper: Laufzeit-Tabelle (GeoSAM2 ~30 s, PartField ~10 s, SAMPart3D ~15 min, SAMesh ~7 min) |
| Q67 | https://github.com/Pointcept/SAMPart3D | SAMPart3D: MIT, Training pro Objekt, Blender |
| Q68 | https://github.com/gtangg12/samesh | SAMesh: keine Lizenz |
| Q69 | https://raw.githubusercontent.com/Tencent-Hunyuan/Hunyuan3D-Part/main/LICENSE | Tencent-Community-Lizenz: EU, UK, Südkorea ausgeschlossen |
| Q70 | https://doc.cgal.org/latest/Surface_mesh_segmentation/index.html | CGAL-Segmentierung (Shape Diameter Function), Laufzeitbeispiele |
| Q71 | https://www.cgal.org/license.html | CGAL-Lizenzen: Algorithmenpakete überwiegend GPL v3+ |
| Q72 | https://onnxruntime.ai/docs/execution-providers/DirectML-ExecutionProvider.html | DirectML-EP: „sustained engineering“, Nachfolger Windows ML, AMD GCN+ |
| Q73 | https://learn.microsoft.com/en-us/windows/ai/new-windows-ml/overview | Windows ML: ONNX-Runtime-basiert, GPU über DirectML auf allen unterstützten Windows-Versionen |
| Q74 | https://rocm.docs.amd.com/projects/radeon-ryzen/en/latest/docs/compatibility/compatibilityryz/windows/windows_compatibility.html | ROCm 7.2.1 / PyTorch 2.9.1 Windows: Ryzen AI 9 HX 375/370/365 (gfx1150/1151) |
| Q75 | https://pypi.org/project/onnxruntime-directml/ | onnxruntime-directml 1.24.4 (2026-03-17), Windows x64, Python ≥3.11, MIT |

## E. Klipper, Kalico, G-Code-Konventionen
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q76 | https://www.klipper3d.org/Config_Reference.html | Kinematik-Liste, Delta nur `stepper_a/b/c`, generic_cartesian mit `extra_carriage` |
| Q77 | https://www.klipper3d.org/G-Codes.html | `MANUAL_STEPPER … GCODE_AXIS=` – Zusatzachse in G1, synchron zur Toolhead-Bewegung |
| Q78 | https://www.klipper3d.org/Code_Overview.html | Kinematik in C (chelper) + Python, Host-Module, neue Kinematik hinzufügen |
| Q79 | https://www.klipper3d.org/FAQ.html | Empfohlene Hosts (Pi 3/4/5), schwere Last auf dem Host kann Druckfehler verursachen |
| Q80 | https://www.klipper3d.org/Multi_MCU_Homing.html | Homing über mehrere MCUs, Achse mit mehreren Steppern auf einer MCU |
| Q81 | https://www.klipper3d.org/Features.html | Mehrere MCUs mit Uhrensynchronisation, generic cartesian |
| Q82 | https://raw.githubusercontent.com/Klipper3d/klipper/master/klippy/toolhead.py, …/klippy/extras/manual_stepper.py, …/klippy/chelper/trapq.h | Quelltext: trapq-Koordinate nur x,y,z; Zusatzachsen mit eigenem trapq |
| Q83 | https://github.com/KalicoCrew/kalico | Kalico README: Fork, Plugins, danger_options, INDX, Zweige |
| Q84 | https://docs.kalico.gg/Kalico_Additions.html | Kalico-Ergänzungen (Plugins, MPC, INDX) |
| Q85 | https://docs.kalico.gg/INDX.html | INDX in Kalico; Kalico ist Referenzimplementierung |
| Q86 | https://github.com/Klipper3d/klipper/pull/5791 | PR „6 axes support“ (2022, geschlossen), Review-Hinweise |
| Q87 | https://klipper.discourse.group/t/6-axis-compatible/4099/4 | HEXA-Drucker (6 Achsen) mit Klipper, Code privat |
| Q88 | https://linuxcnc.org/docs/html/motion/5-axis-kinematics.html | 5-Achs-Kinematik (TRT), CAM-Postprozessor-Ansatz |
| Q89 | https://derandere.gitlab.io/Marlin2ForPipetBot-5-axis-CNC | Marlin-Fork mit PENTA_AXIS_TRT und G43.4 (TCPC) |
| Q90 | https://docs.duet3d.com/User_manual/Machine_configuration/robot_5_axis_CNC | Geöffnet, aber ohne Textinhalt geliefert – nicht verwendet |

## F. Bondtech INDX
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q91 | https://bondtech.se/indx-by-bondtech | INDX-Spezifikation: Prime-Tower „priming, not purging“, 60 °C Umgebung, ~14 s Wechsel, Düsen 0,25–1,0 |
| Q92 | https://github.com/BondtechAB/INDX (zwei Abschnitte gelesen) | Komponenten, Firmware (Kalico empfohlen), „wipe tower recommended … but not strictly required“, Dock-Makros, 24 V |
| Q93 | https://blog.prusa3d.com/indx_july_2026_update_137377/ | Prusa: kein Wischturm (instabil bei kleinen Mengen), Abfallbehälter + Silikon-Düsenreiniger, Pellets ~0,013–0,015 g |
| Q94 | https://www.prusa3d.com/en/product/indx-conversion-kit-8-toolhead/ | ~13 mg pro Wechsel, ~12 s Wechselzeit (PLA), Materialien |

## G. Obico und Rechner
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q95 | https://www.obico.io/docs/server-guides/ | Self-hosted-Server, ML-Modell braucht passendes Gerät |
| Q96 | https://www.obico.io/docs/server-guides/hardware-requirements/ | Raspberry Pi nicht unterstützt; PC ≥4 GB RAM; GPU nur Linux (NVIDIA, Intel OpenVINO); AMD nicht in Images |
| Q97 | https://obico.io/obico-cloud-vs-self-hosted.html | Self-hosted ohne Softwaregebühr |
| Q98 | https://obico.io/docs/user-guides/moonraker-obico/webcam | Mehrere Kameras; Primärkamera für Fehlererkennung |
| Q99 | https://www.obico.io/docs/server-guides/advanced/intel-gpu/ | OpenVINO auf Intel-iGPU/Arc, nur Linux/amd64, CPU-Fallback |
| Q100 | https://www.obico.io/blog/how-obico-ai-failure-detection-works/ | Bilder alle 30–60 s, CNN, erkannte Fehlerarten |
| Q101 | https://github.com/TheSpaghettiDetective/obico-server | AGPL-3.0, NVIDIA/Intel/RK3588-NPU-Beschleunigung |
| Q102 | https://www.raspberrypi.com/products/raspberry-pi-5/ | Pi-5-Daten: 4× A76 2,4 GHz, bis 16 GB, 2× 4-lane MIPI |

## H. Lizenzkompatibilität
| Nr | URL | Inhalt / Verwendung |
| --- | --- | --- |
| Q103 | https://opensource.org/license/agpl-v3 | AGPL-3.0 §13: Kombination mit GPLv3-Werken erlaubt |
| Q104 | https://www.apache.org/licenses/GPL-compatibility.html | Apache-2.0 ist mit GPLv3 kompatibel (in Richtung GPLv3) |
