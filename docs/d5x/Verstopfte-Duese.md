# Verstopfte Düse und Ersatzwerkzeug (Issue 147, Punkt 16)

Nach jedem Werkzeugwechsel spült die Station immer gleich viel Filament gleich schnell. Der INDX-Kopf misst dabei, wie
schwer das geht. Über der Grenze gilt die Düse als verstopft:

1. **Zweimal freispülen**, gleiche Menge, noch an der Station.
2. **Ersatzwerkzeug** mit gleichem Material, gleicher Farbe und gleicher Düse (Auswahl wie bei leerer Spule, `d5x_ace.py`).
   Spürt dessen Spülen auch eine Verstopfung, kommt das nächste dran.
3. **Pause**, wenn keins da ist. Nach „Weiter“ wird wieder gespült und gemessen. Ist die Düse noch zu, hält er wieder an.

Belegung: T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.
T0 und T9 haben also nie einen Ersatz: Ihre Düse gibt es nur einmal.

**Bekannte Grenze:** Einfarbige Drucke haben keinen Wechsel. Dort misst er nur beim ersten Spülen vor Schicht 1, was
danach verstopft, merkt er nicht. Auch zu wenig Kraft (Filament kommt gar nicht erst an) erkennt er nicht.

## Bedienen
| Befehl | Wirkung |
| --- | --- |
| `DX_DUESE` | Grenzen und die zuletzt gemessenen Werte je Werkzeug |
| `DX_DUESE T=3 GRENZE=600` | Grenze eines Werkzeugs |
| `DX_DUESE GEMESSEN=1` | die Grenzen sind am Drucker gemessen |
| `DX_DUESE AN=0` | abschalten |

Das Ersatzwerkzeug braucht `D5X_HEAD_SET HEAD=<n> MATERIAL=<…> COLOR=<…>`, wie bei der leeren Spule.

## Die Grenzen sind ungemessen
700 g (T0: 1200 g) sind Annahmen und stehen so in jeder Meldung. Am Drucker: Waage kalibrieren, mit jedem Werkzeug ein
paarmal spülen, `DX_DUESE` ablesen. Die Grenze gehört deutlich über den höchsten freien Wert. Ohne kalibrierte Waage
wird nur gespült wie bisher.

## In der Simulation gemessen
`test/d5x/messung_duese_2312/lauf.py`: echter Klipper, virtuelle Platinen, nachgestellte Waage. Jeder Druck wurde fertig.

| Fall | Kraft beim Spülen | Ergebnis |
| --- | --- | --- |
| Düse frei | 262 g | druckt normal, je Wechsel etwa 0,5 s länger |
| zu, geht beim Spülen auf | beim zweiten Mal 381 g | druckt mit demselben Werkzeug weiter |
| T3 bleibt zu, T6 ist gleich | T3 2002 g, T6 260 g | T6 druckt den Rest, etwa 33 s länger |
| T3 und T6 zu, T8 ist gleich | 1995 g, 2036 g, 262 g | T8 druckt den Rest |
| T3 bleibt zu, kein Ersatz | 2005 g | Pause; „Weiter“ ohne Reinigen hält wieder an, danach läuft er fertig |
| erstes Werkzeug zu, vor Schicht 1 | T1 2054 g, T2 264 g | T2 druckt statt T1 |
| T3 zu, die Waage verstummt beim Freispülen | T3 1118 g, danach keine Werte | gilt weiter als verstopft, T6 druckt den Rest |
| T3 zu, 60 mm³ bei 40 % Tempo (12,5 s je Spülstoß) | T3 1544 g, T6 151 g | T6 druckt den Rest |

Eine Düse verstopfen: `DX_SIM_DUESE T=3 [FAKTOR=50] [FREI_NACH=<mm>]`, `FAKTOR=1` macht sie wieder frei.
Wie stark eine echte verstopfte Düse drückt, weiß die Simulation nicht, ihre Zahlen sind angenommen.
