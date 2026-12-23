# Vorführ-Medaille

50 mm, 2,5 mm dick, rund 4 g. Alle 8 erreichbaren Werkzeuge kommen je einmal dran: Die 1,0er Düse druckt den Körper, die 0,25er „Für dich“ und ihr Ringstück, die sechs 0,5er den Rest. Der Stift T5 fehlt, bis er sein Dock erreicht.

```
pip install shapely trimesh mapbox_earcut matplotlib
python werkzeuge/medaille/medaille.py medaille.3mf
```

Im DTC-Slicer öffnen. Schichthöhe 0,18 mm auch für die erste Schicht, ohne Reinigungsturm. Die übrigen Einstellungen stecken in der Datei.

## Vorführung

Bett vorher warm, Drucker am selben Tag kalibriert. Im Twin „Beamer“ drücken. In der Klipper-Simulation dauerte der zweite Lauf 9 min 21 s (mit Kalibrieren 10 min 39 s). Gesliced mit OrcaSlicer 2.3.1 und den DTC-Profilen, Düsendurchsatz 2 / 12 / 24 mm³/s. Am echten Drucker noch nicht gedruckt.
