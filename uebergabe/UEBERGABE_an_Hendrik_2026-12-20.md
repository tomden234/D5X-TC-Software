# Übergabe an Hendrik, 20.12.2026

**Alle Fragen gehen an Tom.** Nicht raten.

**Alles in dieser Übergabe mit dem Modell Fable auf niedriger Stufe (low) machen.**

Tom hat am 20.12. am PC getestet. Ergebnis: Handy-App und Twin sind so nicht benutzbar, Slicer mit Mängeln.
**Abgegeben wird erst, wenn Performance und die Punkte unten stimmen.**

## 0. Getesteter Stand
| Teil | Stand |
|---|---|
| Slicer | PR 12 (`hendrik/slicer-uebergabe-1912`), neu gebaut |
| Handy-App, ACE | PR 8 (`hendrik/arbeitsstand-uebergabe-1912`) |
| Twin | Zweig `twin` (mit PR 6) |
| Klipper-Sim (Toms VM) | Zweig `klipper` (mit PR 7), Dateien per ssh kopiert, cffi 1.17.1, Turm-Bremsen aus (siehe 5) |
| Sollbild | PR 10, nur im Sollbild-Arbeitsordner, nicht im laufenden Twin |

PR 8, 9, 10, 12 sind noch offen (nicht gemergt).

## 1. Performance (Muss)
- Slicer **und** Twin (und alles andere) **mindestens 100-mal** flüssiger bzw. schneller. Tom: momentan katastrophal, so nicht auslieferbar.
- Vorher messen, nachher messen, je Vorgang (z. B. Bildrate Twin, Reiterwechsel, Laden, Slicen, Reaktion auf Pause) und Tom beides mit Faktor nennen.
- Messen auf Toms Laptop bzw. vergleichbar, nicht nur auf einem schnellen PC mit Grafikkarte.
- Wenn 100x bei einem Vorgang nicht geht: Tom mit Messwerten fragen.

## 2. Slicer
Bild: ![Seitenleiste](bilder/2026-12-20_slicer_seitenleiste.png)

1. Seitenansicht lässt sich nicht sauber auf- und zuziehen und passt sich nicht an. Sieht schlecht aus. (Im Bild ist der rechte Knopf abgeschnitten.) War schon gemeldet, in PR 12 nicht gelöst.
2. Klick auf eine 0,5er oder 1,0er Düse: unten wechselt das Profil nicht. (Im Bild: T0 0,25 gewählt, Profil "0.25mm Standard 0.5 nozzle".)
3. **Für jede Düse ein eigenes Profil.** War schon gemeldet. Tom möchte dazu mehrere Ideen/Vorschläge sehen.
4. 1,0er Düse: es wird mit 0,25 gedruckt, weil immer der Standard der 0,5er Düse genommen wird. Muss behoben werden.
5. Einstellungen wie "farbig anzeigen: aus" sollen nach dem Neustart so bleiben.
6. Standardfarbe überall nicht mehr das Blau, sondern Weiß (Tom: "vielleicht Weiß", sonst Schwarz).
7. In Ordnung: T9 auf das Objekt ziehen, Slicen (ging recht schnell).

## 3. Twin
1. Ruckelt extrem.
2. Pause: erst passiert gar nichts (noch in den Vorbereitungen), die Pause kommt viel zu spät. Sie muss auch dort sofort wirken.
3. Tempo 1/5/20/50 lässt sich nicht anklicken (erst viel später). War schon gemeldet.
4. "Weiter" geht nicht.
5. Danach komplett aufgehängt, nichts mehr bedienbar.
6. "Aufheizen überspringen" tut nichts.
7. Die Zeitleiste unten (hin und her springen) ist weg.
8. Seitenleiste (Druckauftrag, Wiedergabe, Werkzeuge) scrollt nur um wenige mm. Alles soll ohne Scrollen auf eine Seite passen (etwas kleiner).
9. Kopf verfolgen: die Ansicht gerät in die Träger. (Auf dem alten Stand beobachtet, auf dem neuen noch nicht ausdrücklich nachgetestet.)

## 4. Handy-App
1. Zeigt "Kein Druck aktiv, 0 %", obwohl ein Druck läuft. Wirkt verbunden, es passiert aber nichts.
2. Zeigt "Kein Werkzeug am Kopf", obwohl das falsch ist.

Hinweis (Claude auf Toms PC): Die getestete Seite lief über den **Phantom-Drucker** (`127.0.0.1:7135/dtc/`), der Slicer druckt aber in den Twin/die Klipper-VM. Das ist wahrscheinlich die Ursache, nicht geprüft. Sorge dafür, dass Tom die App am PC ohne Handgriffe mit demselben Drucker testet wie Slicer und Twin, und prüfe sie dort.

