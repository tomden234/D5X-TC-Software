Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Import-Test: Bambu-Projekt mit quadratischer Platte

`bambu_quadratisch_256.3mf` (erzeugt mit `bambu_3mf_erzeugen.py`, Tom hatte keine Datei): Drucker „Bambu Lab X1 Carbon“, Platte 256×256 mm, zwei Filamente (Weiß, Rot).

| Teil | Lage im Bambu-Projekt | Erwartung im DTC-Slicer |
|---|---|---|
| Würfel 20 mm vorne links | Ecke (18, 18) | wird auf die runde Platte angeordnet |
| Würfel 20 mm hinten rechts | Ecke (238, 238) | wird auf die runde Platte angeordnet |
| Zylinder Ø30×30 | Mitte (128, 128) | wird angeordnet |
| Stab 420×20×6 mm | (128, 60) | passt auch gedreht nicht (breiter als 2·(R−2 mm)) → Meldung mit Lösung |

Prüfen: Datei in den Slicer ziehen, Bild vorher (Bambu-Lage) und nachher (angeordnet) festhalten. Nicht in der Cloud geprüft (kein Windows-Slicer dort).
