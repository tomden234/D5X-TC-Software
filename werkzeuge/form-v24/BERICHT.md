# v24 mit geraden Seiten (Form B) und die 2 Ablageplätze

Stand 23.12.2026, für Tom (Issue 147, Punkte 1, 2 und 4).

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm. Plätze in v24 von links: T0, T1, T2, T3, T6, T7, T8, T9. T4 und T5 haben keinen festen Platz mehr, alle 8 Plätze nehmen auch Stifte.

Hendrik hat am 23.12. die geraden Seiten gewählt. Das ist jetzt der Stand für v24.

## Maße

| | Form B (gewählt) | v23 |
|---|---|---|
| Breite Gehäuse | 664 mm über die Klemmleisten (648 mm über die Bleche), vorn und hinten gleich | 724 mm vorn, rund 600 hinten |
| Breite mit ACE | 736 mm | 736 mm |
| Tiefe | 868 mm | 916 mm |
| Höhe mit ACE | 1.567 mm | 1.605 mm |
| Türme A / B / C | 220° / 320° / 90° | 210° / 330° / 90° |
| Druckraum | Ø 420 × 500 | gleich |

## Werte für die Software

| Klipper | Wert |
|---|---|
| arm_length | 465 |
| delta_radius | 179,84 |
| angle A / B / C | 217,550 / 322,450 / 90 |
| Mittelpunkt der Kinematik in Bettkoordinaten | x 0 / y −31,84 |
| Gelenkebene über der Düse | 164 |

Die Türme stehen auf 220° und 320°, die Kugelachsen am Wagen und am Kopf bleiben auf 210°, 330° und 90°. Klipper rechnet nur mit den Gelenkmitten, deshalb stehen dort 217,55° und 322,45°.

**Docks:** x −147, −105, −63, −21, +21, +63, +105, +147 für T0, T1, T2, T3, T6, T7, T8, T9. Immer y −271 und z 510. Der Kopf fährt gerade nach hinten aus bis y −161.

## Hub der Wagen (Fehler am Druckende)

Der Hub reicht jetzt auf dem ganzen Weg zu allen 8 Docks, mit Reserve. Höhen sind die Gelenkmitte am Wagen in Bettkoordinaten.

| | Höhe | in Klipper (minus 164) |
|---|---|---|
| Höchste Stelle auf dem Weg zum Dock (Wagen B, x +147, y −141, z 510) | 1.139,0 | 975,0 |
| dazu größter Bettversatz aus der Simulation 0,27 | 1.139,3 | 975,3 |
| **Endschalter schaltet** | **1.143,0** | **979,0** |
| Wagen stößt oben an | 1.145,7 | 981,7 |
| Tiefste Stelle im Druck (r 210, z 0) | 381,8 | 217,8 |
| Wagen stößt unten an | 368,0 | 204,0 |

- position_endstop rechnerisch: 550,2 (Düse über dem Mittelpunkt der Kinematik, alle Wagen am Schalter). Der echte Wert kommt aus der Kalibrierung.
- Reserve oben auf dem Dockweg: 3,7 mm bis zum Schalter. Bitte bei der Fahrt nicht über 978,0 gehen.
- Nach dem Schalter bleiben 2,7 mm bis zum Anstoßen. Referenzfahrt also langsam (höchstens 25 mm/s) und mit kurzem Bremsweg.

## Gelenkwinkel (Punkt 4)

| | Form B | Grenze |
|---|---|---|
| seitliches Kippen der Kugelgelenke im Druckraum | 34,2° | 47,6° Anschlag |
| seitliches Kippen an den Docks | 33,6° | 47,6° Anschlag |
| Armwinkel Turm C zur Senkrechten, Dock x ±21 / ±63 / ±105 / ±147 | 64,4° / 65,7° / 68,3° / 72,7° | gerechnet bis 72,7° |

72,7° ist für Kraft, Steifigkeit und Gelenk nachgerechnet und in Ordnung. Die 68° in der Software sind eine alte Grenze, unser Vorschlag ist 74°. Am äußeren Dock läuft Wagen C 3,2-mal so schnell wie der Kopf, das Tempo beim Andocken muss dazu passen.

## Die 2 Ablageplätze: bitte wählen

Alle drei Anordnungen passen, ohne dass das Gehäuse größer wird. Jeder Platz bekommt denselben gedruckten Halter wie die 8 Docks, ohne Bürste und ohne Kabel.

| | Ablage A: links und rechts | Ablage B: zwei rechts | Ablage C: zwei links |
|---|---|---|---|
| Lage x (y −271, z 510) | −231 und +231 | +189 und +231 | −231 und −189 |
| kleinste Luft zu festen Teilen | 10 mm (Kamera K4) | 10 mm (LED-Leiste) | 10 mm (Kamera K4) |
| kleinste Luft zu Kopf und Armen | über 40 mm | **2,1 mm**, Kopf am Dock T9 | **2,1 mm**, Kopf am Dock T0 |
| mit Filamentschlauch am Werkzeug | frei | 5,5 mm | 5,5 mm |
| was sich ändert | nichts | Kammerfühler rückt zur Seite | nichts |
| von vorn erreichbar | rechts gut, links hinter der Kamera | beide gut | beide hinter der Kamera |

![Ablage A](v24_Ablage_A.jpg)

![Ablage B](v24_Ablage_B.jpg)

![Ablage C](v24_Ablage_C.jpg)

**Unsere Empfehlung ist A.** Beide Plätze liegen so weit außen, dass der Kopf nie in die Nähe kommt, und es sieht gleichmäßig aus. Der linke Platz liegt hinter der Kamera K4. Wenn das Greifen dort stört, rückt die Kamera ein Stück.

**Kann ein Ablageplatz T4 als Tauschplatz ersetzen? Nein.** Bei x ±231 erreicht der Kopf den Platz nicht, der Arm von Turm C ist dafür zu kurz. Bei x ±189 stünde der Arm auf 81°, das ist zu flach. Ein Werkzeug wird dort also immer von Hand abgelegt und von Hand in ein Dock gesetzt. Wer im laufenden Druck automatisch tauschen will, muss eines der 8 Docks dafür freihalten.
