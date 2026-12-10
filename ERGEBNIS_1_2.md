# ERGEBNIS 1.2 – Delta-Speed (DTC (5X))
Stand 09.12.2026.

- Branches `archiv-kippen` und `delta-speed` gibt es in Toms Stand schon (Kippen abgetrennt, nichts gelöscht; das Kippen bleibt über die Maschinen-Eigenschaft I1 abschaltbar, E-Plan 2 bleibt möglich). Nichts doppelt gemacht.
- Nachgezogen nach D5 / CAD_AUSWAHL (Basis v15, Front v17b mit ACE, Filamentweg fw18, aus v16 nur K2-Fix):
  - Twin-Planer `max_accel` **12 000 mm/s²** (vorher 18 000), Quelle im JSON vermerkt (Twin + Slicer-Ressource `d5x_machine.json`).
  - Slicer-Profil `fdm_machine_d5x_common.json`: `machine_max_acceleration_extruding/_travel/_x/_y` **20 000** (vorher 18 000). 30 000 schaffen die NEMA 23 nicht; 1000 mm/s Leerfahrt nur in der Bettmitte.
- Klipper (Cloud 2.5): Start mit 12 000, `D5X_TEMPO STUFE=voll` → 20 000 erst nach Input-Shaper-Messung.
- `CAD_AUSWAHL.md` liegt bei (aus der Cloud-Ablage, unverändert).
- Slicer **nicht gebaut** (keine Abhängigkeiten, keine Installation) → Bau + Ansehen am Laptop.
