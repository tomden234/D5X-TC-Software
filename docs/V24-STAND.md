# V24 Fassung 4: Stand 25.12.2026, abends (Zweig twin-cad-v24, unfertig, nicht mergen)

Entschieden von Tom: CAD v24 F4 überall, ohne PTFE-Schläuche; Düsen T0-T7 (alt T6-T9 -> T4-T7,
T0 0,25 / T1-T6 0,5 / T7 1,0); Armwinkel-Grenze 74 Grad (Gelenkfestigkeit noch ungeprüft); Stift ohne T-Nummer,
Start in Platz 7.

Schnittstelle: D5X_PLOT_START STIFT=<1-7>, DX_PEN_SLOT SLOT=<1-7>|-1 CONFIRM=1, intern Werkzeug 8.

## Fertig
- d5x_twin/data/d5x_machine.json + schema.json: T0-T7, 8 Docks, Türme 220/320/90, 74 Grad (alt: d5x_machine_v23.json).
- CAD-Umwandlung kann v24; Teile PTFE_/Zugseil_ werden weggelassen.
- G-Code-Prüfer d5x_check auf T0-T7.

## Offen (Twin)
- CAD umwandeln (braucht den Laptop, CAD liegt in C:\dev\d5x-twin-cache\step\v24; Lauf wurde abgebrochen):
  `python -m d5x_twin.cli --cache C:/dev/d5x-twin-cache/geometry/v24 convert-cad C:/dev/d5x-twin-cache/step/v24`
- Stift in Ansicht/Simulation: hub.py (tool_change, Düsenlisten 0,1,2,3,6..9), phantom_view.html (Kacheln T4/T5),
  carousel.py, moonraker_mock.py (10 Werkzeuge), timeline.DEFAULT_COLORS.
- d5x_soak/firmware/d5x_geometry.py: joint_angles wie im Klipper-Zweig.
- Tests (tests/) auf T0-T7 anpassen.
- d5x_check: test_ganzer_bauraum_erreichbar rot: bei Radius 210 sind 44 von 2592 Posen ausserhalb
  (Gelenkkegel am Wagen 40,x > 40 Grad, ein Teil Wagenweg). CAD schlägt andere Grenze vor (seitliches Kippen
  <= 45 Grad): nicht geändert, braucht Toms Ja. test_tempo war nur unter Last zu langsam (nachprüfen).

## Offen (Klipper, Zweig klipper-v24)
- Umnummerieren auf T0-T7, Stift als Werkzeug 8, gespeicherte Werte einmalig umrechnen (mit Sicherung).
- Tests laufen nur unter Linux (VM, dort fehlt pytest), Simulation noch auf V23.

## Ohne Laptop möglich
Alle Code- und Test-Änderungen in der Cloud. Nur mit Laptop: CAD-Umwandlung, VM-Simulation, laufender Twin.

Laufender Twin (claude/twin-vorfuehren) und Simulation: unverändert.
