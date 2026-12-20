"""Vorschlagsbilder fuer Tom (Uebergabe 20.12., Nachtraege 1 und 2): Skizzen der Oberflaeche als HTML, mit Chrome zu PNG.
Keine Bildschirmfotos des echten Slicers: gezeichnete Vorschlaege. python gen.py <ausgabe>"""
import sys, os, html
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]
CSS = """
*{box-sizing:border-box}body{margin:0;background:#17191c;font:13px/1.35 'Segoe UI',Inter,Arial,sans-serif;color:#e4e6e9}
#shot{display:inline-block;padding:14px;background:#17191c}
.win{background:#2a2d32;border:1px solid #3a3e45;border-radius:8px;overflow:hidden}
.sb{width:434px}.wide{width:900px}
.sec{padding:10px;border-bottom:1px solid #1d1f23}
.row{display:flex;gap:8px;align-items:center}.sp{justify-content:space-between}
.sel{flex:1;background:#1f2226;border:1px solid #454a52;border-radius:7px;padding:7px 10px;display:flex;justify-content:space-between;font-weight:600}
.sel:after{content:'⌄';opacity:.8}
.cards{display:flex;gap:5px;margin-top:8px;flex-wrap:nowrap}
.card{flex:1;background:#33373d;border:1px solid #4a4f57;border-radius:7px;text-align:center;padding:6px 2px 5px;font-size:11px;position:relative;min-width:0}
.card.on{border:2px solid #00ae42;background:#2f3a33}
.card i{display:block;width:16px;height:16px;border-radius:50%;margin:0 auto 4px;background:#26a69a;border:1px solid rgba(255,255,255,.25)}
.card b{display:block;font-size:12px}.card small{color:#aab0b8}
.info{font-size:11px;color:#aab0b8;margin-top:7px}
.tabs2{display:flex;background:#1f2226;border-radius:8px;padding:3px;margin-top:8px}
.tabs2 div{flex:1;text-align:center;padding:7px;border-radius:6px;font-weight:600;color:#c9cdd3}
.tabs2 .on{background:#00ae42;color:#fff}
h4{margin:8px 0 6px;font-size:13px}
.tiles{display:flex;gap:6px}.tile{flex:1;background:#3a3e45;border-radius:8px;text-align:center;padding:9px 4px;font-weight:700}
.tile.on{background:#00ae42;color:#fff}.tile small{display:block;font-weight:400;opacity:.8}
.hint{font-size:11px;color:#aab0b8;margin-top:6px}.warn{color:#ff9a4d}
.proc{margin:10px;background:#1f2226;border:1px solid #454a52;border-radius:6px;padding:7px 10px;display:flex;justify-content:space-between}
.proc:after{content:'⌄'}
.ptabs{display:flex;gap:16px;padding:0 10px;border-bottom:1px solid #454a52;color:#8a9099;font-weight:600}
.ptabs .on{color:#fff;border-bottom:2px solid #00ae42;padding-bottom:5px}
.grp{padding:8px 10px 2px;font-weight:700;border-bottom:1px solid #3d4148;margin-bottom:4px}
.pr{display:flex;justify-content:space-between;align-items:center;padding:5px 10px 5px 28px;color:#d5d8dc}
.inp{background:#1f2226;border:1px solid #454a52;border-radius:4px;padding:3px 8px;min-width:100px;display:flex;justify-content:space-between}
.inp small{color:#8a9099}
.mark{outline:2px solid #ff9a4d;outline-offset:2px;border-radius:6px}
.neu{background:#ff9a4d;color:#1a1a1a;font-size:10px;font-weight:700;border-radius:4px;padding:0 5px;margin-left:6px;vertical-align:middle}
.note{width:100%;margin-top:10px;background:#fff7ec;color:#3a2a10;border-left:5px solid #ff9a4d;border-radius:5px;padding:8px 10px;font-size:12.5px}
.note b{display:block;font-size:13px;margin-bottom:2px}
.ttl{font-size:15px;font-weight:700;margin:0 0 8px;color:#fff}
.chip{display:inline-block;border:1px solid #5a606a;border-radius:10px;padding:1px 8px;font-size:11px;margin-right:4px}
.chip.g{background:#00ae42;border-color:#00ae42;color:#fff}.chip.o{background:#ff9a4d;border-color:#ff9a4d;color:#1a1a1a}
.btn{display:inline-block;background:#3a3e45;border:1px solid #555b65;border-radius:6px;padding:6px 12px;font-weight:600}
.btn.g{background:#00ae42;border-color:#00ae42;color:#fff}
.menu{position:absolute;z-index:5;background:#1f2226;border:1px solid #6a707a;border-radius:7px;padding:4px;box-shadow:0 6px 18px rgba(0,0,0,.5);text-align:left;font-size:12px;width:215px}
.menu div{padding:5px 8px;border-radius:4px}.menu .on{background:#2f3a33}
table{border-collapse:collapse;width:100%}td,th{padding:5px 8px;border-bottom:1px solid #3d4148;text-align:left;font-size:12px}th{color:#aab0b8;font-weight:600}
.stage{background:radial-gradient(120% 90% at 50% 35%,#3a3f46,#22252a);height:250px;display:flex;align-items:center;justify-content:center;color:#7d848e}
.bar{display:flex;gap:14px;align-items:center;padding:6px 10px;background:#1f2226;font-size:12px}
.dot{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:5px;background:#00ae42}.dot.r{background:#e5484d}.dot.y{background:#f5b301}
.big{display:flex;gap:10px}.big>div{flex:1;background:#33373d;border:1px solid #4a4f57;border-radius:10px;padding:14px;text-align:center}
.big b{display:block;font-size:15px;margin-bottom:4px}.big small{color:#aab0b8}
.dlg{background:#2a2d32;border:1px solid #6a707a;border-radius:10px;padding:14px;width:420px;box-shadow:0 10px 30px rgba(0,0,0,.6)}
.prog{height:8px;background:#1f2226;border-radius:4px;overflow:hidden;margin:8px 0}.prog i{display:block;height:100%;background:#00ae42}
.grip{width:8px;background:#454a52;border-radius:4px;align-self:stretch;display:flex;align-items:center;justify-content:center;color:#aab0b8;font-size:9px}
"""
BEL = [("T0", "0,25"), ("T1", "0,5"), ("T2", "0,5"), ("T3", "0,5"), ("T6", "0,5"), ("T7", "0,5"), ("T8", "0,5"), ("T9", "1")]
def card(t, d, on=False, col="#26a69a", extra="", cls=""):
    return f'<div class="card {"on" if on else ""} {cls}"><i style="background:{col}"></i><b>{t}</b><small>{d}</small>{extra}</div>'
