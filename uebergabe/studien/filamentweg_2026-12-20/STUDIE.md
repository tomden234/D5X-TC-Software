# Machbarkeitsstudie Filamentweg: straff geführter Schlauch (Toms Nachtrag 3, 20.12.2026)

**Werkzeug-/Düsenbelegung DTC (5X), dauerhaft, Tom 15.12.2026: T0 0,25 mm · T1 0,5 mm · T2 0,5 mm · T3 0,5 mm · T4 leer · T5 Stift · T6 0,5 mm · T7 0,5 mm · T8 0,5 mm · T9 1,0 mm.** ACE 1 versorgt T0 bis T3, ACE 2 versorgt T6 bis T9.

Stand: gerechnet, nichts gebaut, nichts am Drucker gemessen. Alle Zahlen stammen aus `code/fw22.py` (Ergebnis `code/fw22_ergebnis.json`) und lassen sich neu rechnen.

## 1. Antwort in Kürze

**Ja, Toms Idee geht, und zwar mit PTFE-Schlauch.** Der Schlauch läuft von einer Tülle in der Decke gerade zum Werkzeug und wird von einer Feder straff gehalten. Was der Kopf gerade nicht braucht, liegt nicht im Bauraum, sondern in einem Speicher außerhalb der Kammer.

Empfehlung (Begründung in Abschnitt 6):

1. **Austritt Z:** eine Leiste mit 8 Tüllen in der Decke, 52 mm vor der Nischenwand (y −210, z 1340), T0 bis T3 bei x 10/30/50/70, T6 bis T9 bei x 90/110/130/150.
2. **Idee C, Schlauchspeicher mit loser Rolle:** Der Schlauch macht außerhalb der Kammer eine Schlaufe um eine lose Rolle, an der eine Rollfeder zieht. Schlauchlänge und Filamentweg bleiben immer gleich lang. Das ACE muss der Kopfbewegung deshalb nicht folgen.
3. **Zugkraft 5 N am Schlauch** (10 N an der Rolle), Speicherhub 670 mm (584 mm gerechnet + 15 % Reserve), Rollenweg 335 mm.

Im ganzen Bauraum (8 Werkzeuge × 1067 Kopflagen) gibt es damit keine Kollision und keine Stelle unter 5 mm Luft. Kleinste Luft: 8 mm zu einem geparkten Werkzeug, 16 mm zu den Armen, 25 mm zur Kopfleitung.

**Was ich nicht nachprüfen kann und was vor dem Bau ein Versuch klären muss:** die Reibung des Filaments im Schlauch (Abschnitt 5.4), der Platz für den Speicher über der Decke oder in der ACE-Nische (Abschnitt 7) und die Wirkung von 5 N Zug auf die Druckqualität.

## 2. Was gerechnet wurde

- Geometrie und Kinematik wie in der Studie vom 18.12. (CAD v21: Dockreihe y −281,5, Düse geparkt z 520, Dock-x = −189 + 42·T, Arme 540 mm, Decke frei bis z 1345, Nischenwand y −262,5 ab z 1100, Tür oben Dämmung y −393,5).
- Schlauch PTFE 4/2 mit Filament: 24,5 g/m, Biegesteifigkeit 0,007 N m². Er endet im vorhandenen Führungsbogen am Werkzeug, 52,6 mm vor und 199,5 mm über der Düse.
- Kopflagen: 1067 Düsenlagen im Bauraum (Radius 0 bis 210 mm, z 0 bis 500 mm in 50-mm-Schritten, 24 Richtungen), dazu Reinigungsstation, XY-Station, Anfahrt ans eigene Dock (11 Schritte) und die 15 Lagen, für die die Bahn der Kopfleitung bekannt ist. Das alles für jedes der 8 Filament-Werkzeuge.
- Der gespannte Schlauch ist eine Gerade mit Durchhang aus dem Eigengewicht. Geprüft wird die Luft zu Armen, Kopf, geparkten Werkzeugen samt ihren Führungsbögen, Dockholm, Tür, Motoren, Kopfleitung/CPAP und zu den Schläuchen der geparkten Werkzeuge. Zusätzlich: die geparkten Schläuche gegen die Arme in jeder Kopflage.
- Den Austritt habe ich gesucht (`code/such22.py`): 294 Punkte an Decke und Nischenwand, bewertet nach der kleinsten Luft.

