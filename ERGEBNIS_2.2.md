# ERGEBNIS 2.2 – Düsen-XY-Prüfung als Klipper-Station + Twin-Teil (F1–F5)
Stand 2026-12-09, Nacht-Teil 2. **Fertig bis auf CAD-Kollisionsprüfung der Stationslage und Test in VM/Twin (Teil 3).**

## Ergebnis
- **Station:** eine gemeinsame Station oben rechts an der Dockreihe, Pin x 225 / y −225 / Oberkante z 512, Spule (LDC1612) 30 mm davor. Erreichbarkeit nachgerechnet (Armwinkel 59°, Wagen ≤ 1232 mm). Pin-Modul abnehmbar (2 Zentrierstifte + 2 × M3 + JST-Stecker). Nichts unten. → `duesen-xy/STATION_SPEZIFIKATION.md`, `duesen-xy/Station_Skizze.png`
- **Klipper:** `NOZZLE_XY_CHECK` (T=cur | all | Liste, CALIBRATE=1), 4 Tastungen über `[tools_calibrate]` (klipper-toolchanger, GPL-3.0), Bewertung im neuen Modul `[d5x_duesen_xy]`: < 0,05 ok · 0,05–0,15 korrigieren + speichern · > 0,15 Pause + Meldung (+ `D5X_XY_ACCEPT`). Auslöser: jeder 10. Wechsel, Druckstart, Kollision (Treiber-Alarm CL57T → Pause; RESUME homet und prüft alle 8). → `klipper/d5x_duesen_xy.cfg`, `klipper/extras/d5x_duesen_xy.py`
- **Eddy-Spule (Option E):** Auswertung nach dem Prusa-Verfahren (2 Geschwindigkeiten × hin/zurück, Symmetrie-Korrelation, Mitte + Sensorverzögerung per kleinster Quadrate, Nachzentrieren) als eigene Python-Umsetzung `klipper/extras/d5x_eddy_xy.py` + Makro `D5X_EDDY_CHECK`. Mit synthetischen Signalen (250 Hz wie Klipper-LDC1612) Abweichung < 0,002 mm. Prusa-Firmware-Buddy: Quellcode GPL-3.0 (Grafiken CC BY-NC-SA, nicht genutzt) → Nutzung zulässig, eigenes Modul ebenfalls GPL-3.0.
- **Bestell-Entwurf** (nicht bestellt): `duesen-xy/BESTELLUNG_ENTWURF.md` (BIQU/BTT Eddy Duo ~29 USD netto + Normteile für das Pin-Modul).
- **Elektronik-Doku:** `duesen-xy/ELEKTRONIK_ERGAENZUNG.md` (Pin → PROBE PB7, Alarme → PG11–13, Eddy Duo über USB). Hinweis: v15-Belegung braucht 9 Endstop-Eingänge, Octopus Pro hat 8 DIAG → ein Signal umlegen.
- **Twin-Teil:** `twin-patch/` (JSON Station + `twin_duesen_xy.py` mit Animation der 5 Kontakte, simuliertem Versatz, Messwert-Anzeige grün/gelb/rot, `EINBAU_TWIN.md`). Kein Diff, weil der Twin-Code nachts nicht vorlag.
- **Testplan:** `duesen-xy/TESTPLAN.md`. Tests jetzt: 13 neue (Grenzwerte, Erst-Einmessen 8 Werkzeuge, ok/korrigiert/zu groß, 10-Wechsel-Zähler, Kollision → RESUME prüft alle, Eddy-Auswertung, Twin) – alle grün, gesamt 39/39.

## Annahmen
- Stationslage aus v15/fw18-Maßen, nicht im CAD geprüft; rechts statt links wegen K4.
- XY-Abweichung als Betrag √(dx²+dy²); Z wird gemessen und gezeigt, aber nicht automatisch korrigiert.
- Nach 10 Wechseln wird nur das gerade geholte Werkzeug geprüft (nicht alle 8), damit es schnell bleibt; bei Start die genutzten, nach Kollision alle.
- Kollision = Alarm-Ausgang der CL57T (Schleppfehler); danach immer neu referenzieren.
