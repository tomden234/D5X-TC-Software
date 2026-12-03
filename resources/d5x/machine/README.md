# resources/d5x/machine – Maschinenbeschreibung (Schnittstelle I1)

`d5x_machine.json` beschreibt den Drucker, `schema.json` prüft sie. Seit 2026-12-03 (Toms Richtung
„Delta auf Tempo“) gilt `schema_version` 1.2.0:

- **Bett fest:** `bed.kinematics` = `"fixed"`, `tilt_max` = 0. Das 3-PRS-Kippbett liegt im Branch `archiv-kippen`.
- **Kopf gerade:** `hexapod.head_tilt_enabled` = `false`. Die 6 Wagen bleiben (Tom, P1). Mit `true` schaltet
  der Slicer die Kipp-Funktionen wieder ein (Reiter „5 Achsen“, Leistenknopf, Startseiten-Karte,
  Winkelanzeige in der Druckerzentrale), siehe `src/d5x/MachineFeatures.hpp`.
- **Tempo:** `dynamics.planner` (Leerfahrt 1000 mm/s, 12 000 mm/s², Leerfahrt 10 000 mm/s² nach der Twin-Motorprüfung, angenommen) und der neue Abschnitt
  `printing` (Hotend-Fluss INDX 40 mm³/s, Fluss je Material, Obergrenzen für Außenwand und Oberfläche).

## Neue Teile eintragen: ein Befehl

1. Maße, Motoren, Hotend und Grenzen nur in `d5x_machine.json` ändern. Werte, die noch geschätzt sind,
   in `placeholders` lassen.
2. `python src/d5x/tools/update_machine.py` ausführen. Der Befehl prüft die Datei gegen das Schema,
   erzeugt Bettform, Höhe, Bettmodell, Textur und Bild neu und schreibt Geschwindigkeiten,
   Beschleunigungen und Flussgrenzen ins Druckerprofil `resources/profiles/D5X/`.
3. D5XSlicer neu starten. Der C++-Teil liest I1 beim Start, ein neuer Build ist nicht nötig.

`python src/d5x/tools/update_machine.py --check` ändert nichts und meldet veraltete Dateien
(läuft auch als Test `tests/d5x/test_update_machine.py`).

## Regeln
- I1 ändert nur Tom (KONTEXT.md, Regel 4). Der Digital Twin (anderer Thread) hält eine eigene Kopie;
  nach einer Änderung hier muss sie dort nachgezogen werden.
- Liegt die Twin-Quelle vor (Umgebungsvariable `D5X_I1_SOURCE` auf die Datei setzen), prüft
  `tests/d5x/test_profiles.py` zusätzlich, dass die Kopie inhaltlich gleich der Quelle ist.
- Git speichert die Dateien mit LF; mit `core.autocrlf=true` stehen sie in der Arbeitskopie mit
  CRLF. Die Tests vergleichen deshalb den JSON-Inhalt, nicht die Bytes.

## Kipp-Daten (archiviert)
Die alte I1 mit Kippbett (1.0.0) liegt als Testdatei `src/d5x/tests/data/d5x_machine_v12_tilt.json`,
die Kipp-Grenzen des Betts als `src/d5x/tests/data/d5x_tilt_limits_v12.json`. Damit laufen die Tests der
Kipp-Module weiter. Wird das Bettkippen je wieder eingeschaltet, `src/d5x/tools/make_tilt_limits.py`
neu rechnen (Branch `archiv-kippen`).
