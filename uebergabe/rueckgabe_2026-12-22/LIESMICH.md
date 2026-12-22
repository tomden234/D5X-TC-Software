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

## A3 Kalibrieren nur vor dem Druck, etwa einmal pro Woche (Klipper + Slicer)
Fehler: PRINT_START hat bei jedem Druck alles neu gemessen. Ein Aufruf mitten im Druck fand sich im Code nicht (wird seit PR 58 abgelehnt); falls Tom es mitten im Druck gesehen hat, bitte die Zeilen aus klippy.log schicken.
Lösung: Klipper kennt kein Datum, darum gibt der Slicer `DATE=JJJJMMTT` an PRINT_START. Voll kalibriert wird nur, wenn die letzte Kalibrierung 7 Tage alt ist (`_DX_START.cal_days`), `CALIBRATE=1` kommt oder noch nie kalibriert wurde. Datum steht in `d5x_cal_date`. Vorläufig: ein getauschtes Werkzeug (DX_SWAP_DOCKS) wird sofort einzeln kalibriert.
Sim: erster Start 86 s (voll), zweiter Start am selben Tag 59 s (nur G28, Meldung „gilt noch 7 Tage“), Datum + 8 Tage wieder voll.

## A5 100× soll dasselbe ergeben wie 1× (Simulation)
Fehler: Bei 100× brach die Sim mit „Lost communication with MCU 'mcu'“ ab. Mit 16 Mikroschritten kommen bei 100× mehr Schritt-Ereignisse, als die virtuelle Platine abarbeitet. Das ist ein Sim-Problem, der echte Drucker läuft nie im Zeitraffer.
Lösung: nur in `printer_sim.cfg` 4 Mikroschritte (Klipper-Zweig `hendrik/klipper-fixes-2212`). Gleiche Bahn, gröbere Schritte.
Bild `a5_tempo.png`: 1×, 5×, 20×, 50×, 100× fertig, Filament 148,8 mm gleich (20× war der erste Lauf, bei dem der 15-mm-Rückzug am Ende noch nicht gespeichert war). Echte Wartezeit 449 s → 6 s.

## A6 Slicer schließt sich beim Ziehen oder Rechtsklick
In der Cloud nicht nachstellbar (kein Bau). Im Code fand sich kein Weg, der beim Ziehen beendet. Verdacht: die Seitenleiste wird beim Ziehen zum eigenen Fenster, und das Schließen dieses Fensters landete im Hauptfenster.
Lösung: Seitenleiste kann nicht mehr abgelöst werden; das Hauptfenster schließt nicht, solange eine Maustaste gedrückt ist; jede Schließ-Anfrage schreibt „D5X close request:“ mit Tasten und Maus ins Log. Prüfen nach dem Bau: 50× ziehen und rechtsklicken; falls es doch schließt, die Log-Zeile schicken.

## A11 Erste Schicht mit gemischten Düsen
Fehler: Die erste Schicht durfte bis zur Düse hoch sein, mit dabei der 0,25er.
Lösung: höchstens 0,76 × kleinste Düse: 0,25 → 0,19 mm, 0,5 → 0,38 mm, 1,0 → 0,76 mm. Höher gibt eine Meldung mit dem Grenzwert. Tests angepasst.

## B1 App zeigt dasselbe wie der Twin
Fehler: Die App rechnete die Restzeit selbst aus der Prozentzahl, der Twin aus den Bahnen. Vorher in der Sim: Twin 175 s, App leer.
Lösung: Kommt die App vom Twin, liest sie jede Sekunde dessen Werte. Sim 20 von 20 Sekunden gleich: Fortschritt, Restzeit (175 → 170 s), Düse.

## B2 Drucken aus dem Verlauf
Fehler: Der Knopf war einfach grau oder tat nichts.
Lösung: Knopf bleibt antippbar und sagt, warum nicht: Druck läuft, Drucker nicht bereit, Datei nicht mehr da, oder den Fehler beim Start. Bild `b2_druck_laeuft.png`.

## C1 Blatt aus dem Twin wird im Slicer nicht erkannt
Fehler: Der Zeichnen-Reiter fragte die Kamerabilder nur bei der Drucker-Adresse (Klipper-VM). Mainsail antwortet dort auf jede unbekannte Adresse mit seiner Startseite, also kam nie ein Bild: „Kein Kamerabild vom Drucker“. Dazu durfte ein Bild bis 10 s alt sein, das Blatt lag darin noch an der alten Stelle.
Lösung: Slicer fragt erst den Drucker, dann den Twin. Der Knopf „Blatt mit Kamera finden“ holt immer ein frisches Bild (Twin `neu=1`) und sucht dann das Blatt. Das erste Bild darf bis 12 s dauern, weil der Twin seinen Kamera-Renderer erst auf Anfrage startet.
Sim, Blatt im Twin an 4 Stellen hingelegt: Mitte auf 0 bis 1 mm, Drehung auf 0,2° genau (Ziel ±2 mm). Der Slicer nennt die Drehung der langen Seite, darum steht dort 7° − 90° = −83°. Bilder `c1_vorher.png` / `c1_nachher.png`.

