# CMYK-ähnlicher Farbdruck mit Wechselschichten (AP12, Basisversion)

Mischfarben entstehen beim D5X-TC, indem dünne Schichten (0,08–0,12 mm) verschiedener Filamente
übereinander gedruckt werden. An der Wand sieht man aus normalem Abstand keine Streifen mehr,
sondern eine Mischfarbe. OrcaSlicer 2.5.3 bringt dafür „Mixed Filament“ mit (ein zusätzlicher
Filament-Slot aus 2–n echten Filamenten mit Verhältnis). AP12 baut darauf auf und ergänzt:

| Baustein | Datei | Zweck |
| --- | --- | --- |
| Farbmodell | `src/d5x/cmyk/MixModel.*` | Welche Farbe ergibt ein Rezept an der Wand und auf der Oberseite? |
| Filamentsatz | `src/d5x/cmyk/FilamentSet.*`, `resources/d5x/cmyk/*.json` | Filamente auf T0–T7 + Modellparameter, eine Datei je Satz |
| Rezeptlöser | `src/d5x/cmyk/RecipeSolver.*` | Zielfarbe → Rezept, Regler „Farbtreue ↔ wenig Wechsel“ (G7) |
| Schichtplaner | `src/d5x/cmyk/MixPlanner.*` + Einhängepunkt in `ToolOrdering.cpp` | Welches Werkzeug druckt welche Schicht; weniger Werkzeugwechsel |
| Kosten | `src/d5x/cmyk/CostModel.*` | Zeit (14 s je Wechsel + 3 s Priming) und Abfall (13 mg je Wechsel) |
| Full Spectrum | `src/d5x/cmyk/FullSpectrum.*` | Welche Grundfilamente? Palette aus bis zu 24 möglichst verschiedenen Mischfarben |
| Kalibrierung | `src/d5x/cmyk/Calibration.*` | Kalibrierdruck erzeugen, Messwerte einlesen, Modell anpassen |
| Orca-Anbindung | `src/d5x/cmyk/OrcaMixedSlots.*` | Rezepte → Orca-Optionen `filament_mixed_*` |
| Kommandozeile | `src/d5x/cmyk/tools/d5x_cmyk_cli.cpp` | alle Funktionen ohne Oberfläche (JSON rein, JSON raus) |
| Python-Werkzeuge | `src/d5x/cmyk/tools/*.py` | Testmodelle, Slicen mit Orca, Wechselzähler, Bilder |

Eine Oberfläche (Farbeditor, Regler) baut AP4; AP12 liefert die Rechenkerne und Formate dafür.

## 1. Begriffe
- **Filamentsatz**: die Filamente, die gerade auf den Werkzeugen stecken (z. B. T0 Cyan, T1 Magenta,
  T2 Gelb, T3 Schwarz, T4 Weiß), mit gemessenen Farben und Deckkraft. Datei
  `*.json` nach `resources/d5x/cmyk/filamentsatz.schema.json`.
- **Rezept**: `T0:1 T2:2` heißt „je Zyklus 1 Schicht T0 und 2 Schichten T2“ (Verhältnis 1:2, Zyklus 3).
  Zyklen bis 10 Schichten (Orca rundet Verhältnisse auf Nenner ≤ 10), bis 3 Komponenten (einstellbar bis 4).
- **Mixed-Filament-Slot**: so speichert Orca ein Rezept (Filament 9, 10, … nach den 8 echten).
  Filament n wird auf dem D5X-TC von Werkzeug T(n−1) gedruckt.
- **Toleranz** (Schichtplaner): um wie viele Schichthöhen eine Komponente vorübergehend „zu viel“
  gedruckt werden darf, damit ein Werkzeug, das in der Schicht ohnehin dran ist, mitbenutzt wird.

## 2. Schritt für Schritt: Filamentsatz kalibrieren
Ohne Kalibrierung rechnet AP12 mit angenommenen Farben (Etikettfarben) und Modellwerten; die
Vorhersage liegt dann laut Simulation im Mittel ~5 ΔE00 daneben. Nach der Kalibrierung < 1 ΔE00
(Simulation mit Messrauschen ±1/255). Ablauf (Druck ≈ 5 h laut Orca-Schätzung mit Orca-Verhalten,
davon ~2 h Werkzeugwechsel – 476 Wechsel, ≈ 6 g Prime-Abfall; 20–30 min Messen):

1. **Filamentsatz anlegen.** Vorlage kopieren und Farben/Namen anpassen:
   `resources/d5x/cmyk/filamentsatz_cmykw_standard.json` → z. B. `meinsatz.json`
   (Werkzeug, Name, Material, Etikettfarbe `color`). Alle Filamente einer Mischung müssen dasselbe
   Material und dieselbe Düse haben.
