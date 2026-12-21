# Filamentweg, Version 2: Zugkraft, Speicher und Leiste neu gerechnet (21.12.2026)

**Werkzeug-/Düsenbelegung DTC (5X), dauerhaft, Tom 15.12.2026: T0 0,25 mm · T1 0,5 mm · T2 0,5 mm · T3 0,5 mm · T4 leer · T5 Stift · T6 0,5 mm · T7 0,5 mm · T8 0,5 mm · T9 1,0 mm.** ACE 1 versorgt T0 bis T3, ACE 2 versorgt T6 bis T9.

Auftrag (Tom, Issue 17, 21.12.): „bitte richtig berechnen und aufarbeiten“. Alle drei Fragen sollen neu gerechnet werden: Zugkraft, Speicher und Leiste. Die Annahmen sollen offen stehen, besonders die Haltekraft der Docks, die Förderkraft von INDX und ACE und die Reibung. Dazu Bilder, eine klare Empfehlung und eine neue Auswahl.

Stand: gerechnet, nichts gebaut, nichts gemessen. Code: `code/fw_v2.py` und `code/steif.py`. Ergebnis: `code/ergebnis_v2.json`.

## 1. Ergebnis in Kürze

| | Frage | Empfehlung | Warum |
|---|---|---|---|
| 1 | Zugkraft je Schlauch | **5,5 N** (Rollfeder 11 N an der losen Rolle) | Das erlaubte Fenster ist schmal: mindestens 5,1 N, damit der Schlauch beim Beschleunigen nicht an die Arme schwingt. Höchstens 5,75 N, wenn die Dock-Magnete nur 10 N halten. Halten sie 20 N, sind es bis 6,2 N. |
| 2 | Speicher | **A: Turm senkrecht über der Leiste** mit großen Radien (Rolle R 100) | Er hat die wenigsten Umlenkungen (357°). Damit muss der Extruder bei µ 0,15 rund 6,7 N ziehen. Der Speicher liegend auf dem Dach braucht 10,4 N und liegt über der Grenze von 8,5 N. |
| 3 | Leiste | **wie 20.12.: Deckenleiste y −210, z 1340** | Unverändert: 0 Kollisionen in 8536 Lagen, kleinste Luft 16 mm zu den Armen. Die neue Zugkraft ändert die Lage des Schlauchs um weniger als 1 mm. |

**Wichtigste neue Erkenntnis:** In der Studie vom 20.12. stand nur die Reibung aus den Umlenkwinkeln („Faktor 2 bis 4“). Das neue Modell rechnet zusätzlich die **Steifigkeit des Filaments**. Ein 1,75-mm-PLA-Faden, der in einen Bogen gezwungen wird, drückt am Anfang und Ende des Bogens gegen die Schlauchwand.
- Bei R 50 sind das rund 7,5 N je Bogen, bei R 100 nur 2,7 N.
- Das ist bei engen Bögen mehr als die Reibung aus dem Winkel.
- Daraus folgt: **große Radien überall**. Rolle und Bögen mit R 100 bis R 120 statt R 50 bis R 80 senken die nötige Zugkraft beim Turm von 9,6 N auf 6,7 N, beim Dach von 15,3 N auf 10,4 N (je µ 0,15).

**Vorbehalt:** Ob es geht, hängt an zwei Zahlen, die ich nicht kenne. Das sind die Reibung PLA auf PTFE (µ) und die Schubkraft des INDX-Extruders. Beide kann ein Versuch in einer Stunde klären (Abschnitt 6).

## 2. Annahmen (alle offen)

