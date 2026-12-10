# ERGEBNIS 2.1 – ACE 2 Pro Treiber + Runout (E1–E6)
Stand 2026-12-09, Nacht-Teil 2 (Cloud, ohne Laptop). **Fertig bis auf den Test in der Klipper-VM (Teil 3).**

## Ergebnis
- Treiber `[d5x_ace]` für 2 × ACE 2 Pro → 8 Werkzeuge, feste Fachzuordnung. Gerätesprache = unveränderter ACE-2-Codec aus multiACE+ 1.99 (GPL-3.0, Commit 5629528 vom 08.12.2026).
- Virtuelle ACE 2 Pro (`d5x_ace_mock.py`) spricht das echte Byte-Protokoll: Spulen-Restlänge, Sensor, Vorschub/Rückzug/Nachförderung, Fehlerzustände, Trockner. Läuft in pytest und in der VM (`backend: mock`).
- Runout nach Toms Entscheidungen: Ersatzkopf (gleiches Material, Farbe, Düse; an/aus in der Config) → weiterdrucken ohne Pause; sonst Pause + Park, **nach 2 min Düse und Bett aus**, Meldung in Slicer („!“) und per ntfy aufs Handy. Frühwarnung über Spoolman-Restgewicht bei Druckstart.
- Makros: `D5X_PAUSE_PARK`, `D5X_RESUME` (über PAUSE/RESUME), `_D5X_RUNOUT_SWAP`, `_D5X_NOTIFY`, Werkzeugwechsel `T0..T7 → D5X_TOOL → _D5X_TOOLCHANGE`. Hinweis: die Übergabe nennt `D5X_RUNOUT`; den Ablauf übernimmt jetzt das Modul selbst (`_D5X_RUNOUT_SWAP` bzw. `D5X_PAUSE_PARK`), ein eigenes Makro dieses Namens ist nicht nötig.
- Tests: **26 von 26 grün** (`python3 -m pytest -q tests/test_d5x_ace.py tests/test_d5x_komfort.py`).

## Dateien (in `ergebnisse/`)
| Datei | Inhalt |
|---|---|
| `klipper/extras/d5x_ace.py` | Klipper/Kalico-Modul `[d5x_ace]` |
| `klipper/extras/d5x_ace_mock.py` | virtuelle ACE 2 Pro |
| `klipper/extras/d5x_multiace/` | ACE-2-Codec aus multiACE+ (unverändert) + Lizenzhinweis |
| `klipper/d5x_ace.cfg` | Abschnitt `[d5x_ace]`, Runout-Tausch, Meldung |
| `klipper/d5x_pause.cfg` | PAUSE/RESUME/CANCEL, Park, 2-min-Abkühlen |
| `klipper/d5x_werkzeug.cfg` | T0..T7, Werkzeugwechsel, Versatz, Temperaturen je Werkzeug (INDX-Greifen = Platzhalter) |
| `moonraker/d5x_komfort.py` + `klipper/moonraker_d5x.conf` | Meldungen (ntfy, Slicer), Spoolman-Frühwarnung (auch 2.3) |
| `klipper/ACE_ANBINDUNG.md` | neue Fassung der Doku (mit Laptop-Fassung zusammenführen) |
| `tests/klipper_sim.py`, `tests/test_d5x_ace.py`, `tests/test_d5x_komfort.py` | Prüfstand + Tests |

## Annahmen (auch in OFFENE_ANNAHMEN.md)
- Laptop-Ordner `klipper-konzept/` war nicht erreichbar → alles neu in `ergebnisse/klipper/`, beim Einspielen zusammenführen.
- „Alles runter nach 2 min“ = Heizung Düse und Bett aus (Bett fährt beim Delta nicht). Kammerheizung bleibt.
- Runout sofort bei Sensor „leer“ (`runout_extra_mm: 0`), Rest im Weg wird nicht verdruckt.
- INDX hat eine Heizung im Kopf für das gesteckte Werkzeug; `M104 T<n>` für nicht aktive Werkzeuge wird gemerkt.
- Slicer schreibt relative Extrusion (M83, Orca-Standard für Klipper).
