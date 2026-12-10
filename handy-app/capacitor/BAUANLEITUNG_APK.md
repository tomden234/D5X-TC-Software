# DTC Control als Android-APK bauen (Capacitor)

Die App ist eine fertige PWA (Ordner `handy-app/`). Die APK ist dieselbe App in einer Android-Hülle
und kann zusätzlich **Dauer-Benachrichtigung mit Balken/Restzeit** und **Meldungen im Hintergrund**.
Gebaut wurde die APK hier **nicht**: das braucht Node.js, Android Studio/SDK und Paket-Downloads, und
Installationen gibt es nur nach Toms ausdrücklichem Ja (Annahme A-3.1-1).

## Was installiert werden muss (nur nach Toms Ja)
1. Node.js LTS (≥ 20) – https://nodejs.org
2. Android Studio (enthält SDK + JDK 21) – https://developer.android.com/studio
3. Im Ordner `handy-app/capacitor/`: `npm install` (lädt Capacitor 8 + 2 Plugins; Capacitor 7 ist seit 08.12.2026 ohne Support, vor dem Bauen auf npm prüfen, ob schon 9 aktuell ist)

## Bauen
```
cd handy-app/capacitor
npm install
npx cap add android            # nur beim ersten Mal, legt android/ an
npm run apk                    # kopiert die App nach www/, synchronisiert, baut
```
Ergebnis: `android/app/build/outputs/apk/debug/app-debug.apk` → aufs Handy kopieren, „Unbekannte Apps installieren“
für den Dateimanager erlauben, antippen (Sideload, kein Play Store).

## Einmalig in Android Studio (android/)
- `AndroidManifest.xml`: Rechte `POST_NOTIFICATIONS`, `FOREGROUND_SERVICE`, `FOREGROUND_SERVICE_DATA_SYNC`, `INTERNET`.
- Kleines Benachrichtigungs-Symbol `ic_stat_dtc` (weiß, aus `icons/logo.svg` über *New → Image Asset → Notification Icons*).
- App-Symbol aus `icons/icon-512.png` / `icon-maskable-512.png` (*Image Asset → Launcher Icons*).
- `index.html`: die Zeile für `capacitor/native-bruecke.js` setzt `npm run www` (Datei `www.js`) seit 10.12.2026 selbst ein.
  `www.js` ersetzt den alten Einzeiler, der unter Windows den Ordner `capacitor/` in sich selbst kopieren wollte (**nicht getestet**, kein Node auf Hendriks PC).

## Erster Start am Handy
Adresse des Druckers eingeben (z. B. `http://dtc.local` oder die IP des Mini-PCs), bei Bedarf Benutzer/Passwort.
Danach merkt sich die App das Gerät, **kein PIN**. Moonraker muss die APK zulassen: `cors_domains` mit
`https://localhost` steht schon in `klipper/moonraker.conf`.

## Fernzugriff später
Nur über Tailscale (Installation nach Toms Ja). Dann in der App die Tailscale-Adresse eintragen. Nichts offen ins Internet.
