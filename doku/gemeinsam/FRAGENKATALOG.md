# Fragenkatalog D5X-TC Slicer (vollständig)

So beantworten: Kreuz an (`[x]`) oder schreib nur die Kürzel, z. B. "A1 b, A2 a+c, A3 Sonstiges: ...". Mehrfachwahl ist erlaubt, wo "mehrere" steht. "Entscheide du" ist immer eine gültige Antwort; ich wähle dann die mit ★ markierte Empfehlung. Ziel: Die Umsetzungs-KIs müssen keine einzige Frage mehr stellen.

---

## A. Zeit, Ziele, Umfang

**A1. Wann soll der Slicer erstmals nutzbar sein (Basisversion: Profil, Anbindung, Farbe)?**
- [ ] a) ca. 6 Monate
- [ ] b) ca. 9 Monate ★
- [ ] c) ca. 12 Monate
- [ ] d) Sonstiges: ___

**A2. Bis zur Abgabe (ca. 1,5 bis 2 Jahre) soll dynamisches Kippen**
- [ ] a) Pflicht, mit echtem Testdruck ★
- [ ] b) nur in der Simulation (Digital Twin) Pflicht, Druck wenn möglich
- [ ] c) Wunsch, kann entfallen
- [ ] d) Sonstiges: ___

**A3. Reihenfolge der Schwerpunkte (ankreuzen, was zuerst kommt; 1 = zuerst)**
- [ ] Digital Twin ___
- [ ] Slicer-Grundgerüst (Fork, Profil, Anbindung) ___
- [ ] Farbwerkzeuge ___
- [ ] KI-Teileerkennung ___
- [ ] Kippen/5-Achs ___
- [ ] Design ___
(Mein Vorschlag ★: Digital Twin und Fork-Grundgerüst parallel, dann Kippen-Analyse, dann Farbe, dann KI-Erkennung, Design laufend.)

**A4. Soll alles Open Source sein, auch der Digital Twin und die Klipper-Erweiterungen?**
- [ ] a) alles offen ★
- [ ] b) nur Slicer offen, Rest später entscheiden
- [ ] c) Sonstiges: ___

**A5. Welche Lizenz für eigenen Code (AGPL-3.0 ist wegen Orca für den Slicer vorgegeben)?**
- [ ] a) auch AGPL-3.0 überall ★
- [ ] b) MIT/Apache für eigenständige Teile (Digital Twin, Klipper-Modul)
- [ ] c) Sonstiges: ___

**A6. Wie wichtig ist Orca-Updates einspielen können?**
- [ ] a) sehr, regelmäßig mitziehen ★
- [ ] b) gelegentlich (1 bis 2 Mal pro Jahr)
- [ ] c) gar nicht, Fork lebt eigenständig
- [ ] d) Sonstiges: ___

**A7. Wer ist die Zielgruppe?**
- [ ] a) nur Hendrik und Tom
- [ ] b) auch Mitschüler/Lehrer
- [ ] c) alle (Open-Source-Community) ★
- [ ] d) Sonstiges: ___

---

## B. Hardware: Kippbett und Kopf

**B1. Bett-Bewegung (mehrere):**
- [ ] a) Kippen um eine Achse (±30°)
- [ ] b) Kippen um zwei Achsen
- [ ] c) zusätzlich Drehen um die Bettmitte (C-Achse, unbegrenzt)
- [ ] d) Sonstiges: ___

**B2. Lage der Kippachse:**
- [ ] a) durch die Bettmitte
- [ ] b) unterhalb des Betts (Abstand ___ mm)
- [ ] c) Sonstiges: ___ (oder: steht in der CAD-Datei)

**B3. Kopf kippen: Meine Annahme ist Bett ±30°, Kopf ±15°, zusammen 90° Gesamtspanne. Stimmt das?**
- [ ] a) ja
- [ ] b) Bett ±30°, Kopf ±15°, die Gesamtspanne meinte ich anders: ___
- [ ] c) Kopf kippt nicht, nur das Bett
- [ ] d) Sonstiges: ___

**B4. Wie kippt der Kopf (wenn B3 nicht c)?**
- [ ] a) Effektor des Delta kippt (Arme bleiben)
- [ ] b) Kopf kippt auf dem Effektor (zusätzlicher Antrieb)
- [ ] c) noch offen, Entscheidung durch Simulation
- [ ] d) Sonstiges: ___

