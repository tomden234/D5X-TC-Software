# ERGEBNIS 1.5 – Toolwechsel-Anzeige Slicer + Twin (DTC (5X))
Stand 09.12.2026.

**Slicer (Modul `ToolEvents`):** Ereignisliste aus dem G-Code: Werkzeugwechsel, Selbsttest, Wipe/Purge, Kalibrierung, Einziehen/Zurückziehen, Düsen-XY-Prüfung, Pause/Park, je mit Zeile, Schicht, Zeit (M73), Dauer, Position (für den 3D-Marker) und Farbe; Zusammenfassung mit Zeitanteil; JSON `d5x.tool_events` für Twin/Druckerzentrale. Was die Firmware von selbst macht (XY-Prüfung alle 10 Wechsel), ist als „vorhergesagt“ markiert. **Offen (Laptop):** Zeitleiste/Marker in der Vorschau einbauen (`ZWECK_DUESEN.md`).

**Twin (`d5x_soak/timeline.py`):**
- Echte Bewegung der **Düsen-XY-Prüfung** am Pin (Station aus der Cloud 2.2: x 225 / y −225 / z 512): Anfahrt, 5 Kontakte (Z, +X, −X, +Y, −Y), Bewerten, zurück. Automatisch nach jedem **10. Wechsel** mit dem gerade geholten Werkzeug, vor dem Wischen; außerdem bei `NOZZLE_XY_CHECK T=cur|all|0,3` und `D5X_EDDY_CHECK` im G-Code (zählt dann neu). `CALIBRATE=1` ist kein Druckschritt.
- **Pause / M600 / M601 / D5X_PAUSE_PARK** im G-Code: anheben, vorn parken (Y 150 wie `end_park_y`), warten (Twin 5 s, echt bis RESUME), dann „Zurück zum Druckteil“.
- Bewegung bleibt in den Wagengrenzen (geprüft). Tests `tests/test_xy_pause.py`: **6 grün**; `test_timeline.py` grün.
- Noch offen aus `twin-patch/EINBAU_TWIN.md`: Station als Körper in der 3D-Szene zeigen, Pin blinkt bei Kontakt, Messwert-Anzeige.
