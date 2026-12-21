# D1 Moodboards – drei Stilrichtungen für den D5XSlicer

Stand 2026-12-02. Bilder: `bilder/S1_bronze_moodboard.png`, `bilder/S2_praezision_moodboard.png`, `bilder/S3_werkstatt_moodboard.png`, Logoideen in `bilder/*_logoideen.png`. Alle Farben stehen maschinenlesbar in `tokens/<stil>.json`.

## Herleitung: woher die Farben kommen

Die Renderings `prusa-sponsoring/D5X-TC_v12_Rendering_vorne-links.png` und `…-rechts.png` liegen nicht auf diesem Laptop (siehe `ERGEBNIS.md`, D1-F3). Ersatzweise habe ich die Farben aus den Materialien in CAD und Stückliste und aus der Gesamtzeichnung v12 (`D5X-TC_v12_Gesamtzeichnung.pdf`, Blatt 1, Schrägbild) abgeleitet:

| Bauteil im CAD | Material laut CAD / Stückliste | Farbprobe aus der Zeichnung | Verwendung im Design |
| --- | --- | --- | --- |
| Rundbett Ø 440 | Federstahlblech mit PEI, texturiert | #D2B563 | „PEI-Gold“ `brand_gold`, Bettfarbe im 3D-Bild #C9A65A |
| Eckwinkel, Schubladen der Filamentbox | Alu, in der Zeichnung bronze/kupfer dargestellt | #BA8246, #C68B4A | Bronze-Akzent `accent` (abgedunkelt für Kontrast) |
| Rahmen, Platten, Profile | Aluprofile, Alu 7075 natur | #A1AAB4 | Alu-Grau (S2 Hintergrund, Linien) |
| Gelenke, Wagen | (CAD-Darstellungsfarbe) | #5678A8 | Stahlblau `secondary` für Auswahl/Info |
| Arme, Gelenkplatte, Display | CFK, Display schwarz | #181818 | CFK-Anthrazit für Text und dunkles Thema |
| Kammerscheiben | Borosilikat / PC klar | – | helle, leicht kühle Flächen, Glas-Kachel im Moodboard |

Annahme: Die CAD-Darstellungsfarben entsprechen grob dem späteren Aussehen (Bronze-Eckwinkel, goldenes PEI). Sobald die Renderings vorliegen, werden die Akzentfarben gegen die Renderings geprüft. Das Logo leitet sich aus der Form ab: drei Türme, Delta-Arme mit Kopfplatte, rundes Bett, das kippt, acht Werkzeuge.

Für alle drei Richtungen gilt Toms Vorgabe: Standard ist hell, mit Bronze-Tönen und augenschonend (kein Reinweiß, kein Reinschwarz, Textkontrast 13–15 : 1 statt 21 : 1). Dazu kommt ein dunkles Thema, das über einen Schalter in der Titelleiste umgeschaltet wird (Sonne/Mond-Symbol).

---

## S1 · Bronze & Papier (warm, ruhig, hell)

**Idee:** Ein ruhiges, hochwertiges Werkzeug wie ein gutes Notizbuch. Die Flächen sind warme Papiertöne, Bronze erscheint nur dort, wo etwas zu tun ist: aktiver Reiter, „Drucken“, Regler, Auswahl. Das PEI-Gold des Betts ist der zweite Markenton.

**Wirkung:** freundlich, hochwertig, unaufgeregt. Am augenschonendsten der drei Richtungen.

**Schrift:** Source Sans 3 (UI, Überschriften semibold), Source Code Pro für Zahlen und Koordinaten; beide OFL-1.1 und damit mit AGPL-3.0 vereinbar. In den Bildern wird ersatzweise Segoe UI und Cascadia Mono verwendet. Größen: 11 / 12 / 13 (Fließtext) / 14 / 16 / 20 / 28 px.

**Icons:** Linien-Icons auf 24er-Raster, Strich 1,75 px, runde Enden.

**Formen:** Radien 4 / 8 / 12 px, Segmentschalter als Pille, Zeilen 30 px, Abstände 4–32 px. Ebenen nur über Flächenfarbe und 1-px-Linie, keine Schatten.