def cards(on="T0", col="#26a69a", extra=None, cls=None, mark=False):
    extra = extra or {}; cls = cls or {}
    return f'<div class="cards {"mark" if mark else ""}">' + "".join(card(t, d, t == on, col if isinstance(col, str) else col.get(t, "#26a69a"), extra.get(t, ""), cls.get(t, "")) for t, d in BEL) + "</div>"
def kopf(mid, info="T0 · Ø 0,25 mm · PLA", tabs=True):
    return f'<div class="sec"><div class="row"><div class="sel">● DTC (5X)</div><div class="sel" style="flex:.7">Textured PEI</div></div>{mid}<div class="info">{info}</div>' + ('<div class="tabs2"><div>Filament</div><div class="on">Parameter</div></div>' if tabs else "") + "</div>"
def tempo(extra=""):
    return f'<div class="sec"><div class="tabs2" style="margin-top:0"><div class="on">Einfach</div><div>Experte</div></div><h4>Tempo</h4><div class="tiles"><div class="tile">Leise<small>–</small></div><div class="tile on">Standard<small>–</small></div><div class="tile">Sport<small>–</small></div></div>{extra}</div>'
def proc(name="0.25mm Standard 0.5 nozzle @DTC (5X)", cls=""):
    return f'<div class="proc {cls}">{name}</div>'
def params(h="0,25", b="110%"):
    return f'<div class="ptabs"><span class="on">Qualität</span><span>Struktur</span><span>Geschwindigkeit</span><span>Stützen</span></div><div class="grp">Schichthöhe</div><div class="pr">Schichthöhe<span class="inp">{h}<small>mm</small></span></div><div class="pr">Höhe der ersten Schicht<span class="inp">0,2<small>mm</small></span></div><div class="grp">Breite der Linie</div><div class="pr">Standard<span class="inp">{b}<small>mm o. %</small></span></div>'
def sb(*teile): return '<div class="win sb">' + "".join(teile) + "</div>"
def wide(*teile): return '<div class="win wide">' + "".join(teile) + "</div>"
def seite(titel, inhalt, note):
    return f'<!doctype html><meta charset="utf-8"><style>{CSS}</style><div id="shot"><div class="ttl">{html.escape(titel)}</div>{inhalt}<div class="note"><b>Was sich ändert</b>{html.escape(note)}</div></div>'

V = {}   # ordner -> (titel, [(datei, bildtitel, html, stichpunkt)])
def idee(ordner, titel, text, bilder): V[ordner] = (titel, text, bilder)
N = '<span class="neu">neu</span>'