## C2 Ohne Kamera von Hand aufs Blatt legen
Geht schon (PR 33), im Browser nachgeprüft: Ziehen verschiebt (0/0 → 42/−21 mm), Mausrad ändert die Größe (312 → 328 mm), Felder X, Breite, Drehung wirken. Bild `c2_von_hand.png`.

## C3 Linien automatisch wählen
Geht schon (PR 33), nachgeprüft: Testlogo 1 % Mitteltöne → XDoG, Foto 87 % → Wellenlinien, von Hand umschaltbar. Bilder `c3_strichbild_xdog.png`, `c3_foto_wellen.png`.

## A14 Graue Ziehleiste
Vorher 10 px hellgraue Leiste mit Griff. Jetzt 6 px dunkler Rand, die drei Punkte nur beim Drüberfahren (vorläufig, Breite und Farbe als Konstanten in `AuiMgr.cpp`). Bild `a14_ziehleiste.png` ist nachgezeichnet, nicht aus dem Slicer (Cloud kann nicht bauen).

## A15 Tägliche Tipps
Ganz entfernt: Menüeintrag, Befehl in der Befehlsliste, Tipp-Fenster und das Tipp-Feld unter dem Slice-Fortschritt. Nur im D5X-Bau.

## A16 G-Code 200 MB, alte Dateien sammeln sich
Vorläufig: Vor dem Senden zählt der Slicer die G-Codes im obersten Ordner des Druckers. Wären es mit der neuen mehr als 10, fragt er einmal „Die N ältesten löschen (X MB)? Die neuesten 10 bleiben.“ Die laufende Datei und Unterordner (Zeichnungen) bleiben immer.
Kleiner: Jeder Eckpunkt der Kontur wird eine G-Code-Zeile. Das D5X-Profil vereinfacht nur mit 0,012 mm. Mit 0,05 mm („schnell“, A18) hat die Maske in einer Schicht 729 statt 1359 Punkte (−46 %, nachgerechnet, nicht gesliced). Zweite Möglichkeit: Bögen als G2/G3 (Orca „Arc fitting“ + `[gcode_arcs]` in Klipper), Ersparnis nicht gemessen. Messen geht erst mit dem echten 200-MB-G-Code (Frage an Tom).

## A18 Schnell slicen
Im Menü neben Slicen zwei neue Einträge „Alle Platten schnell“ und „Aktuelle Platte schnell“. Schnell = Kontur mit mindestens 0,05 mm vereinfacht, Kleinstdetails werden zusammengefasst, keine Meldung. Normales Slicen bleibt exakt (Einstellung unverändert). Bild `a18_schnell.png`: dieselbe Stelle der Maske, normal und schnell.

## B4 Kamera öffnet erst über den Vollbild-Knopf
Jetzt öffnet ein Tippen ins Kamerabild sofort das Vollbild: auf der Übersicht, im Kamera-Raster (mit Livebild) und beim Fehlerbild. Sim: beide Wege geprüft, keine Fehler. Bild `b4_vollbild.png`.

## C5 Zeichenstile
Vorläufige Liste: Strich, Wellenlinien, Kreuzschraffur, Spirale, Konturen, Punkte. Neu gebaut: Spirale und Punkte. Bild `c5_stile.png`: alle sechs am selben Logo und am selben Foto, mit Zeit und Zahl der Linienzüge. Das Foto ist ein Kamerabild des Twin (kein echtes Foto zur Hand). Punkte am Foto ca. 20 min, die anderen unter 6 min.

## B6 App startet zu langsam
In der Sim nicht nachstellbar: Startseite mit Temperaturen nach 0,2 bis 0,4 s. Mit nachgestelltem Handy (150 ms Latenz, 2 Mbit/s, CPU vierfach gebremst) 1,84/1,92/1,95 s. Die Module luden nacheinander; jetzt gleichzeitig (modulepreload): 1,84/1,71/1,68 s. Frage an Tom, wie und wo er startet.

## C6 Stiftmodul
Die A2-Dateien (`pen2.py`, `pen2.json`, 3 STL, `TESTPLAN_STIFT.md`) liegen weder im Repo noch im Projektordner, nur `DTC_Stift-Tool_A.step` vom 10.12. Vorschläge folgen, sobald die Dateien da sind.
