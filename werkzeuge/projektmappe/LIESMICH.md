# Projektmappe

Baut aus allen Änderungen auf GitHub eine Word-Datei für die Abschlussarbeit: nach Kapiteln sortiert, je Änderung Person, Link, Messwert, Bild und eine Zeile für euren Satz. Nichts wird dazuerfunden. Was fehlt, steht als Lücke da.

```
pip install python-docx pillow
python werkzeuge/projektmappe/mappe.py Projektmappe.docx
```

Braucht ein angemeldetes `gh`.

- **Euer Text:** in die Zeilen „Hier fehlt dein Satz“ und „Name fehlt“ schreiben. Beim nächsten Lauf mit derselben Datei bleiben sie erhalten. Alles andere wird neu gebaut, die alte Fassung liegt als `.alt.docx` daneben.
- **Eigene Bilder:** `--bilder ORDNER`, Dateiname = Nummer, z. B. `136.png`.
- **Kapitel ändern:** `kapitel.json`. Neue Änderungen landen unter „Noch nicht einsortiert“.
- **KI:** Titel und Messwerte stammen von GitHub (grau). Ob das in der Arbeit erlaubt ist, vorher mit der Lehrkraft klären.

Die fertige Word-Datei gehört nicht ins Repo.
