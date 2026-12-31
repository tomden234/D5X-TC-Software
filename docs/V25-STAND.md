# Twin auf CAD v25 Fassung 4d (31.12.2026)

Zweig `twin-cad-v25`. Nichts davon ist an echter Hardware geprüft.

- Maschinendaten: Turmlage über `joint_xy` / `joint_half_spacing`, Docks T0-T7 (Düse z 505), Stiftreihe S0-S7 (z 285, im CAD als S1-S8 gezählt), Wischhöhe z 5.
- Stift: `DX_STIFT S=0..7` bzw. `DX_PEN_HOLEN S=n`, Vorgabe S0 (wie Klipper). Höhenwechsel zwischen den Reihen bei y −161.
- Kontrolle: Gelenkkugeln aus dem STEP decken sich auf 0,01 mm mit der Kinematik.
- Nicht dargestellt und nicht kollisionsgeprüft: Schläuche, Leitung und Energiekette, die mit Armpaar C mitlaufen.
- Offen: Fehlerverstärkung ab r 120 teils über der Twin-Grenze 8 (bis 8,6; v24 bis 7,2). Grenze nicht geändert.
- Kameras: K1 37 tiefer, K2 36,5 weiter hinten, K4-Ziel z 532 (aus den CAD-Teilen, Blickfelder nicht nachgeprüft). Massen kommen aus den CAD-Teilen.
- Klipper: Zweig `klipper-v25` (d5x_cad_v25.cfg, Stiftreihe). Slicer und Klipper-VM stehen noch auf v24.

Neu umwandeln: `python -m d5x_twin.cli --cache C:/dev/d5x-twin-cache/geometry/v25 convert-cad C:/dev/d5x-twin-cache/step/v25`
