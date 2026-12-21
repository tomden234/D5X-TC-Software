# D1 Vergleich der Stilrichtungen

Stand 2026-12-02. Grundlage: 108 Bildschirm-Entwürfe (54 hell, 54 dunkel), die Token-Dateien in `tokens/` und die automatische Kontrastprüfung `tools/contrast.py` (WCAG 2.x). Übersicht aller Bilder: `bilder/UEBERSICHT.png` und `bilder/UEBERSICHT_dunkel.png`.

## Kurzvergleich

| Kriterium | S1 Bronze & Papier | S2 Präzision – Alu & Carbon | S3 Werkstatt |
| --- | --- | --- | --- |
| Wirkung | warm, ruhig, hochwertig | technisch, nüchtern, präzise | robust, griffig, „Maschinenbau“ |
| Erfüllt Toms Vorgabe „hell, Bronze, augenschonend“ | **voll** (Bronze überall als Aktionsfarbe, warme Flächen) | weitgehend (Bronze nur als Akzent, kühle Flächen) | teilweise (hell, Bronze, aber dunkle Leisten und harte Kontraste) |
| Augenschonung (helles Thema) | sehr gut: Papierton statt Weiß, Textkontrast 13,4 : 1 | gut: Alu-Grau, Textkontrast 14,7 : 1 | mittel: Kontrast 15,0 : 1, dunkle Titelleiste neben hellem Arbeitsbereich |
| Lesbarkeit | sehr gut, Fließtext 13 px, viel Luft | gut, aber kleine Labels (10,5–11,5 px, Großbuchstaben) | sehr gut, Fließtext 14 px, große Zahlen |
| Informationsdichte | mittel (Zeile 30 px) | hoch (Zeile 26 px, Monospace-Zahlen) | niedrig (Zeile 36 px) |
| Touch / 13,3-Zoll-Display am Drucker | eingeschränkt | nein | **ja** (Knöpfe 38–48 px) |
| Wiedererkennung / Eigenständigkeit | hoch (Bronze + Papier ist bei Slicern unüblich) | mittel (ähnlich wie CAD-Programme) | hoch (Werkbank-Optik) |
| Dunkles Thema | warmes Graphit, sehr stimmig | CFK-Anthrazit, sehr stimmig | „Nachtschicht“, kontrastreich |
| Aufwand im Orca-Fork (Schätzung) | **niedrig–mittel** | mittel | **hoch** |
| Risiko | gering | gering–mittel (Schriftmetriken, Großbuchstaben) | mittel–hoch (alle Dialoge müssen größer werden) |

## Lesbarkeit: Kontraste nach WCAG 2.x

Alle 132 geprüften Farbpaare (22 Paare × 3 Stile × 2 Themen) bestehen: Text ≥ 4,5 : 1 (AA), Bedienelemente und Konturen ≥ 3 : 1 (WCAG 1.4.11). Prüfung: `python tools/contrast.py` (Rückgabewert 0) bzw. `python tools/test_tokens.py`.

| Paar | S1 hell | S1 dunkel | S2 hell | S2 dunkel | S3 hell | S3 dunkel |
| --- | --- | --- | --- | --- | --- | --- |
| Fließtext auf Panel | 13,4 | 13,0 | 14,7 | 13,8 | 15,0 | 14,5 |
| Nebentext auf Panel | 6,1 | 6,5 | 6,4 | 6,9 | 7,1 | 7,7 |
| Text auf Primärknopf („Drucken“) | 5,8 | 6,7 | 5,5 | 6,9 | 6,0 | 6,5 |
| Bronze als Text/Link | 6,0 | 7,3 | 5,7 | 7,2 | 5,8 | 7,5 |
| Bronze als Bedienelement (Regler) | 5,6 | 6,1 | 4,9 | 6,4 | 5,3 | 6,0 |
| Titelleiste | 10,8 | 13,6 | 11,9 | 15,6 | 12,6 | 16,7 |
| Warntext auf Warnfläche | 5,1 | 6,8 | 5,2 | 7,1 | 4,6 | 7,9 |
| Kontur Eingabefeld (UI) | 3,2 | 3,0 | 3,1 | 3,3 | 5,2 | 3,5 |

