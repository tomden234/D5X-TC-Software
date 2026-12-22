Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

# Meldungen aufs Handy (22.12., Issue 85, Paket S)

**Ergebnis:** Jede Meldungsart kommt in der Simulation in höchstens 3 s an (Ziel 5 s). „Drucker nicht erreichbar“ wartet mit Absicht 30 s, damit ein normaler Neustart nichts meldet, und kommt dann in 1 s.

**Simuliert**, nicht am Drucker und nicht an einem echten Handy: nachgebildeter Drucker, echtes Moonraker, echtes nginx, nachgebildeter Push-Dienst, der die verschlüsselte Meldung entschlüsselt und prüft. Alles ohne Fenster.

| Ereignis | Zeit bis zum Push-Dienst | Text | Knopf |
|---|---|---|---|
| Druck gestartet | 0,33 s | Halter | Pause |
| Erste Schicht fertig | 0,48 s | Halter · 0 % | Pause |
| Druck fertig | 0,98 s | Halter | keiner |
| Wartung fällig | 0,99 s | Riemen prüfen | keiner |
| Abgebrochen | 0,8 s | Halter · 0 % | keiner |
| Fehler | 0,81 s | Move out of range | keiner |
| Not-Aus | 0,77 s | Shutdown due to webhooks request | keiner |
| Fehlererkennung (nur melden) | 0,78 s | K2: Fadensalat · 0 % | Pause |
| Drucker nicht erreichbar (nach 30 s Wartezeit) | 30,88 s | Klipper antwortet nicht, ein Druck lief gerade. | keiner |
| Druck pausiert | 0,74 s | Werkzeug T1 nicht gegriffen · 62 % | Weiter |
| Filament leer | 0,8 s | T1: Spule leer, kein Ersatz · 0 % | Weiter |
| Hinweis eines Makros | 2,83 s | Tuer offen waehrend Druck | Pause |
| Fehlerfenster in der offenen App | 1,6 s |  | keiner |

Das Internet und das Handy kommen in echt noch dazu (hier nicht messbar).

![App](app_vorher_nachher.png)
![PC](pc_vorher_nachher.png)

Wiederholen: `python -m pytest -q test/test_meldungen.py` (nötige Pakete und Variablen stehen oben in der Datei).
