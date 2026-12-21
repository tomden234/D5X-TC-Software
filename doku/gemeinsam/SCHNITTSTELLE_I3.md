# Schnittstelle I3: G-Code-Dialekt fürs Kippen (Version 0.1, festgelegt von Claude am 2026-12-02)

Verbindlich für AP8 (Slicer erzeugt), AP9 (Firmware liest), AP10 (dynamisches Kippen) und die Simulation im Digital Twin (DT1/DT2). Änderungen nur über einen "Schnittstellenwunsch" in `ERGEBNIS.md`, Entscheidung durch Tom nach Absprache mit Claude.

Grundlage: Toms Entscheidungen R1-F10 (Slicer gibt Maschinenposen aus), R1-F9 (Bett nimmt den Hauptwinkel, Kopf den Rest), R1-F13 (Firmware-Kinematik als C-Modul), R1-F14 (direkt dynamisch), DT1-F1 (Bettwinkel A und B um X und Y), R1-F1 (Kalico-Fork), DT1-F9 (CAD-Soll für die Kopfneigung).

## 1. Koordinaten
- `X Y Z` sind die Position der Düsenspitze (TCP) im **Maschinen-Weltkoordinatensystem** (Ursprung wie in `d5x_machine.json`, I1), **nicht** im Bettsystem. Der Slicer hat die RTCP-Kompensation der parasitären Bettverschiebung (bis 28 mm) bereits eingerechnet, die Firmware nutzt die Werte unverändert als TCP-Soll.
- `A` = Bettwinkel um die X-Achse, `B` = Bettwinkel um die Y-Achse, beide in Grad, Reihenfolge a um X, dann b um Y (wie im Twin). Grenzen aus I1 (Annahme ±30°), Betrag der Gesamtneigung ≤ 30°.
- `P` = Kopfneigung (Winkel der Düsenachse zur Senkrechten, Grad, ≥ 0), `Q` = Azimut der Neigungsrichtung (Grad, 0 = +X, gegen den Uhrzeigersinn). Grenzen je Position aus der Erreichbarkeitskarte des Twins (CAD-Soll: ca. 35° Mitte bis 0° Rand), konservativ mit Gelenkkegeln Kopf 55° und Wagen 40°.
- `E`, `F`, Temperaturen und alle übrigen Wörter wie in Klipper/Orca. `F` ist die Geschwindigkeit der Düsenspitze **relativ zum Bett** (mm/s × 60). Die Firmware begrenzt zusätzlich nach Gelenk- und Spindelgrenzen und darf nur verlangsamen, nie beschleunigen.

## 2. Befehle
| Befehl | Bedeutung |
| --- | --- |
| `D5X_TILT ON` / `D5X_TILT OFF` | Kippmodus ein/aus. Aus: A=B=P=0 wird angefahren (Bett und Kopf gehen in 0°), alle Winkelwörter werden ignoriert. Standard nach `PRINT_START` ist aus. |
| `G0`/`G1 X.. Y.. Z.. [A.. B.. P.. Q..] [E..] [F..]` | Lineare Bewegung der Pose. Fehlende Winkelwörter behalten ihren letzten Wert. Winkel und Position werden **zeitsynchron interpoliert** (alle Größen erreichen das Ziel gleichzeitig), das ist das dynamische Kippen (AP10). |
| `D5X_PARK_BED` | Bett in Parkpose (0°, Z sicher), Kopf 0°, für Werkzeugwechsel (R1-F8) und Prime-Station. Wird vor jedem `T0`…`T7` ausgeführt. |
| `D5X_POSE_CHECK X.. Y.. Z.. A.. B.. P.. Q..` | Prüft eine Pose gegen Grenzen und Kollisionshüllen, antwortet `ok` oder einen Fehlercode (Codes aus DT1). Nur für Slicer-Vorschau und Tests, bewegt nichts. |

Werkzeugwechsel bleiben `T0` bis `T7` (AP1-F9). Prime-Station statt Prime-Tower (R1-F3), Positionen per Anteach (ANTWORTEN.md).

## 3. Sicherheitsregeln (Firmware, AP9)
1. Jede Zielpose wird vor der Bewegung auf Gelenk-, Spindel-, Kegel- und Kollisionsgrenzen geprüft (Mindestabstand 2 mm, DT1-F6). Verletzung: Druck pausieren, Fehler, kein Teilfahren.
2. Beim Start (`D5X_TILT ON`) und bei Pause/Not-Aus: Kippmotoren halten (C7/C8), Bett kehrt nur auf Befehl in die Parkpose zurück.
3. Trockenlauf-Modus: `D5X_DRY_RUN=1` führt alles aus, ohne Heizung und ohne Extrusion.
4. Der Slicer erzeugt nie Posen, die der Twin als `unreachable` oder `collision` meldet; im Zweifel fällt er auf 0° (normaler Support) zurück.

## 4. Beispiel
```gcode
D5X_TILT ON
G1 X10.0 Y-4.2 Z31.5 A12.0 B-3.5 P18.0 Q40.0 E0.8 F1800
G1 X12.0 Y-4.0 Z31.7 A12.5 B-3.5 P17.0 Q42.0 E0.9
D5X_TILT OFF
```

## 5. Offene Punkte für AP8/AP9 (Annahmen im jeweiligen ERGEBNIS festhalten)
- Genaue Einheitenkonvention des Azimuts Q gegenüber einer I/J/K-Achse (DT1 hatte I J K vorgeschlagen): hier bewusst als P/Q, die Umrechnung steht im Twin.
- Beschleunigungsgrenzen für gekoppelte Winkelbewegungen: aus DT2 (Dynamik) übernehmen.
- Ob die Firmware später auch Bettkoordinaten statt Weltkoordinaten annimmt (Firmware-RTCP, R1-F10 Option B): späteres Upgrade, würde Version 0.2.
