# Abnahmeprotokoll (Issue 147, Punkt 18)

Seite „Abnahme“ in DTC (5X): Messkörper herunterladen, drucken, Werte eintippen, 50 Wechsel starten, Blatt als PDF.
Alles hier ist gerechnet oder simuliert. Am echten Drucker ist noch nichts gemessen, das Blatt bleibt bis dahin leer.

## Messkörper

`deploy/d5x/messkoerper.py` erzeugt `ui/messkoerper_v24.step` und `.3mf`: Scheibe Ø 60, drei Arme bis 110 mm von der Mitte in
Richtung der Türme von v24 (A 220°, B 320°, C 90°). Ein Messschieber mit 150 mm reicht.

- Armlänge = Maß über alles (140) minus Scheibe (60) = 80 mm. Ein Fehler, der alle Kanten gleich trifft, fällt dabei heraus.
- Die Scheibe ist höher als die Arme, damit ihr Durchmesser in jeder Richtung messbar ist.
- Unten ist rundum eine Fase, damit die breitgedrückte erste Schicht nicht mitgemessen wird.
- Im Slicer nicht drehen, sonst zeigen die Arme nicht mehr zu den Türmen.

## Was die Arme zeigen (`muster.py`)

Gerechnet mit den wirksamen Werten von v24, genau ein Turm falsch, Abweichung je Arm in mm:

| Fehler | an Turm A | an Turm B | an Turm C |
|---|---|---|---|
| Turm 0,5 mm weiter außen | **A −0,164**, B −0,017, C −0,041 | A −0,017, **B −0,164**, C −0,041 | A −0,068, B −0,068, **C −0,139** |
| Turm 0,5 mm zur Seite | A −0,010, B +0,063, C −0,056 | A −0,063, B +0,010, C +0,056 | A +0,073, B −0,073, C 0,000 |
| Armpaar 0,3 mm länger | **A +0,042**, B +0,004, C −0,003 | A +0,004, **B +0,042**, C −0,003 | A +0,013, B +0,013, **C +0,065** |

Daraus kommt der Hinweis „Zuerst Turm … prüfen“. Grenzen:

- **Kleine Wirkung:** Ein halber Millimeter am Turm ändert einen Arm nur um 0,05 bis 0,16 mm. Unterschiede bis 0,05 mm wertet
  die Seite als gleich. Längere Arme (200 mm) zeigen ungefähr doppelt so viel, brauchen aber einen Messschieber über 200 mm.
- **Nach dem Kalibrieren:** Wer Endschalter, Radius und Turmwinkel aus Bettmessungen kalibriert, gleicht diese Fehler aus. Dann
  sind die Arme gleich lang, nur eine falsche Armlänge lässt 0,01 bis 0,02 mm übrig. Um den schiefen Turm zu finden, den
  Körper also vor dieser Kalibrierung drucken, für die Abnahme danach.
- Der Hinweis gilt für einen einzelnen Fehler, nicht für mehrere Türme zugleich.

## 50 Wechsel (`config/d5x/d5x_abnahme.cfg`)

`DX_WECHSELTEST ANZAHL=50` holt reihum T0, T1, T2, T3, T6, T7, T8, T9. In der Simulation dauert das 523 s (Hubtempo 200 mm/s,
am Drucker steht es noch auf 50, also länger). Klipper zählt nur Wechsel ohne Fehlermeldung. Ob ein Werkzeug schief sitzt oder
gefallen ist, trägt ein Mensch ein.

## Bremse und Geber bei 55 °C (`DX_WARMTEST`)

Von Tom am 24.12. zugesagt. Die Turmmotoren sind laut Datenblatt nur bis 50 °C Umgebung zugelassen, die Kammer wird 55 °C warm.

- **Bremse:** `TEIL=bremse` fährt auf Z 250 und schaltet die Motoren aus. 10 Minuten halten nur die Bremsen, dann zeigt G28 je Turm,
  wie weit der Wagen abgesackt ist. Bis etwa 0,7 mm kann der Motor beim Einschalten ausmachen.
- **Geber:** `TEIL=geber` fährt 15 Runden, die Motoren bleiben an. G28 zeigt danach, ob ein Turm seine Lage verloren hat. Ein Fehler,
  den der Treiber selbst ausgleicht, fällt so nicht auf. Den Alarm der Treiber wertet Klipper nicht aus, die rote LED muss ein Mensch ansehen.
- Unter 53 °C Kammer startet der Test nicht. Ohne Kammerfühler in Klipper wird die Temperatur von Hand eingetragen.
- Haltezeit, Runden und 90 Minuten Vorwärmen sind Annahmen. Grenzwerte gibt es nicht, das Blatt zeigt nur, was gemessen ist.

In der Simulation (Kammer kalt, Grenze dafür gesenkt): Bremse 0,00 mm, Geber höchstens 0,04 mm. Gegenprobe mit 2 mm verlorener Lage:
1,97 bis 2,02 mm gefunden. Motoren zwischendurch aus: Messung ungültig. Wie sich Motor und Bremse bei 55 °C verhalten, sagt die Simulation nicht.

## Nachprüfen

- `pytest test/d5x/test_abnahme.py`: Netz geschlossen, Winkel und Maße, Wechseltest, Hinweis auf den Turm, leeres und volles Blatt.
- `python app.py [Bildordner]` (rund 90 s): bedient die Seite im Browser gegen die Klipper-Simulation. Umgebung wie bei
  `messung_sicherheit_2312`.
- `APP_TEST=warm_test.js python app.py [Bildordner]` (rund 110 s): Bremse und Geber mit Gegenprobe.
- `python muster.py`: die Tabelle oben.
