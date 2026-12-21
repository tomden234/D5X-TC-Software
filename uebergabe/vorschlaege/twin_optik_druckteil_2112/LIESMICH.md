Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Twin: Druckteil so schön wie das Druckermodell – Vorschläge A/B/C (21.12.2026)

Toms Wunsch (Issue 43, 14:19/14:24): Das gedruckte Teil soll so gut aussehen wie das Druckermodell, als festes,
gecachtes Objekt, an das nur angehängt wird. Ursache erklären, messen, 3 Vorschläge, **gebaut wird erst nach deiner Wahl**.

## Ursache in einfachen Worten
1. **Jede Bahn ist ein flacher Quader**, immer 0,46 × 0,22 mm, egal ob 0,25er oder 1,0er Düse. Licht fällt schief
   (Schattierung oben/unten ungleich), dadurch wirken Flächen wie Streifenmuster und nicht wie ein Körper.
2. **Während die Kamera fährt** („Kopf“, „Auto“ beim Werkzeugwechsel) wurde eine Grobkopie gezeichnet, die bis zu 573 Bahnen
   zu einer Geraden zusammenzog. Das ist mit **PR #50** behoben (formtreue Kopie, ≤ 0,05 mm, einmal je Druck gebaut).
   Diese Kopie ist das **„feste, gecachte Objekt“**: einmal aufgebaut (MAJORASMASK 1,45 Mio. Bahnen → 223 512 Zeilen in
   0,21 s), neue Bahnen werden nur angehängt. A, B und C bauen alle darauf auf.

## Die drei Vorschläge (Prototyp läuft, Schalter `?optik=a|b|c`, Standard unverändert)
| | Was sich ändert | Dreiecke je Bahn | Aufwand fertig machen |
|---|---|---|---|
| **A** | Bahnbreite = 1,05 × Düse (0,26 / 0,53 / 1,05 mm), Höhe = gemessene Schichthöhe, gleichmäßiges Licht mit flacher Rille zwischen Bahnen | 6 (wie heute) | ca. 1 h |
| **B** | wie A, Bahn rund (Halbkreis-Querschnitt) mit leichtem Glanz, wirkt wie gedrucktes Filament | 12 | ca. 1,5 h |
| **C** | wie B, dazu leichte Farbschwankung je Schicht, dunklere Fugen (Umgebungsverdeckung), helle Kanten | 12 | ca. 2 h |

Bilder gleiche Stelle, gleiche Kamera, Druck angehalten (MAJORASMASK-artig, `maske_gcode.py`):
- `uebersicht_nah.png` (heute / A / B / C, nah), `uebersicht_halb.png` (halbnah), Einzelbilder `*_nah.png`.

![nah](uebersicht_nah.png)

## Messung (Cloud, Chrome ohne Grafikkarte; Toms Laptop nur 100-W-Netzteil, dort nicht gemessen)
| | heute | A | B | C |
|---|---|---|---|---|
| Kamera steht (p50) | 16,7 ms | 16,7 ms | 16,7 ms | 16,7 ms |
| Kamera steht, Maximum nach Ansichtswechsel | 33 ms | 33 ms | 483 ms | 483 ms |
| Kamera gleitet (p50) | 167 ms (6,5/s)* | 300 ms (3,5/s) | 417 ms (3,0/s) | 400 ms (3,0/s) |

\* „heute“ gleitet mit der alten Sehnen-Kopie, also mit den falschen Geraden.
Mit Grafikkarte nicht gemessen; dort erwarte ich alle drei flüssig, das ist eine Annahme.

![Bildzeiten](bildzeiten_abc.png)

## Empfehlung
**A als Standard.** Es behebt die Ursache (Breite je Düse, gleichmäßiges Licht) ohne mehr Dreiecke. B/C sind nah etwas
plastischer, im normalen Abstand kaum zu unterscheiden und kosten ohne Grafikkarte beim Gleiten noch einmal ein Drittel.
Mit Grafikkarte könnte B zusätzlich als Einstellung „Darstellung: schön“ kommen.

Antwort bitte im Issue 43: **A / B / C / A + B als Einstellung / nicht relevant / später merken**.

Dateien: `messung.json` (Rohwerte), `optik_abc.py` (Messung + Bilder), `prototyp_phantom_view.diff` (Prototyp auf twin bba2021).
