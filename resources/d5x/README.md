# resources/d5x – Ressourcen von D5XSlicer

Platz für Ressourcen des D5X-TC-Forks: Themes und Farbpaletten (AP3), Icons und Logos (AP3),
Hilfsdaten der D5X-Module (z. B. Maschinenbeschreibung, Schnittstelle I1).

Stand AP0: nur diese Datei. Zur Laufzeit liest noch nichts aus diesem Ordner.

## Hinweise
- Orca installiert den ganzen Ordner `resources/` (siehe `install(DIRECTORY ...)` im
  Haupt-`CMakeLists.txt`). Dieser Ordner landet daher auch ohne `D5X_ENABLE` im Installationspaket;
  das Programm selbst ändert sich dadurch nicht.
- Druckerprofile: Orca lädt Hersteller-Profile nur aus `resources/profiles/<Hersteller>.json` und
  `resources/profiles/<Hersteller>/`. Ob das D5X-TC-Profil dort als eigener Hersteller liegt
  (Vorschlag) oder hier, entscheidet AP1 (offene Frage AP0-F2 in `02_ergebnisse/AP0/ERGEBNIS.md`).
- Bilder und Icons nur mit geklärter Lizenz ablegen (AGPL-3.0-kompatibel).
