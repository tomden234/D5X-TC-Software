# Trainingsplan Fehlererkennung K1/K2 – DTC (5X)

Stand 10.12.2026 (Hendriks PC). Gilt für das Training auf Toms Laptop mit den ca. 5000 Feld-Druckbildern.
Alle Skripte liegen in diesem Ordner und sind auf synthetischen Bildern getestet (`tests/`, 11 grün). Startbefehle stehen in `LAPTOP_THREAD_START.md`.

## 1. Ziel und Maßstab
- Das heutige Modell erkennt 63 % der Fehlerbilder bei ca. 3 % Fehlalarm je Bild. Das ist **je Druck** unbrauchbar (fast jeder Druck hätte einen Fehlalarm).
- Was zählt, ist die Wirkung **je Druck** nach der Abstimmung über die Zeit und beiden Kameras (`auswertung.py`):
  - Pause bei echtem Fehler: ≥ 85 % innerhalb von 10 min (H1),
  - höchstens **1 Fehlalarm je 50 Drucke** (Aufgabe 6).
- Je Bild wird angestrebt: AUC „Fehler gegen ok“ ≥ 0,95, Fehlalarm ≤ 2 % bei einer Schwelle, die ≥ 75 % der Fehlerbilder erkennt.

## 2. Klassen
| Ordner | Bedeutung | Hinweis |
|---|---|---|
| `ok` | fehlerfreier Druck, auch Dockreihe, Station, Spülstrang, Kopf in Bewegung | möglichst viele schwierige ok-Bilder (Wechsel, Wischen) |
| `spaghetti` | Fadenknäuel, Druck in der Luft | |
| `abloesung` | Teil löst sich, Ecken heben sich (Warping), Teil verschoben | Roboflow „warping“ → hier |
| `layer_shift` | Schichtversatz | in freien Sätzen kaum vorhanden: Twin-Renderbilder nutzen |
| `unterextrusion` | Lücken, dünne Wände, fehlende Linien | von außen schlecht sichtbar (schwächste Klasse) |
| `klumpen` | Klumpen am Teil oder an der Düse („blobs“, „zits“) | |

Stringing, Risse und Delamination werden **nicht** als Fehlerklasse gelernt (Zuordnung in `datensaetze.json`, `null` = nicht übernehmen).

## 3. Ordnerstruktur (Daten nie in die Nextcloud)
```
C:\dev\d5x-daten\
  bilder\<klasse>\<druck>\K1_<t>.jpg          Einzelbilder je Klasse, nach Druck gruppiert (t = Sekunden seit Druckbeginn)
  bilder\<klasse>\<druck>__<name>.jpg          ebenfalls erlaubt (Druck = Teil vor "__")
  drucke\<druck>\K1_<t>.jpg, K2_<t>.jpg, info.json   ganze Drucke als Bildfolge für die Auswertung je Druck
                                                    info.json: {"klasse": "spaghetti", "fehler_ab": 1830}  (ok-Druck: "", null)
  arbeit\manifest.csv, split.csv, lauf1\, eval1\, export\
```
Bilder ohne Druck-Zuordnung (z. B. aus Roboflow) bekommen ihren Satznamen als Druck (`rf_chang__bild.jpg`) und werden einzeln aufgeteilt; `daten_pruefen.py` meldet sie.

## 4. Aufteilung 70/15/15 nach Druck (kein Leck)
- `split.py` teilt **Drucke**, nicht Bilder: alle Bilder eines Drucks liegen im selben Teil. Sonst sähe der Test fast gleiche Nachbarbilder aus dem Training (Leck), und die Zahlen wären zu gut.
- Die Aufteilung erfolgt je Klasse, damit jede Klasse in Training, Prüfmenge (val) und Test vorkommt. Seed 7 ist fest, damit sie wiederholbar ist.
- `split.py` bricht mit Fehler ab, wenn ein Druck in zwei Teilen landet.
- Der Test bleibt bis zum Schluss unberührt: Schwellen und Early Stopping laufen nur über val.

## 5. Daten prüfen (vor jedem Training)
`daten_pruefen.py` prüft:
- kaputte und leere Bilder,
- Duplikate (SHA-1 des Inhalts) und Bilder, die in zwei Klassen liegen (Etikett prüfen!),
- unbekannte Ordner, Auflösungen, Bilder je Klasse und Drucke je Klasse.

Ergebnis: `manifest.csv` (nur gültige, eindeutige Bilder) und `daten_pruefung.json`. Rückgabe 2 heißt, dass eine Klasse fehlt: dann nicht trainieren.

## 6. Modell
- **PyTorch, kleines MobileNet-ähnliches Netz** (`gemeinsam.baue_netz`): 3×3-Faltung, 5 tiefenweise trennbare Blöcke, globales Mittel, Dropout 0,2, 6 Ausgänge.
  - Größe: ca. 48 000 Gewichte, bei 160 px ca. 0,06 GFLOP je Bild.
  - Läuft auf dem Mini-PC im Drucker mit numpy allein (`export.py` → `modell.npz`, `bewerten.py`).
  - Stärkere Variante: `--breite 1.5 --groesse 224`.
