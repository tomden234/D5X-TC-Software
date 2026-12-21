# Abbruch aus Slicer/Mainsail in der Vorbereitung (21.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Cloud-Simulation (Kalico + Sim-MCUs, Moonraker), Druck DTC_Test_Benchy_3Lagen.gcode. `abbruch_klipper.py m109 m190`
startet den Druck, wartet bis die Düse (M109) bzw. das Bett (M190) heizt und bricht über `POST /printer/print/cancel` ab
(so wie Slicer und Mainsail). Vorher: 140 s / 144 s, Moonraker antwortete 120 s lang nicht. Nachher: 0,01 s / 0,26 s.
Befund dazu: In der Simulation pendelt die Düse um 222 °C bei Soll 220 °C, M109 wartet auf ±1 °C und kommt so
teils minutenlang nicht zur Ruhe. Der Abbruch hing dahinter.
