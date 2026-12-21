Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Großer Auftrag lädt in Teilen

**Ergebnis:** Bahnen und farbige Zeitleiste sind bei einem 53-MB-Auftrag (maske.gcode, 1,5 Mio. Bahnen) nach unter 1 s da statt nach 11 bzw. 17 s; die ganze Datei folgt im Hintergrund.

Messung Cloud-Sim (4 Kerne, ohne GPU; Toms Laptop nur 100-W-Netzteil, dort andere Werte), `teile_cloud.jsonl`:

| Vorgang | vorher | nachher |
|---|---|---|
| Live-Druck: erste Bahnen | 11,1–11,8 s | 0,6–0,8 s |
| Live-Druck: Zeitleiste | 16,5–17,4 s | 0,8–0,9 s |
| Live-Druck: alles geladen | 16,4–17,3 s | 11,6 s |
| Längste Antwort /phantom/live während des Ladens | 1,1–1,5 s | 0,18–0,20 s |
| Wiedergabe startet (Knopf → Antwort) | 9,9 s | 0,6 s |

- Erster Teil = erste 2 MB der Datei (Moonraker liefert sie als Byte-Bereich), reicht für ~40 min Druckzeit der Maske.
- Die ganze Datei liest ein eigener Prozess; vorher liefen beide Rechnungen im Twin-Server und hielten Seite und Kopfpositionen bis 1,5 s an (Ruckeln beim Start).
- Browser (headless, SwiftShader): erster Teil 54 590 Bahnen, nach 10 s alle 1 485 369, keine JS-Fehler (`teile_browser.js`).

## Ruckeln mit großem Modell (Tempo 5, Druckstart bis 60 s)

`ruckeln.js`, Cloud ohne GPU, vereinfachte Darstellung (kein CAD-Modell in der Cloud): vorher (twin) 59,8 Bilder/s, 1 Bild > 100 ms; nachher (#60 + #63 + #64 zusammen) 58,4 Bilder/s, 1 Bild > 100 ms. Das Ruckeln auf Toms Laptop ist hier also nicht nachzustellen. Was in der Cloud messbar war: der Twin-Server stand beim Laden bis 1,5 s (keine Kopfpositionen = Kopf springt), jetzt höchstens 0,2 s; und 5× lief über Tempo-Faktor statt über die Uhr (#62/#63).
