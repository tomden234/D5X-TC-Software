# ERGEBNIS D1 – Design-Konzept mit Bildvorschlägen

Paket: D1 (Slicer), Prompt `slicer/auftraege/D1_design-konzept-bilder.md`
Bearbeiter: Claude Opus 5.5 (Laptop Hendrik), 2026-12-02
Status-Vorschlag: **zur Prüfung** (in `doku/AUFGABEN.md` nicht geändert, siehe „Nicht fertig“)

## Fertig

- **3 Stilrichtungen**, komplett verschieden, alle mit hellem Standard in Bronze-Tönen plus dunklem Thema:
  - **S1 Bronze & Papier**: warm, ruhig, augenschonend, Bronze als Aktionsfarbe, weiche Rundungen.
  - **S2 Präzision – Alu & Carbon**: technisch-nüchtern, Alu-Grau/CFK, DIN-artige Schrift, dicht, Bronze nur als Akzent.
  - **S3 Werkstatt**: robust, dunkle Werkbank-Leisten, Kupfer und PEI-Gold, große Bedienelemente (touchtauglich).
- **108 Bildschirm-PNGs** (1600 × 1000 px) in `bilder/`: je Stil die 6 geforderten Bildschirme (Startseite, 3D-Arbeitsansicht, Reiter „5 Achsen“, Farbeditor, Druckerzentrale, Anteach-Assistent) in je **3 Varianten** = 54 Entwürfe im hellen Standardthema, dazu dieselben 54 im dunklen Thema (`*_dunkel.png`).
- **Moodboards** als PNG (3), **Logoideen** als Bögen (3) mit je 3 Symbolen (9 Logos), jedes Logo zusätzlich als transparentes Symbol (512 px) und Schriftzug (1200 × 300 px) = 18 PNGs, Quellen als SVG (hell/dunkel) in `logos/` (18 SVGs).
- **Kontaktbögen** `bilder/UEBERSICHT.png` (alle 54 Entwürfe + Moodboards + Logobögen) und `bilder/UEBERSICHT_dunkel.png`.
- Insgesamt **134 PNGs** in `bilder/`.
- **Design-Tokens** je Richtung als JSON in `tokens/` (`S1_bronze.json`, `S2_praezision.json`, `S3_werkstatt.json`): Farben hell/dunkel (38 Rollen), 3D-Ansicht-Farben, Schriften (OFL-Empfehlung + Ersatzschrift), Schriftgrößen, Abstände, Größen (Zeilen, Knöpfe, Seitenleisten), Radien, Linienstärken, Icon-Stil, Hinweise zur wx-Umsetzung. Format `d5x-theme-tokens` v0.1, direkt als Theme einlesbar (die Generator-Pipeline liest genau diese Dateien).
- `MOODBOARDS.md` (Herleitung aus CAD, Stil, Schrift, Icons, Logos, Paletten), `VERGLEICH.md` (Wirkung, Lesbarkeit mit WCAG-Kontrastwerten, Aufwand im Orca-Fork, wxWidgets-Grenzen, aufwendige Elemente, Empfehlung), `BILDLISTE.md` (automatisch erzeugt, eine Zeile je Bild).
- **Generator** `tools/` (AGPL-3.0-Kopf, englisch kommentiert, reproduzierbar):
  - `d1_generate.py` – Hauptprogramm (Tokens → 3D-Bilder → HTML/CSS/SVG → Chrome-Screenshot → Bögen → Bildliste)
  - `render3d.py` – kleiner numpy-Rasterizer für realistische 3D-Bilder (Rundbett Ø 440 mit PEI-Struktur und Raster, Minifigur mit Teilen, Halter mit 65°-Überhang, Delta-Kopf an 6 Armen, Dockreihe mit 8 Werkzeugen, Kamerabilder)
  - `scenes3d.py` – alle 3D-Szenen; `screens.py` – 18 Layouts; `ui_kit.py` – Icons, Logos, Token→CSS, Bausteine; `boards.py` – Moodboards, Logos, Kontaktbögen, Bildliste
  - `contrast.py` – WCAG-Prüfung; `test_tokens.py` – automatische Tests der Tokens; `requirements.txt`
