# Fehlererkennung auf CAD V25 (01./02.01.2027)

**Alles Simulation:** gerechnete Kamerabilder aus dem Twin, keine echte Kamera, kein Druck am Gerät.
Stand: `twin` mit den korrigierten V25-Kameraplätzen, K2 + K3. Aktiv nur mit `D5X_SOLLBILD=1`.

## Vorher

Mit den korrigierten Kameraplätzen meldete die Düsenprüfung in fast jedem guten Druck einen Klumpen.
Die Düse ist im V25-Bild sehr schlank, die Prüfung verglich deshalb vor allem den Hintergrund.

## Geändert

- Düsenprüfung lernt aus den ersten Bildern, welche Bildpunkte wirklich Metall sind, und wertet die unteren 150.
- Schmale hochstehende Ecke zählt, wenn sie in 6 Bildern der flachen Kamera zu sehen ist.
- Gitterprüfung strenger (0,3 auf 0,5): ein beiges Teil auf beiger Platte gilt nicht mehr als fehlend.
- Verrauschtes Bild gilt als blind: der Wächter warnt und pausiert (vorher keine Reaktion).

## Endmessung (Drucke 54001–54025, danach nichts mehr geändert)

| Fehler | erkannt |
|---|---|
| Kamera steht, verdeckt, verrauscht, ohne Licht | 100 von 100 |
| erste Schicht haftet nicht | 25 von 25 |
| Klumpen an der Düse | 25 von 25 |
| Teil löst sich | 25 von 25 |
| Spaghetti | 25 von 25 |
| kein Material | 24 von 25 |
| Schichten versetzt | 24 von 25 |
| Ecke steht hoch | 17 von 25 |
| Fadenziehen | 17 von 25 |
| **Zusammen** | **282 von 300 (94 %)**, Druckfehler allein 182 von 200 (91 %) |

Fehlalarme: 0 in 25 (54001–54025) und 1 in 100 (55001–55100), zusammen **1 in 125**.
Bei 1 in 125 liegt die wahre Quote mit 95 % Sicherheit unter rund 4 von 100.

## Offen

- Fadenziehen: mit mehreren Teilen 17 von 17, mit nur einem Teil 0 von 8 (vermutlich liegen die Fäden im Teil).
- Ecke hoch: mit mehreren Teilen 14 von 17, mit einem Teil 3 von 8.
- Testteile liegen höchstens 150 mm von der Mitte; der Bettrand, den K2 nicht sieht, ist nicht gemessen.
- K1 als dritte Kamera probiert: meldete sofort Fehlalarme, nicht übernommen.

Zum Einstellen verbraucht: 50001, 51001–51030, 52001–52025, 53001–53008.
