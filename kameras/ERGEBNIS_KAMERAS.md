# ERGEBNIS Kameras – K2 versetzen, K4 neu (DTC (5X), Hendrik Schuster & Tom Denner)
Stand 09.12.2026. Auftrag: `../../UEBERGABE.md` + `PROMPT.md`, Bilder `bilder/bild1_…`, `bild2_…`.
Koordinaten = Bett-Koordinaten des Twins (Bettmitte 0/0, z 0 = Druckfläche, vorn = −y, Türme A 210°/B 330°/C 90° um (0, −20)).

| Kamera | Lage x / y / z (mm) | Blickpunkt | Optik | Aufgabe |
|---|---|---|---|---|
| K1 | 0 / 120 / 1100 (unverändert) | 0 / −120 / 300 | Arducam B0201, 100° | Übersicht Bett + Docks |
| **K2 neu** | **350 / −153 / 880** | 0 / 0 / 60 (Bettmitte) | Arducam B0200 + 6 mm, 75° | Bett schräg von vorn rechts (Fehlererkennung mit K1) |
| K3 | 0 / 304 / 12 (unverändert) | 0 / −200 / 12 | Arducam B0201 | erste Schicht |
| **K4 neu** | **−265 / −200 / 600** | −60 / −285 / 500 | Arducam B0201, 100° (Weitwinkel, kurze Entfernung) | Werkzeugbahnhof: alle 8 Köpfe, Düsenspitzen |

**K2 (Bild 1):** fest am Rahmen neben der Schiene von Turm B (vorn rechts), 60 mm seitlich der Schiene, damit der Wagen vorbeifährt; nicht am
Wagen und ihn nicht verdecken. Höhe 880 = Höhe des Wagens in der CAD-Grundstellung (Markierung neben dem blauen Block). **Nicht auf die
40×80-Innenfläche des Turms** (CAD_AUSWAHL: dort kommt bei E-Plan 2 die zweite Schiene hin), sondern an die Seitenfläche/Rahmenecke.
Hindernisse: die Arme von Turm B laufen nah an der Kamera vorbei, wenn der Wagen höher steht (Druckhöhe klein). Im Vorschaubild ist das Bett eher klein
(6-mm-Optik aus 0,8 m) → wenn das nicht reicht: 4-mm-Optik oder Kamera tiefer (Annahme, beim Aufbau prüfen).

**K4 (Bild 2):** am linken Ende der Dockreihe (neben T0), 90 mm links von T0, 80 mm über den Düsenspitzen (z 520), Blick längs der Reihe und leicht
nach unten. Liegt unter dem tiefsten Wagen (z ≈ 680), stört also die Wagen nicht; Abstand zum Kopf beim Holen von T0 ca. 65 mm (im CAD prüfen).
Die Düsen-XY-Station sitzt rechts (Cloud 2.2: links für K4 frei gelassen). Licht: Kanal `licht_dock` (schon in `printer.cfg`).
Obico bekommt K4 nicht; eigene Auswertung „Kopf fehlt/falsch, Filament am Dock“ später.

**Vorschaubilder** (Twin-Kamera, gleiche Darstellung wie `04_CAD/kamera-twin/`): `vorschau_K1.jpg` … `vorschau_K4.jpg` (nach einem abgebrochenen
Probedruck, T0 hängt am Kopf). K4 zeigt die ganze Dockreihe; K2 das Bett von vorn rechts mit den Docks links im Bild.

## Wo eingetragen
- Twin + Slicer: `d5x_machine.json` (`cameras`), Phantom-Drucker (`CAMERA_DEFAULTS`), Kamera-Kalibrierung AP14 (Tafel-Plätze K2 neu, K4 neu: A4 aufrecht
  zwischen T1 und T2). Patch: `patches/twin_v15-kameras_2026-12-09.patch`, `patches/slicer-d5x_2026-12-09.patch`.
- Klipper/Moonraker: `klipper/crowsnest.conf` (4 Kameras, Ports 8080–8083), `klipper/moonraker_webcams.conf` (K1–K4).
- Druckerzentrale im Slicer und Handy-App lesen die Webcam-Liste von Moonraker → K4 erscheint ohne Code-Änderung (im Phantom getestet: App zeigt K1–K4).

## Stückliste (Ergänzung, nichts bestellt)
| Teil | Menge | Hinweis |
|---|---|---|
| Arducam B0201 (USB, 120°) für K4 | 1 | wie K1/K3 |
| USB-Kabel 2 m, gewinkelt, für K4 | 1 | Kabelweg an der Dockschiene, weg von den Armen |
| Aktiver USB-Hub (4 Ports, eigenes Netzteil) | 1 | 4 Kameras + ACE ×2 + ADXL am Mini-PC; Kameras nicht alle an einen Port |
| Halter K2 (Druckteil, Nutenstein 8, an der Rahmenecke Turm B) | 1 | nicht auf die Turm-Innenfläche |
| Halter K4 (Druckteil, an der Dockschiene neben T0) | 1 | – |

## Elektronik-Doku (Ergänzung)
- Mini-PC USB: K1–K4 je ein Gerät (`/dev/v4l/by-id/…` in `crowsnest.conf` eintragen), über aktiven Hub; Last MJPEG direkt aus der Kamera.
- K4-Licht: vorhandener PWM-Kanal `licht_dock` (PD15).
