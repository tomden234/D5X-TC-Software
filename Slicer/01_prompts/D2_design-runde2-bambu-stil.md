# Prompt D2: Design-Runde 2 im Stil von Bambu Studio (versandfertig)

Du bist UI/UX-Designer und kannst Bilder erzeugen (HTML/SVG-Entwürfe, die du zu PNG renderst, oder ein Bildwerkzeug; nur wenn beides nicht geht, lege fertige Bildgenerator-Prompts je Bild ab). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (**Abschnitt 9 ist die neue, verbindliche Design-Vorgabe**) und die Ergebnisse von D1 (`Software/Slicer/02_ergebnisse/D1/`) nur als Ideenquelle für Inhalte und Bildschirme. Keine Rückfragen an Tom; Unklares als Annahme in `ERGEBNIS.md`.

## Vorgabe von Tom
- Aufbau und Bedienlogik wie **Bambu Studio** (Werkzeugleiste, Reiter, Objektliste links, 3D-Ansicht Mitte, Einstellungen rechts, vertraute Begriffe); Tom und Hendrik sind das gewöhnt. Nur nachempfinden, **keine Bambu-Logos, -Icons, -Schriften oder -Bilder kopieren**, eigenes Branding.
- **Hell, leicht gebrochenes Weiß** (nicht beige, nicht grell), Akzente **Grün-Blau/Petrol** und **Orange bis Fuchsia-Orange**. **Dunkles Thema** zusätzlich, umschaltbar, Standard hell. Augenschonend.
- Name vorläufig `D5XSlicer`, Logo muss austauschbar sein. Farben und Logo dürfen sich am D5X-TC-Rendering orientieren, wenn es passt (Referenzbilder, falls vorhanden, im Projektordner `prusa-sponsoring/`; CAD-Farben sonst).
- Zusätzlich zu Bambu-Funktionen gibt es die D5X-Besonderheiten: Reiter "5 Achsen" (Kippwinkel, Überhang 45°, Machbarkeitsurteil, Animation Bett und Kopf), Farbeditor für 8 Werkzeuge (T0 bis T7) mit Mischung und Regler Farbtreue gegen Wechsel, KI-Teileauswahl per Klick mit benannten Teilen, Mehrdüsen-Zuordnung, Anteach-Assistent, Druckerzentrale mit zwei Kameras und "Drucken"-Knopf.

## Liefere
1. **Drei Varianten derselben Richtung** (z. B. "Bambu-nah", "Bambu-nah mit eigener Note", "etwas luftiger"), je mit Palette (Hexwerte hell und dunkel, Akzentwahl Petrol/Orange/Fuchsia-Orange), Schrift (frei lizenziert), Icon-Stil und **drei Logoideen**.
2. Je Variante Bildentwürfe hell und dunkel für: Startseite mit Druckerzentrale, Vorbereiten (3D-Ansicht mit Objektliste), Reiter "5 Achsen", Farbeditor, Teileauswahl per Klick, Anteach-Assistent, Vorschau, Gerät/Druckerzentrale.
3. Übersichtsbild `UEBERSICHT.png` zum schnellen Vergleichen (alle Varianten nebeneinander) und eine `VERGLEICH.md` (Wirkung, Lesbarkeit, Umsetzungsaufwand in wxWidgets, was ist aufwendig).
4. Design-Tokens als JSON je Variante (hell und dunkel), direkt als Theme einlesbar (wie D1).
5. Eine Liste, welche Bambu-typischen Bedienelemente ihr übernehmt, welche ihr bewusst anders löst.

## Nicht machen
Keine Bambu-Assets, keine Namen oder Logos von Bambu. Keine Rückfragen. Keine Auswahl für Tom treffen: Empfehlung nennen, Tom entscheidet.

## Abgabe
`Software/Slicer/02_ergebnisse/D2/` mit Bildern unter `bilder/`, `UEBERSICHT.png`, `VERGLEICH.md`, Token-JSON, `ERGEBNIS.md` mit Annahmen. Tom und Hendrik wählen am 2026-12-03 aus.
