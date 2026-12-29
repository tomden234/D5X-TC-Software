# Druckfehler per Kamera erkennen, zweiter Teil (23./24.12.2026)

Issue 147, Punkt 9. Baut auf #112 auf ([erster Bericht](../messung_fehlererkennung_2212/ERGEBNIS.md)).
**Alles hier ist Simulation:** Der Twin rechnet die Kamerabilder, die Erkennung bekommt sie wie im laufenden Phantom-Drucker.
Es gab keine echte Kamera und keinen Druck am Gerät. Der Twin selbst (Anzeige, Kameras, Filament, Tempo) ist nicht geändert.

Belegung: T0 0,25 · T1–T3 0,5 · T4 leer · T5 Stift · T6–T8 0,5 · T9 1,0 mm.

![Kamera K3 vor und nach dem Fehler](bilder_k3.png)

## Was neu ist

Bisher prüfte nur K2 (schräg von oben). Jetzt schaut zusätzlich **K3** mit. Sie steht vorne auf Betthöhe und sieht die Düse, die
Höhe der Teile und alles, was seitlich oder nach oben heraussteht. Zwei gemeinsame Prüfungen sind in `d5x_soak/sollbild_seite.py`:

- **Teile:** Wächst das Teil noch mit? Ragt es über seine Höhe hinaus? Stehen Schichten seitlich über? Liegt Filament, wo keins sein soll?
- **Düse:** Hat die Düsenspitze eine andere Farbe als in den ersten Bildern dieses Werkzeugs, oder ist sie breiter geworden?

Beides vergleicht nur mit eigenen früheren Bildern desselben Drucks, es gibt kein angelerntes Modell.

## Ergebnis je Fehlerart

| Fehlerart | Drucke | gefunden | davon binnen 10 Schichten | nicht gefunden | Alarm vor dem Fehler | Verzug Mitte | größter |
|---|---|---|---|---|---|---|---|
| Klumpen an der Düse | 40 | 40 (100 %) | 40 | 0 | 0 | 2 Schichten, 42,0 s | 4 Schichten |
| Düse verstopft (gezeichnet als Klumpen) | 40 | 40 (100 %) | 40 | 0 | 0 | 2 Schichten, 38,9 s | 4 Schichten |
| zu wenig Material (gezeichnet als Klumpen) | 40 | 40 (100 %) | 40 | 0 | 0 | 2 Schichten, 39,4 s | 4 Schichten |
| zu viel Material (gezeichnet als Klumpen) | 40 | 40 (100 %) | 40 | 0 | 0 | 2 Schichten, 40,0 s | 4 Schichten |
| es kommt nichts mehr: Filament leer oder gerissen, Düse ganz zu | 40 | 39 (98 %) | 38 | 1 | 0 | 6 Schichten, 115,1 s | 14 Schichten |
| Ecke steht hoch | 40 | 28 (70 %) | 26 | 12 | 0 | 2 Schichten, 60,0 s | 20 Schichten |
| Fadenziehen | 40 | 37 (92 %) | 37 | 3 | 0 | 1 Schichten, 28,6 s | 6 Schichten |
| erste Schicht haftet nicht | 40 | 39 (98 %) | 39 | 1 | 0 | 1 Schichten, 23,3 s | 7 Schichten |
| Schichten versetzt (3 bis 8 mm) | 40 | 38 (95 %) | 35 | 2 | 0 | 1 Schichten, 24,0 s | 12 Schichten |
| Teil löst sich | 40 | 40 (100 %) | 40 | 0 | 0 | 1 Schichten, 28,9 s | 3 Schichten |
| Spaghetti | 40 | 40 (100 %) | 40 | 0 | 0 | 1 Schichten, 18,0 s | 2 Schichten |

Zusammen 421 von 440 gefunden (96 %), kein Alarm vor dem Fehler.

Neue Drucke mit den Nummern 32001 bis 32020, je Nummer eine Form „breit“ (wechselnde Teile, Farben, Werkzeuge, Licht, 0,2 mm Schichten) und
„hoch“ (dasselbe mit 0,6 mm Schichten, damit die Teile höher werden als Kamera K3 steht). Verzug = vom Fehlerbeginn bis zur Pause.
Die Fehler im Twin wachsen über 20 bis 60 s, ein Teil des Verzugs ist also der Fehler selbst.

## Fehlalarme

