# Prompt AP12: CMYK-ähnlicher Farbdruck mit Wechselschichten (versandfertig)

Du bist Entwickler für Farbverarbeitung im Slicer (C++/libslic3r, Orca 2.5.3). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich, v. a. G7 bis G9, "CMYK alle in die Basis"), `Software/Slicer/02_ergebnisse/R1/EMPFEHLUNG.md` (Referenz FullSpectrum und andere), `Software/Slicer/02_ergebnisse/AP0/ORCA_ANALYSE.md` und `Software/Slicer/01_prompts/AP4_farbwerkzeuge.md` (Zusammenspiel). Keine Rückfragen an Tom; Offenes als Annahme in `ERGEBNIS.md`.

## Entscheidungen
Farben mischen ist gewünscht, auch dünne Wechselschichten; Regler zwischen Farbtreue und wenigen Wechseln; Tom trägt die Filamente ein, die Zuordnung geht an den Drucker; NFC später. 8 Werkzeuge, Prime-Station statt Prime-Tower. Orca 2.5.3 bringt Farbmischung und gemischte Düsen bereits mit: zuerst nutzen, nur erweitern.

## Ziel
Aus einer Farbvorlage (Texturmodell, Vertex-Farben, 3MF-Farben) eine druckbare Mischfarbe erzeugen, indem dünne Schichten mehrerer Filamente (z. B. Cyan, Magenta, Gelb, Weiß, Schwarz auf den Werkzeugen) so gestapelt werden, dass die Farbe visuell entsteht. Branch `ap12-cmyk-farbdruck` im Repository D5XSlicer.

## Aufgaben
1. Farbmodell: Mischtabelle je Filamentsatz (Stapelreihenfolge, Schichtdicken, Deckkraft), Kalibrierdruck-Vorlage zum Einlernen der Filamentfarben, gespeichert pro Filamentsatz.
2. Mischberechnung: Zielfarbe → Schichtfolge, Optimierung gegen die Zahl der Werkzeugwechsel (Regler "Farbtreue ↔ wenig Wechsel" aus AP4).
3. Slicing: Wechselschichten mit minimaler Schichtdicke, Wechselbefehle `T0` bis `T7`, Prime-Station, Aufräumen der Düse; Zusammenspiel mit Mehrdüsen-Slicing (AP11).
4. Vorschau im Slicer: Simulation der Mischfarbe, Wechselzähler, Zeitabschätzung.
5. Tests: Farbabweichung (ΔE) gegen Referenzbilder, Wechselzahl, Beispielmodelle (Gradient, Foto-Relief).
6. Dokumentation für Nutzer: Schritt-für-Schritt "Filamentsatz kalibrieren".

## Nicht machen
Keine eigene Firmware, keine Änderung an Schnittstellen I1 bis I5 (Schnittstellenwunsch schreiben), keine Eingriffe in AP4-Code ohne Absprache über `ERGEBNIS.md`; AP4 und AP12 laufen parallel, die Schnittstelle (Regler, Datenmodell) steht in AP4.

## Abgabe
`Software/Slicer/02_ergebnisse/AP12/` mit `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen, Wünsche, Annahmen, Pull Request), Bilder unter `bilder/`. Orca-Eingriffe mit `// D5X:` und in `UPSTREAM.md`.
