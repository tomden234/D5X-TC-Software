# ERGEBNIS 2.3 – Komfort-Makros und UI-Spezifikation (G1–G4)
Stand 2026-12-09, Nacht-Teil 2. **Makros/Endpunkte fertig und im Simulator getestet. UI-Layout offen → Ankreuzseite (je 3 Varianten). Slicer-C++/HTML-Einbau = Teil 3.**

## Ankreuzseite
https://claude.ai/artifact/GpywEFPVQWgUowX4XBC5hP – 3 Gruppen × 3 Entwürfe, Kreuze und Notizen speichern sich selbst.
- A Druckerzentrale: A1 Seitenleiste · A2 Kopfleiste (8 Farbfelder) · A3 Kachel-Board
- B Touch (800×480): B1 drei große Tasten · B2 Kopf-Ring (wie Dockreihe) · B3 Reiter unten
- C Filamentwechsel: C1 ein Dialog je Schritt · C2 Schrittleiste · C3 Checkliste
Kopie der Seite: `ui/ankreuz_2.3.html`. Alle Varianten nutzen dieselben Befehle unten, Wahl betrifft nur das Aussehen.

## G1 Nochmal drucken
- Mainsail/Touch: `D5X_NOCHMAL` → Dialog „Ist das Bett frei? Kamera K1 prüfen.“ → `Bett frei – Start` startet dieselbe Datei.
- Druckerzentrale: `GET /server/d5x/reprint` (letzte Datei, Bett-Schnappschuss-URL), `POST /server/d5x/reprint?bed_clear=true` – ohne `bed_clear` abgelehnt.
- Gesperrt während Druck/Pause.

## G2 Vorheizen + Zeitplan
- Sofort: `D5X_VORHEIZEN BED= EXTRUDER= CHAMBER=` (Düse im Vorheizen höchstens 150 °C, damit kein Material verkokt).
- Aus Datei und/oder Uhrzeit: `D5X_VORHEIZEN FILE=… AT=06:30` → Moonraker liest Bett/Kammer/Düsen-Temperatur aus dem G-Code-Kopf und heizt zur Zeit (Zeitplan überlebt keinen Moonraker-Neustart – Annahme).
- `GET/POST/DELETE /server/d5x/preheat`, `D5X_VORHEIZEN_AUS`.

## G3 Geführter Filamentwechsel je Kopf
- Modul `[d5x_filament_wechsel]` (`klipper/extras/d5x_filament_wechsel.py`), Zustände: BEREIT → HOLEN_HEIZEN → ENTLADEN (Spitze formen `_D5X_TIP_FORM`, ACE zieht zurück) → SPULE (ACE-Sensor muss Filament melden) → LADEN → TEST (Probe-Extrusion, Frage „sauber?“, nach 3× nein Abbruch) → SPOOLMAN (Spule/Material/Farbe zuordnen) → FERTIG.
- Befehle: `D5X_FILAMENT_WECHSEL HEAD= TEMP=`, `D5X_FW_WEITER ANTWORT= SPOOL= MATERIAL= COLOR=`, `D5X_FW_ZURUECK`, `D5X_FW_ABBRUCH`. Mainsail-Dialoge automatisch; Druckerzentrale/Touch lesen `printer.d5x_filament_wechsel` (Schritt, Text, Knöpfe).
- Während eines Drucks gesperrt.

## G4 Meldungen, Spulen-Prüfung
- `moonraker/d5x_komfort.py`: ntfy (E5), Liste offener Meldungen (`/server/d5x/alerts`), Spoolman-Prüfung bei Druckstart (Rest < Bedarf + 20 g → Warnung, Ersatzkopf-Vorschlag), Ereignisse `d5x:alert`, `d5x:spool_warning` für Druckerzentrale/Touch.

## Tests
`tests/test_komfort.py` (5) + `tests/test_d5x_komfort.py` (9): ntfy, G-Code-Kopf + Vorheiz-Werte, Zeitplan-Rechnung, Spulen-Prüfung bei Start, Nochmal nur mit Bett frei, Vorheizen sofort/geplant, Wechsel-Durchlauf komplett, Abbruch + Sperren, 3× Test nein → Abbruch. Gesamt 45/45 grün.

## Annahmen
- Kein Druckerzentrale-/Touch-Code in der Cloud → nur Spezifikation + Endpunkte; Einbau in Teil 3.
- Länge ACE → Kopf 1000 mm für alle Köpfe (Platzhalter bis Messung; fw18 nennt 339–1004 mm).
- Vorheizen ohne Datei: Düse max. 150 °C Standby.