| Form | gute Drucke | Fehlalarme |
|---|---|---|
| breit | 60 | 0 |
| hoch | 60 | 0 |
| gross | 6 | 0 |
| drei | 20 | 0 |

146 gute Drucke, kein Fehlalarm und keine Kamerawarnung. Null in 146 heißt mit 95 % Sicherheit: höchstens rund 2 von 100 Drucken.
„gross“ sind lange Drucke, „drei“ sind drei Teile auf der Platte wie im ersten Bericht.

## Nicht gefunden

19 von 440. Zu allen habe ich das letzte Bild von K3 angesehen:

- **Ecke steht hoch, 12 von 40 verpasst: die schwächste Art, hier ist noch Luft.** Die Oberkante steigt im Twin um höchstens rund 4 mm, in K3 also um 5 bis 10 Bildpunkte.
  Steht der Kopf darüber oder liegt die Ecke vor einem anderen Teil, sieht man sie nicht oder nur in einzelnen Bildern. In mindestens einem Druck (32010) ist die Ecke im Bild
  erkennbar, sie steht aber zu selten frei, um als sicher zu gelten. Ob eine empfindlichere Grenze ohne Fehlalarme geht, ist nicht gemessen. Zweimal kam die Pause erst nach 15 und 20 Schichten.
- **Fadenziehen, 3 verpasst:** nur ein Teil auf der Platte, die Fäden stecken im Teil und sind im Bild kaum zu sehen.
- **Versatz, 2 verpasst:** ein beiges Teil (6,5 mm) und ein flacher grauer Druck (5,4 mm).
- **Es kommt nichts mehr und erste Schicht, je 1 verpasst:** derselbe braune Druck (32009). Wo das Teil fehlt, steht dahinter der dunkle Schrank, und
  Braun hebt sich davon wenig ab. Mit bloßem Auge sieht man es, die Prüfung wurde dort nicht sicher genug.

12 der 19 verpassten Drucke waren braun, gelb oder beige, also ähnlich gefärbt wie Platte und Hintergrund.

## Was die Zahlen nicht sagen

- **Verstopft, zu wenig Material, zu viel Material:** Der Twin zeichnet alle drei genau wie den Klumpen, als wachsenden Klumpen an der Düse.
  Die Treffer oben gelten also nur, wenn wirklich ein Klumpen hängt.
- **Es kommt gar nichts mehr** (Filament leer oder gerissen, Düse ganz zu): Der Twin zeichnet das Teil trotzdem weiter. Der Prüfstand lässt es deshalb
  selbst ab dem Fehler nicht mehr wachsen (`kein_material`). Das ist die ehrlichere Messung für „verstopft“ und „gerissen“.
- **Leicht zu wenig oder zu viel Material geht per Kamera nicht.** 20 % weniger Material machen eine 0,5-mm-Linie rund 0,1 mm schmaler. K2 zeigt 1,6 bis
  2,2 Bildpunkte je mm, K3 1,3 bis 2,6. Das sind höchstens 0,3 Bildpunkte, weniger als das Bildrauschen. Dafür braucht es die Durchflusskontrolle
  oder die Kraftmessung an der Düse, oder eine Nahkamera am Kopf.
- **Filament gerissen, wie der Twin es zeichnet:** Der Faden hängt unter der Düse und steckt dabei im Teil, er ist im Bild nicht zu sehen
  (5 Probedrucke, 0 gefunden). Gemessen ist deshalb der Fall „es kommt nichts mehr“.
- **Versetzte Schichten** zeichnet der Twin nicht. Der Prüfstand druckt dafür ab der Fehlerschicht um 3 bis 8 mm daneben, während der Drucker die Sollposition
  meldet. Gefunden wird meist zuerst, dass die Düse nicht dort steht, wo sie soll. Schleifen, Rütteln und Stöße zeichnet der Twin nur als Zittern des Kopfs,
  dafür sind die Lasterkennung der Antriebe und der Beschleunigungssensor zuständig.
- **Temperatur, Lüfter, Strom, Steuerung, Werkzeugverriegelung:** im Kamerabild nicht zu sehen, bis ein Druckfehler daraus wird. Dafür gibt es eigene Fühler.
- **Kameraausfall:** K2 wie in #112 (Pause nach 3 Schichten). Fällt nur K3 aus, kommt eine Warnung und der Druck läuft weiter.
- Die Erkennung hängt daran, dass die Kamera auf etwa einen Bildpunkt genau eingemessen ist. Das ist am echten Drucker die erste Aufgabe.

