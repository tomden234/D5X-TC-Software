# Anstoß-Wächter (Issue 147, Punkt 19)

Der INDX-Kopf misst Kraft. Der Wächter schreibt mit, wenn der Kopf im Druck eine Kraft spürt, die der Druck selbst
nicht erklärt: ein hochgebogenes Teil, ein Klumpen, eine Hand. Dazu kommt eine Warnung mit Bild aufs Handy.
**Er hält nicht an und ändert am Druck nichts.**

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.

## Bedienen
| Befehl | Wirkung |
| --- | --- |
| `DX_ANSTOSS` | Stand, dazu die größte Kraft der letzten 10 Drucke |
| `DX_ANSTOSS WARNEN=0` | nur noch mitschreiben (1 = wieder warnen) |
| `DX_ANSTOSS GRENZE=350 GEMESSEN=1` | gemessene Grenze eintragen |

Alles bleibt nach einem Neustart gespeichert. In der App: Schalter unter „Mehr“ und Knopf „Nicht mehr warnen“ an der
Meldung.

## Die Grenze ist ungemessen
400 g sind eine Annahme, ebenso die 150 g, ab denen etwas im Protokoll steht. Solange `GEMESSEN=0` ist, steht das in
jeder Warnung. So findet man die richtige Grenze:

1. Waage kalibrieren (`CALIBRATE_LOAD_CELL`) und `d5x_indx_probe.cfg` einbinden. Ohne Waage erkennt der Wächter nichts.
2. Normal drucken. Jeder gute Druck hinterlässt seine größte Kraft.
3. `DX_ANSTOSS` zeigt die Werte. Die Grenze gehört deutlich darüber.

## Wie er unterscheidet
- Ausgewertet wird jede Probe der Waage (500 je Sekunde), gemittelt über 10 ms.
- Abgezogen wird, was der Druck selbst macht: der Druck des Filaments in der Düse folgt der Fördermenge (Kurve
  `F = a · Q^0,6`). Den Faktor lernt der Wächter je Werkzeug beim Drucken, langsame Drift auch.
- Geprüft wird nur im laufenden Druck über der Platte. Docks, Station, Referenzfahrt, Antasten, Pause und Stift zählen
  nicht. Nach einem Wechsel lernt er 0,5 s neu, um jeden Rückzug herum wartet er 0,15 s. In dieser Zeit sieht er nichts.
- Eine Kraft, die bleibt, ist ein Stoß und gilt nach 2 s als neuer Normalzustand.
- Klipper zeigt eine Bewegung erst, wenn sie fast vorbei ist. Die Warnung kommt deshalb etwas verzögert, der Zeitpunkt
  im Protokoll stimmt trotzdem.

Protokoll: `~/printer_data/logs/d5x_anstoss.jsonl`, eine Zeile je Stoß (Zeit, Datei, Schicht, Werkzeug, Gramm, Dauer,
Ort, Tempo) und eine je Druck. Höchstens 200 Stöße je Druck und eine Warnung je Minute.

## In der Simulation gemessen
`test/d5x/messung_anstoss_2312/lauf.py`: echter Klipper, virtuelle Platinen, nachgestellte Waage (`[d5x_sim_waage]`).

| Fall | Ergebnis |
| --- | --- |
| guter Druck, 6 und 12 Schichten | kein Stoß, größte Kraft 84 bis 102 g |
| Stoß 900 g, 40 ms, in Schicht 2 | im Protokoll mit 839 g, eine Warnung, Druck läuft weiter und wird fertig |
| Stoß in die andere Richtung | im Protokoll mit 814 g, eine Warnung, Druck wird fertig |
| dasselbe mit `WARNEN=0` | im Protokoll mit 832 g, keine Warnung, Druck wird fertig |

Bis zum Bild: `mit_bild.py` hängt echtes Moonraker mit dem Flugschreiber der App dahinter. Die Warnung kam 0,5 s nach
dem Stoß, die Aufnahme nach 1,5 s, mit Bildern von vor und nach dem Stoß. Der Druck lief weiter und wurde fertig.

Stoß von Hand: `DX_SIM_STOSS GRAMM=900 [MS=40] [NACH=<s>]`.

**Grenze dieser Messung:** Rauschen (15 g), Drift und Düsendruck der nachgestellten Waage sind Annahmen. Die Druckkurve
stammt aus den Messdaten von [INDX_auto_PA](https://github.com/oliv2776/INDX_auto_PA) (ein Drucker, kein Delta). Wie
stark der echte Kopf beim Beschleunigen, durch Schläuche und Kabel wackelt, weiß noch niemand.