# ------------------------------------------------------------------ Slicer-Punkte
idee("slicer_2-1_seitenleiste", "Slicer 2.1: Seitenleiste auf- und zuziehen", "Heute lässt sich die Leiste nicht sauber ziehen, rechts wird der Inhalt abgeschnitten (Sport, Experte, Knopf rechts).", [
 ("A", "A: Griff am Rand, Inhalt passt sich an", '<div class="row" style="align-items:stretch">' + sb(kopf(cards()), tempo(), proc()) + '<div class="grip mark">⋮</div></div>',
  "Sichtbarer Griff am rechten Rand der Leiste. Ziehen ändert die Breite, Doppelklick klappt ein oder aus. Mindestbreite so, dass acht Karten und drei Tempo-Kacheln immer ganz zu sehen sind."),
 ("B", "B: drei feste Breiten per Knopf", sb('<div class="sec row sp"><b>Seitenleiste</b><span class="mark"><span class="chip">schmal</span><span class="chip g">normal</span><span class="chip">breit</span></span></div>', kopf(cards()), tempo(), proc()),
  "Kein freies Ziehen mehr. Drei Knöpfe oben in der Leiste: schmal, normal, breit. Jede Stufe ist geprüft, nichts wird abgeschnitten."),
 ("C", "C: Inhalt bricht um statt abzuschneiden", '<div class="win" style="width:330px">' + '<div class="sec"><div class="sel">● DTC (5X)</div><div class="cards mark" style="flex-wrap:wrap">' + "".join(f'<div class="card" style="flex:0 0 23%"><i></i><b>{t}</b><small>{d}</small></div>' for t, d in BEL) + '</div></div><div class="sec"><h4>Tempo</h4><div class="tiles mark" style="flex-wrap:wrap"><div class="tile" style="flex:0 0 48%">Leise</div><div class="tile on" style="flex:0 0 48%">Standard</div><div class="tile" style="flex:0 0 48%">Sport</div></div></div></div>',
  "Die Leiste darf beliebig schmal werden. Karten und Kacheln rutschen in die nächste Zeile, der Text bricht um. Es gibt nie einen waagrechten Rest, der abgeschnitten ist."),
])
idee("slicer_2-2_klick_auf_duese", "Slicer 2.2: Klick auf eine Düse wechselt das Profil", "Heute bleibt nach dem Klick auf eine 0,5er oder 1,0er Düse unten das alte Profil stehen.", [
 ("A", "A: Prozess folgt der Düse, Hinweiszeile", sb(kopf(cards("T9"), 'T9 · Ø 1,0 mm · PLA'), tempo('<div class="hint mark">Prozess folgt der Düse: jetzt „0.50mm Standard 1.0 nozzle“.' + N + '</div>'), proc("0.50mm Standard 1.0 nozzle @DTC (5X)", "mark"), params("0,5", "110%")),
  "Klick auf die Karte wählt sofort den Prozess, der für diese Düsengröße hinterlegt ist. Eine Zeile unter dem Tempo sagt, was gewechselt wurde. (So ist es in PR 12 gebaut.)"),
 ("B", "B: Menü an der Karte", sb(kopf(cards("T9", extra={"T9": '<div class="menu" style="right:0;top:58px"><div class="on">✓ 0.50mm Standard 1.0 nozzle</div><div>0.60mm Grob 1.0 nozzle</div><div>0.30mm Fein 1.0 nozzle</div><div style="border-top:1px solid #454a52;color:#aab0b8">Als Standard für 1,0 mm merken</div></div>'}), 'T9 · Ø 1,0 mm · PLA'), tempo(), proc("0.50mm Standard 1.0 nozzle @DTC (5X)")),
  "Klick auf die Karte öffnet ein kleines Menü mit den Prozessen, die zu dieser Düse passen. Der oberste ist vorgewählt. Unten: als Standard merken."),
 ("C", "C: Schichthöhe steht auf der Karte", sb(kopf(cards("T9", extra={t: f'<small style="display:block;color:#7fd99f">{h}</small>' for t, h in zip([b[0] for b in BEL], ["0,12", "0,25", "0,25", "0,25", "0,25", "0,25", "0,25", "0,50"])}, mark=True), 'T9 · Ø 1,0 mm · PLA · Schicht 0,50 mm'), tempo(), proc("0.50mm Standard 1.0 nozzle @DTC (5X)")),
  "Jede Karte zeigt unter der Düsengröße in Grün die Schichthöhe, mit der dieser Kopf drucken wird. Man sieht auf einen Blick, ob Düse und Profil zusammenpassen."),
])
idee("slicer_2-5_einstellungen_bleiben", "Slicer 2.5: Einstellungen bleiben nach dem Neustart", "Heute sind Schalter wie „farbig anzeigen: aus“ nach dem Neustart wieder an.", [
 ("A", "A: alles wird still gemerkt", sb('<div class="sec"><div class="row sp mark"><span>Farbig anzeigen</span><span class="chip">aus</span></div><div class="hint">Wird beim Schließen gespeichert und beim Start wieder so gesetzt.</div></div>', kopf(cards()), proc()),
  "Jeder Ansichtsschalter wird ohne Nachfrage gespeichert. Nach dem Neustart sieht alles aus wie vorher. (Für „farbig anzeigen“ und den Dialog Farbwerkzeuge in PR 12 gebaut.)"),
 ("B", "B: Liste in den Einstellungen", '<div class="dlg"><b>Einstellungen · Beim Start wiederherstellen</b><table style="margin-top:8px"><tr><td>☑ Farbig anzeigen</td><td>aus</td></tr><tr><td>☑ Breite der Seitenleiste</td><td>normal</td></tr><tr><td>☑ Einfach / Experte</td><td>Einfach</td></tr><tr><td>☑ Zuletzt gewählte Düse und Prozess</td><td>T1</td></tr><tr class="mark"><td>☐ Kameraansicht der Vorschau</td><td>–</td></tr></table></div>',
  "Neue Seite in den Einstellungen: eine Liste, was beim Start wiederhergestellt wird. Jede Zeile lässt sich abwählen."),
 ("C", "C: Knopf „als Standard speichern“", sb('<div class="sec row sp"><b>Ansicht</b><span class="btn mark">Diese Ansicht als Standard</span></div>', kopf(cards()), proc()),
  "Nichts wird automatisch gemerkt. Ein Knopf speichert den jetzigen Zustand als Start-Zustand. Vorteil: ein versehentlicher Klick ändert den Start nicht."),
])
idee("slicer_2-6_standardfarbe", "Slicer 2.6: Standardfarbe statt Blau", "Heute sind alle Köpfe im frischen Datenordner blaugrün (#26A69A).", [
 ("A", "A: Weiß mit dünnem Rand", sb(kopf(cards(col="#ffffff", mark=True)), proc()),
  "Alle Köpfe ohne eigene Farbe sind weiß, mit dünnem grauem Rand (damit Weiß auch im hellen Thema zu sehen ist). Bei Tom gespeichertes Blaugrün wird einmal ersetzt."),
 ("B", "B: Schwarz", sb(kopf(cards(col="#111111", mark=True)), proc()),
  "Alle Köpfe ohne eigene Farbe sind schwarz. Im dunklen Thema braucht der Punkt einen hellen Rand."),
 ("C", "C: neutral grau, Ring zeigt die Düsengröße", sb(kopf('<div class="cards mark">' + "".join(f'<div class="card {"on" if t=="T0" else ""}"><i style="background:#9aa0a8;box-shadow:0 0 0 3px {c}"></i><b>{t}</b><small>{d}</small></div>' for (t, d), c in zip(BEL, ["#5aa9ff", "#00ae42", "#00ae42", "#00ae42", "#00ae42", "#00ae42", "#00ae42", "#ff9a4d"])) + "</div>", "Ring: blau 0,25 · grün 0,5 · orange 1,0"), proc()),
  "Der Punkt ist neutral grau, solange keine Spule gewählt ist. Ein farbiger Ring zeigt die Düsengröße (blau 0,25, grün 0,5, orange 1,0)."),
])

# ------------------------------------------------------------------ 6 Ideen zu Duesen, Duesenwechsel, Profilen
G025, G05, G10 = "#5aa9ff", "#00ae42", "#ff9a4d"
def grpcards(style):
    def blk(nm, ts, c): return f'<div style="flex:{len(ts)};{style(c)}"><div style="font-size:10px;color:{c};font-weight:700;padding:0 2px 3px">{nm}</div><div class="cards" style="margin:0">' + "".join(card(t, d, t == "T1") for t, d in ts) + "</div></div>"
    return '<div class="row mark" style="margin-top:8px;align-items:flex-end;gap:6px">' + blk("0,25 fein", BEL[:1], G025) + blk("0,5 Standard", BEL[1:7], G05) + blk("1,0 grob", BEL[7:], G10) + "</div>"