## Selbst nachmessen

    python tools/sollbild_reihe.py ORDNER --formen breit,hoch --start 40001 --n 10 --arten gut,nozzle_blob,kein_material,warp_corner,versatz

Einschalten im Phantom-Drucker wie bisher mit `D5X_SOLLBILD=1`. `D5X_SOLLBILD_SEITE=` (leer) schaltet K3 ab. Eine Prüfung beider Kameras braucht hier rund
250 ms je Bildpaar (Mitte, vier Prozesse gleichzeitig auf vier Kernen).

Zum Einstellen benutzt und für Abnahmen verbraucht: 21001, 22001–22012, 22101–22142, 30101–30108, 30201–30212, 31101–31115, 32001–32020, 32101–32160.
Zwei Abnahmen habe ich vorher abgebrochen: Die erste (ab 30101) gab in 21 guten Drucken 4 Fehlalarme, die zweite (ab 31101) in 30 guten Drucken einen.
Die Ursachen (Rand zwischen Platte und Rückwand, dunkler Schrank hinter der Düse, lückenhafte erste Schichten, beige Teile auf der beigen Platte, Farbsaum
der JPEG-Bilder, schräg gesehene Seitenkanten in K2) sind behoben. Danach lief die Reihe oben mit neuen Nummern und ohne weitere Änderung an der Erkennung.
Alle Einzelergebnisse: `ergebnisse.jsonl`.

## Nachtrag 29.12.2026: mit den Formen aus CAD v24

Geprüft auf `twin-cad-v24` zusammen mit diesem Zweig, Baugruppen aus CAD v24 Fassung 4, Kameras an den Stellen aus dem v24-CAD. Belegung v24: T0 0,25 · T1 bis T6 0,5 ·
T7 1,0 mm. Weiter alles Simulation.

Mit dem Stand oben gab es auf v24 Fehlalarme: 2 in 20 guten Drucken (73001–73020, Ursache 1 und 2). Nach den ersten beiden Korrekturen blieben 2 in 24 (75001–75024, Ursache 3). Alle drei sind behoben:

1. **Kopfform aus v15.** Die Erkennung blendet den Kopf im Bild aus und nahm dafür noch die alte Form. Der v24-Kopf ragt oben bis zu 15 mm darüber hinaus,
   das Stück galt als Filament auf der Platte. Jetzt gilt die Hülle beider Köpfe zusammen (`head_hull_v15_v24.json`, nur für die Kamerabilder).
2. **Licht gedimmt.** Die Grenze für „hier ist eine Kante“ war fest. Bei weniger Licht verschwanden die schwachen Kanten beiger Teile. Jetzt sinkt die Grenze mit dem Licht.
3. **Beiges Teil auf beiger Platte.** K2 beurteilte die Wand eines Teils, das nur in 3 von 38 Bildern zu erkennen war. Jetzt zählt die Wand nur, wenn sich das Teil
   in mindestens der Hälfte der Bilder abhebt.

Danach neue Drucke ohne weitere Änderung:

| Art | Drucke | Ergebnis |
|---|---|---|
| gut, alle Farben (76001–76024) | 24 | kein Fehlalarm |
| gut, nur beige und braun (aus 76101–76160) | 9 | kein Fehlalarm |
| Klumpen an der Düse | 4 | 4 gefunden |
| Spaghetti | 4 | 4 gefunden |
| Schichten versetzt | 4 | 4 gefunden |
| Teil löst sich | 8, davon 4 beige | 8 gefunden |
| es kommt nichts mehr | 8, davon 4 beige | 7 gefunden |
| Ecke steht hoch | 8, davon 4 beige | 4 gefunden |

Null in 33 heißt mit 95 % Sicherheit: höchstens rund 9 von 100 guten Drucken. Eine hochstehende Ecke bleibt der schwächste Fall. An den gespeicherten Bildern
nachgerechnet kostet die neue Regel (3) keinen Fund, in einem Druck kommt der Alarm 4 Schichten später. Nicht noch einmal gemessen: v21 und v23.
Einzelergebnisse: `ergebnisse_v24.jsonl`. Zum Einstellen verbraucht: 73001–73020, 74001–74005, 75001–75024, 75101–75105.

![Kamera K2 mit der Lage aus v23 und aus v24](kamera_k2_v24.png)

Das Bild zeigt K2 an der Stelle aus v23 (links) und aus dem v24-CAD (rechts). Die Lagen in `d5x_machine.json` sind hier nicht geändert.
