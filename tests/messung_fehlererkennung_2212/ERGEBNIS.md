# Druckfehler per Kamera erkennen: was der Prüfstand zeigt (22./23.12.2026)

Paket F aus Issue 85. **Alles hier ist Simulation:** Der Twin rechnet die Bilder der Kamera K2, die Erkennung bekommt
dieselben Bilder wie im laufenden Phantom-Drucker. Es gab keine echte Kamera und keinen Druck am Gerät.

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

![guter Druck, gelöstes Teil, Spaghetti](bild.png)

## Kurz

| Forderung | Ergebnis |
|---|---|
| Teil löst sich und Spaghetti: mindestens 9 von 10 neuen Drucken pausieren binnen 10 Schichten | 534 von 539 (99,1 %) |
| höchstens 1 Fehlalarm auf 100 gute Drucke | 0 in 290 neuen Drucken nach der letzten Korrektur an den Fehlalarmen (davor 2 in 269) |
| Kamera oder Erkennung fällt aus: Warnung, Pause spätestens nach 3 Schichten | 45 von 45 pausiert, 43 nach höchstens 3 Schichten, 2 nach 4 (Schichten von nur 2 s) |

0 Fehler in n Drucken beweist mit 95 % Sicherheit nur eine Rate unter etwa 3/n.

## Fehlerdrucke (Nummern ab 9001, nicht zum Einstellen benutzt)

„drei“ sind drei Würfel wie im alten Prüfstand. „breit“ wechselt Zahl, Form, Größe (20 bis 55 mm), Lage, Farbe, Werkzeug,
zweite Farbe, Füllung und Licht. Verzug = Schichten vom Fehlerbeginn bis zur Pause.

| Art | Drucke | Pause binnen 10 Schichten | später | verpasst | Fehlalarm vor dem Fehler | Verzug Mitte | größter |
|---|---|---|---|---|---|---|---|
| Teil löst sich, „drei“ | 125 | 125 | 0 | 0 | 0 | 2 | 4 |
| Teil löst sich, „breit“ | 144 | 141 | 3 | 0 | 0 | 2 | 12 |
| Spaghetti, „drei“ | 145 | 145 | 0 | 0 | 0 | 1 | 2 |
| Spaghetti, „breit“ | 125 | 123 | 0 | 1 | 1 | 1 | 5 |

- Später als 10 Schichten: 9051, 9091 und 9145 (11 bis 12 Schichten).
- Verpasst: 9022, ein kleines Fadenknäuel in Braun auf der beigen Platte, dicht am Teil und zum großen Teil vom Kopf verdeckt.
- Zwei Fehlalarme in 269 guten Drucken dieser Reihe und einer in den Fehlerdrucken (9109, 9116): Der Umriss eines Teils war schlecht zu sehen,
  obwohl es stand. Ursache behoben (`f6cbb3e`), beide Drucke laufen jetzt ohne Alarm durch. Die Erkennung ist seitdem geändert,
  deshalb folgen zwei Reihen mit neuen Nummern.

## Gute Drucke nach der Korrektur (Nummern ab 10001)

| Form | gute Drucke | Fehlalarme |
|---|---|---|
| drei | 60 | 0 |
| breit | 180 | 0 |

## Schlussreihe mit dem endgültigen Stand (Nummern ab 13001)

„gross“ ist ein einzelnes Teil von 120 bis 290 mm.

| Form | gute Drucke | Fehlalarme |
|---|---|---|
| breit | 40 | 0 |
| gross | 10 | 0 |

| Art | Drucke | Pause binnen 10 Schichten | später | verpasst | Fehlalarm vor dem Fehler | Verzug Mitte | größter |
|---|---|---|---|---|---|---|---|
| Teil löst sich, „breit“ | 40 | 40 | 0 | 0 | 0 | 1 | 9 |
| Teil löst sich, „gross“ | 10 | 10 | 0 | 0 | 0 | 0 | 1 |
| Spaghetti, „breit“ | 40 | 40 | 0 | 0 | 0 | 1 | 2 |
| Spaghetti, „gross“ | 10 | 10 | 0 | 0 | 0 | 0 | 1 |

## Andere Fehler und Kameraausfälle (Nummern ab 11001, Form „breit“)

| Art | Drucke | Pause binnen 10 Schichten | später | verpasst | Fehlalarm vor dem Fehler | Verzug Mitte | größter |
|---|---|---|---|---|---|---|---|
| Kamera verdeckt | 15 | 15 | 0 | 0 | 0 | 3 | 4 |
| Licht aus oder zu hell | 15 | 15 | 0 | 0 | 0 | 3 | 4 |
| Bild eingefroren, vor der Korrektur | 15 | 15 | 0 | 0 | 0 | 3 | 7 |
| Bild eingefroren, danach (ab 12001) | 15 | 15 | 0 | 0 | 0 | 3 | 3 |
| Werkzeug verloren | 15 | 15 | 0 | 0 | 0 | 1 | 3 |
| erste Schicht haftet nicht | 15 | 14 | 0 | 1 | 0 | 1 | 8 |
| Fäden ziehen | 15 | 11 | 0 | 4 | 0 | 1 | 4 |
| Linse schmutzig | 6 | 0 | 0 | 6 | 0 | – | – |
| Ecke hebt sich | 6 | 0 | 0 | 6 | 0 | – | – |
| Düse verstopft | 6 | 0 | 0 | 6 | 0 | – | – |
| zu wenig Material | 6 | 0 | 0 | 6 | 0 | – | – |
| zu viel Material | 6 | 0 | 0 | 6 | 0 | – | – |
| Klumpen an der Düse | 6 | 0 | 0 | 6 | 0 | – | – |
| Filament gerissen | 6 | 0 | 0 | 6 | 0 | – | – |

