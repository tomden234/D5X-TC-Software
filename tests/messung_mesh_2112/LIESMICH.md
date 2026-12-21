Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Twin: Gedrucktes als ein festes Objekt auf der Grafikkarte, Optik A (21.12.)

**Ergebnis:** Mit Grafikkarte liegt das ganze Gedruckte als ein Objekt auf der Karte (einmal hochgeladen, 5 Mio. Linien = 184 MB); Drucken und Kamerabewegung bauen nichts mehr neu auf, und der Speicher wächst beim Drehen nicht. Ob es auf der RTX 4070 flüssig ist, kann ich in der Cloud nicht messen: dafür läuft `mesh_messung.py --gpu` auf Toms Laptop.

![Diagramm](mesh_diagramm.png)

## Was das feste Objekt ist
- Alle Linien des Auftrags liegen in **einem** Puffer auf der Karte (32 Byte je Linie: Anfang, Ende, Nummer, Werkzeug). Daraus wird **einmal** eine zweite, feste Fassung gebaut, die aneinander anschließende Linien desselben Werkzeugs und derselben Höhe zusammenfasst, solange sie höchstens 0,05 mm vom gedruckten Weg abweicht (Bahnen bleiben sichtbar, Kurven bleiben Kurven).
- Jedes Bild zeichnet diese feste Fassung bis zur Düse. Drucken heißt nur: ein paar Zeilen mehr zeichnen (0 Byte neu hochladen). Kamera drehen heißt nur: andere Ansichtsmatrix.
- **Weg ist:** das Zwischenbild der alten Linien (wurde nach jeder Kamerabewegung in Stücken neu aufgebaut) und die Grobkopie beim Drehen. Mit `?fest=0` gibt es den alten Weg zum Vergleich. Ohne Grafikkarte (Software-Rendering) bleibt der alte Weg, weil dort jede Zeile Rechenzeit kostet.
- **Optik A** ist Standard (Bahnbreite = 1,05 × Düse je Werkzeug nach Belegung, Schichthöhe aus dem Druck, beide Seiten gleich hell, flache Rille zwischen den Bahnen; Bilder in uebergabe/vorschlaege/twin_optik_druckteil_2112). `?optik=alt` zeigt die alte Optik.

## Messung (Cloud ohne Grafikkarte, SwiftShader mit `?soft=0`; nicht Toms Laptop, Laptop nur 100-W-Netzteil)
Künstlicher Druck (`synth.py`): 6 Teile je Schicht, 3 Kreiswände aus 0,8-mm-Stücken, Füllung aus 2-mm-Stücken, Werkzeuge nach Belegung.

| Linien | Zeilen im festen Objekt | Puffer | Hochladen | Zusammenfassen (einmal) | nachher: steht / dreht / längstes Bild nach Loslassen | vorher: steht / dreht / nach Loslassen | JS-Speicher vor → nach 2× Drehen |
|---|---|---|---|---|---|---|---|
| 0,2 Mio. | 30.182 | 7,4 MB | 4 ms | 32 ms | 117 / 100 / 167 ms | 33 / 100 / 316 ms | 21,8 → 13,7 MB |
| 1 Mio. | 151.087 | 36,8 MB | 28 ms | 197 ms | 417 / 583 / 600 ms | 33 / 383 / 567 ms | 83,7 → 42,9 MB |
| 2 Mio. | 302.248 | 73,7 MB | 56 ms | 431 ms | 900 / 817 / 900 ms | 617 / 800 / 833 ms | 89,1 → 79,4 MB |
| 5 Mio. | 755.741 | 184,2 MB | 155 ms | 624 ms | 2017 / 1900 / 2166 ms | nicht gemessen | 189,2 → 189,2 MB |

Lesart:
- **Kein Leck:** JS-Speicher nach dem Drehen gleich oder kleiner (Rest vom Laden wird freigegeben), Puffer wächst linear mit 37 MB je Mio. Linien.
- **Kein Neuaufbau:** nachher ist die Bildzeit beim Stehen, Drehen und nach dem Loslassen gleich. Vorher war das Stehen billig (fertiges Zwischenbild), aber nach jedem Loslassen kam der Neuaufbau (Spitzen 316 ms bei 0,2 Mio., 567 ms bei 1 Mio.); bei 2 Mio. wurde das Zwischenbild in der Messzeit gar nicht mehr fertig.
- **Bildzeit ohne Grafikkarte** steigt mit der Zeilenzahl (ca. 2,7 µs je Zeile in SwiftShader). Das sagt nichts über die RTX 4070.
- **Rechnung für die Grafikkarte (nicht gemessen):** 5 Mio. Linien → 755.741 Zeilen × 18 Ecken = 13,6 Mio. Ecken je Bild. Bei 1 bis 3 Mrd. Ecken/s (übliche Größenordnung für eine Mittelklasse-Karte mit einfachem Shader) sind das 5 bis 14 ms je Bild, also 70 bis 200 Bilder/s. Die echte Zahl kommt aus `mesh_messung.py --gpu`.

## Auf Toms Laptop messen
```
python -m d5x_soak phantom --port 7201
python tests/messung_mesh_2112/mesh_messung.py http://127.0.0.1:7201 <kleiner G-Code> tests/messung_mesh_2112 --gpu
python tests/messung_mesh_2112/diagramm.py _gpu
```
Ergebnis: `mesh_messung_gpu.json`, `mesh_diagramm_gpu.png`. `--gpu` öffnet ein sichtbares Chrome-Fenster mit der echten Grafikkarte (ca. 5 min).

Test: `tests/test_festes_objekt.py` (vorher rot, nachher grün): stehend, beim Drehen und danach wird immer das ganze feste Objekt gezeichnet, mit `?fest=0` der alte Weg.