**Dunkles Thema:** warmes Graphit (#171513 / #221F1C) mit hellerem Bronze #C8935A.

**Logoideen** (`bilder/S1_bronze_logoideen.png`):
- **A · Kippbett-Kachel:** Bronze-Kachel mit gekipptem Rundbett, Bauteil darauf und Kipp-Pfeil. Funktioniert gut als App-Symbol.
- **B · Delta-Stern:** Delta-Effektor von oben mit drei Armpaaren, Wagen und PEI-goldener sechseckiger Kopfplatte. Unverwechselbar „Delta“, auch einfarbig gut lesbar.
- **C · Schichtringe:** konzentrische Schichtringe mit Naht-Lücke, Kern und Zeiger.

---

## S2 · Präzision – Alu & Carbon (technisch-nüchtern)

**Idee:** Die Oberfläche sieht aus wie die Maschine: kühles Alu-Grau, CFK-Anthrazit, DIN-artige Schrift, feine Linien. Viele Werte auf einem Bildschirm, Zahlen in Monospace, Labels in Großbuchstaben. Bronze bleibt der einzige warme Ton, für Aktion und den aktiven Reiter (2-px-Linie unter der Titelleiste); Auswahl ist Stahlblau.

**Wirkung:** professionell, präzise, ingenieurhaft. Höchste Informationsdichte, etwas kühler und weniger einladend.

**Schrift:** Barlow (OFL) als DIN-ähnliche Grotesk, JetBrains Mono (OFL) für Zahlen. In den Bildern ersatzweise Bahnschrift (DIN 1451) und Cascadia Mono. Größen: 10,5 / 11,5 / 13 / 14 / 15 / 19 / 26 px.

**Icons:** feine Linien-Icons, Strich 1,35 px, eckige Enden.

**Formen:** Radien 2 / 3 / 4 px, eckige Schalter und Regler, Zeilen 26 px, dichte Abstände 2–28 px.

**Dunkles Thema:** CFK-Anthrazit (#111315 / #191C1F), Bronze #D58E4C, Auswahl #72A3DC.

**Logoideen** (`bilder/S2_praezision_logoideen.png`):
- **A · Hex-Delta:** sechseckige Kammer (stilisiert), drei Türme als Quadrate, rundes Bett als Bronze-Punkt.
- **B · Kardanringe:** zwei Kippringe mit Hochachse, steht für „5 Achsen“.
- **C · Bauraum-Schnitt:** Bauraum-Quadrat mit geneigtem Schichtpaket.

---

## S3 · Werkstatt (robust, griffig)

**Idee:** Werkbank: Die Titel- und Statusleiste ist auch im hellen Thema dunkel (Anthrazit), die Arbeitsfläche hell. Kräftiges Kupfer-Bronze, PEI-Gold als Signal- und Auswahlfarbe, Großbuchstaben in schmaler, kräftiger Schrift, 2-px-Rahmen, große Knöpfe und Zeilen (36–48 px). Diese Richtung ist auch auf dem 13,3-Zoll-Display am Drucker per Finger bedienbar.

**Wirkung:** robust, praktisch, kontrastreich, „Maschinenbau“. Wegen der dunklen Leisten im hellen Thema etwas weniger augenschonend als S1.

**Schrift:** Barlow Condensed (Überschriften, Labels, Knöpfe) und Barlow (Text), JetBrains Mono; alle OFL. In den Bildern ersatzweise Franklin Gothic Demi Cond / Franklin Gothic Book und Cascadia Mono. Größen: 12 / 13 / 14 / 15 / 18 / 22 / 32 px.

**Icons:** kräftige Linien-Icons, Strich 2,3 px, runde Enden.

**Formen:** Radien 3 / 5 / 6 px, 2-px-Rahmen, Abschnittsköpfe mit 5-px-Kupferkante links, Werkzeugnummern als dunkle Plaketten, Zeilen 36 px.

**Dunkles Thema:** „Nachtschicht“ (#131211 / #1D1B19), Kupfer #E27E3E, Signal-Gold #F0C24E.

**Logoideen** (`bilder/S3_werkstatt_logoideen.png`):
- **A · Plakette:** genietete Sechseck-Plakette mit drei Türmen und Delta-Armen.
- **B · Zahnkranz 8:** Ring mit 8 Zähnen (8 Werkzeuge) und gekipptem Bett.
- **C · Düse 30°:** Düse über 30-Grad-Kipplinie auf PEI-Gold.

---

## Paletten (Auszug, vollständig in `tokens/`)

### S1_bronze
| Rolle | Token | hell | dunkel |
| --- | --- | --- | --- |
| Fensterhintergrund | `bg_app` | #EFE9DF | #171513 |
| Panel | `bg_panel` | #F8F4ED | #221F1C |
| Abschnittskopf | `bg_panel_alt` | #F1EADF | #2A2622 |
| Titelleiste | `bg_titlebar` | #E6DCCB | #1E1B18 |
| Linie | `border` | #DCD0BE | #3A342E |
| Text | `text` | #2E2721 | #ECE4D8 |
| Nebentext | `text_muted` | #665A4E | #ADA293 |
| Akzent (Aktion) | `accent` | #8A5629 | #C8935A |
| Akzent hell | `accent_soft` | #EBD8BD | #3E3023 |
| PEI-Gold | `brand_gold` | #C9A24D | #D4B163 |
| Sekundär/Auswahl | `secondary` | #4E6A89 | #86A3C3 |
| OK | `success` | #336B40 | #80C08E |
| Warnung | `warning` | #85560D | #E3B35E |
| Fehler | `danger` | #A33B2C | #EB8774 |

### S2_praezision
| Rolle | Token | hell | dunkel |
| --- | --- | --- | --- |
| Fensterhintergrund | `bg_app` | #E2E5E8 | #111315 |
| Panel | `bg_panel` | #F1F3F4 | #191C1F |
| Abschnittskopf | `bg_panel_alt` | #E7EAEC | #202427 |
| Titelleiste | `bg_titlebar` | #D7DCE0 | #0C0E10 |
| Linie | `border` | #C7CDD3 | #2C3237 |
| Text | `text` | #1C2024 | #E3E7EB |
| Nebentext | `text_muted` | #505963 | #9CA5AE |
| Akzent (Aktion) | `accent` | #985A22 | #D58E4C |
| Akzent hell | `accent_soft` | #EEDDCB | #3A2A1C |
| PEI-Gold | `brand_gold` | #C29A45 | #D2AE5C |
| Sekundär/Auswahl | `secondary` | #2E5C93 | #72A3DC |
| OK | `success` | #2A7449 | #6CC18F |
| Warnung | `warning` | #7E5800 | #E2B44C |
| Fehler | `danger` | #AA3429 | #F0796B |

### S3_werkstatt
| Rolle | Token | hell | dunkel |
| --- | --- | --- | --- |
| Fensterhintergrund | `bg_app` | #E4E0D8 | #131211 |
| Panel | `bg_panel` | #F4F1EB | #1D1B19 |
| Abschnittskopf | `bg_panel_alt` | #E8E3D9 | #26231F |
| Titelleiste | `bg_titlebar` | #2A2826 | #0B0A09 |
| Linie | `border` | #B8AE9F | #3D3832 |
| Text | `text` | #1F1C19 | #F0EBE3 |
| Nebentext | `text_muted` | #574F46 | #B6AC9F |
| Akzent (Aktion) | `accent` | #9C4D1C | #E27E3E |
| Akzent hell | `accent_soft` | #F1DCC9 | #3F2818 |
| PEI-Gold | `brand_gold` | #E0B13A | #F0C24E |
| Sekundär/Auswahl | `secondary` | #33597F | #7FA6CF |
| OK | `success` | #2D6F38 | #72C27F |
| Warnung | `warning` | #7E5800 | #F0C24E |
| Fehler | `danger` | #AA251E | #F2705F |

## Gemeinsame Regeln für alle Richtungen
- **Name als Variable:** Das Logo-Symbol enthält nie Schrift. Der Schriftzug ist `brand.wordmark_template = "{product_name}"` in der Überschriftenschrift. Ein neuer Name ändert nur Text (Beispiele „D5X Studio“ und „Beispielname“ auf den Logobögen); mit `tools/d1_generate.py --name "<Name>"` lassen sich alle Bilder mit einem anderen Namen neu erzeugen.
- **Werkzeugfarben** T0–T7 sind Filamentfarben aus Toms Liste, nicht Teil des Themes. In den Entwürfen stehen Beispielwerte (`tool_demo_colors`).
- **3D-Ansicht:** Das Bett ist in allen Stilen PEI-Gold. Überhang 45–60° ist orange, über 60° rot, „gekippt druckbar“ grün, Kollision rot. Auswahlfarbe je Stil: S1 Bronze, S2 Stahlblau, S3 Gold.
- **Keine Web-only-Effekte** in den Bildschirmen: keine Transparenz in wx-Fenstern, keine Schatten, keine Unschärfe. Ausnahme ist das Moodboard selbst, dessen Material-Kacheln nur zur Inspiration dienen.
