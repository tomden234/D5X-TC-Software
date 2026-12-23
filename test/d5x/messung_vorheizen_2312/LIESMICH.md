# M104/M109 mit Werkzeugnummer (23.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

**Simuliert** (Kalico mit zwei virtuellen Platinen, `dry_run` aus, Zeitfaktor 20), nicht am Drucker gemessen.
Aufruf: `python vorheizen_sim.py HOME_DER_SIM 20`. Rohwerte: `vorher.json`, `nachher.json`.

Der Kopf hat eine Heizung (`[extruder]`) für das Werkzeug, das er gerade trägt. Der Slicer schreibt aber `M104 S240 T2`,
während noch T0 druckt. T0 soll 210 °C haben, T2 240 °C.

| Zeile in der Datei | am Kopf | richtig | vorher | nachher |
|---|---|---|---|---|
| `M104 S240 T2` (vorheizen) | T0 | 210 | Druck bricht ab: "Extruder not configured" | 210 |
| `T2` und Station mit `TEMP=240` | T2 | 240 | 240 | 240 |
| `M104 S205 T0` | T2 | 240 | **205** | 240 |
| `M104 S245 T2` | T2 | 245 | nicht erreicht | 245 |
| `M109 S240 T2` | T2 | 240 | nicht erreicht | 240 |
| `M104 S238` (ohne T) | T2 | 238 | 238 | 238 |
| `M109 S205 T0` | T2 | 238 | **205** | 238 |
| `T0` und Station mit `TEMP=210` | T0 | 210 | 210 | 210 |

Die Werte nach dem Abbruch stammen aus einem zweiten Druck ohne die M104/M109 mit T2.
