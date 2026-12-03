# Kipp-Slicing und I3-G-Code (AP8)

> **Ruht seit 2026-12-03.** Tom hat das Bettkippen verworfen und den Kopf vorerst gerade gestellt (Delta auf Tempo).
> Der Code bleibt gebaut und getestet (mit der archivierten I1 `src/d5x/tests/data/d5x_machine_v12_tilt.json`),
> die Oberfläche zeigt ihn nur, wenn I1 Kippen erlaubt (`src/d5x/MachineFeatures.hpp`). Stand davor: Branch `archiv-kippen`.

Stand: 2026-12-02. Code: `src/d5x/kinematics/`, `src/d5x/tilt/`, `src/d5x/tools/d5x_tilt_slice.cpp`,
Tests `src/d5x/tests/`. Lizenz AGPL-3.0. Nur mit `-DD5X_ENABLE=ON` gebaut; keine Orca-Datei geändert.

## Ablauf
1. **Plan (I5):** Je Objekt eine Kette von Kippbereichen. Gelesen werden
   - der **AP7-Analysebericht** (Entwurf 0.1.0, `schema: d5x.i5.analysis_report`): `tilt_plan.segments[]`
     sind Höhenbänder `z_from…z_to`, in denen die Schichten senkrecht auf `build_direction` stehen.
     AP8 legt den Übergang deshalb **unter** `z_from`: Die Endebene des Fächers geht durch den tiefsten
     Punkt (entlang der neuen Richtung) des Teils oberhalb `z_from`, sodass das ganze Band mit seiner
     Richtung gedruckt wird. Bänder mit gleicher Richtung werden zusammengefasst; ein Segment mit
     `verdict.fallback = supports_at_0deg` oder `feasibility.level = red` führt zum Rückfall (0° + Support).
   - der ältere **AP8-Stub** (`schema: d5x-i5-analysis`, `src/d5x/tilt/i5_stub/`): Bereich k beginnt an
     der Schichtebene `x · d(k-1) = start.offset_mm` von Bereich k-1 (der Übergang beginnt dort).
2. **Zerlegen ohne Lücke und ohne Doppelmaterial:** Zwischen zwei Bereichen liegt ein **Fächer**:
   alle Schichtebenen enthalten eine Scharnierlinie L außerhalb des Teils (in der letzten Schicht
   von Bereich k-1, auf der Seite, zu der sich das Teil neigt). Ebene ψ = Ebene 0 um ψ um L gedreht,
   ψ = 0 … Δ; die letzte Ebene steht senkrecht auf d(k). Teil = unter Ebene 0 (Bereich k-1)
   + zwischen Ebene 0 und Ebene Δ (Fächer) + über beiden (Bereich k). Keine Treppenstufen, die
   Volumensumme wird geprüft (Abweichung < 0,1 %).
3. **Slicen mit Orca:** Jedes Stück wird in sein eigenes System gedreht (Aufbaurichtung = +z) und
   mit der unveränderten Orca-Pipeline geslict (Wände, Füllung, Naht, Rückzug, Kühlung, Tempo) –
   das Muster der Orca-Belt-Kette. Der Fächer wird vorher in Polarkoordinaten um L in eine Platte
   abgebildet: `(r, s, ψ) → (r, −s, R_ref·ψ)`; in jeder Schichtebene ist das eine Isometrie, gerade
   Bahnen bleiben gerade. Die echte Schichtdicke ist keilförmig `t(r) = r·sin(Δ/N)`; die Extrusion
   jedes Segments wird mit `t(r̄)/h` skaliert, das Tempo bei dickeren Stellen so gesenkt, dass der
   Volumenstrom des Orca-Plans nicht überschritten wird. N (Schichtzahl) und der Abstand von L
   werden so gewählt, dass `t` zwischen `min_layer_height` und `max_layer_height` des Profils bleibt.
