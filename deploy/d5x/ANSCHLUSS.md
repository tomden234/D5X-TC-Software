# Auf den PC im Drucker übertragen

## Voraussetzungen
Mini-PC mit frischem Ubuntu (22.04 oder neuer), eigener Benutzer mit sudo, Internet, 10 GB frei.

## Installieren: ein Befehl
Am Mini-PC im Terminal, als normaler Benutzer (nicht root):
```
curl -fsSL https://raw.githubusercontent.com/tomden234/D5X-TC-Software/klipper/deploy/d5x/install.sh | bash
```
Er richtet Klipper, Moonraker, die Oberfläche DTC (5X), Mainsail, die Handy-App und den Wächter ein und prüft am Ende selbst.
Fertig ist es erst, wenn `ALLES LÄUFT` dasteht, darunter stehen die Adressen:

| Was | Adresse |
|---|---|
| DTC (5X) | `http://<IP des Mini-PC>/` |
| Handy-App | `http://<IP des Mini-PC>/dtc/` |
| Mainsail (Expertenansicht) | `http://<IP des Mini-PC>:81/` |

- **Update oder abgebrochen:** denselben Befehl noch einmal starten. Drucke, Einstellungen, `printer.cfg` und `moonraker.conf` bleiben.
  Selbst geänderte Dateien (Motorstrom, PID …) bleiben ebenfalls; gibt es davon eine neue Fassung, liegt sie in `config/neu/` daneben.
  Während eines Drucks startet er nicht.
- **Nur prüfen:** `bash ~/klipper/deploy/d5x/pruefen.sh` (ändert nichts, jeder Punkt „ok“ oder „FEHLER“ mit Grund).
- **Ohne GitHub-Befehl:** Ordner kopieren und darin `bash deploy/d5x/install.sh`. Internet braucht es trotzdem; die Handy-App kommt
  aus dem Zweig `arbeitsstand`, oder aus einem Ordner mit `DTC_HANDY_APP=<Ordner>`.

## Vor dem ersten Start ausfüllen (`~/printer_data/config/printer.cfg`)
- [ ] USB-Namen beider Boards: `ls /dev/serial/by-id/`
- [ ] Kraken-Pins S1 bis S3 (STEP, DIR, EN, STOP), Bremse, DC-OK und die 3 Treiber-Alarme (`FILL_ALARM_A` bis `C`) aus dem BTT-Pinplan
- [ ] Boards mit diesem Klipper flashen (`make menuconfig`, `make flash`)

## In printer_v15.cfg prüfen (alles mit "assumed")
- [ ] Motortreiber (TMC-Block ist auskommentiert), Motorstrom
- [ ] Endschalterhöhe `position_endstop`
- [ ] Heizer, Fühlertypen, PID abstimmen
- [ ] Extruder/INDX-Module (derzeit Platzhalter)
- [ ] Werkzeugdocks, Primestation, Filamentlängen in `d5x_filament.cfg`
- [ ] Motorlüfter der drei Türme (`[heater_fan motor_a]` bis `motor_c`, Octopus FAN1 bis FAN3): `M141 S45` senden, alle
  drei müssen sofort laufen. Nach `M141 S0` laufen sie weiter, bis die Kammer unter 40 °C ist. Lautstärke anhören.

## Erste Inbetriebnahme (Not-Aus in Reichweite)
Am einfachsten mit der Seite **Inbetriebnahme** in DTC (5X): dreizehn Schritte zum Abhaken (Verbindung, Endschalter live, Motoren, Referenzfahrt, Sicherheitstest mit Blatt, Heizungen, Lüfter/Licht, Docks und Station mit „Position übernehmen“ einlernen, Kalibrieren, Trockenlauf aus, Slicer). Die Haken bleiben gespeichert. Von Hand geht es so:

1. `QUERY_ENDSTOPS`: jeden Schalter von Hand drücken.
2. `STEPPER_BUZZ STEPPER=stepper_a` (b, c): richtiger Motor, richtige Richtung.
3. `G28` mit der Hand am Not-Aus.
4. Langsame Fahrten, erst dann `D5X_DRY_RUN ENABLE=0` (Heizen und Extrusion).

