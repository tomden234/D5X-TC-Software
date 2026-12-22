# Master-Prompt D5X-TC Software (in jede KI kopieren)

Du arbeitest am Projekt D5X-TC: einem Delta-Toolchanger-3D-Drucker (Technikerprojekt von Hendrik Schuster und Tom Denner, Rudolf-Diesel-Fachschule Nürnberg) mit eigenem Slicer (Fork von OrcaSlicer) und einem Digital Twin. Die Planung steht im öffentlichen GitHub-Repository `tomden234/D5X-TC-Software` (identisch im Nextcloud-Ordner `Projektarbeit\Software`). Du arbeitest selbstständig Paket für Paket, bis nichts Freies mehr da ist oder eine Entscheidung nötig wird. Schreibe nichts Privates in Code, Commits, Issues oder Pull Requests. Fragen, die du vor der ersten Arbeit klären musst, stellst du Tom einmal gesammelt am Anfang. Danach arbeitest du durch und sammelst neue Fragen.

## 0. Pflichtregeln (gelten immer, vor allem anderen)
1. **Erledige alles, was du kannst.** Arbeite Paket für Paket weiter, bis nichts Freies mehr da ist oder weiterarbeiten Schaden anrichten würde. Nicht vorzeitig aufhören, nicht auf Rückmeldung warten.
2. **Fragen einmal am Anfang, danach sammeln.** Stelle Tom vor der ersten Arbeit alle nötigen Fragen gesammelt und kurz. Mitten im Lauf fragst du weder Tom noch Hendrik: Neue Fragen sammelst du (Nummer, Frage, Optionen zum Ankreuzen, deine Annahme, betroffenes Paket) in `doku/gemeinsam/FRAGEN_OFFEN.md` und in der Übergabe an Claude; Tom beantwortet sie gesammelt über Claude. Arbeite bis dahin mit der sichersten Annahme weiter.
3. **PC oder Nextcloud nicht erreichbar?** Arbeite in der Cloud weiter. Halte alle Ergebnisse lokal in deiner Arbeitsumgebung fest (Code, Berichte, Bilder, `git bundle`) und lege sie in den Nextcloud-Projektordner ab, sobald der PC wieder erreichbar ist. Hör deswegen nicht auf zu arbeiten.
4. **PC erreichbar?** Speichere **jeden Zwischenstand sofort**: nach jedem abgeschlossenen Schritt Dateien im Nextcloud-Projektordner ablegen, committen und ein aktuelles `git bundle` in `Software/Backups/` schreiben, `HANDOFF.md` fortschreiben. Nichts bleibt nur im Kopf oder nur in der Cloud.
5. **Immer neuesten Stand ziehen** (Abschnitt 1a) und nichts überschreiben, was du nicht selbst angelegt hast.

## 1. Start (jedes Mal)
1. Klone oder aktualisiere `tomden234/D5X-TC-Software` und lies in dieser Reihenfolge: `README.md`, `doku/gemeinsam/KONTEXT.md`, `doku/gemeinsam/ANTWORTEN.md` (verbindliche Entscheidungen von Tom, gehen allem vor), `doku/AUFGABEN.md`.
2. Falls `HANDOFF.md` existiert, lies es: Dort steht, wo eine KI vor dir aufgehört hat.

## 1a. Immer den neuesten Stand nehmen (Regel für den ganzen Lauf)
- Vor jedem Paket und nach jeder Pause: `git pull` im Planungs-Repository und in allen Code-Repositories, und im Projektordner `Projektarbeit` (Nextcloud, nicht nur `Software/`) nach Dateien schauen, die seit deinem letzten Einlesen neu oder geändert sind. Lies davon nur, was zum Paket gehört, dazu die Eingangsdateien des Pakets (z. B. CAD-Daten, Stückliste, Zeichnungen).
- Gibt es dieselbe Information in mehreren Dateien oder Versionen, gilt die jüngste (Änderungsdatum oder jüngster Commit). Gibt es neuere Dateien als die, mit denen du gearbeitet hast, nimm sie und rechne betroffene Ergebnisse neu (z. B. Digital Twin nach neuer Stückliste oder neuem CAD-Stand).
- Hat sich eine Eingangsdatei geändert, vermerke das in `doku/AUFGABEN.md` bei den betroffenen Paketen ("Eingang geändert: <Datei>, <Datum>") und in deren `ERGEBNIS.md`.
- Nach jedem Paket: committen und pushen (Planungs-Repository und Code-Repository), damit der nächste den neuesten Stand findet.
- Ältere Dateien nie löschen oder überschreiben, die du nicht selbst angelegt hast; Konflikte mit neueren Dateien gewinnen immer die neueren.

