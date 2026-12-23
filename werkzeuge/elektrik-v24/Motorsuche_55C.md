Belegung (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm

# Turmmotoren und warme Kammer, Stand 23.12.2026

**Ergebnis:** Einen Motor mit denselben Daten und einer Zulassung ab 55 °C habe ich nicht gefunden. Üblich sind 40 oder 50 °C. Der beste belegte Ersatz ist der **Festo EMMB-ST-57-L-SB** (bis 80 °C mit weniger Moment), er braucht aber einen Umbau.

**Empfehlung:** Den heutigen Motor behalten und die Kammer auf **höchstens 48 °C** begrenzen, gemessen oben bei den Motoren. Damit bleibt der Motor im Datenblatt, es kostet nichts und es ist kein Umbau nötig. Die geprüften Datenblätter für ASA, ABS-GF, PA6-CF und PAHT-CF nennen 45 bis 60 °C Kammer. PLA und PETG sind gar nicht betroffen. Entschieden ist das noch nicht, bis dahin keine Motoren kaufen.

## Dritter Weg: heutigen Motor unter 50 °C halten

| | Kammer höchstens 48 °C | Außenluft an die Motoren | beides |
|---|---|---|---|
| Luft am Motor | bis 48 °C | 33 bis 41 °C (8 m³/h je Motor) | 33 bis 40 °C |
| Reserve zu 50 °C | 2 K, der Fühler muss oben sitzen | 9 K oder mehr | 10 K oder mehr |
| Kammer | 48 °C | 55 bis 60 °C bleiben möglich | 48 °C |
| Heizbedarf bei 22 °C Raum | 265 W (statt 337 bei 55 °C) | 359 W bei 55 °C, 415 W bei 60 °C (vorhanden rund 450) | rund 281 W |
| Lautstärke | gleich, 40,3 dB(A) | leise Lüfter (19 dB(A)): 40,4; laute (30 dB(A)): 41,4 | wie Außenluft |
| Umbau | keiner | 3 gedämmte Hauben, 3 Lüfter, 6 Öffnungen im Dach | wie Außenluft |
| Schwachpunkt | große ABS-Teile können sich eher verziehen als bei 60 °C | fällt ein Lüfter aus, wird es in der Haube heißer als in der Kammer; braucht einen eigenen Fühler | mehr Aufwand ohne Nutzen, solange 48 °C reichen |

**Eigenwärme bei 4,5 A.** Der Treiber nennt den Strom als Spitzenwert. Dann sind es rund 10 W je Motor und die Wicklung wird bei 48 °C Umgebung 78 °C warm. Ist doch der Effektivwert gemeint, sind es 23 W und 115 °C. Erlaubt sind 130 °C (Klasse B). Beide Fälle passen, gerechnet ohne Lüfter. Bei 55 °C wären es im schlechten Fall 123 °C, der Motor hielte also auch das aus. Zugelassen ist er dort trotzdem nicht, und für Geber und Bremse gibt es keine Werte. Mehr als 4,5 A sollten es nicht werden.

**Material und Kammer**

| Material | Kammer laut Hersteller |
|---|---|
| [ASA](https://polyalkemi.no/wp-content/uploads/2024/01/Bambu_ASA_Technical_Data_Sheet.pdf) | 45 bis 60 °C |
| [ABS-GF](https://www.lesimprimantes3d.fr/dl/Bambu_ABS-GF_Technical_Data_Sheet.pdf) | 45 bis 60 °C |
| [PA6-CF](https://polyalkemi.no/wp-content/uploads/2024/01/Bambu_PA6-CF_Technical_Data_Sheet-v2.pdf) | 45 bis 60 °C |
| [PAHT-CF](https://uwaterloo.ca/rapid-prototyping-centre/sites/default/files/uploads/documents/bambu_paht-cf_technical_data_sheet_v2.pdf) | 45 bis 60 °C |
| PLA, PETG | Heizer aus, die Kammer bleibt laut Isolierungsstudie bei 33 bis 39 °C (Abluft offen) |

Bambu Lab stellt am X1E für [PA-CF und PAHT-CF 60 °C ein, für ABS und ASA ist die Heizung normalerweise aus](https://wiki.bambulab.com/en/x1/manual/X1E-chamber-temp-guide). 60 °C empfiehlt der Hersteller dort nur für große Teile, die sich verziehen.

**So wird die Grenze eingehalten (Vorschlag, noch nicht eingebaut)**
- Der Panda Breath regelt mit seinem eigenen Fühler am Gerät. Oben bei den Motoren kann es wärmer sein, wie viel ist nicht bekannt. Deshalb dort zuerst 45 °C einstellen und am Fühler -R2 (Kammer oben) nachsehen.
- Klipper warnt ab 49 °C an -R2 und pausiert. Das wäre ein Vorschlag für die Software.
- Am besten sitzt -R2 direkt neben dem wärmsten Motor.

**Außenluft als spätere Nachrüstung:** Sinnvoll nur, wenn 48 °C für große ABS-Teile nicht reichen. Je Motor genügen rechnerisch 3 bis 6 m³/h, angesetzt sind 8. Ein leiser 60er Lüfter ([Noctua NF-A6x25 FLX](https://www.noctua.at/en/products/nf-a6x25-flx/specifications), 12 V, höchstens 20 m³/h und 19,3 dB(A)) schafft das, braucht aber 12 V. Ob Hauben und Dachöffnungen in das v24-Gehäuse passen, ist im CAD noch nicht geprüft.

Gerechnet mit `code/motor_luft.py`, gemessen ist nichts. Annahmen: Haube mit 10 mm Dämmung und 0,075 m² Fläche, Wärmebrücke am Motorflansch 0,14 W/K, Raum 22 bis 30 °C. Den Heizbedarf der Kammer habe ich aus der Isolierungsstudie (388 W bei 60 °C, noch mit schrägen Seiten). Der Schall durch die Dachöffnungen selbst ist nicht enthalten.

## Ersatzmotor: Vergleich mit dem heutigen Motor

| | heute: StepperOnline 23HS30-5004D-E1000-B280 | Festo EMMB-ST-57-L-SB (8156146) |
|---|---|---|
| Umgebung laut Datenblatt | −10 bis +50 °C | −15 bis +40 °C, bis 80 °C mit −2 % je °C |
| Haltemoment | 2,0 Nm (1,8 bei 4,5 A) | 1,8 Nm, bei 55 °C 1,26 Nm |
| Nennstrom | 5 A | 5 A |
| Induktivität je Phase | 1,7 mH | 0,95 mH |
| Haltebremse 24 V | 2,8 Nm | 1,74 Nm |
| Geber | 1000 Striche, differenziell | **keiner** |
| Flansch | 57 mm, Lochabstand 47,1, Bund 38,1 | gleich |
| Welle | Ø 8 × 21 | **Ø 6,35 × 20,6** |
| Länge ohne Welle | 136,5 mm | rund 139 mm (159,3 mit Welle) |
| Gewicht | 1,61 kg | 1,58 kg |
| Preis brutto je Stück | rund 69 € (68,10 $) | 356 € (299,48 € netto) |

Quellen: [Datenblatt heute](https://files.omc-stepperonline.com/23HS30-5004D-E1000-B280_Full_Datasheet.pdf), [Händlerseite heute](https://www.omc-stepperonline.com/de/23hs30-5004d-e1000-b280), [Datenblatt Festo](https://ftp.festo.com/public/pneumatic/SOFTWARE_SERVICE/DataSheet/DE_DE/8156146.pdf), [Katalog Festo mit Maßen](https://www.festo.com/media/catalog/201493_documentation.pdf), [Preis Festo](https://www.ibf-shop.de/motoren-und-antriebsregler/schrittmotoren/schrittmotor-emmb-st).

## Temperatur getrennt nach Motor, Geber und Bremse (Festo-Lösung)

- **Motor und Bremse:** Das Datenblatt gilt für den Motor mit eingebauter Bremse als Ganzes. Einen eigenen Wert für die Bremse nennt es nicht.
- **Geber:** getrennt kaufen, zum Beispiel Same Sky AMT112Q-V: [−40 bis +125 °C](https://cdn.automationdirect.com/static/manuals/surestepmanual/amt11datasheet.pdf), auf 1000 Impulse einstellbar, differenzielles 5-V-Signal, Bohrung 8 mm. [65,51 € brutto](https://www.digikey.be/en/products/detail/same-sky-formerly-cui-devices/AMT112Q-V/4835230).
- Festo hat denselben Motor auch mit eingebautem Geber (EMMB-ST-57-L-SSB, Geber −40 bis +105 °C). Dessen Signal ist BiSS-C. Unser Treiber CL57T-V41 braucht 1000 Impulse, das passt nicht zusammen.

## Reicht das Moment?

Gerechnet mit `code/motor_moment.py` (Form B, Scheibe 22 Zähne). Gemessen ist nichts.

| Bewegung des Kopfes | nötig je Turm | nutzbar heute (4,5 A) | nutzbar Festo bei 55 °C | bei 60 °C |
|---|---|---|---|---|
| Stillstand, Last halten | 0,35 Nm | 1,26 Nm | 0,88 Nm | 0,76 Nm |
| 200 mm/s, 5.000 mm/s² | 0,41 Nm | 1,26 Nm | 0,88 Nm | 0,76 Nm |
| 300 mm/s, 10.000 mm/s² | 0,50 Nm | 1,26 Nm | 0,88 Nm | 0,76 Nm |
| 300 mm/s, 20.000 mm/s² | 0,75 Nm | 1,26 Nm | 0,88 Nm | 0,76 Nm |

Bis 10.000 mm/s² bleibt mit dem Festo bei 55 °C das 1,8-Fache. Annahmen: nutzbar sind 70 % des Haltemoments, Kopf mit Kabel und Armanteil 1,08 kg, Wagen 0,65 kg, Reibung 15 N je Wagen. Die Minderung von 2 % je °C ist hier voll auf das Moment gerechnet. Die Fahrten an den äußeren Docks sind nicht enthalten.

## Was der Festo-Umbau braucht

1. Kupplung 6,35 auf 8 mm statt 8 auf 8.
2. Platz für den Geber auf der 8-mm-Welle zwischen Flanschlager und Kupplung. Dort ist heute kaum Luft, der Motor rückt wohl nach innen. Die Einbautiefe des Gebers ist noch zu prüfen.
3. Klärung, ob der CL57T-V41 mit einem fremden Motor und einem Geber hinter der Kupplung sauber regelt. Belegt ist nur, dass er 1000 Impulse braucht.
4. Mehrkosten rund 1.060 € für drei Türme (356 + 66 − 69 = 353 € je Turm), ohne Kupplungen, Versand und Zoll.

Die Haltebremse ist laut Festo keine Sicherheitsbremse.

## Geprüft und verworfen

| Motor | Umgebung laut Hersteller | Grund |
|---|---|---|
| [Phytron ZSH 57/3](https://www.phytron.eu/fileadmin/user_upload/produkte/motoren_aktuatoren/pdf/ds-zsh-en.pdf) | −30 bis +50 °C, **auf Bestellung +80 °C** | nur 1,25 Nm, Welle 5 mm, Geber höchstens 500 Striche; Bremse und Geber lieferbar, Preis nur auf Anfrage |
| [Yaskawa SGM7J-02A](https://idom.ru/wp-content/uploads/Yaskawa-sgm7-200v-cat-EN.pdf) (Servo) | 0 bis 40 °C, **bis 60 °C mit Minderung** | 230-V-Antrieb, Welle 14 mm, eigene Regler: neue Konstruktion und neuer Schrankaufbau |
| [Leadshine CS-M22323B](https://atbautomation.eu/uploads/CS-M_closed_loop_stappenmotoren.pdf) | −10 bis +50 °C | gleiche Grenze wie heute (2,3 Nm mit Bremse) |
| [igus MOT-AN-S NEMA 23](https://docs.rs-online.com/17c8/0900766b81643255.pdf) | −10 bis +50 °C | gleiche Grenze |
| [Nanotec SCB6018](https://nanotec.com/fileadmin/files/Datenblaetter/Schrittmotoren/SCB6018/SCB6018L4204-B.pdf) | −20 bis +50 °C | gleiche Grenze |
| [Applied Motion HT23-601](https://s3.amazonaws.com/applied-motion-dev/HT23-601.pdf) | −20 bis +50 °C | gleiche Grenze |
| [Same Sky NEMA23-AMT112S](https://www.mouser.com/datasheet/2/670/nema23-amt112s-1375029.pdf) | −20 bis +50 °C | gleiche Grenze |
| [Novanta LMD57](https://novanta.com/robotics-automation/wp-content/uploads/sites/3/2015/04/LMDxE57-85C.pdf) | −20 bis +50 °C | gleiche Grenze, keine Bremse gefunden |
| [Beckhoff AS2023](https://download.beckhoff.com/download/document/motion/as2000_ba_de.pdf) | −10 bis +40 °C, bis 50 °C mit Minderung | zu niedrig, ohne Bremse |
| [B&R 80MPF5.500](https://www.br-automation.com/en/products/80mpf5500d114-01/) | −20 bis +40 °C | zu niedrig |
| [STXI stepIM 23](https://stxim.com/wp-content/uploads/2024/01/stepIM_Datasheet_Rev_5.8a-stxim.pdf) | 0 bis 40 °C | zu niedrig |
| [Applied Motion J0200](https://s3.amazonaws.com/applied-motion-dev/J0200-351-4-000.pdf) (Servo) | 0 bis 40 °C | zu niedrig |
| [StepperOnline High Temp, Klasse H](https://www.omc-stepperonline.com/nema-23-high-temp-stepper-motor-1-85nm-256-9oz-in-insulation-class-h-180c.html) | keine Angabe zur Umgebung | nur die Wicklung ist für 180 °C belegt, weder Geber noch Bremse |
