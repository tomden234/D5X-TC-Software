# Prompt DT1: Digital-Twin-Kern (versandfertig)

Du bist Entwickler für Robotik-Kinematik, Geometrie und Simulation (Python). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md` und `Software/00_Gemeinsam/ANTWORTEN.md` (verbindliche Entscheidungen). Du stellst Tom keine Rückfragen: Was fehlt, schreibst du in `ERGEBNIS.md` unter "Offene Fragen" und arbeitest mit einer klar benannten Annahme weiter. Dieses Paket ist unabhängig vom Slicer-Code und startet sofort. Es ist die Grundlage für Erreichbarkeits- und Kollisionsprüfung im Slicer.

## Eingaben
- CAD-Daten und Stückliste im Projektordner `C:\Users\tomde\Nextcloud\Projektarbeit` (Unterordner suchst du selbst; Formate STEP/Fusion/STL; Stückliste mit Motoren). Fehlen Dateien oder sind sie nicht lesbar, melde das und baue den Twin mit klar markierten Platzhaltern (`"assumed": true`).

## Aufgabe
Baue ein Python-Paket `d5x_twin`, das den D5X-TC mathematisch und geometrisch abbildet und per Stückliste aktualisierbar ist:

1. **Maschinenbeschreibung (Schnittstelle I1).** Entwirf `d5x_machine.json` mit JSON-Schema: Position der 3 Türme, Armlängen, Gelenkgrenzen der Arme, Effektor-Geometrie, Bettgeometrie (rund, Ø 420 mm), **zwei Kippachsen des Betts** (Lage der Drehpunkte, Achsrichtungen, Reihenfolge, Winkelgrenzen, Aufbau kardanisch oder Parallelkinematik: aus dem CAD ablesen; Annahme ±30° je Achse), optional eine Drehung um die Bettmitte (aus dem CAD ablesen, sonst nicht vorhanden), Werkzeugversatz je Werkzeug 0 bis 7 (INDX), Bauraumgrenzen (Ø 420 mm, Höhe 500 mm), Kammer. Die Geometrie wird per Skript reproduzierbar aus dem CAD nach Netz konvertiert.
2. **Geometrie.** Volle CAD-Geometrie für Anzeige und Berechnung der Kopfneigung. Für schnelle Kollisionsprüfung daraus automatisch vereinfachte Hüllen ableiten (konvexe Zerlegung); beide Stufen umschaltbar. Die Vereinfachung darf nur zu streng sein, nie zu locker.
3. **Kinematik.** Delta-Vorwärts- und Rückwärtskinematik für die Werkzeugspitze. **Der Delta-Effektor selbst kippt** (kein eigener Kopfantrieb): berechne die erreichbare Neigung je Position aus Armlängen, Gelenkgrenzen und Armkollision; die Annahme ±15° ist nur ein Vergleichswert, das Ergebnis steht im Bericht. Umrechnung zwischen Bettkoordinaten (Z senkrecht zum Bett) und Weltkoordinaten bei beliebigen zwei Bettwinkeln und Kopfneigung; Werkzeugversatz je Werkzeug berücksichtigen (RTCP-Transformation).
4. **Erreichbarkeit.** `reachable(point_bed, normal_bed, bed_angles, tool)` liefert ja/nein plus Grund (Turmgrenze, Armwinkel, Gelenkgrenze, Singularität, Bauraum); `reachable_path(...)` prüft Bahnen mit einstellbarer Schrittweite. Singularitäten bei zwei Kippachsen (z. B. Gimbal-Lock) werden erkannt und gemeldet.
5. **Kollision.** Kopf, Effektor, Arme, Werkzeugwechsler gegen Kammer, Bett und ein bereits gedrucktes Teil (Dreiecksnetz in Bettkoordinaten). Bewährte Bibliothek (z. B. trimesh mit FCL/python-fcl); begründe die Wahl. Schnell genug für Prüfung entlang langer Bahnen; dokumentiere Messzeiten.
6. **Stückliste und Motoren.** Lies die Stückliste maschinenlesbar (CSV/Excel), ziehe Motordaten (Typ, Drehmoment, Strom, Spannung) und berechne daraus: maximale Beschleunigung und Geschwindigkeit der Kippachsen, **Positionsgenauigkeit der Kippachsen** (Schrittwinkel, Übersetzung, Mikroschritte) und **maximal zulässiges Gewicht** auf dem Bett. Wird die Stückliste geändert, berechnet der Befehl `d5x-twin update-bom` alles neu. Gib Änderungsideen als Liste aus (z. B. direkter Antrieb gegen Getriebe, stärkerer Motor).
7. **Simulation.** Bewegungssimulation (Zeitverlauf) für einen G-Code-Ausschnitt oder eine Bahnliste mit Bettwinkeln: Position, Winkel, Zeit, Kollisionen, Grenzverletzungen. Ausgabe als JSON und als Animation (Video oder interaktive Ansicht, z. B. trimesh/pyvista).
8. **Dienst-Schnittstelle.** Lokale HTTP-Schnittstelle (z. B. FastAPI) mit `POST /reachable`, `POST /collision`, `POST /simulate`, `GET /machine`, damit der Slicer den Twin ansteuern kann. Dokumentiere sie als OpenAPI-Datei.
9. **Tests.** pytest für Kinematik (Hin- und Rückrechnung), Erreichbarkeit an Grenzfällen, Kollision mit einfachen Würfeln und für die Stückliste-Berechnung mit einer Testdatei. Alles muss ohne Drucker laufen.

## Nicht machen
Kein Slicer-Code, keine Klipper-Anpassung. Keine erfundenen Maße: unbekannt heißt Platzhalter plus Eintrag in der Liste.

## Abgabe
Ordner `Software/Digital Twin/02_ergebnisse/DT1/` mit Paket, `d5x_machine.json`, `schema.json`, OpenAPI-Datei, Beispielskripten, Tests und `ERGEBNIS.md`: was fertig ist, was nicht, wie man testet, Platzhalter-Liste, berechnete Kopfneigung, Achsgenauigkeit, maximales Gewicht, Änderungsideen, Offene Fragen mit verwendeten Annahmen, Wünsche an die Schnittstellen I1 und I3. Arbeite auf Git-Branch `dt1-twin-kern`, lizenziere alles AGPL-3.0.
