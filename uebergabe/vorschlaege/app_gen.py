"""Handy-App-Ueberarbeitung (Issue 17, Tom 17:15 Punkt 13): 20 Vorschlaege x 3 Varianten A/B/C als gezeichnete Handy-Skizzen.
Keine Bildschirmfotos der echten App. Groesse wie Galaxy S23 Ultra (412 x 915 CSS-px). python app_gen.py <ausgabe>"""
import sys, os
from playwright.sync_api import sync_playwright
OUT = sys.argv[1]
CSS = """*{box-sizing:border-box}body{margin:0;background:#e9ebee;font:14px/1.35 'Segoe UI',Inter,Arial,sans-serif}
#shot{display:inline-block;padding:14px}
.ph{width:412px;height:915px;background:#111418;border-radius:34px;padding:10px;box-shadow:0 6px 20px rgba(0,0,0,.25)}
.scr{width:100%;height:100%;background:#f4f5f7;border-radius:26px;overflow:hidden;position:relative;color:#1c1f24}
.dark .scr{background:#16191d;color:#e8eaed}
.top{height:44px;display:flex;align-items:center;justify-content:space-between;padding:0 18px;font-size:12px;color:#666}
.hd{padding:4px 16px 10px;display:flex;justify-content:space-between;align-items:center}.hd b{font-size:20px}
.card{background:#fff;margin:8px 12px;border-radius:16px;padding:12px;box-shadow:0 1px 3px rgba(0,0,0,.08)}
.dark .card{background:#22262b}
.cam{height:200px;border-radius:12px;background:linear-gradient(160deg,#5b6470,#2b3037);position:relative;color:#fff}
.cam .lb{position:absolute;left:8px;top:8px;background:rgba(0,0,0,.45);border-radius:6px;padding:2px 7px;font-size:11px}
.bed{position:absolute;left:50%;bottom:22px;width:150px;height:44px;margin-left:-75px;border-radius:50%;background:#9a7b55;opacity:.9}
.part{position:absolute;left:50%;bottom:44px;width:34px;height:40px;margin-left:-17px;background:#26a69a;border-radius:4px}
.bar{height:8px;background:#dde1e6;border-radius:5px;overflow:hidden}.bar i{display:block;height:100%;background:#008334}
.row{display:flex;gap:8px;align-items:center}.sp{justify-content:space-between}.c{text-align:center}
.btn{flex:1;text-align:center;padding:11px 6px;border-radius:12px;background:#e6e9ed;font-weight:600}
.btn.g{background:#008334;color:#fff}.btn.r{background:#c62828;color:#fff}.btn.o{background:#fff;border:1.5px solid #c62828;color:#c62828}
.dark .btn{background:#2f343a}
.pill{display:inline-block;padding:2px 9px;border-radius:10px;background:#e3f2e8;color:#00672a;font-size:12px;font-weight:600}
.pill.w{background:#fff1e0;color:#a45200}.pill.r{background:#fde4e4;color:#b71c1c}
.tb{position:absolute;left:0;right:0;bottom:0;height:64px;background:#fff;display:flex;border-top:1px solid #e2e5e9}
.dark .tb{background:#1d2125;border-color:#2c3137}
.tb div{flex:1;text-align:center;font-size:11px;padding-top:10px;color:#777}.tb div b{display:block;font-size:18px}.tb .on{color:#008334}
.t{display:flex;flex-wrap:wrap;gap:6px}.tool{width:calc(20% - 5px);background:#eef0f3;border-radius:10px;text-align:center;padding:6px 0;font-size:11px}
.tool i{display:block;width:16px;height:16px;border-radius:50%;margin:0 auto 3px}.tool.on{outline:2px solid #008334}
.dark .tool{background:#2a2f35}
.big{font-size:34px;font-weight:700}.s{font-size:12px;color:#7a8089}
.note{position:absolute;left:10px;right:10px;bottom:72px;background:#fff7ec;border-left:5px solid #ff9a4d;border-radius:8px;padding:8px 10px;font-size:12.5px;color:#3a2a10}
.note b{display:block}
.ring{width:120px;height:120px;border-radius:50%;background:conic-gradient(#008334 0 62%,#dde1e6 62% 100%);display:flex;align-items:center;justify-content:center;margin:auto}
.ring div{width:96px;height:96px;border-radius:50%;background:#fff;display:flex;align-items:center;justify-content:center;font-size:26px;font-weight:700}
.dark .ring div{background:#22262b}
.lst div{display:flex;justify-content:space-between;padding:9px 0;border-bottom:1px solid #eceef1}
.sw{width:40px;height:22px;border-radius:11px;background:#008334;position:relative}.sw:after{content:'';position:absolute;right:3px;top:3px;width:16px;height:16px;border-radius:50%;background:#fff}
.sw.off{background:#c5cad1}.sw.off:after{left:3px;right:auto}
"""
COL = ["#e8862f", "#3d8fe0", "#e04a4a", "#3cb371", "#bbb", "#333", "#26a69a", "#8e63c7", "#e0418a", "#8d6e63"]
DUE = ["0,25", "0,5", "0,5", "0,5", "leer", "Stift", "0,5", "0,5", "0,5", "1,0"]
def tools(on=1, n=10):
    return '<div class="t">' + "".join(f'<div class="tool{" on" if i == on else ""}"><i style="background:{COL[i]}"></i><b>T{i}</b><br><span class="s">{DUE[i]}</span></div>' for i in range(n)) + "</div>"
