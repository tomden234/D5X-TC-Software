# Druck nach Stromausfall fortsetzen: Messung in der Simulation

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm

**Alles hier ist simuliert.** Klipper läuft echt, die beiden Platinen sind virtuell. Am Drucker ist nichts davon probiert.

![Vorher und nachher](weiterdrucken_vorher_nachher.png)

## Was gebaut ist

- Klipper schreibt während des Drucks alle 0,25 s den Stand auf die Platte: Datei, Zeile, Höhe, Werkzeug, Temperaturen, Versatz, Bettnetz.
- Nach dem Einschalten fragt Mainsail „Weiterdrucken?“. Ohne Antwort passiert nichts, auch keine Heizung geht an.
- „Ja“ startet `DX_WEITERDRUCKEN`: Bett heizen, Düse lösen, senkrecht nach oben referenzieren, Werkzeug holen, spülen, senkrecht über der Stelle absenken, weiterdrucken.
- Die Stelle wird gemessen und nicht geschätzt: Die Bremsen halten den Kopf, und beim Referenzieren zählt Klipper den Weg jedes Wagens bis zum Endschalter. Daraus folgt der Halteort.
- Eine USV ist nicht nötig.

## Ergebnis

Prüfteil: Klotz 60 × 40 mm, 12 Schichten, Wechsel zwischen T1 und T3 alle 3 Schichten. Klipper und beide Platinen werden mit SIGKILL gleichzeitig beendet. Der wahre Ort kommt aus den gezählten Schritten der virtuellen Motoren, nicht aus Klipper.

| Abbruch | Schicht vor/nach | Werkzeug vor/nach | Abweichung | Zug durch das Teil | Lücke | Doppelt | Druck |
|---|---|---|---|---|---|---|---|
| 1. mitten in der Füllung | 2 / 2 | T1 / T1 | 0,03 mm | 0 | 0,0 mm | 0,2 mm | fertig |
| 2. beim Werkzeugwechsel | 7 / 7 | T3 / T3 | 0,03 mm | 0 | 0,0 mm | 1,6 mm | fertig |
| 3. in der Außenwand | 11 / 11 | T3 / T3 | 0,03 mm | 0 | 0,0 mm | 1,8 mm | fertig |
| beim Ablegen des Werkzeugs | 7 / 7 | T3 / T3 | 0,03 mm | 0 | 0,0 mm | 1,6 mm | fertig |
| an der Reinigungsstation | 4 / 4 | T3 / T3 | 0,06 mm | 0 | 0,0 mm | 1,6 mm | fertig |
| Druck pausiert | 5 / 5 | T3 / T3 | 0,04 mm | 0 | 0,0 mm | 0,8 mm | fertig |
| zweiter Ausfall beim Fortsetzen | 2 / 2 | T1 / T1 | 0,03 mm | 0 | 0,0 mm | 0,2 mm | fertig |
| Motoren stehen 0,2 s früher als der Rechner | 2 / 2 | T1 / T1 | 0,04 mm | 0 | 0,0 mm | 0,2 mm | fertig |
| Halteort nicht messbar | 2 / 2 | T1 / T1 | 0,06 mm | 0 | 0,0 mm | 82,4 mm | fertig |

- „Abweichung“ ist der größte Abstand zur Bahn in der Datei nach dem Fortsetzen. Erlaubt sind 0,1 mm.
- „Zug durch das Teil“ zählt Messpunkte im Teil unter Teilhöhe + 2 mm, bevor weitergedruckt wird.
- „Doppelt“ ist die Länge, die in der Schicht des Ausfalls zweimal gefahren wurde.
- Vor der ersten Schicht (Fall `start`) lehnt Klipper das Fortsetzen ab: „Es war noch nichts gedruckt. Bitte den Druck neu starten.“

Vorher gab es kein Fortsetzen: 0 von 3 Drucken wurden fertig. Nachher sind es 3 von 3.

## Referenzfahrt über einem hohen Teil

Gerechnet: Beim Referenzieren fährt der Kopf erst senkrecht nach oben. Seitlich bewegt er sich frühestens ab z = 531 mm (ungünstigster Ort, Radius 210 mm). Der Bauraum endet bei 500 mm. Klipper rechnet das vor jedem Fortsetzen für den gemessenen Ort nach und lehnt ab, wenn es nicht reicht.

## Wann es nicht geht

- **Teil hat sich vom Bett gelöst.** Das kann der Drucker nicht messen. Ist das Bett ausgekühlt, warnt die Frage davor. Bitte von Hand prüfen.
- **Kopf ist beim Ausfall abgesackt oder weitergerollt.** Passt der gemessene Ort nicht auf 1 mm zur Bahn, geht es ab der vorletzten Sicherung weiter. Das Stück davor wird dann doppelt gedruckt.
- **Ausfall während des Werkzeugwechsels.** Klipper weiß nicht sicher, was im Kopf steckt, und fragt nach der Werkzeugnummer.
- **Gekippter Druck, geänderte Druckdatei, noch keine Schicht gedruckt:** Klipper lehnt ab und nennt den Grund.
- An der Stelle des Ausfalls kann eine Naht sichtbar bleiben.

## Selbst laufen lassen

`sim.py` erwartet die Klipper-Simulation aus `deploy/d5x/sim` unter dem Ordner aus `SIM_BASIS`.

```
SIM_LAUF=fuellung python lauf.py fuellung 4
python auswertung.py fuellung wechsel rand
python bild.py
```

Schnelle Tests ohne Simulation: `pytest test/d5x/test_weiterdrucken.py` (34 Tests).
