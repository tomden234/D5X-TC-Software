# V24 Fassung 4: Stand 26.12.2026 (Zweig twin-cad-v24, nicht gemergt, nichts davon lief am Laptop)

Entschieden von Tom: CAD v24 F4 überall, ohne PTFE-Schläuche; Düsen T0-T7 (alt T6-T9 -> T4-T7,
T0 0,25 / T1-T6 0,5 / T7 1,0); Armwinkel-Grenze 74 Grad (Gelenkfestigkeit noch ungeprüft); Stift ohne T-Nummer,
Start in Platz 7.

Schnittstelle: D5X_PLOT_START STIFT=<1-7>, DX_PEN_SLOT SLOT=<1-7>|-1 CONFIRM=1, intern Werkzeug 8.
T8/T9 im G-Code bricht mit Meldung ab. Docks x für T0..T7: -147,-105,-63,-21,21,63,105,147; y -271, z 510.

## OFFEN VOR DEM ECHTEN DRUCKER: Wagengelenke 45 Grad
Mit 40 Grad sind die Docks von T0 und T7 nicht erreichbar (nötig 43,2 Grad). 45 Grad steht deshalb **nur im Twin
und in der Klipper-Simulation** (d5x_machine.json, printer_sim.cfg). Das hat Claude so gesetzt, Tom hat dazu noch
nichts gesagt. **Nicht für echte Hardware freigegeben**: erst muss belegt sein, dass die Wagengelenke 45 Grad
schaffen. Die Vorlage für den echten Drucker (printer_drucker.cfg) hat weiter 40 Grad.

## Fertig (in der Cloud getestet)
- Klipper (Zweig klipper-v24, gepusht): T0-T7, Stift als Werkzeug 8, ACE mit 8 Spuren, gespeicherte Werte werden
  beim Installieren einmal umgerechnet (deploy/d5x/nummern_t07.py, vorher Sicherung). 300 Tests grün, 3 übersprungen.
- Twin: Maschinendaten v24, Ansicht, Simulation, Druckerattrappe und G-Code-Prüfer auf T0-T7 mit Stift; die
  Firmware-Kontrollrechnung nutzt jetzt auch die v24-Kopfgelenke und Grenzen.
- Twin-Tests: 357 grün, 4 rot, 15 übersprungen (ganze Reihe, parallel).
  - tests/test_laden.py, 3 Zufallsdateien: nur in der ganzen Reihe rot, allein 31/31 grün. Dieselbe Sorte war
    schon vor V24 rot (Stand 422e8f7454). Ursache nicht untersucht.
  - tests/test_klipper_view_memory.py, 1 Test: schon vor V24 rot (Speichermessung liefert in der Cloud 0).

## Am Laptop zu tun (in dieser Reihenfolge)
1. CAD umwandeln (CAD liegt in C:\dev\d5x-twin-cache\step\v24, letzter Lauf wurde abgebrochen):
   `python -m d5x_twin.cli --cache C:/dev/d5x-twin-cache/geometry/v24 convert-cad C:/dev/d5x-twin-cache/step/v24`
2. Twin mit dem CAD starten und ansehen: 8 Docks, Farben, Stift-Kachel. Die Ansicht wurde noch nicht angeschaut.
3. Twin-Tests einmal dort laufen lassen (mit CAD, die Kollisionsprüfungen brauchen es).
4. VM: den **kompletten** Klipper-Stand aus klipper-v24 kopieren, klipper-sim-mcu neu bauen, deploy/d5x/install.sh
   ausführen (dabei läuft die Umnummerierung; der Installationslauf ist noch ungetestet).
5. Simulation prüfen: Werkzeugwechsel T0-T7 (vor allem T0 und T7), Stift holen und zurücklegen, ein Druck.
6. Docks und Stationspunkte neu einlernen.

## Noch beachten
- Alt geslicte Dateien: T6/T7 meinen jetzt andere Düsen (T7 ist 1,0 mm). Neu slicen.
- Die Handy-App (Zweig main) ist noch nicht auf T0-T7 umgestellt.
- printer_drucker.cfg bindet jetzt d5x_cad_v24.cfg ein (mit Warnhinweis).
- Laufender Twin (claude/twin-vorfuehren): unverändert.
