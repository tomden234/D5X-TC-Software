# ERGEBNIS Teil 2 – Abgleich Cloud-Ergebnisse (2.1–2.5) mit STAND (DTC (5X))
Stand 09.12.2026. Die Cloud hat 2.1–2.5 schon erledigt (`ERGEBNIS_2.1.md` … `2.5.md`), ohne `STAND/klipper-konzept/` zu sehen.
Hier wurde verglichen und nur ergänzt, nichts neu gemacht.

## Ergebnis des Vergleichs
- `STAND/klipper-konzept` ist der Entwurf vom 05.12. (Platzhalter-Pins, ein Bondtech-Board, Tap-Sonde). Die Cloud-Dateien bauen auf
  den neueren Entscheidungen (Octopus Pro, Kalico `[indx]`, CAD_AUSWAHL D4, kein Bett-Taster) und **ersetzen** ihn.
  `STAND/d5x_machine.json` ist identisch mit dem Twin-Snapshot.
- Was im STAND stand und in der Cloud fehlte, ist jetzt nachgetragen:

| STAND (05.12.) | Neu / angepasst | Datei |
|---|---|---|
| `LICHT` (ein Kanal) | `LICHT KANAL=alle\|dock\|ring\|decke WERT=` (3 Kanäle aus elek15) + `LICHT_UMSCHALTEN` (App, Touch) | `klipper/d5x_bedienung.cfg` |
| `D5X_NOTAUS` | übernommen (M112, ersetzt keinen Hardware-Not-Aus) | `klipper/d5x_bedienung.cfg` |
| `[filament_switch_sensor kopf0]` → `D5X_RUNOUT` | neuer Befehl `D5X_RUNOUT HEAD=/TOOL= [CLEAR=1]` im ACE-Modul: gleicher Weg wie „Fach leer“ (Ersatzkopf, sonst Pause + Park + nach 2 min aus). Sensor-Vorlage auskommentiert, Pin offen. | `klipper/extras/d5x_ace.py`, `d5x_bedienung.cfg` |
| `[temperature_fan silica_luefter]` | als Vorlage (kein Ausgang im E-Plan belegt) | `klipper/d5x_bedienung.cfg` |
| `moonraker.conf` (Server, Anmeldung, Notifier) | zusammengeführt: STAND-Basis + `d5x_komfort` + Webcams K1–K4 + CORS für die Android-App; Notifier aus, sonst doppelte Meldungen | `klipper/moonraker.conf`, `moonraker_webcams.conf`, `crowsnest.conf` |
| `D5X_PARK`, `D5X_PAUSE_PARK`, `d5x_cooldown`, `RESUME` | in der Cloud schon besser (`d5x_pause.cfg`: Düse **und** Bett nach 2 min aus, Sperre bei leerem Fach) → STAND-Fassung entfällt | – |
| `T0`–`T7`, `D5X_TOOLCHANGE` (Platzhalter) | Cloud `d5x_werkzeug.cfg` ersetzt | – |

- Hinweis Licht: der Twin nennt die Kanäle `light_station/…` (Szenen), die Cloud-`printer.cfg` `licht_dock/ring/decke`. Im Phantom-Drucker
  schaltet `LICHT`/`LICHT_UMSCHALTEN` deshalb die Szene „normal“/„aus“. Namen beim Aufbau angleichen (Annahme).
- Twin-Teil 2.2 ist eingebaut (siehe ERGEBNIS_1_5).

## Tests
`python -m pytest -q tests` im Ordner `ergebnisse/` (Klipper-Simulator der Cloud): **65 passed** (vorher 62; neu: Kopfsensor-Runout mit/ohne Ersatzkopf, LICHT/NOT-AUS).
Änderungen als Patch: `patches/teil2_abgleich_STAND_2026-12-09.patch`.
