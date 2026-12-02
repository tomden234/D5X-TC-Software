# Software (D5X-TC)

| Ordner | Inhalt |
| --- | --- |
| `00_Gemeinsam/` | Kontext, Entscheidungen von Tom (`ANTWORTEN.md`), Fragenkatalog |
| `Slicer/` | Orca-Fork `D5XSlicer`: `01_prompts/` (Aufgaben für KIs), `02_ergebnisse/` (ihre Ergebnisse) |
| `Digital Twin/` | Simulation von Mechanik, Motoren, Kollision: `01_prompts/`, `02_ergebnisse/` |
| `MASTER_PROMPT.md` | Ein Startprompt für jede KI: nimmt sich selbst das nächste freie Paket aus `AUFGABEN.md` |
| `AUFGABEN.md` | Übersicht aller Pakete mit Status; hier holen sich die KIs ihre Arbeit |

Quellcode liegt nicht hier, sondern in Git (GitHub privat plus lokale Kopie außerhalb von Nextcloud), siehe `ANTWORTEN.md`.
Ablauf: KI nimmt Paket aus `AUFGABEN.md`, liefert Ergebnis in `02_ergebnisse/`, Claude prüft.
