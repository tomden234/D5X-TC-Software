# Zwei Schichten pro Besuch (Idee 1)

Sortiert fertigen G-Code so um, dass ein Werkzeug pro Besuch mehr druckt und seltener gewechselt wird.

Im Slicer: Druckeinstellungen → Sonstiges → Nachbearbeitungs-Skripte:
`python <Pfad>/zwei_schichten.py --modus 2` (braucht numpy). `aus` lässt die Datei Byte für Byte, `2` hält höchstens
zwei Schichten offen, `inseln` bis 1 mm (nur an der Testdatei geprüft). Prüfen: `python pruefen.py alt.gcode neu.gcode`
Die erste Schicht bleibt immer unverändert. Tests: `python -m pytest .`

## Stand 23.12. (Entwurf)
- Maske (0,25 mm, 6 Farben): 2014 statt 2581 Wechsel. Ziel war höchstens 2012, also 2 darüber.
- Prüfskript an der ganzen Maske: je Schicht und Werkzeug gleich viel Material, nichts zu früh gedruckt (1,2 mm).
  Danach kam noch die Temperatur-Weitergabe dazu; mit dieser Endfassung lief die ganze Maske nicht noch einmal.
- Rechnet an der Maske etwa 5 Minuten und braucht mehrere GB Arbeitsspeicher.
- Nicht unterstützt (bricht mit Meldung ab, Datei bleibt): Bögen (G2/G3), Vasenmodus, unbekannte Befehle zwischen Bahnen.

## Fehlt
1. Klipper-Simulation eines Ausschnitts zu Ende laufen lassen und Ergebnis prüfen.
2. Ganze Maske mit der Endfassung neu rechnen und prüfen; die 2 Wechsel holen (breitere Suche brachte 2010 ohne
   erste Schicht, gleich viel wie vorher).
3. `inseln` an der Maske rechnen.
4. Schalter im Slicer-Menü (braucht einen Slicer-Bau), Testdruck (Aussehen, Abkühlzeit).
