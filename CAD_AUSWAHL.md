# CAD-Auswahl je Baugruppe (D4) – DTC (5X)
Stand 2026-12-09, Projekt Hendrik Schuster & Tom Denner. Auftrag D4: „Basis v15, aber selbst raussuchen, was wo am besten ist“.
Grundlage: Berichte und Code in der Cloud-Ablage (`knowledge/d5x/`: ENTWURF_v14_0412, ENTWURF_v15_0412, BERICHT_v16_Front_0512, v17/skizze17*.py, FILAMENTWEG_FREI_0912 + fw18/, PRUEFUNG_ACE_0812). Die CAD-Dateien selbst (`04_CAD`, STEP) waren nicht erreichbar → Wahl nach den dokumentierten Prüfergebnissen, nicht nach eigener Neuprüfung im CAD (Annahme, siehe OFFENE_ANNAHMEN).

## Ergebnis in einem Satz
**v15 ist die Basis für Rahmen, Bewegung, Kopf, Bett, Tür, Heizung und Elektrik; v17b ersetzt die Front/Filamentbox (2 ACE + PC-Haube, alle Platten PC); der Filamentweg kommt aus der Studie 09.12. (fw18 V8); aus v16 bleiben nur der K2-Fix und die Armhülle als Prüfwerkzeug.**