**B5. Antriebe für Kippachsen (Stückliste kommt):**
- [ ] a) Schrittmotor mit Getriebe/Riemen
- [ ] b) Schrittmotor direkt
- [ ] c) Servo/BLDC
- [ ] d) noch offen
- [ ] e) Sonstiges: ___

**B6. Stückliste mit Motoren und Maßen: wo liegt sie, in welchem Format?**
- [ ] a) im Projektordner (Pfad: ___)
- [ ] b) liefere ich nach
- [ ] c) Sonstiges: ___

**B7. CAD-Daten: Format und Ort (mehrere):**
- [ ] a) STEP
- [ ] b) Fusion 360 (f3d)
- [ ] c) SolidWorks
- [ ] d) STL-Netze
- [ ] e) Ort: ___ (Standard: `C:\Users\tomde\Nextcloud\Projektarbeit`)

**B8. Wie genau kann das Bett positioniert werden (Auflösung/Genauigkeit der Kippachse)?**
- [ ] a) bekannt: ___°
- [ ] b) weiß nicht, KI soll aus Motor und Übersetzung ausrechnen ★

**B9. Gewicht von Bett plus Teil, das gekippt wird (maximal):**
- [ ] a) ___ kg
- [ ] b) weiß nicht, aus Stückliste berechnen ★

**B10. Beheiztes Bett kippt mit Kabeln: Wie werden Heizung und Sensoren geführt (Schleppkette, Spirale, Schleifring)?**
- [ ] a) Schleppkette/Kabelführung, Kippen mechanisch begrenzt
- [ ] b) Schleifring
- [ ] c) noch offen
- [ ] d) Sonstiges: ___

**B11. Bett-Nivellierung: Welcher Sensor, und muss er bei gekipptem Bett arbeiten?**
- [ ] a) Sonde am Kopf (Probe), nur bei 0°
- [ ] b) Sonde auch bei gekipptem Bett
- [ ] c) noch offen
- [ ] d) Sonstiges: ___

**B12. Tool-Wechsler: INDX am Kopf, wie viele Werkzeuge im Magazin, wo liegt das Magazin?**
- [ ] a) 8 Werkzeuge, Magazin fest am Rahmen (Position: ___)
- [ ] b) 8 Werkzeuge, Magazin am Kopf (INDX-Prinzip)
- [ ] c) Sonstiges: ___

**B13. Bondtech-INDX-Eigenheiten: Reinigung/Laden beim Wechsel, Prime-Tower nötig?**
- [ ] a) ja, Prime-Tower wie bei Bambu/Orca üblich
- [ ] b) nein, INDX braucht anderes Verfahren: ___
- [ ] c) weiß nicht, KI soll Bondtech-Doku auswerten ★

---

## C. Klipper und Steuerung

**C1. Rechner am Drucker:**
- [ ] a) Raspberry Pi 5
- [ ] b) Mini-PC (z. B. Beelink EQ14)
- [ ] c) noch offen, KI soll Empfehlung geben ★
- [ ] d) Sonstiges: ___

**C2. Klipper-Variante:**
- [ ] a) Klipper Mainline
- [ ] b) Kalico (Danger-Klipper-Nachfolger)
- [ ] c) eigener Fork
- [ ] d) KI soll vergleichen und empfehlen ★

**C3. Wie soll die Kippachse in Klipper laufen?**
- [ ] a) als Zusatzachse mit Python-Koordinatentransformation (Empfehlung der Studie) ★
- [ ] b) eigene Kinematik in C (aufwendiger, schnellere Bewegung)
- [ ] c) KI soll beides prototypen und messen
- [ ] d) Sonstiges: ___

**C4. Controller-Board:**
- [ ] a) Bondtech-Board als Hauptcontroller (nur dieses)
- [ ] b) Bondtech-Board plus zusätzliches Board für Kippachsen
- [ ] c) noch offen
- [ ] d) Sonstiges: ___

**C5. Frontend am Drucker:**
- [ ] a) Mainsail
- [ ] b) Fluidd
- [ ] c) keins, nur Slicer-Oberfläche ★
- [ ] d) beides parallel möglich

