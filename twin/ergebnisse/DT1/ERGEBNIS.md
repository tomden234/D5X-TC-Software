# DT1 – Digital-Twin-Kern: Ergebnis

Bearbeiter: Claude Opus 5.5 (Laptop Hendrik), 2026-12-02. Status: **zur Prüfung**.
Code: `code/` (Python-Paket `d5x_twin`, AGPL-3.0), zusätzlich lokales Git-Repo `C:\dev\d5x-twin` (Branch `dt1-twin-kern`), Sicherung `Software/Backups/d5x-twin_dt1-twin-kern_2026-12-02.bundle`.

## Eingangsdaten (jeweils jüngste Version, Stand 01.12.2026)
| Datei | Datum | Bemerkung |
| --- | --- | --- |
| `D5X-TC_v12_Detail-CAD_komplett_Stand_0112/STEP/*.step` (7 Baugruppen, Kammer Variante A) | 30.11.–01.12., 16:56 | Geometrie, 2505 Teile |
| `D5X-TC_v12_Bauteilliste.xlsx` (Nextcloud-Wurzel = Kopie im CAD-Ordner, gleicher Hash) | 01.12. 16:56 | Motoren, Spindel, Riemen, Werkstoffe |
| `D5X-TC_v12_Code_Stand_0112.zip` (nur in Hendriks Download-Ordner, nicht in Nextcloud) | 01.12. 17:07 | CAD-Erzeugungscode mit allen Maßen; jüngste Protokolle `UMBAU_v12_0112.md` (16:49) und `BETT_30GRAD_v12.md` gehen älteren (`UEBERGABE_v12.md`: Bett ±15°) vor |

Wichtigster Befund: Die Maschine ist **kein Delta mit kardanischem Bett**, sondern ein **Hexapod-Delta** (6 Wagen, 2 je Turm, der Effektor kippt selbst) mit einem **3-PRS-Bett** (3 Kugelgewindespindeln, Streben 90, Kreuzgelenke; kippt bis 30° in jede Richtung, hebt/senkt). Das 3-PRS-Bett hat keine eigene Drehung um die Mitte, aber eine **parasitäre Verschiebung der Bettmitte bis 28 mm** und eine kleine Drehung – der Twin rechnet beides und gleicht es aus (RTCP). `KONTEXT.md` beschreibt das Bett noch als "kippt um 2 Achsen"; bitte dort nachziehen.

## Was fertig ist
1. **Maschinenbeschreibung I1**: `d5x_machine.json` + `schema.json` (JSON Schema 2020-12). Jede Zahl mit Quelle; Platzhalter mit `assumed: true` und Liste `placeholders`. Erzeugt reproduzierbar aus `code/d5x_twin/machine_v12.py` (`d5x-twin export-machine`).
2. **Geometrie**: `d5x-twin convert-cad <STEP-Ordner>` liest alle Baugruppen (OpenCascade über cadquery-ocp), vernetzt jedes Teil (Sehnenfehler 0,3 mm), ordnet es per Namensregeln einem Körper zu (statisch, Kopf, 6 Wagen, 6 Armrohre, 6 Armenden, Bett, 3 Schlitten, 3 Streben) und speichert zwei Stufen: **voll** und **Hülle** (konvexe Hülle je Teil). Die Hülle enthält das Teil immer, ist also nur strenger; sehr hohle Großteile behalten ihr volles Netz (genau, nicht lockerer). Dauer 2 min, Ablage außerhalb von Nextcloud (`%LOCALAPPDATA%\d5x_twin\geometry\v12`). Referenzlage geprüft: Düse T4 bei z 150,0, Druckfläche bei z 0,0.
3. **Kinematik**: Hexapod (geschlossene Rückwärtsrechnung, Vorwärtsrechnung per Newton, Jacobi-Matrix, Fehlerverstärkung), 3-PRS-Bett (Rückwärts- und Vorwärtsrechnung, parasitäre Bewegung), Umrechnung Bett ↔ Welt bei beliebigen Bettwinkeln und Kopfneigung, Werkzeugversatz je Werkzeug (RTCP).
4. **Erreichbarkeit**: `reachable(point_bed, normal_bed, bed_angles, tool)` → ja/nein + Gründe mit festen Codes (`build_volume`, `bed_tilt`, `bed_stroke`, `bed_strut`, `bed_singularity`, `angle_representation` = Gimbal-Lock der Winkeldarstellung, `arm_reach`, `arm_angle`, `carriage_stroke`, `joint_effector`, `joint_carriage`, `head_singularity`, `collision`); `reachable_path(...)` mit Schrittweite; Kopfneigungskarte.
5. **Kollision**: python-fcl (BVH, genaue Dreiecksnetze; Standard in MoveIt/OMPL, BSD-Lizenz) mit trimesh. Kopf, Effektor, Arme, Wagen, Bett, Streben gegen Kammer, Rahmen, Docks und ein **bereits gedrucktes Teil** (Netz in Bettkoordinaten). Mindestabstand 2 mm + 0,3 mm Netzfehler. Die Düsenspitze (3 mm, Ø 12) ist als eigener Körper abgetrennt, damit "Düse nahe am Teil" kein Fehler ist; der INDX-Körper darüber wird geprüft.
6. **Stückliste**: `d5x-twin update-bom <xlsx>` liest Motoren/Spindel/Riemen, aktualisiert `drives` in I1 (Platzhalter bleiben, wo die Liste nichts sagt), rechnet Kippachsen neu → `bom_derived.json`; Bettmasse und Trägheit aus den CAD-Netzen mit Dichten aus der Stückliste.
7. **Simulation**: G-Code-Ausschnitt (G0/G1 XYZ, vorläufig A/B für die Bettwinkel, T) oder Bahnliste → Zeitverlauf mit Positionen, Winkeln, Wagen-/Schlittengeschwindigkeiten, Grenzverletzungen, Kollisionen (JSON) und Animation (GIF).
8. **Dienst**: FastAPI, nur `127.0.0.1:8765`: `GET /health`, `GET /machine`, `POST /reachable`, `POST /reachable_path`, `POST /collision`, `POST /simulate`; `openapi.json` liegt bei.
9. **Tests**: 29 pytest-Tests, alle grün (siehe unten).

