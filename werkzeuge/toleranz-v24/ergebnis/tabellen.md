# Rechenergebnis Toleranzen und Wärme, v24 Form B

Automatisch geschrieben von toleranz_v24.py. Alles gerechnet, nichts gemessen.

Größter Armwinkel: Druckraum 61,2°, Docks 72,7°.

## Wirkung je Maß

Seitlich = größter Lagefehler im Druckraum (Ø 420 × 500), Verschieben und Verdrehen des ganzen Teils herausgerechnet.
Höhe = Höhenfehler oberhalb des Betts nach Abzug des Bettnetzes. Alles in mm, Kippen in Grad.

| Nr. | Maß | Soll | übliche Abweichung | seitlich ohne Kal. | Welle auf dem Bett | seitlich nach voller Kal. | Maßfehler auf 100 mm nach voller Kal. | Kippen | kalibrierbar | geforderte Toleranz |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Armlänge, alle 6 gleich falsch | 465 | ± 0,5 | 0,30 | 0,09 | 0,00 | 0,00 | 0,00 | ja, mit Messplatte | ± 0,3 |
| 2 | Armpaar eines Turms gegen die anderen | 465 | ± 0,3 | 0,18 | 0,24 | 0,00 | 0,00 | 0,00 | ja, mit Messplatte (Firmware braucht Armlänge je Turm) | ± 0,05 |
| 3 | die 2 Arme eines Paars untereinander | 0 | 0,3 Unterschied | 0,29 | 0,26 | 0,15 | 0,09 | 0,30 | nein, Kopf kippt | 0,05 Unterschied |
| 4 | Kugelabstand am Wagen gegen den am Kopf | 69 (halb 34,5) | ± 0,2 je Seite | 0,34 | 0,26 | 0,26 | 0,13 | 0,23 | nein, Kopf kippt | ± 0,05 je Seite |
| 5 | Kugelbolzen am Wagen nicht waagrecht | 0 | 0,3 Höhenunterschied der Kugeln | 0,19 | 0,18 | 0,06 | 0,05 | 0,27 | nein, Kopf kippt | 0,05 Höhenunterschied |
| 6 | Gelenkkreis am Kopf | 45 / 43 | ± 0,1 | 0,08 | 0,06 | 0,00 | 0,00 | 0,00 | ja, wirkt wie Turmabstand | ± 0,1 |
| 7 | Gelenk vor dem Turm (Wagen) | 117 | ± 0,3 | 0,23 | 0,17 | 0,00 | 0,00 | 0,00 | ja | ± 0,3 |
| 8 | Turmabstand zur Bettmitte, ein Turm | A/B 345,5, C 333,0 | ± 0,7 | 0,54 | 0,39 | 0,00 | 0,00 | 0,00 | ja (Firmware: tower_radius_extra) | ± 0,5 |
| 9 | Turmabstand, alle 3 Türme gleich falsch | wie oben | ± 0,5 | 0,59 | 0,35 | 0,00 | 0,00 | 0,00 | ja, schon mit Bett antasten | ± 0,5 |
| 10 | Turmwinkel (Turm seitlich versetzt) | 220° / 320° / 90° | ± 1,0 mm (rund ± 0,17°) | 0,44 | 0,30 | 0,00 | 0,00 | 0,00 | ja | ± 0,5 mm (rund ± 0,08°) |
| 11 | Turm um die Hochachse verdreht | 0° | ± 0,5° | 0,82 | 0,35 | 0,44 | 0,24 | 0,32 | teilweise, der Kopf kippt dabei | ± 0,1° (0,15 mm auf 80 mm Profilbreite) |
| 12 | Turm schief zum Bett hin | 0 | 0,8 mm auf 1 m | 0,57 | 0,20 | 0,35 | 0,17 | 0,00 | nein | 0,2 mm auf 1 m |
| 13 | Turm schief zur Seite | 0 | 0,8 mm auf 1 m | 0,42 | 0,15 | 0,23 | 0,12 | 0,00 | nein | 0,2 mm auf 1 m |
| 14 | Turm krumm, zum Bett hin | 0 | 0,7 mm Stich | 0,54 | 0,36 | 0,39 | 0,23 | 0,00 | teilweise | 0,2 mm Stich |
| 15 | Turm krumm, zur Seite | 0 | 0,7 mm Stich | 0,36 | 0,21 | 0,31 | 0,15 | 0,00 | teilweise | 0,2 mm Stich |
| 16 | Höhe der Endschalter | 1.150 | ± 1,0 | 0,72 | 0,80 | 0,00 | 0,00 | 0,00 | ja, schon mit Bett antasten | ± 1 |
| 17 | Wiederholgenauigkeit Endschalter, Rundlauf der Riemenscheibe | 0 | 0,05 | 0,04 | 0,04 | 0,04 | 0,02 | 0,00 | nein | 0,02 |
| 18 | Riementeilung | 3,000 je Zahn | ± 0,5 mm auf 1 m | 0,09 | 0,03 | 0,00 | 0,00 | 0,00 | ja (rotation_distance) | ± 0,5 mm auf 1 m, alle 3 Riemen von derselben Rolle |