## Meldungen aufs Handy (einmal einrichten, etwa 5 Minuten)
Der Drucker schickt die Meldungen selbst (Web-Push, verschlüsselt, kein ntfy). Handys erlauben das nur auf einer
HTTPS-Seite; die liefert Tailscale kostenlos und nur für die eigenen Geräte, kein Port am Router wird geöffnet.

1. Tailscale auf dem Drucker-PC und auf dem Handy installieren, beide mit demselben Konto anmelden.
2. In der Tailscale-Verwaltung unter „DNS“ einmal **MagicDNS** und **HTTPS Certificates** einschalten.
3. Auf dem Drucker-PC: `sudo tailscale serve --bg 80` (bleibt nach einem Neustart erhalten).
4. DTC (5X) am PC öffnen, Seite mit den Kameras: Karte **Meldung aufs Handy**, **Handy verbinden**.
5. QR-Code mit der Handykamera abfotografieren, „Meldungen erlauben“ antippen. iPhone: vorher „Zum Home-Bildschirm“ und die App von dort öffnen.
6. **Testmeldung** drücken. Welche Ereignisse kommen, stellt jedes Handy selbst ein (Mehr, Meldungen).

„Trennen“ auf der Karte nimmt einem Handy Meldungen und Zugang wieder weg. Zeigt die Karte keine Adresse, dort die
eigene HTTPS-Adresse eintragen. In der Simulation gehen Ereignisse nie an ein echtes Handy, nur die Testmeldung.

## Zuschauer-Seite
Eine kleine Seite mit Kammerbild, Fortschritt und Restzeit. Sie zeigt nur, steuern geht dort nicht.

- **Im eigenen WLAN:** Seite „Überwachung“, Karte **Zuschauer**, QR-Code scannen. Nichts einzurichten. Wer im selben WLAN
  ist, kommt wie bisher auch auf die normale Oberfläche. Gäste deshalb nicht in dieses WLAN lassen, sondern den Link geben.
- **Von überall:** ein Link mit Geheimcode über Tailscale Funnel. Er ist aus, bis ihn jemand auf der Karte einschaltet, geht
  nach 24 Stunden wieder aus und auch bei jedem Neustart des Drucker-PCs. Jedes Einschalten macht einen neuen Link.

Den Link für überall einmal vorbereiten (Tailscale wie oben bei „Meldungen aufs Handy“):
1. In der Tailscale-Verwaltung **Funnel** für den Drucker-PC erlauben (Zugriffsregeln, `nodeAttrs` mit `funnel`).
2. Auf dem Drucker-PC: `sudo tailscale set --operator=$USER`, damit der Dienst den Link schalten darf.

Der Link benutzt Port 8443 und einen eigenen kleinen Server. **Niemals `tailscale funnel 80` oder `443` einschalten:** dort
hängt die ganze Oberfläche mit Moonraker. Die Karte warnt, wenn das so ist. Der Name des PCs (`….ts.net`) steht nach dem
ersten Einschalten in öffentlichen Zertifikatslisten, der Geheimcode nicht.

## Stromzähler (Shelly Plug M Gen3)
Zählt kWh je Druck, die Oberfläche zeigt sie beim Druck und im Verlauf. Ohne Zähler bleibt alles wie bisher.