- Inhalte sind echte D5X-TC-Inhalte: Werkzeuge T0–T7 mit Düsen 0,2–1,0 mm, Bett innen/außen (2 Heizzonen laut CAD), Kammer, Filamentbox mit 4 Abteilen und Feuchte, zwei Kamerakacheln K1/K2, Kippwinkel-Vorschlag (änderbar), Überhangsgrenze 45°, Machbarkeitsurteil, Animation Bett + Kopf, Regler Qualität↔Zeit, Palette 8 Werkzeuge, Regler Farbtreue↔Wechsel, Mischfarben (CMYK-ähnlich), KI-Teileauswahl mit Vorschlägen, Mehrdüsen-Zuordnung, Anteach mit INDX-Docks (Sollwerte aus CAD v12: Teilung 50 mm, y −311,5, z 520), Abfallposition und Silikon-Wiper, Trockenlauf-Banner.

### Testergebnisse
- `python tools/test_tokens.py` → 6 Prüfungen bestanden (Vollständigkeit, gleiche Farbrollen, Hex-Format, Größenordnung, „augenschonend“, WCAG).
- `python tools/contrast.py` → 132 Farbpaare, 0 Fehler (Text ≥ 4,5 : 1, Bedienelemente ≥ 3 : 1). Fließtext 13,0–15,0 : 1.
- Volllauf `python tools/d1_generate.py` → 108 Bildschirme + 24 Bögen/Logos + 2 Kontaktbögen, etwa 1 Minute (3D-Bilder zwischengespeichert; mit `--force-3d` ca. 3 Minuten).
- Stichproben aller Bildschirme in beiden Themen visuell geprüft (keine abgeschnittenen Texte, kein Überlauf, Kamerabilder und 3D-Bilder geladen).

## Nicht fertig

- **Renderings fehlen**: `prusa-sponsoring/D5X-TC_v12_Rendering_vorne-*.png` liegen nicht auf diesem Laptop (auch nicht unter `Nextcloud/Sponsoren`). Farben und Logos sind aus CAD-Zeichnung und Materialien abgeleitet und noch nicht gegen die Renderings geprüft (D1-F3).
- **Schriften**: Die empfohlenen OFL-Schriften (Source Sans 3, Barlow, Barlow Condensed, JetBrains Mono, Source Code Pro) sind nicht installiert und wurden nicht heruntergeladen; die Bilder nutzen Ersatzschriften des Systems (Segoe UI, Bahnschrift, Franklin Gothic, Cascadia Mono). Laufweiten weichen leicht ab.
- **Weitere Bildschirme** aus der Funktionsliste sind nur als Reiter sichtbar, nicht als eigener Entwurf: „Automatisch orientieren“, „Vorschau“ (Schichtansicht), „Einstellungen“ (inkl. KI-Qualitätsstufe). Mehrdüsen-Zuordnung steckt in Farbeditor V3, KI-Teileauswahl in Arbeitsansicht V2. Folgen in einer D1-Fortsetzung, sobald Tom eine Richtung gewählt hat.
- Kein klickbarer Prototyp (nur Standbilder).
- 3D-Bilder sind vereinfachte Software-Renderings (kein Orca-Code, Kopf und Arme vereinfacht, Kipp-Drehpunkt angenommen).
- `doku/AUFGABEN.md` und `doku/gemeinsam/FRAGEN_OFFEN.md` wurden laut Auftrag **nicht** geändert; Status „zur Prüfung“ und die offenen Fragen muss der Koordinator übertragen.
- Kein Git-Branch/Commit (siehe Pull Request).

## Wie prüfen

1. `bilder/UEBERSICHT.png` öffnen (alle 54 Entwürfe, 3 Stile × 6 Bildschirme × 3 Varianten, darunter Moodboards und Logobögen); einzelne Bilder über `BILDLISTE.md` finden. Dunkles Thema: `bilder/UEBERSICHT_dunkel.png`.
2. Bilder neu erzeugen (Windows, Python ≥ 3.10, Google Chrome installiert):
   ```
   python -m pip install -r tools/requirements.txt
   python tools/d1_generate.py                 # alles
   python tools/d1_generate.py --only S1_bronze --screens startseite --themes light
   python tools/d1_generate.py --name "Neuer Name"   # Logo-Schriftzug und Titel mit anderem Namen
   ```
   Chrome-Pfad notfalls über Umgebungsvariable `D5X_CHROME`. Zwischendateien landen in `tools/build/` (per `.gitignore` ausgeschlossen).
3. Tests: `python tools/test_tokens.py` (oder `pytest tools/test_tokens.py`) und `python tools/contrast.py` – beide müssen ohne Fehler enden.
4. Theme-Idee prüfen: eine Farbe in `tokens/S1_bronze.json` ändern, Generator laufen lassen – alle Bilder übernehmen die Änderung (so soll AP3 später das Theme einlesen).

