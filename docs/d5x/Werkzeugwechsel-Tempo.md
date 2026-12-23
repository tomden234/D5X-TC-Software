# Werkzeugwechsel: Tempo

## Der Schalter
`variable_lift_speed` in `[gcode_macro _TOOLCHANGE]` (`config/d5x/d5x_macros.cfg`), in mm/s.

| Wo | Wert | Warum |
| --- | --- | --- |
| echter Drucker | 50 (wie bisher) | Motoren noch nicht getestet |
| Simulation (`deploy/d5x/config/printer_sim.cfg`) | 200 | Höchstwert `max_z_velocity` |

Er gilt nur für die langen senkrechten Wege: hoch zu den Docks, an der Station bis zur Freihöhe hinunter und nach
dem Wischen wieder hinauf. Unverändert: die letzten 26 mm ins Dock (20 mm/s), Wischen, Spülen, alle Positionen und
Prüfungen. Ein gekipptes Bett wird weiter mit `park_speed` ausgerichtet.

Freihöhe = höchstes gedrucktes Teil + 10 mm, mindestens 80 mm. Ohne laufenden Druck (Leerlauf, Pause, Abbruch,
Neustart, Stromausfall) kommt der Kopf erst über der Station nach unten.

## Gemessen in der Simulation (1×, 15 mm³ Spülen, Mittel aus 6 Wechseln im laufenden Druck)
| Stand | Düse schon warm | Düse 65 K kälter |
| --- | --- | --- |
| vorher | 34,1 s | |
| nur Hochfahren 200 | 26,9 s | 38,6 s |
| Hochfahren 200 und schnelle Station | 25,0 s | 30,8 s |
| echter Drucker (50), neue Station | 34,1 s | |

Die Düse heizt jetzt schon auf dem Weg zur Station und gewartet wird erst dort. Das gilt auch am echten Drucker.
Wie lange INDX dort wirklich heizt, ist unbekannt (Simulation: 7 K/s angenommen).

## Am echten Drucker testen
Erst nach Inbetriebnahme von Motoren, Bremsen, Referenzfahrt und Dock-Positionen (alle Wechsel mit 50 fehlerfrei).
Bett leer, Hand am Not-Aus, Not-Halt vorher einmal geprüft.

1. `G28`, direkt danach `GET_POSITION` und die Zeile `mcu:` notieren.
2. Tempo nur für diese Sitzung erhöhen: `SET_GCODE_VARIABLE MACRO=_TOOLCHANGE VARIABLE=lift_speed VALUE=80`
3. Jedes Dock einmal holen und ablegen (`T0`, `T1`, `T2`, `T3`, `T5`, `T6`, `T7`, `T8`, `T9`, `T0`). Zusehen und zuhören.
4. `G28`, `GET_POSITION`, mit Schritt 1 vergleichen.
5. Nur wenn alles gleich ist, mit 120, dann 160, dann 200 wiederholen.
6. Zum Schluss 50 Wechsel bei 200 am Stück, dann wieder Schritt 4.
7. Erst dann `variable_lift_speed: 200` in die Konfiguration eintragen.

Sofort abbrechen (Not-Aus) und beim letzten guten Wert bleiben, wenn: ein Treiber Alarm meldet, ein Motor pfeift oder
rattert, eine Position in Schritt 4 um mehr als einen Vollschritt abweicht, oder ein Kopf nicht sauber im Dock sitzt.

## Nicht geändert
- Verweilzeit im Dock (0,5 s je Ablegen und Holen) und die letzten 26 mm: erst am echten INDX-Kopf beurteilbar.
- Schräg statt erst hoch, dann seitlich: spart wenig und ändert den Weg.
- Weg zur Station in der Höhe mit 150 mm/s (zu den Docks: 300).
- Reihenfolge der Wechsel im Slicer: eigenes Paket.
- Vorheizen im Dock geht bei INDX nicht: die Heizung sitzt im Kopf, die abgelegte Düse ist kalt.
