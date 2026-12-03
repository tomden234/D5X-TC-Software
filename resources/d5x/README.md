# resources/d5x – Ressourcen von D5XSlicer

Platz für Ressourcen des D5X-TC-Forks: Themes und Farbpaletten (AP3), Icons und Logos (AP3),
Hilfsdaten der D5X-Module (z. B. Maschinenbeschreibung, Schnittstelle I1).

Stand AP1: `machine/` enthält eine unveränderte Kopie der Maschinenbeschreibung I1
(`d5x_machine.json`, `schema.json`, siehe `machine/README.md`). Zur Laufzeit liest noch nichts
aus diesem Ordner; `src/d5x/tools/make_profile_assets.py` und `tests/d5x/` nutzen die Kopie.

Stand AP12: `cmyk/` enthält die Schemas `filamentsatz.schema.json` und `farbloesung.schema.json`
(Arbeitsformate von AP12; Rezepte werden im AP4-Format `d5x.mix_recipes` ausgetauscht) sowie zwei
Standard-Filamentsätze (`filamentsatz_cmykw_standard.json`,
`filamentsatz_cmykw_rgb_standard.json`; Farben und Deckkraft angenommen, bis kalibriert).
Beschreibung: `docs/d5x/CMYK_FARBDRUCK.md`.

## Hinweise
- Orca installiert den ganzen Ordner `resources/` (siehe `install(DIRECTORY ...)` im
  Haupt-`CMakeLists.txt`). Dieser Ordner landet daher auch ohne `D5X_ENABLE` im Installationspaket;
  das Programm selbst ändert sich dadurch nicht.
- Druckerprofile: Orca lädt Hersteller-Profile nur aus `resources/profiles/<Hersteller>.json` und
  `resources/profiles/<Hersteller>/`. Das D5X-TC-Profil liegt deshalb als eigener Hersteller in
  `resources/profiles/D5X.json` und `resources/profiles/D5X/` (AP1, AP0-F2 Variante A;
  Beschreibung in `docs/d5x/DRUCKERPROFIL.md`).
- Bilder und Icons nur mit geklärter Lizenz ablegen (AGPL-3.0-kompatibel).
