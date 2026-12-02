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
| R1 | Recherche Referenzslicer, Klipper, Mini-PC, Prime-Tower | keine | bereit | | `Slicer/01_prompts/R1_recherche-referenzslicer.md` |
| D1 | Design-Konzept mit Bildvorschlägen | keine | bereit | | `Slicer/01_prompts/D1_design-konzept-bilder.md` |
| AP0 | Fork aufsetzen, Build, Struktur, CI, Orca-Analyse | keine | bereit | | `Slicer/01_prompts/AP0_fork-setup.md` |
| AP1 | Druckerprofil D5X-TC | AP0 | wartet | | folgt |
| AP2 | Druckerzentrale: Moonraker, Kameras, "Drucken"-Knopf, Anteach-Assistent | AP0 | wartet | | folgt |
| AP3 | Theme und Branding nach gewähltem Design | AP0, D1 | wartet | | folgt |
| AP4 | Farbwerkzeuge, Farbreduktion, Mischen, Regler | AP0, AP1 | wartet | | folgt |
| AP5 | KI-Teileerkennung, im Slicer eingebaut | AP0, R1 | wartet | | folgt |
| AP7 | Reiter "5 Achsen": Analyse, Orientierung, Urteil | AP0, DT1 | wartet | | folgt |
| AP8 | Kipp-Slicing und G-Code | AP7, I3 | wartet | | folgt |
| AP10 | Dynamisches Kippen, Bahnen mit Kippen | AP8, AP9 | wartet | | folgt |
| AP11 | Mehrdüsen-Slicing (verschiedene Düsengrößen im Druck), in der Basisversion | AP0, AP1 | wartet | | folgt |
| AP12 | CMYK-ähnlicher Farbdruck (Wechselschichten), in der Basisversion | AP4, R1 | wartet | | folgt |

## Bereich Digital Twin (`Digital Twin/`)
| Paket | Inhalt | Voraussetzung | Status | Bearbeiter | Prompt |
| --- | --- | --- | --- | --- | --- |
| DT1 | Twin-Kern: Kinematik, Erreichbarkeit, Kollision, Stückliste, Dienst | keine | bereit | | `Digital Twin/01_prompts/DT1_digital-twin-kern.md` |
| DT2 | Dynamik und Druckvorschau, Live-Anbindung an Drucker | DT1 | wartet | | folgt |

## Bereich Klipper/Firmware (`Slicer/`, bis ein eigener Ordner nötig wird)
| Paket | Inhalt | Voraussetzung | Status | Bearbeiter | Prompt |
| --- | --- | --- | --- | --- | --- |
| AP9 | Klipper-Modul: zwei Zusatzachsen mit Koordinatentransformation (Python), Variante laut R1 | DT1, R1, I3 | wartet | | folgt |

## Schnittstellen (gelten für alle)
I1 Maschinenbeschreibung (DT1 liefert), I2 Segmentierungsdienst (AP5), I3 G-Code-Dialekt fürs Kippen (AP8 und AP9 gemeinsam, Claude legt fest), I4 3MF-Erweiterung, I5 Analysebericht. Schnittstellen ändert nur Tom nach Absprache mit Claude.