Beim eingefrorenen Bild kam die Pause zuerst in 7 von 15 Drucken erst nach 7 Schichten, weil der Kopf bei jeder
Schicht an dieselbe Stelle zurückkommt. Behoben in `80102fe`, danach die neue Reihe ab 12001.

## Vergleich mit der alten Erkennung (`4510282`, Umriss und Farbe), gleiche Drucke ab 9001, „breit“

Nur 17 Drucke: Die alte Erkennung rechnet etwa 1,3 s je Bild, die neue etwa 0,1 s. Die Fehlalarme der alten stammen aus zwei Druckdateien
(9004 und 9007, „Filament, wo keins sein soll“).

| Erkennung, Art | Drucke | Pause binnen 10 Schichten | später | verpasst | Fehlalarm vor dem Fehler | Verzug Mitte | größter |
|---|---|---|---|---|---|---|---|
| alt, Teil löst sich | 5 | 4 | 0 | 0 | 1 | 1 | 4 |
| neu, Teil löst sich | 5 | 5 | 0 | 0 | 0 | 1 | 3 |
| alt, Spaghetti | 6 | 5 | 0 | 0 | 1 | 1 | 4 |
| neu, Spaghetti | 6 | 6 | 0 | 0 | 0 | 0 | 2 |

Gute Drucke mit Fehlalarm: alt 2 von 6, neu 0 von 6.

## Was nicht erkannt wird

- **Fehler direkt an der Düse und kleine Formfehler** (je 6 Drucke, 12 Schichten lang beobachtet, 0 erkannt)**:** Düse verstopft, zu wenig oder zu viel Material, Klumpen an der Düse,
  gerissenes Filament, hochgezogene Ecke. Ebenso Abstreifen misslungen (3 Drucke) und volle Abfallbox (1 Druck). K2 sieht davon in der Simulation fast nichts.
  Hier helfen vermutlich eher andere Fühler, zum Beispiel ein Filamentsensor (nicht untersucht).
- **Wenige dünne Fäden:** 4 von 15 Drucken mit Fadenziehen verpasst, dazu ein Fadenknäuel in Braun auf der beigen Platte.
- **Erste Schicht in Plattenfarbe:** 1 von 15 verpasst (beiges Filament auf beiger Platte).
- **Alles, was der Kopf dauernd verdeckt**, und alles hinter einem hohen Teil.
- **Teile, die fast die ganze Platte füllen:** Dann bleibt keine freie Platte zum Vergleichen. Die Erkennung meldet das und lässt den Druck laufen.
- **Schmutzige Linse:** kein eigener Alarm. Die Erkennung arbeitet weiter.
- **Übersprungene Teile** (EXCLUDE_OBJECT) werden nicht mehr beurteilt.
- **Start mitten im Druck:** Ohne Bild der leeren Platte gibt es keinen Vergleich. Dann pausiert der Wächter.

## Was vor dem echten Drucker noch fehlt

1. Kamera einmessen (Lage und Verzeichnung). Der Twin kennt seine Kamera genau, eine echte weicht ab.
2. Zeitstempel je Bild, damit die Kopfstellung zum Bild passt.
3. Gute Drucke aufnehmen und auf Fehlalarme prüfen, bevor die Erkennung pausieren darf. Rauschen, 1 px Wackeln und ein
   weicher Schatten sind nur nachgestellt (88 aufgenommene gute Drucke, 0 Fehlalarme).

## Nachmachen

    D5X_SOLLBILD=1                      # Erkennung im Phantom-Drucker einschalten (sonst aus), Kamera: D5X_SOLLBILD_CAM=K2
    python tools/sollbild_reihe.py ordner --formen breit --start 9001 --n 20 --arten gut,part_detach,spaghetti

Die CAD-Netze müssen umgewandelt sein (`D5X_TWIN_CACHE`), sonst zeichnet der Twin keinen Kopf. Eine Reihe setzt dort fort, wo sie aufgehört hat.
Die Einzelergebnisse stehen in `ergebnisse.jsonl`. Zum Einstellen benutzt und deshalb nicht für Abnahmen:
101–108, 201–204, 301–312, 401–500, 5001–5012, 6001–6005, 7001–7012, 8001–8010, 9022, 9109, 9116.
