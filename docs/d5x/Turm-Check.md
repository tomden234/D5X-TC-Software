# Turm-Check: sagt vor dem Druck, welcher Turm verstellt ist

Rutscht ein Endschalter um 0,2 mm, steht die Düse vor diesem Turm 0,12 mm zu hoch und vor den beiden anderen rund 0,06 mm zu tief. Das sieht man erst an der ersten Schicht. `PRINT_START` tippt deshalb vor jedem Druck das Bett in der Mitte und vor jedem Turm an (Radius 150 mm) und vergleicht mit den gespeicherten Höhen. In der Simulation dauert das 12 Sekunden. Der Kraftsensor des INDX tippt langsamer, dort sind es etwas mehr.

![Muster je Turm](../../test/d5x/messung_turmcheck_2312/muster_v24.png)

## Was der Drucker meldet

| Ergebnis | Meldung | Der Druck |
|---|---|---|
| erster Lauf | Höhen gespeichert, ab jetzt wird damit verglichen | geht weiter |
| gut | gut | geht weiter |
| Endschalter 0,12 bis 0,5 mm verrutscht | Turm A (vorn links): Endschalter ist etwa 0,2 mm nach oben verrutscht. Schraube am Endschalter A prüfen. | geht weiter, das Bettnetz wird neu gemessen |
| mehr als 0,5 mm | wie oben | beginnt nicht, Heizungen gehen aus |
| Änderung passt zu keinem Turm | Liegt die Druckplatte sauber und flach auf? | geht weiter, das Bettnetz wird neu gemessen |

Ist das Ergebnis auffällig, fährt der Kopf einmal neu nach oben und tippt 10 mm daneben noch einmal an. So wird aus einem Krümel auf dem Bett kein Alarm.

**Nach dem Einstellen** eines Turms von Hand `DX_TURM_CHECK NEU=1` aufrufen. Das speichert die neuen Höhen. Ändern sich Maße oder `position_endstop` in der Konfiguration, geschieht das von selbst.

## Was der Check nicht kann

- **Ein Fehler von Anfang an** fällt nicht auf. Verglichen wird mit dem ersten Lauf. Vorher die Türme einstellen und das Bettnetz ansehen.
- **Schiefe Druckplatte oder Endschalter:** Beides gibt dasselbe Muster. Sitzt die Schraube fest, liegt die Platte schief.
- **Zwei Türme gleich weit verrutscht** sehen aus wie der dritte in die andere Richtung.
- **Alle drei gleich weit:** kein Fehler, die Höhe wird vor jedem Druck neu gemessen.

## Muster für v23 und v24

Höhe der Düse gegen die Bettmitte, wenn ein Endschalter 0,2 mm zu hoch sitzt. Klipper rechnet das Muster aus den eingestellten Maßen, es passt also ohne Änderung zu jedem CAD-Stand.

| Verrutscht | v23 vor A / B / C | v24 (Form B) vor A / B / C |
|---|---|---|
| Turm A | +0,119 / −0,055 / −0,053 | +0,122 / −0,062 / −0,050 |
| Turm B | −0,055 / +0,119 / −0,053 | −0,062 / +0,122 / −0,050 |
| Turm C | −0,065 / −0,065 / +0,105 | −0,061 / −0,061 / +0,101 |

v24 ist mit `werkzeuge/toleranz-v24` (Zweig `main`) gerechnet, v23 mit einer eigenen Rechnung. Beide stimmen mit der Klipper-Kinematik auf 0,002 mm überein.

## Warum die Grenze bei 0,12 mm liegt

Auch ein guter Drucker misst nie zweimal dasselbe. Eine Kammer mit 55 °C sieht für den Check aus wie 0,05 mm am Endschalter. Dazu kommen Türme, die nicht gleich warm sind (angenommen bis 3 °C), und die Streuung von Endschalter und Taster (angenommen je 0,01 mm). Mit 20 000 gewürfelten Druckstarts:

| Endschalter verrutscht | Meldung | davon richtiger Turm |
|---|---|---|
| 0 mm (guter Drucker) | 0,9 % | |
| 0,1 mm | 28 % | 81 % |
| 0,2 mm | 93 % | 97 % |
| 0,3 mm | 100 % | 99,9 % |

**Alles gerechnet, nichts gemessen.** Nach den ersten Drucken die Grenze in `config/d5x/d5x_turmcheck.cfg` anpassen. Kommen Fehlalarme, zuerst `grenze_mm` auf 0,15 stellen.

## Bedienen

- `DX_TURM_CHECK` prüft auch von Hand, aber nie mitten im Druck.
- `TURM_CHECK=0` in der Zeile `PRINT_START` schaltet den Check für einen Druck ab.
- App und Slicer lesen das Ergebnis aus `printer.d5x_turmcheck` (`ergebnis`, `turm`, `endschalter_mm`).
- Nur in der Simulation: `DX_SIM_ENDSCHALTER A=0.2` lässt einen Endschalter verrutschen, ab der nächsten Referenzfahrt.

Messwerte und Skripte: `test/d5x/messung_turmcheck_2312/LIESMICH.md`.
