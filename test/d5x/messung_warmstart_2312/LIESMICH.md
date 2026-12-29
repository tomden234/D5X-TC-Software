# Erst warm werden, dann messen: Messung in der Simulation

Belegung: T0 0,25 · T1 bis T6 0,5 · T7 1,0 mm, der Stift hat keine T-Nummer (Tom 25.12.2026)

**Alles hier ist simuliert, der Wärmeweg ist gerechnet** (`werkzeuge/toleranz-v24` auf `main`). Am Drucker ist nichts gemessen.

![Höhe beim Aufwärmen](warmstart.png)

| Fall | Kammer | erste Schicht nach | Ergebnis |
|---|---|---|---|
| ASA, voller Wärmeweg wie gerechnet | 50 °C | 83 min | Höhe ruhig (0,019 mm in 15 min), Druck fertig |
| ASA, Werte der `printer_sim.cfg` (60 % Wärmeweg) | 50 °C | 68 min | Höhe ruhig, Druck fertig |
| ASA auf dem Stand vorher | 50 °C | 1,4 min | druckt sofort, Kammer erst 46 °C |
| ASA mit `CHAMBER_WAIT=0` | 50 °C | 1,4 min | wartet nicht |
| PLA, vorher und nachher | 0 | 1,4 min | wartet nicht |
| Prusament PLA | 20 °C | 1,4 min | wartet nicht |
| Zeitgrenze Höhe (auf 30 min gestellt) | 50 °C | 32 min | druckt mit Warnung: noch 0,075 mm in 15 min |
| Kammer schafft nur 46 °C | 50 °C | 106 min | nach 90 min Warnung, geht weiter |
| Kammer schafft nur 40 °C | 50 °C | kein Druck | nach 90 min Abbruch, Heizungen aus |
| Pause beim Warten | 50 °C | 68 min | Kopf parkt sofort, danach geht das Warten weiter |
| Stopp beim Warten | 50 °C | kein Druck | endet sofort |
| „Alles überspringen“ beim Warten | 50 °C | 8 min | endet sofort, Druck fertig |

Die simulierte Kammer heizt mit 0,3 K/s viel schneller als eine echte. Die Zeit zum Aufheizen kommt am Drucker dazu.

- `lauf.py`: alle Fälle, schreibt `ergebnis.json`. Umgebung wie in `../messung_weiterdrucken_2212/`.
- `bild.py`: das Bild.
