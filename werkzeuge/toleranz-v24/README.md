# Toleranz- und Wärmerechnung v24 (DTC 5X)

Werkzeugbelegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm. v24 hat 8 Docks: T0, T1, T2, T3, T6, T7, T8, T9.

Gehört zu Issue 147, Punkt 10. Das Skript rechnet aus, wie weit die Düse danebenliegt, wenn ein Maß der gebauten Maschine vom Sollmaß abweicht, was eine Kalibrierung davon wegnimmt und was die warme Kammer ausmacht.

- **Ergebnis und Empfehlung:** [BERICHT.md](BERICHT.md)
- **Alle Tabellen mit Quellen, vom Skript geschrieben:** [ergebnis/tabellen.md](ergebnis/tabellen.md)

## Benutzen

```
pip install numpy matplotlib
python toleranz_v24.py                  # Form B (gerade Seiten), rund 20 Sekunden
python toleranz_v24.py --form A --aus ergebnis_A
python toleranz_v24.py --ohne-bilder    # braucht nur numpy
python -m unittest test_toleranz
```

| Datei | Inhalt |
|---|---|
| `masse_v24.json` | Sollmaße aus dem CAD v24, Form A und B. Ändert sich das CAD, nur hier anpassen. |
| `annahmen.json` | übliche und geforderte Toleranz je Maß, Werkstoffwerte, Kammertemperaturen, Quellen |
| `toleranz_v24.py` | Rechnung |
| `bilder.py` | Bilder |
| `test_toleranz.py` | 12 Prüfungen, unter anderem gegen Handrechnungen |

BERICHT.md ist von Hand geschrieben. Nach geänderten Maßen dort die Zahlen mit `ergebnis/tabellen.md` abgleichen.

## So wird gerechnet

Die Firmware berechnet aus den Sollmaßen die Höhe der 3 Wagen. Aus diesen Höhen und den wahren Maßen folgt die wahre Lage der Düse. Der Kopf darf dabei auch kippen, weil jeder der 6 Arme eine eigene Länge haben kann. Geprüft werden 222 Punkte im Druckraum Ø 420 × 500.

Verglichen werden 3 Stufen: nur Z-Null, Bett antasten, Bett antasten und einen vermessenen Probedruck. Die Kalibrierung verstellt Endschalter, Turmabstand, Turmwinkel und Armlänge je Turm, außerdem die Riementeilung. Bettnetz und die Lage des ganzen Teils sind herausgerechnet.
