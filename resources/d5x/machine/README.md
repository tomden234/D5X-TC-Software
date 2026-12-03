# resources/d5x/machine – Maschinenbeschreibung (Schnittstelle I1), Kopie

`d5x_machine.json` und `schema.json` sind **unveränderte Kopien** der Schnittstelle I1 aus dem
Digital-Twin-Paket DT1 (`Software/Digital Twin/02_ergebnisse/DT1/`). Sie liegen hier, damit der
Fork ohne Nextcloud geprüft werden kann (z. B. `tests/d5x/test_profiles.py` vergleicht das
Druckerprofil `resources/profiles/D5X/` mit diesen Werten) und damit spätere D5X-Module
(AP7/AP8) die Maschinendaten im Programmordner finden.

| Datei | Quelle | SHA-256 der Quelle (Stand AP1, 2026-12-02) |
| --- | --- | --- |
| `d5x_machine.json` | DT1, `schema_version` 1.0.0, CAD v12 Stand 01.12.2026 | `5ddf208e5f999ffa94fc0bf35545e68911b0e7f870235a029f7d496fe8cc22a2` |
| `schema.json` | DT1 | `4b68e959567b9b82f869119503f932d6460a27c89b069ab2c2be4dec4eb96421` |

Regeln:
- **Nicht von Hand ändern.** I1 ändert nur Tom (KONTEXT.md, Regel 4). Ändert DT1 die Datei,
  wird sie hierher kopiert; danach zeigt `tests/d5x/test_profiles.py`, ob das Druckerprofil
  nachgezogen werden muss (`python src/d5x/tools/make_profile_assets.py` erzeugt Bettform,
  Bettmodell und Textur neu).
- Liegt die Nextcloud-Quelle vor (Umgebungsvariable `D5X_I1_SOURCE` auf die Datei setzen), prüft
  der Test zusätzlich, dass die Kopie inhaltlich gleich der Quelle ist.
- Git speichert die Dateien mit LF; mit `core.autocrlf=true` stehen sie in der Arbeitskopie mit
  CRLF. Der Test vergleicht deshalb den JSON-Inhalt, nicht die Bytes.

## d5x_tilt_limits.json (AP10, keine I1-Datei)
Größte Kipprate des Betts über der Zuladung (Masse, Schwerpunkthöhe und -radius des gedruckten Teils),
berechnet mit der inversen Dynamik des Digital Twins (DT2) von `src/d5x/tools/make_tilt_limits.py`
(Bett kippt 0 → 30° → 0 in 4 Richtungen, Auslastung der Bettmotoren ≤ 1 mit Sicherheit 2). Der
Kipp-Slicer nimmt min(I1 `dynamics.planner.tilt_rate_max`, Tabellenwert); eine Zuladung, die das Bett
nicht mehr kippen kann (Tabellenwert 0), führt zum Rückfall auf 0° mit Support. Die Bettmotordaten sind
Platzhalter (DT1-F2, `assumed`); nach neuen Motordaten oder einer neuen Stückliste die Tabelle neu rechnen.