**Was am Stecker hängen darf** (Nennwerte aus der Elektrik v24, #155). Der Zähler verträgt höchstens 3000 W und 13 A,
laut Hersteller nur für ohmsche Last.

| Angeschlossen | höchstens | |
|---|---|---|
| Drucker ohne ACE (Bett 850, Kammer 330, Netzteil 736, Mini-PC 36 W) | 1952 W, 8,5 A | geht |
| Drucker und eine ACE (330 W) | 2282 W, 9,9 A | geht |
| Drucker und beide ACE | 2612 W, 11,4 A | geht, mehr nicht anschließen |

- Bei 253 V im Netz nimmt das Bett 1028 statt 850 W. Mit beiden ACE sind es dann 2790 W, auch das ist erlaubt.
- Ab 2850 W warnt die Oberfläche, ab 3000 W schaltet der Zähler ab.
- Der Shelly Plug S Gen3 ist zu klein, er verträgt nur 2500 W.
- Der Zähler gehört an die Wand, nicht an den Drucker: er darf höchstens 40 °C warm werden. Kein Mehrfachstecker.
- Das Netzteil zieht beim Einschalten kurz 70 A. Den Drucker am Hauptschalter einschalten, nicht am Zähler.

**Einrichten:**
1. Zähler ins WLAN bringen, im Router eine feste Adresse geben.
2. In der Weboberfläche des Zählers ein Passwort setzen. Die Shelly-Cloud nur einschalten, wenn die App auch von
   unterwegs schalten soll.
3. Auf dem Drucker-PC `~/printer_data/moonraker.secrets` anlegen: `{"shelly": {"password": "..."}}`
4. In `moonraker.conf` unter `[d5x_strom]` die Zeilen `address` und `password` ausfüllen, Moonraker neu starten.
5. Seite „Maschine“, Karte „Stromzähler“: Dort darf nichts Rotes stehen.

**Ausschalten im Druck:** Unsere Software hat keinen Befehl dafür und sperrt die Taste am Zähler und den Abschalt-Timer.
**Nicht sperren kann sie die Shelly-App und Home Assistant.** Wer dort ausschaltet, bricht den Druck ab wie bei einem
Stromausfall. Den Drucker-PC vorher herunterfahren. Den Zähler nie unter `[power]` eintragen. Auch Überlast, Überhitzung,
Ziehen des Steckers und die Taste 5 s (Neustart) oder 10 s (Werkszustand) schalten ab.

## Was die Simulation nicht prüft
Echte Pins, Treiber, Verdrahtung, Mechanik, Temperaturen, Sensoren und den INDX-Werkzeugtausch.
Die Dateien in `deploy/d5x/sim/` und `printer_sim.cfg` gehören nie auf den Drucker-PC.

## Slicer auf den echten Drucker umstellen
In den Druckereinstellungen bei "Hostname/IP" statt `127.0.0.1:7125` die IP des Mini-PC eintragen. Sonst nichts:
Der Gerät-Tab zeigt dann dessen DTC (5X) Oberfläche, gedruckt wird wie bisher mit "Drucken/Senden".
Kameras am echten Drucker noch in `moonraker.conf` eintragen (Namen `K1 ...`, `K2 ...`, `K3 ...`).

## Offen vor dem echten Druck (beim Simulieren aufgefallen)
- [ ] Wischstation und Werkzeugdocks am Gerät einlernen (`d5x_prime_*`, `d5x_wipe_*`, `d5x_dock_*`).
      Ohne eingelernte Station bricht `D5X_PRIME_STATION` absichtlich ab. Die Simulation nutzt die CAD-V15-Werte.
- [ ] LED-Pins eintragen (`FILL_LIGHT_...`).
- [ ] Bettmessung (`d5x_mesh.cfg`) erst mit INDX-Taster einschalten, ungetestet.

## Simulation am Windows-PC
Der Slicer startet sie selbst, sobald er geöffnet wird (Datei `C:\dev\d5x-twin	ools\klipper_modus`).
Das erste Starten dauert 1 bis 2 Minuten. Zurück zum alten Phantom-Drucker: diese Datei löschen, VM ausschalten.
Im Browser: http://127.0.0.1:7125 (DTC (5X), Kameras aus dem Zwilling), Mainsail: http://127.0.0.1:8110, 3D-Zwilling: http://127.0.0.1:8766/
Hängt ein Druck beim Aufheizen mit eingefrorener Temperatur (die VM hat gestockt), in der VM:
`sudo systemctl restart sim-mcu-kraken sim-mcu-octopus klipper`

## Installation testen (Entwickler, braucht Docker)
`deploy/d5x/test/container_test.sh real` und `… sim`: frisches Ubuntu, der eine Befehl, eigene Werte, zweiter Lauf, Neustart.
Danach `deploy/d5x/test/fehler_test.sh real` (oder `sim`): macht einzeln kaputt und schaut, ob die Prüfung es meldet.
