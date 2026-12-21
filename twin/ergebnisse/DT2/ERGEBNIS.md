# DT2 – Dynamik, Druckvorschau, Live-Anbindung: Ergebnis

Bearbeiter: Claude Opus 5.5 (Laptop Hendrik), 2026-12-02. Status: **zur Prüfung**.
Code: lokales Git-Repo `C:\dev\d5x-twin`, Branch `dt2-dynamik-live` (von `dt1-twin-kern` 3cb4e50), Commits siehe unten. Das komplette Paket (Stand Branch `dt2-dynamik-live`, ohne `.git`/`__pycache__`) liegt in `code/` und **ersetzt nach der Prüfung `DT1/code`** (DT1-Ordner selbst wurde nicht verändert). Sicherung: `Software/Backups/d5x-twin_dt2-dynamik-live_2026-12-02.bundle`.

## Eingangsdaten
| Datei | Stand | Verwendet für |
| --- | --- | --- |
| DT1-Code `d5x_twin` (Commit 3cb4e50) | 02.12. | Kinematik, Erreichbarkeit, Kollision, `bom.py` (`leg_forces`, `motor_model`, `bed_mass_properties`) |
| `%LOCALAPPDATA%\d5x_twin\geometry\v12` (`parts.json`, `bodies/*.npz`) aus `D5X-TC_v12_Detail-CAD_komplett_Stand_0112` | 02.12. 18:34 | Volumen, Schwerpunkt, Trägheit je Teil; Netze für die Vorschau |
| `D5X-TC_v12_Bauteilliste.xlsx` (Nextcloud-Wurzel) | 01.12. | Werkstoffe (Dichten), Riemen AT3 10 mm / Zuschnitt 2200, Scheiben z22, Kupplung, Spindel |
| CAD-Studien `DYNAMIK_v12.md`, `v12/dyn12.py`, `v12/kraft12.py`, `UMBAU_v12_0112.md` (nur gelesen, nicht ausgeführt) | 01.12. | Vergleich, Annahmen (INDX 345 g, MGN15H 100 g, Reibung 3 N, BRECO-Daten) |

## Was fertig ist
1. **Massenmodell** (`massprops.py`): Masse, Schwerpunkt, Trägheit je bewegtem Körper aus den CAD-Netzen × Dichte aus der Stückliste (CFK 1,55 g/cm³ – bestätigt durch UMBAU: Platte 208 g, Träger 135 g –, 7075, 1.4305, 42CrMo4, Stahl). Kaufteile ohne geschlossenes CAD-Netz (INDX, MGN15H, CPAP-Kanäle, Führungsbogen) und der Anteil der Kopfversorgung bekommen **Ersatzmassen mit `assumed: true`** (I1 `dynamics.lumped_masses`). Ergebnis Stand 0112:

   | Körper | Masse | Bemerkung |
   | --- | --- | --- |
   | Kopf (CFK-Platte, Träger, INDX + Werkzeug 345 g, Kopfversorgung 150 g) | 0,966 kg | Schwerpunkt 38,8 mm hinter / 125 mm über der Düse |
   | Arm (Rohr + beide Gelenkenden) | 6 × 76 g | UMBAU: „Arm komplett 70 g“ |
   | Wagen (inkl. MGN15H 100 g) | 6 × 301 g | + Riemen 48 g je Wagen (getrennt, ohne Schwerkraftanteil) |
   | Bett | 6,34 kg | wie DT1 |
   | Strebe / Bettschlitten (inkl. 2 × MGN15H) | 3 × 129 g / 3 × 820 g | |

   Ohne konvertiertes CAD nimmt der Twin `data/mass_v12.json` (gleiche Zahlen; `d5x-twin mass-props --write` aktualisiert sie).