## Was nicht fertig ist / Grenzen
- **Konvexe Zerlegung** (VHACD/CoACD) nicht benutzt: konvexe Hülle je CAD-Teil ist einfacher und garantiert "nur strenger". Hohle Großteile laufen mit vollem Netz.
- FCL-Netz-gegen-Netz erkennt sich schneidende Flächen; ein Körper, der **vollständig in einem anderen** steckt, ohne Flächen zu schneiden, wird nicht gemeldet. Bei Bahnen tritt das praktisch nicht auf (man fährt immer durch eine Fläche), bei Einzelabfragen möglich.
- Kopfversorgung (Schlauch, CPAP) und Bettkabel sind im CAD nur in der Grundstellung modelliert → aus der Kollision ausgeschlossen (Liste in `parts.json`, Körper `excluded`).
- Werkzeugwechsel: geparkte Werkzeuge sind statisch; das Dock des aktiven Werkzeugs wird nicht geleert (strenger). Andocken selbst (gewollte Berührung) ist nicht modelliert.
- Kopfdrehung um die eigene Achse (6. Freiheitsgrad) wird nicht optimiert (Standard 0, Parameter `head_yaw` vorhanden).
- Animation als Strichmodell-GIF; eine interaktive 3D-Vorschau mit CAD-Körpern ist Teil von DT2 (Prompt geschrieben).
- Keine Live-Anbindung (DT2).
- Nicht im echten Build eines Druckers geprüft (gibt es noch nicht).

## Wie man testet
```powershell
cd "Software\Digital Twin\02_ergebnisse\DT1\code"
python -m pip install -e ".[cad,test]"          # in ein venv außerhalb von Nextcloud
d5x-twin convert-cad "C:\Users\tomde\Nextcloud\Projektarbeit\D5X-TC_v12_Detail-CAD_komplett_Stand_0112\STEP"
python -m pytest -q
d5x-twin reach 0 0 100 --normal 0.5 0 0.866 --collision
d5x-twin update-bom "C:\Users\tomde\Nextcloud\Projektarbeit\D5X-TC_v12_Bauteilliste.xlsx"
d5x-twin simulate examples\beispiel_kippen.gcode --collision --gif anim.gif
d5x-twin serve                                  # dann http://127.0.0.1:8765/docs
```

## Testergebnisse
29 Tests bestanden (33 s). Die Kinematik reproduziert die Zahlen der CAD-Studien ohne Anpassung:

