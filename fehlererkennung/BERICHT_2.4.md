# Messbericht 2.4 – Fehlererkennung K1/K2 (Simulation, keine Messung)
Stand 2026-12-09, Nacht-Teil 2, nur CPU (1 Kern, nice 19, je Lauf ~2 min).

**Wichtig:** Echte Bilder gab es heute Nacht nicht. Die Twin-Renderbilder und das heutige Modell (63 %) liegen auf dem Laptop. Die freien Datensätze (Kaggle, Roboflow, Hugging Face, Zenodo) sind aus der Cloud gesperrt. Auf GitHub gab es nur einen Satz mit 94 guten und 1 schlechten Bild, der unbrauchbar ist. Die Zahlen unten zeigen daher nur, **wie viel das Verfahren** (Abstimmung über die Zeit, zwei Kameras) aus einem Modell mit 63 % pro Bild herausholt. Die echte Messung macht dasselbe Skript in Teil 3 mit `--csv`.

## Annahmen der Simulation
- 400 Drucke mit 1–6 h, Bild alle 10 s je Kamera. Die Hälfte hat einen Fehler, der zwischen 15 % und 90 % der Druckzeit beginnt und sichtbar bleibt.
- Pro Bild bei Schwelle 0,6 werden im Mittel **63 % der Fehlerbilder** erkannt (Stand heute), mit **3 % Fehlalarm** auf guten Bildern.
- Pro Klasse und Kamera (K1/K2) wird so oft erkannt: Spaghetti 80/75 %, Ablösung 65/70 %, Layer-Shift 55/60 %, Unterextrusion 45/40 %, Klumpen 62/58 %.
- Aufeinanderfolgende Bilder hängen stark zusammen (ρ 0,85). In 10 % der Drucke gibt es dazu kurze Störphasen von 30–120 s, die wie Fehler aussehen.
- Ein **Treffer** ist eine Aktion höchstens 5 bzw. 10 min nach Fehlerbeginn. Ein **Fehlalarm** ist ein Druck mit einer Aktion vor dem Fehler oder ohne Fehler, gezählt pro Druck.

## Ergebnis (pro Druck)
| Verfahren | Treffer ≤ 5 min | Treffer ≤ 10 min | Fehlalarm |
|---|---|---|---|
| Heute: Einzelbild, 1 Kamera, Schwelle 0,6 | 0,5 % (Alarm fast immer vorher) | 0,5 % | **99,8 %** |
| `warn` / `pause_1cam`: 1 Kamera, 18 von 24 Bildern ≥ 0,6 | 66,5 % | – | 2,8 % |
| dto. 10-min-Fenster (24 von 30 ≥ 0,5) | – | 87,1 % | 1,5 % |
| **`pause_2cam`: K1 und K2 je 3 von 5 ≥ 0,7** | **78,4 %** | **92,8 %** | **1,8 %** |
| Meldungen dazu im Modus `pause_2cam` | 80,4 % | 92,3 % | 4,5 % |

Pro Bild bleibt es bei 63 % Treffern und 2,9 % Fehlalarm. Pro Druck ist das unbrauchbar, weil in jedem Druck irgendwann ein Bild falsch anschlägt.

### Je Fehlerklasse, `pause_2cam` (3 von 5 ≥ 0,7)
| Klasse | n | Treffer ≤ 5 min | Treffer ≤ 10 min | Latenz (Median) |
|---|---|---|---|---|
| Spaghetti | 38 | 94,7 % | 100 % | 38 s |
| Ablösung/Warping | 48 | 85,4 % | 95,8 % | 59 s |
| Layer-Shift | 37 | 73,0 % | 100 % | 111 s |
| Unterextrusion | 33 | 39,4 % | 63,6 % | 39 s |
| Klumpen | 38 | 92,1 % | 100 % | 96 s |

Gegen die Mindestmarke H1 (≥ 85 % bei ≤ 5 % Fehlalarm):
- Mit einem Antwortfenster von 10 min wird sie erreicht (92,8 % / 1,8 %).
- Mit 5 min wird sie knapp verfehlt (78,4 %).
- Unterextrusion bleibt die schwache Klasse. Sie ist von außen schlecht zu sehen und braucht ein besseres Modell oder die Düsenkamera K3.

## Folgerung / Einstellungen (in `klipper/d5x_fehlererkennung.cfg` eingetragen)
- Eine Kamera allein: `threshold 0.6`, `votes 18`, `window 24` (streng, etwa 4 min).
- Beide Kameras einig: `threshold_2cam 0.7`, `votes_2cam 3`, `window_2cam 5`.
- Empfohlener Modus nach der echten Messung ist `pause_2cam`. Bis dahin bleibt `warn` eingestellt (H2: „erst Warnung“).
- Fällt eine Kamera aus (30 s ohne Bild), gibt `pause_2cam` nur Meldungen und pausiert nicht.

## Teil 3: echte Messung (Schritte in EINSPIELEN_AM_LAPTOP.md)
1. Daten sammeln: Twin-Renderbilder (vorhanden) und freie Datensätze (Download am Laptop erlaubt). Je Klasse in einen Ordner legen: `ok/`, `spaghetti/`, `abloesung/`, `layer_shift/`, `unterextrusion/`, `klumpen/`.
2. Modell: das heutige 63-%-Modell oder `train_cpu.py train daten modell.npz` (numpy + Pillow, CPU, Bericht je Klasse).
3. Bildfolgen ganzer Drucke bewerten mit `train_cpu.py score …`, oder die Obico-Ausgabe als CSV übernehmen.
4. `auswertung.py --csv bewertungen.csv --json ergebnis.json`. Das liefert dieselben Tabellen mit echten Zahlen und die besten Schwellen. Diese Werte dann in die cfg eintragen.

Dateien: `auswertung.py`, `train_cpu.py`, `sim_ergebnis_300s.json`, `sim_ergebnis_600s.json`.
