# Touch-Druckerzentrale (13,3-Zoll-Display)

Eine einzelne Webseite im Stil V3, zusätzlich zu Mainsail (D2-F9). Sie spricht direkt mit Moonraker und lädt nichts aus dem Internet.

**Kann:** zwei Kameras (antippen = groß), Temperaturen, Werkzeuge T0 bis T7, Position, Abfallbehälter, Datei drucken, Pause, Fortsetzen,
Abbrechen, Not-Stopp (sofort, ohne Rückfrage). **Kann absichtlich nicht:** Achsen fahren, referenzieren, heizen.

## Auf dem Drucker einrichten (noch nicht auf echter Hardware ausgeführt)
1. Ordner `touch_hub` in den Ordner von Mainsail kopieren, meist `~/mainsail/touch_hub`. Ein Mainsail-Update kann ihn löschen, dann neu kopieren.
2. `http://<Drucker>/touch_hub/index.html` öffnen. Für den Vollbildstart am Display: `chromium --kiosk http://localhost/touch_hub/index.html`.

Optionen in der Adresse: `?theme=dark`, `?theme=light`, `?lang=en`, `?printer=http://host:port` (andere Adresse. Moonraker muss die
Herkunft dann in `cors_domains` erlauben).

Der Not-Stopp auf dem Bildschirm ersetzt **keinen** echten Not-Aus-Schalter.
