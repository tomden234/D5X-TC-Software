# Zwei Schichten pro Besuch (Idee 1)

Sortiert fertigen G-Code so um, dass ein Werkzeug pro Besuch mehr druckt und seltener gewechselt wird.

Im Slicer: Druckeinstellungen → Sonstiges → Nachbearbeitungs-Skripte:
`python <Pfad>/zwei_schichten.py --modus 2` (braucht numpy).

| Modus | Wirkung |
|---|---|
| `aus` (Vorgabe) | Datei bleibt Byte für Byte |
| `2` | höchstens 2 Schichten gleichzeitig offen |
| `inseln` | bis 1 mm voraus, wo weit und breit nichts Tieferes fehlt |

Die erste Schicht bleibt immer, wie sie ist. Prüfen: `python pruefen.py alt.gcode neu.gcode`. Tests: `python -m pytest .`

## Ergebnis an der Maske (0,25 mm, 6 Farben, 2581 Wechsel)
- `2`: 2014 Wechsel, 567 weniger. Bei 34,1 s je Wechsel sind das rechnerisch 5,4 h; Abkühlzeiten gehen davon ab.
  Ziel war höchstens 2012. Die 2 fehlen: 8 Suchvarianten (Strahlbreite bis 2048, andere Bewertungen) enden alle beim
  gleichen Wert. Weniger ginge nur mit kleinerem Düsenabstand oder einer umsortierten ersten Schicht.
- Prüfskript an der ganzen Maske: je Schicht und Werkzeug gleich viel Material, nichts zu früh gedruckt.
- `inseln`: 1999 Wechsel, 582 weniger (rechnerisch 5,5 h), ebenfalls geprüft. Mehr Weg zwischen den Schichten: die Teile kühlen
  ungleicher ab, das ist nicht gerechnet.
- Klipper-Simulation der ersten 12 Schichten (`2`): ohne Fehler durchgelaufen, 35 Werkzeugwechsel.

## Grenzen
- Rechnet an der Maske 4 Minuten (`inseln` etwa 7) und braucht mehrere GB Arbeitsspeicher.
- Nicht unterstützt (bricht mit Meldung ab, die Datei bleibt): Bögen (G2/G3), Vasenmodus, unbekannte Befehle zwischen
  den Bahnen.
- Noch nicht gedruckt: Aussehen und Abkühlzeit zeigt erst ein Testdruck.
- Ein Schalter im Slicer-Menü wäre ein eigener Slicer-Bau.
