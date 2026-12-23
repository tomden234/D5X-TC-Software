# Toleranzen und Wärmedehnung der v24

Werkzeugbelegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm. v24 hat 8 Docks: T0, T1, T2, T3, T6, T7, T8, T9.

Stand 23.12.2026, Issue 147 Punkt 10. Gerechnet mit Form B (gerade Seiten), Hendriks Ja dazu steht noch aus. Für Form A kommen dieselben Toleranzen heraus, die Fehler weichen höchstens um 0,04 mm ab. **Alles ist gerechnet, nichts gemessen.** Annahmen stehen am Ende.

## Ergebnis

1. **Die großen Maße sind unkritisch, die kleinen nicht.** Armlänge, Turmabstand, Turmwinkel und Endschalter lassen sich kalibrieren, ± 0,3 bis ± 1 mm reichen. Nicht kalibrieren lässt sich, was den Kopf kippt oder den Turm schief macht. Dort braucht es 0,05 mm an den Gelenken und 0,2 mm auf 1 m an den Türmen.
2. **Mit den Toleranzen unten** liegt die Düse nach voller Kalibrierung höchstens 0,28 mm daneben, auf 100 mm Bauteil höchstens 0,16 mm (95 von 100 Maschinen). Baut man ohne besondere Sorgfalt, sind es 1,12 und 0,64 mm.
3. **Die Wärme verbiegt vor allem die Türme.** Die Stahlschiene dehnt sich halb so stark wie das Aluprofil. Bei 55 °C bleiben dadurch auch nach dem Kalibrieren 0,28 mm Fehler. Lässt man die Schiene gleiten (nur die mittlere Schraube fest, die übrigen 14 mit 0,8 statt 4 Nm), sinkt das auf 0,06 mm. Das kostet fast nichts und braucht keinen zusätzlichen Stahl.
4. **Die CFK-Arme bleiben.** Mit gleitender Schiene und warmer Kalibrierung ist das Armmaterial für die Genauigkeit gleichgültig. CFK ist aber am leichtesten.
5. **Vor dem Kauf klären:** Die Schrittmotoren sitzen in der 55 °C warmen Kammer. Das Datenblatt unseres Motors (23HS30-5004D-E1000-B280) erlaubt nur 50 °C Umgebung.

## Tabelle je Maß

„Vorher“ ist der größte seitliche Fehler im Druckraum Ø 420 × 500, wenn nur dieses eine Maß um die übliche Abweichung danebenliegt. „Nachher“ ist der Rest nach voller Kalibrierung. Alles in mm.

| Nr. | Maß | Soll | übliche Abweichung | vorher | nachher | kalibrierbar | **Toleranz** |
|---|---|---|---|---|---|---|---|
| 1 | Armlänge, alle 6 gleich falsch | 465 | ± 0,5 | 0,30 | 0,00 | ja | **± 0,3** |
| 2 | Armpaar eines Turms gegen die anderen | 465 | ± 0,3 | 0,18 | 0,00 | ja, aber Klipper kennt heute nur eine Armlänge | **± 0,05** |
| 3 | die 2 Arme eines Paars untereinander | 0 | 0,3 | 0,29 | 0,15, Kopf kippt 0,30° | nein | **0,05** |
| 4 | Kugelabstand am Wagen gegen den am Kopf | 69 | ± 0,2 je Seite | 0,34 | 0,26, Kopf kippt 0,23° | nein | **± 0,05 je Seite** |
| 5 | Kugelbolzen am Wagen nicht waagrecht | 0 | 0,3 | 0,19 | 0,06, Kopf kippt 0,27° | nein | **0,05** |
| 6 | Gelenkkreis am Kopf | 45 / 43 | ± 0,1 | 0,08 | 0,00 | ja | **± 0,1** |
| 7 | Gelenk vor dem Turm | 117 | ± 0,3 | 0,23 | 0,00 | ja | **± 0,3** |
| 8 | Turmabstand zur Bettmitte, ein Turm | A/B 345,5, C 333 | ± 0,7 | 0,54 | 0,00 | ja | **± 0,5** |
| 9 | Turmabstand, alle 3 gleich falsch | wie 8 | ± 0,5 | 0,59 | 0,00 | ja, schon durch Antasten des Betts | **± 0,5** |
| 10 | Turmwinkel | 220° / 320° / 90° | ± 1 mm (0,17°) | 0,44 | 0,00 | ja | **± 0,5 mm (0,08°)** |
| 11 | Turm um die Hochachse verdreht | 0° | ± 0,5° | 0,82 | 0,44, Kopf kippt 0,32° | nur teilweise | **± 0,1°** |
| 12 | Turm schief zum Bett hin | 0 | 0,8 auf 1 m | 0,57 | 0,35 | nein | **0,2 auf 1 m** |
| 13 | Turm schief zur Seite | 0 | 0,8 auf 1 m | 0,42 | 0,23 | nein | **0,2 auf 1 m** |
| 14 | Turm krumm, zum Bett hin | 0 | 0,7 Stich | 0,54 | 0,39 | nur teilweise | **0,2 Stich** |
| 15 | Turm krumm, zur Seite | 0 | 0,7 Stich | 0,36 | 0,31 | nur teilweise | **0,2 Stich** |
| 16 | Höhe der Endschalter | 1150 | ± 1 | 0,72 | 0,00 | ja, schon durch Antasten des Betts | **± 1** |
| 17 | Wiederholgenauigkeit Endschalter, Rundlauf der Riemenscheibe | 0 | 0,05 | 0,04 | 0,04 | nein | **0,02** |
| 18 | Riementeilung | 3 je Zahn | ± 0,5 auf 1 m | 0,09 | 0,00 | ja | **± 0,5 auf 1 m**, alle 3 Riemen von einer Rolle |
| 19 | Docklage | x ± 21 bis ± 147, y −271, z 510 | siehe unten | 1 zu 1 beim Andocken | 0,00 | ja, jedes Dock einzeln einlernen | **± 1** |