## 3. Die Ideen

| | Idee | Schlauch im Bauraum | Muss das ACE der Kopfbewegung folgen? | Urteil |
|---|---|---|---|---|
| A | Stand v21: Filament frei, ACE zieht nach und zurück (18.12. „Methode 1“) | keiner | ja, bis 0,64 m | geht geometrisch, **widerspricht der Entscheidung vom 08.12.** (PTFE bleibt) |
| B | Toms Idee wörtlich mit Schlauch: Teleskop. Der Schlauch 4/2 gleitet in einem festen Rohr hinter der Tülle, eine Feder zieht ihn zurück | gerade, straff | ja, bis 0,58 m und so schnell wie der Kopf | geht, hängt aber am ACE (siehe 5.5) |
| C | **Schlauchspeicher mit loser Rolle** außerhalb der Kammer, Rollfeder | gerade, straff | **nein**, Filamentweg bleibt gleich lang | **Empfehlung** |
| D | Federzug zieht eine Schlaufe im Bauraum zur Seite (18.12. „Methode 3/5“) | Schlaufe, 0,2 m lose im Dock | nein | schlechter: 48 bis 54 mm in der Türdämmung, Kontakt mit Armen |
| E | wie C, aber Motor statt Feder (Schrittmotor zieht die Rolle nach gerechneter Länge) | gerade, fast kraftfrei | nein | Ausbaustufe, falls 5 N Zug stören: 8 Antriebe oder Umschaltung, Aufwand hoch |
| F | Schwenkarm (Galgen) unter der Decke, der den Schlauch nachführt | kurz | nein | geht nicht: über den Armen sind nur 115 mm frei (z 1230 bis 1345), 8 Arme passen dort nicht |

Bilder: `bilder/02_austritt_Z_decke.png` (empfohlener Austritt), `bilder/01_austritt_W_wand.png` (Wandaustritt zum Vergleich), `bilder/03_speicher_schema.png` (Speicher), `bilder/04_ausgabe_ueber_bauraum.png` (ausgegebene Länge über dem Bauraum).

## 4. Wo der Schlauch austritt

| | W: Wandtüllen unter dem ACE-Fenster (z 1135, wie 18.12.) | **Z: Deckenleiste vor der Nischenwand (y −210, z 1340)** |
|---|---|---|
| Schlauch frei, Werkzeug geparkt | 424 bis 435 mm | 633 bis 663 mm |
| Schlauch frei, weiteste Kopflage | 1059 mm | 1218 mm |
| Hub (muss der Speicher aufnehmen) | 635 mm | **584 mm** |
| größter Knick am Austritt | 57° | **34°** |
| größter Knick am Werkzeug | 52° | 53° |
| Drucklagen mit Kollision / unter 5 mm (von 8536) | 0 / 0 | **0 / 0** |
| kleinste Luft Arme | 5 mm | **16 mm** |
| kleinste Luft geparkte Werkzeuge | **−2 mm** (an der XY-Station streift der Schlauch ein geparktes Werkzeug) | **8 mm** |
| geparkte Schläuche gegen Arme | 24 mm | 26 mm |
| Kopfleitung/CPAP | 50 mm | 25 mm |
| Motoren | 188 mm | 46 mm |
| Tür oben | 62 mm | 64 mm |
| Schlauch gegen Nachbarschlauch | 2 mm | 3 mm (Berührung PTFE auf PTFE wäre unkritisch) |

Werte für 3 N Zug. Mit 2 N oder 5 N ändern sie sich um höchstens 0,6 mm.

Z ist überall frei, W nicht. Die Leiste sitzt rechts der Mitte, weil links der Federzug-Haken der Kopfleitung liegt (x −150). Mittig gesetzt (x −70 bis +70, y −120) hätte der Schlauch in einer Lage (Kopf hinten oben) 8 mm Überschneidung mit der Kopfleitung.

## 5. Kräfte, Radien, Geschwindigkeiten

### 5.1 Zugkraft und Durchhang (Austritt Z, längste Strecke 1,22 m)

