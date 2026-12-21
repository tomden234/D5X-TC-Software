# Übergabe an Hendrik (19.12.2026)

## Für Hendriks Claude: loslegen ohne Toms Laptop
1. Repo: https://github.com/tomden234/D5X-TC-Software (privat, Zugriff gibt Tom). `README.md` auf `main` erklärt die Zweige.
2. Slicer und Twin selbst herunterladen (`git clone -b slicer …`, `git clone -b twin …` nach C:\dev), bauen und testen. Vor Downloads oder Installationen Hendrik um Erlaubnis fragen.
3. Arbeiten auf eigenem Zweig (`hendrik/…`), pushen, Pull Request auf `slicer` / `twin` / `klipper` / `arbeitsstand`. Nicht direkt auf diese Zweige, damit sich nichts überschreibt.

Nicht geprüft: Aufbau auf einem frischen PC. Simulations-VM (nur für Twin/Klipper-Tests): `werkzeuge/vm/ANLEITUNG.md`.

## Gesamtprüfung (Auftrag Tom, mit Fable)
- Wirbelstromsensor (Eddy) und alle anderen Sensoren prüfen: funktioniert jetzt alles?
- Einmal komplett über alles schauen und zu jedem Punkt sagen: **geht nicht / schon erledigt / noch offen**. Ziel: Es kommt so perfekt wie möglich zurück, danach testet Tom und Restfehler werden behoben.
- Was nur in der Simulation geprüft ist, so benennen.

## Nachrichtenweg mit Tom
Über GitHub-Issues in diesem Repo: Labels `an-hendrik`, `an-tom`, `freigabe`, `problem`, `fertig`; bei Antworten `tomden234` zuweisen und erwähnen. Ganzer Prompt: `uebergabe/nachrichtenweg/PROMPT_HENDRIK_Nachrichtenweg.md` (dazu check.ps1, Freigabe-Regel, Einstellungs-Vorschlag im selben Ordner).

**Nachrichten-Automatik: jetzt NICHT einrichten.** Hendrik richtet sie später auf seinem alten Laptop ein, wenn er dir sagt „jetzt einrichten auf meinem alten Laptop“. Das Test-Issue „Prompt gelesen“ und die Fragen an Hendrik (Freigaben aus der Ferne, VM ja/nein) kommen trotzdem gleich am Anfang (Test-Issue nur, wenn `gh` schon da ist).

## Zuerst
- **Twin ist komplett tot** (Punkte 17, 21 unten): referenziert nicht, keine Wiedergabe mit 5/20/50/100x, Aufheizen überspringen geht nicht. Vollständig fixen.
- **Slicer hängt und wirkt fragil** (15, 18).
- **Profil je Düse / Linienbreite** (10, 14, 16).

## Offen aus deiner Rückgabe
- Deine Patches für Twin (6), Sollbild (1), Klipper (5) und Handy-App (5) sind **noch nicht eingespielt**. Sie liegen unter `uebergabe/patches/` (Basis-Commits in `AENDERUNGEN.md`; `git am --keep-cr`, nicht `--3way`).
- Ältere Laptop-Patches: Twin und Sollbild `namen`, `tests-aktuell`, Prüfstand `namen`.
- Entscheidungen Hendrik: welche Stelle bei „Kopf durch feste Teile“; Kippachsen-Karte auch auf „Bewegung“ ausblenden.
- Warten auf Go: Fehlererkennung Serie mit 60 Drucken; 99-%-Nachweis (ca. 90 h, Toms Ja).
- `machine_tool_change_time` 14 s gegen 17,6 s im Twin, nach echtem Wechsel festlegen.
- Prüfstand: Wiederholung bei Zeitüberschreitung. Fehlerkatalog nennt noch `door_open`. E-Plan Plan 2 als Blätter. CAD: -B7/-B8 und W31 entfernen.

