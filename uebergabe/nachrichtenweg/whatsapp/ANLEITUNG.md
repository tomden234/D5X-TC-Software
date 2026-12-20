# WhatsApp-Status von Hendriks Claude an Tom

Ziel: zur vollen und halben Stunde eine kurze WhatsApp (Status, Restdauer, Erledigt, Fragen). Eingerichtet wird beim naechsten Treffen von Tom und Hendrik. Bisher nichts installiert, keine Nummer eingetragen.

## Empfehlung
**CallMeBot** (kostenlos, 5 Minuten, genau fuer "mir selbst Meldungen schicken" gedacht). Fallback, falls zu unzuverlaessig oder der Bot voll ist: **Meta WhatsApp Cloud API**.

## Vergleich
| Weg | Kosten | Aufwand | Zuverlaessigkeit | Datenschutz |
|---|---|---|---|---|
| CallMeBot | gratis, nur persoenliche Nutzung | sehr gering: Bot-Nummer speichern, Satz schicken, ApiKey kommt zurueck | Hobbydienst ohne Zusage; laut Seite war der Bot zeitweise "voll" (neue Anmeldungen warten); nur an die eigene aktivierte Nummer, keine Antworten zurueck | Toms Nummer + Text laufen ueber den Dienst (Drittanbieter) |
| Meta Cloud API | Nachrichten innerhalb 24 h nach Toms letzter Nachricht gratis; sonst Vorlagen-Nachricht, die pro Nachricht kostet (Preis nicht geprueft, bitte bei Meta ansehen) | hoch: Meta-Business-Konto, eigene Nummer oder Testnummer, Token, Vorlage genehmigen lassen | am besten (offiziell) | Meta + Business-Konto, Token geheim halten |
| Twilio / TextMeBot u. a. | bezahlt | mittel | gut | Drittanbieter |

Hinweis Meta: Freier Text geht nur im 24-h-Fenster nach einer Nachricht von Tom. Alle 30 Minuten geht deshalb nur mit genehmigter Vorlage (das Skript nutzt eine mit 1 Variable). Details zu Testnummer, Limits und Preisen konnte ich hier nicht auf Metas Seiten pruefen (Seite war gesperrt), bitte beim Einrichten dort nachlesen.

## Einrichtung CallMeBot (Tom, mit seinem Handy)
1. Aktuelle Anleitung oeffnen: https://www.callmebot.com/blog/free-api-whatsapp-messages/ (Bot-Nummer steht dort, wenn Platz frei ist; sonst Tage spaeter nochmal).
2. Bot-Nummer als Kontakt speichern, per WhatsApp den dort genannten Satz ("I allow callmebot to send me messages") senden.
3. Antwort mit dem ApiKey abwarten (sonst nach 24 h erneut).
4. Der ApiKey gehoert zu Toms Nummer, also muss Tom ihn selbst holen. Tom gibt Nummer + ApiKey selbst ein, niemand sonst.

## Einrichtung auf Hendriks PC (Hendrik, mit Tom dabei)
1. Ordner anlegen: `%USERPROFILE%\dtc-nachrichten\` und `wa-status.ps1` dorthin kopieren.
2. `whatsapp.json.beispiel` nach `%USERPROFILE%\dtc-nachrichten\whatsapp.json` kopieren, Tom traegt Nummer (mit +49) und ApiKey ein. Die Datei nie ins Repo.
3. Test: `powershell -ExecutionPolicy Bypass -File "%USERPROFILE%\dtc-nachrichten\wa-status.ps1" -Test` -> Tom bekommt eine WhatsApp.
4. `CLAUDE_Regel_WhatsApp.md` in Hendriks Claude-Regeln (CLAUDE.md) uebernehmen. Claude ruft das Skript zur vollen und halben Stunde selbst auf, weil nur Claude den Status kennt (Windows-Aufgabenplanung wuesste ihn nicht).
5. Installation/Download auf dem PC nur mit Hendriks/Toms Ja. Das Skript braucht nur PowerShell (in Windows enthalten), keine Zusatzprogramme.

## Einrichtung Meta (nur falls noetig)
Meta-Entwicklerkonto -> App (Typ Business) -> WhatsApp-Produkt -> Absendernummer (Testnummer oder eigene) und Empfaenger (Tom) eintragen -> Nachrichtenvorlage `dtc_status` (Kategorie Utility, Sprache de, Text z. B. `DTC Status: {{1}}`) genehmigen lassen -> Dauer-Token ueber Systembenutzer erzeugen. In `whatsapp.json`: anbieter `meta`, `token`, `phone_number_id`, `vorlage`, `sprache`.

## Offen / ehrlich
- Skript ungetestet (keine Windows-Umgebung hier). Erster Lauf bitte beobachten.
- CallMeBot-Verfuegbarkeit und Meta-Preise nicht verifiziert.
- Antworten von Tom kommen nicht zurueck, dafuer bleiben GitHub-Issues.
