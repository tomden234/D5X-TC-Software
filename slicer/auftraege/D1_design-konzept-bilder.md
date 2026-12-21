# Prompt D1: Design-Konzept mit Bildvorschlägen (versandfertig)

Du bist UI/UX-Designer und kannst Bilder erzeugen (oder per Bildgenerator-Prompts liefern, falls du selbst keine Bilder erzeugen kannst). Lies zuerst `Software/doku/gemeinsam/KONTEXT.md` und `Software/doku/gemeinsam/ANTWORTEN.md`. Du stellst Tom keine Rückfragen; Unklares kommt als Annahme in den Bericht.

## Ziel
Tom will einen Slicer mit komplett eigenem Design, den er täglich nutzt. Du lieferst fertige Bildvorschläge, aus denen Tom nur noch auswählt.

## Vorgaben von Tom
- Stil umschaltbar, Standard hell, mit Bronze-Tönen, augenschonend; zusätzlich ein dunkles Thema.
- Farben und Logo aus dem Rendering des D5X-TC ableiten. Referenzbilder: `prusa-sponsoring/D5X-TC_v12_Rendering_vorne-links.png` und `D5X-TC_v12_Rendering_vorne-rechts.png` im Projektordner.
- Komplett eigenes Aussehen, Startseite zuerst; spätere Bereiche folgen.
- Vorläufiger Name: D5XSlicer (Logo muss mit anderem Namen austauschbar sein).
- Funktionen, die in der Oberfläche vorkommen: Startseite mit Druckerzentrale (Status, Temperaturen, zwei Kamerabilder, "Drucken"-Knopf), 3D-Ansicht mit Modell, Reiter "5 Achsen" (Kippwinkel-Vorschlag änderbar, Überhangswinkel 45°, Machbarkeitsurteil, Animation von Bett und Kopf), Farbeditor für 8 Werkzeuge (Palette, Farbmischung, Regler Farbtreue gegen Wechsel), Teileauswahl per Klick mit benannten Teilen, Reiter "Automatisch orientieren", Mehrdüsen-Zuordnung, Anteach-Assistent (INDX-Punkte anfahren), Einstellungen.

## Liefere
1. Drei komplett verschiedene Stilrichtungen (z. B. warm-bronze/hell, technisch-nüchtern, Werkstatt) als Moodboard mit Farbpalette (Hexwerte), Schrift, Icon-Stil, Logoideen.
2. Je Stilrichtung Bildentwürfe für: Startseite, 3D-Arbeitsansicht, Reiter "5 Achsen", Farbeditor, Druckerzentrale, Anteach-Assistent. Mindestens 3 Varianten pro Bildschirm.
3. Eine Vergleichstabelle der Stilrichtungen (Wirkung, Lesbarkeit, Aufwand der Umsetzung im Orca-Fork, wxWidgets-Grenzen).
4. Für jede Richtung ein Design-Token-Set (Farben, Abstände, Schriftgrößen) als JSON, das später direkt als Theme eingelesen werden kann.

## Hinweise
Orca ist eine wxWidgets-Anwendung; Entwürfe sollen umsetzbar bleiben (keine Layouts, die ein neues UI-Framework verlangen). Kennzeichne Elemente, die aufwendig wären.

## Abgabe
`Software/slicer/ergebnisse/D1/` mit Bildern (PNG), `MOODBOARDS.md`, `VERGLEICH.md`, Token-JSON je Richtung, `ERGEBNIS.md` mit Annahmen. Tom wählt danach aus; Claude legt ihm die Bilder vor.
