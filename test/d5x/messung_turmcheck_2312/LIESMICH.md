# Turm-Check vor dem Druck: Messung in der Simulation

Belegung: T0 0,25 · T1 bis T6 0,5 · T7 1,0 mm, der Stift hat keine T-Nummer (Tom 25.12.2026)

**Alles hier ist simuliert oder gerechnet.** Am Drucker ist nichts gemessen. Die Simulation läuft mit den Maßen von v23.

![Muster je Turm](muster_v24.png)

Je Fall mehrere Drucke hintereinander mit derselben Druckdatei. Der erste speichert die Höhen.

| Fall | Endschalter verstellt | Ergebnis | Druck |
|---|---|---|---|
| `turm_a` | A 0,2 mm zu hoch, danach wieder richtig | Turm A, 0,2 mm nach oben, danach gut | fertig |
| `turm_b` | B 0,2 mm zu hoch, danach wieder richtig | Turm B, 0,2 mm nach oben, danach gut | fertig |
| `turm_c` | C 0,2 mm zu hoch, danach wieder richtig | Turm C, 0,2 mm nach oben, danach gut | fertig |
| `turm_a_nach_unten` | A 0,2 mm zu tief | Turm A, 0,2 mm nach unten | fertig |
| `warm_turm_b` | B 0,2 mm zu hoch, Kammer 50 °C, Vergleich vom kalten Drucker | Turm B, 0,2 mm nach oben | fertig |
| `gut` | nichts, zuletzt mit Kammer 50 °C | gut | fertig |
| `neu_eingestellt` | A 0,2 mm, danach `DX_TURM_CHECK NEU=1` | gut | fertig |
| `zu_viel` | C 0,6 mm zu hoch | Turm C, 0,6 mm nach oben | bricht vor der ersten Schicht ab |

Der Check dauert 11 bis 13 Sekunden, der Kopf fährt dabei mit 100 mm/s. Mit gespeichertem Bettnetz wird es nach einem Alarm neu gemessen.

- `lauf.py`: alle Fälle, schreibt `ergebnis.json`. Umgebung wie in `../messung_weiterdrucken_2212/`.
- `muster.py`: Muster für v24 und wie oft der Check falsch liegt, schreibt `muster.json`. Braucht `werkzeuge/toleranz-v24` vom Zweig `main`.
- `bild.py`: das Bild.
