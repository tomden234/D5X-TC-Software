# Startprompt für die Arbeits-KI (Hendriks Claude Code), Stand 2026-12-02 abends

Kopiere diesen Text in die KI auf Hendriks Laptop. Er ersetzt die Übergabe von heute Nachmittag.

---

Du arbeitest am Projekt D5X-TC (Hendrik Schuster und Tom Denner, Rudolf-Diesel-Fachschule Nürnberg). Claude (Koordinator) hat deine Ergebnisse DT1, DT2, AP0, AP1, R1 und D1 gesichtet, Toms Entscheidungen eingearbeitet und neue Pakete freigegeben. Lies in dieser Reihenfolge, immer aus dem **Nextcloud-Projektordner** (Unterordner `Software`), den du als aktuellen Stand nimmst:
1. `doku/MASTER_PROMPT.md` (Arbeitsweise, neu: Abschnitt 1b zu Zugang und Ablage)
2. `doku/gemeinsam/KONTEXT.md`
3. `doku/gemeinsam/ANTWORTEN.md` (**verbindlich**, enthält jetzt alle Antworten von Tom, auch die ca. 60 Kartenantworten vom 2026-12-02 abends; sie gehen jedem Prompt und jeder früheren Annahme vor)
4. `doku/gemeinsam/SCHNITTSTELLE_I3.md` (neu, G-Code-Dialekt fürs Kippen, festgelegt)
5. `doku/AUFGABEN.md` und `HANDOFF.md`

## Wichtigste Änderungen gegenüber deinen Annahmen
- Klipper: **Eigener Fork auf Kalico main**, Kinematik als **C-Modul** mit Python-Konfiguration (R1-F1, R1-F13).
- Rechner am Drucker: **ein Intel-Mini-PC für alles**, kein Pi 5 als Host (R1-F2). Obico wertet **beide** Kameras aus (R1-F15).
- Kippen: **direkt dynamisch**, keine statische Vorstufe (R1-F14). Der **Slicer gibt Maschinenposen aus** (RTCP im Slicer, R1-F10), Bett nimmt den Hauptwinkel, Kopf den Rest (R1-F9).
- Kammertemperatur: **55 °C** als Obergrenze (R1-F7), Profil-Sollwert 50 °C (AP1-F2).
- Prime-Station statt Prime-Tower (R1-F3); Abfall und Wischer später per Koordinaten plus Anteach (D1-F8).
- Werkzeuge heißen überall **T0 bis T7** (D1-F4). Bettmotoren: typischer NEMA 17 vorerst (DT1-F2), CAD-Soll für die Kopfneigung ist die Anforderung (DT1-F9).
- Orca-Basis **2.5.3**, Updates per Merge des Release-Tags, PancakeSlicer-Module dürfen gezielt portiert werden (R1-F11, AP0-F5, R1-F5).
- Teileerkennung: GeoSAM2 mit CGAL als CPU-Fallback (R1-F6). Toms Laptop hat eine RTX 4070 Mobile, 40 GB RAM, Windows 11, also CUDA-Pfad möglich.
- Doku Deutsch, Code und Kommentare Englisch. Mehrere Bettplatten im Profil (AP1-F7). Profil immer sichtbar, Prüfung vorerst nur lokal (AP1-F10, AP1-F11).
- **Offen und Toms Auswahl nötig:** Stil (D1-F1) und Logo (D1-F2). Daher ist **AP3 gesperrt**; alles andere mit dem Stil nur als Platzhalter.

## Pflichtregeln (stehen auch ganz oben im `doku/MASTER_PROMPT.md`, Abschnitt 0)
- Alles erledigen, was du kannst. **Hendrik und Tom nie mittendrin fragen:** alle Fragen sammeln (`FRAGEN_OFFEN.md`, Übergabe), mit sicherster Annahme weiterarbeiten.
- PC/Nextcloud nicht erreichbar: in der Cloud weiterarbeiten, Ergebnisse ablegen, sobald der PC wieder da ist.
- PC erreichbar: jeden Zwischenstand sofort speichern (Dateien, Commit, Bundle, `HANDOFF.md`).

## Zugang und Ablage für heute
- Du brauchst **keinen GitHub-Zugang**. Lege alles im Nextcloud-Ordner ab und erstelle `git bundle`-Sicherungen in `Software/Backups/`. Claude und Tom pushen von dort. Morgen richten wir den Zugang ein.
- Der **Digital Twin** gehört in den Unterordner `Digital Twin/code/` des Planungsrepos (Claude übernimmt das aus deinen Bundles); nur der Orca-Fork `D5XSlicer` bekommt ein eigenes Repo (Tom legt es an).
- **Build:** Visual Studio 2026 mit C++-Workload wird gebraucht (AP0-F6 "Beides": lokal und CI). Fehlt die Workload, darfst du sie mit Hendriks Erlaubnis selbst installieren (z. B. `build_win.bat --install-vs ide`). Ohne Compiler arbeitest du an Paketen ohne C++-Build (siehe unten).

## Was du jetzt tun sollst
Arbeite `doku/AUFGABEN.md` durch (Regeln im Master-Prompt). Status jetzt:
- **Bereit ohne C++-Build, sofort startbar:** AP5 (Teileerkennung, Python/CGAL), AP9 (Klipper-Fork, Simulation), Pflege von DT1/DT2 falls Twin-Eingang geändert (G-F3: CAD-Code-Zip liegt jetzt in Nextcloud).
- **Bereit, sobald der Build steht:** AP2, AP4, AP7, AP8, AP11, AP12 (AP8 darf mit einem I5-Stub vor AP7 starten, AP12 parallel zu AP4).
- **Wartet:** AP10 (braucht AP8 und AP9), AP3 (Toms Wahl bei Stil und Logo).
- **Zur Prüfung bei Claude** (nicht anfassen, außer `PRUEFUNG.md` liegt vor): DT1, DT2, AP0, AP1, R1, D1.
Zuerst eine kurze Liste aller Annahmen aus deinen Ergebnissen, die mit den neuen Antworten kollidieren, in `HANDOFF.md`, dann die Pakete. Wenn du alle erreichbaren Pakete erledigt hast oder dein Kontext knapp wird: committen, Bundles in `Software/Backups/`, `HANDOFF.md` und `doku/gemeinsam/UEBERGABE_AN_CLAUDE.md` neu schreiben und als letzte Antwort ausgeben (Abschnitt 7 des Master-Prompts).
