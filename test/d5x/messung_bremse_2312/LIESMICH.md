# G28: erst Motoren an, dann Bremsen auf

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm

**Simuliert, nicht am Drucker probiert.** Gemessen ist, wann Klipper die drei Treiber und die Bremsen schaltet.

| | Vorher | Nachher |
|---|---|---|
| Motoren an, bezogen auf „Bremse auf“ | 0,41 s danach | 0,20 s davor |
| Zeit ohne Halt, wenn die Bremse 0,15 s zum Lösen braucht | 0,26 s | keine |
| Rechnung: freier Fall in dieser Zeit (½ · 9,81 m/s² · t²) | bis 320 mm | 0 mm |

Der freie Fall ist die Obergrenze. Reibung in Führungen und Motoren bremst den Kopf, wie stark, ist nicht gemessen. Für ein Teil unter der Düse reichen schon wenige Zehntel Millimeter.

Fehlt einer der drei Motoren in der Konfiguration, bricht `G28` jetzt mit einer Meldung ab und die Bremsen bleiben zu.

Die 0,2 s Haltezeit (`variable_haltezeit_ms` in `d5x_bremse.cfg`) sind eine Annahme. Beim ersten Einrichten prüfen: Kopf stützen, `G28` senden und beobachten, ob er absackt.

Wiederholen: `python messen.py vorher <alte d5x_bremse.cfg>` und `python messen.py nachher`. Die Simulation braucht `SIM_BASIS` wie in `messung_weiterdrucken_2212`.
