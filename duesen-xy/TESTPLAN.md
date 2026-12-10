# Testplan Düsen-XY (Teil 3 und Inbetriebnahme)
| Nr | Wo | Schritt | Erwartung |
|---|---|---|---|
| 1 | Cloud/Laptop | `python3 -m pytest -q tests/test_duesen_xy.py tests/test_twin_duesen_xy.py` | alle grün |
| 2 | Klipper-VM (Simulator) | `[tools_calibrate]` mit Simulations-Pin laden, `NOZZLE_XY_CHECK CALIBRATE=1` | 8 Werkzeuge, Versätze gespeichert (`d5x_variables.cfg`) |
| 3 | VM | Versatz T3 in `d5x_variables.cfg` um 0,1 ändern, `NOZZLE_XY_CHECK T=3` | Status „korrigiert“, Wert zurückgesetzt |
| 4 | VM | um 0,3 ändern, Druck laufen lassen, `NOZZLE_XY_CHECK T=cur` | Pause + Meldung (ntfy), Wert bleibt |
| 5 | VM | 10 Werkzeugwechsel im Test-G-Code | genau eine Prüfung nach dem 10. |
| 6 | VM | `D5X_COLLISION TOWER=B` im Druck, dann RESUME | Pause; RESUME: G28, 8 Prüfungen, altes Werkzeug, zurück an die Stelle |
| 7 | Twin | Station sichtbar, Animation nach 10 Wechseln, Anzeige grün/gelb/rot | wie `EINBAU_TWIN.md` |
| 8 | Drucker | `TOOL_CALIBRATE_QUERY_PROBE` mit/ohne Berührung | offen/zu richtig |
| 9 | Drucker | 10× `NOZZLE_XY_CHECK T=cur` ohne Änderung | Streuung ≤ 0,02 mm (sonst Pin-Modul verbessern) |
| 10 | Drucker | Testdruck 8-Farben-Kreuz, Versatz mit Lupe/K-Kamera | Versatz < 0,05 mm |
| 11 | Drucker, Option E | T0 holen, `D5X_EDDY_CHECK MODE=calibrate`, dann je Werkzeug `D5X_EDDY_CHECK` | Unterschied Pin ↔ Spule je Werkzeug < 0,03 mm |
