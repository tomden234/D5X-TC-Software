# Druckerzentrale und Anteach-Assistent (AP2)

Stand 2026-12-03. Code: `src/d5x/printer_hub/` (C++), `d5x_services/printer_hub/` (Moonraker-Mock, Tests).
Lizenz AGPL-3.0. Gestaltung: Platzhalter-Stil, bis Tom/Hendrik das Design wählen (AP3 setzt das Theme).

## 1. Was der Reiter kann
Reiter **„Druckerzentrale“** direkt nach Orcas Reiter „Gerät“ (dort zeigt Orca für Klipper-Drucker Mainsail):

| Bereich | Inhalt | Quelle |
| --- | --- | --- |
| Kopfzeile | Druckeradresse, Verbindungszustand, Klipper-Zustand, Verbinden/Trennen, „Verbindung …“ (Orcas Dialog), Anteach-Assistent, Mainsail öffnen | Druckerprofil `print_host` |
| Kameras | zwei Bilder aus Moonrakers Webcam-Liste (`/server/webcams/list`); MJPEG als Bild, WebRTC/HLS als eigene Seite | K1 Rückwand, K2 rechte Wand (D1-F12) |
| Druckauftrag | Datei, Zustand, Fortschritt; **Platte drucken** (Orcas eigener Druck-Ablauf), **Datei drucken …** (G-Code/`.gcode.3mf` mit Orcas `Moonraker`-PrintHost-Klasse hochladen und starten), Pause, Fortsetzen, Abbrechen | |
| Temperaturen | Bett innen/außen, Kammer (mit Grenze 55 °C), T0–T7 (aktives Werkzeug „im Kopf“) | Klipper-Objekte, siehe §3 |
| Bewegung/D5X | X/Y/Z, A/B (Bett), P/Q (Kopf), Werkzeug, Trockenlauf, Kippmodus, referenziert | `toolhead.position` (8 Werte), `d5x_kinematics` (AP9) |
| Zwilling/Obico | Erreichbarkeit des Twin-Dienstes; Hinweis: Obico läuft lokal auf dem Mini-PC und wertet beide Kameras aus (R1-F2, R1-F15) | |

Die Druckerzentrale bewegt den Drucker **nicht** (keine Tipptasten, keine Heizung). Bewegt wird nur im
Anteach-Assistenten, und dort nur nach den Regeln in §4.

## 2. Verbindung
- **Feste Adresse (H4):** wie bei Orcas „Drucken“-Knopf das Feld „Host“ des Druckerprofils (`print_host`, Dialog
  „Verbindung …“). Empfohlen: die Adresse des Webservers wie in Mainsail (z. B. `http://192.168.178.60`, Port 80),
  dann funktionieren auch Kameraadressen, die Moonraker relativ angibt (`/webcam/?action=stream`).
- API-Schlüssel optional (`printhost_apikey`, DT2-F8); D5X-Code speichert und protokolliert ihn nie.
- Nur `http://` im lokalen Netz, kein Zugriff von außen (H5).
- Status live über Moonrakers WebSocket (`printer.objects.subscribe`, nur geänderte Felder), automatische
  Wiederverbindung (1 s … 15 s). Twin-Dienst: `http://127.0.0.1:8765` (`d5x-twin serve`), änderbar mit
  `D5X_TWIN_URL` oder dem Eintrag `d5x_twin_url` in `OrcaSlicer.conf`.
- **Automatische Erkennung (mDNS/Zeroconf): noch nicht umgesetzt** (zweiter Schritt nach H4).
- Test-/Vorführhilfen (Umgebungsvariablen): `D5X_PRINTER_HUB_URL` (Adresse statt Profil), `D5X_PRINTER_HUB_SELECT=1`
  (Reiter nach dem Start wählen und verbinden), `D5X_PRINTER_HUB_ANTEACH=<Schritt 0–8>` (Assistent öffnen),
  `D5X_HUB_LANG=de|en` (Sprache der D5X-Texte; sonst wie Orcas Sprache).

### Warum nicht direkt `MoonrakerPrinterAgent`? (AP0-F9, Details entschieden in AP2)
Grundlage bleibt Orcas Moonraker-Weg mit **REST + WebSocket** (gleiche Endpunkte, gleiche Bibliotheken boost::beast und
nlohmann::json). Die Klasse `MoonrakerPrinterAgent` selbst wird nicht unterklassiert, weil ihre Abo-Liste und der
WebSocket-Ablauf privat sind und sie den Zustand in Bambus Gerätemodell (1–2 Extruder, AMS) übersetzt; zwei Bettzonen,
Kammer, acht Werkzeuge und `d5x_kinematics` passen dort nicht hinein, ohne Orca-Code umzubauen. Wiederverwendet werden:
Orcas `Moonraker`-PrintHost-Klasse für Hochladen/Starten (unverändert), Orcas Druck-Ablauf
(`Plater::send_gcode_legacy`), Orcas Verbindungsdialog (`PhysicalPrinterDialog`) und Orcas Mainsail-Ansicht (Reiter
„Gerät“). `use_printer_agents` bleibt aus (Orca-Standard).