## Berührte Schnittstellen

Keine Schnittstelle geändert. Inhaltlich (nur als Beispieldaten in den Bildern) genutzt:
- **I1** Maschinenbeschreibung: Dock-Positionen, Bett Ø 440/420, Turmlage A 210° / B 330° / C 90°, Tür bei −y, Filamentbox – hier aus den CAD-Zeichnungen v12 abgelesen, nicht aus `d5x_machine.json` (existiert noch nicht).
- **I4** Projektdatei: Teilenamen aus KI, Werkzeug und Düse je Teil, Mischfarben, Kippbereiche (nur dargestellt).
- **I5** Analysebericht: Felder des Machbarkeitsurteils (nur dargestellt).

## Schnittstellenwünsche

- **Neu (keine I1–I5): Theme-Token-Format** `d5x-theme-tokens` v0.1 (`tokens/*.json`) als festes Austauschformat zwischen D1 und AP3. Wunsch: Tom/Claude bestätigen das Format, AP3 liest es direkt ein.
- **I1** sollte zusätzlich enthalten: Anfahrpunkte für den Anteach-Assistenten (8 Docks, Abfallposition, Silikon-Wiper) mit Sollwert und Toleranz, Kamerapositionen K1/K2 mit Blickrichtung, Kippachsen (Lage, Drehpunkt, Grenzen), Lage der Filamentbox-Abteile – damit Draufsicht und Anteach-Assistent aus Daten gezeichnet werden.
- **I5** sollte die im Urteil gezeigten Werte liefern: Überhangfläche vorher/nachher, kritischer Winkel, Mindestabstand Kopf–Bett und Arme/Gelenke, maximaler Kippwinkel gegen Grenze, Anzahl Kippwechsel, Zeitdifferenz, gesparte Stützen, Gesamturteil (machbar / machbar mit Einschränkung / nicht machbar) mit Begründungstexten.
- **I4** sollte Mischfarben-Rezepte (Werkzeuge, Anteile, Schichtfolge) und die Düse je Teil/Bereich speichern.

## Offene Fragen und Annahmen

