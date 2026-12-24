# Rettungs-Knopf in der Simulation (23.12.)

`python lauf.py weiter|rest|retten|zeit` (Umgebung wie `../messung_weiterdrucken_2212`, Geometrie v21).
Testklotz 60 x 40 mm, 12 Schichten, Druckfehler absichtlich in Schicht 8. Nichts davon am echten Drucker getestet.

| Fall | Ergebnis |
|---|---|
| weiter (GUT=5) | Start bei Schicht 6, Druck bis Schicht 12 fertig |
| rest (GUT=5) | Datei um 1,0 mm nach unten, 7 Schichten, fertig gedruckt |
| retten | DX_RETTEN, Klipper neu gestartet, weiter ab Schicht 6, fertig |
| zeit | Bett geht nach der Zeitgrenze aus |

In keinem Lauf fuhr der Kopf seitlich unter die Höhe der Startschicht über dem Teil.
