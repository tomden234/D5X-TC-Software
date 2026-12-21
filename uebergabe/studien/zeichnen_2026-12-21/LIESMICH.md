# Zeichnen neu: Bild → Stiftlinien, sechs Verfahren im Vergleich (Issue 17, Punkt 15)

Gerechnet mit `verfahren.py` (Python + OpenCV) an zwei Vorlagen: Foto (`grace_hopper.jpg`, Beispielbild aus matplotlib, gemeinfrei) und Strichbild (`testbild.png` aus dem Slicer-Test). Zeichnung 180 mm breit, Stift 0,5 mm. Zeit mit Annahmen: Zeichnen 60 mm/s, Leerfahrt 150 mm/s, 0,4 s je Absetzen. „Ähnlich“ = Korrelation der Grauwerte nach 1,5 mm Unschärfe (1 = gleich hell verteilt; bei reinen Kanten-Verfahren am Foto bedeutungslos).

| Verfahren | Foto: Striche / Zeit / ähnlich | Strichbild: Striche / Zeit / ähnlich | Eignung |
|---|---|---|---|
| M1 Konturen (Canny) | 256 / 5 min / – | 14 / 0,6 min / 0,83 | Logos, Schrift; am Foto unruhig |
| M2 Kreuzschraffur | 1531 / 26 min / 0,91 | 532 / 4,3 min / 0,98 | Fotos, aber viele Absetzer |
| **M3 Wellenlinien** | **105 / 19 min / 0,95** | 67 / 4,3 min / 0,93 | **Fotos: beste Ähnlichkeit, kaum Leerwege** |
| M4 Spirale | 82 / 21 min / 0,95 | 68 / 4,4 min / 0,88 | Fotos, Effekt-Look, Mitte betont |
| M5 TSP-Linie | 1 / 5 min / 0,62 | 1 / 1,1 min / 0,96 | ein Strich ohne Absetzen, Foto zu grob |
| **M6 XDoG-Strich** | 135 / 2,4 min / – | **7 / 0,3 min / 0,93** | **Strichbilder, „gezeichnet“-Look, sehr schnell** |

Bilder: `vergleich_grace_hopper.png`, `vergleich_testbild.png`, Kennzahlen `vergleich.json`.

## Wahl und Begründung
- **Standard: automatisch.** Bild mit klar zwei Helligkeiten (Strichbild, Logo) → M6 XDoG-Strich (wenige Striche, Minuten statt Viertelstunden, sauberste Linien). Foto mit Grautönen → M3 Wellenlinien (höchste Ähnlichkeit, nur ein Strich je Zeile, fast keine Leerwege, Stift setzt selten ab → weniger Kleckse und weniger Verschleiß).
- Zur Auswahl im Reiter: Kreuzschraffur (klassischer Look), Spirale (Effekt), Konturen (Logos). TSP-Linie nur als Spielerei.
- Linien-Reihenfolge für alle: nächster Nachbar über Anfang und Ende, Züge dürfen umgedreht werden (im Skript `ordnen`).

## Noch offen
- Gestaltungsvorschläge für den Reiter „Zeichnen“ mit Bildern (Auswahl, Vorschau, Blatt ausrichten über die Kameras, siehe Twin-Knopf „DIN-A4-Blatt“).
- Übernahme in `png2plot.js` (Slicer): Wellenlinien und XDoG gibt es dort schon in einfacher Form; automatische Wahl fehlt.

## Gestaltung Zeichnen-Reiter: 3 Vorschläge × 3 Bilder (21.12.)

Skizzen, kein echter Slicer-Screenshot. Erzeuger: `gestaltung_gen.py`. Bilder unter `gestaltung/zeichnen_A|B|C/`.

- **A Assistent** (3 Schritte: Bild → Verfahren → Blatt). Für Einsteiger am klarsten, aber 2 Klicks mehr.
- **B Eine Seite** (links Bild + Verfahrensliste mit Zeit, Mitte Bett mit Blatt, rechts Werte und Regler, Vorher/Nachher-Schieber). Am schnellsten zu bedienen, passt zum Slicer-Aufbau (Seitenleiste links).
- **C Galerie** (alle 6 Verfahren gleichzeitig als Kacheln, dann groß mit Reglern, dann Kamera-Ausrichtung). Am anschaulichsten, braucht ~1,3 s Rechenzeit für alle Vorschauen.

**Empfehlung: B**, mit der Kamera-Ausrichtung aus C3 als Knopf „Blatt mit Kamera ausrichten“. Optisch wird erst nach Toms Auswahl gebaut.
