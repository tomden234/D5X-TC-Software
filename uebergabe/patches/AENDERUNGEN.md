# Änderungsliste patches_neu_2026-12-18 (Hendriks PC, Stand 19.12.2026 abends)

**Neu am 19.12.:** Slicer-Patch 09 (Ankreuzseite 3), das Skript `D5XSlicer\slicer_patches_anwenden.ps1` und der berichtigte `git am`-Befehl (`--keep-cr` statt `--3way`). Einzelheiten im Abschnitt „Nachtrag 19.12.“ am Ende. Für den Slicer-Neubau: `..\FUER_TOM_SLICER_NEUBAU_2026-12-19.md`.

Seit 21 Uhr gibt es git auf diesem PC. Die Patches für d5x-twin, D5X-Klipper und d5x-jetzt sind deshalb jetzt **echte Commits**, ausgegeben mit `git format-patch` (Ordner `git_format_patch\`). Übernehmen je Repo auf einem eigenen Branch, z. B.:

```
git worktree add -b pruefung-2026-12-18/<thema> ..\<repo>-pruefung <Basis-Commit>
cd ..\<repo>-pruefung
git am --keep-cr --whitespace=nowarn (Get-ChildItem "<Pfad>\git_format_patch\<repo>\*.patch" | Sort-Object Name | ForEach-Object FullName)
```

Der eigene Worktree lässt deine uncommitteten Dateien im Haupt-Checkout in Ruhe. `--keep-cr` ist nötig, **`--3way` geht nicht** (berichtigt am 19.12.): Damit scheitert D5X-Klipper 0005, weil `printer.cfg` und `printer_delta_fest.cfg` mit CRLF im Repo liegen. Am 19.12. mit `--keep-cr` auf frischen Worktrees geprüft: Alle vier Sätze laufen durch, und der Baum ist danach gleich meinem Branch.

Gepusht habe ich nichts. Die Branches gibt es nur in meinen Arbeitskopien (`C:\dev\dtc-neu-2026-12-18\_gitwt\`).
Zu jedem Branch habe ich geprüft, dass der letzte Commit Datei für Datei gleich meinem getesteten Arbeitsstand ist (0 Abweichungen).

Der Slicer bleibt bei Diffs für `git apply` (Ordner `D5XSlicer\`): `D5XSlicer.bundle` ist ein dünnes Bundle und braucht die OrcaSlicer-Vorgeschichte, die hier fehlt. Darum konnte ich keine Commits bauen. Jeder Slicer-Diff ist mit `werkzeuge\patch_pruefen.py` gegen seine Basis geprüft.

Die älteren difflib-Fassungen von 20 Uhr liegen unter `alt_difflib_vor_git\`. Sie sind durch die git-Fassungen ersetzt. Ich habe sie nur verschoben, nicht gelöscht. Klipper-05 dort ist veraltet (10-min-Abschaltung, Frage 3 A sagt nein).

## Welcher Klipper-Satz führt (Frage 2 B)

**d5x-jetzt\klipper führt** (Standard-Delta, NEMA23 CL57T, ACE, INDX). Dorthin habe ich übertragen: Pause wie Wahl 3 A, Bremse/Stromausfall, Prime-Station (`D5X_PRIME_STATION` fehlte ganz), Papierhöhe des Stifts, Input Shaping mit LIS2DW und Runout-Regel 4 C. Dazu sind die Türkontakte entfallen (Frage 11 A).

**D5X-Klipper (Kalico, Kinematik d5x) gilt nur noch für den Twin-Satz.** Die 5 Commits dort halten den Twin gleich mit dem echten Drucker. Für den echten Drucker sind sie nicht mehr nötig.

## d5x-twin, Basis codex/dtc-docks-v21 fb91a584 (git_format_patch\d5x-twin)

| # | Inhalt | Geprüft |
|---|---|---|
| 0001 | A: Wird ein Teil übersprungen, stürzt die Seite nicht mehr ab (Bereiche je Teil, applySkips abgesichert) | test_skip_rows.py |
| 0002 | K4 sieht die Dock-Fehler (dock_ooze, tc_dock_miss, tc_wrong_tool) | test_k4_dock_faults.py |
| 0003 | C: Fährt die Kamera, zeichnet die Seite grobe Linien. Das Ruckeln ist weg | live im echten Phantom, Software-Rendering, Kopf, 20×: 2,4 → 6,0 Bilder/s, Bilder über 250 ms 49 → 0, Takt-Sprünge 5 → 0 |
| 0004 | Frage 8: Die Station wird nur senkrecht verlassen (Lage Bau 7 statt y < −240); T<n> von der Konsole ebenso; Kamera „Station“ zeigt auf die Station von Bau 7 | test_station_exit.py; CAD-Prüfung siehe ERGEBNIS |
| 0005 | Übersprungene Teile werden nicht mehr abgefahren: Der Rest des Teils wird aus dem Ablauf geschnitten und durch eine Leerfahrt ersetzt, wie Klipper es macht | test_skip_play.py |
| 0006 | Frage 5: K1, K2 und K4 gegen CAD v21 Bau 7 geprüft. Lage und Blick stimmen, nur die Quellenangabe ist neu | Objektivmitte gegen parts.json |

Ganze Twin-Suite mit gcc: Original 186 bestanden, 2 rot. Mit 0001–0003: 192 bestanden, 2 rot. **Mit allen sechs Commits: 202 bestanden, 1 rot, 3 übersprungen** (23:35, rot ist test_stop_heat). Die roten Tests sind Zeit-Tests, die unter Last wechseln (test_pause, test_watch, test_stop_heat). Im Original schlagen sie genauso fehl.

## d5x-twin, Zweig sollbild dcaed834 (git_format_patch\d5x-twin_sollbild)

| 0001 | Wächter bei Bildausfall der Kamera K2 (Warnung, dann Pause), nur gewünschte Kameras rendern | test_sollbild 9/9; Serie mit 60 Drucken: 39/39 Fehler erkannt (vorher 8/20), 0 Fehlalarme in 20 guten Drucken, Verzug 0–2 Schichten |

Hinweis: Der Stand-ZIP nennt sollbild 799e15d1. Gearbeitet habe ich auf dem neueren Tip dcaed834 aus dem Bundle (ein Commit weiter).

## D5X-Klipper, Basis codex/dtc-docks-v21 aac6f1fc, nur noch Twin-Satz (git_format_patch\D5X-Klipper)

| 0001 | B: Nach dem Wischen fährt die Station nicht mehr auf Dockhöhe zurück | test_station_heights.py |
| 0002 | Stift: Papierhöhe per Sonde an 3 Punkten | test_pen_papier.py |
| 0003 | Motorbremsen und Stromausfall (d5x_bremse.cfg) | test_bremse.py |
| 0004 | Input Shaper v15 vorbereitet (Include noch aus) | test_input_shaper_cfg.py |
| 0005 | `[exclude_object]` in allen printer-Dateien; Pause unverändert wie 3 A | test_pause_aus.py |

Vorlagen-Tests (Jinja wie Klipper): 14 von 14 grün. Die übrigen Tests in `test/d5x` brauchen Linux (fcntl) und laufen hier nicht.

## d5x-jetzt, Basis codex/dtc-docks-v21 249d5cf, führend (git_format_patch\d5x-jetzt)

| 0001 | Texte zur Düsenbelegung (T4 leer, T5 Stift) | Suite |
| 0002 | Handy-App 1.1.3: Kopfheizung, Werkzeugliste, Anmelde-Schleife, Service Worker | Browser-Test: Original 5/8, neu 8/8 |
| 0003 | Klipper-Teile aus dem Twin-Satz (Frage 2 B, 3 A): Pause 150 °C, Bett warm, kein Abschalten; Bremse; D5X_PRIME_STATION; Papierhöhe; LIS2DW-Input-Shaping; CANCEL_PRINT parkt | test_station_jetzt.py, test_uebernahme_klipper_jetzt.py, test_d5x_ace.py |
| 0004 | Runout 4 C: Ersatzkopf automatisch bei gleichem Material, gleicher Farbe und gleicher Düse. Andere Farbe nur, wenn der Kopf freigegeben ist (`spare_any_color: T9` oder `D5X_HEAD_SET HEAD=9 SPARE=farbe`, z. B. Infill). Sonst Pause und Warnung | 3 neue Tests |
| 0005 | Türkontakte entfallen (11 A): `[gcode_button tuer]` auskommentiert, PG14 frei | Suite |

d5x-jetzt-Suite: vorher 89 bestanden, 5 übersprungen. Nachher 100 bestanden, 5 übersprungen.
Die Pause-Tests liefen mit dem 2-min-Abschalten. Ich habe sie auf Wahl 3 A umgestellt (150 °C, Bett warm, auch nach 10 min).

## D5XSlicer, Basis codex/dtc-docks-v21 2c0d926f (D5XSlicer\, git apply)

| Patch | Inhalt | Geprüft |
|---|---|---|
| 01 | printer_variant, Wände nicht kreuzen, Version 01.00.14.00 | Orca-Validator grün (vorher rot) |
| 02 | is_printer_model() an 4 Stellen | **nicht kompiliert** |
| 03 | test_profiles.py auf „DTC (5X)“-Namen | 40 statt 33 bestanden |
| 04 | Wellenlinien beim Zeichnen | Edge headless ok |
| 05 (nach 01 und 03) | Frage 6 A: Zur Auswahl steht nur noch „Mixed nozzles“. Das 0.4-Profil und seine drei Prozesse bleiben als Basis-Presets erhalten (`instantiation false`, ohne setting_id, wie Orca es für Basis-Presets verlangt). Die Filamente gelten nur noch für Mixed. Die Tests sind angepasst | Validator grün; Slicer-Tests 22 rot / 40 grün wie vorher, kein neuer Fehler |
| 06 | Frage 1 B: Karte „Teile auf der Platte“ mit großer Draufsicht links (dunkle Platte, Petrol/Orange) und der Liste rechts; neue Vorgabe `parts_style = karte` | `hub/tests/teile_karte_test.html` in Edge headless: Karte, Draufsicht 440 px, Liste rechts, 3 Zeilen, 1 übersprungen (Bilder in messwerte\) |
| 07 | Frage 5: Kameranamen wie CAD v21. K2 heißt jetzt „Bett und Werkzeug“ statt „Docks und Reinigung“. K4 „Werkzeugbahnhof“ ist neu, auch auf der Werkzeug-Seite statt K2 | Testseite zeigt den neuen Namen |
| 08 | siehe „Nachtrag Nacht“ | |
| 09 (19.12., nach 07) | Seite 3, Frage 2 B: Die Karte „Bambu Lab“ heißt „Weitere Drucker“, leer steht „Kein Gerät verbunden“, ein Gerät ohne Namen heißt „Drucker 1“. Seite 3, Frage 3 C: Die Karte „Kippachsen“ auf der Übersicht ist ausgeblendet, der Code bleibt (Schalter `W.tiltCards` in `watch.js`). Die Karte mit den Reglern auf „Bewegung“ ist unverändert | `hub/tests/uebersicht_karten_test.html` in Edge headless: vorher 8 Fehler, nachher 12 von 12. `teile_karte_test.html` weiter in Ordnung (Bilder in messwerte\seite3\) |

Achtung beim 0.4-Profil: Wer es im Slicer als Drucker gespeichert hat, muss auf „Mixed nozzles“ wechseln. Das Profil selbst bleibt als Datei erhalten.

## Ohne Repo
- `..\pdfs_DTC5X_2026-12-18\`: Stromlaufplan. Dazu kommt q11: -B7/-B8 sind im Daten-Text als „ENTFÄLLT“ vermerkt. Das CAD ist unverändert (CAD-Änderungswunsch).
- `werkzeuge\`: Mess- und Prüfskripte (Kollision gegen CAD, Bildzeiten live, Auswertung Fehlererkennung)

## Nachtrag Nacht
| D5XSlicer 08 | `update_machine.py` liest den neuen Dateinamen `DTC (5X) 0.4 nozzle.json`, und der Test nutzt den neuen Filamentnamen. **Dazu von Hand:** `copy "resources\profiles\D5X\DTC_cover.png" "resources\profiles\D5X\DTC (5X)_cover.png"`. Orca sucht das Coverbild unter dem Namen des Modells, ein Binärbild geht nicht in diesen Diff. | test_update_machine 9 von 11 grün (die 2 roten hängen an Frage 7), test_cover_image grün |

## Nachtrag 19.12. (Ankreuzseite 3)

**Slicer in einem Zug:** `D5XSlicer\slicer_patches_anwenden.ps1 -Repo <Slicer-Ordner>` wendet 01 bis 09 der Reihe nach an und kopiert das Coverbild. Mit `-NurPruefen` nimmt es danach alles wieder heraus. Passt ein Patch nicht, nimmt es die schon angewendeten zurück.
- Geprüft mit `werkzeuge\slicer_kette_pruefen.ps1` in zwei Probe-Repos aus den Originaldateien (CRLF und LF): 44 von 44 Dateien gleich dem getesteten Arbeitsstand, ein zweiter Lauf lehnt sauber ab, ein Fehlerfall bei Patch 09 nimmt die 8 davor zurück.
- Gefunden dabei: Alle Patches in **einem** `git apply`-Aufruf gehen nicht (05 baut auf 01 und 03 auf, 09 auf 07). Einzeln in Namensreihenfolge gehen sie.
- Slicer-Python-Tests mit 01 bis 09: 42 bestanden, 20 rot, 7 übersprungen.

**Uncommittete Dateien bei Tom** (Ordner `uncommittet` im Haupt-ZIP) gegen die Patch-Sätze:

| Repo | Uncommittet und zugleich in einem Patch | Folge |
|---|---|---|
| D5XSlicer | keine (`HubCore.hpp`, `Purpose.cpp` sind frei) | Patches gehen im Haupt-Checkout |
| d5x-twin | `d5x_twin/klipper_view.py` (0002) | eigener Worktree oder vorher `git stash` |
| D5X-Klipper | `d5x_input_shaper.cfg` (0004), `printer.cfg`, `printer_delta_fest.cfg` (0005), `printer_v15.cfg` (0003, 0004) | eigener Worktree oder vorher `git stash` |
| d5x-jetzt | alle 6 App-Dateien (0002 ersetzt sie) | eigener Worktree oder vorher `git stash` |

**Verhältnis zu den Laptop-Patches in `..\patches\` (18.12. mittags):** Die Tabelle steht in `..\FUER_TOM_SLICER_NEUBAU_2026-12-19.md`. Kurz: `farbwerkzeuge-docks` (Slicer) sowie `namen` und `tests-aktuell` (Twin und Sollbild) passen zusätzlich (mit `git apply --check` auf dem neuen Stand geprüft) und sind im neuen Satz **nicht** enthalten. `namen` für den Prüfstand berührt der neue Satz nicht (kein git, nicht geprüft). Die übrigen sechs decken sich mit dem neuen Satz und passen nicht mehr obendrauf.

**Neue Werkzeuge:** `werkzeuge\doppeltes_t_pruefen.py` (T-Zeilen je Wechsel zählen), `werkzeuge\serie_nach_go.ps1` (nächste Fehlererkennungs-Serie, startet nur mit `-Go`), `werkzeuge\seite3_q2_q3.py` (die Änderung von Patch 09 als Skript), `werkzeuge\slicer_kette_pruefen.ps1`.