**C6. Kameras und Obico:**
- [ ] a) Obico selbst gehostet
- [ ] b) Obico Cloud
- [ ] c) noch offen
- [ ] d) Sonstiges: ___

**C7. Sicherheit: Was soll bei Fehler passieren (mehrere)?**
- [ ] a) Not-Aus in der Slicer-Oberfläche
- [ ] b) automatisches Anhalten bei Obico-Alarm
- [ ] c) Bett bei Fehler in sichere Lage (0°) fahren
- [ ] d) Kollisionssperre in der Firmware (zusätzlich zur Slicer-Prüfung) ★
- [ ] e) Sonstiges: ___

**C8. Motoren der Kippachse: Stromlos im Notfall halten oder freigeben (Teil kann kippen)?**
- [ ] a) halten
- [ ] b) freigeben
- [ ] c) offen, KI soll Risiko bewerten

---

## D. Slicer-Plattform

**D1. Betriebssysteme für den Slicer (mehrere):**
- [ ] a) Windows ★
- [ ] b) Linux
- [ ] c) macOS
- [ ] d) Sonstiges: ___

**D2. Eigener Name für den Slicer:**
- [ ] a) Vorschlag von dir (KI soll 5 Namen liefern)
- [ ] b) Name: ___
- [ ] c) Platzhalter "D5XSlicer", später entscheiden

**D3. Sprache der Oberfläche (mehrere):**
- [ ] a) Deutsch
- [ ] b) Englisch ★
- [ ] c) Sonstiges: ___

**D4. Wo liegt der Quellcode?**
- [ ] a) GitHub-Konto von Tom (tomden234), privat bis Veröffentlichung
- [ ] b) GitHub-Organisation (Name: ___)
- [ ] c) GitLab/Forgejo/lokal
- [ ] d) Sonstiges: ___

**D5. Basis-Version von Orca:**
- [ ] a) aktuelle stabile Version beim Start ★
- [ ] b) neueste Vorabversion
- [ ] c) bestimmte Version: ___

**D6. Wie lange darf ein Windows-Build dauern und wie viel Platz braucht der Entwicklerrechner (Laptop)?**
- [ ] a) Platz frei: ___ GB, RAM: ___ GB
- [ ] b) weiß nicht, KI soll Bedarf prüfen und mir sagen

**D7. Entwickelt wird auf:**
- [ ] a) deinem Laptop
- [ ] b) Cloud-Rechner/Container der KIs
- [ ] c) beides
- [ ] d) Sonstiges: ___

**D8. Welche KIs bauen (mehrere)?**
- [ ] Claude Code
- [ ] Codex/ChatGPT
- [ ] Gemini
- [ ] Cursor/Copilot
- [ ] Sonstiges: ___

**D9. Rückgabe der Ergebnisse:**
- [ ] a) als Git-Branch mit Pull Request ★
- [ ] b) als Dateien im Ordner `02_ergebnisse/`
- [ ] c) beides

**D10. Wer führt Tests am Laptop/Drucker aus und meldet zurück?**
- [ ] a) Tom
- [ ] b) Tom und Hendrik
- [ ] c) automatisch (CI) wo möglich, Rest Tom ★

---

## E. 5-Achs und dynamisches Kippen

**E1. Welche Druckarten sollen unterstützt werden (mehrere)?**
- [ ] a) Festwinkel: ganzer Druck mit einem Kippwinkel
- [ ] b) Mehrwinkel: Bereiche mit unterschiedlichen Winkeln
- [ ] c) Spiralvase mit kontinuierlich wanderndem Bett
- [ ] d) konforme/gekrümmte Schichten (Schichten folgen der Oberfläche)
- [ ] e) konische Schichten (Kegel-Slicing)
- [ ] f) nicht-planare Deckschichten (glatte Oberfläche)
- [ ] g) Bahnen mit kontinuierlichem Kippen (5-Achs-simultan)
- [ ] h) Sonstiges: ___

**E2. Welche Videos hast du im Kopf? (Links bitte in Sonstiges)**
- [ ] Links: ___
- [ ] ich suche sie später raus
- [ ] KI soll typische Beispiele selbst suchen ★