Wie man jede Toleranz beim Bauen erreicht, steht je Zeile in [ergebnis/tabellen.md](ergebnis/tabellen.md).

![Wirkung je Maß](ergebnis/01_wirkung_je_mass.png)

**Zur Docklage:** Sie wirkt nur beim Andocken, nicht auf das Druckbild. Weil die Docks weit außerhalb des kalibrierten Bereichs liegen, steht der Kopf dort vor dem Einlernen auch bei eingehaltenen Toleranzen bis 1,4 mm seitlich, 1,1 mm in der Tiefe und 0,9 mm in der Höhe daneben. Mit üblichen Abweichungen sind es bis 3,6 mm. Der erste Andockversuch muss also langsam und von Hand geführt sein. Der Kopf kippt dort höchstens 0,17°. Wie viel Versatz das INDX-Dock selbst verträgt, veröffentlicht Bondtech nicht, die ± 1 mm sind deshalb eine Annahme.

## Alle Abweichungen zusammen

Größter Fehler, den 95 von 100 gewürfelten Maschinen unterschreiten, in mm:

| Teile | Kalibrierung | seitlich | auf 100 mm Bauteil | Kippen des Kopfs |
|---|---|---|---|---|
| übliche Abweichungen | nur Z-Null | 2,40 | 1,44 | 0,87° |
| übliche Abweichungen | Bett antasten | 1,44 | 0,80 | 0,84° |
| übliche Abweichungen | Bett antasten und Probedruck vermessen | 1,12 | 0,64 | 0,84° |
| Toleranzen aus der Tabelle | nur Z-Null | 0,95 | 0,59 | 0,17° |
| Toleranzen aus der Tabelle | Bett antasten | 0,35 | 0,20 | 0,16° |
| Toleranzen aus der Tabelle | Bett antasten und Probedruck vermessen | **0,28** | **0,16** | 0,16° |

Genaues Bauen bringt mehr als genaues Kalibrieren. Mit guten Teilen reicht das Antasten des Betts fast aus.

## Was die Wärme macht

Eingestellt bei 20 °C, gedruckt bei warmer Kammer, CFK-Arme:

| Kammer | Arm länger | Düse in der Mitte höher | Schiene fest: seitlich | Schiene fest: warm neu kalibriert | Schiene gleitend: seitlich | Schiene gleitend: warm neu kalibriert |
|---|---|---|---|---|---|---|
| 35 °C | 0,09 | 0,21 | 0,18 | 0,14 | 0,06 | **0,06** |
| 45 °C | 0,15 | 0,33 | 0,26 | 0,24 | 0,10 | **0,06** |
| 55 °C | 0,20 | 0,43 | 0,27 | 0,29 | 0,15 | **0,06** |

