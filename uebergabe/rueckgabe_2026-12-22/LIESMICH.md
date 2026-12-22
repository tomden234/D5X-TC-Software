Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Rückgabe zu Issue 66 (Nacht 22.12.)

Zweige: Slicer `hendrik/slicer-fixes-2212` (alle Slicer-Änderungen, ungebaut), Twin `hendrik/twin-fixes-2212`.
Alles mit „Sim“ ist in der Cloud-Simulation geprüft (echter Klipper, kein echter Drucker).

## A2 Zweites Hochladen (Slicer)
Fehler: Moonraker lehnt das Hochladen ab, solange genau diese Datei noch druckt oder pausiert („File is loaded, upload not permitted“).
Lösung: Vor dem Hochladen fragt der Slicer den Drucker. Läuft dieselbe Datei, kommt „Diese Datei wird gerade gedruckt. Laufenden Druck beenden und neu senden?“. Ja = Druck abbrechen, bis 30 s warten, dann hochladen. Prüfen nach dem Bau: zweimal dieselbe Platte senden.

## A9 Restzeit nach „Teil überspringen“ (Twin)
Fehler: Die Prozentzahl des Slicers zählt übersprungene Teile weiter mit, darum fiel die Restzeit nicht.
Lösung: Die Restzeit wird sofort um den Anteil der übersprungenen Bahnen gekürzt. Bild `a9_restzeit.png` (Sim, 2 gleiche Teile, eins übersprungen: 686 s → 315 s eine Sekunde danach).

## A1 Falsches oder zu kleines Modell im Twin
In der Cloud nicht nachgestellt: eine 200-MB-Datei mit 800 Schichten (6,1 Mio. Bahnen) kam vollständig an (erster Teil nach 1 s, ganzes Modell nach 20 s). Gefunden und behoben, was genau dieses Bild erzeugen kann:
1. Der Speicherwächter warf über 3 GB die Bahnen des laufenden Auftrags weg; der Twin lud dann neu und zeigte so lange nur den ersten Teil der Datei (die untersten Schichten = „viel zu klein“). Jetzt bleibt der laufende Auftrag.
2. Ein Ladefehler des Arbeitsprozesses endete in sofortigem Neuladen des ersten Teils, immer wieder. Jetzt Meldung im Log und 10 s Pause.
3. Neuer Lauf unter gleichem Dateinamen behielt die alte Zeitleiste.
Dazu Speicher: 200-MB-Datei nach dem Laden 595 → 375 MB.
Bitte bei Tom: falls es wieder auftritt, die Zeile „Twin: toolpath of … not loaded“ aus dem Twin-Fenster schicken.

## A4 Temperaturen
Twin und App zeigen in der Sim dieselben Werte wie Klipper (Düse im Aufheizen 124 → 222 °C, Kammer 22 → 40 °C, Abweichung 0).
Fehler in der Druckerzentrale: Sie las für Werkzeug N die Heizung „extruderN“, die der DTC nicht hat (eine Kopfheizung). Außer mit T0 im Kopf stand dort „–“.
Lösung: Die Kopfheizung gehört dem Werkzeug im Kopf. Bilder `a4_vorher.png` / `a4_nachher.png` (T3 im Kopf, 214,6 °C).

## A7 Licht
Twin: vorher nur Kammerlicht gelesen, kein Knopf, keine Lampe. Jetzt Karte „Licht“ mit Hauptknopf und Station/K1/K2/Kammer, vier Lampen im 3D-Bild (gelb = an; Lage angenommen, bis das CAD die Leisten hat). Bilder `a7_aus.png`, `a7_an.png`, `a7_k2aus.png`. Sim: Knopf → Klipper 0,2/0,2/0,2/0,6, K2 einzeln aus → 0.
Druckerzentrale: vorher nur ein Knopf mit eigenen Helligkeiten. Jetzt dasselbe Makro LICHT wie Twin und App, darunter die vier Kanäle. Bilder `a7_druckerzentrale_vorher.png` / `_nachher.png`.
App: hatte Hauptknopf und Kanäle schon (PR 52), liest dieselben Klipper-Ausgänge.
