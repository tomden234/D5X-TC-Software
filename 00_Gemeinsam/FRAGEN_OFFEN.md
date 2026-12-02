# Offene Fragen an Tom (gesammelt von den Arbeits-KIs)

Stand: 2026-12-02, Lauf "Claude Opus 5.5 (Laptop Hendrik)". Jede Frage hat eine Annahme, mit der bis zur Entscheidung weitergearbeitet wird (markiert mit **[Annahme]**). Bitte ankreuzen oder unter "Sonstiges" antworten; Claude überträgt die Antworten danach in `ANTWORTEN.md`.

Format: Nummer · Frage · Optionen · Annahme · betroffene Pakete

## Allgemein / Ablage

**G-F1 · GitHub-Zugang auf Hendriks Laptop.** Auf dem Laptop gibt es keine GitHub-Zugangsdaten und kein `gh`; `git pull/push` für `tomden234/D5X-TC-Software` ging deshalb nicht. Alles liegt im Nextcloud-Ordner, der Orca-Fork lokal unter `C:\dev\D5XSlicer`.
- [ ] Tom pusht die Ergebnisse von seinem Rechner (Befehle stehen in `UEBERGABE_AN_CLAUDE.md`) **[Annahme]**
- [ ] Hendrik bekommt Schreibrechte und meldet sich auf dem Laptop bei GitHub an
- [ ] Sonstiges: ______
Betroffen: alle Pakete

