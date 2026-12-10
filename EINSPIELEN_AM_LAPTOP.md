# Einspielen am Laptop – DTC (5X), Stand 09.12.2026 (Teil 1, Teil 2 inkl. Abgleich, Teil 3, Kameras)
Für Tom. Reihenfolge von oben nach unten. **[Ja nötig]** = Download oder Installation, nur nach Toms ausdrücklichem Ja.
Alles liegt in `Übergabe fable/JETZT/ergebnisse/`. Code kommt als Patch (`patches/`) oder als Ordner.

## A. Twin (Branch `v15-kameras`, Ordner `C:\dev\d5x-twin`)
1. Neuen Branch anlegen, z. B. `git switch -c hendrik-2026-12-09`, dann `git apply --whitespace=nowarn <ergebnisse>\patches\twin_v15-kameras_2026-12-09.patch`.
   Enthält: Druckende ohne Warten auf die Prüfung (1.1), Heizungsmodell regelt auf den Anzeigewert (1.1), Kamerabilder nur im Hintergrund (1.1),
   Twin 12 000 mm/s² (1.2), Düsen-XY-Prüfung + Pause/M600 in der Zeitleiste (1.5, 2.2), K2 neu + K4 (Kameras), `LICHT`/`LICHT_UMSCHALTEN`/`D5X_NOTAUS`
   im Phantom, App-Auslieferung unter `/dtc` (Umgebungsvariable `D5X_APP_DIR`).
2. Tests: `python -m pytest -q` → erwartet 169+ grün; die 4 schon vorher roten Tests (siehe ERGEBNIS_1_1) bleiben rot.
3. **FPS-Messung (1.1, offen):** Laptop auf „Extreme Performance“ + Netzteil. Phantom starten, Seite `http://127.0.0.1:7125/` 1× Tempo,
   Anzeige „Bilder/s“ ablesen. Vorher (alter Branch) und nachher notieren, in ERGEBNIS_1_1 eintragen. Ziel ≥ 30.
4. Station sichtbar machen (aus `twin-patch/EINBAU_TWIN.md` Schritt 2 + 4): Körper der Station in der Szene, Pin blinkt bei Kontakt, Messwert-Anzeige.

## B. Slicer (Toms Slicer-Checkout)
5. `git apply <ergebnisse>\patches\slicer-d5x_2026-12-09.patch` (Ordner `src/d5x`, `resources/d5x`, `resources/profiles/D5X`).
   Enthält: Dialoge im Theme (1.1), Profil 20 000 mm/s² (1.2), Kameras im Maschinen-JSON, neues Modul `src/d5x/purpose/` (1.3–1.5).
6. Bauen wie gewohnt (`docs/d5x/BUILD.md`), Tests `d5x_purpose_test` (47 ok) und die bisherigen D5X-Tests.
7. Ansehen: Service-Dialog im Dunkel-Modus (kein Weiß), Anteach- und Farbdialog.
8. Einbau in die Oberfläche nach `docs/d5x/ZWECK_DUESEN.md`: Zeilen je Zweck im Reiter „Werkzeugköpfe“, Optionen beim Slicen schreiben,
   Zeitleiste/Marker der Ereignisse in der Vorschau. Gegenprobe: Beispielmodell → Vorschlag → Änderung → G-Code-Auszug (`T`-Befehle, `;TYPE:`).
9. Senden an den Phantom-Drucker: Gerät `127.0.0.1:7125`, zwei Drucke nacheinander → beide starten (kein 409 mehr).

## C. Klipper/Kalico in der VM (Teil 2, Cloud + Abgleich)
10. Schritte 0–5 aus `EINSPIELEN_TEIL2_CLOUD.md` (unverändert gültig). Dazu neu:
    - `klipper/d5x_bedienung.cfg` nach `~/printer_data/config/` (wird von `printer.cfg` eingebunden).
    - `klipper/moonraker.conf` ersetzt den STAND-Entwurf; `moonraker_webcams.conf`, `moonraker_d5x.conf` daneben.
    - `klipper/crowsnest.conf` nach `~/printer_data/config/` (Gerätepfade `ls /dev/v4l/by-id/` eintragen).
    - Test im Ordner `ergebnisse/`: `python -m pytest -q tests` → **65 passed**.
    - In der VM: `LICHT`, `LICHT_UMSCHALTEN`, `D5X_RUNOUT HEAD=3` (Ersatzkopf), `D5X_RUNOUT HEAD=2` ohne Ersatz (Pause), `D5X_NOTAUS`.

## D. Handy-App „DTC Control“ (3.1)
11. Am Laptop gegen den Phantom: `$env:D5X_APP_DIR="<ergebnisse>\handy-app"`, Phantom starten, Browser `http://127.0.0.1:7125/dtc/`.
    Abnahmetest: im Twin-Ordner `python -m pytest -q <ergebnisse>\handy-app\test\test_app_phantom.py` → 7 grün (braucht `playwright`, ist in der Twin-Umgebung).
12. Am Handy im WLAN: nur wenn der Phantom/Drucker im WLAN erreichbar ist. Phantom bindet mit Absicht nur 127.0.0.1;
    am echten Drucker: App-Ordner auf den Mini-PC, `deploy/nginx_dtc_control.conf` in nginx, Aufruf `http://<drucker>/dtc/`, „Zum Startbildschirm“.
13. **[Ja nötig]** Android-APK: Node.js + Android Studio + `npm install` (Capacitor 8). Anleitung `handy-app/capacitor/BAUANLEITUNG_APK.md`.
14. **[Ja nötig]** Fernzugriff später über Tailscale.

## E. Kameras K2/K4
15. Lage im CAD prüfen (`kameras/ERGEBNIS_KAMERAS.md`): K2 an der Rahmenecke Turm B (nicht Turm-Innenfläche), K4 links neben T0, Abstand zum Kopf.
16. Stückliste ergänzen (Tabelle dort), nichts bestellen ohne Tom.
