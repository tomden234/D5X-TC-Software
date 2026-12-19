# Prüfstand Detailerkennung (DTC)

Ein Programm, ein Fenster: prüft und verbessert die automatische Erkennung von
**Flächen, Rundungen, Löchern, Schrift und Logos** für den D5X-Slicer.
Läuft bis zu 12 h selbstständig und schreibt am Ende einen Bericht für die Projektarbeit.

## Start (Toms Laptop)

1. Ordner nach `C:\dev\d5x-pruefstand` kopieren (nicht im Nextcloud-Ordner laufen lassen, der Cache wird groß).
2. Einmalig, nur mit Toms Ja: `pip install numpy` (falls noch nicht da). Für echte Modelle zusätzlich `pip install thingi10k`.
3. Echte Modelle laden (nur mit Toms Ja): `python modelle_laden.py --anzahl 2000` → landen in `Downloads\D5X-Modelle` (Schätzung ca. 1–3 GB; das Gesamtpaket in `Downloads\D5X-Modelle-Rohdaten` darf danach weg).
4. Einmalig `Startmenue-Verknuepfung anlegen.ps1` ausführen (Rechtsklick > Mit PowerShell ausführen). Danach in der Windows-Suche **„Prüfstand“** eintippen und starten.
   Alternativ Doppelklick auf **`Pruefstand starten.bat`** (oder `python pruefstand.py --stunden 12`).

Das Fenster öffnet sich als eigenes App-Fenster (Edge). Schließen des Fensters stoppt nichts;
die Seite ist jederzeit wieder unter http://127.0.0.1:8765 erreichbar.

| Option | Bedeutung |
|---|---|
| `--stunden 12` | startet sofort mit dieser Laufzeit; ohne Angabe wählst du im Fenster 10 min bis 12 h und drückst **Starten** (änderbar während des Laufs) |
| `--kerne 7` | Anzahl Rechenprozesse (Standard: die Hälfte der Kerne) |
| `--im-hintergrund` | weiterlaufen, wenn das Fenster geschlossen wird (sonst endet alles mit dem Fenster) |
| `--kein-start` | nur Fenster, z. B. zum Markieren |
| `--synthetisch 800` | Testteile neu erzeugen (braucht `manifold3d`, sind schon dabei) |

## Fenster

- **Live:** aktuelles Modell in 3D (farbig nach Erkennung, Umschalter „Wahrheit“ bei Testteilen),
  Fortschritt, Restdauer, Bestwerte Training/Test, Genauigkeit je Klasse, Verlauf, schlechteste Fälle
  (anklicken = ansehen), Meldungen. Pause / Beenden + Bericht.
- **Markieren (Wahrheit):** ca. 30 Vorschläge (★). Modell ansehen, Häkchen setzen
  (Schrift, Logo, Rundungen, Anzahl Löcher). Speichert sofort in `markierungen.json`
  und fließt ab der nächsten Prüfung in die Bewertung ein.

## Was wo liegt

| Pfad | Inhalt |
|---|---|
| `pruefstand/erkennung.py` | die Erkennung (Referenz für den C++-Einbau in den Slicer) |
| `pruefstand/synth.py` | Testteile-Generator mit exakter Wahrheit je Dreieck |
| `pruefstand/bewertung.py` | IoU, Verwechslungsmatrix, Markierungen, Konsistenz |
| `pruefstand/abstimmung.py` | CMA-ES-Abstimmung über alle Kerne, Training/Test 70/30 |
| `pruefstand/bericht.py` | Bericht (HTML, druckbar als PDF) mit Methode und Grafiken |
| `modelle/synthetisch/` | 800 Testteile (STL + Wahrheit + Steckbrief) |
| `Downloads\D5X-Modelle\` | echte Modelle nach `modelle_laden.py` (mit `katalog.json`: Lizenz, Autor), wird automatisch gefunden |
| `modelle/eigene/` | hier eigene STL/3MF/OBJ ablegen, werden automatisch mitgeprüft |
| `ergebnisse/beste_parameter.json` | laufend gesicherter Bestwert (für den Slicer) |
| `ergebnisse/bericht.html` | Bericht nach Lauf-Ende |

## Klassen

FLAECHE (eben) · RUNDUNG (Verrundung/Hohlkehle, kleiner Radius) · LOCH (Bohrung inkl. Grund/Senkung) ·
SCHRIFT (nur die Buchstaben: Oberseite, Wände, Boden; eben oder gewölbt) · LOGO (Relief mit komplexer Kontur) ·
KRUEMMUNG (sonstige gewölbte Fläche).

## Danach

`beste_parameter.json` + `erkennung.py` sind die Vorlage für den Einbau in den Slicer (`C:\dev\D5XSlicer`).
Dort wird die Erkennung deutlich kleiner (feste Parameter, kein Prüfstand nötig).