**E3. Menüpunkt: Wie soll "5 Achsen" gewählt werden?**
- [ ] a) bei "Support" als zusätzliche Option neben Normal/Baum
- [ ] b) eigener Reiter "Kippen/5 Achsen"
- [ ] c) beides
- [ ] d) Sonstiges: ___

**E4. Was passiert bei "nicht machbar" (mehrere)?**
- [ ] a) rotes Banner mit Begründung
- [ ] b) Markierung am Modell, wo es scheitert
- [ ] c) Vorschlag: anderes Verfahren oder Modell drehen
- [ ] d) automatisch auf normale Stützen zurückfallen
- [ ] e) Sonstiges: ___

**E5. Soll der Slicer automatisch den besten Kippwinkel/Bereich wählen oder manuell?**
- [ ] a) automatisch ★
- [ ] b) manuell
- [ ] c) automatischer Vorschlag, manuell änderbar

**E6. Wie wichtig ist Oberflächenqualität gegenüber Druckzeit bei gekippten Drucken?**
- [ ] a) Qualität zuerst ★
- [ ] b) Zeit zuerst
- [ ] c) per Regler einstellbar

**E7. Überhangsgrenze: Welchen Winkel sollen normale (planare) Schichten maximal bekommen, bevor gekippt wird?**
- [ ] a) 45° (konservativ)
- [ ] b) 55°
- [ ] c) 60°
- [ ] d) aus Testdrucken bestimmen ★
- [ ] e) Sonstiges: ___

**E8. Stützmaterial: Soll es trotz Kippen weiter möglich sein (z. B. wasserlöslich) und mit 8 Werkzeugen kombinierbar?**
- [ ] a) ja, immer als Option
- [ ] b) nein, Ziel ist komplett stützfrei
- [ ] c) Sonstiges: ___

**E9. Soll der Slicer die Teile automatisch drehen/orientieren, um Kippen zu vermeiden?**
- [ ] a) ja, als Vorschlag
- [ ] b) nein, nur analysieren
- [ ] c) Sonstiges: ___

**E10. Vorschau: Wie soll Kippen gezeigt werden (mehrere)?**
- [ ] a) 3D-Animation des Betts und Kopfes mit Schichtvorschau ★
- [ ] b) nur Bahnen
- [ ] c) Kollisionsbereiche rot markieren
- [ ] d) Sonstiges: ___

**E11. Referenzprojekte: Eine Recherche-KI soll Open5x, S4 Slicer, RotBot/Slicer4RTN, CurviSlicer, Spycer, PancakeSlicer, MageSlicer, ORNL Slicer 2, Fractal Cortex bewerten (Lizenz, Qualität, Übertragbarkeit).**
- [ ] a) ja, als erstes Paket ★
- [ ] b) nein, nicht nötig
- [ ] c) zusätzlich diese: ___

**E12. Wie sollen Bahnen aus anderen Slicern genutzt werden dürfen?**
- [ ] a) nur Algorithmen nachprogrammieren (Lizenz-sicher) ★
- [ ] b) Code übernehmen, wenn Lizenz passt (AGPL-kompatibel)
- [ ] c) Sonstiges: ___

**E13. Testmodelle (mehrere):**
- [ ] a) Überhang-Treppe (30° bis 90°)
- [ ] b) Minifigur
- [ ] c) Skulptur/organisch
- [ ] d) Vase/Spirale
- [ ] e) funktionale Teile (Halter, Gehäuse)
- [ ] f) Sonstiges: ___

---

## F. Digital Twin

**F1. Womit soll der Digital Twin gebaut werden?**
- [ ] a) Python (Kinematik, PyBullet/MuJoCo-ähnliche Simulation) ★
- [ ] b) Blender-basiert (Visualisierung)
- [ ] c) Browser (three.js, läuft überall)
- [ ] d) Gazebo/ROS
- [ ] e) KI soll vorschlagen

**F2. Wie sollen Twin und Slicer verbunden sein (mehrere)?**
- [ ] a) Twin als eigener Dienst, Slicer fragt per HTTP/JSON (Schnittstelle I1/I5) ★
- [ ] b) Twin direkt im Slicer eingebettet
- [ ] c) Twin liest G-Code nach dem Slicen und prüft nachträglich
- [ ] d) Sonstiges: ___