idee("duesen_1_prozess_je_duesengroesse", "Düsen-Idee 1: je Düsengröße ein hinterlegter Prozess", "Drei Düsengrößen, drei Standardprozesse. Der Slicer nimmt immer den zur Düse.", [
 ("A", "A: Zuordnung in den Einstellungen", '<div class="dlg"><b>Einstellungen · Prozess je Düsengröße</b><table style="margin-top:8px" class="mark"><tr><th>Düse</th><th>Prozess</th></tr><tr><td>0,25 mm</td><td>0.12mm Standard 0.25 nozzle ⌄</td></tr><tr><td>0,5 mm</td><td>0.25mm Standard 0.5 nozzle ⌄</td></tr><tr><td>1,0 mm</td><td>0.50mm Standard 1.0 nozzle ⌄</td></tr></table></div>',
  "Eine Tabelle in den Einstellungen: zu jeder Düsengröße der Prozess. Einmal einstellen, gilt immer. (In PR 12 gebaut.)"),
 ("B", "B: Zuordnung direkt in der Prozessliste", sb(kopf(cards("T1")), '<div style="position:relative;height:150px">' + proc() + '<div class="menu mark" style="left:10px;top:38px;width:410px"><div class="on">★ 0.25mm Standard 0.5 nozzle <span class="chip g">Standard für 0,5</span></div><div>0.20mm Fein 0.5 nozzle <span class="chip">als Standard setzen</span></div><div>0.30mm Schnell 0.5 nozzle <span class="chip">als Standard setzen</span></div></div></div>'),
  "In der Prozessliste hat der Standard der Düsengröße einen Stern. Daneben bei jedem anderen Prozess: als Standard setzen."),
 ("C", "C: Frage beim ersten Mal", '<div class="dlg mark"><b>Neue Düsengröße: 1,0 mm (T9)</b><p>Mit welchem Prozess soll die 1,0er Düse künftig drucken?</p><div class="big"><div><b>0,50 mm</b><small>Standard</small></div><div><b>0,60 mm</b><small>Grob</small></div><div><b>0,30 mm</b><small>Fein</small></div></div><p class="hint">Später änderbar unter Einstellungen.</p></div>',
  "Wird eine Düsengröße zum ersten Mal benutzt, fragt der Slicer einmal mit drei großen Kacheln. Danach nie wieder."),
])
idee("duesen_2_koepfe_nach_groesse_gruppiert", "Düsen-Idee 2: Köpfe nach Düsengröße gruppieren", "Acht gleich aussehende Karten. Welche Düse wo steckt, steht nur klein darunter.", [
 ("A", "A: drei Gruppen mit Überschrift", sb(kopf(grpcards(lambda c: ""), "T1 · Ø 0,5 mm · PLA"), proc()),
  "Die Karten stehen in drei Gruppen mit Überschrift: 0,25 fein, 0,5 Standard, 1,0 grob."),
 ("B", "B: farbiger Rahmen je Größe", sb(kopf(grpcards(lambda c: f"border:1.5px solid {c};border-radius:9px;padding:4px"), "T1 · Ø 0,5 mm · PLA"), proc()),
  "Wie A, dazu ein farbiger Rahmen je Gruppe (blau, grün, orange). Dieselben Farben tauchen in der Vorschau wieder auf."),
 ("C", "C: Reiter je Düsengröße", sb(kopf('<div class="tabs2 mark"><div>0,25 (1)</div><div class="on">0,5 (6)</div><div>1,0 (1)</div></div><div class="cards">' + "".join(card(t, d, t == "T1") for t, d in BEL[1:7]) + "</div>", "T1 · Ø 0,5 mm · PLA", tabs=False), proc()),
  "Drei Reiter statt einer langen Reihe. Jeder Reiter zeigt nur die Köpfe seiner Düsengröße und wählt gleich den passenden Prozess."),
])
OBJ = [("Gehäuse", "0,5", "T1"), ("Zahnrad fein", "0,25", "T0"), ("Sockel", "1,0", "T9")]
idee("duesen_3_duese_je_objekt", "Düsen-Idee 3: Düse je Objekt wählen", "Heute zieht man einen Kopf auf ein Objekt. Welche Düse ein Objekt hat, sieht man danach schlecht.", [
 ("A", "A: Spalte „Düse“ in der Objektliste", sb('<div class="sec"><b>Objekte</b><table class="mark" style="margin-top:6px"><tr><th>Objekt</th><th>Düse</th><th>Kopf</th></tr>' + "".join(f"<tr><td>{o}</td><td>{d} ⌄</td><td>{t}</td></tr>" for o, d, t in OBJ) + "</table></div>"),
  "Die Objektliste bekommt eine Spalte Düse mit Auswahl. Der Slicer nimmt dann einen freien Kopf mit dieser Düse."),
 ("B", "B: drei Knöpfe je Objekt", sb('<div class="sec"><b>Objekte</b>' + "".join(f'<div class="row sp" style="padding:6px 0;border-bottom:1px solid #3d4148"><span>{o}</span><span class="{"mark" if i == 0 else ""}">' + "".join(f'<span class="chip {"g" if x == d else ""}">{x}</span>' for x in ("0,25", "0,5", "1,0")) + "</span></div>" for i, (o, d, t) in enumerate(OBJ)) + "</div>"),
  "Neben jedem Objekt drei Knöpfe: 0,25, 0,5, 1,0. Ein Klick genügt, ohne Ziehen."),
 ("C", "C: Objekt in der 3D-Ansicht trägt ein Schild", wide('<div class="stage" style="gap:60px">' + "".join(f'<div style="text-align:center"><div style="width:{w}px;height:{h}px;background:#6d747e;border-radius:6px;margin:0 auto 6px"></div><span class="chip o mark">{t} · {d} mm</span><div class="hint">{o}</div></div>' for (o, d, t), w, h in zip(OBJ, (120, 60, 150), (90, 60, 50))) + "</div>"),
  "In der 3D-Ansicht trägt jedes Objekt ein kleines Schild mit Kopf und Düse. Klick auf das Schild ändert die Düse."),
])
idee("duesen_4_detailgrad_statt_duese", "Düsen-Idee 4: Detailgrad wählen statt Düse", "Wer nicht weiß, welche Düse passt, wählt heute meist die falsche.", [
 ("A", "A: drei Kacheln Fein, Normal, Grob", sb(kopf(cards("T1")), '<div class="sec"><h4>Wie soll es werden?' + N + '</h4><div class="tiles mark"><div class="tile">Fein<small>0,25 mm Düse · 0,12 Schicht</small></div><div class="tile on">Normal<small>0,5 mm · 0,25</small></div><div class="tile">Grob und schnell<small>1,0 mm · 0,50</small></div></div></div>', proc()),
  "Über dem Prozess stehen drei Kacheln: Fein, Normal, Grob. Jede wählt Düse und Prozess zusammen."),
 ("B", "B: Schieber", sb(kopf(cards("T1")), '<div class="sec"><h4>Detail' + N + '</h4><div class="mark" style="padding:8px 4px"><div style="height:6px;background:#1f2226;border-radius:3px;position:relative"><div style="position:absolute;left:50%;top:-6px;width:18px;height:18px;border-radius:50%;background:#00ae42;margin-left:-9px"></div></div><div class="row sp hint"><span>fein (0,25)</span><span>normal (0,5)</span><span>grob (1,0)</span></div></div></div>', proc()),
  "Ein Schieber mit drei Rasten statt Kacheln. Braucht weniger Platz."),
 ("C", "C: Vorschlag je Objekt", sb('<div class="sec"><b>Vorschlag des Slicers' + N + '</b><table class="mark" style="margin-top:6px"><tr><th>Objekt</th><th>kleinstes Detail</th><th>Vorschlag</th></tr><tr><td>Gehäuse</td><td>1,2 mm</td><td>0,5 mm</td></tr><tr><td>Zahnrad fein</td><td>0,4 mm</td><td><b>0,25 mm</b></td></tr><tr><td>Sockel</td><td>6 mm</td><td><b>1,0 mm</b></td></tr></table><div class="row" style="margin-top:8px;justify-content:flex-end"><span class="btn g">Übernehmen</span></div></div>'),
  "Der Slicer misst das kleinste Detail jedes Objekts und schlägt die Düse vor. Ein Knopf übernimmt alles."),
])
idee("duesen_5_gemischte_platte", "Düsen-Idee 5: verschiedene Düsen auf einer Platte", "Heute gilt ein Prozess für die ganze Platte. Die 1,0er Düse druckt dann mit den Werten der 0,5er.", [
 ("A", "A: Reiter je Düsengröße über den Werten", sb(kopf(cards("T1")), '<div class="tabs2 mark" style="margin:10px"><div>0,25 mm</div><div class="on">0,5 mm</div><div>1,0 mm</div></div>', proc(), params()),
  "Über den Werten stehen Reiter je Düsengröße, die auf der Platte vorkommt. Jeder Reiter hat seinen eigenen Prozess und eigene Werte."),
 ("B", "B: Tabelle nebeneinander", sb(kopf(cards("T1")), '<div class="sec"><table class="mark"><tr><th></th><th>0,25 mm</th><th>0,5 mm</th><th>1,0 mm</th></tr><tr><td>Schichthöhe</td><td>0,125</td><td>0,25</td><td>0,50</td></tr><tr><td>Linienbreite</td><td>0,27</td><td>0,55</td><td>1,10</td></tr><tr><td>Tempo Wand</td><td>60</td><td>150</td><td>80</td></tr></table><div class="hint">Schichthöhen sind Vielfache: 0,125 × 2 = 0,25 × 2 = 0,50.</div></div>'),
  "Die wichtigsten Werte stehen als Tabelle nebeneinander, eine Spalte je Düsengröße. Die Schichthöhen sind Vielfache voneinander, damit die Lagen zusammenpassen."),
 ("C", "C: Platten nach Düse trennen", '<div class="dlg mark"><b>Auf dieser Platte liegen zwei Düsengrößen</b><p>Gehäuse (0,5 mm) und Sockel (1,0 mm).</p><div class="big"><div><b>Zusammen drucken</b><small>je Düse eigene Werte</small></div><div><b>Auf zwei Platten verteilen</b><small>je Platte eine Düse</small></div></div></div>',
  "Der Slicer fragt, sobald zwei Düsengrößen auf einer Platte liegen: zusammen drucken oder auf zwei Platten verteilen."),
])
ZW = [("Außenwand", 1), ("Innenwand", 1), ("Füllung", 2), ("Stützen", 2), ("Erste Schicht", 1)]
idee("duesen_6_duese_je_zweck", "Düsen-Idee 6: Düse je Zweck (Wand, Füllung, Stützen)", "Mit drei Düsengrößen kann ein Teil außen fein und innen schnell gedruckt werden.", [
 ("A", "A: Tabelle Zweck × Düse", sb('<div class="sec"><b>Welche Düse druckt was?' + N + '</b><table class="mark" style="margin-top:6px"><tr><th>Zweck</th><th>0,25</th><th>0,5</th><th>1,0</th></tr>' + "".join("<tr><td>%s</td>%s</tr>" % (z, "".join("<td>%s</td>" % ("●" if i == k else "○") for i in range(3))) for z, k in ZW) + "</table></div>"),
  "Eine Tabelle: je Zweck (Außenwand, Füllung, Stützen) ein Punkt bei der Düse, die das druckt."),
 ("B", "B: fertige Rezepte", sb('<div class="sec"><h4>Rezept' + N + '</h4><div class="big mark" style="flex-direction:column"><div style="text-align:left"><b>Alles mit 0,5</b><small>ein Kopf, kein Wechsel</small></div><div style="text-align:left;border-color:#00ae42"><b>Schnell: Füllung und Stützen mit 1,0</b><small>etwa 35 % kürzer, ein Wechsel je Lage (Zahl ist ein Beispiel)</small></div><div style="text-align:left"><b>Schön: Außenwand mit 0,25</b><small>feine Oberfläche, deutlich länger</small></div></div></div>'),
  "Statt Tabelle drei fertige Rezepte zum Anklicken. Unter jedem steht, was es an Zeit bringt oder kostet."),
 ("C", "C: Vorschau färbt nach Düse", wide('<div class="stage"><div style="width:240px;height:150px;border:10px solid ' + G05 + ';background:repeating-linear-gradient(45deg,' + G10 + ' 0 8px,#2a2d32 8px 16px)"></div></div><div class="bar mark"><span><span class="dot" style="background:' + G05 + '"></span>Wand: 0,5 mm (T1)</span><span><span class="dot" style="background:' + G10 + '"></span>Füllung: 1,0 mm (T9)</span><span style="margin-left:auto">2 Wechsel je Lage · 1 h 12 min</span></div>'),
  "Die Vorschau färbt nach Düse statt nach Linienart. Unten steht, wie viele Wechsel je Lage das kostet."),
])