2. **Inverse Dynamik** (`dynamics.py`), Newton-Euler mit starren Körpern:
   - Kopf mit Trägheit; **Arme als Stäbe mit Kugelgelenk an beiden Enden** (Kreuzgelenk + Drehlager, UMBAU Option C) → Armkraft **getrennt am Kopf- und am Wagengelenk** (Zug +, Druck −) plus Querkräfte und Gelenkkraft-Beträge; Wagen: Riemenkraft, Schienenquerkraft; Motor: Moment aus Riemenkraft, Riemenmasse, Rotor- und Scheibenträgheit.
   - Bett 3-PRS mit **massiven Streben** (Drehgelenk am Schlitten, Kreuzgelenk am Stern) und Schlitten: Strebenkraft (axial, tangential), Gelenkkräfte, Spindelkraft, Motormoment (Wirkungsgrad 0,9 konservativ, Spindel- und Kupplungsträgheit), optional **Zuladung** (Masse + Schwerpunkt in Bettkoordinaten) und **Kraft an der Düse** (mit Gegenkraft aufs Bett).
   - Prüfung gegen die Motorkennlinie aus `bom.py` (0,7 × Haltemoment bis zur Eckdrehzahl, darüber ∝ 1/n, Sicherheit 2) und Meldung der Grenzverletzungen mit festen Codes: `motor_delta`, `motor_bed`, `arm_buckling` (Euler, CFK 10 × 8, 570 mm: 968 N), `belt_force` (AT3 400 N, ohne Vorspannung).
   - Geschwindigkeiten/Beschleunigungen exakt aus dem Bewegungsplan (Kettenregel, numerische Ableitung nur nach dem Bahnparameter).
3. **Zeitplanung wie Klipper** (`planner.py`): Nachbau der Regeln aus Klippers `toolhead.py` (kein Code übernommen): Trapezprofil je Bewegung, Square-Corner-Velocity (Junction Deviation), Minimum Cruise Ratio, Lookahead (Rückwärts-/Vorwärtsdurchlauf wie `LookAheadQueue.flush`). Bahn in **Bettkoordinaten** mit Bettwinkeln A/B und Werkzeugachse; Kippgrenzen skalieren Tempo und Beschleunigung wie Klippers z-Grenze; Gelenkgrenzen (Wagen 1000 mm/s, Schlitten 50 mm/s) begrenzen das Tempo. Ausgabe: Zeitverlauf je Achse (6 Wagen, 3 Schlitten: Lage, Geschwindigkeit, Beschleunigung). `simulate()` nutzt den Planer jetzt standardmäßig; das DT1-Trapezmodell bleibt mit `options.planner = "trapezoid"` erhalten (rückwärtskompatibel, alle DT1-Tests grün).
4. **Druckvorschau** (`preview.py`, `d5x-twin preview`): **eine HTML-Datei, öffnet ohne Installation und ohne Internet** (plotly.js eingebettet, MIT). CAD-Körper vereinfacht (Kopf, Arme, Wagen, Bett, Streben, Schlitten; Rahmen/Kammer transparent, abschaltbar), Bahn fest mit dem Bett (grün ok, orange Grenze, rot unerreichbar/Kollision), Markierungen mit Grund an jeder Grenzverletzung, Düsenpunkt, Zeitregler mit Abspielen und Tempo, Infotafel, Motorauslastung über der Zeit (Klick springt zur Stelle). Ohne CAD: Strichmodell. Beispiel: **`vorschau_beispiel.html`** (8,3 MB, 400 Bilder, 61 s Bahn).
5. **Live-Anbindung** (`live.py`, `moonraker_mock.py`):
   - Lesen: Moonraker HTTP `/printer/objects/query` und Websocket `printer.objects.subscribe` (Teil-Updates werden zusammengeführt). Der Twin zeigt die gemeldete Lage: aus den **Gelenkstellungen über die Vorwärtskinematik** (Objekt `d5x_kinematics`, siehe Schnittstellenwunsch) mit Abweichung zur Sollposition, sonst aus `toolhead.position` über die Rückwärtskinematik; jede Lage wird vom Twin geprüft.
   - Schreiben **nur als Trockenlauf und nur nach Prüfung im Twin** (`DryRunCommander`): Whitelist G0/G1/G4/G90/G91/M400; Heizen, jedes E-Wort, Werkzeugwechsel, Referenzfahrt und alles andere werden abgelehnt; Drucker muss bereit sein, darf nicht drucken, alle Heizungen aus, referenziert; Bewegungen werden geplant und im Twin geprüft (Erreichbarkeit, Gelenke, Tempo, optional Kollision und Motorlast); gesendet wird nur das geprüfte Skript (absolute G1, Vorschub ≤ 50 mm/s, vorher `SET_VELOCITY_LIMIT VELOCITY=50 ACCEL=500`) und nur mit ausdrücklicher Freigabe (`--send` bzw. `serve --allow-dry-run-send`).
   - **Moonraker-Mock** (nur 127.0.0.1): HTTP + Websocket (JSON-RPC) wie Moonraker, fährt G0/G1 mit dem Twin-Planer in Echtzeit und meldet die Gelenkstellungen; protokolliert alles Empfangene (Tests prüfen, dass nichts Verbotenes ankommt).
