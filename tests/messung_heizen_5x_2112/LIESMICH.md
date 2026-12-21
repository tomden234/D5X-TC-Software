Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Twin 5× im Aufheizen, Messung 21.12.2026 (Cloud-Sim, nur Simulation)

Toms Ablauf (Issue 43, 15:10) nachgestellt mit `ablauf5x.py`: großes Projekt (40 MB G-Code) in die Klipper-Sim laden,
Druck starten, im Aufheizen der Düse (Ist < Soll − 30 K) auf 5× schalten, weiterlaufen bis in den Druck. Twin-Seite
1366×768, Chrome mit Software-Rendering (SwiftShader, keine GPU). Toms Laptop nur 100-W-Netzteil, dort nicht gemessen.

Dateien: `vorher_regler.json` (Heizregler wie vorher), `nachher.json` (neuer Regler), Spalten rows: Zeit s, Düse Ist/Soll,
Bett Ist/Soll, Linien, Tempo-Faktor, Heizfaktor, Zustand. `vorher_abstand.json` / `nachher_abstand.json` aus `gapdiag.py`:
je Bild Abstand Kopf ↔ aktive Bahn und ob „Positionsabweichung“ bestätigt war.

| | vorher | nachher |
|---|---|---|
| Heizfaktor bei Wiedergabe 5× | 1 (Bett bei 60/60 setzte den Faktor auf 0) | 5, bis alle Heizer innerhalb 2 K |
| Düse 22 → 190 °C nach Umschalten | ca. 25 s (1×) | ca. 11 s |
| Soll gesetzt → erste Linie | 120 s | 92 s |
| M109 S220 allein (klipper PR 48) | nie / 100 s | 31 s |
| „Positionsabweichung“ bestätigt | 273 von 774 Proben, danach keine Linien mehr | **0 von 924** |
| Bilder (SwiftShader) | p50 16,7 ms, max 117 ms | p50 16,7 ms, max 83 ms, 0 über 250 ms |

Ursache „keine Linien bei 5×“: Die Kopfposition wird zwischen zwei Motormeldungen (30 je Sekunde) interpoliert, die
gemeldete Bahn ist die der früheren Meldung. Bei 5× fährt der Kopf dazwischen über rund 10 kurze Bahnen, der Abstand zur
einen geprüften Bahn lag dauerhaft bei 3–15 mm. Grenze 3 mm, nach 0,35 s „Positionsabweichung“, danach zeichnete der Twin
für den ganzen Druck keine Linien mehr (`bild_vorher_positionsabweichung.png`). Jetzt zählt jede Bahn bis zur aktiven
Bahn der nächsten Meldung (`bild_nachher.png`, gleiche Stelle nach dem Werkzeugwechsel).

Hinweis: `d5x.lines()` zählt nur die live gezeichneten Linien seit dem Bildpuffer, darum bleibt der Wert bei rund 800.
Toms Laptop nur 100-W-Netzteil, dort nicht gemessen; alles Cloud-Sim.
