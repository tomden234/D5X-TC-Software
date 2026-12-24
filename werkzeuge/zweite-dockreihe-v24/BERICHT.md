# Zweite Dockreihe, die der Kopf anfährt: Rechnung zu v24

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.
Stand 24.12.2026. Gerechnet am Endmodell v24. Am CAD und am Code wurde nichts geändert.

**Antwort:** Ja. Unter den jetzigen Docks passt eine zweite Reihe mit 8 Plätzen, die der Kopf selbst anfährt. Die Stifte sitzen dort, also unten unter den Filament-Köpfen. Das Gehäuse bleibt gleich groß. Dafür entfällt die Ablage von Hand an derselben Stelle, und die Kamera vorn rechts (K2) rückt 100 mm tiefer. Mit 6 Plätzen kann sie bleiben, wo sie ist.

![Zweite Reihe von vorn](1_zweite_reihe_von_vorn.jpg)
![Kopf an der unteren Reihe, von der Seite](2_kopf_an_der_unteren_reihe_seite.jpg)
![Beide Reihen gerade von vorn, ohne Kopf](3_gerade_von_vorn_ohne_kopf.jpg)

In den Bildern sitzen auch unten die kurzen Schlauchbögen der oberen Reihe. Stifte haben keinen Schlauch.

## Werte für die Software (Vorschlag)
| | obere Reihe (wie heute) | untere Reihe |
|---|---|---|
| Plätze x | ±21, ±63, ±105, ±147 | gleich, bei 6 Plätzen ohne ±147 |
| Dock y | −271 | −271 |
| Düsenhöhe z am Dock | 510 | **144** (frei von 138 bis 156) |
| Tiefste Gelenkmitte am Wagen | wie heute | 80 mm über dem tiefsten Druckpunkt, also kein neuer Hub |
| Klipper-Radius | 280,7 von höchstens 283,6 mm | gleich |

Regeln für den Weg:
- **Zwischen z 160 und 500 nicht weiter vor als y −211.** Dort stoßen Arme und Kopf an die obere Reihe. Also bei y −211 absenken, dann erst bei z 144 nach vorn fahren, und genauso zurück.
- **Hohe Teile im Druckraum sperren die untere Reihe.** Der Kopf ragt 68 mm hinter die Düse. Beim Absenken bei y −211 überstreicht er das Bett bis y −143. Steht in diesem vorderen Streifen von rund 70 mm etwas, das höher als etwa 135 mm ist, darf der Kopf nicht hinunter. Zum Zeichnen auf flachen Teilen ist das keine Einschränkung, die Software muss es aber prüfen.

## Gemessene Abstände
| Fall | engste Stelle | heute oben |
|---|---|---|
| Docken unten, alle 8 Plätze, z 138, 144, 150 und 156 | 1,8 mm (CPAP-Kanal zum Nachbarstift), 2,0 mm (Wagen zum Adapter), 2,2 mm (Kopf zum Nachbardock) | gleich |
| Docken oben mit voller unterer Reihe | nichts näher als 12 mm | |
| Drucken, z 0 bis 500, vordere Hälfte, auch mit Stift am Kopf | nichts näher als 12 mm | |
| Kamera K2 am heutigen Platz, x +147 | **stößt an** | |
| Kamera K2 am heutigen Platz, x +105 | 38,6 mm | |
| Kamera K2 100 mm tiefer, alle 8 Plätze | 30,4 mm | |

## Varianten
| | Plätze | Urteil |
|---|---|---|
| **A: Reihe unten, 8 Plätze, z 144** | 8 + 8 | **Empfehlung.** K2 rückt 100 mm tiefer, sonst keine Änderung am Drucker |
| B: Reihe unten, 6 Plätze | 8 + 6 | geht, K2 bleibt. Spart nur zwei Halter |
| C: Reihe dazwischen, z 174 bis 500 | | geht nicht, die Arme stoßen an die obere Reihe |
| D: Reihe über den Docks | | nur mit rund 355 mm mehr Höhe, sonst schwenken die Arme hinein |
| E: untere Reihe 20 mm weiter hinten (y −251) | 8 + 8 | bis z rund 190 möglich, bringt aber nichts und kostet Druckraum |

## Aufbau
- Dieselben Bondtech-Docks wie oben, auf einem Alublech 3 mm mit zwei Kantungen, 4 Schrauben an den vorderen Pfosten. Das Blech biegt sich rund 0,06 mm je 10 N, Eigenfrequenz rund 88 Hz, Gewicht rund 0,5 kg.
- Kosten etwa wie die jetzige Handablage, denn deren Blech und 8 Halter entfallen.
- Für große Drucke lässt sich das Blech abnehmen. Mit Blech bleiben vorn rund 125 mm Öffnung darunter und 230 mm darüber.
- Die Seitendämmung braucht vorn zwei kleine Aussparungen.

## Annahmen und Offenes
- Geprüft sind Stifte in der unteren Reihe. Filament-Werkzeuge mit Schlauch sind dort **nicht** gerechnet und nicht vorgesehen.
- Jeder Stift braucht am Platz eine Kappe gegen das Austrocknen. Gezeichnet ist dort nur das Silikonpad der oberen Reihe.
- K2 schaut 100 mm tiefer flacher auf das Bett. Ob das Bild für die Fehlererkennung noch reicht, ist nicht geprüft.
- Blechwerte sind überschlägig gerechnet, nicht mit einem genauen Modell.
- Ins CAD kommt die Reihe erst nach Hendriks Entscheidung.
