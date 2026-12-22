# Paket S: Meldungen in der eigenen App

Auswahl von Tom (22.12.2026): 1B, 2B, 3C, 4A, 5A. Keine Kommentare.
Die Bilder sind Entwürfe mit Testbild, keine Screenshots der App.

![Auswahl](0_uebersicht.png)

## 1B Meldung am Handy

![Meldung](1_meldung.png)

- Titel („Druck pausiert“), Klartext mit Grund und Fortschritt, großes Kamerabild, zwei Knöpfe.
- Pause: Knöpfe **Weiter** und **Öffnen**. „Weiter“ nur, wenn Fortsetzen möglich ist, nicht bei Fehler oder Not-Aus.
- Unsere Lesart (nicht von Tom neu entschieden): läuft der Druck noch (Fund der Erkennung, „nur melden“), bleibt der Knopf **Pause** vom 21.12. (09 C) plus **Öffnen**.
- „Weiter“ ruft `/printer/print/resume`. Das geht nur, wenn das Handy den Drucker erreicht. Sonst muss die App das sagen und nicht so tun, als wäre es gelaufen.
- Android zeigt großes Bild und Knöpfe in der aufgeklappten Meldung, eingeklappt ist sie klein.

## 2B Ereignisse

![Ereignisse](2_ereignisse.png)

| Ereignis | ab Werk | Stand heute |
|---|---|---|
| Druck fertig | an | App und Drucker |
| Fehler / Not-Aus | an | App und Drucker |
| Pausiert, du musst was tun | **an** (heute in der App aus) | App und Drucker |
| Erste Schicht fertig | an | nur App |
| Filament leer | an | nur App |
| Fehlererkennung (Kamera) | an | App und Drucker |
| Druck gestartet | aus | neu |
| Abgebrochen | aus | nur App |
| Drucker nicht erreichbar | aus | nur App. Bei Web-Push kann ein ausgeschalteter Drucker nichts senden |
| Wartung fällig | aus | App und Drucker |

- Alle Schalter bleiben in „Mehr“. Nachtruhe wie heute, Fehler kommen trotzdem.
- Der Sendedienst muss die Schalter und die Nachtruhe jedes Handys kennen (mit der Anmeldung speichern), weil die App zu ist.

## 3C Fehlerfenster in der App

![Fehlerfenster](3_fehlerfenster.png)

- Fenster von unten über der abgedunkelten Startseite, oberer Rand orange.
- Titel, Grund, was zu tun ist, Kamerabild, Knöpfe **Weiter**, **Kamera**, **Stopp**.
- Stopp absichern wie an den anderen Stellen der App.
- Fenster lässt sich schließen, die Pause bleibt.

## 4A Weg: Web-Push

![Weg](4_weg.png)

Drucker (Mini-PC) → Internet → Push-Dienst des Browsers (bei Chrome: Google) → Handy, auch wenn die App zu ist. Keine APK, kein Firebase-Konto, kein ntfy.

- Sendedienst am Drucker (VAPID-Schlüssel dort erzeugen, nie ins Repo), Anmeldungen speichern, abgelaufene löschen.
- `sw.js` hat noch keinen `push`-Empfang. `notificationclick` um `weiter` ergänzen.
- Anmelden geht nur über **HTTPS**, geplant mit Tailscale. Die ganze App samt Moonraker-API und WebSocket muss dann über diese eine Adresse laufen. Dabei prüfen, dass Moonraker den Zugriff nicht einfach als „lokal, also vertraut“ durchlässt.
- Die Meldung selbst ist klein (etwa 4 KB). Das Bild wird als Adresse mitgeschickt und vom Handy beim Drucker geholt, braucht also Tailscale auch unterwegs.

Heutiger Stand der Absender (geprüft am 22.12.):

- Klipper-Installation (`klipper`, 6aef6b5): `notify()` in `deploy/d5x/watch/dtc_watch.py` schickt ntfy (fertig, Fehler, Pause, Erkennung, Wartung, Test).
- `arbeitsstand`: `moonraker/d5x_komfort.py` hat `notify()` mit ntfy und Ereignis `d5x:alert`. In der Installation auf `klipper` ist diese Komponente nicht eingebunden, und die App hört `d5x:alert` nicht.
- Ein Sendeweg für beide, ntfy in beiden entfernen (auch Einstellungen und Texte in `deploy/d5x/ui/watch.js`).

## 5A Knopf „Handy verbinden“

![QR](5_qr.png)

- In der Drucker-Oberfläche (`deploy/d5x/ui/watch.js`, Karte „Meldung aufs Handy“) statt ntfy ein **QR-Code**, lokal erzeugt (kein fremder Dienst).
- Er öffnet die App über die HTTPS-Adresse mit einem einmaligen Kopplungscode.
- Ehrlich: Nach dem Scannen braucht es noch **einen Tipp** „Meldungen erlauben“, das verlangt der Browser. Tailscale muss vorher auf dem Handy sein.
- Dazu verbundene Handys anzeigen, „Trennen“ und „Testmeldung“ behalten.

## Fertig, wenn

In der Simulation kommt jede Meldungsart innerhalb von 5 s an (ohne Fenster getestet, mit nachgebildetem Push-Dienst). Meldungen aus der Simulation gehen nicht aufs echte Handy. Test am echten Handy macht Tom.

## Nicht Teil dieses Pakets

Installationen auf Toms Geräten (Tailscale auf Handy und PC bzw. in der VM, Python-Pakete dort) macht Toms Seite, und nur nach Toms ausdrücklichem Ja.