## Erledigt
Slicer-Patches 01 bis 09 und `farbwerkzeuge-docks` sind drin und gebaut, Doppeltes-T-Prüfung bestanden (Kommandozeile), Grenzwerte 12 000 mm/s² und 800 mm/s übernommen.

## Stand Slicer
Zweig `slicer`. Neue Objekte auf der 0,5er Düse ist committet, aber noch nicht in Toms Programm gelinkt. Slicer-Tests: 61 bestanden, 5 übersprungen, 2 erwartet rot.

---

# DTC (5X): Toms Test vom 19.12. und offene Punkte

Stand: Branch `codex/dtc-docks-v21`, Commit `f0f34b48a4`.

## Aus Toms Test (noch nicht bearbeitet)

1. **Seitenmenü in „Vorbereiten“:** Beim Verbreitern wird nur der obere Teil breiter, „Qualität / Struktur / Geschwindigkeit / Stützen“ nicht. Beim Verkleinern wird rechts die Hälfte abgeschnitten.
2. **Tempo oben:** nur drei Stufen (Leise, Standard, Sport). Turbo entfernen. „Expert“ bleibt.
3. **Träge:** Ein Wechsel der Reiter (Qualität, Struktur, Geschwindigkeit) dauert etwa 1 s.
4. **Reiter „Vorschau“:** ausgegraut, solange nichts gesliced ist (wie in Bambu Studio).

## Weitere offene Punkte

5. **Mixed-Prozesse:** Die erste Schicht (0,2 mm) liegt über dem Maximum der 0,25er Düse (0,19 mm). Bei „0.20mm Mixed Infill“ gilt das auch für die Wände. Zwei Tests sind dafür als erwartet rot markiert.
6. **Twin:** `d5x_twin/data/d5x_machine.json` steht noch auf 1000 mm/s, der Slicer auf 800.
7. **Kippachsen:** technisch fertig machen, berechnen, wie viel geht, Code dafür schreiben. Im Hintergrund, danach entscheiden, ob es sinnvoll ist. Beide Karten sind ausgeblendet.
8. **Alte eigene Druckerprofile** (z. B. „D5X-TC 0.4 nozzle - Kopieren11“) werden nicht mehr geladen, weil ihr Basisprofil nicht mehr wählbar ist. Die Dateien liegen noch in `%APPDATA%\D5XSlicer\user`.
9. **Patch 02** (Detailerkennung, Spulenprüfung, Tempo-Leiste, Spulenbuch) ist in der Oberfläche noch nicht geprüft.

## Nachtrag 19.12. abends (Import und Slicen)

10. **„Zu geringe Linienbreite“ (Ursache gefunden):** Der Standardprozess „0.25mm Standard 0.5 nozzle“ hat 0,25 mm Schichthöhe. Objekte liegen standardmäßig auf Filament 1, also der 0,25er Düse. Dort ist die Außenwand 100 % = 0,25 mm breit, also nicht breiter als die Schicht. Behelf: Objekt auf Filament 2 (0,5er) legen oder Prozess „0.12mm Standard 0.25 nozzle“ wählen. Offen: Welche Düse und welcher Prozess sollen Standard sein?
11. **Nur die aktuelle Platte lässt sich nicht slicen, „Alle slicen“ geht.** Vermutlich derselbe Fehler; warum „Alle slicen“ durchläuft, ist nicht geprüft.
12. **3MF-Import (MakerWorld, Bambu, Prusa):** Fremdes Druckprofil und fremder Drucker dürfen nicht übernommen werden. Beim Wechsel auf unseren Drucker sollen die Objekte sauber auf ihren Platten bleiben. Die Einstellung `project_load_behaviour` steht auf „ask_when_relevant“; bei leerer Platte lädt der Slicer dann alles.
13. **Farben beim Import:** fragen, ob die Farben der Datei übernommen oder die vorhandenen angewendet werden. Bei mehr Farben als Plätzen umrechnen: die meistbenutzte Farbe auf die größte Düse, die am wenigsten benutzte auf die 0,25er.
    Offen: Tom sprach von 6 Farben, der Drucker hat 8 Köpfe (0,25 / 6 × 0,5 / 1,0).