4. **Posen (R1-F9):** Werkzeugachse = Aufbaurichtung d (Bettsystem). Das Bett kippt um
   `β = min(Winkel(d, ez), Bettgrenze)` entlang der kleinsten Drehung, die d senkrecht stellt; der
   Kopf übernimmt den Rest in derselben senkrechten Ebene. Die parasitäre Gierdrehung des 3-PRS
   wird zurückgeführt (Fixpunkt). Bettgrenze = I1 `bed.tilt_max` − 0,5° (29,5°).
5. **RTCP im Slicer (R1-F10):** `X Y Z = p + R · p_bett` mit der 3-PRS-Lösung (geschlossen, gleiche
   Gleichungen wie der Twin, Lösung wie AP9 `kin_d5x.c`), parasitäre Verschiebung bis 28 mm.
   Abweichung zum Twin: 3·10⁻¹³ mm (Test `d5x_kinematics`).
6. **Interpolation (I3, AP9-F3):** Die Firmware interpoliert XYZ linear in Welt, A/B linear und die
   Kopfachse linear in (sin P cos Q, sin P sin Q). Bewegungen, bei denen sich die Pose ändert
   (Fächer-Schichtwechsel, Übergänge zwischen Stücken), werden rekursiv geteilt, bis die
   interpolierte Düsenspitze im Bettsystem ≤ 0,01 mm von der Sollbahn abweicht, die Achse ≤ 0,05°
   und der Winkelschritt ≤ 2°. Innerhalb eines Stücks mit fester Pose bleibt jede Orca-Bewegung eine Zeile.
7. **Twin-Prüfung (I3 §3.4):** Jede Pose wird über `POST /reachable_path` geprüft (Bettsystem,
   Werkzeugachse, A/B je Wegpunkt; Wegpunkte im Abstand ≤ 5 mm, dazwischen tastet der Twin alle 5 mm
   bzw. 1° ab; Kollision mit den CAD-Hüllen an). Lehnt der Twin ab, wird die nächste Aufteilung
   versucht (weniger Bett, mehr Kopf, 5°-Raster bis zur Kopfgrenze aus I1 `target_head_tilt` am
   größten Radius des Teils). Passt keine, wird das Objekt **mit 0° und normalem Support** gedruckt
   (Kopfzeile `FALLBACK …`, Bericht). Ohne erreichbaren Twin wird nie gekippt
   (`--allow-unchecked` nur für Entwicklung, Kopfzeile „do not print“).
8. **Ausgabe I3 v0.1:** Kopfzeilen, Start-G-Code des Profils (`PRINT_START`), `G90`, `M83`,
   `D5X_TILT ON`, alle Bewegungen mit `X Y Z` (Welt) und `A B P Q` (nur bei Änderung, nach
   `D5X_PARK_BED` wieder vollständig), `D5X_PARK_BED` vor jedem `T0…T7` mit Anfahrt von oben,
   am Ende Rückzug, Anheben entlang der Werkzeugachse, `D5X_TILT OFF`, dann `PRINT_END`.

## Kommandozeile
```powershell
# Profil auflösen (einmal): Orca-CLI exportiert die vollständigen Einstellungen
orca-slicer.exe --datadir <tmp> --load-settings "<D5X-TC 0.4 nozzle.json>;<0.20mm Standard @D5X-TC.json>" `
  --load-filaments "<Generic PLA @D5X-TC.json>" --slice 0 --outputdir <tmp> --export-settings settings.json <beliebiges.stl>
# Twin-Dienst starten (eigenes Terminal)
C:\dev\venvs\d5x\Scripts\d5x-twin.exe serve
# Kippen
build\src\Release\d5x_tilt_slice.exe --settings settings.json --machine resources\d5x\machine\d5x_machine.json `
  --knee 12,15,20,45,0 --plan src\d5x\tilt\i5_stub\examples\knee_45_x.i5.json `
  --out knie.gcode --report knie.json --path-csv knie.csv --write-model knie.stl