## 5. Klipper: Turm-Bremsen laden nicht
`config/d5x/d5x_bremse.cfg` (Zweig `klipper`): Klipper startet nicht mit
`G-Code macro rename of different types ('G28' vs '_DX_BASE_G28')`.
In Toms VM ist das Include in `printer_v15.cfg` auskommentiert. Außerdem fehlen in der Sim-Konfiguration Pins für `DX_BREMSE_PIN` und `DX_DC_OK_PIN`.

## 6. Toms Antworten
- **Farben beim Import (Issue 11):** Hat ein Modell mehr als 6 Farben, fragt der Slicer: auch auf die kleine (0,25) und die große (1,0) Düse ausweiten, oder drucken nur die sechs 0,5er? Zusätzlich wählbar: unsere voreingestellten Farben oder die Farben des Modells.
- **Handy-App (Issue 11):** Hendriks Patch einbauen, also mit der Fassung aus `8a171bb` zusammenführen.
- **Alte eigene Druckerprofile:** retten (auch in der Druckerliste wählbar).
- **Fehlererkennungs-Serie (ca. 90 h):** zurückgestellt.

## 7. Aus Issue 13 noch offen
Slicer hängt im Oberflächen-Thread (große Modelle, "Werkzeug holen", "Docks tauschen", Spulenprüfung), Theme-Kontrast, fehlende deutsche Texte. Im Bild stehen auch englische Texte in der deutschen Oberfläche ("Filament flow limits the speed", "Add-on: none connected").

## Nachweis
Jeden Punkt in der echten Oberfläche durchklicken, bevor er als erledigt gilt. Je Punkt: erledigt / geht nicht / offen, mit Messwert oder Bildschirmfoto.

## Nachtrag 20.12., nach der ersten Fassung (von Tom)
1. **Twin, Seitenmenü pumpt:** es wird ständig groß, klein, groß, klein. Beheben (gehört zu 3.8).
2. **Ideen und Bilder für den Slicer:** viele Bildvorschläge, wie die Punkte umgesetzt werden können (u. a. Seitenleiste, Profil je Düse, Standardfarbe).
   - Je Punkt **mindestens 3 Vorschläge A, B, C** als Bild, darunter je ein Stichpunkt, was sich ändert (z. B. "Knopf oben links").
   - Alles im Repo ablegen unter `uebergabe/vorschlaege/<punkt>/` (Bilder + kurze `LIESMICH.md`). Tom bekommt sie von seinem Claude als Ankreuzseite; optische Änderungen erst nach Toms Auswahl bauen.
3. **Allgemein:** Noch einmal gründlich überlegen, wie man alles verbessern kann, und die Ideen mit ablegen. Tom: "das läuft alles noch echt schlecht".

## Nachtrag 2: Mindestumfang der Vorschläge (von Tom, ergänzt Nachtrag 1)
1. **Düsen, Düsenwechsel und Profile: mindestens 6 Ideen**, wie man das mit den unterschiedlichen Düsen immer machen kann. **Je Idee 3 Bilder** (A, B, C), also **mindestens 18 Bilder**.
2. **10 allgemeine Verbesserungsideen**, jede mit Bildern. Wo die Idee optisch ist, **je 3 Bilder** (A, B, C), also **bis zu 30 Bilder**.
3. Ablage wie oben unter `uebergabe/vorschlaege/<idee>/`, je Bild ein Stichpunkt.

## Nachtrag 3: Machbarkeitsstudie Filamentweg (von Tom)
**Ziel:** möglichst wenig Filament bzw. Schlauch, das im Bauraum herumschwingt. Keine lang durchhängenden Schläuche.

**Toms Idee:** Ist ein Kopf geparkt, ist sein Filament so weit herangezogen, dass es (mit etwas Spiel) eine fast gerade Linie ist. Holt der Druckkopf das Werkzeug und fährt nach unten, wird nachgegeben, sodass mehr Filament herauskommt. Fährt er wieder hoch, wird das übrige eingezogen.

**Gewünscht:**
- Machbarkeitsstudie: geht das, ja oder nein, und wie.
- Mehrere verschiedene Ideen, nicht nur Toms.
- Den ganzen Filamentweg genau durchrechnen (Längen über den ganzen Bauraum und alle Werkzeuge, Radien, Kräfte, Kollisionen, Geschwindigkeiten). Sehr genau und ordentlich.
- Am Ende die beste überhaupt mögliche Lösung empfehlen, mit Begründung. Tom: es soll "zu 200-300 %" passen.
- Annahmen und nicht Nachprüfbares offen benennen.

**Randbedingung (Entscheidung vom 08.12.):** Die PTFE-Schläuche bleiben, weil INDX eine Führung braucht. Falls eine Idee davon abweicht, das deutlich sagen und Tom fragen.