| Zugkraft | Durchhang im Bauraum (gerechnet, schräge Lage) | Durchhang, wenn der Schlauch waagrecht läge | Ausschlag bei 18 m/s² quer | Eigenfrequenz | kleinster Biegeradius am Anschluss |
|---|---|---|---|---|---|
| 2 N | 7,8 mm | 22 mm | 41 mm | 3,7 Hz | 59 mm |
| 3 N | 5,2 mm | 15 mm | 27 mm | 4,5 Hz | 48 mm |
| **5 N** | **3,1 mm** | 9 mm | **16 mm** | 5,9 Hz | 37 mm |

Der Ausschlag bei 18 m/s² (Grenze aus `printer_v15.cfg`) ist die ungünstige Annahme, dass der ganze Schlauch quer so stark beschleunigt wird wie der Kopf. Am Austritt steht er fest, im Mittel ist es etwa die Hälfte, also rund 8 mm bei 5 N. Das passt in die 16 mm Luft zu den Armen und ist an der engsten Stelle (8 mm zum geparkten Werkzeug) gerade an der Grenze. Deshalb 5 N und nicht 2 N. PTFE 4/2 knickt erst unter etwa 25 mm Radius (Herstellerangaben schwanken, Annahme), 37 mm ist also zulässig.

### 5.2 Kraft am Kopf

5 N Zug schräg nach oben-vorn, höchstens 53° gegen die Schlauchachse am Werkzeug. Beim Beschleunigen kommt die Trägheit des Schlauchs dazu: bewegte Masse rund 54 g (1,2 m freier Schlauch, 0,58 m Speicherstrecke, Rolle 10 g), bei 18 m/s² also 1,0 N. Spitze am Kopf etwa 6,5 N (5 N + 1,0 N + 0,5 N Reibung, Annahme). Zum Vergleich: Der Kopf mit Werkzeug wiegt 345 g (3,4 N), der Federzug der Kopfleitung zieht laut Studie „kabel20“ mit 6 N. Ob 5 N zusätzlich die Druckqualität stören, lässt sich nur am Prototyp messen.

### 5.3 Geschwindigkeit

Der Schlauch läuft höchstens so schnell wie der Kopf: 300 mm/s beim Drucken, 1000 mm/s bei Leerfahrten. Die lose Rolle bewegt sich halb so schnell (500 mm/s). Der Schlauch bleibt straff, solange der Kopf mit weniger als 83 m/s² auf den Austritt zu beschleunigt (bei 5 N). Die Maschine fährt höchstens 18 m/s², das ist Faktor 4,6 Reserve. Bei 2 N wären es nur 28 m/s² (Faktor 1,5).

### 5.4 Reibung des Filaments im Schlauch (größte Unsicherheit)

Das Filament wird an jeder Biegung an die Schlauchwand gedrückt. Die nötige Förderkraft wächst mit e^(µ·Winkel).

| Weg | Summe der Biegewinkel | Faktor bei µ 0,1 | Faktor bei µ 0,2 |
|---|---|---|---|
| A, Filament frei (heute) | rund 40° | 1,07 | 1,15 |
| B, Teleskop, Austritt Z | 217° | 1,46 | 2,13 |
| **C, Speicher mit Rolle, Austritt Z** | **397°** | **2,0** | **4,0** |
| C mit Austritt W | 420° | 2,1 | 4,3 |

Annahmen: 90° auf dem festen Weg vom ACE zum Speicher, 180° an der Rolle, 40° im Führungsbogen am Werkzeug. µ zwischen PLA und PTFE liegt je nach Quelle bei 0,05 bis 0,2; ich habe keinen belastbaren Wert und keinen für die Förderkraft von INDX und ACE. **Das ist die Stelle, an der Idee C scheitern könnte.** Ein Versuch mit einer Bahn (1,9 m Schlauch, Rolle R 50, Federwaage am Filament) klärt es in einer Stunde.

### 5.5 Warum B am ACE hängt

Bei B ändert sich die Weglänge des Filaments mit der Kopflage um bis zu 584 mm. Das ACE müsste diese Länge laufend nachschieben und zurückziehen, bei Leerfahrten mit bis zu 1000 mm/s. Am 09.12. stand der Puffer des ACE 2 Pro bei rund 2 cm, eine Vorsteuerung aus Klipper war geplant, aber nicht gebaut. Bei C entfällt das ganz.