| Größe | CAD-Studie | Twin |
| --- | --- | --- |
| Drehgelenk der Bettstrebe, Bett eben | z −109,6 | −109,64 |
| Strebenneigung eben | 5° | 5,10° |
| Schlittenhub bei 30° in allen Richtungen | −120 … +150 | −119,9 … +150,1 |
| Strebenneigung bei 30° | −31° … +17° | −30,9° … +16,8° |
| Wanderung der Bettmitte bei 30° | 28 mm | 28,1 mm |
| Gelenkkegel Kopf / Wagen | 52,0° / 36,4° | 52,0° / 36,4° |
| Wagenhub über Ø 420 × 500 mit Soll-Neigung und Docks | 439 … 1289 | 438,6 … 1289,5 |
| Fehlerverstärkung eben | ≤ 4,4 | ≤ 4,0 (Stichprobe) |
| Düse 0,3 mm über der Platte: Luft INDX-Körper | 3,2 … 3,8 mm über der Düse | 3,5 mm |
| Kollision Grundstellung / Bett 30° in 4 Richtungen | keine | keine (kleinster Abstand 8,6 mm bei Neigung nach links) |

**Messzeiten** (Laptop Hendrik, AMD-CPU mit 20 Threads, 32 GB RAM; ein Kern genutzt): Erreichbarkeit nur Kinematik 5,0 ms; mit Kollision (Hülle, ohne Abstand) 4,6 ms; mit Abstandsrechnung 190 ms; volle Geometrie Kollision 1,8 ms, mit Abstand 250 ms. Bahn 400 mm, Schritt 1 mm, mit Kollision: 1,5 s (401 Punkte). Laden der Geometrie 6,6 s (Hülle) / 19 s (voll). Für lange Bahnen: Kollision ohne Abstand prüfen und nur Treffer mit Abstand nachrechnen.

## Berechnete Kopfneigung (Bild `bilder/DT1_kopfneigung_kinematik.png`)
Neigung der Werkzeugachse **in jede Richtung** (Minimum über 12 Richtungen), Bett eben:

| r [mm] | nur Kinematik | mit CAD-Kollision, ab 30 mm Bauteilhöhe | direkt auf der Platte (0,3 mm) | CAD-Soll kin12 |
| --- | --- | --- | --- | --- |
| 0 | 36,6° | 36,6° | 10,2° | 35° |
| 90 | 30,3° | 30,3° | 10,2° | 30° |
| 175 | 21,9° | 21,9° | 10,2° | 20° |
| 210 | 12,3° (h 0) … 15,6° | 7,3° | 7,3° | 0° |

Median über die Richtungen: 36–40°. Die Annahme ±15° wird bis r ≈ 200 in jeder Richtung übertroffen; am Rand begrenzen Kammerwand/Türme. Direkt auf der Platte begrenzt der INDX selbst (Studie: 9–18°). Kombiniert (Bettmitte, h 30/150): Bett 15° + Kopf 15° relativ immer möglich; Bett 30° + Kopf 15° in 58 %, Bett 30° + Kopf 30° in 41 % der Richtungskombinationen (`analyse_dt1.json`).

## Achsgenauigkeit, Kippgeschwindigkeit, maximales Gewicht (`bom_derived.json`)
- Auflösung: 1,25 µm je Mikroschritt am Schlitten → 0,0002° (< 1 µm am Bettrand).
- **Genauigkeit**: ±0,017° (eben) bis ±0,025° (30°) → **±0,06 … 0,09 mm am Bettrand (r 210)**. Bestimmt von Spindelspiel (0,03 mm angenommen) und Steigungsfehler C7, nicht von der Schrittweite.
- Kippgeschwindigkeit an der Eckdrehzahl der Bettmotoren (24 V): 57 mm/s am Schlitten ≈ **9 °/s**; Kippbeschleunigung bis ≈ 1700 °/s² (begrenzt durch die Rotorträgheit, 16,8 kg Ersatzmasse je Schlitten).
- Bettmasse aus CAD: 6,3 kg (Schwerpunkt 11 mm unter der Druckfläche). Spindelkraft nur Bett: 33 N; verfügbar 445 N je Spindel (0,7 × 45 Ncm, η 0,9).
- **Maximal zulässiges Gewicht auf dem Bett** (Motorgrenze, Sicherheit 2, alle Neigungen bis 30°):

| Schwerpunkt Teil | Mitte | r 150 |
| --- | --- | --- |
| auf der Platte (h 0) | 35 kg | 18,6 kg |
| h 100 mm | 25 kg | 15,3 kg |
| h 250 mm | 17,6 kg | 12,2 kg |

  Nicht enthalten: Tragzahlen der Lager 686/688 und der Kreuzstück-Zapfen, Bremsmoment, Durchbiegung der Platte (Daten fehlen).
- Delta: Wagen an der Eckdrehzahl ≈ 1100 mm/s; größte Übersetzung Wagen/TCP 1,98 (inkl. Dockfahrten) → ≈ 550 mm/s TCP.

