# ACE 2 Pro und Filament-Ende: Druck in der Klipper-Simulation (22.12.)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.
ACE 1 Fach 1–4 = T0–T3, ACE 2 Fach 1–4 = T6–T9.

**Alles simuliert:** echtes Klipper mit den virtuellen Boards aus `deploy/d5x/sim`, 20-fache Zeit, zwei nachgebildete ACE,
die dieselben Bytes sprechen wie das Gerät. Kein echter Drucker, keine echte ACE.

| Fall | vorher (`klipper` 6aef6b5) | jetzt |
|---|---|---|
| Filament-Ende mitten im Druck, T0–T3 und T6–T9 je einmal | wird nicht bemerkt | 8 von 8: Pause, Meldung mit Werkzeug, ACE und Fach; Weiter erst mit neuem Filament; Druck fertig |
| Fach eines anderen Werkzeugs leer | wird nicht bemerkt | Meldung, Druck läuft weiter; Pause erst vor dem Wechsel auf dieses Werkzeug |
| Ersatzkopf mit gleichem Material, gleicher Farbe und Düse | gibt es nicht | T6 druckt für T3 weiter, auch in den nächsten Schichten |
| Wechsel auf den Ersatzkopf bricht ab | gibt es nicht | Pause; Weiter fährt an die alte Stelle zurück |
| Fach schon vor dem Druck leer | Druck startet | Druck startet nicht, es wird nichts geheizt |
| Filament klemmt / ACE antwortet nicht | wird nicht bemerkt | Pause mit Grund |

Beim Drucken wurde geprüft, ob die Düse auf der Kontur steht: größte Abweichung 0,0 mm in allen Fällen (`ergebnis.txt`).

Nachmachen: Simulation starten, dann `python ace_druck.py <klippy.sock> <gcodes-Ordner> ende`.

Nicht geprüft: Restlänge im Schlauch, Einzug der neuen Spule bis zur Düse, Antwortzeiten der echten ACE.