## Alle Abweichungen zusammen (95 von 100 gewürfelten Maschinen sind besser)

| Teile | Kalibrierung | seitlich | Maßfehler auf 100 mm | Welle auf dem Bett | Höhe | Kippen |
|---|---|---|---|---|---|---|
| übliche Abweichungen | nur Z-Null | 2,40 | 1,44 | 1,71 | 0,58 | 0,87° |
| übliche Abweichungen | Bett antasten | 1,44 | 0,80 | 0,14 | 0,57 | 0,84° |
| übliche Abweichungen | Bett antasten und Messplatte | 1,12 | 0,64 | 0,16 | 0,56 | 0,84° |
| geforderte Toleranzen | nur Z-Null | 0,95 | 0,59 | 0,73 | 0,30 | 0,17° |
| geforderte Toleranzen | Bett antasten | 0,35 | 0,20 | 0,03 | 0,31 | 0,16° |
| geforderte Toleranzen | Bett antasten und Messplatte | 0,28 | 0,16 | 0,04 | 0,18 | 0,16° |

## Wärme: bei 20 °C eingestellt, warm gedruckt

| Kammer | Arme | Arm länger | Düse in der Mitte | seitlich | Maßfehler auf 100 mm | Welle auf dem Bett | seitlich, warm voll kalibriert | Schiene gleitend, kalt eingestellt | Schiene gleitend, warm voll kalibriert |
|---|---|---|---|---|---|---|---|---|---|
| 35 °C | CFK | 0,09 | 0,21 | 0,18 | 0,11 | 0,09 | 0,14 | 0,06 | 0,06 |
| 35 °C | Alu | 0,22 | 0,06 | 0,11 | 0,10 | 0,07 | 0,14 | 0,14 | 0,06 |
| 35 °C | Stahl | 0,15 | 0,14 | 0,15 | 0,09 | 0,08 | 0,14 | 0,10 | 0,06 |
| 45 °C | CFK | 0,15 | 0,33 | 0,26 | 0,16 | 0,12 | 0,24 | 0,10 | 0,06 |
| 45 °C | Alu | 0,37 | 0,08 | 0,22 | 0,17 | 0,09 | 0,23 | 0,24 | 0,06 |
| 45 °C | Stahl | 0,25 | 0,21 | 0,20 | 0,13 | 0,11 | 0,24 | 0,17 | 0,06 |
| 55 °C | CFK | 0,20 | 0,43 | 0,27 | 0,17 | 0,13 | 0,29 | 0,15 | 0,06 |
| 55 °C | Alu | 0,52 | 0,09 | 0,32 | 0,23 | 0,08 | 0,29 | 0,34 | 0,06 |
| 55 °C | Stahl | 0,35 | 0,27 | 0,22 | 0,18 | 0,10 | 0,29 | 0,24 | 0,06 |

## Woher es kommt (Kammer 55 °C, CFK-Arme)