6. **HTTP-Dienst** (nur 127.0.0.1): neu `POST /dynamics`, `POST /live/connect`, `POST /live/disconnect`, `GET /live/state` (optional `transforms=true` für Anzeigen), `POST /live/dry_run` (standardmäßig nur Prüfung), `GET /live/view` (Vorschau-Seite, die dem Drucker live folgt). `openapi.json` neu erzeugt (liegt hier und im Repo).
7. **CLI**: `mass-props`, `dynamics`, `preview`, `moonraker-mock`, `live`, `dry-run`; `serve --allow-dry-run-send`.
8. **I1 nur erweitert**: optionaler Abschnitt `dynamics` (Planergrenzen, Motor-/Riemen-/Spindeldaten, Armrohr, Ersatzmassen), `schema_version` 1.1.0; DT1-Dateien (1.0.0, ohne `dynamics`) bleiben gültig (Test). Neue Platzhalter in `placeholders`.
9. **Studien und Vergleich mit DYNAMIK_v12** (`study.py`, `tools/make_dt2_report.py`), Bilder unter `bilder/`, Zahlen in `dt2_report_data.json`.

## Vergleich mit DYNAMIK_v12 (Bild `bilder/DT2_vergleich_dynamik_v12.png`)
**Mit den Annahmen der CAD-Studie** (Punktmasse Kopf 1,57 kg, Schwerpunkt (40/0/147) im Kopfsystem, Arme masselos, Wagen 0,385 kg, GT2 20 Z, NEMA 17 60 mm 3,3 mH / 120 g cm², Reibung 3 N) **rechnet der Twin die Studie ohne Anpassung nach**:

| Größe (Ø 420, z 0,3/250/500) | DYNAMIK_v12 | Twin, gleiche Annahmen | Twin Stand 0112 (CFK-Kopf, AT3 z22, CAD-Massen) |
| --- | --- | --- | --- |
| Armzug in Ruhe, Kopf senkrecht, max. | 11,1 N | 11,13 N | **8,55 N** |
| – Bettmitte | 4,9 N | 4,89 N | 3,90 N |
| – Kopf geneigt (Soll-Neigung kin12) | 18,6 N | 18,58 N | **14,52 N** |
| Armdruck in Ruhe (senkrecht / geneigt) | nicht angegeben | −8,2 / −16,1 N | −6,3 / −12,6 N |
| Zuwachs je m/s² waagerecht (senkrecht / geneigt) | 2,1 / 2,5 N | 2,09 / 2,51 N | 1,55 / 1,89 N |
| Zuwachs je N Querkraft an der Düse (senkrecht / geneigt) | 1,8 / 2,4 N | 1,81 / 2,44 N | 1,81 / 2,44 N (reine Geometrie) |
| Übersetzung Wagen/Kopf (r ≤ 105 / Ø 420) | 0,85 / 1,48 | 0,85 / 1,48 | 0,85 / 1,48 |
| größte Beschleunigung bei 50 mm/s (Motor, Sicherheit 2) | 18.700 mm/s² | 18.719 mm/s² | **13.211 mm/s²** |
| größtes Tempo bei 10.000 / 3.000 mm/s² | – | 900 / 1.229 mm/s | **1.071 / 1.383 mm/s** |