- **Arme:** Das CFK-Rohr dehnt sich kaum. Die 0,20 mm kommen fast ganz aus den Kunststoffschalen der Gelenke. Alu-Arme würden 0,52 mm länger, Stahlarme 0,35 mm.
- **Türme:** Schiene und Profil biegen sich zusammen vom Bett weg, bei 55 °C um 0,35 mm mit Halt am Mittelring. Dieser Fehler hängt von der Höhe ab, deshalb nimmt ihn die Kalibrierung auch bei fester Temperatur nicht weg. Erst mit gleitender Schiene lohnt sich das warme Kalibrieren.
- **Aufheizen:** Die Arme sind nach Minuten warm, die Türme erst nach rund 1,5 Stunden. In dieser Zeit wandert die Düse um 0,4 mm in der Höhe. Bei 0,2 mm Schichthöhe löst sich die erste Schicht oder die Düse kratzt.
- **Docks:** Bei 55 °C eingelernt und kalt angefahren fehlen 0,35 mm in der Tiefe, bei 35 °C noch 0,14 mm.
- **Riemen:** Aus 100 N Vorspannung werden 134 N, wenn alles warm ist. Erlaubt sind 320 N.

![Turm biegt sich](ergebnis/03_turm_biegt_sich.png)

![Aufheizen](ergebnis/02_aufwaermen.png)

## Die Schiene gleiten lassen

Bei 55 °C, Restfehler seitlich nach voller Kalibrierung, nur aus der Biegung der Türme:

| Weg | Restfehler | Mehrgewicht je Turm | Haken |
|---|---|---|---|
| Schiene fest verschraubt, sonst nichts | 0,28 | 0 | zu ungenau |
| **Schiene gleitend, 800 N je Schraube** | **0,06** (0,04 bis 0,09 bei Reibwert 0,10 bis 0,25) | 0 | braucht federnde Ringe und seitliche Anschläge |
| 2 CFK-Flachstäbe 18 × 6 in den hinteren Nuten | 0,08 (geklebt 0,11) | rund 0,3 kg | Befestigung offen |
| 2 Flachstähle 18 × 6 in den hinteren Nuten | 0,08 | rund 1,5 kg | Gewicht |
| Firmware rechnet die Biegung heraus, Betrag um 30 % falsch getroffen | 0,08 | 0 | neue Software, Fühler am Turm |

Damit das Gleiten funktioniert, müssen drei Dinge stimmen:
1. **Vorspannung 800 N (0,8 Nm), nicht weniger.** Die Arme belasten den Wagen mit bis zu 7,5 Nm um die Längsachse der Schiene. Damit sie nicht abhebt, braucht jede Schraube rund 550 N. 400 N (0,4 Nm) reichen also nicht.
2. **Federring unter jedem losen Schraubenkopf und Schraubensicherung.** Bei so wenig Vorspannung genügen wenige Tausendstel Millimeter Setzen, und die Schraube ist lose. Der Ring darf höchstens 9,5 mm Durchmesser haben, so groß ist die Senkung der HGR20.
3. **Seitliche Anschläge an mindestens 3 Stellen je Schiene.** Beim Gleiten hält die Reibung quer kaum noch. Die Bohrung hat 6 mm für eine M5, die Schiene könnte also bis 0,5 mm zur Seite wandern. Gebraucht werden 0,2 mm (Zeile 15).

Die Schiene verschiebt sich an ihren Enden gegen das Profil nur um 0,18 mm, das Bohrungsspiel reicht dafür.

## Gewählte Werkstoffe

| Teil | Wahl | Grund |
|---|---|---|
| Arme | CFK-Rohr 10 × 8 mit Fasern längs, wie im CAD | dehnt sich kaum, leicht. Das Harz erweicht erst ab 80 °C. |
| Kleber der Arme | UHU plus endfest 300, warm gehärtet (70 °C, 45 min) | bis 80 °C zugelassen |
| Gelenkschalen | iglidur I180 (bis 100 °C) oder I190 (bis 120 °C). **Nicht I150**, das endet bei 65 °C. | die Schalen stehen unter Dauerspannung |
| Rahmen und Türme | Aluprofil wie im CAD, Stahlschiene gleitend verschraubt | keine Biegung ohne zusätzlichen Stahl |
| gedruckte Teile unter Dauerlast (Wagen, Kopfträger, Verbinder) | PAHT-CF, Schichten im Wagen längs zum Ausleger | formstabil bis 194 °C, auf H2C und X2D druckbar. Quer gedruckt rückt das Gelenk 0,42 statt 0,11 mm vor. |
| gedruckte Teile ohne Last | ASA oder PAHT-CF | ASA hält 100 °C. PLA (57 °C) und PETG (69 °C) nicht in der Kammer. |