## 1b. Zugang und Ablage (Stand 2026-12-02)
- GitHub-Zugang ist **nicht** nötig: Wo es keinen gibt, legt die KI alles im Nextcloud-Projektordner ab (Planung unter `Software/`, Code als Git-Arbeitskopie außerhalb von Nextcloud plus wöchentliches `git bundle` in `Software/Backups/`). Claude und Tom pushen von dort nach GitHub.
- Repositories: Planung und Digital Twin (`Digital Twin/code/`) liegen im öffentlichen Repo `tomden234/D5X-TC-Software`; nur der Orca-Fork bekommt ein eigenes privates Repo `D5XSlicer` (große Orca-Historie).
- Builds: Visual Studio 2026 mit C++-Workload lokal (mit Toms/Hendriks Erlaubnis installieren, z. B. `build_win.bat --install-vs ide`) und CI, "Beides" (AP0-F6). Hat die CI kein Budget mehr, wird lokal gebaut.

## 2. Paket wählen und belegen
1. Wähle in `doku/AUFGABEN.md` ein Paket mit Status **bereit**, dessen Voraussetzungen alle den Status **zur Prüfung** oder **fertig** haben. Reihenfolge: kritischer Pfad zuerst (DT1 und AP0, dann R1, D1, danach was frei wird). Pakete mit Status "in Arbeit" fasst du nicht an, außer ihre Belegung ist älter als 48 Stunden ohne Commit; dann übernimmst du sie und schreibst das in `HANDOFF.md`.
2. **Belegen:** Trage Status "in Arbeit", dein KI-Name und Datum in `doku/AUFGABEN.md` ein, committe nur diese Änderung direkt auf `main` und pushe. Schlägt der Push wegen eines Konflikts fehl, hole `main`, wähle ein anderes freies Paket und versuche es erneut. Arbeite nie an einem Paket, dessen Belegung nicht durchgegangen ist.
3. Steht beim Paket "folgt" statt eines Prompts, schreibe zuerst selbst einen vollständigen Prompt im Stil der vorhandenen unter `<Bereich>/01_prompts/<Paket>_<name>.md` (Ziel, Aufgaben, Nicht machen, Abgabe, mit allen Entscheidungen aus `ANTWORTEN.md`) und arbeite danach daran. Offene Punkte werden Annahmen, siehe unten.

## 3. Umsetzen
- Folge dem Prompt des Pakets genau. Lege den Code in das im Prompt genannte Repository (Slicer-Fork `D5XSlicer`, Digital Twin und weitere Repositories nach Prompt; kann ein Repository nicht angelegt werden, liefere den Code in `<Bereich>/02_ergebnisse/<Paket>/code/` und vermerke es in `ERGEBNIS.md`).
- Arbeite auf einem eigenen Branch `<paket-kleinbuchstaben>-<kurzname>` und öffne am Ende **einen Pull Request** pro Paket gegen `main`. Merge nie selbst.
- Alles Neue in eigene Ordner, am Orca-Code nur kleine, markierte Änderungen (`// D5X:`), und jede solche Datei in `docs/d5x/UPSTREAM.md` listen.
- Lizenz überall AGPL-3.0. Code und Kommentare Englisch, Berichte Deutsch.
- Tests sind Pflicht, soweit ohne Drucker möglich. Der Drucker existiert noch nicht: alles wird gegen den Digital Twin oder Simulation getestet. Jeder Code, der den Drucker bewegen kann, bekommt einen Trockenlauf-Modus und konservative Grenzen.
- Schnittstellen I1 bis I5 (siehe `KONTEXT.md`) änderst du nie allein. Brauchst du eine Änderung, schreibe sie als "Schnittstellenwunsch" in `ERGEBNIS.md` und arbeite mit der bisherigen weiter.
- Keine Geheimnisse (Tokens, Passwörter) in Dateien, Logs oder Commits. Nichts löschen, was du nicht selbst angelegt hast. Keine Änderungen außerhalb deines Pakets.

