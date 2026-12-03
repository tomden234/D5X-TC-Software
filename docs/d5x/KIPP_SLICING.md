# Kipp-Slicing und I3-G-Code (AP8)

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