# eigenes Modell mit AP7-Bericht: --model teil.stl --plan teil_i5.json ; ohne Kippen: --no-tilt
# Rundlauf gegen den Twin
C:\dev\venvs\d5x\Scripts\python.exe src\d5x\tests\i3_roundtrip.py knie.gcode knie.csv --simulate
```
Rückgabewert: 0 gekippt bzw. flach, 3 Rückfall auf 0° mit Support, 1 Fehler, 2 Aufruf falsch.

## Grenzen (Stand AP8)
- Nur Kippketten (ein Ast je Objekt, Bereiche nacheinander); Verzweigungen (Y-Formen) brauchen
  mehrere Ketten (AP7/AP10).
- Bahnen innerhalb einer Schicht haben feste Pose; kontinuierlich wechselnde Orientierung beim
  Extrudieren (gekrümmte Schichten) ist AP10.
- Kollision mit dem bereits gedruckten Teil prüft `/reachable_path` nicht (nur Maschine gegen
  Maschine/Bett/Kammer); siehe Schnittstellenwunsch im AP8-Ergebnis.
- Mehrere Objekte in einem Druck: das Werkzeug verarbeitet ein Objekt je Aufruf.
- Grenzflächen zwischen Stücken werden von Orca als Deck-/Bodenschichten (Vollfüllung) gedruckt.

# Dynamisches Kippen (AP10)

AP8 gibt jeder Bewegung die Pose ihrer Schicht: im Fächer springt die Aufbaurichtung einmal je Schicht
(beim Schichtwechsel, in einer kurzen Fahrt), in den starren Stücken ist sie fest. Die Firmware müsste
dann bei jedem Schichtwechsel Bett und Kopf in einem Ruck nachführen und an den Übergängen halten
(Sprung der Winkelrate > `angular_corner_velocity`). AP10 (R1-F14: direkt dynamisch) macht daraus
**glatte Winkelverläufe über der Druckzeit**: Bett und Kopf kippen kontinuierlich, während gedruckt wird.

Ablauf (`src/d5x/dynamics/TiltDynamics.*`, eingehängt in `TiltSlicer.cpp`, `Emitter::finalize`):
1. Der Emitter zeichnet das Programm zuerst auf (Textzeilen, G1-Endpunkte mit AP8-Sollpose) und
   schreibt es danach – unverändert (`--no-dynamic`, AP8) oder geglättet.
2. **Kanäle** A, B (Bettwinkel) und I, J (Projektion der Kopfachse, sin P·cos Q / sin P·sin Q – derselbe
   Raum, in dem die Firmware interpoliert, AP9-F3) werden über der **nominalen Druckzeit** (Dauer je
   Bewegung = Weg relativ zum Bett / F; Fahrten höchstens mit `max_velocity`) mit **drei hintereinander
   geschalteten zentrierten gleitenden Mittelwerten** der Breiten T1, T1/2, T1/4 geglättet. Für einen
   Sprung D gilt dann |Rate| ≤ D/T1, |Beschleunigung| ≤ D/(T1·T2), |Ruck| ≤ D/(T1·T2·T3) (ruckbegrenzt,
   S-Kurve). Harte Grenzen (`D5X_TILT ON/OFF`, `D5X_PARK_BED`, `T0…T7`) trennen die Glättung.
3. **Prüfung** am geglätteten Verlauf (Zeitraster 5 ms): Kipprate/-beschleunigung/-ruck des Betts
   (|(dA/dt, dB/dt)|), dieselben Größen der Kopfachse, Schlittengeschwindigkeit (3-PRS, geschlossen).
   Grenzen: I1 `dynamics.planner` (8 °/s, 80 °/s², Kopf 20 °/s, 200 °/s², Schlitten 50 mm/s; Ruck nicht in
   I1: Annahme 10 × Beschleunigung je s), begrenzt durch die **Zuladungstabelle des Twins**
   (`resources/d5x/machine/d5x_tilt_limits.json`, Masse und Schwerpunkt des fertigen Teils).
   Verletzung → zuerst den Filter dieses Abschnitts verbreitern (solange die Achse innerhalb der
   erlaubten Abweichung von der Schichtorientierung bleibt), dann die Bewegungen mit der
   Orientierungsänderung verlangsamen (F-Faktor).
4. **Abweichung**: Die Werkzeugachse weicht beim Extrudieren höchstens um die erlaubte Abweichung von
   der Soll-Orientierung desselben Augenblicks ab (gemessen entlang der Bahn alle 10 ms). Ist sie zu groß,
   wird der Filter verkleinert, zuletzt die Orientierungsänderung in langsameren Fahrten untergebracht.
5. **RTCP bleibt exakt:** X Y Z (Welt) werden für jeden Punkt aus den geglätteten Bettwinkeln neu
   gerechnet; die Düsenspitze bleibt auf der geschnittenen Bahn im Bettsystem. Bewegungen werden wie in
   AP8 unterteilt, bis die Firmware-Interpolation ≤ 0,01 mm von der Bahn abweicht.
6. **Regler Qualität ↔ Zeit (E6)**, aus I5 `settings.quality` oder `--quality`:

   | Qualität | Filterbreite T1 | geplante Grenzen | erlaubte Achsabweichung |
   | --- | --- | --- | --- |
   | 0 (Zeit) | 4 s | 100 % | 3° |
   | 0,5 | 1,26 s | 75 % | 2° |
   | 1 (Qualität) | 0,4 s | 50 % | 1° |

   Zeit: breite Glättung, Bett und Kopf laufen fast gleichförmig durch den Übergang, keine
   Verlangsamung. Qualität: die Orientierung folgt den Schichten enger und die Antriebe werden sanfter
   bewegt; große Winkelsprünge kosten dann Zeit (Verlangsamung).

Kommandozeile (zusätzlich zu AP8):
```powershell
build\src\Release\d5x_tilt_slice.exe ... --quality 0.5        # Standard: aus I5, sonst 0,5
  --no-dynamic                                                # AP8-Ausgabe (Winkel je Schicht)
  --tilt-limits resources\d5x\machine\d5x_tilt_limits.json    # Standard, wenn vorhanden; --no-tilt-limits
  --smooth-time 2 --rate-fraction 0.8 --max-dev 1.5            # Einzelwerte statt E6-Abbildung
