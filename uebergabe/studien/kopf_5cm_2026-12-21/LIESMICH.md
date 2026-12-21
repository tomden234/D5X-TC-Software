# Studie: Druckkopf 5 cm höher (Issue 17, Punkt 14)

Lesart: Der Kopfkörper (Gelenkebene der Arme) sitzt 50 mm höher über der Düse, also 241 statt 191 mm; Werkzeuge werden entsprechend 50 mm länger. Türme, Arme (540), Wagenhub (455–1266 mm laut `printer_v15.cfg`) und Docks (z 520) bleiben.
Gerechnet mit dem vereinfachten Kinematikmodell aus der Filamentweg-Studie (`fwstudie/geo.py`, v15/v21-Maße), nicht mit dem CAD. Gelenkwinkel und Hülle nicht neu geprüft.

## Ergebnis
- **Bauhöhe:** höchste druckbare z sinkt von 535 auf 485 mm am Rand (Mitte 566 → 516). Die geforderten 500 mm gehen dann am Rand nicht mehr (`kopf5_bauhoehe.png`).
- **Docks:** Werkzeug abholen auf z 520 braucht den höchsten Wagen auf 1288–1301 mm statt 1238–1251. Über dem Hub (1266): **10 von 10 Docks nicht erreichbar** (`kopf5_dock_T0.png`).
- **Kinematik:** Armwinkel ändern sich nicht (alles verschiebt sich nur um 50 mm nach oben), Steifigkeit gleich; längere Werkzeuge machen den Kopf hebelweicher (mehr Kippmoment am Wechsler).
- **Filamentweg:** Werkzeugstummel endet 50 mm höher; bis zur Decke (frei 1345) bleibt genug Platz, die Arme reichen aber bis ~1290 statt ~1240 und rücken an die Deckenleiste der Filamentweg-Studie (z 1340) heran.
- **Vorteil:** mehr Luft zwischen Kopfkörper und gedrucktem Teil (Kopf schlägt später an hohe, schmale Teile an), mehr Platz unter dem Kopf für Kamera/Düsen-Sonde.

## Was nötig wäre, damit es geht
1. Wagenhub um 50 mm verlängern (Türme bzw. Schienen +50, Wagen oben bis 1316): dann gleich wie heute. Prüfen: Abstand Wagen/Decke (1345 frei, Holm 1363) wird eng.
2. Oder Docks 50 mm tiefer (z 470): Docks erreichbar, aber Bauhöhe bleibt 485 mm.
3. Oder Bauhöhe auf 480 mm senken und Docks tiefer: billigste Lösung.

**Empfehlung:** nur machen, wenn der Vorteil (Luft über dem Teil, Platz am Kopf) gebraucht wird; dann Weg 1 mit CAD-Prüfung der Decke. Sonst bleibt es bei 191 mm.

Dateien: `kopf5.py` (Rechnung), `bilder.py` (Bilder), `kopf5_ergebnis.json`.
