# ERGEBNIS 2.4 – Fehlererkennung K1/K2 (H1–H3), nur CPU
Stand 2026-12-09, Nacht-Teil 2. **Klipper-Option `error_detect_mode` und die Verbindung Kamera → Klipper sind fertig und getestet. Das Verfahren ist verbessert und in einer Simulation gemessen. Die echte Messung mit Bildern folgt in Teil 3.**

## Ergebnis
- **`error_detect_mode`** (H2) im neuen Modul `[d5x_fehlererkennung]` (`klipper/extras/d5x_fehlererkennung.py`, `klipper/d5x_fehlererkennung.cfg`). Werte: `warn` | `pause_2cam` | `pause_1cam` | `off`. Umschalten zur Laufzeit mit `D5X_ERROR_DETECT_MODE MODE=…`.
  - Weitere Befehle: `D5X_ERROR_SCORE`, `D5X_ERROR_DETECT_START/STOP` (im PRINT_START/END), `D5X_ERROR_ACK`, `D5X_ERROR_DETECT_STATUS`.
  - Meldungen gehen über `_D5X_NOTIFY` (Slicer „!“ + ntfy). Eine Pause läuft über `PAUSE` (Park, nach 2 min alles runter, wie E4).
- **Bewertung der Kamerabilder** über die Moonraker-Komponente `moonraker/d5x_fehler.py`.
  - Alle 10 s holt sie je Kamera einen Schnappschuss und schickt ihn an den Detektor. Das ist die Obico-ML-API (CPU) oder später das eigene Modell.
  - Das Ergebnis geht als `D5X_ERROR_SCORE` an Klipper.
  - Liefert eine Kamera kein Bild, gilt sie als offline. Dann gibt es keine Pause aus nur einer Kamera.
- **Verfahren verbessert:** Statt einzelner Bilder entscheidet eine Abstimmung über die letzten Bilder, mit getrennten Schwellen für eine Kamera und für zwei Kameras.
  - Simulation mit einem Modell auf dem heutigen Stand (63 % pro Bild): `pause_2cam` erkennt **78 % der Fehler in 5 min bzw. 93 % in 10 min bei 1,8 % Fehlalarm pro Druck**.
  - Einzelbild-Auslösung heute: Fehlalarm in praktisch jedem Druck.
  - → `fehlererkennung/BERICHT_2.4.md` (mit Tabelle je Fehlerklasse).
- **Grundmodell nur mit CPU** für Teil 3: `fehlererkennung/train_cpu.py` (numpy + Pillow, ohne GPU und ohne Download). Auswertung echter Bewertungen mit `fehlererkennung/auswertung.py --csv`.
- Tests: `tests/test_fehlererkennung.py` (10): Abstimmung, alle Modi, Kamera offline, Startverzögerung, Quittieren, Obico-Antwort, Moonraker → Klipper, Rauchtest Modell. Gesamt 62/62 grün.

## Was nicht ging (und warum)
- Keine echten Bilder in der Cloud. Twin-Renderbilder und das 63-%-Modell liegen auf dem Laptop. Kaggle, Roboflow, Hugging Face und Zenodo sind aus der Cloud gesperrt. → Die Zahlen sind eine **Simulation**, keine Messung. In Teil 3 erzeugt dasselbe Skript die echten Zahlen.
- Obico-ML-API ist nicht installiert: das braucht Toms Ja (Docker auf dem Mini-PC bzw. in der VM).

## Annahmen
- „63 %“ = Trefferquote pro Bild. Der Fehlalarm pro Bild ist mit 3 % angenommen, die Sichtbarkeit je Klasse und Kamera ist geschätzt (BERICHT).
- Ein Bild alle 10 s je Kamera. Die ersten 2 min eines Drucks werden nicht bewertet (Spülstrich, erste Lage).
- Bis zur echten Messung bleibt der Modus `warn` (H2).
