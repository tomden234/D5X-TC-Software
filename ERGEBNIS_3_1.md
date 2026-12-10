# ERGEBNIS 3.1 – Handy-App „DTC Control“ (DTC (5X))
Stand 09.12.2026. Ordner `handy-app/` (Beschreibung `handy-app/LIESMICH.md`).

**Fertig als PWA** (installierbar, Deutsch, Englisch vorbereitet, hell/dunkel automatisch oder fest, Look „Bambu-Karte“ in Petrol/Orange, Logo wie der Slicer, modular: jede Seite ist ein Modul):
Übersicht mit Livebild, großem Fortschritt, Restzeit + Fertig-Uhrzeit, Schicht, Temperaturen (antippen = ändern), aktivem Werkzeug ·
Kamera K1–K4 immer Livestream, Umschalter, Vollbild (Stream nur, solange sichtbar) · Werkzeuge T0–T7 (Temperatur, Material/Farbe/Düse, Spule leer) ·
Dateien wählen + starten (Rückfrage „Bett frei?“) · Druckverlauf + „Nochmal drucken“ · Pause/Fortsetzen · Stopp mit Rückfrage ·
**NOT-AUS mit zwei Bestätigungen** · Licht an/aus · Meldungen über die App (Pause, Abbruch, Fehler, fertig, Filament leer, Fehlererkennung, offline > 30 s, Testmeldung) ·
Login nur einmal (Moonraker-Benutzer, gemerkt per Refresh-Token), **kein PIN**; im Heimnetz ohne Anmeldung.

**Abnahme gegen den Phantom-Drucker** (`handy-app/test/test_app_phantom.py`, Chrome ohne Fenster, Handy-Größe): **7 von 7 grün** –
verbindet ohne Eingabe, Datei starten → Fortschritt/Restzeit/Werkzeug, Pause → Meldung kommt → Fortsetzen, Livestream K1–K4 (K2, K4 Bild da),
Temperatur T5 ändern wirkt im Drucker, Licht schaltet, hell/dunkel, Testmeldung, Stopp (Nein = läuft weiter, Ja = abgebrochen + Meldung), Verlauf,
NOT-AUS (zweite Bestätigung Nein = nichts, beide Ja = Drucker „shutdown“). Bildschirmfotos: `handy-app/test/bilder/`.

**Android-APK:** Konfiguration, Brücke (Dauer-Benachrichtigung mit Balken/Restzeit, Meldungen im Hintergrund) und Bauanleitung in `handy-app/capacitor/`.
**Nicht gebaut**, weil dafür Node.js, Android Studio und Paket-Downloads nötig sind (nur nach Toms Ja). Capacitor 8 (7 ist seit 08.12.2026 ohne Support).

**Am Mini-PC:** `deploy/nginx_dtc_control.conf` → App unter `http://<drucker>/dtc/`. Für die APK steht `cors_domains` schon in `klipper/moonraker.conf`.
**Grenzen:** Eine reine PWA meldet nur, solange sie offen oder im Hintergrund noch aktiv ist; dauerhafte Meldungen bei geschlossener App kann erst die APK. Fernzugriff später über Tailscale (nur nach Toms Ja).
