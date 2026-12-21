# Handy-App: Toms Auswahl vom 21.12. umgesetzt

Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

Geprüft im Browser (Chrome, 412 × 915) gegen die Cloud-Simulation (Klipper-Sim + Moonraker + Twin). Alles SIMULIERT, nicht am echten Drucker/Handy.

| Nr | Wahl | Umgesetzt | Geprüft |
|---|---|---|---|
| 01 Startseite | A | Kamera oben, Fortschritt, Pause/Stopp ohne Scrollen (war schon so) | ja |
| 02 Kamera Vollbild | B | dreht quer (Android sperrt quer, solange offen), Bedienung erst nach Tippen, nach 3 s weg; Fortschritt, Pause, Stopp (halten) | Leiste erscheint nach Tippen; Querdrehen nur am Handy prüfbar |
| 03 Kamerawahl | C | Kamera-Seite: Raster aller Kameras (Standbild je 3 s), Tippen öffnet groß mit K1–K4 | ja (3 Kameras) |
| 04 Fortschritt | A+C | Prozent, Balken, Restzeit, Schicht **plus** farbige Zeitleiste Start/Wechsel/Drucken/Pause; was vor dem Öffnen der App lag, steht gestreift als „nicht beobachtet“ | ja |
| 05 Pause/Stopp | B | Stopp nur durch 1 s Halten (Knopf füllt sich), kurzes Tippen zeigt nur den Hinweis | ja, Stopp 0,1–0,5 s nach Loslassen |
| 06 Temperaturen | B+C | Kacheln zum Ändern **plus** Kurve der letzten 10 Minuten (Düse, Bett, Soll gestrichelt) aus Moonrakers Temperaturspeicher | ja |
| 07 Werkzeuge | A | zehn Kacheln (war schon so), erreichbar über die Werkzeugzeile auf „Drucker“ | ja |
| 08 Filament/ACE | später | nichts geändert | – |
| 09 Benachrichtigungen | A+B+C | Meldung bei fertig, Fehler, **erste Schicht fertig**; je Ereignis an/aus und Nachtruhe (Fehler kommen trotzdem); Meldung mit Kamerabild und Knopf „Pause“ (Android) | Einstellungen ja; echte Meldung mit Bild nur am Handy prüfbar |
| 10 Fehler | B | Kamerabild vom Moment des Fehlers/Abbruchs unter der Meldung | Ablauf ja; Bild in der Simulation nicht, weil der Twin-Kamera-Renderer in der Cloud keine Standbilder liefert (503) |
| 11 Historie | B | Kacheln mit dem Kamerabild vom Druckende (sonst Vorschaubild des Slicers), Ergebnis, Dauer, „Nochmal drucken“ | ja (48 Kacheln, Vorschaubilder) |
| 12 Druck starten | A+B+C | EIN Startdialog: Kamerabild „Bett leer?“ (K1), Werkzeuge des Drucks und ob das Filament reicht, dann „Drucken“ | ja; Werkzeugliste braucht `referenced_tools` in der Datei, Restmenge braucht Spoolman/ACE-Gewicht, sonst steht „unbekannt“ |
| 13 Tempo | A | vier Stufen Leise 50 / Standard 100 / Sport 124 / Turbo 166 % (M220) | Knopf ja; wirkt erst nach dem Startablauf (M220 wartet hinter PRINT_START) |
| 14 Licht | C | 💡 direkt im Kamerabild | Knopf ja; Licht-Makro fehlt in der Simulation |
| 15 Zeitraffer | A | ▶ Zeitraffer in der Verlaufskachel, ansehen und teilen | nur mit moonraker-timelapse; in der Simulation nicht vorhanden |
| 16 Hell/Dunkel | B | folgt immer der Handy-Einstellung, Wahl entfernt | ja (beide) |
| 17 Navigation | A | vier Tabs: Drucker, Kamera, Dateien, Mehr; Verlauf und Zeichnen als Reiter unter Dateien | ja |
| 18 Mehrere Drucker | B | Umschalten oben im Titel (Drucker merken, umbenennen, hinzufügen) | Menü ja; zweiter Drucker nicht vorhanden |
| 19 Wartung | A+B | Liste mit „zuletzt“, fällig-Warnung, „Erledigt“; Hinweis nach Druckstunden auf „Drucker“ und als Meldung. Abstände 20/50/100/200/200/500 h sind MEIN VORSCHLAG | ja |
| 20 Zeichnen | A+B | Foto vom Handy → automatisch Strichbild → XDoG, Foto → Wellenlinien (umschaltbar), Vorschau auf A4 mit Zeit, auf den Drucker laden, Startdialog mit Kamerabild; dazu Liste der Zeichnungen auf dem Drucker | ja (Testbild → XDoG, Foto → Wellen 7 min) |

Zusammengeführt bei Mehrfachwahl: 04 A+C = Zahlen oben, Zeitleiste darunter. 06 B+C = Kacheln, Kurve darunter. 09 A+B+C = Ereignisse aus A, Schalter je Ereignis + Nachtruhe aus B, Bild und Knopf aus C in derselben Meldung. 12 A+B+C = ein Dialog statt drei Schritte. 19 A+B = Liste in „Mehr“, Hinweis auf „Drucker“. 20 A+B = eine Seite: oben Foto, unten fertige Zeichnungen.

Tests `test/`: 16 grün, 5 rot. Alle 5 sind ohne meine Änderung in derselben Cloud ebenfalls rot: englische Texte, Kamera offline/Livestream (Twin-Renderer in der Cloud zu langsam), Werkzeuge/Temperatur, Datei starten. An die neue Bedienung angepasst: Navigation, Stopp halten, hell/dunkel, Tippflächen.
