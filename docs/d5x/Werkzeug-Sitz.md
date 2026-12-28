# Sitzt das Werkzeug wirklich? (Idee 8)

Nach jedem Wechsel wiegt der INDX-Kopf, was an ihm hängt (`config/d5x/d5x_sitz.cfg`, Regel von Bondtech).

| Kraft gegen den leeren Kopf | Was passiert |
| --- | --- |
| ab 680 g | sitzt, weiter |
| unter 230 g | leer: einmal ablegen und neu greifen, danach Halt |
| dazwischen | hängt vielleicht halb: sofort Halt, nichts fährt mehr |
| beim Ablegen weniger als 425 g Unterschied | Werkzeug noch am Kopf: Halt |

**Halt im Druck** heißt Pause: Bett bleibt warm, Düse aus, der Kopf bleibt stehen. Im Leerlauf und vor der ersten
Schicht ist es eine Fehlermeldung.

## Danach
| Meldung | Tun, dann „Weiter“ |
| --- | --- |
| nicht gegriffen | Dock und Kopf ansehen |
| vielleicht halb am Kopf, oder altes Werkzeug hängt noch | nachsehen: `DX_KOPF_SITZT T=<Nummer>` (sitzt fest) oder `DX_KOPF_LEER` (liegt im Dock). `DX_RIEGEL_AUF` öffnet den Riegel zum Abnehmen |

Abschalten: `SET_GCODE_VARIABLE MACRO=_SITZ VARIABLE=an VALUE=0`.

Ohne kalibrierte Waage (`d5x_indx_probe.cfg` noch nicht eingebunden) wird nichts geprüft und der Weg ist wie bisher.

## Am echten Kopf prüfen, bevor man sich darauf verlässt
Die Grenzen und die Riegel-Bewegungen stammen aus Bondtechs Makros (github.com/BondtechAB/INDX, GPL-3.0) und sind an
deren Aufbau gemessen. Bei uns ist nichts davon am echten Kopf probiert.

1. Waage kalibrieren (`CALIBRATE_LOAD_CELL`), `d5x_indx_probe.cfg` einbinden.
2. Riegel ohne Werkzeug: `DX_RIEGEL_AUF`, hinsehen. Drehrichtung falsch: nichts holen.
3. Ein Werkzeug von Hand einsetzen, Kraft ablesen, abnehmen, wieder ablesen. Der Unterschied muss deutlich über 680 g
   liegen, sonst Grenzen ändern.
4. Jedes Dock einmal holen und ablegen, Kopf beobachten. Die Zeilen „gramm“ stehen im Status `gcode_macro _SITZ`.
5. Einmal ein Dock leer lassen: es muss ein zweiter Versuch und dann der Halt kommen.

Bekannt offen: Die Waage mittelt die letzten 0,5 s. Gewartet wird 0,25 s (nach dem Holen 0,3 s), wie bei Bondtech.
Der erste Teil der Mittelung ist also noch Bewegung.

## In der Simulation gemessen
`test/d5x/messung_sitz_2312/lauf.py`, echte Klipper, virtuelle Platinen, gestellte Waage (`[d5x_sim_waage]`).

| Fall | Ergebnis |
| --- | --- |
| vier Wechsel | fertig, richtiges Werkzeug am Kopf |
| einmal daneben | zweiter Versuch holt es, Druck fertig |
| zweimal daneben | Pause, nach „Weiter“ fertig |
| halb eingerastet | sofort Pause; „Weiter“ und jeder Wechsel verweigert, bis nachgesehen ist |
| altes Werkzeug geht nicht ab | Pause, das neue Dock wird nicht angefahren |
| Pause abgebrochen | nächster Druck läuft normal |
| Zeit je Wechsel (1x) | ohne 10,0 s, mit 10,8 s |

Probe im Leerlauf: `DX_SIM_WAAGE FEHLER=leer|halb|klebt [ANZAHL=n]` lässt den nächsten Wechsel schiefgehen.