Bewusst **nicht** maximaler Kontrast: Der helle Standard nutzt Papier-/Alu-Töne und dunkles Braun/Anthrazit statt Weiß/Schwarz (Test `test_light_theme_is_eye_friendly` verlangt Fließtext ≤ 16 : 1). Die vollständige Tabelle steht am Ende dieses Dokuments.

Weitere Lesbarkeitspunkte:
- Zahlen sind tabellarisch (`tabular-nums` bzw. Monospace), damit Temperaturen und Koordinaten beim Aktualisieren nicht springen.
- Farbe ist nie die einzige Information: Machbarkeit hat Symbol und Text, Überhang hat Legende und Gradzahl, Werkzeuge haben immer die Nummer T0–T7 neben der Farbfläche.
- Schwarzes Filament (T1) bekommt im dunklen Thema einen hellen Ring, damit die Farbfläche sichtbar bleibt.

## Aufwand der Umsetzung im Orca-Fork (Paket AP3)

Grundannahmen, in AP0 am Quellcode zu prüfen: Orca hat eigene gezeichnete Widgets (`src/slic3r/GUI/Widgets/`: Button, StaticBox, SwitchButton, ComboBox, TextInput, TabCtrl, StateColor …), bereits ein Dunkel-Thema mit Farbtabelle, eine eigene Titelleiste unter Windows, eine OpenGL-3D-Ansicht (GLCanvas3D) mit ImGui-Overlays, und die Startseite sowie die Geräteseite für Klipper-Drucker laufen nach meinem Kenntnisstand als WebView (HTML).