**F3. Was soll der Twin simulieren (mehrere)?**
- [ ] a) Geometrie und Kollision
- [ ] b) Erreichbarkeit der Delta-Türme
- [ ] c) Motor-Dynamik (Beschleunigung, Drehmoment)
- [ ] d) Schichtaufbau des Drucks (Teil wächst)
- [ ] e) Wärme/Kammer
- [ ] f) Filamentfluss/Extrusion
- [ ] g) Sonstiges: ___

**F4. Soll der Twin später mit dem echten Drucker verbunden werden (Live-Spiegel)?**
- [ ] a) ja
- [ ] b) nein, nur Simulation
- [ ] c) später entscheiden

**F5. Genauigkeit der Geometrie im Twin:**
- [ ] a) vereinfachte Hüllen (schnell, konservativ) ★
- [ ] b) volle CAD-Geometrie
- [ ] c) beides, umschaltbar

**F6. Soll der Twin Parameter aus der Stückliste (Motoren) automatisch ziehen?**
- [ ] a) ja, Stückliste maschinenlesbar (CSV/Excel) pflegen ★
- [ ] b) nein, manuell eintragen

**F7. Was liefert der Twin als Ergebnis (mehrere)?**
- [ ] a) Bericht "machbar/nicht machbar" mit Begründung
- [ ] b) Video/Animation des Drucks
- [ ] c) geschätzte Druckzeit
- [ ] d) Sonstiges: ___

---

## G. Farbe, Segmentierung, Werkzeuge

**G1. Eingabeformate (mehrere):**
- [ ] a) STL
- [ ] b) 3MF (auch mit Farben/Segmenten)
- [ ] c) OBJ mit Textur
- [ ] d) GLB/glTF
- [ ] e) PLY mit Vertexfarben
- [ ] f) STEP
- [ ] g) Sonstiges: ___

**G2. KI-Teileerkennung: Wie soll sie bedient werden?**
- [ ] a) Klick auf das Teil, Slicer markiert es
- [ ] b) Textbefehl ("die Hand")
- [ ] c) automatisch alle Teile vorschlagen, ich wähle
- [ ] d) alle drei
- [ ] e) Sonstiges: ___

**G3. Soll die Erkennung benannte Teile liefern (Hand, Gesicht, Hose) oder nur nummerierte?**
- [ ] a) benannt (wenn möglich)
- [ ] b) nummeriert genügt
- [ ] c) benannt per Textbefehl

**G4. Wo soll die KI-Erkennung laufen?**
- [ ] a) lokal auf deinem Laptop ★
- [ ] b) optional in der Cloud
- [ ] c) Sonstiges: ___

**G5. Laptop: GPU, RAM, Betriebssystem?**
- [ ] GPU: ___
- [ ] RAM: ___ GB
- [ ] OS: ___
- [ ] weiß nicht, KI soll ein Prüfskript liefern

**G6. Farbwerkzeuge (mehrere):**
- [ ] a) Pinsel, Füllen, Smart Fill (Orca-Standard)
- [ ] b) Farbreduktion auf 8 Farben mit Vorschau
- [ ] c) Textur auf Filamentfarben abbilden (Dithering)
- [ ] d) Verläufe
- [ ] e) Farbregionen nach Höhe/Winkel
- [ ] f) Bibliothek mit Filamenten (Hersteller, Farbe, Temperatur)
- [ ] g) Wechselminimierung (Werkzeugreihenfolge optimieren)
- [ ] h) Sonstiges: ___

**G7. Wie wichtig ist Farbtreue gegenüber wenig Abfall/Wechseln?**
- [ ] a) Farbtreue zuerst
- [ ] b) wenig Abfall zuerst
- [ ] c) Regler ★

**G8. Mischen von Farben (zwei Filamente abwechselnd in dünnen Schichten):**
- [ ] a) ja, als Option
- [ ] b) nein

**G9. Filament-Verwaltung:**
- [ ] a) Slicer weiß, was in welchem Werkzeug steckt (manuell eintragen)
- [ ] b) Slicer liest es vom Drucker aus (Klipper/Moonraker)
- [ ] c) beides ★

**G10. Qualitätsanspruch an die Teileerkennung:**
- [ ] a) "gut genug" mit Korrekturpinsel
- [ ] b) so nah an perfekt wie möglich, auch wenn es länger dauert ★
- [ ] c) Sonstiges: ___