## 3. Klipper-Objekte (Annahmen, an einer Stelle änderbar: `ObjectNames` in `HubCore.hpp`)
| Anzeige | Objekt | Herkunft |
| --- | --- | --- |
| Bett innen | `heater_bed` | AP9 `printer.cfg` |
| Bett außen | `heater_generic bed_outer` | **Annahme** (AP2-F3), AP9 hat nur eine Bettheizung |
| Kammer | `heater_generic chamber` | AP9 `printer.cfg` |
| T0 … T7 | `extruder`, `extruder1` … `extruder7` | **Annahme** (AP2-F4), Orca-Namenskonvention für Pressure Advance |
| Position | `toolhead.position` = [X, Y, Z, E, A, B, P, Q] | AP9 (K2) |
| D5X-Zustand | `d5x_kinematics.tool/dry_run/tilt_mode/homed/chamber_temp_max` | AP9 |
| Anteach-Werte | `save_variables.variables` | AP9 `[save_variables]` |

## 4. Anteach-Assistent (B13) – Sicherheitsregeln
Dialog mit 9 Schritten wie im Entwurf D2 „V1 Anteach“: Sicherheit & Trockenlauf → Referenzfahrt → Kopf 0°, Bett in
Parkpose → Docks T0–T7 → Prime-Station Abfall → Silikonwischer → Werkzeugversätze → Prüfung aller Punkte → Speichern.

Jede Bewegung läuft über `SafeMotion` (`src/d5x/printer_hub/SafeMotion.*`):
1. **Druckerzustand** frisch abgefragt, unmittelbar vor der Prüfung und noch einmal unmittelbar vor dem Senden:
   Klipper bereit, kein Druck, **Trockenlauf an** (`d5x_kinematics.dry_run`, I3 `D5X_DRY_RUN`), alle Heizungs-Sollwerte 0,
   referenziert, Kippmodus aus, A = B = P = 0 (Parkpose). Hat sich die Position zwischen Prüfung und Senden geändert,
   wird nichts gesendet.
2. **Zwilling:** Zielpunkt und alle 10 mm des Weges werden mit `POST /reachable` (`collision: true`) geprüft.
   Zugelassen: Zwilling „ok“; nur `build_volume` (Servicepositionen liegen außerhalb des Druckzylinders, wie AP9-F11 A);
   beim letzten Stück in ein Dock / aus einem Dock / beim Tippen im Dock zusätzlich `collision`, wenn **alle**
   Kontaktpunkte Kopf/Düse gegen die feste Szene **innerhalb der Zone genau dieses Docks** liegen (die Szene des Zwillings
   enthält die geparkten Werkzeuge, AP2-F6). Alles andere sperrt die ganze Bewegung.
3. **Konservativ:** Anfahrt 20 mm/s, Andocken/Absenken/Zurückziehen/Tippen 5 mm/s, 200 mm/s², Tippschritt höchstens 10 mm;
   `SET_VELOCITY_LIMIT` vorher, die alten Grenzen danach zurück. Nur `G90`, `G1 X Y Z F`, `M400`.
4. **Weiße Liste:** Das fertige Skript wird vor dem Senden noch einmal Zeile für Zeile geprüft (kein `E`, keine
   Winkelwörter, keine Heizbefehle, kein `G28`, kein `T0…T7`, kein `D5X_DRY_RUN ENABLE=0`).
5. Referenzfahrt, Parken, Werkzeugwechsel und Heizen macht der Assistent **nie** selbst (Mainsail/Display am Drucker, Hand am
   Not-Aus); er prüft nur. Einzige Ausnahme: `D5X_DRY_RUN ENABLE=1` (Trockenlauf **ein**schalten).

Anfahrwege: Docks radial wie AP9 `_TOOLCHANGE` (R1-F8): erst auf Dockhöhe, dann zum Anfahrpunkt 125 mm vor dem Dock
(I1 `docks.safe_dx`), dann langsam hinein; zum nächsten Dock erst zurückziehen. Abfall/Wischer/Kalibrierpunkt: in Sicherheitshöhe
darüber (20 mm), dann langsam absenken. Sollwerte für Abfall/Wischer/Kalibrierpunkt sind Platzhalter (`*`) und können als
Koordinaten eingegeben werden (D1-F8).

