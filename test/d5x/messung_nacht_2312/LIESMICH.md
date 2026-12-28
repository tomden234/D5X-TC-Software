# Leiser Nachtmodus (Issue 147, Punkt 20), 23.12.2026, nur Simulation

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Klipper-Simulation und echtes Moonraker, Druck läuft 1:1 (kein Zeitraffer), die Nacht beginnt nach wenigen Minuten und dauert 1 min.

| Lauf | Ergebnis |
|---|---|
| Uhr | 1,0 s nach Nachtbeginn 50 %, 0,9 s nach Nachtende wieder 100 %, mitten im Druck |
| Fertig-Uhrzeit | 15 s zu spät vorhergesagt bei 276 s Druckzeit. Ohne Nachtmodus gerechnet wären es 15 s zu früh |
| Von Hand | in der Nacht 80 % eingestellt: bleibt nachts und morgens 80 % |
| Pause über das Nachtende | in der Pause ändert sich nichts, nach „Weiter“ sofort 100 % |
| Druck endet in der Nacht | danach steht das Tempo wieder auf 100 %, der nächste Druck startet normal |

- Am Anfang jedes Laufs galt noch die Vorgabe 22 bis 6 Uhr (der Test lief um 23 Uhr). Daher das erste 50 % in `ergebnis.json`.
- Der Wert „Fertig“ hängt an der gemessenen Wechselzeit (`d5x_restzeit`). Beim ersten Druck ist sie noch eine Vorgabe.
- „Leise“ heißt halbes Tempo (`M220 S50`). Wie leise das am Drucker ist, hat niemand gemessen.

## Grenzen

- Wer das Tempo von Hand ändert, schaltet den Nachtmodus für diesen Druck ab. Zurück geht es mit 100 % und „Nachts wieder leise“.
- Der Wechsel wartet auf ein laufendes Makro (Druckstart, Werkzeugwechsel).
- Der Reinigungsturm des Slicers schreibt selbst `M220 S100` in die Datei. Er ist in unserem Profil aus. Wer ihn einschaltet, druckt ab dem
  ersten Wechsel nicht mehr leise.
- Lüfter werden nicht leiser, sie gehören zum Material.

## Wiederholen

- `pytest test/d5x/test_nacht.py`: Uhr mit Sommerzeit, Handtempo, Pause, Neustart, Rechnung.
- `python messen.py` (rund 5 min, 4 Läufe nebeneinander) und `python app.py` (rund 30 s, Oberfläche im Browser, Bilder nach `bilder/`).
