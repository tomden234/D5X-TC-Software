# Knopftest Twin, 21.12.2026 (Issue 17, Punkt 5)

Geprüft in der Cloud-Simulation (Klipper-Simulation ohne VM, ohne CAD-Modell, headless Chrome 1366×768),
Testdruck `DTC_Test_Benchy_3Lagen.gcode`, Tempo 20×. Skript: Klick im Browser, Messung über `/phantom/live`.
Nicht auf Toms Laptop geprüft.

| Knopf | Ergebnis | Messwert |
|---|---|---|
| Tempo 5× / 20× / 50× / 1× | geht | wirkt in ≤ 0,01 s |
| Alles überspringen | geht | erste Lage nach 82 s (vorher: brach bei 20× an der Station ab; dann 133 s). Rest: Referenzfahrt 26 s, Düse aufheizen |
| Pause | geht | Anzeige sofort, Kopf steht nach 6 s (geplante Bewegungen laufen aus) |
| Weiter | geht | 9–40 s: Düse muss von 150 °C zurück auf 220 °C (Toms Vorgabe Standby 150 °C) |
| Zeitleiste live anklicken | geht | springt in 0,01 s in die Wiedergabe (vorher verdeckt vom Hinweis „CAD-Modell nicht gefunden“) |
| Nächster Wechsel | gesperrt | Testdruck hat keinen Werkzeugwechsel (richtig) |
| Startsequenz überspringen (Wiedergabe) | nicht sichtbar | in einer Wiedergabe aus dem Live-Betrieb ausgeblendet |
| Zurück zum Drucker | geht | |
| Stopp | geht | während Druck 3–8 s bis „abgebrochen“ (vorher 11–12 s), in der Vorbereitung ≤ 1 s |
| Platte leeren | geht | |
| Letzten Druck schnell abspielen | geht | 0,3 s |
| Ansichten Auto/Bett/Kopf/Docks/Station/Gesamt | geht | |
| Anzeige ▾ | geht | Menü öffnet |
| Handy-App öffnen | geht | eigenes Fenster 412×915 (Galaxy S23 Ultra) |
| Auftragsliste „nochmal“ | geht nicht prüfbar | Liste ist im Klipper-Betrieb leer („noch keine Datei bekommen“), Druck kommt vom Slicer |
| SpaceMouse verbinden | nicht prüfbar | kein Gerät |
| Fehler quittieren | geht | nur bei Fehler sichtbar, Antwort 0,02 s (eigener Test) |

JS-Fehler im Browser: keine.

Handy-App und Slicer: Handy-App siehe PR 8 (Ansicht 412×915, Kameras); Slicer-Liste kommt aus der Sitzung am Heim-PC (PR 12).