2. **Kalibrierdruck erzeugen.**
   ```powershell
   $cli = "build\src\d5x\cmyk\Release\d5x_cmyk_cli.exe"
   python src\d5x\cmyk\tools\make_cmyk_testmodels.py --cli $cli --set meinsatz.json --out C:\temp\ap12
   ```
   Ergebnis in `C:\temp\ap12\kalibrierung\`: `kalibrierplan.json` (56 Felder bei 5 Filamenten),
   Bauteile (`patch_*.stl`), `assemble_list.json`, `orca_mixed.json`, `messwerte_vorlage.json`.
   Das Bild `AP12_kalibrierplatte.png` zeigt die Anordnung: **W-Felder** (stehende Plättchen 16 × 3 × 12 mm,
   reine Filamente, alle Paare 1:3, 1:1, 3:1, CMY 1:1:1) und **D-Felder** (Deckkraft-Treppen: 1, 2, 3, 5
   Schichten eines Filaments auf einem Sockel in Kontrastfarbe).
3. **Slicen und drucken.**
   ```powershell
   python src\d5x\cmyk\tools\slice_with_orca.py --orca build\src\Release\orca-slicer.exe --repo . `
          --model C:\temp\ap12\kalibrierung --out C:\temp\ap12\kalib_gcode --export-3mf
   ```
   Die 3MF (`model.3mf`) lässt sich in D5XSlicer öffnen und prüfen; der G-Code geht wie gewohnt an
   den Drucker. Schichthöhe 0,1 mm (wie später beim Farbdruck), erste Schicht 0,2 mm.
4. **Messen.** Bei gleichmäßigem, neutralem Licht (Tageslicht/D65-Lampe, keine Spiegelung):
   - Wandfelder: Vorderseite, aus ≥ 30 cm, damit die Streifen verschwimmen;
   - Deckkraft-Treppen: Oberseite.
   Am besten mit einem Farbmessgerät (sRGB-Ausgabe). Mit Handykamera: Graukarte oder das weiße
   Filament-Feld mitfotografieren, Weißabgleich darauf, dann je Feld den Mittelwert einer Fläche
   ablesen (Bildbearbeitung, Pipette mit Mittelwert 5 × 5 Pixel oder größer). Werte als `#RRGGBB`
   in `messwerte_vorlage.json` bei `color` eintragen (fehlende Felder `null` lassen).
