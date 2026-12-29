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
| `test/test_meldungen.py` | Meldungen vom Drucker bis zum Handy: Dauer, Knöpfe, Schalter, Zugang von außen, QR-Code |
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
Werkzeuge T0–T7 mit Dockplan (T0 0,25 mm, T1–T6 0,5 mm, T7 1,0 mm). Werkzeugdaten und das konfigurierte Stift-Dock liefert `d5x_ace`. Den Zeichenstift von Hand einsetzen. Kamera K1–K4 mit Livebild und Vollbild.
Pause/Fortsetzen · Stopp durch eine Sekunde Halten · Not-Aus mit zwei Bestätigungen · Licht an/aus (`LICHT_UMSCHALTEN`) ·
Dateien wählen und starten (Vorschaubild, Dauer) · Druckverlauf mit „Nochmal drucken“ · Meldungen über die App
(Pause, Abbruch, Fehler, fertig, Filament leer, Fehlererkennung, Drucker offline > 30 s) · Login nur einmal, kein PIN.

## B2 Kamera zuerst (Version 1.7.0)

- Beim Drucken kommen zuerst Livebild, Fortschritt und Kamerawahl. Unter Temperaturen, Tempo und dem Werkzeug am Kopf stehen Pause, Stopp und Not-Aus. Darunter folgen Zeitleiste, Temperaturkurve und Wartung.
- Ohne Druck folgen auf das Livebild der nächste Auftrag mit „Bett leer?“, die restliche Warteschlange und die Temperaturen.
- In der Fehleransicht wechselt der Kamerarücklauf zwischen der Schleife aus den letzten 15 Sekunden des Flugschreibers und dem Livebild.
- Beim Öffnen sofort der letzte Stand (`js/stand.js`), mit Hinweis bis verbunden.
- Druck während Druck stellt sich hinten an. Braucht am Drucker `[job_queue]` und `queue_gcode_uploads` in `moonraker.conf` (`klipper/moonraker.conf`). Weiterdrucken nur per Tipp („Bett leer?“), nie von selbst.

## Rettungs-Knopf (Version 1.5.0)

Nach einem Druckfehler oder Abbruch: zwei Fragen („Sitzt das Teil fest? Ist die Düse frei?“), dann ein Regler „Bis wohin
ist es gut?“ mit „Weiterdrucken“ oder „Rest ankleben“. Nichts startet ohne Tipp. Braucht den Drucker-Teil `d5x_resume`
(Zweig `klipper`); ohne ihn bleibt alles unsichtbar. Aus der Pause heraus beendet der Knopf erst den Druck, das Bett
bleibt warm.

## Meldungen direkt vom Drucker (Version 1.4.0)

- Der Drucker schickt Web-Push selbst (`deploy/d5x/watch/dtc_push.py` im Zweig `klipper`), auch wenn die App zu ist. Kein ntfy mehr.
- Meldung mit Kamerabild, Klartext und Knopf: „Weiter“ bei Pause, „Pause“ bei laufendem Druck, sonst nur „Ansehen“. Jeder Knopf gilt einmal und nur für diesen Halt.
- Zehn Ereignisse mit Schalter unter „Mehr“, dazu Nachtruhe (Fehler kommen trotzdem).
- Verbinden: QR-Code auf der PC-Seite (Karte „Meldung aufs Handy“). Einrichtung mit Tailscale: `deploy/d5x/ANSCHLUSS.md`, Zweig `klipper`.
- Ist die App offen, zeigt ein Fehlerfenster Bild, Ursache und was zu tun ist (`js/fehlerfenster.js`). Verbinden und Schalter: `js/push.js`.
- „Drucker nicht erreichbar“ kommt nach 30 s, weil ein Neustart von Klipper bis zu 20 s dauert. Ist der Drucker-PC aus, kann er nichts schicken.
- Tests: `test/test_meldungen.py` (12, mit nachgebildetem Push-Dienst, ohne Fenster). Messwerte und Bilder: `test/messung_meldungen_2212/`.

## Nachgebessert am 22.12. (Version 1.3.1)

- Neue Dateien vom Slicer erscheinen sofort auf der Startseite und unter „Dateien“.
- Die Zurück-Taste schließt das Vollbild bzw. führt zum Drucker zurück, statt die App zu verlassen.
- Verliert Moonraker die Verbindung zu Klipper, steht oben „getrennt“ statt des letzten Zustands.
- Doppeltipp startet keinen zweiten Dialog und stellt eine Datei nur einmal an.
- Ohne Verbindung steht in „Dateien“ und „Verlauf“ „Keine Verbindung zum Drucker“ statt „leer“.
- Tests dazu: `test/test_app_sim.py` (braucht `D5X_MOONRAKER`, `D5X_SIM_PYTHON`).

## Flugschreiber (ab 1.6.0)

Braucht am Drucker die Moonraker-Komponente `moonraker/d5x_flug.py` (nach `moonraker/components/` kopieren) und in der `moonraker.conf`:

```
[d5x_flug]
cameras: K1=http://127.0.0.1/webcam/?action=snapshot, K2=http://127.0.0.1/webcam2/?action=snapshot
```

Während eines Drucks liegen die letzten 2 Minuten im Speicher (`seconds`, `data_hz` 10, `image_hz` 2). Bei Fehler, Abschaltung, Abbruch oder Pause werden sie gespeichert (`keep` 5, bloße Pausen fallen zuerst raus). Die App zeigt nach einem Fehler einen Kurzbericht und den Film mit Werten und Kurve, unter „Verlauf“ alle Aufnahmen. „Daten für den Twin“ lädt die Aufnahme zum Abspielen in 3D herunter.

Grenzen: Kraft nur, wenn Klipper eine Waage meldet (`load_cell_probe.force_g`), und dann mit 10 Werten je Sekunde, jeder über 0,5 s gemittelt. Der Speicherbedarf hängt von der Bildgröße der Kameras ab (2 Bilder je Sekunde und Kamera über 2 Minuten sind 240 Bilder je Kamera). Am echten Drucker noch nicht probiert. Test: `handy-app/test/test_flugschreiber.py`.

### Stoß gespürt (ab 1.9.0)

Der Anstoß-Wächter in Klipper (`d5x_anstoss.py`, Issue 147 Punkt 19) spürt eine unerwartete Kraft am Kopf und ruft `d5x_flug_stoss` auf. Der Flugschreiber speichert dann 1 s später die letzten 2 Minuten, **der Druck und die Aufzeichnung laufen weiter**. Die App zeigt eine Karte mit dem Kamerabild vom Stoß, „Ansehen“ öffnet den Film an dieser Stelle.

Abschalten: „Nicht mehr warnen“ auf der Karte oder der Schalter unter „Mehr“ gilt am Drucker für alle Handys, mitgeschrieben wird weiter. Der Schalter „Stoß am Kopf gespürt“ in der Liste der Meldungen gilt nur für dieses Handy. Solange die Grenze nicht gemessen ist, steht das am Schalter und in jeder Meldung. Stöße fallen aus dem Speicher (`keep`) vor echten Fehlern heraus.
