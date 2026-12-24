# Druckausgleich und Höchsttempo selbst messen (Issue 147, Punkt 17)

Jede Düse misst mit der Waage im INDX-Kopf zwei Werte:

- **Druckausgleich** (Pressure Advance): Wie viel früher der Motor schieben und nachlassen muss, damit Ecken sauber werden.
- **Höchsttempo:** Wie viel Filament je Sekunde die Düse wirklich schmilzt.

Beide gehören zu einer Düse **und** ihrem Filament (Material und Farbe). Gemessen wird nur vor dem Druck. Während eines
Drucks oder einer Pause lehnt der Befehl ab.

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

## Bedienen
Vorher: Waage kalibriert, Station eingelernt, Platte leer, `G28`, Filament je Werkzeug eingetragen
(`D5X_HEAD_SET HEAD=<n> MATERIAL=<…> COLOR=<…>`).

| Befehl | Wirkung |
| --- | --- |
| `DX_DRUCKAUSGLEICH` | Werte aller Werkzeuge |
| `DX_DRUCKAUSGLEICH ALLE=1` | alle Werkzeuge mit Filament messen |
| `DX_DRUCKAUSGLEICH ALLE=1 NUR_FEHLENDE=1` | nur die ohne eigenen Wert |
| `DX_DRUCKAUSGLEICH T=3 [TEMP=215]` | ein Werkzeug |
| `DX_DRUCKAUSGLEICH STOPP=1` | nach dem laufenden Werkzeug aufhören (höchstens 4 Minuten) |
| `DX_DRUCKAUSGLEICH AN=0` | gemessene Werte nicht verwenden |
| `DX_DRUCKAUSGLEICH VERGESSEN=3` | Werte von T3 löschen |

## Ablauf je Werkzeug
1. Werkzeug holen, auf Dockhöhe über den Fallschacht der Reinigungsstation, senkrecht hinunter bis 12 mm über die
   Spülhöhe. Der Faden fällt in den Schacht.
2. **Höchsttempo:** bis zu 14 Stufen mit immer mehr Filament. Schluss ist, sobald die Kraft stärker steigt als am Anfang,
   unruhig wird, zusammenbricht oder die Düse 3 °C verliert. Gespeichert wird 15 % weniger.
3. **Druckausgleich:** neun Werte von 0 bis 0,08 s, je zehnmal langsam und schnell. Nach dem Abbremsen kommt noch das
   Filament heraus, das in der Düse gestaucht war. Beim richtigen Wert bleibt nichts übrig.
4. Spülen und abwischen wie nach jedem Wechsel.

Ein Wert wird nur übernommen, wenn die Messung in sich stimmt: Die Kraft folgt dem Druckausgleich, die Werte streuen
wenig, und eine zweite Rechnung (die Zeitkonstante der Düse) kommt auf dasselbe. Sonst bleibt der alte Wert.

## Welcher Wert gilt
Nach jedem Werkzeugwechsel, bei geändertem Filament und beim Druckstart:

1. der eigene Wert des Werkzeugs für dieses Filament,
2. sonst der eines anderen Werkzeugs mit gleichem Filament und gleicher Düse,
3. sonst `pressure_advance` aus `[extruder]` (heute 0). Der Wert des vorigen Werkzeugs bleibt nie stehen.

Schaltet jemand im Filamentprofil des Slicers den Druckausgleich ein, gewinnt der Slicer, weil sein Befehl nach dem
Wechsel kommt. **Das Höchsttempo wird nur gespeichert und angezeigt.** Begrenzen muss es der Slicer, das ist noch nicht gebaut.

## Kollision
`test/d5x/messung_druckausgleich_2312/kollision_v24.py` prüft Kopf, Arme und Wagen mit den CAD-Teilen von v24 (Form B)
in 92 Stellungen: von allen 8 Docks zum Schacht, hinunter, Hin und Her beim Messen. Keine Berührung.

| Weg | Kopf und Arme | Wagen |
| --- | --- | --- |
| auf Dockhöhe hinüber | 4,7 mm (Arm A zum Motor A) | 1,0 mm (Schienenanschlag, so gebaut) |
| hinunter | über 6 mm | 1,0 mm (Schienenanschlag, so gebaut) |
| beim Messen | über 6 mm | 2,8 mm (Dämmstreifen hinten) |

Außerhalb des Druckraums darf der Kopf beim Fahren sonst nicht extrudieren. Für die Messung ist nur der Fleck über dem Schacht
(± 2 mm) frei, die Prüfung auf Anstoßen und Reichweite läuft weiter (`purge_spot` in `klippy/kinematics/d5x.py`).

## In der Simulation gemessen
`test/d5x/messung_druckausgleich_2312/lauf.py`: echter Klipper, virtuelle Platinen, nachgestellte Waage. Jede Düse der
Simulation hat eigene Werte, die der Befehl nicht kennt.

| Werkzeug | Druckausgleich echt | gemessen | Höchsttempo echt | gespeichert |
| --- | --- | --- | --- | --- |
| T0 | 0,060 s | 0,057 s | 9 mm³/s | 9 mm³/s |
| T1 | 0,040 s | 0,040 s | 24 mm³/s | 23 mm³/s |
| T2 | 0,036 s | 0,037 s | 27 mm³/s | 25 mm³/s |
| T3 | 0,044 s | 0,043 s | 22 mm³/s | 21 mm³/s |
| T6 | 0,048 s | 0,048 s | 30 mm³/s | 27 mm³/s |
| T7 | 0,031 s | 0,029 s | 25 mm³/s | 25 mm³/s |
| T8 | 0,053 s | 0,054 s | 20 mm³/s | 18 mm³/s |
| T9 | 0,024 s | 0,024 s | 45 mm³/s | 41 mm³/s |

Alle 8 zusammen: **24 Minuten und 9 g Filament.** Mit den Dockplätzen von v24 kommt dasselbe heraus. Am Drucker dauert es
länger, weil er bis zum Motortest langsamer zu den Docks fährt. Danach ein Druck mit T1 und T3: Nach jedem
Wechsel galt der Wert des Werkzeugs.

## Was nur der Drucker zeigen kann
- Alle Zahlen in `d5x_druckausgleich.cfg` sind ungemessen, auch Höhe, Tempo und Temperaturen.
- Wie eine echte Düse über ihrem Höchsttempo reagiert, ist in der Simulation angenommen.
- Ob der Faden sauber in den Schacht fällt oder sich an der Düse staut. Beim ersten Mal zusehen.
- Ob die Zeit der Waage stimmt (`sensor_delay` 3 ms). Ein Fehler dort geht genauso groß in den Druckausgleich ein.

## Herkunft
Idee und Verfahren stammen von [INDX_auto_PA](https://github.com/oliv2776/INDX_auto_PA) (Stand `47a925ce`, AGPL-3.0), noch ein
Versuch, bisher auf einem Drucker getestet, kein Delta. Es baut auf [PrusaPATuner](https://github.com/CNCKitchen/PrusaPATuner)
von CNC Kitchen (AGPL-3.0) auf. Welche Teile der Rechnung von dort kommen, steht im Kopf von `d5x_pa_rechnung.py`. Dort neu:
Die Kraft wird erst in Filament umgerechnet. Unsere beiden Dateien stehen deshalb auch unter AGPL-3.0.