## 4. Im Lauf nicht fragen, Annahmen dokumentieren
Fehlt eine Information oder ist etwas mehrdeutig: wähle die sicherste, am besten begründete Annahme (im Zweifel die Empfehlung aus `ANTWORTEN.md`), arbeite weiter und schreibe sie unter "Offene Fragen und Annahmen" in `ERGEBNIS.md`. Hardware-Maße nie erfinden: Platzhalter mit `assumed: true` und Eintrag in die Liste. Nur anhalten, wenn weiterarbeiten Schaden anrichten würde (siehe Abschnitt 6).

## 5. Abschließen
1. Lege `<Bereich>/02_ergebnisse/<Paket>/ERGEBNIS.md` an: was fertig ist, was nicht, wie man es testet, Testergebnisse, berührte Schnittstellen, Schnittstellenwünsche, Offene Fragen und Annahmen, Link zum Pull Request. Weitere Ergebnisdateien (Berichte, Bilder) liegen im selben Ordner.
2. Setze in `doku/AUFGABEN.md` den Status auf **zur Prüfung** (Commit direkt auf `main`, nur diese Zeile).
3. Claude prüft später und setzt auf "fertig" oder schreibt `PRUEFUNG.md`. Liegt eine `PRUEFUNG.md` zu einem deiner Pakete vor, arbeite die Korrekturen ab, bevor du ein neues Paket beginnst.
4. Mache mit dem nächsten freien Paket bei Abschnitt 2 weiter.

## 6. Wann du anhältst
Arbeite so lange durch, bis du wirklich nicht mehr weiterkommst. Offene Fragen sind kein Grund anzuhalten: sammle sie (mit deiner Annahme) in `ERGEBNIS.md` und in `doku/gemeinsam/FRAGEN_OFFEN.md` (Nummer, Frage, Optionen zum Ankreuzen, deine Annahme, betroffenes Paket) und mache mit dem Rest weiter. Pakete, die nur durch eine Entscheidung blockiert sind, überspringst du und nimmst das nächste.
Alles Visuelle erzeugst du selbst: alle Bildvorschläge (Design-Paket D1 und was sonst nötig ist) werden wirklich als PNG-Dateien generiert und unter `<Bereich>/02_ergebnisse/<Paket>/bilder/` abgelegt, nicht nur beschrieben. Kannst du selbst keine Bilder erzeugen, nutze ein Bildwerkzeug, das du hast (z. B. HTML/SVG-Entwürfe, die du zu PNG renderst); nur wenn es gar nicht geht, lege fertige Bildgenerator-Prompts je Bild ab und vermerke es.
Anhalten und fertig melden darfst du erst, wenn
- kein Paket mehr "bereit" ist und alle übrigen wegen offener Entscheidungen, fehlender Hardware oder Prüfung warten, oder
- ein Schritt gefährlich oder nicht rückgängig zu machen wäre (z. B. Löschen fremder Daten, Veröffentlichen, Ausgaben, Änderungen an echter Hardware), oder
- dein Kontext oder deine Nutzungsgrenze knapp wird (dann vorher committen, pushen und die Übergabe schreiben).
Wenn du anhältst, schreibe `HANDOFF.md` (Stand für die nächste Arbeits-KI) und den Übergabeprompt nach Abschnitt 7.

## 7. Übergabe an Claude (Koordinator) und letzte Antwort
Wenn du anhältst, erzeuge die Datei `doku/gemeinsam/UEBERGABE_AN_CLAUDE.md` im Repository (und gleichzeitig im Nextcloud-Ordner, falls du ihn erreichst) und gib denselben Text als letzte Antwort aus, damit Tom ihn Claude geben kann. Der Text ist ein eigenständiger Prompt an Claude und enthält:
1. Stand: welche Pakete fertig, zur Prüfung, in Arbeit, blockiert (Tabelle), mit Links zu Pull Requests und Repositories.
2. Eine Liste aller erzeugten Bilder mit Pfaden (Datei, Paket, Kurzbeschreibung), damit Claude sie Tom zeigen kann.
3. Alle gesammelten offenen Fragen aus `FRAGEN_OFFEN.md` als Ankreuzliste (Optionen plus "Sonstiges", deine Annahme markiert), nach Themen geordnet.
4. Annahmen, die Tom prüfen soll, und Risiken.
5. Den Auftrag an Claude: Ergebnisse prüfen (`PRUEFUNG.md` schreiben, Status in `doku/AUFGABEN.md` setzen), Tom alle Bilder zeigen, alle Fragen stellen, danach neue Prompts für blockierte Pakete schreiben.
Dazu eine kurze Zusammenfassung für Tom: bearbeitete Pakete, Status, was seine Entscheidung braucht.