| Arbeitsschritt | S1 | S2 | S3 |
| --- | --- | --- | --- |
| Basis für alle: Token-JSON einlesen, fest verdrahtete Orca-Farben (Teal #009688 u. a.) durch Tokens ersetzen, hell/dunkel umschalten, Logo/Name als Variable, eigene Schrift einbinden | 8–12 PT | 8–12 PT | 8–12 PT |
| Formen (Radien, Pillen-Segmentschalter, Rahmen) | +1–2 PT | +1 PT (eckig ist einfacher) | +2 PT (2-px-Rahmen, Plaketten) |
| Schrift und Labels (Großbuchstaben, Monospace-Zahlen in Feldern) | +0,5 PT | +2–3 PT | +2 PT |
| Größere Bedienelemente in allen Dialogen (Zeilen 36 px, Knöpfe 38–48 px) | – | – | +6–10 PT |
| Dunkle Titelleiste im hellen Thema, Kupfer-Reiter | – | +0,5 PT (Bronze-Linie) | +1–2 PT |
| 3D-Ansicht: Hintergrundverlauf, Bett PEI-Gold, Auswahl-/Überhangfarben, ImGui-Stil | 1–2 PT | 1–2 PT | 1–2 PT |
| **Summe Theme (Schätzung, ohne neue Funktionen)** | **≈ 11–16 PT** | **≈ 13–19 PT** | **≈ 20–30 PT** |

PT = Personentage (KI-Arbeit plus Prüfung). Die Funktionen hinter den Bildschirmen (5 Achsen, Farbe, Druckerzentrale, Anteach) gehören zu AP2, AP4, AP7, AP11, AP12 und sind hier nicht eingerechnet.

## wxWidgets-Grenzen und aufwendige Elemente

Alle Entwürfe bestehen aus Fenstern mit Titelleiste, Seitenleisten, Reitern, Listen/Tabellen, Reglern, Schaltern, Knöpfen und einer 3D-Fläche, also aus Dingen, die es in wxWidgets bzw. in Orcas Widgets schon gibt. Was mehr Aufwand macht, steht hier; in den Bildern ist es mit einem gestrichelten Schild „aufwendig“ markiert.

| Element | Wo | Warum aufwendig / Grenze | Vorschlag |
| --- | --- | --- | --- |
| Schwebende Panels über der 3D-Ansicht | Arbeitsansicht V3 | wx-Fenster können nicht halbtransparent über OpenGL liegen | als ImGui-Fenster im GLCanvas3D (Orca nutzt ImGui schon) – **aufwendig** |
| Abdunkeln des Hauptfensters hinter Dialog | Anteach V3 | keine echte Transparenz für Kind-Fenster unter Windows | weglassen oder eigenes Overlay-Fenster mit `SetTransparent` – **optional/aufwendig** |
| Beschriftungen/Callouts an 3D-Teilen | Arbeitsansicht, Farbe, 5 Achsen | müssen der Kamera folgen | ImGui-Labels (Orca hat schon „Beschriftungen anzeigen“) – mittel |
| Auswahl-Vorschläge der KI am Klickpunkt | Arbeitsansicht V2 | Popup an 3D-Position | ImGui-Popup – mittel |
| Animation Bett + Kopf mit Armen | 5 Achsen V1/V3 | Kinematik aus Digital Twin, Bett-/Kopfmodelle im GLCanvas | AP7/DT1 liefern Modelle – **aufwendig** (Funktion, nicht Theme) |
| Kamerabilder (MJPEG/WebRTC) | Start V1/V2, Druckerzentrale, Anteach | Video-Dekodierung im wx-Fenster | WebView-Panel oder MJPEG in eigenem Panel – mittel |
| Diagramme (Temperaturverlauf, Kippwinkel je Schicht, Histogramm) | Druckerzentrale, 5 Achsen | kein Diagramm-Widget in wx | einfache eigene Zeichnung mit `wxGraphicsContext` – mittel |
| Maschinen-Draufsicht mit Docks | Druckerzentrale V2, Anteach V2 | eigene Grafik | SVG aus I1-Daten erzeugen und mit `wxBitmapBundle::FromSVG` zeigen oder selbst zeichnen – mittel |
| Fortschrittsring | Druckerzentrale V3 | kein Standard-Widget | `DrawArc` in eigenem Panel – gering |
| Pillen-Segmentschalter, Schalter, Regler | alle | Orca hat eigene Widgets, Formen anpassbar | gering |
| Großbuchstaben mit Zeichenabstand | S2, S3 | wx kennt keinen Zeichenabstand | Großbuchstaben per Code, Abstand nur in eigenen Zeichenroutinen – gering |
| Verläufe | 3D-Hintergrund, Moodboard | in wx-Fenstern vermeiden | nur in OpenGL; Moodboard-Kacheln sind Inspiration, kein UI |
| Schatten, Unschärfe | – | nicht verwendet | – |

Hinweis: Startseite und Druckerzentrale könnten wie in Orca als HTML im WebView umgesetzt werden; dann wären auch Ring, Diagramme und Kamerabilder einfach. Die Entwürfe sind aber so gehalten, dass sie auch nativ in wx gehen.

## Empfehlung

1. **Stilrichtung S1 „Bronze & Papier“ als Standard (hell) und dunkles Thema.** Sie erfüllt Toms Vorgabe am direktesten, ist am augenschonendsten, eigenständig und hat das geringste Umsetzungsrisiko.
2. Aus **S3** die **Touch-Kacheln der Druckerzentrale (Variante 3)** übernehmen, im S1-Stil, für das 13,3-Zoll-Display bzw. eine „Vollbild“-Ansicht der Druckerzentrale.
3. Aus **S2** die **Monospace-Zahlen** in Tabellen und Eingabefeldern übernehmen (Koordinaten, Temperaturen).
4. Varianten je Bildschirm: Startseite V1, Arbeitsansicht V1 mit dem KI-Auswahl-Popup aus V2, 5 Achsen V1 (V2-Vergleich als Ansichtsumschalter „Vorher/Nachher“), Farbeditor V1 plus V3 als eigener Unterreiter „Teile & Düsen“ für die Mehrdüsen-Zuordnung, Druckerzentrale V1 (Desktop) plus V3 (Touch), Anteach V1.
5. Logo: **S1-B „Delta-Stern“** (zeigt die Delta-Kinematik, einfarbig druckbar, 16 px noch lesbar); Alternative S1-A als App-Kachel.

Das sind Empfehlungen; Tom entscheidet (Fragen D1-F1, D1-F2, D1-F5 in `ERGEBNIS.md`).

---

## Anhang: vollständige Kontrasttabelle (automatisch aus `tools/contrast.py`)

| Stil | Thema | Paar | Vordergrund | Hintergrund | Kontrast | Soll | OK |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S1_bronze | hell | Fliesstext auf Panel | `text` #2E2721 | `bg_panel` #F8F4ED | 13.4:1 | 4.5:1 | ja |
| S1_bronze | hell | Fliesstext auf Fensterhintergrund | `text` #2E2721 | `bg_app` #EFE9DF | 12.2:1 | 4.5:1 | ja |
| S1_bronze | hell | Nebentext auf Panel | `text_muted` #665A4E | `bg_panel` #F8F4ED | 6.1:1 | 4.5:1 | ja |
| S1_bronze | hell | Nebentext auf Abschnittskopf | `text_muted` #665A4E | `bg_panel_alt` #F1EADF | 5.6:1 | 4.5:1 | ja |
| S1_bronze | hell | Eingabefeld | `text` #2E2721 | `bg_input` #FDFBF7 | 14.2:1 | 4.5:1 | ja |
| S1_bronze | hell | Text in ausgewaehlter Zeile | `text` #2E2721 | `bg_selected` #E7D3B6 | 10.1:1 | 4.5:1 | ja |
| S1_bronze | hell | Titelleiste | `fg_titlebar` #2E2721 | `bg_titlebar` #E6DCCB | 10.8:1 | 4.5:1 | ja |
| S1_bronze | hell | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #5F5347 | `bg_titlebar` #E6DCCB | 5.5:1 | 4.5:1 | ja |
| S1_bronze | hell | Text auf Primaerknopf | `text_on_accent` #FFF9F1 | `accent` #8A5629 | 5.8:1 | 4.5:1 | ja |
| S1_bronze | hell | Text auf Primaerknopf (Hover) | `text_on_accent` #FFF9F1 | `accent_hover` #784A22 | 7.2:1 | 4.5:1 | ja |
| S1_bronze | hell | Bronze-Text/Link auf Panel | `accent_text` #84512A | `bg_panel` #F8F4ED | 6.0:1 | 4.5:1 | ja |
| S1_bronze | hell | Bronze als UI-Element (Regler, Rahmen) | `accent` #8A5629 | `bg_panel` #F8F4ED | 5.6:1 | 3.0:1 | ja |
| S1_bronze | hell | Text auf Bronze-Tönung | `text` #2E2721 | `accent_soft` #EBD8BD | 10.6:1 | 4.5:1 | ja |
| S1_bronze | hell | Status OK als Text | `success` #336B40 | `bg_panel` #F8F4ED | 5.8:1 | 4.5:1 | ja |
| S1_bronze | hell | Warnung als Text | `warning` #85560D | `bg_panel` #F8F4ED | 5.7:1 | 4.5:1 | ja |
| S1_bronze | hell | Fehler als Text | `danger` #A33B2C | `bg_panel` #F8F4ED | 5.9:1 | 4.5:1 | ja |
| S1_bronze | hell | OK-Text auf OK-Flaeche | `success` #336B40 | `success_soft` #DFEBDD | 5.1:1 | 4.5:1 | ja |
| S1_bronze | hell | Warntext auf Warnflaeche | `warning` #85560D | `warning_soft` #F6E6C6 | 5.1:1 | 4.5:1 | ja |
| S1_bronze | hell | Fehlertext auf Fehlerflaeche | `danger` #A33B2C | `danger_soft` #F4DCD5 | 5.0:1 | 4.5:1 | ja |
| S1_bronze | hell | Statusleiste | `statusbar_fg` #4F453B | `statusbar_bg` #E6DCCB | 6.9:1 | 4.5:1 | ja |
| S1_bronze | hell | Kontur Eingabefeld (UI-Komponente) | `border_strong` #968670 | `bg_panel` #F8F4ED | 3.2:1 | 3.0:1 | ja |
| S1_bronze | hell | Fokusrahmen | `focus_ring` #B9773A | `bg_panel` #F8F4ED | 3.3:1 | 3.0:1 | ja |
| S1_bronze | dunkel | Fliesstext auf Panel | `text` #ECE4D8 | `bg_panel` #221F1C | 13.0:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Fliesstext auf Fensterhintergrund | `text` #ECE4D8 | `bg_app` #171513 | 14.4:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Nebentext auf Panel | `text_muted` #ADA293 | `bg_panel` #221F1C | 6.5:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Nebentext auf Abschnittskopf | `text_muted` #ADA293 | `bg_panel_alt` #2A2622 | 6.0:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Eingabefeld | `text` #ECE4D8 | `bg_input` #1B1917 | 13.9:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Text in ausgewaehlter Zeile | `text` #ECE4D8 | `bg_selected` #46372A | 9.1:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Titelleiste | `fg_titlebar` #ECE4D8 | `bg_titlebar` #1E1B18 | 13.6:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #AEA394 | `bg_titlebar` #1E1B18 | 6.9:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Text auf Primaerknopf | `text_on_accent` #1A1512 | `accent` #C8935A | 6.7:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Text auf Primaerknopf (Hover) | `text_on_accent` #1A1512 | `accent_hover` #D6A56E | 8.2:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Bronze-Text/Link auf Panel | `accent_text` #D6A46C | `bg_panel` #221F1C | 7.3:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Bronze als UI-Element (Regler, Rahmen) | `accent` #C8935A | `bg_panel` #221F1C | 6.1:1 | 3.0:1 | ja |
| S1_bronze | dunkel | Text auf Bronze-Tönung | `text` #ECE4D8 | `accent_soft` #3E3023 | 10.1:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Status OK als Text | `success` #80C08E | `bg_panel` #221F1C | 7.7:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Warnung als Text | `warning` #E3B35E | `bg_panel` #221F1C | 8.5:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Fehler als Text | `danger` #EB8774 | `bg_panel` #221F1C | 6.4:1 | 4.5:1 | ja |
| S1_bronze | dunkel | OK-Text auf OK-Flaeche | `success` #80C08E | `success_soft` #21342A | 6.2:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Warntext auf Warnflaeche | `warning` #E3B35E | `warning_soft` #3A2F1C | 6.8:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Fehlertext auf Fehlerflaeche | `danger` #EB8774 | `danger_soft` #3E2520 | 5.5:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Statusleiste | `statusbar_fg` #B9AE9F | `statusbar_bg` #1E1B18 | 7.9:1 | 4.5:1 | ja |
| S1_bronze | dunkel | Kontur Eingabefeld (UI-Komponente) | `border_strong` #74685B | `bg_panel` #221F1C | 3.0:1 | 3.0:1 | ja |
| S1_bronze | dunkel | Fokusrahmen | `focus_ring` #E0A665 | `bg_panel` #221F1C | 7.7:1 | 3.0:1 | ja |
| S2_praezision | hell | Fliesstext auf Panel | `text` #1C2024 | `bg_panel` #F1F3F4 | 14.7:1 | 4.5:1 | ja |
| S2_praezision | hell | Fliesstext auf Fensterhintergrund | `text` #1C2024 | `bg_app` #E2E5E8 | 13.0:1 | 4.5:1 | ja |
| S2_praezision | hell | Nebentext auf Panel | `text_muted` #505963 | `bg_panel` #F1F3F4 | 6.4:1 | 4.5:1 | ja |
| S2_praezision | hell | Nebentext auf Abschnittskopf | `text_muted` #505963 | `bg_panel_alt` #E7EAEC | 5.9:1 | 4.5:1 | ja |
| S2_praezision | hell | Eingabefeld | `text` #1C2024 | `bg_input` #FAFBFB | 15.8:1 | 4.5:1 | ja |
| S2_praezision | hell | Text in ausgewaehlter Zeile | `text` #1C2024 | `bg_selected` #D3DEEA | 12.0:1 | 4.5:1 | ja |
| S2_praezision | hell | Titelleiste | `fg_titlebar` #1C2024 | `bg_titlebar` #D7DCE0 | 11.9:1 | 4.5:1 | ja |
| S2_praezision | hell | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #4D5660 | `bg_titlebar` #D7DCE0 | 5.4:1 | 4.5:1 | ja |
| S2_praezision | hell | Text auf Primaerknopf | `text_on_accent` #FFFFFF | `accent` #985A22 | 5.5:1 | 4.5:1 | ja |
| S2_praezision | hell | Text auf Primaerknopf (Hover) | `text_on_accent` #FFFFFF | `accent_hover` #844D1C | 6.9:1 | 4.5:1 | ja |
| S2_praezision | hell | Bronze-Text/Link auf Panel | `accent_text` #8C511F | `bg_panel` #F1F3F4 | 5.7:1 | 4.5:1 | ja |
| S2_praezision | hell | Bronze als UI-Element (Regler, Rahmen) | `accent` #985A22 | `bg_panel` #F1F3F4 | 4.9:1 | 3.0:1 | ja |
| S2_praezision | hell | Text auf Bronze-Tönung | `text` #1C2024 | `accent_soft` #EEDDCB | 12.4:1 | 4.5:1 | ja |
| S2_praezision | hell | Status OK als Text | `success` #2A7449 | `bg_panel` #F1F3F4 | 5.1:1 | 4.5:1 | ja |
| S2_praezision | hell | Warnung als Text | `warning` #7E5800 | `bg_panel` #F1F3F4 | 5.7:1 | 4.5:1 | ja |
| S2_praezision | hell | Fehler als Text | `danger` #AA3429 | `bg_panel` #F1F3F4 | 5.8:1 | 4.5:1 | ja |
| S2_praezision | hell | OK-Text auf OK-Flaeche | `success` #2A7449 | `success_soft` #DCEDE2 | 4.7:1 | 4.5:1 | ja |
| S2_praezision | hell | Warntext auf Warnflaeche | `warning` #7E5800 | `warning_soft` #F4E7C2 | 5.2:1 | 4.5:1 | ja |
| S2_praezision | hell | Fehlertext auf Fehlerflaeche | `danger` #AA3429 | `danger_soft` #F4DAD6 | 4.9:1 | 4.5:1 | ja |
| S2_praezision | hell | Statusleiste | `statusbar_fg` #3D454E | `statusbar_bg` #D7DCE0 | 7.0:1 | 4.5:1 | ja |
| S2_praezision | hell | Kontur Eingabefeld (UI-Komponente) | `border_strong` #818A94 | `bg_panel` #F1F3F4 | 3.1:1 | 3.0:1 | ja |
| S2_praezision | hell | Fokusrahmen | `focus_ring` #2E5C93 | `bg_panel` #F1F3F4 | 6.1:1 | 3.0:1 | ja |
| S2_praezision | dunkel | Fliesstext auf Panel | `text` #E3E7EB | `bg_panel` #191C1F | 13.8:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Fliesstext auf Fensterhintergrund | `text` #E3E7EB | `bg_app` #111315 | 15.0:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Nebentext auf Panel | `text_muted` #9CA5AE | `bg_panel` #191C1F | 6.9:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Nebentext auf Abschnittskopf | `text_muted` #9CA5AE | `bg_panel_alt` #202427 | 6.3:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Eingabefeld | `text` #E3E7EB | `bg_input` #14171A | 14.5:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Text in ausgewaehlter Zeile | `text` #E3E7EB | `bg_selected` #1F3247 | 10.5:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Titelleiste | `fg_titlebar` #E3E7EB | `bg_titlebar` #0C0E10 | 15.6:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #9AA3AC | `bg_titlebar` #0C0E10 | 7.6:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Text auf Primaerknopf | `text_on_accent` #111315 | `accent` #D58E4C | 6.9:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Text auf Primaerknopf (Hover) | `text_on_accent` #111315 | `accent_hover` #E2A063 | 8.4:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Bronze-Text/Link auf Panel | `accent_text` #DE9A5A | `bg_panel` #191C1F | 7.2:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Bronze als UI-Element (Regler, Rahmen) | `accent` #D58E4C | `bg_panel` #191C1F | 6.4:1 | 3.0:1 | ja |
| S2_praezision | dunkel | Text auf Bronze-Tönung | `text` #E3E7EB | `accent_soft` #3A2A1C | 11.1:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Status OK als Text | `success` #6CC18F | `bg_panel` #191C1F | 7.9:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Warnung als Text | `warning` #E2B44C | `bg_panel` #191C1F | 8.9:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Fehler als Text | `danger` #F0796B | `bg_panel` #191C1F | 6.2:1 | 4.5:1 | ja |
| S2_praezision | dunkel | OK-Text auf OK-Flaeche | `success` #6CC18F | `success_soft` #18302A | 6.5:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Warntext auf Warnflaeche | `warning` #E2B44C | `warning_soft` #352C17 | 7.1:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Fehlertext auf Fehlerflaeche | `danger` #F0796B | `danger_soft` #3A1F1C | 5.5:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Statusleiste | `statusbar_fg` #A7B0B9 | `statusbar_bg` #0C0E10 | 8.8:1 | 4.5:1 | ja |
| S2_praezision | dunkel | Kontur Eingabefeld (UI-Komponente) | `border_strong` #646D76 | `bg_panel` #191C1F | 3.3:1 | 3.0:1 | ja |
| S2_praezision | dunkel | Fokusrahmen | `focus_ring` #72A3DC | `bg_panel` #191C1F | 6.5:1 | 3.0:1 | ja |
| S3_werkstatt | hell | Fliesstext auf Panel | `text` #1F1C19 | `bg_panel` #F4F1EB | 15.0:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Fliesstext auf Fensterhintergrund | `text` #1F1C19 | `bg_app` #E4E0D8 | 12.9:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Nebentext auf Panel | `text_muted` #574F46 | `bg_panel` #F4F1EB | 7.1:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Nebentext auf Abschnittskopf | `text_muted` #574F46 | `bg_panel_alt` #E8E3D9 | 6.3:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Eingabefeld | `text` #1F1C19 | `bg_input` #FCFAF6 | 16.3:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Text in ausgewaehlter Zeile | `text` #1F1C19 | `bg_selected` #F0D99E | 12.2:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Titelleiste | `fg_titlebar` #F2EDE4 | `bg_titlebar` #2A2826 | 12.6:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #C2B9AC | `bg_titlebar` #2A2826 | 7.6:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Text auf Primaerknopf | `text_on_accent` #FFFFFF | `accent` #9C4D1C | 6.0:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Text auf Primaerknopf (Hover) | `text_on_accent` #FFFFFF | `accent_hover` #874118 | 7.5:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Bronze-Text/Link auf Panel | `accent_text` #94481A | `bg_panel` #F4F1EB | 5.8:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Bronze als UI-Element (Regler, Rahmen) | `accent` #9C4D1C | `bg_panel` #F4F1EB | 5.3:1 | 3.0:1 | ja |
| S3_werkstatt | hell | Text auf Bronze-Tönung | `text` #1F1C19 | `accent_soft` #F1DCC9 | 12.8:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Status OK als Text | `success` #2D6F38 | `bg_panel` #F4F1EB | 5.4:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Warnung als Text | `warning` #7E5800 | `bg_panel` #F4F1EB | 5.7:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Fehler als Text | `danger` #AA251E | `bg_panel` #F4F1EB | 6.2:1 | 4.5:1 | ja |
| S3_werkstatt | hell | OK-Text auf OK-Flaeche | `success` #2D6F38 | `success_soft` #DCEBD9 | 4.9:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Warntext auf Warnflaeche | `warning` #7E5800 | `warning_soft` #F6D879 | 4.6:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Fehlertext auf Fehlerflaeche | `danger` #AA251E | `danger_soft` #F5D6D2 | 5.2:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Statusleiste | `statusbar_fg` #D9D1C4 | `statusbar_bg` #2A2826 | 9.7:1 | 4.5:1 | ja |
| S3_werkstatt | hell | Kontur Eingabefeld (UI-Komponente) | `border_strong` #6C6358 | `bg_panel` #F4F1EB | 5.2:1 | 3.0:1 | ja |
| S3_werkstatt | hell | Fokusrahmen | `focus_ring` #A87300 | `bg_panel` #F4F1EB | 3.6:1 | 3.0:1 | ja |
| S3_werkstatt | dunkel | Fliesstext auf Panel | `text` #F0EBE3 | `bg_panel` #1D1B19 | 14.5:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Fliesstext auf Fensterhintergrund | `text` #F0EBE3 | `bg_app` #131211 | 15.8:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Nebentext auf Panel | `text_muted` #B6AC9F | `bg_panel` #1D1B19 | 7.7:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Nebentext auf Abschnittskopf | `text_muted` #B6AC9F | `bg_panel_alt` #26231F | 7.0:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Eingabefeld | `text` #F0EBE3 | `bg_input` #161412 | 15.5:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Text in ausgewaehlter Zeile | `text` #F0EBE3 | `bg_selected` #4A3B1C | 9.2:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Titelleiste | `fg_titlebar` #F0EBE3 | `bg_titlebar` #0B0A09 | 16.7:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Titelleiste, inaktiver Reiter | `fg_titlebar_muted` #B5AC9F | `bg_titlebar` #0B0A09 | 8.8:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Text auf Primaerknopf | `text_on_accent` #141210 | `accent` #E27E3E | 6.5:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Text auf Primaerknopf (Hover) | `text_on_accent` #141210 | `accent_hover` #EC9257 | 7.8:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Bronze-Text/Link auf Panel | `accent_text` #EE9659 | `bg_panel` #1D1B19 | 7.5:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Bronze als UI-Element (Regler, Rahmen) | `accent` #E27E3E | `bg_panel` #1D1B19 | 6.0:1 | 3.0:1 | ja |
| S3_werkstatt | dunkel | Text auf Bronze-Tönung | `text` #F0EBE3 | `accent_soft` #3F2818 | 11.6:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Status OK als Text | `success` #72C27F | `bg_panel` #1D1B19 | 8.0:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Warnung als Text | `warning` #F0C24E | `bg_panel` #1D1B19 | 10.2:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Fehler als Text | `danger` #F2705F | `bg_panel` #1D1B19 | 5.9:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | OK-Text auf OK-Flaeche | `success` #72C27F | `success_soft` #1B3020 | 6.5:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Warntext auf Warnflaeche | `warning` #F0C24E | `warning_soft` #3A2F12 | 7.9:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Fehlertext auf Fehlerflaeche | `danger` #F2705F | `danger_soft` #3D1D19 | 5.2:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Statusleiste | `statusbar_fg` #C6BDB0 | `statusbar_bg` #0B0A09 | 10.7:1 | 4.5:1 | ja |
| S3_werkstatt | dunkel | Kontur Eingabefeld (UI-Komponente) | `border_strong` #7A7064 | `bg_panel` #1D1B19 | 3.5:1 | 3.0:1 | ja |
| S3_werkstatt | dunkel | Fokusrahmen | `focus_ring` #F0C24E | `bg_panel` #1D1B19 | 10.2:1 | 3.0:1 | ja |
