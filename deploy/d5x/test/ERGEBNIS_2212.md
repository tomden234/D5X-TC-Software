# Mini-PC auf Knopfdruck: Test vom 22.12.2026 (Issue 85, Paket N)

Werkzeugbelegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

Alles in Docker-Containern mit frischem Ubuntu getestet, nicht an einem echten Mini-PC und ohne echte Platinen.

| Punkt | vorher | nachher |
|---|---|---|
| Befehle | Ordner kopieren, dann Skript | ein Befehl (`curl … \| bash`) |
| Handy-App | fehlt, `/dtc/` zeigt die falsche Seite | installiert |
| Virtuelle Platinen im Container | stürzen alle 5 s ab | laufen |
| Ende des Skripts | „fertig“ und Code 0, obwohl die Platinen abstürzen | Schlussprüfung, Code 0 nur wenn alles läuft |
| Selbst geänderte Werte in `printer_v15.cfg` und `d5x_*.cfg` | beim zweiten Lauf überschrieben | bleiben, neue Fassung liegt in `config/neu/` |
| Rechte für die USB-Platinen | Benutzer nicht in der Gruppe `dialout` | in der Gruppe |
| `printer_drucker.cfg` ausgefüllt | Fehler „Pin 'DX_BREMSE_PIN' is not a valid pin name“ | Zeile für Bremse und DC-OK ist da |
| `printer_drucker.cfg`, Startwerte | Klipper startet nie: `max_z_accel` 3000 über `max_accel` 2000 | `max_z_accel` 2000 für die Inbetriebnahme |
| `printer_drucker.cfg`, Motortreiber | `[tmc2160 …]` gibt es in Klipper nicht, startet nie | `[tmc5160 …]` (steuert auch den TMC2160) |
| Moonraker beim zweiten Lauf | hing einmal rund 90 s beim Neustart | nur noch ein Neustart, höchstens 15 s |
| Ubuntu ohne IPv6 | nginx-Paket bricht die Installation ab | läuft durch |
| Start während eines Drucks | startet die Dienste neu, Druck weg | bricht mit Hinweis ab |

## Durchläufe (`container_test.sh`: erster Lauf, eigene Werte, zweiter Lauf, Neustart)

| Ubuntu | Betrieb | erster Lauf | zweiter Lauf | Ergebnis |
|---|---|---|---|---|
| 24.04 | echter Drucker, `printer.cfg` noch leer | 2 min 47 s | 23 s | alles läuft |
| 24.04 | Simulation | 2 min 47 s | 25 s | alles läuft |
| 22.04 | echter Drucker, `printer.cfg` noch leer | 2 min 48 s | 23 s | alles läuft |

Die drei liefen gleichzeitig auf 4 Kernen. Mit leerer `printer.cfg` wartet Klipper absichtlich auf die Werte, das zählt als „ok“ mit Hinweis.

`fehler_test.sh`: 9 von 9 eingebauten Fehlern gemeldet, je Betriebsart (Wächter aus, Autostart aus, App-Datei fehlt, App fehlt,
Oberfläche unvollständig, Mainsail fehlt, Dienst stürzt immer wieder ab, Tippfehler in `moonraker.conf`, Fehler in `printer.cfg`
bzw. Platine aus).

## Nicht geprüft
- Echte Platinen, echte Kameras, Installation der App am echten Handy.
- Ubuntu 26.04 (startet auf dem Testrechner nicht im Container) und Debian (Paketserver hier gesperrt).

## Wiederholt am 23.12. mit dem gemergten Stand von S, P, H, M und Q
Ubuntu 24.04, echter Drucker und Simulation: beide bestanden, wieder 9 von 9 Fehlern gemeldet, je Betriebsart.
Auch der Wechsel von der Simulation zum echten Drucker auf demselben PC läuft durch.