14. **Düse und Schichthöhe automatisch passend machen (Wunsch Tom):** Passt die Schichthöhe nicht zur Düse, soll die Software selbst anpassen oder eine Änderung vorschlägen. Optionen abwägen und die beste wählen, z. B.: (a) Meldung mit Knopf „auf 0,5er Kopf legen“ oder „Schichthöhe anpassen“ (Vorschlag: a, weil nichts heimlich geändert wird), (b) automatisch ändern mit Hinweis, (c) unpassende Prozesse ausgrauen.
    Teil-Fix: Neue Objekte landen auf Filament 2 (erste 0,5er Düse). Kompiliert, aber noch nicht gelinkt, weil der Slicer offen war.
15. **Slicer stürzt ab / wirkt fragil (Tom):** In den Protokollen vom 19.12. enden alle früheren Sitzungen sauber, ein neuer Absturzbericht oder Dump ist nicht da (letzter Dump: 16.12., Testbuild von Codex). Mehrere Beendigungen am Abend kamen von Claude beim Reparieren und Neubauen (u. a. 21:35). Beim nächsten Mal Uhrzeit und letzten Klick notieren.

## Nachtrag 19.12., 21:50 Uhr (nur dokumentiert, nicht behoben; Tom will, dass Hendrik und sein Claude das übernehmen)

16. **Profil je Düse (Ursache der Linienbreiten-Meldung, von Tom beobachtet):** Auch mit anderer Düse wird das 0,25er Standardprozessprofil genommen. Gewünscht: je Düse passendes Profil, entweder Nachfrage, Auswahl per Klick auf die Düse, oder gespeicherte Zuordnung, in den Einstellungen änderbar. Zusammen mit Punkt 14 lösen.
17. **Twin ruckelt stark und bleibt stehen (Tom):** ca. 5 bis 10 Bewegungen pro Sekunde, dann keine Bewegung mehr. Twin und Slicer ansehen. Beobachtet: Druck „Rocket Engine“ stand mit Status printing bei 2,6 %, Bett 24 °C bei Soll 55 °C und Leistung 100 % (M190 wartet; Temperaturmodell der Simulation in deploy/d5x/sim/gpio.c, Ursache nicht geklärt).
    Claude hat den Stand verändert: Simulationsdruck per Not-Aus abgebrochen, Firmware-Neustart, danach „mcu 'octopus': No communication with MCU“. tools\sim_neustart.ps1 wurde gestartet und auf Toms Stopp abgebrochen; Zustand danach nicht geprüft.
18. **Slicer hängt teilweise (Tom).** Nicht untersucht.
19. **Prüfweg für Hendrik klären:** Kann er Slicer und Twin auf seinem Rechner installieren und dort testen, oder nur im Code prüfen? Offen.
20. **GitHub:** Tom wünscht Zugriff für Hendrik auf ein einziges, aktuelles Software-Repo und eine Absprache, damit nicht gleichzeitig gepusht wird (Vorschlag: Hendrik arbeitet auf eigenem Branch mit Pull Request). Repo noch nicht zusammengeführt.

21. **Twin komplett tot (Tom, 21:55), bitte vollständig fixen:** referenziert nicht, man sieht nichts, Wiedergabe 5/20/50/100x geht nicht, Aufheizen überspringen geht nicht; nur „T9 im Kopf“ stimmt. (Siehe Punkt 17: Claude hatte vorher an der Simulation eingegriffen.) Außerdem fährt die Darstellung beim Kopf-Verfolgen teils mitten durch eine Strebe.
22. **Wunsch Twin:** Beim Kopf-Verfolgen Streben, die die Sicht auf den Kopf verdecken, kurz ausblenden.
