# Stromzähler (Issue 147, Punkt 21), 23.12.2026, ohne echtes Gerät

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Klipper-Simulation, echtes Moonraker, Oberfläche im Browser und eine nachgebaute Shelly Plug M Gen3 (`steckdose.py`, nach der
Beschreibung des Herstellers, mit Passwort).

| Geprüft | Ergebnis |
|---|---|
| kWh eines Drucks | Steckdose 11,5 Wh, gespeichert 11,4 Wh, auch über einen Neustart von Moonraker mitten im Druck |
| Taste an der Steckdose im Druck | bleibt an, Druck läuft weiter |
| Schaltbefehle an die Steckdose | keiner |
| 2612 W | keine Warnung |
| 2900 W | Warnung in der Oberfläche |
| Not-Aus mitten im zweiten Druck | Druck ist abgeschlossen, der Zähler hört auf |
| Steckdose fällt weg | wird gemeldet, Druck unberührt |

Nicht geprüft: das echte Gerät, seine Messgenauigkeit, ob es den Einschaltstrom des Netzteils (70 A) auf Dauer verträgt.

Wiederholen: `pytest test/d5x/test_strom.py` und `python lauf.py` (rund 1 min, Umgebung wie `messung_nacht_2312`).
