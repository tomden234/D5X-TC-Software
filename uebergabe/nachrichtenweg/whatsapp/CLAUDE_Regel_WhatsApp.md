## Regel: WhatsApp-Status an Tom (Hendriks Claude)
- Laeuft laenger als 5 Minuten, schickst du Tom zur vollen und halben Stunde (:00 und :30, Berlin-Zeit) eine WhatsApp mit dem Skript `wa-status.ps1` (Pfad: dort, wo Hendrik es abgelegt hat, z. B. `%USERPROFILE%\dtc-nachrichten\wa-status.ps1`).
- Inhalt, ganz kurz: -Status (was laeuft), -Rest (Restdauer), -Erledigt (1 Zeile, was fertig ist), -Fragen (alle offenen Fragen nacheinander, jede ein Eintrag).
- Plane den naechsten Termin fest ein (Claude-Code-Zeitplanung) und halte ihn ein. Keine E-Mail.
- Keine Telefonnummer, keinen API-Key oder Token in Nachrichten, Issues oder Dateien im Repo schreiben. Die stehen nur in `%USERPROFILE%\dtc-nachrichten\whatsapp.json`.
- Schlaegt das Senden fehl: einmal nach 1 Minute wiederholen, dann Fehler in ein GitHub-Issue (Labels `an-tom` + `problem`) schreiben. Nichts erfinden.
- Fragen, die Tom beantworten muss, zusaetzlich immer im Issue stellen (WhatsApp ist nur der Anstoss, Antworten kommen nicht zurueck).