| Ursache | Düse in der Mitte | seitlich | Welle auf dem Bett |
|---|---|---|---|
| Arme (CFK-Rohr und Schalen) | -0,22 | 0,12 | 0,04 |
| Turm wird länger | 0,51 | 0,14 | 0,04 |
| Rahmen wird größer | 0,06 | 0,16 | 0,10 |
| Rahmen oben wärmer als unten | 0,01 | 0,04 | 0,01 |
| gedruckter Wagen | -0,04 | 0,13 | 0,08 |
| Turm biegt sich (Stahlschiene auf Alu) | 0,12 | 0,44 | 0,19 |
| Kopfplatte und Gelenkbolzen | -0,00 | 0,02 | 0,02 |

## Turm mit Stahlschiene bei 55 °C

Kraft in der Schiene ohne Schlupf 4316 N, Reibkraft je Schraube 600 N.

| Annahme | Biegung radial | Biegung quer | seitlich ohne Kal. | seitlich nach voller Kal. | Maßfehler auf 100 mm nach voller Kal. |
|---|---|---|---|---|---|
| Turm frei, Schiene rutscht nicht (Obergrenze) | 1,35 | 0,28 | 1,66 | 0,63 | 0,52 |
| Turm frei, Schiene rutscht an den Enden | 0,85 | 0,18 | 1,05 | 0,38 | 0,31 |
| Mittelring hält mit 2.000 N/mm (Rechenwert) | 0,35 | 0,09 | 0,44 | 0,28 | 0,22 |
| dazu Schiene gleitend, 800 N je Schraube, Reibwert 0,10 | 0,05 | 0,01 | 0,06 | 0,04 | 0,03 |
| dazu Schiene gleitend, 800 N je Schraube, Reibwert 0,15 | 0,07 | 0,02 | 0,09 | 0,06 | 0,04 |
| dazu Schiene gleitend, 800 N je Schraube, Reibwert 0,25 | 0,12 | 0,03 | 0,15 | 0,09 | 0,07 |
| Schiene fest, dazu 2 CFK-Flachstäbe 18 × 6 in den hinteren Nuten | 0,04 | 0,10 | 0,10 | 0,08 | 0,05 |
| wie davor, eingeklebt und Schiene rutscht nicht | 0,02 | 0,17 | 0,17 | 0,11 | 0,05 |
| Schiene fest, dazu 2 Flachstähle 18 × 6 in den hinteren Nuten | 0,04 | 0,10 | 0,10 | 0,08 | 0,05 |
| Schiene fest, Firmware rechnet die Biegung heraus (Betrag um 30 % falsch) | 0,11 | 0,03 | 0,13 | 0,08 | 0,06 |

## Reicht die Vorspannung der gleitenden Schiene?

Kraft an der Düse 40 N in jede Richtung (Annahme), Druckraum und Docks. Größte Kraft im Arm 122 N. Je Wagen höchstens: Zug von der Schiene weg 55 N, seitlich 45 N, Moment um die Längsachse 7,5 Nm, Nickmoment 6,1 Nm.
Verteilt auf 2 Schrauben braucht jede 545 N, damit die Schiene nicht abhebt. Vorgesehen sind 800 N, das sind 0,8 Nm.

## Docklage: so weit steht der Kopf neben dem Dock, bevor es eingelernt ist

Nur die Abweichungen der Kinematik, 95 von 100 Maschinen sind besser. Die Montage des Docks kommt 1 zu 1 dazu.

| Teile | seitlich | Tiefe | Höhe | Kippen des Kopfs |
|---|---|---|---|---|
| übliche Abweichungen | 3,55 | 2,94 | 1,85 | 0,90° |
| geforderte Toleranzen | 1,43 | 1,12 | 0,88 | 0,17° |

## Docks: bei 55 °C eingelernt, bei anderer Temperatur angefahren

| Kammer | seitlich | Tiefe | Höhe |
|---|---|---|---|
| 20 °C | 0,02 | 0,35 | 0,06 |
| 35 °C | 0,02 | 0,14 | 0,02 |
| 45 °C | 0,01 | 0,04 | 0,03 |
| 55 °C | 0,00 | 0,00 | 0,00 |

## Höhe der Düse beim Aufheizen (Bettmitte)

