# Ruckeln beim Start des Twins (Tom 21.12. 15:14, Issue 43)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Ergebnis in einem Satz: Der letzte große Block beim Laden (Zusammenfassen der festen Fassung, 5 Mio. Linien auf der RTX 4070 804 ms am Stück, dazu `gl.finish()` 138 ms) läuft jetzt in Häppchen von höchstens 8 ms zwischen den Bildern; bis er fertig ist, zeichnet die Grafikkarte die genauen Zeilen.

Ursache in einfachen Worten: Vor #57 wurde das Gedruckte nach dem Laden Stück für Stück in ein Bild gemalt (Bild-Zwischenspeicher) und so lange eine Grobkopie gezeigt, das war das „muss sich erst fangen“. #57 hat das mit Grafikkarte abgeschafft. Übrig blieb ein einmaliger Stillstand beim Laden: alle Linien wurden in einem Rutsch zusammengefasst, die Seite stand so lange.

| Linien | vorher längster Block | nachher längster Block | Messung |
|---|---|---|---|
| 1 Mio. | 177 ms | 6 ms | Cloud, SwiftShader (`start_messung_cloud.jsonl`) |
| 5 Mio. | 549 ms (Cloud) / 804 ms + 138 ms (RTX 4070, Toms Messung) | höchstens 8 ms je Häppchen | Cloud bzw. gerechnet |

Rechnung 5 Mio. mit Grafikkarte: 804 ms Arbeit / 8 ms = rund 100 Häppchen; je Häppchen ein Bild von gut 6 ms dazwischen, also ist die feste Fassung nach rund 1,5 s fertig, ohne dass ein Bild länger als etwa 15 ms dauert (gerechnet, nicht gemessen). Ohne Grafikkarte (Software-Zeichnen) bleibt es wie vorher in einem Stück, weil dort die genauen Zeilen zu teuer wären.

Bildzeiten in der Cloud sind hier nicht aussagekräftig (SwiftShader zeichnet 1 Mio. Linien in 1,7 s). Messen auf der RTX 4070 (Toms Laptop nur 100-W-Netzteil):

    python tests/messung_start_2112/start_messung.py http://127.0.0.1:7200 werkzeuge/vm/DTC_Test_Benchy_3Lagen.gcode tests/messung_start_2112 1000000 5000000 --gpu

`?lodsofort=1` = alter Weg zum Vergleich.