## 5. Ergebnis: `d5x_anteach.json` und `SAVE_VARIABLE`
Datei `<Datenordner>/d5x/d5x_anteach.json` (z. B. `%APPDATA%\D5XSlicer\d5x\d5x_anteach.json`), nach jedem übernommenen
Punkt gespeichert. Schema `d5x_anteach` 0.1.0: Punkte mit Soll (Quelle, angenommen ja/nein), Ist, Abweichung, Werkzeug,
Zeit, Zwillingsprüfung; Werkzeugpositionen am Kalibrierpunkt und Versätze relativ zu T0; die Klipper-Variablen.

| Klipper-Variable | Bedeutung | gelesen von |
| --- | --- | --- |
| `d5x_dock_t<N>_x/_y/_z` | Dockposition Werkzeug N (Düsenspitze) | AP9 `_TOOLCHANGE` (vorhanden) |
| `d5x_prime_x/_y/_z` | Abfallposition der Prime-Station | AP9 `_PRIME_STATION` (vorhanden) |
| `d5x_wipe_start_x/_y/_z`, `d5x_wipe_end_x/_y/_z` | Silikonwischer Anfang/Ende | **neu**, Schnittstellenwunsch an AP9 |
| `d5x_tool_offset_t<N>_x/_y/_z` | Werkzeugversatz relativ zum Bezugswerkzeug | **neu**, Schnittstellenwunsch an AP9 |
| `d5x_cal_ref_x/_y/_z` | Kalibrierpunkt (Information) | – |

## 6. Tests ohne Drucker
```powershell
# C++-Einheitstests (Fake-Transport, lokale Sockets für offline/Timeout)
ctest --test-dir C:\dev\wt\ap2\build -C Release -R "^d5x_" --output-on-failure
# Mock und Integration (C++-Werkzeug d5x_hub_cli gegen Moonraker-Mock und echten Twin-Dienst)
cd C:\dev\wt\ap2\d5x_services\printer_hub
$env:PYTHONDONTWRITEBYTECODE=1
C:\dev\venvs\d5x\Scripts\python.exe -m pytest tests -p no:cacheprovider
# Vorführung mit der Oberfläche
C:\dev\venvs\d5x\Scripts\python.exe d5x_moonraker_mock.py --port 7125 --time-scale 10
C:\dev\venvs\d5x\Scripts\d5x-twin.exe serve
$env:D5X_PRINTER_HUB_URL="http://127.0.0.1:7125"; $env:D5X_PRINTER_HUB_SELECT="1"; .\build\src\Release\orca-slicer.exe
```

## 7. Testanleitung für Tom am echten Drucker (später)
1. Mini-PC: Klipper (D5X-Firmware AP9) mit `dry_run: True`, Moonraker, Mainsail, Kameras in Moonrakers `[webcam]`-Abschnitten
   (Namen „K1 Rückwand“, „K2 rechte Wand“). Obico lokal einrichten (beide Kameras).
2. Laptop: `d5x-twin serve` starten. D5XSlicer: Druckerprofil D5X-TC → „Verbindung …“ → Host `http://<Mini-PC>`.
3. Reiter Druckerzentrale: Verbindung grün, Temperaturen plausibel, beide Kamerabilder, `d5x_kinematics` wird angezeigt.
4. **Ohne Bewegung:** Anteach-Assistent → Schritt „Prüfung aller Punkte“ → alle Punkte zulässig?
5. Am Drucker (Mainsail): `G28` mit der Hand am Not-Aus, `D5X_PARK_BED`. Im Assistenten Schritt 1–3 grün.
6. Erst **Tippen** mit 0,1 mm in Bettmitte (z ≥ 50 mm), dann „Anfahren“ Dock T3 und beobachten (Not-Aus!), dann langsam
   andocken. Jede Abweichung zwischen Zwilling und Drucker sofort melden (`d5x-twin live` mitlaufen lassen).
7. Erst nach allen Docks: Abfall, Wischer, Werkzeugversätze; dann „An Drucker senden“ und in Mainsail
   `save_variables` prüfen. Danach `T0…T7` **weiter im Trockenlauf** testen.

## 8. Grenzen (siehe ERGEBNIS AP2)
Keine automatische Erkennung (mDNS), keine Heiz-/Bewegungstasten in der Druckerzentrale, keine Obico-Statusanzeige
(nur Hinweis), Werkzeugwechsel im Assistenten nicht automatisiert, Kollisionsausnahme am Dock ist eine D5X-Regel
(Wunsch an den Zwilling: Dock-Ausnahme bzw. leeres Dock), Theme folgt in AP3.