**Abweichungen und Gründe**
1. Methode: Der Twin rechnet den Kopf als starren Körper mit Trägheit und die Arme als eigene Stäbe (Kraft an beiden Gelenken; der Unterschied oben/unten ist das Armgewicht, bis ≈ 0,6 N), Riemenmasse und Scheibenträgheit getrennt. Mit den Studien-Annahmen fällt das weg → Abweichung ≤ 0,5 % (Rundung der Studie).
2. Daten Stand 0112: Kopf jetzt **0,97 kg statt 1,57 kg** (CFK-Platte/-Träger statt Alu; INDX 345 g und Kopfversorgung 150 g sind weiter Annahmen) → Ruhe-Armzug −23 %, Zuwachs je m/s² −26 %. Wagen 0,30 kg + 48 g Riemen statt 0,385 kg.
3. **Beschleunigungsreserve kleiner, Tempo größer:** AT3-Scheibe z22 = 66 mm/Umdrehung statt GT2 z20 = 40 mm → je Nm Motormoment 39 % weniger Riemenkraft. Trotz leichterem Kopf sinkt die motorbegrenzte Beschleunigung von 18,7 auf 13,2 m/s² (immer noch weit über sinnvollen Druckwerten), das Tempo bei 10 m/s² steigt von 900 auf 1.071 mm/s. Die Motordaten-Annahme (3,6 mH / 8,2e-6 kg m² im Twin, 3,3 mH / 12e-6 in der Studie) ändert das nur um 2–3 % (12.910 mm/s², 1.098 mm/s mit Studienwerten).
4. Nicht nachgerechnet: Eigenfrequenz aus der Riemensteifigkeit (Studie: GT2 15–25 Hz; kraft12: AT3) und die Magnetgelenke (mit den Kreuzgelenken Option C überholt).

## Weitere Ergebnisse (Stand 0112, Annahmen siehe unten)
- **Beispiel `examples/beispiel_dt2.gcode`** (6 Abschnitte: erste Schicht 150 mm/s, Kreis 200 mm/s mit 72 Segmenten, Kreis mit **mitlaufender Bettneigung 15°**, Kopf 25° geneigt, Eilgänge 300 mm/s, Abschnitt 6 absichtlich unerreichbar): Dauer 61,3 s (DT1-Trapezmodell 68,0 s). Abschnitte 1–5 ohne jede Grenzverletzung; Abschnitt 6 wird korrekt gemeldet (Gelenkkegel Kopf/Wagen, Armwinkel, Wagenhub, Armreichweite; Kollision Kopf, Arm B2 und Arm C1 mit dem Rahmen). Größte Werte in Abschnitt 1–5: Delta-Motorauslastung 0,54 (Moment 0,16 Nm = 27 % des verfügbaren Moments), Armkraft +9,6 / −5,5 N, Riemenkraft 14,9 N, Schienenquerkraft 5,3 N, Spindelkraft 36,2 N, Bettmotor 0,22 (`bilder/DT2_kraefte_beispiel.png`, `DT2_planer_zeitverlauf.png`, `DT2_pose_spitzenlast.png`, `dynamik_beispiel.json`).
- **Dynamisches Kippen beim Drucken** ist durch den Bettschlitten begrenzt: Kreis R 60 mit umlaufender 15°-Neigung läuft nur mit ≈ 30–40 mm/s, weil die Schlitten dabei 50 mm/s (Planergrenze, knapp unter der Eckdrehzahl 57 mm/s aus DT1) erreichen. Mehr Tempo: 48 V am Bettantrieb oder Spindel 5 mm (siehe DT1-Änderungsideen).
- **Motorgrenze Delta über dem Bett** (`bilder/DT2_motorgrenze_bett.png`): bei 50 mm/s je nach Ort 13,2 … 17,3 m/s² in der ungünstigsten Richtung (Bettmitte 14,0, Rand auf der x-Achse 17,3); z 0,3 und z 500 praktisch gleich.
- **Bett kippen mit Zuladung** (`bilder/DT2_bett_zuladung.png`): 0 → 30° → 0 in 8 Richtungen mit 8 °/s und 80 °/s²: ohne Zuladung Auslastung 0,24, Spindelkraft ≤ 48 N. Größte Zuladung (Bettmotor 45 Ncm = Platzhalter, Sicherheit 2) **dynamisch**: Mitte 31,3 / 22,3 / 15,3 kg, r 150: 17,8 / 14,8 / 11,6 kg bei Schwerpunkthöhe 0 / 100 / 250 mm (DT1 statisch: 35 / 25 / 17,6 und 18,6 / 15,3 / 12,2 kg). Der Unterschied kommt von Strebe/Schlitten-Masse und der Kippbeschleunigung (Spindel- und Rotorträgheit ≈ 31 kg Ersatzmasse je Schlitten).
- Ruhe, Bett eben: Spindelkraft 30,1 N je Spindel (Bett + Strebe + Schlitten), Strebenkraft 20,8 N (UMBAU-Abschätzung: 35 N).
- Arm-Knicken: größte Druckkraft im ganzen Beispiel 9 N (in Ruhe bei geneigtem Kopf bis 12,6 N) gegen 968 N Eulerlast → kein Thema. Riemen: dynamische Kraft ≤ 16 N gegen F_zul 400 N (ohne Vorspannung).
- Rechenzeit: Dynamik ≈ 2,4 ms je Abtastpunkt (Laptop Hendrik, ein Kern), Planer + Kinematik ≈ 2,5 ms, Vorschau-Erzeugung < 1 s (vereinfachte Netze werden im Geometrie-Cache gespeichert, erstes Mal 15 s).

