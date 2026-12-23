# Zuschauer-Seite (Issue 147, Punkt 22), 23.12.2026, nur Simulation

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Klipper-Simulation, echtes Moonraker, echter Wächterdienst (`dtc_watch.py`), nginx und Browser. Der öffentliche Link war nie an.

| Geprüft | Ergebnis |
|---|---|
| Seite auf dem Handy | Kammerbild (Testbild), Prozent, Restzeit und Fertig-Uhrzeit |
| 25 fremde Adressen (Moonraker, Oberfläche, Wächterdienst, Dateien) | alle 404 |
| POST, PUT, DELETE und 6 weitere Arten | alle 405 |
| Was Moonraker davon bekommt | nur die drei festen Lesefragen der Seite |
| Öffentlicher Eingang ohne Link | antwortet auf nichts |
| Nach 24 Stunden (Uhr im Test vorgestellt) | Code sofort ungültig, Funnel wird ausgeschaltet |
| Port 443 schon öffentlich | Link lässt sich nicht einschalten, Karte warnt |

`karte_link.png` zeigt erfundene Adressen.

Nicht geprüft: das echte Tailscale. Der Ablauf ist nach dessen Anleitung gebaut (https://tailscale.com/kb/1311/tailscale-funnel) und
mit einem nachgebauten `tailscale` getestet.

Wiederholen: `pytest test/d5x/test_zuschauer.py` und `python lauf.py` (rund 1 min, Umgebung wie `messung_nacht_2312`).