## Tabelle
| Baugruppe | Gewählt | Grund | Verworfen |
|---|---|---|---|
| Rahmen, Knoten, Füße | **v15** (`knoten15`) + Streben unter den ACE aus **v17b** | v15: Profile stumpf, 58 Bosch-Winkel, 26 Stirnblöcke, Bodenholm 80×80, Heberollen – genau Toms Kritik an v14 (Lücken, keine Schrauben) behoben. v17b ergänzt Querstrebe vorn/hinten, 2 Längsstreben, Querholm oben für die ACE-Ablage. | v14-Eckblöcke (gefüllte Knoten, nicht montierbar) |
| Türme, Wagen, Riemen, Spanner, Motoren | **v15** | Spanner M8 + Umlenkscheibe auf 2× 688, Klemmplatten am Wagen von vorn, Motorlüfter. 3 Wagen, 1 Schiene HGR20 + 1 Riemen AT3 je Turm, 3× NEMA23 CL57T = **E-Plan 1 (D1)**. | v14 (alte Spanner M5) |
| Arme, Gelenke, Gelenkplatte | **v15** (= v13o/v14, Arme 540, Gelenkkreis 50) | Kollisionsprüfung v15: 461 Lagen, 0 Kontakte; Werkzeugwechsel 13,0 mm an allen 8 Docks. | – |
| Kopf, INDX-Halter, Docks | **v15**, Docks auf **z 520** (bestätigt 09.12.) | Unverändert seit v14 geprüft. Führungsbögen/Schläuche am Kopf entfallen → ersetzt durch fw18 (PTFE-Stummel ~10 cm je Werkzeug). | Führungsbogen-Schläuche v15/v16 |
| Bett | **v15** | Fest, 2 Anschlagstifte Ø3, PEI-Blech mit Kerben und Lasche. | – |
| Hülle Wände/Decke/Boden | Aufbau **v15** (unten Doppel-PC, oben/Decke/Boden gedämmt), Werkstoffe nach **v17b** | Regel seit 06.12.: keine Alu-Platten, alles PC, Dämmung dahinter wo Platz (`pc_alles` in skizze17b). Wärmeverlust v15 9,8 W/K muss mit PC-Außenhaut neu gerechnet werden. | Alu-Verbund/Innenbleche v15 |
| Tür | **v15** (eine Klappe, links 3 Scharniere, rechts 2 Spannverschlüsse, Silikon) | Toms Wunsch 04.12. umgesetzt. | 2 Flügel v14 |
| Front oben, Filament-Lager | **v17b** + Lage aus **fw18** | 2× ACE (jetzt ACE 2 Pro) auf Basisplatte PC 10 mit Lippe, PC-Haube mit Scharnier oben; ACE 100 mm vor v17b (Rückseite y −374,5), Durchführung Decke vorn y −310. | v16-Filamentbox (Kollision nicht bestanden: 108 + 780 Kontakte), v15-Filamentbox + Einzüge (Toms Wechsel auf ACE 05.12.) |
| Filamentweg | **fw18 V8** (Studie 09.12., Filamentweg-Thread) | Gegen Arme/Wagen/Türme frei, aktiv↔geparkt ≥ 14,3 mm; Sperrzone vorn als Slicer-Sperrfläche (entschieden 09.12.); kein Zusatzpuffer, ACE-2-Pro-Puffer. | v15-Schlauchspeicher, v16-Schleifen |
| Display, Not-Halt | **v17** (Display 13,3" mittig unter der Ablage z 845…1047, Not-Halt fest rechts) + mobiler Not-Halt **v15** | Folgt aus der zurückgesetzten Front. | v16-Displayfeld |
| Reinigungsstation | **offen** – v15-Lage (y −285 unter den Docks) geht mit freiem Filament nicht | Kandidat links neben dem Bett (x −261, y −70, z 23), Prüfung im Filamentweg-Thread. | v15-Lage |
| Kammerheizung | **v15** (1× STEGO CSL 028 unten neben Turm C) | Panda passt nicht (200 frei / 220 breit); engste Stelle 10,4 mm geprüft. | 2× Panda v14 |
| Kameras | **v15** + K2-Fix 3 mm (**v16**/anbau15) | Neue K2-Stelle und K4 laufen im getrennten Kamera-Paket (`../UEBERGABE.md`), hier nicht doppelt. | – |
| Licht | **v15** (Dockleiste 420, Ring 570 L/R, Decke 2×334) | v16-Leisten unter der Box entfallen mit der Box. | v16 |
| Elektrik, Schrank | **v15** (`elek15`) minus Filamentbox (G3, Einzüge, Trockenheizungen) plus 2× ACE 2 Pro (je 330 W, 230 V) | Netz max. rund 3333 W = 14,5 A an 16 A → Trocknen und Aufheizen staffeln (PRUEFUNG_ACE). | – |
| Prüfwerkzeuge | **v15** `modell15 durch/pruef` + **v16** `arme16.py` (Armhülle als Linien) | Lehre aus v16: Armhülle nie aus Netzpunkten. | huell16 |

## Twin-/Klipper-Maße aus dieser Wahl (für 1.2 und 2.5)
Turmkreis R 390, Versatz −20 zur Front, Arme 540, Gelenkkreis Kopf 50, Düse 30 vor der Gelenkmitte, Gelenkebene 191 über der Düse, Wagenhub z 460…1261 (fw18-Nachbau 458…1250), Druckraum Ø 420 × 500, Docks 8 × Teilung 50 bei y −281,5, Düse geparkt z 520. Kopf 0,93 kg, Wagen 0,65 kg.

## Tempo-Abgleich mit D2/D5 (wichtig)
v13o/v14-Rechnung, NEMA23 CL 2,0 Nm an 48 V: größte Beschleunigung 27 / 25 / 23 m/s² (Mitte / R 175 / Rand). Bei 20 m/s² Spitzentempo 1400 / 900 / 640 mm/s, bei 10 m/s² 1890 / 1260 / 940 mm/s.
→ **20 000 mm/s² geht überall, 30 000 nirgends** mit diesen Motoren. **Leerfahrt 1000 mm/s nur in der Mitte** bei 20 k; am Rand ~640. Vorsichtigste Annahme fürs Profil: Leerfahrt 1000 als Obergrenze, Beschleunigung 20 000, Klipper begrenzt am Rand. Twin-Grenze bleibt 12 000 bis Messung (D5).

## E-Plan 2 offen halten (D1)
Kippen braucht je Turm 2 Schienen HGR15, 2 Riemen, 2 Motoren (v14 Blatt 15/16). Damit es später geht, ohne v15 zu verbauen:
- Turm-Innenfläche 40×80: nichts Zusätzliches darauf montieren (Licht, Kabel, Kamera) – dort sitzt bei E-Plan 2 die zweite Schiene.
- Motorraum oben (Laterne): Platz für einen zweiten Motor je Turm freihalten, Dachholm nicht zubauen.
- Kabelkanäle Turm→Schrank: Reserve für 3 weitere Motorleitungen.
- Steuerung: Octopus Pro hat 8 Treiberplätze; 3 (oder mehr) für E-Plan-2-NEMA17 frei lassen, Netzteil G1 ggf. 48 V / 20 A.
- Kipp-Code bleibt im Branch `archiv-kippen` (D3).

## Was noch fehlt
- Kein gemeinsames CAD-Modell „v15 + v17b + fw18“: v17b ist eine Skizze, fw18 eine Studie. Nächster CAD-Schritt wäre `modell15` + `skizze17b`-Teile + PTFE-Stummel/Durchführungen, danach `durch` + `pruef` + `arme16`.
- Hülle in PC: Wärmebilanz neu rechnen.
- Reinigungsstation neu platzieren (Filamentweg-Thread).