# ------------------------------------------------------------------ 10 allgemeine Ideen
def fenster(inhalt, unten=""): return wide('<div class="row" style="align-items:stretch"><div style="width:250px;border-right:1px solid #1d1f23">' + '<div class="sec"><div class="sel">● DTC (5X)</div></div><div class="sec hint">Seitenleiste</div></div><div style="flex:1">' + inhalt + "</div></div>" + unten)
idee("allgemein_01_statusleiste_verbindung", "Idee 1: Statusleiste zeigt, womit der Slicer verbunden ist", "Heute merkt man erst am Fehler, dass Twin, Klipper oder Handy-App an verschiedenen Druckern hängen.", [
 ("A", "A: Leiste unten", fenster('<div class="stage">3D-Ansicht</div>', '<div class="bar mark"><span><span class="dot"></span>Drucker: Klipper-Simulation 127.0.0.1:7125</span><span><span class="dot"></span>Twin folgt demselben Drucker</span><span><span class="dot r"></span>Handy-App: anderer Drucker (Phantom)</span></div>'),
  "Eine Leiste am unteren Rand zeigt Drucker, Twin und Handy-App mit grünem oder rotem Punkt. Rot heißt: hängt an einem anderen Drucker."),
 ("B", "B: Ampel oben rechts", wide('<div class="bar sp"><b>DTC (5X) Slicer</b><span class="mark"><span class="dot"></span><span class="dot"></span><span class="dot r"></span> Verbindungen ⌄</span></div><div class="stage">3D-Ansicht</div>'),
  "Drei Punkte oben rechts. Ein Klick klappt die Einzelheiten auf. Braucht keinen Platz unten."),
 ("C", "C: Hinweis nur bei Fehler", fenster('<div class="stage" style="align-items:flex-start;padding-top:14px"><div class="dlg mark" style="width:520px;padding:10px"><b style="color:#ff9a4d">Handy-App zeigt einen anderen Drucker</b><div class="hint">Sie hängt am Phantom-Drucker, der Slicer druckt in die Klipper-Simulation.</div><div style="margin-top:6px"><span class="btn g">Auf diesen Drucker umstellen</span></div></div></div>'),
  "Nichts Dauerhaftes. Nur wenn etwas nicht zusammenpasst, erscheint oben ein Hinweis mit einem Knopf, der es behebt."),
])
idee("allgemein_02_lange_aktionen_mit_fortschritt", "Idee 2: jede lange Aktion zeigt Fortschritt und lässt sich abbrechen", "Heute steht die Oberfläche still (Laden großer Modelle 3,2 s gemessen, Werkzeug holen, Docks tauschen).", [
 ("A", "A: Balken in der Statusleiste", fenster('<div class="stage">3D-Ansicht bleibt bedienbar</div>', '<div class="bar mark"><span>Lade Kugel_1,3Mio.stl …</span><div class="prog" style="flex:1;margin:0"><i style="width:62%"></i></div><span>62 %</span><span class="btn">Abbrechen</span></div>'),
  "Fortschrittsbalken unten mit Abbrechen. Die Oberfläche bleibt währenddessen bedienbar."),
 ("B", "B: kleines Fenster in der Mitte", fenster('<div class="stage"><div class="dlg mark" style="width:340px"><b>Werkzeug T3 wird geholt</b><div class="prog"><i style="width:40%"></i></div><div class="row sp"><span class="hint">Schritt 2 von 5: fährt zum Dock</span><span class="btn">Abbrechen</span></div></div></div>'),
  "Ein kleines Fenster in der Mitte mit Schritt-Anzeige. Deutlicher, verdeckt aber die Ansicht."),
 ("C", "C: Aufgabenliste rechts unten", fenster('<div class="stage" style="align-items:flex-end;justify-content:flex-end;padding:10px"><div class="dlg mark" style="width:300px;padding:10px"><b>Läuft gerade</b><div class="hint">Spulenprüfung · 3 s</div><div class="prog"><i style="width:80%"></i></div><div class="hint">Docks tauschen · wartet</div></div></div>'),
  "Eine kleine Liste rechts unten zeigt alles, was im Hintergrund läuft, auch mehrere Dinge zugleich."),
])
idee("allgemein_03_pruefung_vor_dem_druck", "Idee 3: Prüfliste vor dem Druck", "Heute fallen falsche Düse, fehlende Spule oder falscher Drucker erst im Druck auf.", [
 ("A", "A: Liste im Druck-Dialog", '<div class="dlg mark"><b>Bereit zum Drucken?</b><table style="margin-top:6px"><tr><td>✔ Düse und Schichthöhe passen (T9 · 0,50 mm)</td></tr><tr><td>✔ Spule in T9 erkannt</td></tr><tr><td style="color:#ff9a4d">✖ Bett ist nicht leer (letzter Druck liegt noch)</td></tr><tr><td>✔ Drucker verbunden</td></tr></table><div class="row" style="justify-content:flex-end;margin-top:8px"><span class="btn">Trotzdem drucken</span><span class="btn g">Erneut prüfen</span></div></div>',
  "Vor dem Senden erscheint eine Liste mit Haken und Kreuzen. Bei einem Kreuz ist Drucken nur über „Trotzdem drucken“ möglich."),
 ("B", "B: Ampel am Druck-Knopf", wide('<div class="bar sp"><span>Platte 1 · 1 h 12 min</span><span class="mark"><span class="dot y"></span>1 Hinweis <span class="btn g">Drucken</span></span></div><div class="stage">Vorschau</div>'),
  "Kein eigenes Fenster. Der Druck-Knopf hat einen Punkt: grün, gelb mit Zahl der Hinweise, rot. Klick auf den Punkt zeigt die Liste."),
 ("C", "C: Prüfung läuft ständig mit", sb(kopf(cards("T9"), 'T9 · Ø 1,0 mm · PLA'), '<div class="sec mark"><span class="chip o">1 Hinweis</span> Bett ist nicht leer <span class="btn" style="float:right;padding:2px 8px">Beheben</span></div>', proc("0.50mm Standard 1.0 nozzle @DTC (5X)")),
  "Die Hinweise stehen dauernd in der Seitenleiste, sobald etwas nicht passt, nicht erst beim Drucken."),
])
idee("allgemein_04_twin_qualitaet", "Idee 4: Twin stellt die Bildqualität selbst ein", "Gemessen am 20.12.: mit Grafikkarte 289 Bilder/s, ohne (Software-Rendering, 4 Kerne) 3 bis 4 Bilder/s.", [
 ("A", "A: automatisch, Anzeige unten rechts", wide('<div class="stage" style="align-items:flex-end;justify-content:flex-end;padding:8px"><span class="chip mark">32 Bilder/s · Qualität: sparsam (automatisch)</span></div>'),
  "Der Twin misst die Bildrate und senkt bei Bedarf selbst Auflösung und Modelldetail. Unten rechts steht, was er gewählt hat."),
 ("B", "B: Schalter mit drei Stufen", wide('<div class="bar sp"><b>Digitaler Zwilling</b><span class="mark">Darstellung: <span class="chip">schön</span><span class="chip g">ausgewogen</span><span class="chip">schnell</span></span></div><div class="stage">3D-Ansicht</div>'),
  "Ein Schalter oben: schön, ausgewogen, schnell. Der Nutzer entscheidet, nichts ändert sich von selbst."),
 ("C", "C: Strichmodell als Notbetrieb", wide('<div class="stage" style="flex-direction:column;gap:8px"><svg width="220" height="170" stroke="#9aa0a8" fill="none" stroke-width="2"><line x1="30" y1="10" x2="100" y2="90"/><line x1="190" y1="10" x2="120" y2="90"/><line x1="110" y1="0" x2="110" y2="90"/><rect x="95" y="90" width="30" height="24"/><ellipse cx="110" cy="150" rx="95" ry="16"/></svg><span class="chip o mark">Strichmodell: Rechner ohne Grafikbeschleunigung</span></div>'),
  "Auf sehr langsamen Rechnern zeigt der Twin nur ein Strichmodell (Arme, Kopf, Bett, Bahn). Dafür läuft es flüssig."),
])
idee("allgemein_05_fehlermeldungen_klartext", "Idee 5: Fehlermeldungen in Klartext mit „Was tun?“", "Beispiel vom 20.12.: „G-Code macro rename of different types ('G28' vs '_DX_BASE_G28')“.", [
 ("A", "A: Klartext oben, Technik aufklappbar", '<div class="dlg mark"><b style="color:#ff9a4d">Klipper startet nicht: Fehler in d5x_bremse.cfg</b><p>Ein Makro benennt G28 in einen Namen um, der nicht erlaubt ist.</p><p><b>Was tun:</b> Die Datei aus PR 14 einspielen und Klipper neu starten.</p><div class="hint">▸ Technische Meldung anzeigen</div></div>',
  "Oben steht in einem Satz, was los ist, darunter „Was tun“. Die technische Meldung ist eingeklappt."),
 ("B", "B: Knopf, der es behebt", '<div class="dlg mark"><b style="color:#ff9a4d">Aufheizen überspringen geht nicht</b><p>Der Dienst dtc-watch in der Simulation ist zu alt.</p><div class="row" style="justify-content:flex-end"><span class="btn">Später</span><span class="btn g">Jetzt aktualisieren</span></div></div>',
  "Wo es eine sichere Abhilfe gibt, bietet die Meldung sie als Knopf an."),
 ("C", "C: Meldungsliste mit Verlauf", wide('<div class="bar"><b>Meldungen</b></div><table class="mark"><tr><th>Zeit</th><th>Was</th><th>Was tun</th></tr><tr><td>14:02</td><td>Pause kam erst nach 148 s</td><td>behoben mit PR 15/16</td></tr><tr><td>14:10</td><td>Handy-App zeigt „Kein Druck aktiv“</td><td>App über den Twin öffnen</td></tr></table>'),
  "Alle Meldungen landen zusätzlich in einer Liste mit Uhrzeit. Nichts geht verloren, wenn man eine Meldung wegklickt."),
])
idee("allgemein_06_werkzeugkarten_mit_spule", "Idee 6: Werkzeugkarten zeigen Material und Spulenstand", "Heute zeigt die Karte nur Nummer und Düse.", [
 ("A", "A: Material und Balken", sb(kopf(cards("T1", extra={t: '<small style="display:block">PLA</small><div class="prog" style="margin:3px 4px 0;height:4px"><i style="width:%d%%"></i></div>' % w for t, w in zip([b[0] for b in BEL], (80, 55, 20, 95, 60, 40, 75, 10))}, mark=True), "T1 · Ø 0,5 mm · PLA · noch etwa 550 g")),
  "Jede Karte zeigt Material und einen Balken für den Spulenstand."),
 ("B", "B: Warnfarbe bei wenig Filament", sb(kopf(cards("T1", cls={"T9": "mark"}, extra={"T9": '<small style="display:block;color:#ff9a4d">fast leer</small>'}), "T9: reicht nicht für diesen Druck (fehlen etwa 40 g)")),
  "Nur die Karte, deren Spule für den Druck nicht reicht, wird orange markiert. Sonst bleibt alles ruhig."),
 ("C", "C: Karte aufklappen", sb(kopf(cards("T1", extra={"T1": '<div class="menu" style="left:0;top:58px"><div><b>T1 · 0,5 mm</b></div><div>PLA · weiß · 550 g</div><div>Dock 2 · zuletzt gereinigt 19.12.</div><div style="color:#aab0b8">Spule wechseln …</div></div>'}, mark=False))),
  "Die Karte bleibt klein. Ein Klick klappt die Einzelheiten auf: Material, Farbe, Rest, Dock."),
])
idee("allgemein_07_startseite", "Idee 7: Startseite mit den drei häufigsten Wegen", "Heute startet der Slicer in der leeren Platte.", [
 ("A", "A: drei große Kacheln", wide('<div class="sec"><div class="big mark" style="padding:30px 10px"><div><b>Modell laden und drucken</b><small>STL, 3MF, STEP</small></div><div><b>Letztes Projekt öffnen</b><small>Gehäuse_v3.3mf · gestern</small></div><div><b>Zeichnen mit dem Stift (T5)</b><small>Bild oder Text</small></div></div></div>'),
  "Beim Start drei große Kacheln für die häufigsten Wege."),
 ("B", "B: Liste der letzten Projekte", wide('<div class="sec"><b>Zuletzt</b><table class="mark" style="margin-top:6px"><tr><td>Gehäuse_v3.3mf</td><td>gestern</td><td>1 h 12 min · T1, T9</td></tr><tr><td>Benchy_3Lagen.3mf</td><td>19.12.</td><td>4 min · T0</td></tr></table><div style="margin-top:10px"><span class="btn g">Neues Projekt</span></div></div>'),
  "Beim Start eine Liste der letzten Projekte mit Dauer und Köpfen, darunter „Neues Projekt“."),
 ("C", "C: keine Startseite, Hinweis in der leeren Platte", wide('<div class="stage" style="flex-direction:column;gap:8px"><div class="mark" style="border:2px dashed #6a707a;border-radius:12px;padding:26px 50px;text-align:center">Modell hierher ziehen<div class="hint">oder Strg+I · letztes Projekt: Gehäuse_v3.3mf</div></div></div>'),
  "Keine eigene Seite. Die leere Platte zeigt, was man tun kann, und nennt das letzte Projekt."),
])
idee("allgemein_08_ein_starter", "Idee 8: ein sichtbarer Starter für Simulation, Twin und App", "Heute startet der Slicer den Twin versteckt (PowerShell bleibt im Hintergrund zurück), die Simulation läuft getrennt.", [
 ("A", "A: Fenster „DTC starten“", '<div class="dlg mark"><b>DTC (5X) starten</b><table style="margin-top:6px"><tr><td><span class="dot"></span>Klipper-Simulation</td><td>läuft</td><td><span class="btn" style="padding:1px 8px">Neu starten</span></td></tr><tr><td><span class="dot"></span>Twin</td><td>läuft · Port 8766</td><td><span class="btn" style="padding:1px 8px">Öffnen</span></td></tr><tr><td><span class="dot y"></span>Handy-App</td><td>bereit</td><td><span class="btn" style="padding:1px 8px">Öffnen</span></td></tr></table><div class="row" style="justify-content:flex-end;margin-top:8px"><span class="btn">Alles beenden</span></div></div>',
  "Ein kleines Fenster zeigt alle Teile mit Zustand und je einem Knopf. „Alles beenden“ räumt auch die versteckten Prozesse weg."),
 ("B", "B: Symbol in der Taskleiste", '<div class="dlg mark" style="width:260px"><b>DTC (5X)</b><div class="hint"><span class="dot"></span>Simulation · <span class="dot"></span>Twin · <span class="dot y"></span>App</div><div style="margin-top:6px">Twin öffnen<br>Handy-App öffnen<br>Simulation neu starten<br>Alles beenden</div></div>',
  "Ein Symbol neben der Uhr mit einem kurzen Menü. Kein eigenes Fenster."),
 ("C", "C: Reiter „Gerät“ im Slicer", wide('<div class="ptabs" style="padding-top:8px"><span>Vorbereiten</span><span>Vorschau</span><span class="on">Gerät</span></div><div class="bar mark"><span><span class="dot"></span>Simulation</span><span><span class="dot"></span>Twin</span><span><span class="dot y"></span>App</span><span style="margin-left:auto" class="btn">Neu starten</span><span class="btn">Alles beenden</span></div><div class="stage">Twin-Ansicht</div>'),
  "Alles im Reiter Gerät des Slicers: eine Zeile mit Zustand und Knöpfen über der Twin-Ansicht."),
])
idee("allgemein_09_zeiten_messen", "Idee 9: eingebauter Zeitmesser für Toms Laptop", "Tom verlangt Vorher/Nachher-Zeiten auf seinem Laptop. Heute lässt sich das nur am fremden PC messen.", [
 ("A", "A: Knopf „Geschwindigkeit messen“", '<div class="dlg mark"><b>Geschwindigkeit messen</b><table style="margin-top:6px"><tr><th>Vorgang</th><th>Zeit</th></tr><tr><td>Start bis bedienbar</td><td>1,9 s</td></tr><tr><td>Benchy laden</td><td>0,69 s</td></tr><tr><td>Benchy slicen</td><td>1,61 s</td></tr><tr><td>Reiter wechseln</td><td>0,11 bis 0,28 s</td></tr><tr><td>Twin Bildrate</td><td>289 Bilder/s</td></tr></table><div class="hint">Zahlen: Messung am Heim-PC vom 19./20.12., als Beispiel.</div><div class="row" style="justify-content:flex-end;margin-top:6px"><span class="btn g">Ergebnis kopieren</span></div></div>',
  "Ein Knopf im Hilfe-Menü misst die wichtigsten Vorgänge auf dem eigenen Rechner. „Ergebnis kopieren“ legt die Tabelle für das Issue in die Zwischenablage."),
])
idee("allgemein_10_texte_pruefen_im_bau", "Idee 10: der Bau prüft die deutschen Texte", "Englische Texte in der deutschen Oberfläche kamen daher, dass nur build_win.bat die Texte neu schrieb.", [
 ("A", "A: Bau bricht bei fehlenden Texten ab", '<div class="dlg mark" style="font-family:Consolas,monospace;font-size:12px"><b>Bau · Prüfung der Texte</b><div style="margin-top:6px;color:#ff9a4d">FEHLER: 2 Texte ohne deutsche Fassung</div><div>SidebarLayout.cpp:212 „Add-on: none connected“</div><div>SpeedBar.cpp:88 „Filament flow limits the speed“</div><div class="hint">Bau angehalten. Texte in resources/d5x/i18n/de.json ergänzen.</div></div>',
  "Nicht optisch: Der Bau zählt die Texte ohne deutsche Fassung und hält an, wenn einer fehlt. So kommt kein englischer Text mehr bis zu Tom. (Dass jeder Bau die Texte neu schreibt, ist in PR 12 schon gebaut.)"),
])

def liesmich(ordner, titel, text, bilder):
    z = [f"# {titel}", "", "Belegung (Tom, dauerhaft): T0 0,25 · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm.", "", text, "", "Die Bilder sind gezeichnete Vorschläge, keine Bildschirmfotos des Slicers. Gebaut wird erst nach Toms Auswahl.", ""]
    for k, bt, _, note in bilder: z += [f"## {bt}", "", f"![{k}]({k}.png)", "", f"- {note}", ""]
    return "\n".join(z)

if __name__ == "__main__":
    with sync_playwright() as pw:
        b = pw.chromium.launch(channel="chrome", headless=True, args=["--no-sandbox"])
        pg = b.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2)
        n = 0
        for ordner, (titel, text, bilder) in V.items():
            d = os.path.join(OUT, ordner); os.makedirs(d, exist_ok=True)
            for k, bt, inhalt, note in bilder:
                pg.set_content(seite(bt, inhalt, note)); pg.locator("#shot").screenshot(path=os.path.join(d, k + ".png")); n += 1
            open(os.path.join(d, "LIESMICH.md"), "w", encoding="utf-8").write(liesmich(ordner, titel, text, bilder))
        b.close()
    print(len(V), "Ordner,", n, "Bilder")