## Änderungsideen
1. Bettantrieb direkt reicht (min. 12 kg Zuladung bei Sicherheit 2); ein Getriebe bringt nichts, solange Bremse und Lager passen.
2. Genauigkeit der Kippachsen wird vom Spindelspiel bestimmt: vorgespannte Mutter (SFU1204 mit Vorspannung) oder Federvorspannung; Nivellieren bei 0° bleibt wichtig.
3. Mehr Kipptempo: Bettmotoren an 48 V (Octopus Pro mit 48-V-Treibern) oder Motor mit kleiner Induktivität; 5 mm Steigung (SFU1205) = +25 % Tempo, −20 % Kraft.
4. Federkraftbremse: Haltemoment ≥ Rückdrehmoment bei voller Zuladung (Kugelgewinde ist nicht selbsthemmend) – Datenblatt prüfen.
5. Lager 686/688 und Kreuzstück-Zapfen gegen die Strebenkräfte prüfen (die Statik dafür ist in `bom.py` → `leg_forces`).
6. Am Bettrand (r > 175) ist die Kopfneigung durch Kammerwand/Türme begrenzt – dort das Bett kippen lassen (passt zu R1-Empfehlung "Bett nimmt den Hauptwinkel").

## Platzhalter (assumed)
Werkzeugversätze (0, bis Kalibrierung), Mikroschritte (16), Bettmotor Haltemoment 45 Ncm / Strom 1,5 A / Induktivität 2,8 mH / Rotorträgheit 6,8e-6 kg m², Treibertyp Bett, Delta-Motor Induktivität 3,6 mH, Spindelspiel 0,03 mm, Dichte Heizmatte 1,6 und Dämmung 0,35 g/cm³, Vergleichswert Kopfneigung 15°. Schlittenhub-Grenzen −120 / +150,2 aus der Studie (echte Endlagen fehlen).

## Berührte Schnittstellen
- **I1** neu definiert (`d5x_machine.json`, `schema.json`). Wird von AP7/AP8/AP9 gelesen.
- **I3** nicht festgelegt; nur vorläufige Bettwinkel A/B im Simulations-Parser (klar als vorläufig markiert).

## Schnittstellenwünsche
- **I1**: Bett als `kinematics: "3-PRS"` mit Gelenkradien statt "zwei Kippachsen"; neue Felder `drives`, `geometry.reference_pose`, `placeholders`. Bitte so übernehmen.
- **I3** (Vorschlag zur Entscheidung durch Tom/Claude): Der Kopf kippt selbst, also braucht der G-Code **zwei Bettwinkel und die Werkzeugachse**: z. B. `A`/`B` = Bettwinkel (a um X, dann b um Y, Grad) und `I J K` = Werkzeugachse in Bettkoordinaten (Einheitsvektor); X/Y/Z in Bettkoordinaten, RTCP rechnet die Firmware mit genau der Kinematik dieses Pakets (Python, für das Klipper-Modul AP9 wiederverwendbar). Alternativ (R1-F10) gibt der Slicer Maschinenposen aus. Die parasitäre Bewegung des 3-PRS-Betts muss in jedem Fall jemand rechnen – im Twin ist das fertig.

## Offene Fragen und Annahmen
Alle in `doku/gemeinsam/FRAGEN_OFFEN.md` (DT1-F1 … DT1-F9, G-F1 … G-F3): Bettwinkel-Konvention [A: a/b um X/Y], Bettmotor-Datenblatt [A: 45 Ncm], Mikroschritte [A: 16], Endlagen [A: −120/+150,2], Gelenkgrenzen [A: strenge Kegel 55°/40°], Mindestabstand [A: 2 mm], Kammervariante [A: A], Kopfversorgung [A: ausgeschlossen], Anforderung Kopfneigung [A: CAD-Soll].

## Pull Request
Nicht möglich: auf dem Laptop gibt es keine GitHub-Zugangsdaten. Code im lokalen Repo `C:\dev\d5x-twin` (Branch `dt1-twin-kern`) und als Bundle in `Software/Backups/`; Befehle zum Veröffentlichen stehen in `doku/gemeinsam/UEBERGABE_AN_CLAUDE.md`.

## Bilder
`bilder/DT1_kopfneigung_kinematik.png`, `bilder/DT1_pose_referenz.png`, `bilder/DT1_pose_bett30_tuer.png`, `bilder/DT1_pose_kopf35.png`, `bilder/DT1_simulation_beispiel.gif` (Beispiel-G-Code; der letzte Abschnitt ist absichtlich teilweise unerreichbar und wird korrekt gemeldet).
