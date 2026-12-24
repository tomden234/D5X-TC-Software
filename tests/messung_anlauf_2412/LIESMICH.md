# Twin ab Start flüssig (24.12.)

**Ursache:** Die Seite hat das Tempo der Druckeruhr aus der Ankunft ihrer eigenen Anfragen berechnet. Solange sie Modell
und Druckdatei lädt, werden die Antworten spät gelesen: Das Bild lief bis 1,8-fach (20×: 3-fach), blieb stehen und
sprang. Danach fing es sich. Bei 20× war zusätzlich bei 12× Schluss, und die Wiedergabe hatte denselben Fehler.

**Jetzt:** Tempo und "jetzt" kommen vom Twin-Server aus den Motormeldungen.

Messen (nachgestellter Drucker, Browser ohne Fenster, die Ladeblockaden sind nachgestellt):

    python tests/messung_anlauf_2412/messen.py --out ergebnis.json

`vorher.json` = Stand 3e0a37b, `nachher.json` = dieser Stand. Tempo 1,0 = richtig. Im Fall `tempo` zählt "danach" den
Rest im alten Tempo nach dem Umschalten als Sprung; das ist so gewollt.
Nicht gemessen: Bildrate auf der Grafikkarte, echtes CAD-Modell, echte VM.