| Arme | 0 min | 30 min | 60 min | 90 min | 120 min | 150 min | 180 min | 210 min | 240 min |
|---|---|---|---|---|---|---|---|---|---|
| CFK | 0,00 | 0,12 | 0,32 | 0,39 | 0,41 | 0,42 | 0,43 | 0,43 | 0,43 |
| Alu | 0,00 | -0,20 | -0,03 | 0,04 | 0,07 | 0,08 | 0,08 | 0,08 | 0,08 |
| Stahl | 0,00 | -0,03 | 0,16 | 0,23 | 0,25 | 0,26 | 0,27 | 0,27 | 0,27 |

## Riemenspannung

Eingestellt 100 N je Trum. Turm und Riemen 55 °C: 134 N. Riemen schon warm, Turm noch kalt: 68 N. Erlaubt 320 N.

## Wie unsicher ist die Rahmentemperatur?

| Rahmen nimmt von der Kammererwärmung an | seitlich ohne Kal. | seitlich warm voll kalibriert |
|---|---|---|
| 30 % | 0,21 | 0,29 |
| 50 % | 0,27 | 0,29 |
| 80 % | 0,37 | 0,29 |

## Kunststoff in der Maßkette

| Ausführung | Arm länger | Gelenk rückt vor | seitlich ohne Kal. |
|---|---|---|---|
| Schale 30 mm je Ende wie im CAD | 0,20 | 0,11 | 0,27 |
| Rohr bis 14 mm an die Kugel | 0,10 | 0,11 | 0,33 |
| Wagen mit Schichten quer zum Ausleger gedruckt | 0,20 | 0,42 | 0,44 |

## So werden die Toleranzen erreicht

| Nr. | Maß | geforderte Toleranz | Weg dahin | Woher die übliche Abweichung kommt |
|---|---|---|---|---|
| 1 | Armlänge, alle 6 gleich falsch | ± 0,3 | Klebelehre mit 2 Kugelbolzen, Abstand mit Messschieber 500 mm einstellen | Annahme: Rohr gesägt und in eine Lehre geklebt |
| 2 | Armpaar eines Turms gegen die anderen | ± 0,05 | alle 6 Arme in derselben Lehre kleben, ohne sie zu verstellen | Annahme |
| 3 | die 2 Arme eines Paars untereinander | 0,05 Unterschied | wie oben, Paare nach Länge zusammenstellen | Annahme |
| 4 | Kugelabstand am Wagen gegen den am Kopf | ± 0,05 je Seite | Abstand über beide Kugeln messen, mit Passscheiben 0,05 angleichen | Annahme: 2 Bolzen in Abstandsbolzen geschraubt |
| 5 | Kugelbolzen am Wagen nicht waagrecht | 0,05 Höhenunterschied | Auflage im gedruckten Wagen nacharbeiten oder mit Folie unterlegen, mit Messuhr prüfen | Annahme: Druckteil 28 breit, 69 zwischen den Kugeln |
| 6 | Gelenkkreis am Kopf | ± 0,1 | CFK-Platte in einer Aufspannung fräsen | CFK-Platte gefräst, ISO 2768-m bis 30 mm ± 0,2, bis 6 mm ± 0,1; hier CNC-Annahme |
| 7 | Gelenk vor dem Turm (Wagen) | ± 0,3 | Druckteil; alle 3 Wagen gleich drucken | Annahme: Druckteil, dazu Führungswagen H ± 0,1 (HIWIN Klasse C) |
| 8 | Turmabstand zur Bettmitte, ein Turm | ± 0,5 | Zuschnitt ± 0,3 bestellen, Diagonalen auf 1 mm ausrichten | Profilzuschnitt ± 0,5 (Klefinghaus), Stoß und Nutspiel geschätzt |
| 9 | Turmabstand, alle 3 Türme gleich falsch | ± 0,5 | wie oben | wie oben |
| 10 | Turmwinkel (Turm seitlich versetzt) | ± 0,5 mm (rund ± 0,08°) | Lage vom Bett aus anreißen, Schablone | wie Turmabstand |
| 11 | Turm um die Hochachse verdreht | ± 0,1° (0,15 mm auf 80 mm Profilbreite) | mit Anschlagwinkel gegen die Fußplatte ausrichten | Verdrehung Profil bis 1,0 mm auf 1 m bei Breite 25 bis 50 (Klefinghaus) |
| 12 | Turm schief zum Bett hin | 0,2 mm auf 1 m | oben an der Kopfplatte mit Langlöchern einstellen, Maß oben und unten gleich | Sägeschnitt ± 0,2 auf 80 mm Profilbreite und Kopfplatte geschätzt |
| 13 | Turm schief zur Seite | 0,2 mm auf 1 m | wie oben, mit Präzisionswasserwaage 0,02 mm/m oder Lot | wie oben |
| 14 | Turm krumm, zum Bett hin | 0,2 mm Stich | Profile beim Kauf aussuchen, Schiene am Haarlineal ausrichten, Mittelring als dritte Stütze | Geradheit bis 1.000 mm 0,7 mm, bis 2.000 mm 1,3 mm (Klefinghaus) |
| 15 | Turm krumm, zur Seite | 0,2 mm Stich | Schiene seitlich an einem Lineal ausrichten, nicht am Profil | wie oben |
| 16 | Höhe der Endschalter | ± 1 | keine Genauigkeit nötig | Annahme |
| 17 | Wiederholgenauigkeit Endschalter, Rundlauf der Riemenscheibe | 0,02 | Z-Null vor jedem Druck an der Düse nehmen (macht PRINT_START); Schalter mit belegter Wiederholgenauigkeit kaufen | Annahme, Mikroschalter ohne Datenblatt |
| 18 | Riementeilung | ± 0,5 mm auf 1 m, alle 3 Riemen von derselben Rolle | einen Riemen kaufen und in 3 Stücke schneiden | Elatech AT3: Längentoleranz ± 0,5 mm/m |