- Die alte numpy-Variante `JETZT\ergebnisse\fehlererkennung\train_cpu.py` bleibt als Rückfall, wenn torch am Laptop nicht installiert werden soll.
- Später möglich, nur nach Toms Ja (Download vortrainierter Gewichte): Feintuning eines vortrainierten MobileNetV3-Small (torchvision) als Vergleich.

## 7. Training (`train.py`)
| Punkt | Einstellung |
|---|---|
| Eingabe | 160 × 160 px RGB, normiert (Mittel 0,45, Streuung 0,25) |
| Augmentierung | Helligkeit ±25 %, Kontrast ±15 %, Drehung ±8°, Zuschnitt 85–100 %, waagerecht spiegeln; keine senkrechte Spiegelung (Schwerkraft!) |
| Klassengewichte | √(N / N_Klasse), gemittelt auf 1 (gegen Ungleichverteilung, dämpft Extreme) |
| Verlust | Kreuzentropie mit Klassengewichten, Label-Glättung 0,05 |
| Optimierer | AdamW, Lernrate 2·10⁻³, Gewichtsabnahme 10⁻⁴, Kosinus-Abfall über die Epochen |
| Stapel / Epochen | 32 / höchstens 30 |
| Early Stopping | Maß auf val = mittlere Trefferquote der Fehlerklassen − 2 × Fehlalarm auf ok-Bildern; 6 Epochen ohne Verbesserung → Ende |
| Sicherung | `letzter.pt` nach jeder Epoche; nach Abbruch oder Neustart mit `--weiter` fortsetzen |
| Reproduzierbarkeit | Seeds fest (Aufteilung 7, Training 11), Laufparameter in `train_bericht.json` |
| Last | Standard `--niedrige-last`: 2 Threads, Priorität „niedriger als normal“. Nachts auf Toms Laptop: `--hohe-last --threads <Kerne>`; GPU mit `--device gpu`, wenn CUDA da ist |
| Fortschritt | Einzeiler `Uhrzeit | train | % | Epoche | Verlust | Rest ~min` alle 5 s, je Epoche eine Zeile mit val-Werten |

## 8. Metriken
- **Je Bild** (`eval.py`, Testmenge):
  - Konfusionsmatrix (PNG), Treffer je Klasse,
  - ROC „Fehler gegen ok“ mit AUC, AUC je Fehlerklasse,
  - Schwellentabelle 0,30–0,90 (erkannt / Fehlalarm).
- **Je Druck** (`eval.py --drucke` → `bewertungen.csv` → `auswertung.py --csv`):
  - Treffer ≤ 5 / ≤ 10 min je Fehlerklasse,
  - Fehlalarm je Druck,
  - Latenz.
  - Die Werte für `d5x_fehlererkennung.cfg` werden auf ≤ 1 Fehlalarm je 50 Drucke kalibriert. Totzeit-Ereignisse (Werkzeugwechsel, Fortsetzen, Düsen-XY) kommen als `ereignisse.csv` aus dem Druckprotokoll.

## 9. Laufzeit und Last (Schätzung)
Gemessen auf Hendriks PC: synthetische Bilder, 160 px, 2 Threads, nebenher zwei andere Rechenläufe. Eine Epoche mit 180 Bildern dauerte ca. 0,6 s inklusive Augmentierung (≈ 3,3 ms je Bild).

| Schritt | 5000 Bilder, CPU 2 Threads (niedrige Last) | CPU alle Kerne (nachts) | GPU (falls vorhanden) |
|---|---|---|---|
| `daten_pruefen.py` (Hash + Öffnen) | 2–5 min | 2–5 min | – |
| Bilder einmal laden (JPEG 1080p → 160 px) | 2–4 min (erste Epoche) | 1–2 min | 1–2 min |
| Training 30 Epochen à 3500 Bilder | 6–15 min | 3–8 min | 1–3 min |
| `eval.py` Testmenge + 50 ganze Drucke (≈ 60 000 Bilder) | 10–25 min | 5–10 min | 3–5 min |
| `auswertung.py` | < 1 min | < 1 min | – |

Die Schätzung ist **nicht** auf dem Laptop gemessen; die echte Dauer steht in `train_bericht.json` („dauer_s“).
- **Speicher:** ca. 0,4 GB für 5000 Bilder im Zwischenspeicher.
- **Abbruchkriterien:** siehe `LAPTOP_THREAD_START.md`.
- **Raster:** Mit der Zeitreserve lohnt sich ein kleines Raster (Größe 160/224 × Breite 1,0/1,5 × 2 Seeds = 8 Läufe). Das beste Modell wird nach val gewählt, nicht nach Test.

## 10. Danach
1. `export.py` → `modell.npz` (numpy) und, wenn `onnx` installiert ist, `modell.onnx`.
2. Auf dem Mini-PC startet `bewerten.py --server --port 3334` (Obico-gleiche Schnittstelle). In `moonraker_d5x.conf` dann `backend: d5x` und `detector_url: http://127.0.0.1:3334` eintragen.
3. Die kalibrierten Werte aus `auswertung.py --csv` in `d5x_fehlererkennung.cfg` übernehmen. Der Modus bleibt `warn`, bis 50 echte Drucke ohne Fehlalarm gelaufen sind (H2). Dann auf `pause_2cam` stellen.
