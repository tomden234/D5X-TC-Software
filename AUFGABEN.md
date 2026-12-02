# Software: Aufgabenübersicht (hier holen sich die KIs ihre Arbeit)

So arbeitet jede KI:
1. Lies `00_Gemeinsam/KONTEXT.md` und `00_Gemeinsam/ANTWORTEN.md`.
2. Nimm dir ein Paket mit Status **bereit**, dessen Voraussetzungen erledigt sind, und setze es in dieser Tabelle auf **in Arbeit** (dein Kürzel und Datum in "Bearbeiter").
3. Der Prompt liegt im angegebenen Ordner. Folge ihm genau; keine Rückfragen an Tom.
4. Lege Ergebnisse im `02_ergebnisse/<Paket>/` des jeweiligen Bereichs ab, mit `ERGEBNIS.md` (fertig, nicht fertig, Test, Schnittstellen, Offene Fragen mit Annahmen).
5. Setze das Paket auf **zur Prüfung**. Claude prüft und setzt auf **fertig** oder schreibt Korrekturen in `02_ergebnisse/<Paket>/PRUEFUNG.md`.

Statuswerte: bereit, wartet (Voraussetzung fehlt), in Arbeit, zur Prüfung, fertig.

## Bereich Slicer (`Slicer/`)
| Paket | Inhalt | Voraussetzung | Status | Bearbeiter | Prompt |
| --- | --- | --- | --- | --- | --- |
| R1 | Recherche Referenzslicer, Klipper, Mini-PC, Prime-Tower | keine | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02 | `Slicer/01_prompts/R1_recherche-referenzslicer.md` |
| D1 | Design-Konzept mit Bildvorschlägen | keine | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02 | `Slicer/01_prompts/D1_design-konzept-bilder.md` |
| D2 | Design-Runde 2: Bambu-Studio-Stil, hell gebrochenes Weiß, Akzente Petrol/Orange, dunkles Thema, bitte mit Bildern | keine | bereit | | `Slicer/01_prompts/D2_design-runde2-bambu-stil.md` |
| AP0 | Fork aufsetzen, Build, Struktur, CI, Orca-Analyse | keine | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02; Build ungeprüft (kein Compiler, AP0-F6) | `Slicer/01_prompts/AP0_fork-setup.md` |
| AP1 | Druckerprofil D5X-TC | AP0 | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02; in Orca noch nicht geladen (kein Build) | `Slicer/01_prompts/AP1_druckerprofil.md` |
| AP2 | Druckerzentrale: Moonraker, Kameras, "Drucken"-Knopf, Anteach-Assistent | AP0 | bereit (braucht Build-Umgebung: VS 2026 mit C++ lokal oder CI, AP0-F6 "Beides") | | `Slicer/01_prompts/AP2_druckerzentrale.md` |
| AP3 | Theme und Branding nach gewähltem Design | AP0, D2 | wartet (Auswahl von Tom und Hendrik aus D2, ab 2026-12-03) | | `Slicer/01_prompts/AP3_theme-branding.md` |
| AP4 | Farbwerkzeuge, Farbreduktion, Mischen, Regler | AP0, AP1 | bereit (braucht Build-Umgebung, AP0-F6) | | `Slicer/01_prompts/AP4_farbwerkzeuge.md` |
| AP5 | KI-Teileerkennung, im Slicer eingebaut | AP0, R1 | bereit (Modell-Download braucht Toms Freigabe, R1-F6) | | `Slicer/01_prompts/AP5_ki-teileerkennung.md` |
| AP7 | Reiter "5 Achsen": Analyse, Orientierung, Urteil | AP0, DT1 | bereit (braucht Build-Umgebung, AP0-F6) | | `Slicer/01_prompts/AP7_fuenf-achsen-reiter.md` |
| AP8 | Kipp-Slicing und G-Code | AP7 (Stub erlaubt), I3 (festgelegt, v0.1) | bereit (braucht Build-Umgebung; AP7 parallel, I5-Stub erlaubt) | | `Slicer/01_prompts/AP8_kipp-slicing-gcode.md` |
| AP10 | Dynamisches Kippen, Bahnen mit Kippen | AP8, AP9 | wartet (technisch: braucht AP8 und AP9 als Eingang) | | `Slicer/01_prompts/AP10_dynamisches-kippen.md` |
| AP11 | Mehrdüsen-Slicing (verschiedene Düsengrößen im Druck), in der Basisversion | AP0, AP1 | bereit (braucht Build-Umgebung, AP0-F6) | | `Slicer/01_prompts/AP11_mehrduesen-slicing.md` |
| AP12 | CMYK-ähnlicher Farbdruck (Wechselschichten), in der Basisversion | AP4 (parallel), R1 | bereit (braucht Build-Umgebung; parallel zu AP4) | | `Slicer/01_prompts/AP12_cmyk-farbdruck.md` |

## Bereich Digital Twin (`Digital Twin/`)
| Paket | Inhalt | Voraussetzung | Status | Bearbeiter | Prompt |
| --- | --- | --- | --- | --- | --- |
| DT1 | Twin-Kern: Kinematik, Erreichbarkeit, Kollision, Stückliste, Dienst | keine | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02 | `Digital Twin/01_prompts/DT1_digital-twin-kern.md` |
| DT2 | Dynamik und Druckvorschau, Live-Anbindung an Drucker | DT1 | zur Prüfung | Claude Opus 5.5 (Laptop Hendrik), 2026-12-02; Live nur gegen Moonraker-Mock getestet | `Digital Twin/01_prompts/DT2_dynamik-vorschau-live.md` |

## Bereich Klipper/Firmware (`Slicer/`, bis ein eigener Ordner nötig wird)
| Paket | Inhalt | Voraussetzung | Status | Bearbeiter | Prompt |
| --- | --- | --- | --- | --- | --- |
| AP9 | Klipper-Modul: Kinematik 6 Wagen + 3-PRS-Bett (Kalico-Fork, C-Modul, R1-F1/F13) | DT1, R1, I3 | bereit (I3 festgelegt, `00_Gemeinsam/SCHNITTSTELLE_I3.md`) | | `Slicer/01_prompts/AP9_klipper-kinematik.md` |

## Eingangsdaten und betroffene Pakete
| Datum | Eingang | Stand | betroffene Pakete |
| --- | --- | --- | --- |
| 2026-12-02 | CAD `D5X-TC_v12_Detail-CAD_komplett_Stand_0112` (STEP 01.12. 16:56), `D5X-TC_v12_Bauteilliste.xlsx` (01.12. 16:56), CAD-Code `D5X-TC_v12_Code_Stand_0112.zip` (nur Downloads Hendrik) | erste Verwendung in DT1; noch keine Änderung seit Paketbeginn | DT1, künftig DT2, AP7, AP9 |

## Schnittstellen (gelten für alle)
I1 Maschinenbeschreibung (DT1 liefert), I2 Segmentierungsdienst (AP5), I3 G-Code-Dialekt fürs Kippen (festgelegt als Version 0.1 in `00_Gemeinsam/SCHNITTSTELLE_I3.md`), I4 3MF-Erweiterung, I5 Analysebericht. Schnittstellen ändert nur Tom nach Absprache mit Claude.