## Was nicht fertig ist / Grenzen
- Nicht gegen einen echten Drucker oder echtes Klipper getestet (gibt es noch nicht); nur gegen den Moonraker-Mock. Echtes Klipper liefert `d5x_kinematics` noch nicht → dann nur Sollposition (IK). Kein automatisches Wiederverbinden des Websockets (fällt auf HTTP-Abfrage zurück).
- Planer: Lookahead über die ganze Bahn (entspricht Klippers letztem Flush; Klipper plant beim Streamen „lazy“, das ergibt bei genug Puffer dasselbe). Nicht nachgebaut: Extruder-Junction/Pressure Advance, Input Shaper/Smoothing, Beschleunigungsgrenzen je Gelenk (die Dynamik meldet Überlast statt den Planer zu bremsen), Werkzeugwechsel-Bewegungen.
- Dynamik: keine Elastizität (Riemen, Arme, Rahmen) → **keine Eigenfrequenz** und keine Schwingungen; Motormodell ohne Strom-/Gegen-EMK-Dynamik; Reibung pauschal; Bremse des Bettmotors nicht modelliert; Andockkräfte nicht modelliert.
- Vorschau: zeigt die Bahn und Lagen, aber kein wachsendes Druckteil (ein gedrucktes Teil kann der Kollisionsprüfung übergeben werden, wird aber nicht gezeichnet); sehr lange G-Codes werden auf 300–400 Bilder ausgedünnt (Bahn und Markierungen bleiben vollständig).
- Lagertragzahlen (686/688, MR74/685), Kreuzstück-Zapfen, MGN15H-Kippmoment: Kräfte liegen jetzt vor (`joint_force_*`, `rail_force`, `star_force`, `pivot_force`), der Abgleich mit Katalogwerten fehlt (Daten fehlen).

## Wie man prüft
```powershell
cd "Software\Digital Twin\02_ergebnisse\DT2\code"
python -m venv C:\dev\venvs\d5x-twin            # einmalig, außerhalb von Nextcloud
C:\dev\venvs\d5x-twin\Scripts\python.exe -m pip install -e ".[cad,preview,live,test]"
python -m pytest -q
d5x-twin mass-props
d5x-twin dynamics examples\beispiel_dt2.gcode --out dyn.json
d5x-twin preview examples\beispiel_dt2.gcode --out vorschau.html --collision ; start vorschau.html
# Live gegen den Mock (zwei Terminals):
d5x-twin moonraker-mock --port 7125
d5x-twin live --url http://127.0.0.1:7125 --seconds 5
d5x-twin dry-run moves.gcode --url http://127.0.0.1:7125            # nur prüfen
d5x-twin dry-run moves.gcode --url http://127.0.0.1:7125 --send     # prüfen und an den Mock senden
d5x-twin serve --allow-dry-run-send   # dann http://127.0.0.1:8765/docs, POST /live/connect, http://127.0.0.1:8765/live/view
python tools\make_dt2_report.py <Ausgabeordner>                      # alle Bilder und Zahlen dieses Berichts (ca. 11 min)
```
`vorschau_beispiel.html` direkt per Doppelklick öffnen (keine Installation, kein Internet nötig).

