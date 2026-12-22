# ACE-Anbindung DTC (5X) – Stand 2026-12-09 (Nacht-Teil 2, Aufgabe 2.1)

Neu geschrieben in der Cloud. Die Fassung im Laptop-Ordner `03_Klipper-Elektronik/klipper-konzept/ACE_ANBINDUNG.md` war hier nicht lesbar: beim Einspielen beide zusammenführen (diese Fassung gilt für Treiber, Runout und Meldungen).

## Hardware
- 2 × Anycubic ACE 2 Pro (E1: noch nicht da), je 4 Fächer, je ein USB-Kabel (Anycubic CH343, 1a86:55d3) zum Mini-PC. Firmware: Original (E3).
- Feste Zuordnung Fach → Werkzeug (kein Umschalten zwischen Fächern):

| Werkzeug | T0 | T1 | T2 | T3 | T4 | T5 | T6 | T7 |
|---|---|---|---|---|---|---|---|---|
| ACE / Fach | 1/1 | 1/2 | 1/3 | 1/4 | 2/1 | 2/2 | 2/3 | 2/4 |
| Düse (A3) | 1,0 | 0,5 | 0,5 | 0,5 | 0,5 | 0,5 | 0,5 | 0,25 |

- Filamentweg (ACE hinten, Puffer im ACE, frei durch die Kammer, Docks oben, Sperrfläche vorn) legt der Filamentweg-Thread fest. Hier nur: `park_retract_mm` (Rückzug beim Parken) ist einstellbar und steht auf 0, bis der Wert feststeht.

## Software-Aufbau
```
Slicer/G-Code --T3--> D5X_TOOL (Makro) --Umlegung--> _D5X_TOOLCHANGE --> _INDX_RELEASE/_INDX_GRAB (Platzhalter)
                                   |                                  \--> D5X_ACE_SELECT/PARK
[d5x_ace] (extras/d5x_ace.py) --- Codec ACE 2 (multiACE+ 1.99, unverändert) --- USB --- ACE 2 Pro (x2)
      |  alle 0,5 s get_status: Fach leer? Fehler?                    \--- backend: mock -> d5x_ace_mock.py
      |--> Runout-Entscheidung (find_spare) --> _D5X_RUNOUT_SWAP | D5X_PAUSE_PARK
      '--> _D5X_NOTIFY --> Moonraker d5x_komfort --> Sendedienst (Handy, Web-Push) + Websocket notify_d5x_alert (Slicer "!")
```
- **Warum nicht multiACE+ komplett?** multiACE+ ist auf den Snapmaker U1 gebaut (4 Köpfe, eigene Kopf-Sensoren, eigener Extruder-Kinematik-Patch). Für 8 INDX-Köpfe mit fester Fachzuordnung reicht seine Treiberschicht. Übernommen ist deshalb nur der ACE-2-Codec (`d5x_multiace/`, GPL-3.0, unverändert); Engine, Web-UI und Makros von multiACE+ werden nicht installiert. Beide zugleich am selben USB-Port gehen nicht. Zum Flashen/Trocknen-Testen kann multiACE+ einmal allein laufen (dann `[d5x_ace]` auskommentieren).
- Abschnittsname `[d5x_ace]` statt `[ace]`, damit es keinen Namensstreit mit multiACE+ gibt.

## Runout-Ablauf (E4, E6)
1. Der ACE-Sensor am Einlass meldet „leer“ (Filament-Ende hat das Gerät verlassen).
2. Kein Druck aktiv → nur Meldung.
3. Druck aktiv, betroffener Kopf ist der **aktive** Kopf:
   - `runout_extra_mm` > 0: erst so viele mm weiterdrucken (Rest im Filamentweg), dann weiter mit 4. Standard 0 (vorsichtig).
4. **Ersatzkopf** gesucht (`spare_enable: True`): gleiches Material, gleiche Farbe, gleicher Düsendurchmesser, Fach nicht leer, Kopf freigegeben. Feste Liste je Kopf möglich (`spare_T3: T5, T6`), Kopf ausschließen mit `D5X_HEAD_SET HEAD=3 SPARE=none`.
   - gefunden → Zuordnung umlegen (alle logischen Werkzeuge, die auf den leeren Kopf zeigten), sofort Werkzeugwechsel auf den Ersatzkopf, **ohne Pause**; spätere `T3` im G-Code landen auf dem Ersatzkopf. Ketten (T3 → T5 → T6) gehen.
   - nicht gefunden → `D5X_PAUSE_PARK REASON=runout`: Pause, 1 mm zurückziehen, 20 mm anheben, parken über dem hinteren Bettrand (x 0 / y 190), Meldung.