---

## H. Anbindung und Alltag

**H1. "Nur draufdrücken": Was soll der Knopf alles tun (mehrere)?**
- [ ] a) slicen
- [ ] b) hochladen
- [ ] c) Vorheizen/Kalibrieren
- [ ] d) Werkzeugbelegung prüfen
- [ ] e) Kollision/Machbarkeit prüfen
- [ ] f) Druck starten
- [ ] g) Sonstiges: ___

**H2. Druckerzentrale im Slicer (mehrere):**
- [ ] a) Live-Status, Temperaturen
- [ ] b) beide Kamerabilder
- [ ] c) Druckverlauf, Statistik
- [ ] d) Filamentverbrauch je Werkzeug
- [ ] e) Obico-Warnungen
- [ ] f) Bettkippung live
- [ ] g) Sonstiges: ___

**H3. Mehrere Drucker unterstützen?**
- [ ] a) nur D5X-TC
- [ ] b) D5X-TC plus andere Klipper-Drucker
- [ ] c) alle Orca-Drucker bleiben erhalten ★

**H4. Wie verbindet sich der Slicer?**
- [ ] a) automatisch im Netzwerk finden (mDNS)
- [ ] b) feste Adresse eintragen
- [ ] c) beides

**H5. Fernzugriff von außen (VPN/Tunnel)?**
- [ ] a) nur im lokalen Netz
- [ ] b) auch von außen
- [ ] c) später

---

## I. Design

**I1. Stil:**
- [ ] a) dunkel
- [ ] b) hell
- [ ] c) beides umschaltbar ★
- [ ] d) Sonstiges: ___

**I2. Farben und Logo:**
- [ ] a) vom D5X-TC-Rendering ableiten (Bilder im Ordner `prusa-sponsoring/`)
- [ ] b) eigene Farben: ___
- [ ] c) KI soll 3 Vorschläge machen ★

**I3. Wie weit soll das Design vom Orca-Original abweichen?**
- [ ] a) nur Farben, Logo, Icons
- [ ] b) plus eigene Startseite und Druckerzentrale
- [ ] c) plus geänderte Menüführung
- [ ] d) komplett neues Layout (aufwendig, Fork-Pflege schwerer)

**I4. Vorbilder (Screenshots/Apps), die dir gefallen:**
- [ ] ___ (Links oder Namen)
- [ ] keine, KI soll Vorschläge machen

**I5. Animationen/3D-Effekte in der Oberfläche?**
- [ ] a) dezent
- [ ] b) keine
- [ ] c) viel

---

## J. Qualität, Dokumentation, Projektvorgaben

**J1. Dokumentation (mehrere):**
- [ ] a) Benutzerhandbuch (Deutsch)
- [ ] b) Entwicklerdoku (Englisch)
- [ ] c) technische Dokumentation für die Technikerarbeit
- [ ] d) Video/Tutorials

**J2. Wie viel Testautomatisierung?**
- [ ] a) alles, was ohne Hardware geht ★
- [ ] b) nur Kernteile
- [ ] c) minimal

**J3. Prüfung durch mich (Claude) bei jedem Ergebnis:**
- [ ] a) ja, bevor es in den Hauptzweig kommt ★
- [ ] b) stichprobenartig

**J4. Projektbericht/Technikerarbeit: Soll ich Teile daraus (Kapitel, Grafiken, Quellenverzeichnis) laufend mitschreiben?**
- [ ] a) ja
- [ ] b) nein
- [ ] c) später

**J5. Budget: Dürfen die KIs kostenpflichtige Dienste/Modelle vorschlagen?**
- [ ] a) nur kostenlose
- [ ] b) auch günstige, wenn nötig
- [ ] c) Sonstiges: ___

**J6. Datenschutz: Dürfen Modelldateien und CAD-Daten an Cloud-KIs gehen?**
- [ ] a) ja
- [ ] b) nur ohne Firmen-/Schul-Daten
- [ ] c) Sonstiges: ___

---

## K. Sonstiges

**K1. Was ist dir sonst wichtig, was ich nicht gefragt habe?**
- ___

**K2. Gibt es etwas, das auf keinen Fall passieren darf?**
- ___