def cam(lb="K1 Übersicht", h=200, extra=""):
    return f'<div class="cam" style="height:{h}px"><span class="lb">{lb}</span><div class="bed"></div><div class="part"></div>{extra}</div>'
def tabbar(on=0, items=("⌂ Drucker", "◉ Kamera", "▤ Dateien", "⚙ Mehr")):
    return '<div class="tb">' + "".join(f'<div class="{"on" if i == on else ""}"><b>{x.split()[0]}</b>{x.split(None, 1)[1]}</div>' for i, x in enumerate(items)) + "</div>"
def head(t="DTC (5X)", r='<span class="pill">druckt</span>'):
    return f'<div class="top"><span>9:41</span><span>▮▮▮ ◔</span></div><div class="hd"><b>{t}</b>{r}</div>'
def prog(p=62, rest="1 h 12 min"):
    return f'<div class="row sp"><span class="big">{p} %</span><span class="s">noch {rest}<br>Lage 118 / 240</span></div><div class="bar" style="margin-top:6px"><i style="width:{p}%"></i></div>'
def ctrl(): return '<div class="row" style="margin-top:10px"><div class="btn">❚❚ Pause</div><div class="btn o">■ Stopp</div></div>'
def temps(): return '<div class="row sp s" style="margin-top:8px"><span>Düse 220/220 °C</span><span>Bett 55/55 °C</span><span>Kammer 38 °C</span></div>'
V = {}
def idee(k, titel, varianten): V[k] = (titel, varianten)
# ---------- 20 Vorschlaege, je drei Varianten (body-HTML, Stichpunkt)
idee("01_startseite", "Startseite", [
  (head() + '<div class="card">' + cam() + '<div style="margin-top:10px">' + prog() + "</div>" + ctrl() + "</div>" + '<div class="card">' + temps() + "</div>" + tabbar(), "Kamera oben, darunter Fortschritt und Pause/Stopp: alles Wichtige ohne Scrollen (wie Bambu Handy)."),
  (head() + '<div class="card c"><div class="ring"><div>62 %</div></div><div class="s" style="margin-top:6px">noch 1 h 12 min · Lage 118/240</div>' + ctrl() + '</div><div class="card">' + cam(h=140) + "</div>" + tabbar(), "Großer Fortschrittsring zuerst, Kamera klein darunter: auf einen Blick „wie lange noch“."),
  (head() + '<div class="card">' + cam(h=330) + '</div><div class="card">' + prog() + "</div>" + tabbar(), "Kamera fast bildschirmgroß, Steuerung erst im Kamera-Tab: für Leute, die vor allem zuschauen.")])
