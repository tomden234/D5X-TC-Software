# Prompt DT2: Dynamik, Druckvorschau und Live-Anbindung (versandfertig)

Du bist Entwickler für Robotik-Simulation und Drucker-Kommunikation (Python). Lies zuerst `Software/00_Gemeinsam/KONTEXT.md`, `Software/00_Gemeinsam/ANTWORTEN.md` (verbindlich) und das Ergebnis von DT1: `Software/Digital Twin/02_ergebnisse/DT1/ERGEBNIS.md` samt Code in `DT1/code/` (Paket `d5x_twin`). Du stellst Tom keine Rückfragen: Was fehlt, steht in `ERGEBNIS.md` unter "Offene Fragen" mit einer klar benannten Annahme. Hardware-Maße nie erfinden (Platzhalter `assumed: true`).

## Ziel
DT1 kann Lagen, Erreichbarkeit und Kollision. DT2 macht daraus eine dynamische Simulation und verbindet den Twin mit dem (späteren) echten Drucker.

## Aufgaben
1. **Dynamik.** Starrkörpermodell von Kopf (Hexapod) und Bett (3-PRS) mit Massen und Trägheiten aus den CAD-Netzen (`parts.json` von `convert-cad`) und Dichten aus der Stückliste (wie `bom.py`). Inverse Dynamik je Bahnpunkt: Wagen- und Schlittenkräfte, Motormomente, Armkräfte (Zug/Druck je Gelenk). Prüfe gegen Motorkennlinien (Modell aus `bom.py`) und melde Grenzverletzungen. Vergleiche mit DYNAMIK_v12 (CAD-Code-Zip) und nenne Abweichungen.
2. **Zeitplanung wie Klipper.** Bahnplanung mit Beschleunigung, Square-Corner-Velocity und Lookahead für Bettkoordinaten; Ausgabe Zeitverlauf je Achse (6 Wagen, 3 Schlitten). Ersetzt das einfache Trapezmodell in `simulate.py` (rückwärtskompatibel).
3. **Druckvorschau.** Interaktive 3D-Ansicht (z. B. pyvista oder HTML mit three.js aus Python erzeugt) mit CAD-Körpern, Bahn, Kollisions- und Grenzmarkierung, Zeitregler. Eine Datei, die Tom ohne Installation öffnen kann (HTML), ist Pflicht.
4. **Live-Anbindung (nur lesend + Trockenlauf).** Moonraker-Client (`/printer/objects/query`, Websocket-Subscriptions) liest Wagen-/Schlittenpositionen und Status und zeigt den Twin synchron an. Schreibende Befehle nur im Trockenlauf-Modus (keine Heizung, keine Extrusion, konservative Grenzen) und nur nach Prüfung im Twin. Tests gegen einen Moonraker-Mock (lokaler Testserver), da kein Drucker existiert.
5. **Schnittstelle.** Erweitere den HTTP-Dienst um `POST /dynamics` und `GET /live/state`; OpenAPI-Datei aktualisieren. I1 nur erweitern (neue optionale Felder), nie brechen; Wünsche an I1/I3 als "Schnittstellenwunsch".
6. **Tests.** pytest für Dynamik (Ruhelage: Kräfte = Gewicht; Vergleich mit DT1-Statik in `bom.py`), Zeitplanung (Grenzfälle), Live-Client gegen Mock.

## Nicht machen
Kein Slicer-Code, keine Klipper-Konfiguration, keine Bewegung echter Hardware ohne Trockenlauf.

## Abgabe
`Software/Digital Twin/02_ergebnisse/DT2/` mit Code (Erweiterung von `d5x_twin`, Branch `dt2-dynamik-live`), Vorschau-HTML, Bildern unter `bilder/`, `ERGEBNIS.md` (fertig, nicht fertig, wie testen, Testergebnisse, Schnittstellen, Offene Fragen und Annahmen, Pull Request). Lizenz AGPL-3.0, Code Englisch, Berichte Deutsch.
