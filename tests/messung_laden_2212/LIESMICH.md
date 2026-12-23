# Große Dateien im Twin laden (Issue 85, Paket R, 22.12.)

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

![vorher und nachher](vorher_nachher.png)

Gemessen in der Cloud (4 Kerne, Linux), nicht auf Toms Laptop. Die Datei ist erzeugt, aufgebaut wie die Maske
(209 MB, 8,24 Mio. Zeilen, 799 Schichten, 2708 Wechsel): 212 MB, 8,02 Mio. Zeilen, 799 Schichten, 2717 Wechsel.

| | vorher | nachher | Ziel |
|---|---|---|---|
| Datei angenommen | 5,1 s | 1,1 s | |
| Wiedergabe startet | 61,8 s | 16,1 s (3,8-mal so schnell) | 30,9 s |
| Prüfung fertig | 114,6 s | 29,7 s (3,9-mal so schnell) | 57,3 s |
| Spitzenspeicher | 6857 MB | 2499 MB (36 %) | 3429 MB |
| längste Wartezeit einer anderen Anfrage | 12,2 s | 1,1 s | |

- `datei_bauen.py gross.gcode 209`: Testdatei erzeugen.
- `server.py <repo> gross.gcode ausgabe.json`: ganzer Weg über den Server (Linux).
- `stufen.py <repo> gross.gcode [pruefen]`: Zeit und Speicher je Schritt.
- `vergleich.py gross.gcode ablauf-alt` und `ablauf-neu` (ebenso `pruefung-…`): Prüfsummen, müssen gleich sein.
- `bild.py`: das Vergleichsbild.

`duration_s` in den beiden JSON-Dateien weicht um Sekunden ab: Der Server würfelt die Toleranzen der Werkzeugwechsel
bei jedem Lauf neu, auch vorher. Ohne diese Zufallszeiten sind Ablauf und Prüfung bitgenau gleich.