| Nr | Frage | Optionen | Deine Annahme | betroffene Pakete |
| --- | --- | --- | --- | --- |
| D1-F1 | Welche Stilrichtung wird Standard? | [ ] A S1 Bronze & Papier [ ] B S2 Präzision – Alu & Carbon [ ] C S3 Werkstatt [ ] D Mischung: S1 + Touch-Kacheln aus S3 + Monospace-Zahlen aus S2 [ ] Sonstiges | D (S1 als Standard hell + dunkel, Ergänzungen aus S2/S3) | AP3, AP2, AP4, AP7 |
| D1-F2 | Welches Logo? | [ ] S1-A Kippbett-Kachel [ ] S1-B Delta-Stern [ ] S1-C Schichtringe [ ] S2-A Hex-Delta [ ] S2-B Kardanringe [ ] S2-C Bauraum-Schnitt [ ] S3-A Plakette [ ] S3-B Zahnkranz 8 [ ] S3-C Düse 30° [ ] Sonstiges | S1-B Delta-Stern (Alternative S1-A als App-Kachel) | AP3, AP0 (Installer-Symbol) |
| D1-F3 | Die Renderings `prusa-sponsoring/D5X-TC_v12_Rendering_vorne-links.png` / `-rechts.png` fehlen auf dem Laptop. Wie weiter? | [ ] A Renderings in Nextcloud ablegen, D1 prüft Farben/Logo nach [ ] B CAD-Farben reichen, keine Nachprüfung [ ] Sonstiges | Farben aus CAD-Zeichnung v12 und Materialien abgeleitet (PEI-Gold #D2B563, Bronze #BA8246, Alu #A1AAB4, CFK #181818); Nachprüfung, sobald A erfüllt | D1, AP3 |
| D1-F4 | Werkzeugnummern: Die UI nutzt T0–T7 (Klipper/Orca), die CAD-Dockzeichnung (BG2 Blatt 6) beschriftet T1–T8. Was gilt? | [ ] A T0–T7 überall, CAD-Beschriftung anpassen [ ] B T1–T8 überall [ ] C UI T0–T7, Dock-Nr. 1–8 zusätzlich anzeigen [ ] Sonstiges | A: T0–T7 | AP1, AP2, AP4, DT1 |
| D1-F5 | Welche Variante je Bildschirm? | [ ] A Empfehlung: Start V1, Arbeitsansicht V1 + KI-Popup aus V2, 5 Achsen V1 (+V2 als Vorher/Nachher), Farbe V1 + V3 als Unterreiter „Teile & Düsen“, Druckerzentrale V1 + V3 (Touch), Anteach V1 [ ] B andere Auswahl je Bildschirm (bitte nennen) [ ] Sonstiges | A | AP2, AP3, AP4, AP7, AP11 |
| D1-F6 | Endgültiger Name statt „D5XSlicer“? | [ ] A D5XSlicer bleibt [ ] B anderer Name: … [ ] Sonstiges | D5XSlicer bis zur Entscheidung; Name ist überall Text-Variable (`--name`) | AP0, AP3 |
| D1-F7 | Schrift: eigene OFL-Schrift mitliefern oder Orcas vorhandene Schrift behalten? | [ ] A OFL-Schrift je Stil (S1 Source Sans 3, S2/S3 Barlow) + JetBrains Mono/Source Code Pro [ ] B Orca-Standardschrift (HarmonyOS Sans) behalten [ ] Sonstiges | A (komplett eigenes Aussehen, Lizenz AGPL-verträglich) | AP3 |
| D1-F8 | Lage von Abfallposition (Pellets) und Silikon-Wiper: im CAD-Text nicht gefunden. | [ ] A DT1 liest sie aus dem CAD [ ] B Tom gibt Lage an [ ] C werden nur per Anteach eingelernt [ ] Sonstiges | In den Bildern angenommen: Abfall links (x −275), Wiper rechts (x +270) neben der Dockreihe, mit „*“ markiert | AP2, DT1 |
| D1-F9 | Was läuft auf dem 13,3-Zoll-Display am Drucker? | [ ] A Mainsail (laut ANTWORTEN C5) [ ] B KlipperScreen [ ] C Druckerzentrale V3 (Touch) des D5XSlicer [ ] Sonstiges | A; Druckerzentrale V3 als optionale Vollbild-/Touch-Ansicht im Slicer | AP2 |
| D1-F10 | Soll das Theme der Systemeinstellung (hell/dunkel) folgen? | [ ] A nein, Standard hell, Umschalter in der Titelleiste [ ] B ja, System folgen, Umschalter überschreibt [ ] Sonstiges | A (Toms Vorgabe „Standard hell“) | AP3 |
| D1-F11 | Kammerform für Schemata/Logos: Auftrag nennt „hexagonale Kammer“, die CAD-Draufsicht zeigt ein Trapez (vorn ca. 1014 mm, hinten ca. 520 mm). | [ ] A Schemata nach CAD (Trapez), Logo darf stilisieren [ ] B immer Sechseck [ ] Sonstiges | A | D1, AP2 |
| D1-F12 | Kamerapositionen K1/K2 (laut CAD „in Taschen hinter Glas“) und Blickwinkel sind unbekannt. | [ ] A aus CAD/I1 lesen [ ] B Tom gibt an [ ] Sonstiges | Kamerabilder simuliert (K1 vorn oben, K2 seitlich); Lage nur Platzhalter | AP2, DT1 |

Weitere Annahmen ohne Entscheidungsbedarf:
- Kipp-Drehpunkt in den 3D-Bildern 40 mm unter der Plattenoberseite, Bett kippt 25° um B (Grenze ±30° laut Annahme in ANTWORTEN). Nur Illustration, im Code als Annahme kommentiert (`scenes3d.PIVOT`).
- INDX: Nur das aktive Werkzeug wird im Kopf beheizt; die übrigen zeigen Solltemperatur und „Dock“. Kein Prime-Tower, Abfall als Pellets (Toms Vermutung B13).
- Beispieldaten (Projekte, Zeiten, Grammzahlen, IP 192.168.178.60, Klipper 0.12, Obico-Wert) sind erfunden und nur Platzhalter.
- Werkzeugfarben T0–T7 sind Beispiel-Filamente, nicht Teil des Themes.
- Moodboard-Materialkacheln nutzen SVG-Filter/Verläufe nur als Inspiration; die Bildschirme selbst verzichten auf Web-only-Effekte.

## Pull Request

nicht möglich – keine GitHub-Zugangsdaten; Ablage über Nextcloud (`Software/slicer/ergebnisse/D1/`). Vorgesehener Branch: `d1-design-konzept`.