**Testanleitung für Tom am echten Drucker (später):** 1. `d5x-twin live --url http://<drucker>:7125` nur lesend; Sollposition und Twin-Lage vergleichen (Feld `deviation_mm`, sobald AP9 `d5x_kinematics` liefert). 2. Heizungen aus, referenzieren, Not-Aus griffbereit. 3. `d5x-twin dry-run` erst ohne `--send`, Bericht lesen. 4. Kurze Bewegung mit `--send` in Bettmitte, z ≥ 50 mm. 5. Erst danach Kippbewegungen (A/B) in kleinen Schritten.

## Testergebnisse
**63 Tests bestanden in 55–61 s** (29 aus DT1 unverändert grün + 34 neue; letzter Lauf auf dem Endstand `b8f543e`: 61 s), Laptop Hendrik, Python 3.12:
- Planer (10): Trapez, Dreieck und Minimum Cruise Ratio, 90°-Ecke = SCV (5 und 8 mm/s), gerader Übergang ohne Bremsen, Umkehr = 0, Lookahead über 100 Kleinstbewegungen, Leerbewegung, Kippgrenzen (reine Kippbewegung 1,35 s), Gelenktempogrenze, stetige Abtastung, DT1-Trapezmodell weiter verfügbar.
- Dynamik (12): Ruhelage = Gewicht (Riemen- bzw. Spindelkräfte, 4 Lagen inkl. Kopf- und Bettneigung, Fehler < 1e-9), **Bett = DT1-Statik `bom.leg_forces`** bei masselosen Streben (5 Neigungen), Newton bei reiner z-Beschleunigung, **Leistungsbilanz** (Antriebsleistung = Änderung der kinetischen + potentiellen Energie) entlang einer Kipp- und Neigebewegung, **Nachrechnung DYNAMIK_v12** (4,9 / 11,1 / 2,1 / 1,8 N), Motormodell = `bom.motor_model`, Überlast wird gemeldet, Zuladung, Massenmodell mit Ersatzmassen.
- Live (5) gegen den Mock: Abfrage und Lage aus der Vorwärtskinematik (Abweichung < 0,01 mm), nicht erreichbarer Drucker, Trockenlauf lehnt Heizen/Extrusion/Werkzeugwechsel/Referenzfahrt/Unerreichbares ab und **sendet nichts**, Heizung an bzw. nicht referenziert → Ablehnung, nur Prüfen ohne Freigabe, Senden mit Freigabe und Mitverfolgen über den Websocket.
- Dienst (5): `POST /dynamics`, `/live/*` gegen den Mock, Senden nur mit Dienst-Freigabe, I1-Erweiterung optional, OpenAPI enthält die neuen Pfade.
- Vorschau (2): HTML ohne externe Skripte, Strichmodell und CAD-Körper, Markierungen.

## Commits
- `bf681be` DT2: dynamics, Klipper-like planning, print preview, live connection
- `b8f543e` DT2: report ERGEBNIS_DT2.md, preview canvas follows its box (Bericht als Kopie im Repo; Vorschau passt die WebGL-Fläche an ihre Box an)
- Bundle `Software/Backups/d5x-twin_dt2-dynamik-live_2026-12-02.bundle` (`dt1-twin-kern..dt2-dynamik-live`, `git bundle verify` ok)

## Berührte Schnittstellen
- **I1** nur erweitert: optionaler Abschnitt `dynamics`, `schema_version` 1.1.0, neue Einträge in `placeholders`. Bestehende Felder unverändert; Dateien ohne `dynamics` bleiben gültig, der Twin nimmt dann die Standardwerte aus `machine_v12.dynamics_v12()`. `d5x_machine.json` und `schema.json` liegen hier bei.
- **HTTP-Dienst des Twins** (Slicer-Schnittstelle, `openapi.json`): neue Pfade, bestehende unverändert. `/simulate` liefert zusätzlich `plan`, `normal_bed`, `tool`, `phase`, `speed`, `carriage_v/a`, `slider_v/a` je Abtastpunkt; Dauer jetzt nach Klipper-Planung (mit `options.planner="trapezoid"` wie DT1).
- **I3** nicht festgelegt; der Parser nutzt weiter die vorläufigen A/B-Bettwinkel und den Kommentar `; D5X_AXIS i j k`.

