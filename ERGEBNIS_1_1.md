# ERGEBNIS 1.1 – Fixes (DTC (5X), Hendrik Schuster & Tom Denner)
Stand 09.12.2026. Basis: Twin-Snapshot `v15-kameras` und Slicer-Snapshot aus `STAND\quellcode\`. Code als Patch in `patches/`.

| Fehler | Ursache | Lösung | Test |
|---|---|---|---|
| Testdruck hängt am Druckende | Der Phantom-Drucker hielt den Auftrag im Zustand „printing“, bis die (langsame) Prüfung fertig war. Bei 25 % CPU-Takt dauerte das Minuten, der nächste Upload vom Slicer bekam 409. | Druckende sofort „complete“; die Prüfung läuft danach weiter (Zustand „fertig, Prüfung läuft“), Bericht + Meldung kommen nach. Nach Neustart wird eine offene Prüfung als „abgebrochen“ markiert. (`d5x_soak/phantom.py`) | `test_print_end_does_not_wait_for_the_check` |
| Fühler-Aussetzer / M190 wartet ewig | Das Heizmodell regelte die *wahre* Temperatur, die Anzeige hatte aber ±1,5 K Fühlerversatz. M190 (1 K Toleranz) wurde nie erreicht. | Regelung auf den angezeigten Wert (`goal = target − Fühlerversatz`), wie ein echter Regler. (`d5x_soak/realism.py`) | `test_heater_display_settles_on_target_despite_sensor_error` |
| Slicer-Senden | Folgefehler des Hängers (409 beim zweiten Upload). Upload + `print=true` + Rückfall `/printer/print/start` geprüft. | – | `test_upload_and_print_like_orca` grün |
| Weißer Dialog | Dienst-Fenster (WebView) zeigte vor dem Laden weiß; Anteach- und Farb-Dialog riefen das Theme nicht auf. | WebView mit Theme-Hintergrund + Platzhalterseite, URL erst danach laden, Fehlerseite „Dienst läuft nicht“; `UpdateDlgDarkUI` in Service-, Anteach- und Farbdialog. (`ServiceDialog.cpp/.hpp`, `AnteachDialog.cpp`, `ColorToolsDialog.cpp`) | Slicer hier **nicht gebaut** → am Laptop ansehen |
| Twin-Ruckeln | Die sichtbare Geräteseite rechnete zusätzlich die Kamerabilder (GPU-Rücklesen). | Kamerabilder nur noch aus dem Hintergrund-Renderer (`headless_cams`); die Seite zeigt nur die 3D-Ansicht. Abschaltbar mit `D5X_CAMS_IN_PAGE=1`. | Phantom-Tests grün |

**Offen:** FPS-Messwert vorher/nachher wurde hier nicht gemessen (kein Laptop, Headless-Messung ist nicht aussagekräftig) → Messschritt in `EINSPIELEN_AM_LAPTOP.md`. Zusätzlich gilt Toms Hinweis: Laptop auf „Extreme Performance“ und Netzteil.

**Tests Twin gesamt:** 169 grün, 5 übersprungen. Rot sind 4 Tests, die schon im unveränderten Snapshot rot sind (`test_print_history_metadata_pause_cancel`, `test_camera_calibration` (K1: 12,7 mm statt < 5 mm), `test_pause_while_waiting_over_the_bed_parks_at_once`, `test_no_module_talks_to_moonraker`). Ein weiterer (`test_pause_from_a_fault_parks_the_head[nozzle_clog]`) war nur unter Volllast rot und läuft einzeln grün.