| Größe | Wert (Bereich) | Woher |
|---|---|---|
| Haltekraft Dock (2 Magnete) | **20 N (10–30 N), ANNAHME** | Bondtech nennt für das INDX-Dock zwei Magnete, aber keine Kraft ([Produktseite](https://www.bondtech.se/product/indx-tool-holder-2020/)). **Messen.** |
| Gewicht eines INDX-Werkzeugs | 1,5 N (1–2 N), ANNAHME | nicht gewogen |
| Schubkraft Extruder | **34 N** als Vergleich | Bondtech LGX: 3,5 kg bei 700 mA ([Datenblatt](https://www.bondtech.se/downloads/TDS/Bondtech_EXT01LGX41005.pdf)). Den Wert des INDX-Extruders habe ich nicht gefunden. **Frage an Tom.** |
| Reibungsgrenze | höchstens ¼ der Schubkraft = 8,5 N, ENTWURFSREGEL | Der Rest bleibt für die Düse (bei hohem Durchsatz 10–20 N) und als Reserve. |
| ACE: Rückhaltekraft der Spule | 1,0 N (0,5–1,5 N), ANNAHME | Spule auf Rollen. Ob die Vorschubhilfe des ACE beim Drucken mitschiebt, ist nicht gerechnet. Sie würde entlasten. |
| Reibwert PLA auf PTFE µ | **0,15 (0,10–0,25), ANNAHME** | Für PLA in PTFE habe ich keine belastbare Messung gefunden, nur Schätzungen. |
| Filament | PLA 1,75 mm, E 3,5 GPa (3–4) | Datenblätter |
| Spiel im Schlauch | radial 0,125 mm (0,10–0,20) | PTFE 4/2 innen 2,0 mm |
| Schlauch mit Filament | 24,5 g/m | Studie 20.12. |
| freier Schlauch / Hub | bis 1,22 m / 0,584 m | `fw22` (20.12.), Leiste y −210 |
| Beschleunigung | 18 m/s² | `printer_v15.cfg` |
| Kopf mit Werkzeug | 0,345 kg | Studie 20.12. |
| Lage ACE-Ausgang | nach oben aus dem ACE, ANNAHME | Bei einem Ausgang nach hinten kommen beim Turm 90° dazu. |

## 3. Frage 1: Zugkraft (Bild `bilder/1_zugkraft_fenster.png`)

Jede Bedingung gibt eine Grenze:

| Bedingung | Grenze |
|---|---|
| Schlauch bleibt beim Beschleunigen auf die Leiste zu straff (bewegte Masse 42 g, 18 m/s², Faktor 2) | mindestens 2,0 N |
| Schlauch durchhängen waagrecht höchstens 15 mm | mindestens 3,0 N |
| **Seitlicher Ausschlag bei 18 m/s² höchstens halb so groß wie die kleinste Luft zu den Armen (8 mm)** | **mindestens 5,1 N** |
| **Dock hält das geparkte Werkzeug, Faktor 2 (Magnete 10 N + Gewicht 1,5 N)** | **höchstens 5,75 N** |
| Dock hält, Magnete 20 N / 30 N | höchstens 10,75 N / 15,75 N |
| Zug am Kopf nicht größer als seine eigene Trägheitskraft (0,345 kg · 18 m/s²) | höchstens 6,2 N |

**Empfehlung 5,5 N.** Das liegt mitten im Fenster, auch mit der schwächsten angenommenen Magnetkraft. Die Rollfeder an der losen Rolle hat dann 11 N. Eine Konstantkraftfeder hält die Kraft über den ganzen Hub gleich.

Wenn die Docks weniger als 8,7 N halten, gibt es kein Fenster. Dann braucht jedes Dock einen stärkeren Magneten oder eine Rastnase. Deshalb: **zuerst die Haltekraft eines Docks messen** (Federwaage am Schlauchanschluss, in Richtung Leiste ziehen).

## 4. Frage 2: Speicher (Bilder `bilder/2_foerderkraft.png`, `3A_turm.png`, `3B_dach.png`, `3C_frei.png`)

Der Speicher nimmt die 584 mm auf, um die sich der freie Schlauch verlängert und verkürzt. Dabei bleibt der Filamentweg gleich lang (lose Rolle, 292 mm Rollenweg). Je mehr Bögen das Filament durchläuft, desto stärker muss der Extruder ziehen.

| Variante | Weg des Schlauchs | Umlenkung gesamt | Zugkraft am Extruder µ 0,10 / **0,15** / 0,25 | ungünstig* | Platz |
|---|---|---|---|---|---|
| **A Turm** | ACE nach oben → Rolle oben im Turm 180° → senkrecht hinunter in die Leiste | 357° | 4,3 / **6,7** / 14,0 N | 19 N | Turm etwa 250 × 64 mm, **bis 0,55 m über dem Dach** (Maschine rund 2,18 m hoch) |
| B Dach liegend | ACE nach oben → nach hinten → Rolle 180° → zurück → über der Leiste hinunter | 537° | 5,9 / **10,4** / 28,4 N | 38 N | Kassette etwa 530 × 250 × 64 mm auf dem Dach |
| C frei (Stand v21) | nur Filament, kein Schlauch im Bauraum | 60° | 2,8 / **3,8** / 6,0 N | 8 N | keiner, aber **gegen die Entscheidung vom 08.12.** (PTFE bleibt). Das ACE muss bis 0,64 m nachschieben und zurückziehen. |

\* ungünstig: µ 0,25, Spiel 0,10 mm, E 4 GPa, Spule 1,5 N.

So ist gerechnet: Für jeden Bogen nacheinander gilt T_nach = (T_vor + µ · N_Steifigkeit) · e^(µ · Winkel). N_Steifigkeit ist die Kontaktkraft, die der steife Faden in einem Bogen mit Radius R erzeugt. Sie kommt aus einem Balkenmodell des Fadens im Schlauch mit Spiel (`steif.py`) und ist je Bogen fast unabhängig vom Winkel:

| Radius | 37 mm (Werkzeug-Anschluss) | 50 | 80 | 100 | 120 |
|---|---|---|---|---|---|
| Kontaktkraft je Bogen | 11,7 N | 7,5 N | 3,7 N | 2,7 N | 2,1 N |

Der Bogen am Werkzeug-Anschluss (bis 53°, R 37 bei 5 N Zug) steckt in allen Varianten. Er macht allein rund 2 N aus.

**Empfehlung A (Turm), wenn die Höhe geht.** Er liegt bei µ 0,15 unter der Grenze von 8,5 N. B liegt darüber, und C widerspricht der Entscheidung vom 08.12. Kann die Maschine nicht 0,55 m höher werden, ist B nur mit Vorschubhilfe des ACE oder mit einem Extruder deutlich über 34 N denkbar. Das müsste der Versuch zeigen.

## 5. Frage 3: Leiste

Gerechnet am 20.12. mit `fw22` (8 Werkzeuge × 1067 Kopflagen, Station, Docks). Das Ergebnis gilt weiter:

| | Deckenleiste y −210 (Empfehlung) | über der Dockreihe y −300 | Wandtüllen z 1135 |
|---|---|---|---|
| Kollisionen | **0** | 45 | 0 |
| kleinste Luft Arme | **16 mm** | – | 5 mm |
| kleinste Luft geparkte Werkzeuge | **8 mm** | streift | 0 mm |
| Hub | 584 mm | – | 635 mm |

Mit 5,5 statt 3 N wird der Schlauch nur straffer (Durchhang 5,2 → 2,8 mm), die Luft also eher größer. Beim Turm muss die Leiste genau unter dem Turm sitzen. Bei y −210 passt das, der ACE-Ausgang liegt dann 200 mm davor (y −410).

## 6. Was vor dem Bau gemessen werden muss (eine Stunde)

1. **Haltekraft eines Docks:** Federwaage am Schlauchanschluss eines geparkten Werkzeugs, in Richtung Decke ziehen, bis es sich löst.
2. **Reibung und Steifigkeit:** 2 m PTFE 4/2 mit Filament, einmal gerade, einmal mit einem 180°-Bogen um eine Rolle R 100 und zwei 90°-Bögen R 120. Kraft am Filamentende mit einer Federwaage messen, Filament langsam ziehen. Daraus µ und die Kontaktkraft.
3. **Schubkraft des INDX-Extruders:** gegen eine Federwaage fördern, bis er rutscht.

Mit diesen drei Zahlen lässt sich `fw_v2.py` sofort neu rechnen (Werte oben in `ANN`).

## 7. Neue Auswahl für Tom

- **Version A (Empfehlung):** Turm über der Leiste, 5,5 N, Leiste y −210, alle Radien ≥ R 100. Maschine bis 0,55 m höher.
- **Version B:** Speicher liegend auf dem Dach, 5,5 N, Leiste y −210, Radien ≥ R 100. Maschine bleibt flach, braucht aber mehr Zugkraft am Extruder (10,4 N bei µ 0,15) oder die Vorschubhilfe des ACE.
- **Version C:** kein Schlauch im Bauraum (Stand v21). Wenig Reibung, aber das ACE muss der Kopfbewegung folgen, und es widerspricht der Entscheidung vom 08.12.

## 8. Grenzen der Rechnung

- Das Balkenmodell ist eben (2D), mit kleinen Auslenkungen. Reibung des Fadens auf der Rolle ist wie im Schlauch gerechnet, weil der Faden im Schlauch um die Rolle läuft.
- Die Dynamik ist vereinfacht: Durchhang, Trägheit und Eigenfrequenz wie am 20.12.
- Der Platz auf dem Dach und die Höhe des Turms sind gegen die Maße aus CAD v21 gezeichnet (Dach z 1406, Kopfrahmen 1323–1403, Nische z 1100–1345). Das Modell selbst ist nicht neu gebaut.
- Die Seitenansichten sind maßstäblich in y und z. Die Wege in x (8 Schläuche nebeneinander) sind nicht gezeichnet.

## 9. Neu rechnen

```
cd code
python fw_v2.py ../bilder   # braucht numpy, scipy, matplotlib; erster Lauf ca. 4 min (Balkenmodell), danach Sekunden (steif_cache.json)
```
