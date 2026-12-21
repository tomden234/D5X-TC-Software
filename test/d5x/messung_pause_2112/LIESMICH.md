# Pause parkt auch in der Vorbereitung (21.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Gemessen in der Cloud-Simulation (Klipper-Sim, Linux-MCUs, kein echter Drucker),
Druck `DTC_Test_Benchy_3Lagen.gcode`, Pause über den Webhook `d5x/hold` (wie Twin und Handy-App).

- `e2e.py`: Fall A (Pause in der Kalibrierfahrt) und Fall B (Pause in M109), Ausgabe `e2e.out`, Verlauf `e2e_log.json`.
- `e2e_b.py`: nur Fall B mit 240 s Nachlauf, `e2e_b.out`, `e2e_b_log.json`.
- `pause_parken_vorher_nachher.png`: Weg und Düsentemperatur.

Vorher: Pause in PRINT_START hielt den Kopf nur an der Stelle fest, Düse blieb auf Soll.
Nachher: erst hoch (+20 mm, mindestens z 150, höchstens z 480), dann X0 Y150; Düse 150 °C,
nach 10 min aus (bestehender Pause-Teil). Weiter: über die alte Stelle auf Parkhöhe, dann runter.

Ablauf Fall A: Druck bei z 100, Fahrten, die schon in der Warteschlange lagen, laufen zu Ende
(bis z 10), dann 150 hoch und nach hinten. Weiter: zurück über (194 / 80) und runter, Job läuft weiter.
Fall B: Düse 220 → 150 °C, Kopf parkt. Nach Weiter Soll wieder 220 °C; der Kopf bleibt geparkt,
bis M109 fertig ist (Sim ca. 125 s), dann über (0 / 0) auf z 150, runter, Druck läuft.