## Schnittstellenwünsche
1. **I1**: Abschnitt `dynamics` (Schema 1.1.0) bitte so übernehmen; besonders `planner` (Grenzen, die Slicer-Zeitschätzung, Twin und Klipper-Modul gleich nutzen sollen) und `lumped_masses`.
2. **AP9 (Klipper-Modul)**: Statusobjekt **`d5x_kinematics`** mit `carriage_z[6]` (Gelenkhöhe in Weltkoordinaten, mm, Reihenfolge A1 A2 B1 B2 C1 C2), `slider[3]` (Drehgelenkhöhe relativ zum ebenen Bett, mm), `bed_angles[2]`, `tool_axis[3]` (Bettkoordinaten), `tool`. Dann zeigt der Twin die **gemessene** Lage (Vorwärtskinematik) statt nur der Sollposition. Außerdem `toolhead.position` = [X, Y, Z, E, A, B].
3. **I3**: Werkzeugachse als `I J K` (DT1-Vorschlag) statt Kommentar; reine A/B-Bewegungen: F wird ignoriert, es gelten die Kippgrenzen aus I1 `dynamics.planner` (so plant der Twin jetzt).
4. **Stückliste (F6)**: bei Kaufteilen Masse und bei Motoren Induktivität und Rotorträgheit eintragen (Spalte „Masse“), dann ersetzt `update-bom`/`mass-props` die Platzhalter automatisch.

## Offene Fragen und Annahmen
| Nr | Frage | Optionen | Annahme (so umgesetzt) | betroffene Pakete |
| --- | --- | --- | --- | --- |
| DT2-F1 | Soll das Klipper-Modul die Gelenkstellungen als Objekt `d5x_kinematics` melden? | [ ] A ja, Felder wie im Mock (Schnittstellenwunsch 2) · [ ] B nein, Twin rechnet nur aus `toolhead.position` · [ ] Sonstiges | A; B ist als Rückfallebene eingebaut | DT2, AP9 |
| DT2-F2 | Reihenfolge der Zusatzachsen in `toolhead.position`? | [ ] A [X, Y, Z, E, A, B] · [ ] B eigene Felder im Objekt `d5x_kinematics` · [ ] Sonstiges | A | DT2, AP9, I3 |
| DT2-F3 | Planergrenzen als Startwerte: max. 3000 mm/s², 300 mm/s, SCV 5 mm/s, Minimum Cruise Ratio 0,5, Bettkippen 8 °/s und 80 °/s², Kopfneigen 20 °/s und 200 °/s², Winkelsprung an Ecken 1 °/s, Wagen 1000 mm/s, Schlitten 50 mm/s – passen sie? | [ ] A ja, bis Input-Shaper-Messung am Drucker · [ ] B andere Werte: … · [ ] Sonstiges | A (`assumed: true` in I1) | DT2, AP9, Slicer (Zeitschätzung) |
| DT2-F4 | Massen der Kaufteile ohne CAD-Volumen: INDX Smart Head + Werkzeug 345 g, MGN15H 100 g, CPAP-Kanäle 30 g, Führungsbogen 10 g, Anteil Kopfversorgung 150 g – wiegen oder Datenblatt? | [ ] A Tom wiegt/liefert Datenblattwerte · [ ] B Annahmen behalten · [ ] Sonstiges | B bis Werte vorliegen | DT2 |
| DT2-F5 | Welcher 60-mm-Motor genau (Hersteller/Typ)? Induktivität 3,6 mH (DT1) oder 3,3 mH (LDO-42STH60-2004BH, DYNAMIK_v12), Rotorträgheit 8,2e-6 oder 12e-6 kg m²? | [ ] A LDO-42STH60-2004BH · [ ] B anderer: … · [ ] Sonstiges | DT1-Werte (Einfluss auf die Grenzen nur 2–3 %) | DT2, DT1 |
| DT2-F6 | Reibung je Wagen 3 N und je Bettschlitten 5 N? | [ ] A ja · [ ] B am Drucker messen (Strom bei Konstantfahrt) · [ ] Sonstiges | A | DT2 |
| DT2-F7 | Trockenlauf am echten Drucker: reichen Whitelist G0/G1/G4/G90/G91/M400, 50 mm/s und 500 mm/s²? Werkzeugwechsel später zulassen? | [ ] A ja, so lassen · [ ] B Werkzeugwechsel nach Andock-Simulation zulassen · [ ] C strengere Grenzen: … · [ ] Sonstiges | A | DT2, AP2 (Anteach), AP9 |
| DT2-F8 | Moonraker-Zugang: ohne Anmeldung im LAN (vertrauenswürdige Clients) oder mit API-Schlüssel? | [ ] A ohne (feste Adresse, H4) · [ ] B API-Schlüssel (wird nur übergeben, nie gespeichert) · [ ] Sonstiges | A; B wird unterstützt | DT2, AP Druckeranbindung |
| DT2-F9 | Vorschau-Technik für den Slicer: reicht die HTML-Vorschau (plotly, 8 MB) als Twin-Werkzeug, oder soll AP-Vorschau im Slicer die Daten (`/simulate`, `/dynamics`) selbst in OpenGL zeichnen? | [ ] A HTML nur für Twin/Prüfung, Slicer zeichnet selbst · [ ] B HTML auch im Slicer einbetten · [ ] Sonstiges | A | DT2, Slicer-Vorschau (E10) |

