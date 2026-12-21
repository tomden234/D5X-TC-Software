Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Sim-Heizmodell, Messung 21.12.2026 (nur Simulation)

Cloud-Nachbau der Klipper-Simulation (Kalico 657874c, Sim-MCU aus deploy/d5x/sim, rig_octopus.txt `heater 3 0 420 40`),
PID der Düse unverändert 22.2 / 1.08 / 114. Gemessen über Moonraker, `M104 S220` + `M140 S60`, M109 gilt als fertig wie
in Kalico (|Soll − Ist| < 1 K, Steigung < 0,1).

| Lauf | Datei | M109 S220 | M190 S60 | Max Düse |
|---|---|---|---|---|
| Echtzeit 1× | m109_aus.json | 108 s | 125 s | ±0,5 K um Ziel |
| vorher, Zeitraffer fest 2× | m109_f2.json | 217 s | 220 s | 225,3 °C |
| vorher, Zeitraffer fest 5× | vorher_5x.json | nie (150 s Messung) | – | 215,7–223,9 °C |
| vorher, Twin-Stufenregler 20/6/2 | m109_alt.json | 100 s | 102 s | 224,0 °C |
| **nachher, 5×** | m109_neu5.json | **31 s** | **34 s** | **220,3 °C** |
| nachher, 20× | m109_neu20.json | 88 s | 88 s | 222,0 °C |

Bild: heizmodell_vorher_nachher.png (Erzeuger diagramm.py). Messskripte m109.py, trace.py.

Ursache in einfachen Worten: Der Zeitraffer hat die ganze Heizung 5× schneller gemacht, auch kurz vor dem Ziel. Der
PID-Regler ist auf die echte, träge Heizung eingestellt; bei einer 5× flinkeren Heizung regelt er zu spät nach und die
Düse pendelt um das Ziel. M109 wartet auf „ruhig innerhalb 1 K“ und wird darum nie fertig, der Druck startet nicht.
Neu: Zeitraffer nur, solange die Heizung weit von ihrem Gleichgewicht entfernt ist (Abstand > 25 K voll ab 75 K),
beurteilt mit der über 4 s gemittelten Leistung. Nahe am Ziel läuft die Heizung in Echtzeit, wie an der Maschine.

Werte am echten Drucker ändern sich nicht. Toms Laptop nur 100-W-Netzteil: Zeiten hier sind aus der Cloud-Sim.