## 6. Warum C mit Austritt Z

- Es erfüllt Toms Ziel: kein hängender Schlauch, geparkt eine gerade Linie von 0,63 bis 0,66 m, beim Drucken eine gerade Linie mit 3 mm Durchhang.
- Die Entscheidung vom 08.12. bleibt: durchgehend PTFE vom ACE bis ins Werkzeug.
- Es braucht keine Software und kein Mitspielen des ACE. Feder und Rolle arbeiten ohne Strom.
- Im Bauraum ist es die einzige gerechnete Lösung, die überall mindestens 8 mm Luft hat.
- Der Speicher liegt außerhalb der warmen Kammer.
- Der Preis ist die Reibung (Faktor 2 bis 4) und der Zug am Kopf (5 N). Beides ist messbar, bevor etwas endgültig gebaut wird.

Falls der Reibungsversuch schlecht ausgeht: B (Teleskop) mit ACE-Vorsteuerung, Faktor 1,5 bis 2,1. Falls der Zug am Kopf stört: E (Motor statt Feder).

## 7. Was der Speicher braucht

- Je Schlauch eine Bahn: lose Rolle R 50, Rollenweg 335 mm, Bahn etwa 450 × 110 × 8 mm. Acht Bahnen nebeneinander: 450 × 110 × 64 mm, oder zwei Kassetten zu je vier.
- Rollfeder (Konstantkraftfeder) 10 N je Rolle. Die Kraft bleibt über den Hub gleich, anders als bei einer Zugfeder.
- Tülle in der Decke als Trompete, Radius 50 mm, glatt (POM oder poliert), weil der Schlauch dort bis 34° abknickt und durchgleitet.
- Schlauch je Werkzeug: 1,22 m frei + 0,67 m Speicher + fester Weg vom ACE (geschätzt 0,3 bis 0,5 m) = rund 2,2 bis 2,4 m.

**Nicht geprüft:** ob über der Decke oder in der ACE-Nische Platz für 450 × 110 × 64 mm ist und wie der feste Weg vom ACE-Ausgang zum Speicher läuft. Das CAD v21 lag in dieser Sitzung nicht als Modell vor, nur die Maße aus der Studie vom 18.12.

## 8. Annahmen und Grenzen

- Statische Rechnung mit einfacher Dynamik (Durchhang, Trägheit). Schwingen des Schlauchs nach einem Ruck ist nur über Eigenfrequenz und Ausschlag abgeschätzt.
- Arme als Linien mit 8 mm Radius, Kopf und Werkzeuge als Quader, Motoren als Zylinder mit 45 mm Radius, wie am 18.12.
- Bauraum als Zylinder Radius 210 mm, z 0 bis 500 mm. Alle 1067 Lagen sind laut Kinematik erreichbar.
- Kopfleitung/CPAP nur in 15 Lagen geprüft (dort liegt ihre Bahn aus der Studie „kabel20“ vor).
- T5 (Stift) und T4 (leer) haben keinen Schlauch.
- Reibwerte, Knickradius von PTFE, 0,5 N Reibung im Speicher, 10 g Rolle und 90° fester Weg sind Annahmen.

## 9. Fragen an Tom

1. Ist ein Zug von 5 N am Werkzeug in Ordnung, oder gibt es von INDX eine Grenze für die Kraft am Schlauchanschluss?
2. Welche Förderkraft haben INDX-Extruder und ACE? Damit lässt sich Abschnitt 5.4 vor dem Versuch einordnen.
3. Wo wäre Platz für den Speicher: über der Decke, oder in der ACE-Nische?
4. Darf die Leiste rechts der Mitte sitzen (x 10 bis 150), oder soll der Federzug-Haken der Kopfleitung wandern, damit sie mittig sitzen kann?

## 10. Neu rechnen

```
cd code
python3 fw22.py          # etwa 2 min, schreibt fw22_ergebnis.json
python3 such22.py        # Suche nach dem Austritt, etwa 1 min
python3 bild22.py ../bilder   # braucht matplotlib
```
