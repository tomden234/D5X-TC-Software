# Unnötige Werkzeugwechsel: Zählung und Untergrenze (Paket J, 22.12.2026)

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

**Ergebnis: Beim Sortieren ist nichts zu holen.** Die Majora-Maske braucht 2579 Wechsel, weniger als 2578 geht mit
diesen Farben und Schichten nicht. Am Slicer-Code wurde deshalb nichts geändert.

Slicer-Stand `389af5dce6`, unter Linux gebaut, Profil „DTC (5X) Mixed nozzles“.

| Teil | Schichten | Wechsel | kleinstmöglich | darüber |
|---|---|---|---|---|
| Maske Platte 1, 0,25 mm, 6 Farben | 799 | 2579 | 2578 | 0,04 % |
| Maske Platte 1, 0,35 mm, 6 Farben | 571 | 1841 | 1841 | 0,00 % |
| Maske Platte 1, 0,25 mm, 8 Farben (gedacht: acht 0,5er Düsen) | 799 | 3326 | 3325 | 0,03 % |
| Maske Platte 2, 0,25 mm, 3 Farben | 337 | 365 | 364 | 0,27 % |

Ziel im Auftrag: höchstens 5 % darüber.

## Rechnung
- Jedes Werkzeug druckt je Schicht genau einmal. Eine Schicht mit n Farben braucht also n − 1 Wechsel.
- Der Übergang zur nächsten Schicht kostet nichts, wenn das letzte Werkzeug dort als erstes weiterdruckt.
- Die kleinste Zahl über alle Schichten rechnet `rechnung.py` exakt aus (beste Wahl von erstem und letztem Werkzeug je
  Schicht). Derselbe Rechenweg in C++ stimmt in 6000 kleinen Zufallsfällen mit dem Durchprobieren aller Reihenfolgen
  überein (`pruefung_alle_reihenfolgen.cpp`).
- Im G-Code der Platte 1 stehen genauso viele Wechsel wie im Plan (2579, gezählt mit `src/d5x/cmyk/tools/gcode_stats.py`).
  Kein Werkzeug kommt in einer Schicht doppelt vor, keines wird geholt, ohne zu drucken.

## Entwurf, nicht eingebaut
`entwurf_wenigste_wechsel.patch` (nur `ToolOrdering.cpp`, nur für die DTC) erreicht die kleinste Zahl genau: 2578 statt
2579 und 364 statt 365. Alle Druckbewegungen sind je Schicht und Werkzeug gleich (4 076 004 und 376 687 Bewegungen,
0 Abweichungen). Das spart einen Wechsel je Druck: 14 s laut Profil, 35–39 s laut Klipper-Simulation. Dafür lohnt sich
eine Abweichung von OrcaSlicer nicht. Bei künstlichen Zufallsschichten, in denen die Farben ständig wechseln, wären es
bis zu 2,9 % (`zufallsschichten.py`).

## Was die Zahl wirklich senkt (nicht Teil des Pakets)
| Hebel | Wechsel an Platte 1 | Preis |
|---|---|---|
| 0,35 statt 0,25 mm Schichthöhe | 1841 statt 2579 (−29 %), 2,9 h bei 14 s je Wechsel | gröbere Oberfläche |
| Andere Farben auf einem Kopf zusammenlegen (8 auf 6) | 2025 bis 2932 | andere Farben (`farben_zusammenlegen.py`) |

## Grenzen
- Tom hat 2708 Wechsel gemessen, hier sind es 2579. Beim Einlesen wurden die ähnlichsten Farben zusammengelegt
  (rot/orange und lila/blau). Mit anderen Paaren kommen andere Zahlen heraus, zum Beispiel 2701 mit lila/orange und
  schwarz/blau. Ob das der Grund ist, ist nicht geprüft.
- Gemessen mit einem kleinen Messprogramm auf dem Slicer-Kern (`messprogramm/`), nicht mit der App.
- Nicht gemessen: Prime-Turm, Stützen mit eigenem Werkzeug, gemischte Farben, Druck Objekt für Objekt.
- Der Entwurf ist nur an den Platten 1 und 2 gelaufen, die Slicer-Tests liefen damit nicht.

## Nachrechnen
    python3 plan.py schichten/*.json          # Tabelle oben
    python3 auswerten.py datei.gcode          # beliebigen G-Code zählen, mit Untergrenze
    python3 vergleich.py alt.gcode neu.gcode  # gleiche Druckbewegungen? (mit PYTHONHASHSEED=0)
