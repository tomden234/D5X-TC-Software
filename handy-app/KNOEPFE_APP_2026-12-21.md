# Handy-App: Knöpfe einzeln getestet (21.12.2026)

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Getestet in der Cloud-Simulation (Klipper-Sim + Moonraker + Twin liefert die App unter /dtc/), Chrome headless, 412×915 (Galaxy S23 Ultra).
Alles ist SIMULIERT, nicht am echten Drucker. Zeiten = Klick bis sichtbare Änderung.

## Geht

| Knopf | Ergebnis |
|---|---|
| 6 Reiter unten | alle wechseln die Seite |
| Kameras K1 Übersicht / K2 Docks / K3 Erste Schicht | Bild wechselt, Vollbild und ✕ gehen |
| 10 Werkzeug-Kacheln | gehen; Tippen auf ein Werkzeug im Dock zeigt Hinweis |
| Werkzeugzeile auf Übersicht | springt zu Werkzeuge |
| Heiz-Kachel Bett | Soll 40 °C gesetzt in 0,15 s |
| Heiz-Kachel Düse | gesperrt, solange kein Düsen-Werkzeug am Kopf ist (gewollt) |
| Dateien: Druck starten | 0,3 s |
| Pause (auch während Vorbereitung) | 0,2 s (vorher wartete sie hinter PRINT_START) |
| Fortsetzen | 0,2–0,3 s |
| Stopp mit Rückfrage | 0,4–0,8 s (vorher wirkte er in der Vorbereitung nicht) |
| Verlauf: 42 × „nochmal“ | Knöpfe da, startet Druck |
| Licht-Kanäle Dock/Ring/Decke | Befehl geht raus |
| Testmeldung | ausgelöst |
| Not-Aus (2 Rückfragen) | 0,2 s, Klipper geht in Shutdown |

## Geht nicht / nicht prüfbar

| Knopf | Grund |
|---|---|
| Licht an/aus (Schalter) | Simulation hat d5x_bedienung.cfg nicht geladen, daher kein Zustand `gcode_macro LICHT`; am echten Drucker prüfen |
| Heiz-Kachel Kammer | gesperrt, Simulation hat nur Kammer-Sensor, keine Kammerheizung |
| „Meldungen erlauben“ | braucht echtes Handy (Browser-Freigabe), headless nicht prüfbar |
| Abmelden | nicht geklickt (würde Testlauf beenden) |
