# Warmstart: erst warm werden, dann messen

Eine warme Kammer dehnt die Türme. Die Düse steigt dadurch in ein bis zwei Stunden um 0,3 bis 0,4 mm (gerechnet für v24). Wer sofort nach dem Aufheizen druckt, dem löst sich die erste Schicht. `PRINT_START` wartet deshalb bei Material mit warmer Kammer (ab 40 °C, also ASA, ABS, PC und PA-CF):

1. auf die Kammer (`DX_WARM_KAMMER`),
2. auf das Bett wie bisher,
3. auf eine ruhige Höhe (`DX_WARM_HOEHE`): Die Düse wird gewischt, steht auf 150 °C und tippt alle 3 Minuten in der Bettmitte an. Ruhig heißt: Alle Höhen der letzten 15 Minuten liegen weniger als 0,02 mm auseinander.

Erst danach heizt die Düse auf, und Bett-Höhe und Bettnetz werden gemessen wie bisher. PLA und PETG warten nicht (Prusament PETG hat 35 °C).

## Warum 15 Minuten und nicht zwei Messungen hintereinander

Die Höhe ändert sich langsam, höchstens 0,04 mm in 3 Minuten. Nach wenigen Minuten steht sie sogar kurz still, weil die Arme die Düse senken und die Türme sie heben. Zwei gleiche Messungen hintereinander kommen dort vor, obwohl noch 0,35 mm fehlen. Über 15 Minuten kam das in 12 gerechneten Aufheizkurven (Kammer 40, 50 und 55 °C, Luft unterschiedlich schnell warm) nie vor. Nach dem Start bewegt sich die Düse dann noch um höchstens 0,05 mm, verteilt auf die nächsten Stunden.

## Zeitgrenzen

| Grenze | Wert | Danach |
|---|---|---|
| Kammer | 90 min | Fehlen höchstens 5 °C, geht es mit einer Warnung weiter. Fehlt mehr, bricht der Druck ab und alle Heizungen gehen aus. |
| Höhe | 120 min | Der Druck beginnt mit einer Warnung, die die letzte Änderung nennt. |

Gerechnet dauert das Warten auf die Höhe aus dem kalten Zustand 45 bis 100 Minuten, bei einem schon durchgewärmten Drucker 15 Minuten.

## Einstellen

Alle Werte stehen in `config/d5x/d5x_warmstart.cfg`. `CHAMBER_WAIT=0` in der Zeile `PRINT_START` schaltet beides für einen Druck ab. Beide Befehle laufen nur vor dem Druck, nie mittendrin. Stopp, Pause und „Alles überspringen“ wirken auch beim Warten. App und Slicer lesen den Stand aus `printer.d5x_warmstart`.

## Am echten Drucker beachten

- **Bett über Maschinen-Z 0:** Klipper tastet und druckt nicht unter Z 0. Steigt die Düse um 0,4 mm, liegt ein kalt auf Z 0 eingestelltes Bett darunter, und der Start bricht ab. Bei der Einrichtung `position_endstop` aller drei Türme so wählen, dass das kalte Bett bei mindestens Z 0,5 liegt.
- **Werte prüfen:** Alle Zeiten sind gerechnet, nicht gemessen. Nach den ersten warmen Drucken anpassen.
- **Bettmitte:** Der Kopf tippt bis zu 40-mal auf dieselbe Stelle.

Simulation und Messwerte: `test/d5x/messung_warmstart_2312/LIESMICH.md`.
