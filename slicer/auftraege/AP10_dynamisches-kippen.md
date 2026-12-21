# Prompt AP10: Dynamisches Kippen und Bahnen mit Kippen (versandfertig)

Du bist Entwickler für Bahnplanung und Dynamik (Python/C++). Lies zuerst `Software/doku/gemeinsam/KONTEXT.md`, `Software/doku/gemeinsam/ANTWORTEN.md` (verbindlich, v. a. A2 und R1-F14), `Software/doku/gemeinsam/SCHNITTSTELLE_I3.md`, die Ergebnisse von AP8, AP9, DT1 und DT2 (Dynamik, Bettmotoren, Kippgeschwindigkeit). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Entscheidungen
Kippen wird direkt dynamisch gebaut, kein eigener statischer Vorläufer. Dynamisches Kippen ist Pflicht und braucht am Ende einen echten Testdruck; der folgt erst, wenn der Drucker steht. Bis dahin Tests gegen den Digital Twin.

## Ziel
Während des Drucks Bett und Kopf kontinuierlich kippen (Winkel A/B/P/Q ändern sich entlang der Bahn), ohne Ruckeln, ohne Überschreiten von Dynamikgrenzen, mit konstanter Wirkgeschwindigkeit der Düse relativ zum Bett und gleichmäßigem Materialfluss.

## Aufgaben
1. Bahnplanung: aus AP8-Bahnen glatte Winkelverläufe berechnen (Begrenzung von Winkelgeschwindigkeit, -beschleunigung und Ruck; Motor- und Spindelgrenzen aus DT2).
2. Vorausschau in der Firmware (AP9): Look-ahead über gekoppelte Achsen, Verlangsamung vor Grenzen, Extrusionskorrektur (Pressure Advance) bei Winkeländerung.
3. Kippgeschwindigkeit des Betts mit Zuladung berechnen und im Slicer als Grenze nutzen (Twin liefert die Werte).
4. Qualität gegen Zeit: Regler im Slicer (E6) wirkt auf die Glättung und die maximale Winkelrate.
5. Simulation: kompletter Beispieldruck durch den Twin, Auswertung Abweichung der Düse, Kollisionsfreiheit, Motorlast (Drehmoment gegen Haltemoment).
6. Testanleitung für den späteren echten Testdruck (Prüfkörper mit 45°-Überhang und Kuppel, Ablauf, Messwerte) für Tom und Hendrik.

## Nicht machen
Keine Änderung von I3 (Schnittstellenwunsch schreiben), kein Betrieb echter Hardware, keine neuen Slicer-Reiter (AP7).

## Abgabe
`Software/slicer/ergebnisse/AP10/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen I1/I3, Wünsche, Annahmen, Pull Request) und der Testanleitung `TESTDRUCK_ANLEITUNG.md`.