## Quellen

1. Aluminiumprofil 23,6 · 10⁻⁶/K, Zuschnitt ± 0,5, Geradheit 0,7 mm bis 1 m, 1,3 mm bis 2 m, Sägeschnitt ± 0,2 bei 80 breit: [Klefinghaus, Technische Daten Profile](https://www.klefinghaus.de/datasheet/DOK_DATA_profil-tech-daten_SDE_AIN_V5.pdf)
2. Profil 40 × 80 L: 2,7 kg/m, 9,9 cm², 63,4 und 17,3 cm⁴: [Bosch Rexroth, Katalogauszug](https://docs.rs-online.com/c962/0900766b816ca077.pdf)
3. Edelstahl 11,5 · 10⁻⁶/K (für Schiene, Riemenlitze und Stahlarme als Näherung), Geradheit Aluprofil 1,3 mm auf 2 m: [MiniTec, Technische Daten Profile](https://www.minitec.de/fileadmin/user_upload/downloads/technische-daten-profile-de.pdf)
4. HGR20: Höhe ± 0,1 in Klasse C, Parallelität 22 µm bis 900 mm, bis 80 °C: [HIWIN, Katalog Linearführungen](https://www.upload.sorotec.de/doku/manuals/HIWIN-Katalog_Linearfuehrungen.PDF)
5. AT3, 10 breit, Stahllitze: Federsteifigkeit 80.000 N, Längentoleranz ± 0,5 mm/m, erlaubt 320 N, −10 bis +80 °C: [Elatech, Katalog M und V](https://elatech.com/wp-content/uploads/polyurethane-belts-m-v-catalogue-elatech.pdf)
6. Kohlefaser längs −0,1 · 10⁻⁶/K (gerechnet wird vorsichtig mit +1): [R&G, Wiki Kohlefasern](https://www.r-g.de/wiki/Kohlefasern_(Carbon))
7. CFK-Laminat längs −0,1, quasiisotrop (Polyimid) 1,5 · 10⁻⁶/K (gerechnet wird mit 3): [NASA CR/TM, zwei Messreihen](https://ntrs.nasa.gov/api/citations/19850023836/downloads/19850023836.pdf)
8. CFK-Rohr 10 × 8 pultrudiert: Ø ± 0,25, Harz erweicht ab 80 °C: [Easy Composites](https://www.easycomposites.co.uk/10mm-pultruded-carbon-fibre-tube)
9. iglidur I150-PF: dauernd höchstens 65 °C, Nachlassen der Spannung nicht ausgeschlossen: [igus, Werkstoffdatenblatt](https://www.igus.de/ContentData/Products/Downloads/iglidur_I150-PF_Werkstoffdatenblatt.pdf)
10. iglidur I180-PF: dauernd 100 °C, 90 · 10⁻⁶/K: [igus, Datenblatt](https://docs.rs-online.com/a022/A700000015790034.pdf)
11. iglidur I190-PF: dauernd 120 °C, 130 · 10⁻⁶/K: [igus, Datenblatt](https://www.tme.com/Document/f5cbc3c74d6943524dc8c880c7033bbd/I190-PF-0175-0750.pdf)
12. PAHT-CF: formstabil bis 194 °C, Glasübergang trocken 70 °C, Wasseraufnahme 0,88 %: [Bambu Lab, Datenblatt](https://uwaterloo.ca/rapid-prototyping-centre/sites/default/files/uploads/documents/bambu_paht-cf_technical_data_sheet_v2.pdf)
13. PA6-CF: Steifigkeit trocken 8.637, nass 2.508 MPa, Glasübergang 74 °C: [Polymaker, Datenblatt](https://polymaker.com/wp-content/uploads/lana-downloads/PolyMide_PA6_CF_TDS_V5.4.pdf)
14. PPA-CF: Glasübergang 80 °C, Wasseraufnahme 1,09 %, Düse 280 bis 320 °C (Beispiel anderer Marke, für Bambu nicht abrufbar): [Siraya Tech Fibreheart PPA-CF Core](https://siraya.tech/pages/siraya-tech-fibreheart-ppa-cf-core-tds)
15. PPS-CF: Glasübergang 97,7 °C, Wasseraufnahme 0,225 %, Kammer nicht nötig, Düse 310 bis 350 °C: [Polymaker Fiberon, Datenblatt](https://fiberon.polymaker.com/wp-content/uploads/TDS_FIBERON-PPS-CF10_V1.1_EN-1.pdf)
16. PA12-CF gedruckt: 46 und 180 · 10⁻⁶/K je nach Richtung (Ersatzwert für PAHT-CF, dort fehlt die Angabe): [Stratasys, Nylon 12CF](https://prod-cms.stratasys.com/contentassets/fd47e7ef3b284c3e8485338bc7fc75b2/mds_fdm_nylon-12cf_0824a.pdf)
17. formstabil bis (0,45 MPa): PLA 57, PETG 69, ASA 100 °C: [Bambu Lab, Filament Guide](https://cdn1.bambulab.com/filament/a5e185aed14e6/filament-guide-en-4.pdf)
18. Schrittmotor 23HS30-5004D-E1000-B280: Umgebung −10 bis +50 °C, Eigenerwärmung bis 80 K, Klasse B (130 °C), nichts zu Geber und Bremse: [StepperOnline, Datenblatt](https://files.omc-stepperonline.com/23HS30-5004D-E1000-B280_Full_Datasheet.pdf)
19. INDX Smart Head: Umgebung höchstens 60 °C, Dockplatz je Werkzeug wird eingelernt: [Bondtech INDX](https://github.com/BondtechAB/INDX)
20. UHU plus endfest 300: −40 bis +80 °C, warm gehärtet deutlich fester (70 °C, 45 min): [UHU, Datenblatt](https://media2.supermagnete.de/docs/uhu_plus_endfest_300.pdf)
21. Gussplatte über 6 bis 13 mm: Dicke ± 0,1, Ebenheit 0,44 mm/m, 23,5 · 10⁻⁶/K: [Bikar Formodal 030](https://bikar.com/fileadmin/Unterlagen_BIKAR/Unterlagen_BIKAR_deu/Formodal_030_190724.pdf)
22. Bett antasten gleicht Endschalter, Radius und Winkel ab, die Armlänge erst mit einem vermessenen Druckteil: [Klipper, Delta calibration](https://github.com/Klipper3d/klipper/blob/master/docs/Delta_Calibrate.md)
23. HGR20: Bohrung 6 mm, Senkung 9,5 × 8,5, Teilung 60: [Maßblatt HGR20R](https://assets.bearingboys.co.uk/uploads/HGR20R1000C.pdf)
