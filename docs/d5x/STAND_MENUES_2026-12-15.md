# Stand Slicer-Menüs (2026-12-15, Menü-Thread)

Quelle: Toms Ankreuz-Wahl, `ankreuzen/slicer-menues-2026-12-14/ENTSCHEIDUNGEN.md`.

## Fertig (gebaut, eingecheckt)
- Einstellungsstufen: Schalter Einfach/Experte, Start Einfach, wichtige Experten-Optionen (Tempo erste Schicht, Stütz-Interface, Kühlung) in Einfach (`PrintConfig.cpp`, `SwitchButton.cpp`).
- Stützen-Standard Baum, Profilversion D5X 01.00.12.00.
- Menü 2, 3, 4, 17 liefert Orca schon (Reiter oben, ein Menü-Knopf, Einstellungen links, Dialog mit Reitern).

## Fertig, noch nicht gebaut/geprüft
- Startseite C: Standardseite = Vorbereiten (`AppConfig.cpp`; bestehende Konfig: Standardseite einmal von Hand umstellen).
- Web-Startseite mit Druckerkarte (`resources/d5x/web/d5x.js`, Variante B, bleibt als Rückfall).

## Offen
- Kleines „Zuletzt“-Fenster über Vorbereiten (Startseite C).
- Geteilter Slicen/Drucken-Knopf oben rechts (Seitenleiste, mit Vorbereiten-Thread abstimmen).
- Vorschau: Legende mit Zeit je Linienart, Werkzeugwechsel-Balken unten.
- Profil-Bibliothek (Karten), Fehler-Anzeige (rotes ! + Seitenleiste rechts), Kalibrier-Liste mit Status/Datum.
- Druckerkarte: Köpfe + Status (nach fester Düsenbelegung).
- Nichts am Bildschirm geprüft (braucht Toms Erlauben). Bau: VS-cmake, Ziel OrcaSlicer, `/m:2`.
