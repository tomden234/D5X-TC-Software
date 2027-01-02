# Twin auf CAD v25 Fassung 4d (31.12.2026)

Zweig `twin-cad-v25`. Nichts davon ist an echter Hardware geprüft.

- Maschinendaten: Turmlage über `joint_xy` / `joint_half_spacing`, Docks T0-T7 (Düse z 505), Stiftreihe S0-S7 (z 285, im CAD als S1-S8 gezählt), Wischhöhe z 5.
- Stift: `DX_STIFT S=0..7` bzw. `DX_PEN_HOLEN S=n`, Vorgabe S0 (wie Klipper). Höhenwechsel zwischen den Reihen bei y −161.
- Kontrolle: Gelenkkugeln aus dem STEP decken sich auf 0,01 mm mit der Kinematik.
- Nicht dargestellt und nicht kollisionsgeprüft: Schläuche, Leitung und Energiekette, die mit Armpaar C mitlaufen.
- Fehlerverstärkung am Rand bis 8,6 (v24 bis 7,2): Grenze am 01.01.2027 von 8 auf 9 angehoben (Tom). Bei 0,02 mm Schlittenfehler schlimmstenfalls ca. 0,18 statt 0,17 mm an der Düse.
- Kameras: K1 37 tiefer, K2 36,5 weiter hinten, K4-Ziel z 532 (aus den CAD-Teilen, Blickfelder nicht nachgeprüft). Massen kommen aus den CAD-Teilen.
- Klipper: Zweig `klipper-v25` (d5x_cad_v25.cfg, Stiftreihe). Slicer und Klipper-VM sind auf v25.

Neu umwandeln: `python -m d5x_twin.cli --cache C:/dev/d5x-twin-cache/geometry/v25 convert-cad C:/dev/d5x-twin-cache/step/v25`

## Stand 31.12. 16:55 (Laptop ging aus)
- Gesichert: twin-cad-v25, klipper-v25, D5XSlicer claude/v25-slicer (nicht gemergt).
- Slicer mit V25 ist gebaut und installiert (alte DLL: build/src/Release/OrcaSlicer.dll.vor-v25, Rückweg mit Zweig claude/v24-slicer).
- VM d5x-klipper-sim: hat den ersten V25-Stand. Werkzeugwechsel direkt nach dem Referenzfahren schlägt dort fehl (carriage_stroke).
- Offen: VM starten, automatisches Ubuntu-Update abwarten, klipper-v25 mit `install.sh --sim` komplett neu installieren
  (DTC_HANDY_APP=~/dtc-app-quelle/handy-app), danach Werkzeug- und Stiftwechsel prüfen.
- Sicherung davor: Schnappschuss vor-v25-2026-12-31 (V24; dann auch den Slicer zurücksetzen).

Nachtrag 17:15: Die VM startete danach nicht zu Ende (Ubuntu-Startbild, kein SSH). Vermutlich wurde das automatische Update
durch das Herunterfahren unterbrochen (nicht belegt). Nächstes Mal: VM starten bzw. fortsetzen, `sudo dpkg --audit` und
`sudo dpkg --configure -a` prüfen, dann installieren. Bleibt sie hängen: Schnappschuss vor-v25-2026-12-31 laden.

## Stand 01.01.2027 17:30
- VM repariert (Neustart) und klipper-v25 komplett installiert (`install.sh --sim`: ALLES LÄUFT).
- In der Simulation ohne Fehler: G28, Düsenwechsel T2/T7/T0, Stifte S0/S3/S7, Stift ablegen, erneut G28 und Wechsel T5.
- Noch nicht geprüft: Zeichnen/Drucken über die Oberfläche, echte Hardware. Die Abschnitte vom 31.12. zur VM sind erledigt.

## Stand 01.01.2027 19:00
- Simulation: Testdruck (2 Düsen, 270 Lagen) und Testzeichnung (Stift S0) ohne Fehler durchgelaufen.
- Behoben: Zeichnungsstart nach einem Druck brach ab (übrig gebliebener Bett-Höhenwert, carriage_stroke).
- Nicht geprüft: echte Hardware, Kamerabilder in der Simulation.

## Kameraplätze 01.01.2027 (Zweig claude/v25-kameras)
- K1 bis K4 auf Objektivfront und optische Achse aus dem Kamera-STEP v25 Fassung 4d gesetzt.
- Kopf gegen Kameragehäuse (Netze aus dem CAD, Posen-Raster): K3 16 mm, K4 44 mm, K2 46 mm, kein Treffer. Ohne Schläuche und Leitungen.
- K2 sieht rechnerisch nur rund 68 % vom Bett (420 mm, 80° Bildwinkel angenommen). Neigung/Objektiv noch zu klären.
- Mit Fassung 4g erneut ansehen: neue Deckel an K1, K2, K4; Dockhalter 8 mm dicker, Docks und Stiftreihe umgebaut.

## Fassung 4g (02.01.2027, Zweig claude/cad-v25-4g)
- Maschinendaten auf 4g: Antriebsscheiben 18 Zähne (54 mm je Umdrehung), Quellenangaben.
- Dock-Düsenlagen, Kinematik, Kameraobjektive wie 4d. Grenze 9 und 45° an den Wagengelenken gelten weiter.
- Geprüft mit der umgewandelten 4g-Geometrie (Linux): Testlauf ohne neue Fehler gegenüber 4d. Anfahrt an Docks und Stiftreihe:
  Kopf berührt neu nur die gefederten Auslöser und Kleinteile (laut CAD gewollt), Arme halten über 5 mm Abstand.
  Kameras und Druckraum: nichts unter 5 mm. Neue Deckel an K1, K2, K4 verdecken das Bild nicht (Strahlprobe).
- Klipper: Zweig `claude/klipper-v25-4g` (`rotation_distance: 54`).
- Offen, Laptop: Ordner `geometry\v25` im Twin-Cache durch die 4g-Dateien ersetzen (ganzen Ordner tauschen, damit keine
  alten `view_*.bin` bleiben; alten als `v25-4d` behalten). Dateien: Projektablage `04_CAD-Fotos/v25-daten-4g/4g_geometry.zip.part*`.
  Danach Testdruck und Testzeichnung in der Simulation, Slicer-Bau nicht nötig (4g ändert dort keine Maße).
- Geschwindigkeit: Mit 18 Zähnen beginnt der Momentabfall des Motormodells bei 762 statt 932 mm/s Wagentempo (gerechnet, 48 V),
  die Planer-Grenze steht bei 800 mm/s. Das CAD empfiehlt bis zur Erprobung höchstens 500 mm/s Leerfahrt.