5. **Anpassen.**
   ```powershell
   & $cli calib-fit --set meinsatz.json --plan C:\temp\ap12\kalibrierung\kalibrierplan.json `
         --measurements C:\temp\ap12\kalibrierung\messwerte_vorlage.json --date 2026-12-10 --out fit.json
   ```
   `fit.json` enthält `mean_de00_before/after`, die Abweichung je Feld und unter `fitted_set` den
   kalibrierten Filamentsatz (gemessene Farben, Exponent `n`, `td_mm` je Filament, Kalibrierdatum).
   Diesen Teil als neue Filamentsatz-Datei speichern. **Prüfen:** mittlerer ΔE00 nach dem Anpassen
   sollte unter ~3 liegen; einzelne Ausreißer > 6 deuten auf Messfehler (Spiegelung, Schatten).
6. **Bei Filamentwechsel** (andere Marke/Farbe) nur den betroffenen Satz neu kalibrieren. Je Satz eine Datei.

## 3. Farben drucken (Basisversion, ohne eigene Oberfläche)
1. Zielfarben als JSON (`{"targets":[{"name":"Orange","color":"#E87722"}]}`) und Rezepte berechnen:
   `& $cli solve --set meinsatz.json --targets ziele.json --slider 0.3 --out rezepte.json`
   (`--slider` 0 = nur Farbtreue, 1 = möglichst wenige Wechsel; `--max-components 2` für einfachere Rezepte).
2. Orca-Slots erzeugen: `& $cli orca-config --set meinsatz.json --recipes rezepte.json --out orca_mixed.json`.
   Reine Farben (ein Filament) brauchen keinen Slot. Für den Farbeditor/3MF (AP4-Format):
   `& $cli export-ap4 --set meinsatz.json --recipes rezepte.json --out mix_recipes.json`.
3. In D5XSlicer: die Slots wie in `orca_mixed.json` anlegen – Orca 2.5.3, Filamentliste →
   „Add Mixed Filament“ (Dialog „Select Mixed Materials“: höchstens 3 Materialien, nur gleicher
   Filamenttyp, Verhältnis eintragen) – oder über die Kommandozeile (`slice_with_orca.py`, Optionen
   `--filament-mixed-*=…`) und `--export-3mf`. Der Löser nutzt deshalb standardmäßig höchstens 3 Komponenten.
   Bauteile/Bemalung den Slots zuordnen. Schichthöhe 0,08–0,12 mm; „Mixed color sublayer“ aus.
4. Nach dem Slicen: Orcas Vorschau zeigt Werkzeugwechsel und Zeit (das D5X-Profil rechnet 14 s je
   Wechsel). Genauer, mit Abfall: `python src\d5x\cmyk\tools\gcode_stats.py plate_1.gcode --set meinsatz.json`.

## 3a. „Full Spectrum“: viele Farben aus wenigen Grundfilamenten
Das ist derselbe Druckmodus (dünne Wechselschichten), nur ohne vorgegebene Zielfarben:
1. **Grundfarben wählen.** Alle vorhandenen Filamente (bis 8) als Filamentsatz eintragen, Farben des Modells
   als Ziele; das Programm prüft jede Auswahl und nennt die besten fünf mit Farbfehler:
   `& $cli primaries --set meinsatz.json --targets ziele.json --count 5`
   Faustregel: Cyan, Magenta, Gelb, Weiß, Schwarz sind die Basis; Rot, Grün, Blau auf T5–T7 machen kräftige Farben satter.
2. **Palette erzeugen.** `& $cli palette --set meinsatz.json --out rezepte.json` liefert bis zu 24 Mischfarben, die
   untereinander möglichst verschieden sind (OrcaSlicer erlaubt höchstens 32 Filamente: 8 echte + 24 gemischte).
   `--count`, `--min-de` (Mindestabstand ΔE00), `--max-run` (längster Streifen einer Farbe, Standard 4 Schichten),
   `--tools 0,1,2,4` (nur diese Werkzeuge). Die ersten Farben decken den Farbraum grob ab, spätere verfeinern ihn.
3. **In den Slicer bringen** wie in Abschnitt 3 ab Schritt 2 (`orca-config`, `export-ap4`). Die Reihenfolge der
   Schichten je Farbe steht im Feld `sequence`, unten zuerst; gedruckt wird sie mit `T0` bis `T7`.
4. **Musterkarte drucken.** `make_cmyk_testmodels.py` legt `vollspektrum/` an (24 Klötzchen 12 × 8 × 12 mm); slicen mit
   `slice_with_orca.py --model …\vollspektrum`. Vorschau am Bildschirm: Bild `AP12_vollspektrum.png` und in Orca die
   Anzeigefarbe der Mixed-Slots (= vorhergesagte Wandfarbe).

Unterschied zu **HueForge**: HueForge schichtet von unten nach oben für ein Relief, das man von oben ansieht (Farbe
durch Lichtdurchlass, wenige Wechsel im ganzen Druck). Full Spectrum mischt an den **Seitenwänden** mit einem Wechsel
fast jede Schicht. AP12 rechnet Oberseiten nur als Vorhersage mit (TD-Modell); ein eigener HueForge-Reliefmodus fehlt noch.

## 4. Algorithmen
### 4.1 Farbmodell
- **Wand (Streifen):** Yule-Nielsen-Mittel je Kanal im linearen RGB:
  `R = (Σ aᵢ · Rᵢ^(1/n))ⁿ`, `aᵢ` = Anteil der Schichten von Filament i. `n = 1` wäre reines Mitteln
  der Farben; größeres `n` bildet ab, dass Licht durch die durchscheinenden Nachbarstreifen läuft
  (dunkler, „subtraktiver“, z. B. Cyan + Gelb → sattes Grün statt Graugrün). Startwert `n = 3`
  (Prusa ColorMix für Prusament PLA, R1 [Q54]); die Kalibrierung bestimmt `n` je Filamentsatz.
- **Wandmodell `prusa_fdm` (Standard, „Hybrid“):** Auf das Yule-Nielsen-Ergebnis kommen die Korrekturen aus
  [prusa-fdm-mixer](https://github.com/prusa3d/prusa-fdm-mixer) (MIT, Stand `bc3e3efb`): Helligkeit,
  Sättigung und Farbton im Cyan-Bereich, angepasst an Colorimeter-Messungen gedruckter PLA-Mischungen
  (Prusa XL). Im Filamentsatz steht `model.type` = `prusa_fdm` oder `yule_nielsen_rgb` (ältere Sätze).
  Die Werte der Filamentfarben bleiben Annahmen, bis der eigene Satz kalibriert ist. Schwäche des
  Originals, hier übernommen: Ein dritter Anteil nahe 0 schaltet die Korrektur fast ab.
- **Vergleich mit Prusas Messdaten** (`d5x_cmyk_cli validate`, ΔE00 Median / Mittel / Max):

  | Daten | Mischung | Anzahl | nur Mittelwert (n = 1) | Yule-Nielsen n = 3 | `prusa_fdm` |
  | --- | --- | --- | --- | --- | --- |
  | Anpassungssatz | 2 Farben | 106 | 14,5 / 14,8 / 36,0 | 8,1 / 9,3 / 25,0 | 6,4 / 7,2 / 20,1 |
  | Anpassungssatz | 3 Farben | 15 | 15,8 / 18,2 / 26,3 | 13,0 / 11,8 / 20,3 | 10,4 / 9,9 / 17,4 |
  | Kontrollsatz (nicht angepasst) | 2 Farben | 78 | 11,7 / 12,7 / 42,1 | 7,8 / 8,3 / 21,3 | 6,9 / 7,7 / 19,3 |
  | Kontrollsatz (nicht angepasst) | 3 Farben | 19 | 15,1 / 18,7 / 33,4 | 10,7 / 12,0 / 22,1 | 10,2 / 10,3 / 19,3 |

  Auf dem Kontrollsatz ist der Vorteil gegenüber Yule-Nielsen kleiner als auf dem Anpassungssatz.
  Gemessen wurden flache Plättchen eines anderen Druckers, keine D5X-TC-Wände.
- **Oberseite:** nur die letzten 5 Schichten sind sichtbar. Jede Schicht der Dicke h lässt
  `T = 10^(−h/TD)` des Lichts durch (TD = Dicke mit 10 % Durchlass), Stapel ohne Mehrfachreflexion:
  `R_neu = c·(1 − T²) + T²·R_darunter`, Start auf der Wandmischung. Ergebnis: Oberseiten weichen
  typisch 5–20 ΔE00 von der Wandfarbe ab (je nachdem, welche Schicht oben liegt). Das ist eine
  bekannte Grenze des Schichtmischens (Snapmaker/FullSpectrum-Hinweise) und wird angezeigt
  (`top_de00_mean/max`).
- Farbabstand: CIEDE2000 (geprüft gegen die Testdaten von Sharma et al. 2005).

### 4.2 Rezeptlöser und Regler (G7)
Alle Rezepte bis 3 Komponenten und Zyklus ≤ 10 (gekürzte Verhältnisse; CMYKW: 1 405 Rezepte,
CMYKW+RGB: 6 980) werden einmal vorhergesagt (wenige Millisekunden). Für eine Zielfarbe gewinnt das Rezept mit den kleinsten Kosten
`ΔE00 + λ(s) · Wechsel_je_Schicht`, `λ(s) = 4 · s/(1 − s)`: Bei Regler s = 0,5 darf ein Rezept, das
einen Wechsel je Schicht spart, 4 ΔE00 schlechter sein. Zusätzlich: Pareto-Front (ΔE gegen Wechsel)
je Farbe für eine spätere Anzeige (AP4).

### 4.3 Schichtplaner („Wechselschicht-Planung“)
Orca wählt je Mixed-Slot und Schicht genau eine Komponente (Defizit-Round-Robin): Jede Komponente
sammelt `Verhältnis × Schichthöhe` Guthaben, die mit dem größten wird gedruckt und zahlt eine
Schichthöhe. Jeder Slot entscheidet allein – liegen mehrere Mischbereiche in einer Schicht
(Farbverlauf, Bild), wählen sie oft verschiedene Werkzeuge → viele Wechsel.

D5X-Regel (`pick_component`, auch im Slicer aktiv): Erlaubt sind Orcas Wahl und jede Komponente,
deren Guthaben nach dem Drucken nicht unter −Toleranz fällt. Bevorzugt wird ein Werkzeug, das in
der Schicht ohnehin druckt, dann eines aus der Vorschicht, sonst das größte Guthaben. Das Guthaben
jeder Komponente bleibt beschränkt (|Guthaben| ≤ (k−1)·(Toleranz + 1) Schichten), das Mischverhältnis
stimmt also über wenige Zyklen; nur die Streifenfolge ändert sich (längere Streifen, max. 7 statt 6
Schichten im Testmodell). Toleranz 0 = exakt Orcas Verhalten.

Die Simulation (`d5x_cmyk_cli plan`) rechnet mit derselben Ganzzahl-Arithmetik wie Orca und zählt
Wechsel in Orcas Reihenfolge (letztes Werkzeug der Vorschicht zuerst, Rest aufsteigend). Sie
stimmt mit dem G-Code des echten Slicers Schicht für Schicht überein (Test
`test_orca_slice_matches_simulation`).

**Toleranz einstellen** (bis AP4 einen Regler als Option anlegt): Umgebungsvariable
`D5X_CMYK_TOLERANCE` (Schichthöhen, 0–10; Standard 1; `0` schaltet die D5X-Regel ab), z. B.
`set D5X_CMYK_TOLERANCE=2` vor dem Start von D5XSlicer.

### 4.4 Zeit und Abfall
Je Wechsel 14 s (INDX inkl. Aufheizen, DYNAMIK_v12/Bondtech) + 3 s Priming/Wischen an der
Prime-Station (Annahme) und 13 mg Prime-Pellet (Prusa INDX, R1). Faustregel: 1 Wechsel je Schicht
bei 0,1 mm Schichten ≈ 4,7 h und 13 g je 100 mm Höhe. Orcas eigene Zeitschätzung enthält die 14 s
(Profil `machine_tool_change_time`), nicht das Priming und nicht den Abfall (macht das T-Makro).

## 5. Zusammenspiel mit anderen Paketen
- **AP4 (Farbwerkzeuge):** Regler G7 und Rezeptformat gehören AP4. Ausgetauscht werden Rezepte im
  gemeinsamen AP4-Format `d5x.mix_recipes` 0.1 (AP4 `mischrezept.schema.json`, I4-Entwurf):
  `d5x_cmyk_cli export-ap4` schreibt es, AP12-Zusatzdaten stehen unter `extensions.ap12`
  (Zyklus, Wechsel je Schicht, Oberseitenfehler, Filamentsatz, Regler). Gleiche Slot-Reihenfolge und
  `orca_filament_id` wie `orca-config`. AP4 rechnet mit Yule-Nielsen (n = 3), AP12 seit dem Hybrid mit `prusa_fdm`. Das Austauschformat kennt nur
  `yule_nielsen`; das tatsächliche Modell steht in `extensions.ap12.wall_model`. Schnittstellenwunsch an I4:
  `prediction.model` um `prusa_fdm` erweitern und AP4 auf dasselbe Modell umstellen.
  AP12-eigene Arbeitsformate: `filamentsatz.schema.json`, `farbloesung.schema.json` (Ergebnis des
  Lösers mit Pareto-Front). Die Planer-Toleranz ist ein zweiter Regler (Schichtfolge) neben der Rezeptwahl.
- **AP11 (Mehrdüsen):** Mischungen nur aus Werkzeugen gleicher Düse und gleichen Materials
  (`check_compatible`); Schichthöhe der Mischung ≥ minimale Schichthöhe der Düse (0,08 mm bei 0,4 mm).
- **Prime-Station (R1-F3):** kein Prime-Tower; das T-Makro (AP9/AP2) dockt, heizt, primt und wischt.
- **I4 (3MF):** Mixed-Slots stehen in Orcas eigenem Projektformat (`filament_mixed_*`), nichts Neues.
  Den Filamentsatz (Kalibrierung) in die 3MF zu legen ist ein Schnittstellenwunsch (AP12-S1).

## 6. Grenzen der Basisversion
- Oberseiten zeigen die oberste(n) Schicht(en), nicht die Mischfarbe (siehe 4.1).
- Viele Mischbereiche in einer Schicht brauchen fast alle Filamente in jeder Schicht; der Planer spart
  im Testmodell 20 % (Toleranz 1) bis 24 % (Toleranz 2) der Wechsel, mehr nur mit weniger Filamenten
  im Modell. Der Regler der Rezeptwahl allein senkt die Wechsel eines Modells mit vielen Bändern kaum.
- „Mixed color sublayer“ (Orca) teilt jede Schicht in Unterschichten: noch mehr Wechsel; nur für
  2 Komponenten nahe 1:1 sinnvoll (Unterschicht ≥ 0,08 mm).
- Keine eigene Oberfläche (AP4), keine Bild-/Texturfarben-Zuordnung (AP4), Kippen (AP7/AP8) unberührt.

## 7. Tests
```powershell
ctest --test-dir build -C Release -R "^d5x_cmyk" --output-on-failure        # 21 C++-Tests
$env:D5X_CMYK_CLI = "build\src\d5x\cmyk\Release\d5x_cmyk_cli.exe"
$env:D5X_ORCA_EXE = "build\src\Release\orca-slicer.exe"                      # optional: echter Slicer
python -m pytest -p no:cacheprovider tests\d5x\test_cmyk_tools.py
python src\d5x\tests\check_off_identical.py v2.5.3
```
