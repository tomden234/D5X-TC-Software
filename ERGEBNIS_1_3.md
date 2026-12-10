# ERGEBNIS 1.3 – Düsenwahl + Detailerkennung (DTC (5X))
Stand 09.12.2026. Neues C++-Modul `src/d5x/purpose/` (Patch `patches/slicer-d5x_2026-12-09.patch`), Beschreibung `docs/d5x/ZWECK_DUESEN.md`.

- Zwecke A2: Außenwand, Innenwand, Füllung, Kleine Details, Stütze, Stütz-Interface → Orca-Optionen je Zweck (1-basiert).
- Standardbestückung A3: T0 1,0 · T1–T6 0,5 · T7 0,25.
- Vorschlag aus der Detailerkennung ab **80 %** Sicherheit, darunter neutral; Klick bestätigt oder ändert (Zustände Vorschlag/neutral/bestätigt/geändert).
- Fehlt die Düse: nächste passende mit Warnung (A6).
- Wechsel innerhalb der Schicht nur bei Zeitgewinn (> 13 s pro Wechsel) oder Zwang (Farbe/Material).
- Tests: `d5x_purpose_test` **47 ok, 0 Fehler** (g++ 16.2, C++17). CLI `d5x_tool_events`.
- **Offen (Laptop):** Einbau in den Reiter „Werkzeugköpfe“ und Schreiben der Optionen beim Slicen (Stellen in `ZWECK_DUESEN.md`), dann Gegenprobe mit Beispielmodell und G-Code-Auszug. Hier nicht baubar.