Übernommene Annahmen aus DT1 (unverändert offen, dort gefragt): Bettmotor 45 Ncm / 1,5 A / 2,8 mH (DT1-F2), Mikroschritte 16, Endlagen −120/+150,2, Gelenkkegel 55°/40°. Neu angenommen (alle mit `assumed: true` in I1): Dichte CFK-Rohr 1,55 g/cm³, PA-CF und Silikon 1,2 g/cm³, Scheiben-/Spindel-/Kupplungsträgheit als Vollzylinder aus Stücklistenmaßen (obere Schranke), Riemen 0,022 kg/m (BRECO laut kraft12), E-Modul CFK-Rohr 110 GPa, Spindelwirkungsgrad 0,9 in beide Richtungen (konservativ).

## Dateien in diesem Ordner
| Datei | Inhalt |
| --- | --- |
| `vorschau_beispiel.html` | interaktive 3D-Vorschau des Beispiels (ohne Installation öffenbar) |
| `bilder/DT2_vergleich_dynamik_v12.png` | Vergleich mit DYNAMIK_v12 (Bericht, Nachrechnung, Stand 0112) |
| `bilder/DT2_kraefte_beispiel.png` | Armkräfte, Riemenkräfte, Motorauslastung, Spindelkräfte über der Zeit |
| `bilder/DT2_planer_zeitverlauf.png` | Bahntempo, Wagen- und Schlittentempo (Klipper-Planung) |
| `bilder/DT2_motorgrenze_bett.png` | motorbegrenzte Beschleunigung über dem Bett |
| `bilder/DT2_bett_zuladung.png` | Auslastung Bettmotor beim Kippen über der Zuladung |
| `bilder/DT2_pose_spitzenlast.png` | Lage mit der größten Motorauslastung, Arme nach Kraft eingefärbt |
| `dynamik_beispiel.json`, `dt2_report_data.json` | Zahlen zu Beispiel und Studien |
| `d5x_machine.json`, `schema.json`, `openapi.json` | Schnittstellendateien (I1 1.1.0, HTTP-Dienst) |
| `code/` | komplettes Paket `d5x_twin` (Branch `dt2-dynamik-live`), ersetzt nach Prüfung `DT1/code` |

## Pull Request
Nicht möglich – keine GitHub-Zugangsdaten. Code im lokalen Repo `C:\dev\d5x-twin` (Branch `dt2-dynamik-live`), als Bundle in `Software/Backups/` und als Kopie in `code/`.