idee("02_kamera_vollbild", "Kamera im Vollbild", [
  ('<div class="scr" style="background:#000">' + cam("K1 Übersicht", 895, '<div style="position:absolute;left:0;right:0;bottom:0;padding:16px;background:linear-gradient(transparent,rgba(0,0,0,.7))">62 % · noch 1 h 12 min<div class="row" style="margin-top:8px"><div class="btn">❚❚</div><div class="btn o">■</div></div></div>') + "</div>", "Hochkant-Vollbild mit halbdurchsichtiger Leiste unten (Fortschritt, Pause, Stopp)."),
  ('<div class="scr" style="background:#000"><div style="transform:rotate(90deg);transform-origin:center;position:absolute;left:-245px;top:245px;width:875px;height:375px">' + cam("K1 Übersicht", 375) + "</div></div>", "Quer gedreht automatisch beim Drehen des Handys, Bedienelemente ausgeblendet bis Tippen."),
  ('<div class="scr" style="background:#000">' + cam("K1", 440) + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:4px;margin-top:4px">' + "".join(cam(x, 200) for x in ("K2 Docks", "K3 Erste Schicht", "K4 Werkzeugbahnhof")) + "</div></div>", "Eine große Kamera plus drei kleine darunter, Tippen tauscht.")])
idee("03_kamerawahl", "Kameras wechseln", [
  (head() + '<div class="card">' + cam() + '<div class="row" style="margin-top:8px">' + "".join(f'<div class="btn{" g" if i == 0 else ""}">K{i+1}</div>' for i in range(4)) + "</div></div>" + tabbar(1), "Vier kurze Knöpfe K1–K4 unter dem Bild, Name steht im Bild."),
  (head() + '<div class="card">' + cam() + '<div class="c s" style="margin-top:6px">● ○ ○ ○ wischen für nächste Kamera</div></div>' + tabbar(1), "Wischen zwischen den Kameras, Punkte zeigen welche."),
  (head() + '<div class="card"><div style="display:grid;grid-template-columns:1fr 1fr;gap:6px">' + "".join(cam(x, 150) for x in ("K1 Übersicht", "K2 Docks", "K3 Erste Schicht", "K4 Werkzeugbahnhof")) + "</div></div>" + tabbar(1), "Raster aller vier Kameras, Tippen öffnet groß.")])
idee("04_fortschritt", "Fortschritt anzeigen", [
  (head() + '<div class="card">' + prog() + "</div>" + tabbar(), "Prozent groß, Balken, Restzeit und Lage."),
  (head() + '<div class="card c"><div class="ring"><div>62 %</div></div><div class="s">fertig um 10:53</div></div>' + tabbar(), "Ring mit Uhrzeit „fertig um“ statt Restdauer."),
  (head() + '<div class="card"><div class="s">Ablauf</div><div style="display:flex;height:16px;border-radius:6px;overflow:hidden;margin-top:6px"><i style="flex:8;background:#2f62b5"></i><i style="flex:3;background:#a85708"></i><i style="flex:40;background:#00742f"></i><i style="flex:4;background:#a85708"></i><i style="flex:45;background:#00742f;opacity:.35"></i></div><div class="s" style="margin-top:6px">Start · Wechsel · Drucken · Wechsel · Rest</div></div>' + tabbar(), "Farbige Zeitleiste wie im Twin: Start, Wechsel, Drucken.")])
idee("05_pause_stopp", "Pause und Stopp sicher", [
  (head() + '<div class="card">' + prog() + ctrl() + '</div><div class="note"><b>Druck wirklich stoppen?</b>Der Auftrag kann nicht fortgesetzt werden. [Abbrechen] [Stoppen]</div>' + tabbar(), "Stopp fragt nach, Pause nicht."),
  (head() + '<div class="card">' + prog() + '<div class="btn r" style="margin-top:10px">■ gedrückt halten zum Stoppen</div></div>' + tabbar(), "Stopp nur durch 1 s Halten, kein Dialog."),
  (head() + '<div class="card">' + prog() + '<div class="row" style="margin-top:10px"><div class="btn">❚❚ Pause</div></div><div class="s c" style="margin-top:8px">Stopp im Menü ⋮</div></div>' + tabbar(), "Stopp versteckt im Menü, Pause groß.")])
idee("06_temperaturen", "Temperaturen", [
  (head() + '<div class="card">' + temps() + "</div>" + tabbar(), "Eine Zeile mit drei Werten."),
  (head() + '<div class="card"><div class="row">' + "".join(f'<div class="btn" style="background:#fff3e8"><div class="big" style="font-size:22px">{a}</div><span class="s">{b}</span></div>' for a, b in (("220°", "Düse T1"), ("55°", "Bett"), ("38°", "Kammer"))) + "</div></div>" + tabbar(), "Drei Kacheln, Tippen zum Ändern."),
  (head() + '<div class="card"><div class="s">Düse T1</div><svg width="360" height="90"><polyline fill="none" stroke="#e8862f" stroke-width="2" points="0,80 40,70 80,40 120,22 160,20 360,20"/><polyline fill="none" stroke="#3d8fe0" stroke-width="2" points="0,80 60,60 140,50 360,50"/></svg><div class="s">Verlauf der letzten 10 min</div></div>' + tabbar(), "Kurve der letzten 10 Minuten für Düse und Bett.")])
idee("07_werkzeuge", "Werkzeuge und Düsen", [
  (head() + '<div class="card"><div class="s">Werkzeuge</div>' + tools() + "</div>" + tabbar(), "Zehn Kacheln wie im Twin: Farbe, Düse, aktives umrandet."),
  (head() + '<div class="card lst">' + "".join(f'<div><span><i style="display:inline-block;width:12px;height:12px;border-radius:50%;background:{COL[i]}"></i> T{i} · {DUE[i]} mm</span><span class="s">{"im Kopf" if i == 1 else "im Dock"}</span></div>' for i in (0, 1, 2, 3, 6, 7, 8, 9)) + "</div>" + tabbar(), "Liste mit Zustand je Werkzeug."),
  (head() + '<div class="card c"><svg width="360" height="130"><rect x="5" y="20" width="350" height="8" fill="#999"/>' + "".join(f'<rect x="{8+i*35}" y="30" width="28" height="70" rx="4" fill="{"#fff" if i == 1 else COL[i]}" stroke="#555"/><text x="{22+i*35}" y="118" font-size="11" text-anchor="middle">T{i}</text>' for i in range(10)) + '<text x="44" y="70" font-size="10" text-anchor="middle">im Kopf</text></svg><div class="s">Dockreihe wie an der Maschine (leeres Fach = Werkzeug im Kopf)</div></div>' + tabbar(), "Bild der Dockreihe wie sie an der Maschine hängt.")])
idee("08_filament", "Filament und ACE", [
  (head() + '<div class="card"><div class="s">ACE 1</div><div class="row" style="margin-top:6px">' + "".join(f'<div class="btn" style="background:{c};color:#fff">{p}%</div>' for c, p in (("#e8862f", 80), ("#3d8fe0", 45), ("#e04a4a", 10), ("#3cb371", 95))) + "</div></div>" + tabbar(), "Spulen als Farbkacheln mit Restmenge."),
  (head() + '<div class="card"><div class="row sp"><span>T3 · Rot PLA</span><span class="pill w">nur noch 10 %</span></div><div class="s">reicht für diesen Druck: nein, 14 g fehlen</div></div>' + tabbar(), "Warnung, ob die Spule für den Druck reicht."),
  (head() + '<div class="card c"><svg width="200" height="200"><circle cx="100" cy="100" r="80" fill="none" stroke="#e04a4a" stroke-width="30" stroke-dasharray="50 500"/><circle cx="100" cy="100" r="80" fill="none" stroke="#eee" stroke-width="30" stroke-dasharray="0 50 450"/></svg><div>T3 Rot PLA · 120 g</div></div>' + tabbar(), "Eine Spule groß als Ring, Wischen zur nächsten.")])
idee("09_benachrichtigungen", "Benachrichtigungen", [
  ('<div class="scr" style="background:#2b3037">' + '<div class="card" style="margin-top:80px">DTC (5X) · Druck fertig<br><span class="s">Benchy · 1 h 52 min</span></div>' + '<div class="card">DTC (5X) · Erste Schicht prüfen<br><span class="s">Bild von K3 ansehen</span></div></div>', "Mitteilung bei fertig, Fehler, erster Schicht."),
  (head() + '<div class="card lst"><div><span>Druck fertig</span><div class="sw"></div></div><div><span>Fehler / Pause</span><div class="sw"></div></div><div><span>Erste Schicht fertig</span><div class="sw off"></div></div><div><span>Spule fast leer</span><div class="sw"></div></div><div><span>Nachts still (22–7 Uhr)</span><div class="sw"></div></div></div>' + tabbar(3), "Einstellbar je Ereignis, mit Nachtruhe."),
  ('<div class="scr" style="background:#2b3037"><div class="card" style="margin-top:80px">DTC (5X) · Pause: Filament T3 leer' + cam(h=110) + '<div class="row" style="margin-top:6px"><div class="btn g">Weiter</div><div class="btn o">Stopp</div></div></div></div>', "Mitteilung mit Bild und Knöpfen direkt darin.")])
idee("10_fehler", "Fehler mit Hilfe", [
  (head(r='<span class="pill r">Fehler</span>') + '<div class="card"><b>Düse T1 verstopft?</b><div class="s">Kein Filamentfluss seit Lage 42.</div><div class="row" style="margin-top:8px"><div class="btn g">Anleitung</div><div class="btn">Quittieren</div></div></div>' + tabbar(), "Klartext, Ursache, Knopf zur Anleitung."),
  (head(r='<span class="pill r">Fehler</span>') + '<div class="card">' + cam("K2 Docks", 160) + '<b style="display:block;margin-top:8px">Werkzeug T1 nicht im Dock erkannt</b><div class="s">Bild zum Zeitpunkt des Fehlers</div></div>' + tabbar(), "Kamerabild vom Moment des Fehlers dabei."),
  (head(r='<span class="pill r">Fehler</span>') + '<div class="card"><b>Schritt 1/3</b><div class="s">Kopf parkt. Düse T1 abkühlen lassen …</div><div class="bar" style="margin-top:8px"><i style="width:33%"></i></div><div class="btn g" style="margin-top:10px">Weiter</div></div>' + tabbar(), "Geführte Behebung Schritt für Schritt.")])
idee("11_historie", "Druckhistorie", [
  (head() + '<div class="card lst">' + "".join(f'<div><span>{a}</span><span class="pill{c}">{b}</span></div>' for a, b, c in (("Benchy", "fertig", ""), ("Halter v3", "gestoppt", " r"), ("Logo Stift", "fertig", ""), ("Vase", "fertig", ""))) + "</div>" + tabbar(2), "Liste mit Ergebnis."),
  (head() + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:8px 12px">' + "".join(f'<div class="card" style="margin:0">{cam(n, 110)}<span class="s">{n}</span></div>' for n in ("Benchy", "Halter v3", "Logo", "Vase")) + "</div>" + tabbar(2), "Kacheln mit letztem Kamerabild."),
  (head() + '<div class="card"><div class="s">Dezember</div><div class="big">23 Drucke</div><div class="s">41 h · 1,2 kg · 2 abgebrochen</div></div>' + tabbar(2), "Monatsübersicht mit Zahlen.")])
idee("12_druck_starten", "Druck starten vom Handy", [
  (head() + '<div class="card lst">' + "".join(f'<div><span>{a}</span><span class="s">{b}</span></div>' for a, b in (("Benchy.gcode", "1 h 52"), ("Halter.gcode", "3 h 10"), ("Logo_Stift.gcode", "12 min"))) + "</div>" + tabbar(2), "Dateien vom Drucker, Tippen startet nach Nachfrage."),
  (head() + '<div class="card"><b>Benchy.gcode</b><div class="s">1 h 52 · T1, T3 · 18 g</div>' + tools(1) + '<div class="btn g" style="margin-top:10px">Prüfen und starten</div></div>' + tabbar(2), "Vor dem Start: welche Werkzeuge, ob Filament reicht."),
  (head() + '<div class="card c">' + cam("K1 Übersicht", 160) + '<b style="display:block;margin-top:8px">Bett leer?</b><div class="row" style="margin-top:8px"><div class="btn g">Ja, starten</div><div class="btn">Abbrechen</div></div></div>' + tabbar(2), "Kamerabild „Bett leer?“ vor dem Start.")])
idee("13_tempo", "Tempo ändern", [
  (head() + '<div class="card"><div class="row">' + "".join(f'<div class="btn{" g" if x == "Standard" else ""}">{x}</div>' for x in ("Leise", "Standard", "Sport", "Turbo")) + "</div></div>" + tabbar(), "Vier Stufen wie bei Bambu."),
  (head() + '<div class="card"><div class="s">Tempo 100 %</div><input type="range" style="width:100%"></div>' + tabbar(), "Schieber 50–150 %."),
  (head() + '<div class="card"><div class="row"><div class="btn">−</div><div class="big c" style="flex:2">100 %</div><div class="btn">+</div></div></div>' + tabbar(), "Plus/Minus in 10-%-Schritten.")])
idee("14_licht", "Licht in der Kammer", [
  (head() + '<div class="card lst"><div><span>Kammerlicht</span><div class="sw"></div></div></div>' + tabbar(), "Ein Schalter."),
  (head() + '<div class="card"><div class="s">Helligkeit</div><input type="range" style="width:100%"></div>' + tabbar(), "Helligkeit stufenlos."),
  (head() + '<div class="card">' + cam() + '<div class="btn" style="position:relative;margin-top:-50px;margin-left:300px;width:44px">💡</div></div>' + tabbar(), "Lichtknopf direkt im Kamerabild.")])
idee("15_zeitraffer", "Zeitraffer", [
  (head() + '<div class="card">' + cam("Zeitraffer Benchy", 220) + '<div class="row" style="margin-top:8px"><div class="btn">▶</div><div class="btn">Teilen</div></div></div>' + tabbar(2), "Fertiger Zeitraffer je Druck zum Ansehen und Teilen."),
  (head() + '<div class="card lst"><div><span>Zeitraffer aufnehmen</span><div class="sw"></div></div><div><span>Kamera</span><span class="s">K1 ⌄</span></div><div><span>Bild je Lage</span><div class="sw"></div></div></div>' + tabbar(3), "Einstellungen vor dem Druck."),
  (head() + '<div class="card"><div class="s">Lage 118</div><input type="range" style="width:100%">' + cam(h=180) + "</div>" + tabbar(2), "Durch die Lagen scrubben wie im Twin.")])
idee("16_hell_dunkel", "Hell und dunkel", [
  (head() + '<div class="card">' + prog() + "</div>" + tabbar(), "Hell (heute)."),
  ('<div class="dark" style="height:100%"><div class="scr">' + head() + '<div class="card">' + prog() + "</div>" + tabbar() + "</div></div>", "Dunkel, folgt der Handy-Einstellung."),
  (head() + '<div class="card lst"><div><span>Darstellung</span><span class="s">wie Handy ⌄</span></div></div>' + tabbar(3), "Wahl im Menü: hell, dunkel, wie Handy.")])
idee("17_navigation", "Navigation", [
  (head() + '<div class="card">' + prog() + "</div>" + tabbar(), "Vier Tabs unten: Drucker, Kamera, Dateien, Mehr."),
  (head() + '<div class="card">' + prog() + "</div>" + tabbar(0, ("⌂ Start", "◉ Kamera", "⚙ Mehr")), "Nur drei Tabs, Dateien unter Start."),
  ('<div class="top"><span>☰</span><span>DTC (5X)</span><span></span></div><div class="card">' + prog() + "</div>", "Menü links (Hamburger), mehr Platz für Inhalte.")])
idee("18_mehrere_drucker", "Mehrere Drucker", [
  (head("Meine Drucker", "") + "".join(f'<div class="card row sp"><span><b>{n}</b><br><span class="s">{s}</span></span><span class="pill{c}">{p}</span></div>' for n, s, c, p in (("DTC (5X)", "Benchy 62 %", "", "druckt"), ("Prüfstand", "bereit", " w", "frei"))) + tabbar(), "Liste aller Drucker mit Zustand."),
  (head('DTC (5X) ⌄', "") + '<div class="card">' + prog() + "</div>" + tabbar(), "Umschalten oben im Titel."),
  (head("Meine Drucker", "") + '<div style="display:grid;grid-template-columns:1fr 1fr;gap:8px;padding:8px 12px">' + "".join(f'<div class="card" style="margin:0">{cam(n, 100)}</div>' for n in ("DTC (5X)", "Prüfstand")) + "</div>" + tabbar(), "Kacheln mit Kamerabild.")])
idee("19_wartung", "Wartung und Kalibrieren", [
  (head() + '<div class="card lst"><div><span>Düsenversatz messen</span><span class="s">vor 3 Tagen</span></div><div><span>Bett vermessen</span><span class="s">vor 1 Tag</span></div><div><span>Station leeren</span><span class="pill w">voll 80 %</span></div></div>' + tabbar(3), "Liste mit „zuletzt“ und Warnung."),
  (head() + '<div class="card"><b>Wartung fällig</b><div class="s">Arme schmieren: 200 h erreicht</div><div class="btn g" style="margin-top:8px">Anleitung</div></div>' + tabbar(3), "Hinweis nach Betriebsstunden."),
  (head() + '<div class="card"><div class="row">' + "".join(f'<div class="btn">{x}</div>' for x in ("Kalibrieren", "Reinigen", "Wechseln")) + "</div></div>" + tabbar(3), "Drei Knöpfe wie die untere Leiste im Twin.")])
idee("20_zeichnen", "Zeichnen mit dem Stift", [
  (head(r='<span class="pill">zeichnet</span>') + '<div class="card">' + cam("K1 Blatt", 200) + '<div style="margin-top:8px">' + prog(40, "6 min") + "</div></div>" + tabbar(), "Wie Drucken, mit Blatt-Kamera."),
  (head() + '<div class="card c"><div style="height:220px;background:#fff;border:1px solid #ddd;border-radius:8px;display:flex;align-items:center;justify-content:center">Foto wählen</div><div class="row" style="margin-top:8px"><div class="btn g">Wellen</div><div class="btn">Strich</div><div class="btn">Schraffur</div></div></div>' + tabbar(2), "Foto vom Handy direkt zeichnen lassen, Verfahren wählen."),
  (head() + '<div class="card"><b>Blatt hinlegen</b><div class="s">Die Kameras suchen das Blatt …</div>' + cam("K1 Blatt erkannt ✓", 200) + '<div class="btn g" style="margin-top:8px">Ausrichten und zeichnen</div></div>' + tabbar(), "Assistent: Blatt hinlegen, Kamera erkennt es, los.")])
os.makedirs(OUT, exist_ok=True)
with sync_playwright() as p:
    b = p.chromium.launch(channel="chrome", args=["--no-sandbox"]); pg = b.new_page(viewport={"width": 460, "height": 960})
    for k, (titel, vs) in V.items():
        d = os.path.join(OUT, "app_" + k); os.makedirs(d, exist_ok=True); lies = ["# " + titel, ""]
        for lab, (body, txt) in zip("ABC", vs):
            inner = body if body.startswith('<div class="scr"') else ('<div class="scr">' + body + "</div>") if not body.startswith('<div class="dark"') else body
            pg.set_content(f'<html><head><meta charset="utf-8"><style>{CSS}</style></head><body><div id="shot"><div class="ph">{inner}</div></div></body></html>')
            pg.locator("#shot").screenshot(path=os.path.join(d, lab + ".png"))
            lies.append(f"- **{lab}.png:** {txt}")
        open(os.path.join(d, "LIESMICH.md"), "w").write("\n".join(lies) + "\n")
    b.close()
print(len(V), "Vorschlaege")