# Zuladungstabelle neu rechnen (Twin, ca. 15 min)
C:\dev\venvs\d5x\Scripts\python.exe src\d5x\tools\make_tilt_limits.py --out resources\d5x\machine\d5x_tilt_limits.json
# Auswertung im Twin: erst mit der Firmware planen (D5X-Klipper, scripts/d5x/plan_i3.py), dann
C:\dev\venvs\d5x\Scripts\python.exe src\d5x\tools\ap10_twin_eval.py --plan plan.json --csv teil.csv --report teil.json `
  --out eval.json --series eval.npz --collision
```
Bericht (`--report`): Abschnitt `dynamic` (Grenzen, Zuladung, Filterbreiten, Spitzenwerte nach der
Glättung, Abweichung, nominale Zeit vorher/nachher, verlangsamte Bewegungen). Pfad-CSV zusätzlich:
`t_nominal`, Sollpose `a_target … Q_target`, Soll-Achse, `dev_deg`, `feed_scale`.

## Grenzen (Stand AP10)
- Die Glättung ändert nur die Orientierung, nicht die Bahn: gekrümmte (nichtplanare) Schichten und
  Kippen innerhalb einer Schicht mit wechselnder Richtung (z. B. Kuppel mit Überhang rundum) sind nicht
  umgesetzt.
- Die nominale Zeit kennt keine Beschleunigungsphasen (die echte Zeit ist länger, die echten Raten
  deshalb kleiner); harte Grenzen sichert die Firmware (Look-ahead, AP9/AP10).
