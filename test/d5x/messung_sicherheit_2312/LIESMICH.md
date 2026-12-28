# Sicherheitstest (Issue 147, Punkt 13), 23.12.2026, nur Simulation

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

**Kein echter Drucker, kein echter Messwert.** Geprüft ist, ob Ablauf und Messung stimmen, nicht ob der Drucker sicher ist.

| Fall | in der Simulation eingestellt | gemessen |
|---|---|---|
| Abschalten (M84), Bremse 150 ms | 0 mm | 0,0 mm |
| Abschalten (M84), Bremse 300 ms | 12,3 mm | 12,2 mm |
| Not-Stopp, Bremse 50 ms | 12,3 mm | 12,3 mm |
| Not-Stopp, Bremse 150 ms | 110,4 mm | 110,4 mm |
| roter Knopf (Motoren und Bremsen stromlos), 150 ms | 110,4 mm | 110,4 mm |
| Stromausfall (DC-OK weg, danach alles hart beendet), 150 ms | 110,4 mm | 110,4 mm |
| Kopf nach dem Merken noch bewegt | ungültig | als ungültig gemeldet |
| Fühler ab, Bett / Düse | muss anhalten | nach 0,9 / 0,8 s |
| Grenze 50 °C, Bett / Düse | muss anhalten | bei 50,2 / 53,0 °C |
| Gegenprobe: Schutz der Platine aus, Fühler ab | muss durchfallen | durchgefallen, Heizung aus |

- Der Kopf fällt in der Simulation frei, ohne Reibung. Die 150 ms sind eine Annahme, der echte Wert kommt erst aus diesem Test am Drucker.
- Beim normalen Abschalten hat die Bremse 250 ms Zeit (150 ms aus `d5x_bremse.cfg`, 100 ms von Klipper). Erst darüber sackt der Kopf ab.
- Am Drucker rastet ein Motor beim Einschalten auf den nächsten Vollschritt ein: bis etwa 0,7 mm Unsicherheit.
- Heiztests: hier schaltet wirklich der Schutz der Platine ab („ADC out of range“), nicht die Simulation.

Wiederholen: `python messen.py` (alle Fälle, etwa 80 s) und `python app.py` (alle 7 Tests im Browser, etwa 160 s, legt Bilder und Blatt nach `bilder/`). Umgebung wie `messung_weiterdrucken_2212`. `BERECHNET=1` nimmt die gerechneten Temperaturen der Laptop-Simulation.
