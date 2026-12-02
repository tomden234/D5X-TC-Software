# HANDOFF – Stand für die nächste Arbeits-KI

Letzter Lauf: Claude Opus 5.5 auf Hendriks Laptop, 2026-12-02 (ca. 18:00–20:30). Grund des Anhaltens: kein Paket mehr bearbeitbar – die übrigen warten auf Toms Entscheidungen (D1-Auswahl, I3, Klipper-Variante), auf eine Build-Umgebung für C++ (AP0-F6) oder auf eine Download-Freigabe (KI-Modell AP5). Details und Fragen: `00_Gemeinsam/UEBERGABE_AN_CLAUDE.md`, `00_Gemeinsam/FRAGEN_OFFEN.md`.

## Wichtig zu wissen, bevor du anfängst
1. **Kein GitHub auf Hendriks Laptop.** Es gibt dort keine Zugangsdaten und kein `gh`. Arbeitskopien liegen außerhalb von Nextcloud:
   - `C:\dev\D5XSlicer` – Orca-Fork (Blobless-Clone von OrcaSlicer, Remote `upstream`), Branches `ap0-fork-setup`, `ap1-druckerprofil`
   - `C:\dev\d5x-twin` – Digital Twin (neues Repo), Branches `dt1-twin-kern`, `dt2-dynamik-live`
   - Sicherungen als `git bundle` in `Software/Backups/`.
2. **Die Maschine ist anders als in `KONTEXT.md` beschrieben**: Kopf = Hexapod-Delta mit 6 Wagen (der Effektor kippt selbst), Bett = 3-PRS-Parallelkinematik (3 Spindeln, kippt bis 30°, parasitäre Verschiebung bis 28 mm). Maßgeblich sind `Digital Twin/02_ergebnisse/DT1/d5x_machine.json` (I1) und `DT1/ERGEBNIS.md`.
3. **CAD-Erzeugungscode** (alle Maße, Studien `KONZEPT_v12`, `UMBAU_v12_0112`, `BETT_30GRAD_v12`, `DYNAMIK_v12`) liegt nur als `D5X-TC_v12_Code_Stand_0112.zip` in Hendriks Download-Ordner (Frage G-F3).
4. **C++ lässt sich auf Hendriks Laptop nicht bauen** (VS Insiders ohne MSVC). Python geht (venv außerhalb von Nextcloud anlegen).
5. Der Digital-Twin-Dienst (`d5x-twin serve`, 127.0.0.1:8765) ist die Prüfinstanz für alles, was den Drucker bewegt (Erreichbarkeit, Kollision mit CAD-Geometrie). Vorher einmal `d5x-twin convert-cad <STEP-Ordner>` ausführen (2 min).

## Erledigt in diesem Lauf (alle "zur Prüfung")
DT1, DT2, AP0, AP1, R1, D1. Prompts neu: AP1, AP2, AP3, AP4, AP5, AP7, AP11, DT2.

## Nächste Schritte (sobald entschieden)
- AP3 nach Toms Auswahl in D1 (D1-F1, D1-F2).
- AP2, AP4, AP7, AP11 sobald Orca gebaut werden kann (AP0-F6).
- AP5 nach Freigabe des Modell-Downloads (R1-F6).
- AP8/AP9 nach Festlegung von I3 und der Klipper-Variante (Prompts schreibt Claude); AP10/AP12 danach.