**G-F2 · Projektordner-Pfad.** Prompts nennen `C:\Users\tomde\Nextcloud\Projektarbeit`; auf Hendriks Laptop liegt derselbe Inhalt direkt in `C:\Users\hesch\Nextcloud` (ohne Unterordner `Projektarbeit`). Renderings (`prusa-sponsoring/…`) fehlen dort.
- [ ] Pfade in Prompts allgemein formulieren ("Nextcloud-Projektordner") **[Annahme]**
- [ ] Hendriks Nextcloud so einrichten, dass es auch `Projektarbeit\` heißt
- [ ] Sonstiges: ______
Betroffen: DT1, D1, alle Prompts

**G-F3 · CAD-Erzeugungscode.** Der Python-Code, aus dem das CAD v12 erzeugt wird (`D5X-TC_v12_Code_Stand_0112.zip`, mit `KONZEPT_v12.md`, `UMBAU_v12_0112.md`, `BETT_30GRAD_v12.md`), liegt nur in Hendriks Download-Ordner, nicht in Nextcloud. DT1 hat alle Maße daraus gelesen.
- [ ] Zip nach Nextcloud (neben das CAD) legen **[Annahme: empfohlen]**
- [ ] Nicht nötig
- [ ] Sonstiges: ______
Betroffen: DT1, AP9

## Digital Twin (DT1)

**DT1-F1 · Bettwinkel im G-Code / in den Schnittstellen.** Der Twin rechnet intern mit der Bettnormalen. Nach außen nutzt er vorläufig a (um X) und danach b (um Y).
- [ ] a/b um X/Y wie jetzt **[Annahme]**
- [ ] Azimut + Neigung (Richtung und Betrag)
- [ ] Normale als Vektor (I, J, K)
- [ ] Sonstiges: ______
Betroffen: DT1, AP7, AP8, AP9, I3

**DT1-F2 · Datenblatt der Bettmotoren.** Stückliste: "NEMA 17, 48 mm, mit Federkraftbremse 24 V" ohne Moment/Strom/Bremsmoment.
- [ ] Werte nachtragen: Haltemoment ___ Ncm, Strom ___ A, Induktivität ___ mH, Bremsmoment ___ Ncm
- [ ] Typischer Motor reicht vorerst: 45 Ncm, 1,5 A, 2,8 mH **[Annahme]**
- [ ] Sonstiges: ______
Betroffen: DT1 (Zuladung, Kippgeschwindigkeit), AP9

**DT1-F3 · Treiber und Mikroschritte.**
- [ ] 16 Mikroschritte (mit Interpolation) für Delta und Bett **[Annahme]**
- [ ] 32 / 64 Mikroschritte
- [ ] Treibertyp Bett (Octopus Pro): ______
- [ ] Sonstiges: ______
Betroffen: DT1, AP9

**DT1-F4 · Endlagen der Bettschlitten.** Der Twin begrenzt den Schlittenhub auf −120 … +150,2 mm (Studie für 30°). Lage der Endschalter/Anschläge fehlt.
- [ ] So übernehmen **[Annahme]**
- [ ] Andere Grenzen: ______
- [ ] Sonstiges: ______
Betroffen: DT1, AP9

**DT1-F5 · Gelenkgrenzen der Arme.** Geprüft wird mit den Gelenkkegeln aus der Konzeptstudie (Kopf 55°, Wagen 40°). Die neuen Kreuzgelenke (Option C) haben laut Umbauprotokoll Anschläge bei 74°/60° je Achse, also mehr Spielraum.
- [ ] Strenge Kegel behalten, bis ein Gelenktest vorliegt **[Annahme]**
- [ ] Kreuzgelenk-Anschläge je Achse modellieren (mehr Kopfneigung am Rand möglich)
- [ ] Sonstiges: ______
Betroffen: DT1, AP7

**DT1-F6 · Mindestabstand bei der Kollisionsprüfung.**
- [ ] 2 mm (+0,3 mm Netzfehler) **[Annahme]**
- [ ] 1 mm
- [ ] 5 mm
- [ ] Sonstiges: ______
Betroffen: DT1, AP7, AP8

**DT1-F7 · Kammer-Variante für den Twin.**
- [ ] Variante A (Seiten klar), wie in der Gesamt-CAD **[Annahme]**
- [ ] Variante B (gedämmt)
- [ ] Sonstiges: ______
Betroffen: DT1

**DT1-F8 · Kopfversorgung und Bettkabel.** Im CAD nur in der Grundstellung modelliert; der Twin schließt sie deshalb aus der Kollisionsprüfung aus.
- [ ] Ausschließen, in DT2 als bewegliche Schlauchführung modellieren **[Annahme]**
- [ ] Jetzt grob als Hüllkörper mitnehmen
- [ ] Sonstiges: ______
Betroffen: DT1, DT2

**DT1-F9 · Anforderung an die Kopfneigung.** CAD-Soll (kin12): 35° in der Mitte, 30° bis r 90, 20° bis r 175, 0° am Rand. In der Wissensbasis steht ±15° als Annahme. Der Twin rechnet die erreichbare Neigung aus (siehe `ERGEBNIS.md` DT1).
- [ ] CAD-Soll ist die Anforderung **[Annahme]**
- [ ] ±15° überall reicht
- [ ] Sonstiges: ______
Betroffen: DT1, AP7, AP8, AP10

## Slicer-Fork, Build und CI (AP0)

**AP0-F6 · Wie wird lokal gebaut?** Auf Hendriks Laptop ist nur Visual Studio 18 Insiders ohne C++-Compiler; Orcas `build_win.bat` findet Insiders nicht. Ohne Build bleiben alle C++-Pakete (AP2, AP3, AP4, AP7, AP8, AP11) ungetestet.
- [ ] Stabile Visual Studio 2026 Community mit C++-Workload installieren (`build_win.bat --install-vs ide`) **[Annahme, bis dahin nur CI-Artefakte]**
- [ ] Nur CI-Artefakte von GitHub Actions nutzen
- [ ] Insiders + C++-Workload (ungetestet)
- [ ] Sonstiges: ______
Betroffen: alle C++-Pakete

**AP0-F1 · Datenordner-Name.** Bleibt `D5XSlicer` (getrennt von OrcaSlicer) bis zum endgültigen Namen?
- [ ] Ja, Umbenennung mit AP3 **[Annahme]**
- [ ] Schon jetzt anderer Name: ______
- [ ] Sonstiges: ______
Betroffen: AP3, AP2

**AP0-F2 · Ort des D5X-TC-Druckerprofils.**
- [ ] Eigener Hersteller in `resources/profiles/` (Orca lädt Hersteller nur dort) **[Annahme]**
- [ ] `resources/d5x/` mit eigenem Ladecode
- [ ] Sonstiges: ______
Betroffen: AP1

**AP0-F3 · Wann läuft die CI?**
- [ ] Manuell + Pull Request auf `main` (umgesetzt) **[Annahme]**
- [ ] Zusätzlich ein günstiger Linux-Prüflauf
- [ ] Nur manuell
- [ ] Sonstiges: ______
Betroffen: alle Code-Pakete

**AP0-F4 · Budget für GitHub Actions.** Windows-Minuten kosten ca. 0,010 USD/min; privates Repo hat ein Freikontingent.
- [ ] Keine Zahlungsmethode – bei Kontingentende stoppt die CI **[Annahme]**
- [ ] Budget ___ USD/Monat
- [ ] GitHub Pro / Education
- [ ] Sonstiges: ______
Betroffen: CI

**AP0-F5 · Orca-Updates einspielen per**
- [ ] Merge des Release-Tags **[Annahme, Empfehlung]**
- [ ] Rebase
- [ ] Sonstiges: ______
Betroffen: alle

**AP0-F7 · Sprache der Doku im Repo.**
- [ ] Deutsch **[Annahme]**
- [ ] Englisch (für spätere Öffentlichkeit)
- [ ] Beides
- [ ] Sonstiges: ______
Betroffen: alle

**AP0-F8 · Windows-Dateizuordnung und Orca-Update-Hinweis im Fork trennen**
- [ ] Mit dem Branding in AP3 **[Annahme]**
- [ ] Sofort hinter `D5X_ENABLE`
- [ ] Sonstiges: ______
Betroffen: AP3

**AP0-F9 · Basis der Druckerzentrale.**
- [ ] Orcas neuer `MoonrakerPrinterAgent` (REST + WebSocket) **[Annahme: Tendenz, AP2 entscheidet]**
- [ ] Print-Host + Mainsail-WebView
- [ ] Beides
- [ ] Sonstiges: ______
Betroffen: AP2

## Architektur Slicer und Kippen (R1)

**R1-F11 · Orca-Basisversion.**
- [ ] 2.5.3 vom 28.11.2026 (bringt Python-Plugins, Farbmischung, gemischte Düsen) **[Annahme]**
- [ ] 2.4.2
- [ ] Sonstiges: ______
Betroffen: AP0

**R1-F5 · PancakeSlicer (AGPL-3.0, Orca-Basis, 5-Achs-Module im Zweig `dev`) als zweite Quelle?**
- [ ] Module gezielt portieren, Commit in `UPSTREAM.md` **[Annahme]**
- [ ] Nur als Algorithmus-Referenz
- [ ] Nicht nutzen
- [ ] Sonstiges: ______
Betroffen: AP0, AP7, AP8, AP10

**R1-F14 · Stufenplan fürs Kippen.**
- [ ] Stufe 1 statisch (feste Pose je Abschnitt) in der 6-Monats-Basis, Stufe 2 dynamisch danach **[Annahme]**
- [ ] Direkt dynamisch
- [ ] Sonstiges: ______
Betroffen: AP7, AP8, AP9, AP10

**R1-F9 · Verteilung der Neigung auf Bett und Kopf.** (DT1: am Rand ist die Kopfneigung klein → passt zu A)
- [ ] Bett nimmt den Hauptwinkel, Kopf den Rest **[Annahme]**
- [ ] Kopf zuerst
- [ ] Ein Optimierer entscheidet je Abschnitt
- [ ] Sonstiges: ______
Betroffen: AP7, AP8, AP9, AP10, I3

**R1-F10 · Wer rechnet die Kinematik für den Kipp-G-Code (I3)?**
- [ ] Slicer gibt Maschinenposen aus (RTCP im Slicer), Firmware-RTCP später optional **[Annahme R1]**
- [ ] Firmware rechnet RTCP aus Bettkoordinaten + Winkeln (Vorschlag DT1, gleiche Python-Kinematik)
- [ ] Sonstiges: ______
Betroffen: AP8, AP9, I3

## Firmware und Rechner am Drucker (R1)

**R1-F1 · Klipper-Variante.** Befund: Klipper und Kalico kennen in der Bewegungswarteschlange nur x/y/z; Kalico ist die INDX-Referenz.
- [ ] Eigener Fork auf Kalico `main` **[Annahme R1, weicht von der bisherigen Annahme "Mainline + Modul" ab]**
- [ ] Eigener Fork auf Mainline plus `indx_klipper`
- [ ] Mainline unverändert mit Gelenkraum-G-Code
- [ ] Sonstiges: ______
Betroffen: AP9, AP2, AP8, I3

**R1-F13 · Kinematik in Klipper als C-Modul?** (C3 sagt "Python")
- [ ] Ja, C-Kinematik plus Python für Konfiguration und Grenzen **[Annahme]**
- [ ] Nein, reine Python- bzw. Gelenkraum-Lösung
- [ ] Sonstiges: ______
Betroffen: AP9

**R1-F4 · Lizenz der Firmware-Änderungen.**
- [ ] Neue Dateien AGPL-3.0, geänderte Klipper-Dateien GPL-3.0 **[Annahme]**
- [ ] Alles GPL-3.0
- [ ] Sonstiges: ______
Betroffen: AP9

**R1-F2 · Rechner am Drucker.** Obico-Server läuft nicht auf dem Raspberry Pi.
- [ ] Pi 5 für Klipper/Kameras/Display + kleiner Intel-x86-Rechner nur für Obico **[Annahme]**
- [ ] Ein Intel-Mini-PC für alles (USB- statt CSI-Kameras)
- [ ] Pi 5 + RK3588-Board für Obico
- [ ] Sonstiges: ______
Betroffen: AP2, Elektrik/CAD, Stückliste

**R1-F15 · Obico-Primärkamera** (nur sie wird ausgewertet)
- [ ] Camera Module 3 Wide (Übersicht) **[Annahme]**
- [ ] Die andere Kamera (Detail Bett)
- [ ] Sonstiges: ______
Betroffen: AP2

**R1-F3 · Prime-Tower für INDX.**
- [ ] Kein Turm, feste angeteachte Prime-Station mit Abfallbehälter und Silikonwischer; Turm nur als Option bei Bett 0° **[Annahme]**
- [ ] Immer ein kleiner Turm
- [ ] Turm nur bei stringenden Materialien
- [ ] Sonstiges: ______
Betroffen: AP1, AP2, AP9, AP12

**R1-F7 · Kammertemperatur gegen die INDX-Grenze 60 °C Umgebung.** (CAD-Protokoll: 55 °C geplant)
- [ ] Sollwert auf 50 °C begrenzen **[Annahme R1]**
- [ ] 55 °C wie im CAD-Protokoll
- [ ] 60 °C zulassen
- [ ] Smart Head zusätzlich kühlen
- [ ] Sonstiges: ______
Betroffen: AP1, AP9, Hardware

**R1-F8 · Anfahrt des INDX-Magazins.**
- [ ] Radial, Kopf 0°, Bett in Parkpose, eigene Makros (Maße aus DT1/I1) **[Annahme]**
- [ ] Andere Bahn laut CAD
- [ ] Sonstiges: ______
Betroffen: AP2, AP9, DT1

## KI-Teileerkennung (R1)

**R1-F6 · Startmodell.** PartField/PartSAM sind nur nicht-kommerziell lizenziert, Hunyuan3D-Part schließt die EU aus.
- [ ] GeoSAM2 (Apache-2.0) als Plugin-Prototyp + CGAL-SDF als CPU-Fallback, Laufzeit messen **[Annahme]**
- [ ] Nur CGAL-SDF
- [ ] Auf ein neueres frei lizenziertes Modell warten
- [ ] Sonstiges: ______
Betroffen: AP5, I2

**R1-F12 · Toms Laptop (G5).** Hendriks Laptop: AMD Radeon 880M, 32 GB RAM, 20 Threads, keine CUDA.
- [ ] Prüfskript laufen lassen
- [ ] Tom nennt GPU/RAM/CPU: ______
- [ ] Sonstiges: ______
**[Annahme: wie Hendriks Laptop, CPU- und DirectML-Pfad Pflicht]**
Betroffen: AP5

## Design (D1) – Bilder: `Slicer/02_ergebnisse/D1/bilder/UEBERSICHT.png`

**D1-F1 · Stilrichtung als Standard.**
- [ ] S1 Bronze & Papier
- [ ] S2 Präzision – Alu & Carbon
- [ ] S3 Werkstatt
- [ ] Mischung: S1 + Touch-Kacheln aus S3 (Druckerzentrale V3) + Zahlen in fester Breite aus S2 **[Annahme, Empfehlung D1]**
- [ ] Sonstiges: ______
Betroffen: AP3, AP2, AP4, AP7

**D1-F2 · Logo.**
- [ ] S1-A Kippbett-Kachel
- [ ] S1-B Delta-Stern **[Annahme, Empfehlung D1]**
- [ ] S1-C Schichtringe
- [ ] S2-A Hex-Delta · [ ] S2-B Kardanringe · [ ] S2-C Bauraum-Schnitt
- [ ] S3-A Plakette · [ ] S3-B Zahnkranz 8 · [ ] S3-C Düse 30°
- [ ] Sonstiges: ______
Betroffen: AP3, AP0

**D1-F5 · Variante je Bildschirm.**
- [ ] Wie empfohlen: Start V1; Arbeitsansicht V1 mit KI-Auswahl-Popup aus V2; 5 Achsen V1; Farbeditor V1 + V3 als Unterreiter "Teile & Düsen"; Druckerzentrale V1 + V3; Anteach V1 **[Annahme]**
- [ ] Andere Auswahl: ______
Betroffen: AP2, AP3, AP4, AP7, AP11

**D1-F6 · Endgültiger Name statt "D5XSlicer".**
- [ ] D5XSlicer bleibt **[Annahme bis zur Entscheidung; Name ist überall austauschbar]**
- [ ] Anderer Name: ______
Betroffen: AP0, AP3

**D1-F7 · Schrift.**
- [ ] Freie OFL-Schrift je Stil (Source Sans 3 bzw. Barlow, dazu JetBrains Mono) **[Annahme]**
- [ ] Orcas HarmonyOS Sans behalten
- [ ] Sonstiges: ______
Betroffen: AP3

**D1-F10 · Hell/Dunkel.**
- [ ] Standard hell mit Umschalter in der Titelleiste **[Annahme]**
- [ ] Der Systemeinstellung folgen
- [ ] Sonstiges: ______
Betroffen: AP3

**D1-F9 · Was läuft auf dem 13,3"-Display am Drucker?**
- [ ] Mainsail **[Annahme]** (Touch-Druckerzentrale V3 optional als Vollbild)
- [ ] KlipperScreen
- [ ] Touch-Druckerzentrale des Slicers
- [ ] Sonstiges: ______
Betroffen: AP2

**D1-F3 · Renderings fehlen.** `prusa-sponsoring/D5X-TC_v12_Rendering_vorne-links/-rechts.png` sind auf Hendriks Laptop nicht vorhanden; Farben stammen aus Materialien des CAD (PEI-Gold #D2B563, Bronze #BA8246, Alu #A1AAB4, CFK #181818).
- [ ] Renderings in Nextcloud ablegen, D1 prüft Farben/Logo nach
- [ ] CAD-Farben reichen **[Annahme bis dahin]**
- [ ] Sonstiges: ______
Betroffen: D1, AP3

**D1-F4 · Werkzeugnummern.** Oberfläche/Klipper nutzen T0–T7, die CAD-Dockzeichnung BG2 Blatt 6 beschriftet T1–T8 (im STEP heißt das Werkzeug am Kopf "T4" = Index 3).
- [ ] T0–T7 überall **[Annahme]**
- [ ] T1–T8 überall
- [ ] Oberfläche T0–T7, Dock-Nummern 1–8 am Gerät
- [ ] Sonstiges: ______
Betroffen: AP1, AP2, AP4, DT1

**D1-F8 · Abfallposition (Pellets) und Silikon-Wiper.** Im CAD nicht gefunden; in den Bildern angenommen: Abfall links (x −275), Wiper rechts (x +270) der Dockreihe.
- [ ] Tom gibt die Lage an / ergänzt das CAD
- [ ] Nur per Anteach einlernen **[Annahme]**
- [ ] Sonstiges: ______
Betroffen: AP2, DT1, AP1

**D1-F11 · Kammerform in Schemata.** CAD-Draufsicht ist ein Trapez (vorn ca. 1014, hinten ca. 520 mm), nicht ein Sechseck.
- [ ] Schemata nach CAD, Logo darf stilisieren **[Annahme]**
- [ ] Immer Sechseck
- [ ] Sonstiges: ______
Betroffen: D1, AP2

**D1-F12 · Kameras K1/K2.** Lage laut CAD-Protokoll: K1 Rückwand x +150 / z 900 / 45°, K2 rechte Wand y 0 / z 650 / 60° (DT1 kann sie in I1 aufnehmen).
- [ ] Aus CAD/I1 übernehmen **[Annahme]**
- [ ] Tom gibt sie an
- [ ] Sonstiges: ______
Betroffen: AP2, DT1

## Druckerprofil (AP1)

**AP1-F1 · Name des Hersteller-Bündels im Slicer.**
- [ ] `D5X` **[Annahme]**
- [ ] `D5X-TC`
- [ ] Sonstiges: ______
Betroffen: AP1, AP3

**AP1-F2 · Kammer-Sollwert für ABS/ASA/PA-CF** (siehe auch R1-F7).
- [ ] 50 °C (Orcas Untergrenze) **[Annahme, zusätzlich auf 55 °C geklemmt]**
- [ ] 45 °C
- [ ] 55 °C
- [ ] Sonstiges: ______
Betroffen: AP1, AP9

**AP1-F3 · Kammerheizung starten über**
- [ ] Parameter `CHAMBER_TEMP` an `PRINT_START` **[Annahme]**
- [ ] Orcas M141/M191 (`activate_chamber_temp_control`)
- [ ] Sonstiges: ______
Betroffen: AP1, AP9

**AP1-F4 · Düsenmaterial der INDX-Werkzeuge** (Orca warnt bei abrasivem PA-CF).
- [ ] Unbekannt, Hinweis in den PA-CF-Notizen **[Annahme]**
- [ ] Gehärteter Stahl
- [ ] Messing
- [ ] Je Werkzeug verschieden: ______
Betroffen: AP1, AP11

**AP1-F5 · Bewegungsgrenzen im Profil.**
- [ ] Platzhalter XY 500 mm/s, Z 200 mm/s, 5000 mm/s² bis zur `printer.cfg` aus AP9 **[Annahme]**
- [ ] Aus DT1 ableiten (≈ 550 mm/s TCP an der Eckdrehzahl)
- [ ] Sonstiges: ______
Betroffen: AP1, AP9, DT1

**AP1-F6 · "Nacheinander drucken" (Objekt für Objekt).**
- [ ] Praktisch gesperrt (Freiraum 3 mm über der Düse, aus DT1) **[Annahme]**
- [ ] Mit CAD-Werten freigeben
- [ ] Sonstiges: ______
Betroffen: AP1, DT1, AP7

**AP1-F7 · Bettoberflächen im Profil.**
- [ ] Ein Plattentyp ("High Temp Plate") **[Annahme]**
- [ ] Mehrere Platten (PEI glatt/texturiert, PEO, Garolite – siehe Stückliste "Bettbeläge")
- [ ] Sonstiges: ______
Betroffen: AP1

**AP1-F8 · Betttemperatur bei mehreren Filamenten.**
- [ ] Vom ersten Filament (Orca-Standard) **[Annahme]**
- [ ] Höchste aller benutzten Filamente
- [ ] Sonstiges: ______
Betroffen: AP1, AP4

**AP1-F9 · Werkzeugwechsel-Befehl.**
- [ ] Makros `T0` … `T7` **[Annahme]**
- [ ] `SELECT_TOOL T=n`
- [ ] Sonstiges: ______
Betroffen: AP1, AP9

**AP1-F10 · Profil auch ohne `D5X_ENABLE` sichtbar?**
- [ ] Ja, reine Daten **[Annahme]**
- [ ] Nur mit `D5X_ENABLE` installieren
- [ ] Sonstiges: ______
Betroffen: AP0, AP1, AP3

**AP1-F11 · Profilprüfung in der CI.**
- [ ] Eigener kleiner Linux-Workflow `d5x_check_profiles.yml`
- [ ] Nur lokal prüfen **[Annahme bis zur Entscheidung]**
- [ ] Sonstiges: ______
Betroffen: AP0, AP1

## Digital Twin – Dynamik und Live-Anbindung (DT2)

**DT2-F3 · Startwerte der Bahnplanung** (bis zur Input-Shaper-Messung): 3000 mm/s², 300 mm/s, Ecken 5 mm/s, Bettkippen 8 °/s und 80 °/s², Kopfneigen 20 °/s und 200 °/s², Bettschlitten 50 mm/s.
- [ ] Ja, so übernehmen **[Annahme]**
- [ ] Andere Werte: ______
Betroffen: DT2, AP9, Slicer

**DT2-F4 · Massen der Kaufteile ohne CAD-Volumen** (INDX mit Werkzeug 345 g, MGN15H 100 g, CPAP 30 g, Kopfversorgung 150 g).
- [ ] Tom wiegt nach / liefert Datenblattwerte
- [ ] Annahmen behalten **[Annahme]**
- [ ] Sonstiges: ______
Betroffen: DT2

**DT2-F5 · Genaues Modell des Delta-Motors (NEMA 17, 60 mm).**
- [ ] LDO-42STH60-2004BH (oder gleichwertig): ______
- [ ] Anderer: ______
**[Annahme: 3,6 mH, Rotorträgheit 8,2e-6 kg m²; Einfluss 2–3 %]**
Betroffen: DT2, DT1

**DT2-F6 · Reibung** 3 N je Wagen, 5 N je Bettschlitten.
- [ ] Übernehmen **[Annahme]**
- [ ] Am Drucker messen
- [ ] Sonstiges: ______
Betroffen: DT2

**DT2-F7 · Trockenlauf-Regeln der Live-Anbindung.** Erlaubt nur G0/G1/G4/G90/G91/M400, höchstens 50 mm/s und 500 mm/s²; Heizen, Extrusion, Werkzeugwechsel, Referenzfahrt werden abgelehnt.
- [ ] So lassen **[Annahme]**
- [ ] Werkzeugwechsel später zulassen
- [ ] Strenger
- [ ] Sonstiges: ______
Betroffen: DT2, AP2, AP9

**DT2-F8 · Moonraker im Heimnetz.**
- [ ] Ohne Anmeldung **[Annahme; API-Schlüssel wird unterstützt]**
- [ ] Mit API-Schlüssel (nur übergeben, nie gespeichert)
- [ ] Sonstiges: ______
Betroffen: DT2, AP2

**DT2-F1 · Klipper-Modul meldet die Gelenkstellungen als Objekt `d5x_kinematics`?**
- [ ] Ja, Felder wie im Mock **[Annahme; Rückfall auf `toolhead.position` eingebaut]**
- [ ] Nein, nur `toolhead.position`
- [ ] Sonstiges: ______
Betroffen: DT2, AP9

**DT2-F2 · Reihenfolge in `toolhead.position`.**
- [ ] [X, Y, Z, E, A, B] **[Annahme]**
- [ ] Eigene Felder
- [ ] Sonstiges: ______
Betroffen: DT2, AP9, I3

**DT2-F9 · HTML-Vorschau des Twins.**
- [ ] Nur Twin-Werkzeug; der Slicer zeichnet seine Vorschau selbst (E10) **[Annahme]**
- [ ] HTML im Slicer einbetten
- [ ] Sonstiges: ______
Betroffen: DT2, AP7
