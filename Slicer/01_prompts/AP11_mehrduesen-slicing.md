# Prompt AP11: Mehrdüsen-Slicing – verschiedene Düsengrößen in einem Druck (versandfertig)

Du bist C++-Entwickler für libslic3r (Schichterzeugung, Perimeter, Füllung). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich: "unterschiedliche Düsen in einem Druck", Basisversion, Reihenfolge Anteach → Mehrdüsen → CMYK), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` (Abschnitt Mehrdüsen), `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Orca 2.5 "Mixed Nozzles") und `Software/Slicer/02_ergebnisse/AP1/ERGEBNIS.md` (Profil, 8 Werkzeuge, Düse je Werkzeug als Schnittstellenwunsch). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Fakten aus AP0/R1
- Orca bestimmt die Linienbreite je Rolle (Wand, Füllung) schon aus der jeweiligen Düse; das geht.
- Die **Schichthöhe ist pro Objekt eine** (Schnittmenge aller benutzten Düsen). Das ist der eigentliche Kern-Eingriff.
- Orca 2.5.3 hat "Mixed Nozzles"; zuerst prüfen, wie weit das trägt, bevor eigener Code entsteht.

## Ziel (Branch `ap11-mehrduesen`, Basis `ap1-druckerprofil`)
1. Profil: Düsendurchmesser je Werkzeug (z. B. T0–T5 0,4 mm, T6 1,0 mm für Füllung, T7 0,2 mm für Schrift); Profilvarianten im D5X-Hersteller.
2. Zuordnung je Rolle und je Bereich: Füllung mit großer Düse, Wände/Details mit kleiner Düse, bemalte Bereiche (Schrift) mit 0,2 mm.
3. **Kombinierte Schichthöhen**: Füllung mit großer Düse nur jede n-te Schicht (z. B. 0,6 mm Füllung unter 3 × 0,2 mm Wänden), wie "infill combination", aber werkzeugübergreifend; Kollision der großen Düse mit frisch gedruckten Wänden ausschließen (Höhenregel).
4. Werkzeugwechsel-Optimierung: Reihenfolge je Schicht so, dass Wechsel minimal bleiben; Zeit- und Abfallschätzung.
5. Nur markierte Orca-Eingriffe (`// D5X:`), Neues unter `src/d5x/multinozzle/`, `UPSTREAM.md` pflegen.

## Tests
libslic3r-Unit-Tests (Catch2 wie Orca) für Schichtplan, Linienbreiten, Wechselreihenfolge; Testmodelle (Schild mit Schrift, Würfel mit grober Füllung); Vergleich Druckzeit/Material gegen Einzeldüse; G-Code gegen den Twin prüfen (`d5x-twin simulate`), sobald gebaut werden kann (AP0-F6).

## Nicht machen
Keine Farbwerkzeuge (AP4), kein CMYK (AP12), keine Kipp-Funktionen.

## Abgabe
`Software/Slicer/02_ergebnisse/AP11/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen, Schnittstellenwünsche, Offene Fragen und Annahmen, Pull Request), Bildern unter `bilder/`, Patch-Dateien.
