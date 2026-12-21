# Studie: Kopf 5 cm höher in seiner Halterung (Issue 17, Toms Klärung 21.12. 9:38)

**Werkzeug-/Düsenbelegung DTC (5X), dauerhaft, Tom 15.12.2026: T0 0,25 mm · T1 0,5 mm · T2 0,5 mm · T3 0,5 mm · T4 leer · T5 Stift · T6 0,5 mm · T7 0,5 mm · T8 0,5 mm · T9 1,0 mm.**

Ersetzt die Studie `kopf_5cm_2026-12-21`, die eine falsche Lesart hatte (dort: Gelenkebene 50 mm höher über der Düse).

**Lesart jetzt:** Gelenkplatte und Arme bleiben, wie sie sind. Der INDX-Kopf wird an der Platte 50 mm höher angeschraubt, das Werkzeug geht mit.
- Damit sitzt die Düse 50 mm näher an der Gelenkebene: 141 statt 191 mm.
- Die Gelenkplatte liegt dann 120 bis 127 mm über der Düse statt 170 bis 177 mm.

Gerechnet mit dem Kinematikmodell der Filamentweg-Studie (`geo.py`, v15/v21: Arme 540, Gelenkkreis 50, ±40, Wagenhub 455 bis 1266 mm). Die Maße des Kopfes kommen aus dem INDX-Referenzmodell im Code-ZIP v21 (`indx_head.brep`, `indx_toold.brep`). Der Umriss der Gelenkplatte ist vereinfacht nach `C7.effector_plate`. Das CAD selbst ist nicht neu gebaut.

## Ergebnis

| | heute (191) | Kopf 15 mm höher | Kopf 50 mm höher |
|---|---|---|---|
| größte Druckhöhe am Rand | 536 mm | 551 mm | **586 mm** (+50) |
| größter Radius auf der ersten Lage (Wagen ≥ 455) | 212 mm | 204 mm | **181 mm**, der Bettrand R 210 und die Zeichengrenze R 200 gehen nicht mehr |
| Docks und Station im Hub | ja | ja | ja (Wagen 868 bis 1201) |
| Luft Arm zu Kopf (Kopf als Quader) | 33 mm | 19 mm | 5,1 mm |
| Kopf-Oberkante zur Gelenkplatte | 17,5 mm darunter | 2,5 mm darunter | **reicht 32,5 mm hinein und durch** |
| vordere Gabelfüße zum Kopfumriss (in Draufsicht) | 0,1 mm | 0,1 mm | **0,1 mm**, der Kopf passt nicht zwischen ihnen durch |
| Platte zum Nachbarwerkzeug beim Andocken (Platte mit Taille) | 3,2 mm | 3,6 mm | 2,0 mm |
| dasselbe, Platte ohne Taille (grob, ungünstig) | 0,1 mm | – | **−14,5 mm (Kollision)** |

Bilder:
- `k1_draufsicht_platte.png`: Gelenkplatte, Kopfumriss, Gabelfüße, Nachbarn im Dock.
- `k2_andocken_seite.png`: beim Andocken, heute und 50 mm höher.
- `k3_verlauf.png`: Luft, Radius und Druckhöhe über der Anhebung 0 bis 50 mm.

## Was das heißt

- **50 mm gehen mit der heutigen Gelenkplatte nicht.** Der Kopf sitzt heute 17,5 mm unter der Platte. Wird er mehr als 17,5 mm höher gesetzt, stößt er von unten an die Platte. Bei 50 mm müsste er 32,5 mm hindurchreichen. Dafür bräuchte die Platte ein Loch in Kopfgröße (77 × 75 mm). Die beiden vorderen Gabelfüße stehen aber in der Draufsicht nur 0,1 mm neben dem Kopfumriss, ein Steg ist nicht möglich.
- **Der erste Layer am Rand geht verloren.** Mit 50 mm muss der Wagen für z 0 am Bettrand auf 410 mm, der Hub beginnt aber bei 455. Ohne längeren Hub nach unten bleibt nur ein Radius von 181 mm.
- **Gewinn:** 50 mm mehr Druckhöhe. Außerdem sitzt die Düse 26 % näher an der Gelenkebene, sodass Kippfehler der Gelenkplatte entsprechend weniger an der Düse ankommen.
- **Unverändert:**
  - Docks: Nur die Wagen fahren 50 mm tiefer.
  - Filamentweg: Der Stummel bleibt zur Düse gleich.
  - Decke: Die Wagen oben bleiben gleich.
  - Kameras: Werkzeug und Düse sehen gleich aus.
  - Arm zu Kopf: Die Luft wird kleiner, bleibt aber über 5 mm (Kopf als Quader gerechnet).

## Was sich für 50 mm ändern müsste

1. **Gelenkplatte als Ring um den Kopf:** Die Gabelfüße müssen nach außen, auf einen Gelenkkreis von etwa 70 statt 50 mm. Das ändert die Kinematik: Klipper-Konfiguration neu, Armwinkel und Docks neu prüfen.
2. **Wagenhub 45 mm weiter nach unten** (455 → 410), damit der Bettrand auf z 0 erreichbar bleibt. Schienen und Endschalter prüfen.
3. **CAD-Prüfung** Arm–Kopf und Platte–Nachbarwerkzeuge mit den echten Körpern (`voll21`, `dock21`).

## Empfehlung

**Höchstens 15 mm ohne Umbau, 50 mm nur mit neuer Gelenkplatte und längerem Hub.**
- 15 mm: Der Kopf bleibt 2,5 mm unter der Platte. Es gibt 15 mm mehr Druckhöhe und 8 % weniger Hebel. Der Rand ist bis R 204 erreichbar, die Zeichengrenze R 200 bleibt sicher. Arm–Kopf 19 mm. Nur die vier Schraublöcher am Kopfhalter wandern 15 mm nach oben.
- 50 mm: lohnt sich nur, wenn die Druckhöhe wirklich gebraucht wird. Dann sind die drei Umbauten oben nötig, mit einem eigenen CAD-Neubau.

## Fragen an Tom

1. Wozu soll der Kopf höher sitzen: mehr Druckhöhe, weniger Hebel an der Düse, oder etwas anderes? **Empfehlung:** Bei Druckhöhe rechne ich die Variante „Ring-Platte + Hub“ als CAD. Bei Hebel reichen 15 mm.
2. Darf der Wagenhub unten auf 410 mm verlängert werden (Schienen, Endschalter, Kammerboden)? **Empfehlung:** erst prüfen, nur nötig für mehr als etwa 15 mm.
3. Darf die Gelenkplatte neu gezeichnet werden (Ring, Gelenkkreis ~70 mm)? **Empfehlung:** nur zusammen mit 1 = Druckhöhe.

## Neu rechnen

```
python kopf5b.py out          # 1 s, braucht numpy und fwstudie/code/geo.py
python bilder5b.py out        # braucht matplotlib
```
