# Fehlererkennung: Training in Google Colab

Skripte stammen aus `C:\dev\d5x-fehler` (Stand 20.12.2026). Notebook: `colab_training.ipynb`.

## Einmalig (Tom)
1. Auf dem Laptop ein ZIP bauen: Ordner `skripte/` (alle .py aus diesem Ordner) + `bilder/` (aus `C:\dev\d5x-daten\bilder`, ca. 225 MB). Bilder bleiben privat, nicht in GitHub.
2. ZIP nach Google Drive: `MeinDrive/D5X/d5x-training.zip`.
3. Notebook in Colab öffnen (Datei > Notebook hochladen), Laufzeit GPU, Alle ausführen. Google-Login macht Tom selbst.

## Fortsetzen
Nach Trennung/Neustart: Alle ausführen. `letzter.pt` liegt in Drive (`D5X/lauf1`), das Training macht dort weiter.

## Hinweise
- Das Netz hat nur ca. 48 000 Gewichte; ein Lauf dauert auf GPU laut Plan 1–3 min. Ein Wiederanstoß alle paar Stunden ist hier nicht nötig.
- Colab-Regeln (FAQ, Stand 20.12.2026): Free max. 12 h, GPU nicht garantiert, Limits nicht veröffentlicht, Umgehung von Limits und Mehrfach-Accounts verboten, Auto-Reconnect-Skripte nicht ausdrücklich geregelt. Deshalb kein Keep-alive-Trick.
