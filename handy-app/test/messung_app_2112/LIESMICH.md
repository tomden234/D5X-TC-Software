Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Handy-App 21.12.: Übersicht ohne Scrollen, Licht einzeln, Live-Daten

**Ergebnis:** Die Übersicht passt bei 412×915 ohne Scrollen, Pause/Stopp verdeckt nichts mehr, und alle abonnierten Live-Werte kommen im Median 0,15 s nach Klipper in der App an.

Gemessen in der Cloud-Simulation (Klipper-Sim + Moonraker + Twin klipper_view, Chrome ohne Grafikkarte), **nicht** auf Toms Laptop (Laptop nur 100-W-Netzteil).

![Übersicht vorher/nachher](uebersicht_vorher_nachher.png)

## Layout (412×915, `shots.py`)

| Seite | vorher Höhe | nachher Höhe | Scrollen |
|---|---|---|---|
| Übersicht | 972 px | 915 px | vorher ja, jetzt nein |
| Kamera | 915 | 915 | nein |
| Dateien | 915 | 915 | nein |
| Mehr | 1895 | 1895 | ja (Liste Licht, Not-Aus, Wartung, Einstellungen) |

Abstand Werkzeugzeile → Pause/Stopp nachher: Werkzeugzeile endet bei 740 px, Pause/Stopp beginnt bei 762 px (vorher lag die Leiste über der Werkzeugzeile).
Rechnung der Einsparung: Kamera 16:9 → 21:9 bei 336 px Breite = 189 → 144 px (−45), Temperaturkurve 90 → 56 px (−34), Kameraknöpfe einzeilig (−8), Prozentzahl 44 → 36 px (−8), Kartenabstände (−12). Tippflächen bleiben ≥ 44 px (Test `test_tippflaechen_mindestens_44px`).

## Live-Daten (`live.py`, 100 s während eines Drucks)

Methode: dasselbe Feld wird alle 0,1 s direkt bei Moonraker abgefragt und mit den WebSocket-Meldungen in der App verglichen. Im Lauf wurden Licht, Schicht, Meldung, Tempo, Pause und Weiter ausgelöst.

| Wert | Quelle | live | Verzögerung (Median) | Änderungen App/Klipper |
|---|---|---|---|---|
| Fortschritt | `virtual_sdcard.progress` | ja (Lauf davor: 21/21, 0,15 s; in diesem Lauf stand der Druck in Pause) | 0.15 s | 0/0 |
| Dateiposition | `virtual_sdcard.file_position` | ja | 0.15 s | 4/4 |
| Status | `print_stats.state` | ja | 0.15 s | 1/1 |
| Düse Ist | `extruder.temperature` | ja | 0.15 s | 330/330 |
| Düse Soll | `extruder.target` | ja | 0.15 s | 2/2 |
| Bett Ist | `heater_bed.temperature` | ja | 0.15 s | 305/305 |
| Werkzeug | `d5x_kinematics.tool` | ja | 0.15 s | 1/1 |
| Tempo | `gcode_move.speed_factor` | ja | 0.15 s | 1/1 |
| Schicht | `print_stats.info` | ja | 0.15 s | 1/1 |
| Druckdauer | `print_stats.print_duration` | ja | 0.15 s | 174/174 |
| Meldung | `display_status.message` | abonniert, Änderung nicht gemessen (Text war schon gesetzt) | – | 0/0 |
| Pause (Sofort-Weg) | `d5x_instant.hold` | abonniert, im Lauf nicht ausgelöst | – | 0/0 |
| Licht Kammer | `output_pin light_chamber.value` | ja | 0.15 s | 2/2 |

Befund nebenbei: „Weiter“ wirkt, braucht aber in der Sim 40 s bis „Drucken“ (Messung 21.12. 18:50: Pause → Düse auf 150 °C, nach 10 s „Weiter“ → M109 auf 220 °C ca. 25 s, Düse an der Station abstreifen ca. 14 s). In dieser Zeit zeigt die App weiter „Pause“ ohne Hinweis. Im ersten Messlauf (Druck mit langen Fahrten) dauerte es über 60 s.

Hinweise: „Restzeit“ braucht `estimated_time` in den Datei-Metadaten. „Schicht“ braucht `SET_PRINT_STATS_INFO` im G-Code (der Slicer schreibt das). `d5x_instant.hold` ändert sich nur beim Sofort-Halt über `/instant/hold`, nicht bei der normalen Pause.

## Licht

Ursache „Licht-Knopf tut nichts“: Klipper kannte `LICHT_UMSCHALTEN` nicht (`Unknown command:"LICHT_UMSCHALTEN"` im klippy.log). Jetzt: Makros `LICHT` und `LICHT_UMSCHALTEN` in `config/d5x/d5x_lights.cfg` (Klipper-PR), Twin versteht `LICHT KANAL=…` (Twin-PR), App schaltet Station, K1, K2, Kammer einzeln und gegen den angezeigten Stand.

## Fortschritt nach „Fortsetzen“ (21.12. abends, Tom: ja)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Ergebnis in einem Satz: Nach „Fortsetzen“ zeigt der Knopf jetzt Phase und Prozent mit Füllbalken (Düse heizt ist/soll, dann Reinigen), statt 35 s lang nur „Pause“.

![Fortsetzen](weiter_fortschritt.png)

Rechnung: Heizen zählt 0 bis 65 % nach (ist − start)/(soll − start), danach Reinigen 65 bis 95 % über 15 s (Station gemessen 14 s). 100 % = Drucker meldet wieder „druckt“, dann steht wieder „Pause“ da. Nach 180 s: „Fortsetzen dauert schon … s“.

Messung (Cloud-Simulation, nur Simulation; `weiter.py`, Werte `weiter_messung.json`): Pause 20 s, Düse fiel auf 175 °C; Fortsetzen 3 s 16 %, 13 s 54 %, 19 s Reinigen 66 %, 32 s 92 %, 35 s druckt. Auf echtem Drucker hängt die Dauer von der Abkühlung ab (Toms Laptop nur 100-W-Netzteil, für die App ohne Belang).
