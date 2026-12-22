# DTC Control – Handy-App für DTC (5X)

Fertige PWA (installierbar über „Zum Startbildschirm hinzufügen“) plus Bauanleitung für die Android-APK (`capacitor/`).
Kein Build-Schritt, keine Fremd-Bibliotheken: reines HTML/CSS/JavaScript, spricht nur die Moonraker-Standard-API.

| Ordner/Datei | Inhalt |
|---|---|
| `index.html`, `manifest.webmanifest`, `sw.js` | App-Hülle, installierbar, offline-fähige Hülle |
| `js/app.js` | Kern: Verbindung, Seiten, Meldungen |
| `js/core.js`, `js/api.js`, `js/i18n.js` | Helfer, Moonraker (HTTP + WebSocket, Login einmal), Sprache |
| `js/modules/*.js` | Seiten = Module: Übersicht, Kamera, Werkzeuge, Dateien, Verlauf, Mehr. Neues Modul = neue Datei + Eintrag in `MODULE` (app.js) |
| `lang/de.json`, `lang/en.json` | alle Texte (Deutsch Standard, Englisch vorbereitet) |
| `css/app.css` | Petrol/Orange wie der Slicer, hell/dunkel automatisch oder fest |
| `icons/` | Logo wie der Slicer (SVG) + PNG 192/512/maskable |
| `deploy/nginx_dtc_control.conf` | Ausliefern am Mini-PC unter `http://<drucker>/dtc/` |
| `capacitor/` | APK: Konfiguration, package.json, Brücke für Dauer-Benachrichtigung, Bauanleitung |
| `test/sim_drucker.py` | Testumgebung: echtes Moonraker + nachgebildetes Klippy (Warteschlange, Licht, Verbindung weg) |
| `test/test_app_phantom.py` | Abnahmetest gegen den Phantom-Drucker (7 Tests), Bildschirmfotos in `test/bilder/` |

## Ausprobieren am Laptop (gegen den Phantom-Drucker)
```
cd <twin-ordner>
$env:D5X_APP_DIR = "<pfad>\handy-app"
python -m d5x_soak phantom --time-scale 20
```
Dann im Browser `http://127.0.0.1:7125/dtc/` öffnen (Handy-Ansicht: F12 → Gerätesymbol).
Am echten Handy nur, wenn der Phantom-Drucker im WLAN erreichbar ist (heute bindet er nur 127.0.0.1, mit Absicht).

## Funktionen
Fortschritt, Restzeit, Fertig-Uhrzeit, Schicht · Temperaturen (Düse aktives Werkzeug, Bett, Kammer) antippen = ändern ·
Werkzeuge T0–T9 (T0–T3 und T6–T9 Düsen, T4 leer, T5 Stift) mit Material/Farbe/Düse und „Spule leer“ (aus `d5x_ace`) · Kamera K1–K4 immer Livestream, Vollbild ·
Pause/Fortsetzen · Stopp mit Rückfrage · NOT-AUS mit zwei Bestätigungen · Licht an/aus (`LICHT_UMSCHALTEN`) ·
Dateien wählen und starten (Vorschaubild, Dauer) · Druckverlauf mit „Nochmal drucken“ · Meldungen über die App
(Pause, Abbruch, Fehler, fertig, Filament leer, Fehlererkennung, Drucker offline > 30 s) · Login nur einmal, kein PIN.

## Tom 22.12.: Startseite E
- Beim Drucken ohne Scrollen: Modell, Kamera, Fortschritt, Temperaturen, zehn Werkzeuge, Kameras, EIN Licht-Knopf, Pause/Stopp. Darunter Zeitleiste, Tempo, Kurve, Wartung.
- Ohne Druck: Warteschlange und letzte Dateien zum direkten Drucken.
- Beim Öffnen sofort der letzte Stand (`js/stand.js`), mit Hinweis bis verbunden.
- Druck während Druck stellt sich hinten an. Braucht am Drucker `[job_queue]` und `queue_gcode_uploads` in `moonraker.conf` (`klipper/moonraker.conf`). Weiterdrucken nur per Tipp („Bett leer?“), nie von selbst.

## Nachgebessert am 22.12. (Version 1.3.1)

- Neue Dateien vom Slicer erscheinen sofort auf der Startseite und unter „Dateien“.
- Die Zurück-Taste schließt das Vollbild bzw. führt zum Drucker zurück, statt die App zu verlassen.
- Verliert Moonraker die Verbindung zu Klipper, steht oben „getrennt“ statt des letzten Zustands.
- Doppeltipp startet keinen zweiten Dialog und stellt eine Datei nur einmal an.
- Ohne Verbindung steht in „Dateien“ und „Verlauf“ „Keine Verbindung zum Drucker“ statt „leer“.
- Tests dazu: `test/test_app_sim.py` (braucht `D5X_MOONRAKER`, `D5X_SIM_PYTHON`).