5. Leerer Kopf ist **nicht** aktiv: Ersatz sofort umlegen (keine Fahrt). Ohne Ersatz: Meldung; die Pause kommt erst, wenn der G-Code den Kopf anfordert (`D5X_TOOL` merkt den offenen Wechsel, `RESUME` holt ihn nach).
6. **Nach 2 min Pause: Düse(n) und Bett aus** (`[delayed_gcode _D5X_COOLDOWN]`, Werte in `_D5X_PARK_CFG`). Das Bett des DTC (5X) steht fest, „runter“ heißt Temperatur.
7. `RESUME`: verweigert, solange das Fach leer ist (`RESUME FORCE=1` übergeht). Sonst: Bett und Düse wieder auf die gemerkten Werte, warten, offenen Werkzeugwechsel ausführen, zurück an die Pausenstelle (mit dem Versatz des jetzt aktiven Werkzeugs), 1 mm vorschieben, Druck weiter.
8. ACE-Fehler am aktiven Fach (verheddert, blockiert, Motor) → Pause wie 4b. Gerät antwortet nicht mehr → Pause.

## Meldungen (E5)
- Klipper: `_D5X_NOTIFY LEVEL=info|warn|error MSG="..."` → Konsole + `action_call_remote_method("d5x_notify")`.
- Moonraker `d5x_komfort`: Stufe warn und error an den Sendedienst fürs Handy (`push_url`, Web-Push), Websocket `notify_d5x_alert`, Liste `GET /server/d5x/alerts`, löschen mit `DELETE`.
- **Slicer-Druckerzentrale** (Einbau Teil 3, C++): Ausrufezeichen, wenn `printer.d5x_ace.has_alert` wahr ist oder ein `notify_d5x_alert` mit Stufe warn/error kommt. Text aus `alert.message`. Quittieren: `D5X_ACE_ALERT_CLEAR`.

## Frühwarnung Spoolman (E6)
- Je Kopf eine Spoolman-Spule: `D5X_HEAD_SET HEAD=3 SPOOL=12` (oder im geführten Filamentwechsel, 2.3).
- Bei Druckstart (und auf Abruf `GET /server/d5x/spoolcheck?filename=`) vergleicht `d5x_komfort` die Gramm je Werkzeug aus der Datei (`; filament used [g] = ...`) mit dem Restgewicht minus Reserve (20 g). Reicht es nicht: Warnung (Slicer + Handy) mit Vorschlag Ersatzkopf (größte Restmenge mit gleichem Filament), sonst „Spule tauschen“.
- Der Slicer soll dieselbe Prüfung vor dem Senden zeigen (Endpunkt nutzen); Einbau Teil 3.

## Befehle
| Befehl | Zweck |
|---|---|
| `D5X_ACE_STATUS` | Tabelle aller Köpfe: Fach, Zustand, Filament, Ersatz, Umlegung |
| `D5X_HEAD_SET HEAD= MATERIAL= COLOR= NOZZLE= SPOOL= SPARE=auto/none ENABLED=` | Kopfdaten (bleiben in `d5x_heads.json`) |
| `D5X_ACE_SELECT HEAD= [LOGICAL=]` / `D5X_ACE_PARK HEAD= [RETRACT=]` | Nachförderung auf das Fach des aktiven Kopfs (vom Werkzeugwechsel aufgerufen) |
| `D5X_ACE_FEED / D5X_ACE_RETRACT HEAD= LENGTH= [SPEED=]` | Laden/Entladen (geführter Filamentwechsel) |
| `D5X_ACE_REMAP T= HEAD=` / `RESET=1` | Umlegung von Hand |
| `D5X_ACE_PRINT_START` | im PRINT_START: Umlegung und Meldungen zurücksetzen |
| `D5X_ACE_DRY UNIT= TEMP= DURATION=` / `D5X_ACE_DRY_STOP` | Trocknen (ACE 2 Pro bis 65 °C) |
| `D5X_ACE_MOCK HEAD= REMAIN= / ERROR= / REFILL=1` | nur Simulator |

## Status für Makros/Slicer (`printer.d5x_ace`)
`backend, connected[2], active_head, active_logical, remap[8], empty[8], runout[8], lane_state[8], heads[8]{material,color,nozzle,spool_id,enabled,spare}, pending_tool, alert{reason,head,message,pause,spare,time}, has_alert`

## Prüfung
`python3 -m pytest -q tests/` (Cloud, 2026-12-09): ACE-Teil 18 Tests (Protokoll mit virtueller ACE, Ersatzregeln, Ketten, Pause/Park, 2-min-Abkühlen, Fortsetzen mit Versatz und E-Modus, inaktiver Kopf leer, ACE-Fehler, Restweg, Temperaturen je Werkzeug, Nachförderung) + 8 Tests Moonraker-Komponente. Alle grün. Der Prüfstand `tests/klipper_sim.py` rendert die echten .cfg-Makros mit Jinja2 wie Kalico; Bewegungen werden nur protokolliert. Echter Test in der Klipper-VM: Teil 3.

## Offen
- INDX greifen/lösen in Klipper (`_INDX_GRAB/_INDX_RELEASE` sind Platzhalter), Bondtech-Frage nur mit Toms Ja.
- Speicherweg und Rückzug des eingebauten ACE-Puffers (Filamentweg-Thread) → `park_retract_mm`, `runout_extra_mm`.
- Echtes Gerät: Antwortzeiten, Fehlercodes, Verhalten der Nachförderung mit freiem Filament.