**Schwachpunkt PAHT-CF:** Der Glasübergang liegt trocken bei 70 °C und sinkt mit Feuchte. Unter Dauerlast kann das Teil bei 55 °C langsam nachgeben. Vor dem Bau braucht es dafür ein Probestück unter Last. Besser wäre PPS-CF (98 °C, nimmt kaum Wasser auf). Es braucht aber mindestens 310 °C an der Düse, das kann nur der H2C und nicht der X2D.

## Was sich daraus ergibt

**Konstruktion**
1. Schiene gleitend verschrauben: mittlere Schraube 4 Nm, die übrigen 14 mit 0,8 Nm und Federring, dünner Fettfilm, 3 seitliche Anschläge. Die Anschläge fehlen im CAD noch.
2. Türme oben um ± 1 mm verstellbar. Das kommt im CAD in Form B.
3. Alle 6 Arme in derselben Klebelehre bauen, ohne sie zu verstellen. Die Gleichheit zählt, nicht die genaue Länge.
4. Kugelabstände mit Passscheiben 0,05 mm angleichen.

**Software (Vorschlag an Tom, nichts geändert)**
1. Armlänge je Turm statt einer gemeinsamen.
2. Kalibrierung, die Radius, Winkel und Armlänge je Turm aus Antastpunkten und einem vermessenen Probedruck bestimmt. Heute gibt es nur Endschalter, Mitte und Bettnetz.
3. Jedes Dock bei der Temperatur einlernen, bei der gedruckt wird.
4. Warmen Druck erst starten, wenn ein Fühler am Turm eine ruhige Temperatur meldet, geschätzt nach 90 Minuten. Alternativ die Höhe nach dieser Temperatur nachführen.

**Vor dem Kauf**
1. Motoren: beim Hersteller eine Freigabe für 55 °C Umgebung anfragen. Das Datenblatt nennt höchstens 50 °C, 80 K Eigenerwärmung und Wicklung bis 130 °C. Mit 4,5 statt 5 A blieben rechnerisch rund 10 K Reserve bei rund 10 % weniger Haltemoment. Zu Geber und Bremse nennt das Datenblatt keine Temperatur. Das INDX-Werkzeug ist bis 60 °C zugelassen, Riemen und Schiene bis 80 °C.
2. Profile auf ± 0,3 mm gesägt bestellen und gerade Stücke für die Türme aussuchen. Zulässig sind beim Hersteller 1,3 mm Krümmung auf 2 m, gebraucht werden 0,2 mm am Turm. Den Rest gleicht das Ausrichten der Schiene am Lineal aus.
3. Alle Riemen in einem Stück kaufen und teilen.

## Annahmen und Unsicherheit

| Annahme | Wert | Wie stark es zählt |
|---|---|---|
| Halt der Türme am Mittelring | 2.000 N/mm | ohne Halt 0,38 statt 0,28 mm Restfehler |
| Reibung der Schienenschrauben | 4 Nm, Reibwert 0,15, also 600 N je Schraube | gilt für die feste Schiene. Gleitend ist mit Reibwert 0,10 bis 0,25 gerechnet. |
| Rahmen außen halb so stark erwärmt wie die Kammer | 50 % | bei 30 oder 80 % seitlich 0,21 oder 0,37 statt 0,27 mm, warm kalibriert gleich |
| Kraft an der Düse | 40 N in jede Richtung, wie im CAD | bestimmt die nötige Vorspannung, doppelte Kraft hieße doppelte Vorspannung |
| Last der Arme verteilt sich auf 2 Schrauben | geschätzt | bei nur einer Schraube wären 1.090 N nötig, also mehr als die 800 N |
| Zeiten beim Aufheizen | Türme 27, Rahmen 60 min | die 90 Minuten sind eine Schätzung |
| Ausdehnung PAHT-CF | Werte von PA12-CF | Bambu nennt keine |
| Ausdehnung der Stahlteile | 11,5 · 10⁻⁶/K | Datenblattwert für Edelstahl |
| Übliche Abweichung der selbst gebauten Teile | Schätzung je Zeile | mit eigenen Teilen später ersetzen |
| Riemen folgt dem Turm | Weg wächst wie das Aluprofil | nicht belegt |

Nicht gerechnet sind Durchbiegung durch Kräfte beim Fahren, Spiel in den Kugelgelenken und Verzug der Druckteile. Die Quellen zu allen Datenblattwerten stehen am Ende von [ergebnis/tabellen.md](ergebnis/tabellen.md).
