# Twin mit großem Projekt und Hänger nach Abbruch (21.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Gemessen in der Cloud (4 Kerne, Software-Grafik SwiftShader, Chrome headless), nicht auf Toms Laptop (nur 100-W-Netzteil).
Vorher = twin 31771f5, nachher = dieser Zweig.

- `mk.py 3000 400`: Testprojekt erzeugen (8 Farben, 3000 Werkzeugwechsel, 376 Schichten, 40 MB, 1,2 Mio. Linien).
- `bauen.py gross.gcode`: Ablauf berechnen (Cloud: 7,7 s, 1,3 Mio. Stücke, 54 MB Ablauf + 38 MB Linien).
- `mess.py URL ausgabe.json` mit `FR=0.5|0.9`: springt auf 50/90 %, misst je 1×/5×/20×/100× 10 s Bildzeiten und echtes Tempo.
- `abbruch.py URL gross.gcode ausgabe.json`: Start, Abbruch in der Prüfung und beim Drucken, Zeit bis zum nächsten Start.
- `plot.py`: Diagramm `twin_gross_vorher_nachher.png`.

Auf Toms Laptop: Twin starten (`python -m d5x_soak phantom --port 7200`), `python mk.py 3000 400 gross.gcode`,
dann `mess.py http://127.0.0.1:7200 vorher.json gross.gcode` mit altem und neuem Stand.
