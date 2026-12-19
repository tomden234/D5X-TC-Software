"""D5X-TC v15 - Zeichnungssatz Teil 1 (Blatt 1 - 8).   python3 -m v12.sheets_15 [Blattnummern]  ->  v12/out/D5X-TC_v15_Zeichnungen.pdf"""
import os, sys, json, math, re
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as DW, head12 as H, delta15 as D, g15 as G, modell15 as M, huelle15 as HU, anbau15 as AN, elek15 as EL
OUT = F.OUT; NR = "D5X-15"; TOT = 16; EZ = G.EZ; de = G.de
def Sheet(*a, zusatz=False, **k):
    a = list(a)
    if len(a) > 5 and len(a[5]) > 118:                                   # Untertitel passt nur bis rund 118 Zeichen in das Schriftfeld
        t = a[5][:118]; cut = max(t.rfind("; "), t.rfind(", "), t.rfind(": ")); a[5] = t[:cut] if cut > 60 else t
    return DW.Sheet(*a, line="D5X-TC v15  |  Vollversion mit allen Anbauten (Detail-CAD)", status="Option: nur Zeichnung, nicht im CAD-Modell" if zusatz else "Detail-CAD v15 – mit den Körpern geprüft, Freigabe offen", date="2026-12-04", **k)
c_ = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
def J(): return json.load(open(D.JS))
def teile(tcp=(0.0, 0.0, 150.0)): return M.modell(tcp)
def opak(P, col=None, a=1.0): return [dict(p, alpha=a, **({"col": col} if col else {})) for p in P]
def mark(s, V, p3, txt, dx=10.0, dy=6.0, fs=3.0):
    x, y = V.p2(np.asarray(p3, float)); s.ax.plot([x, x + dx], [y, y + dy], color="k", lw=0.25, zorder=70); s.ax.plot([x], [y], "o", ms=1.0, color="k", zorder=71); s.text(x + dx + (0.6 if dx >= 0 else -0.6), y + dy, txt, fs, ha="left" if dx >= 0 else "right")
NOSCR = lambda p: p["grp"] not in ("Schrauben", "Dichtung", "Huelle")
ROOF = ("Dachholm", "Kopfrahmen", "Kabelkanal_Dach", "Deckel", "Deckenblech", "Deckenwinkel", "Daemmung_Decke", "CPAP", "Schlauchanker", "Leitung_", "Stirnblock_Dach", "Stirnblock_Kopf", "Winkel_Dach", "Winkel_Kopf", "Licht_Decke")
IST = lambda p, n: re.search(rf"_{n}(\d|_|$)", p["name"]) is not None
def blatt1(P, j):
    s = Sheet("Gesamtansicht, Außenmaße, Gewicht", NR + "-01", "1 : 12", 1, TOT, "v15: Hülle gedämmt (unten Doppelscheibe, oben Steinwolle), eine Türklappe, Rahmen mit Winkeln und Stirnblöcken, Heberollen, 3 Kameras, 1 Kammerheizer")
    b = j["bau"]; k = 1 / 12.0; zc = 0.5 * (b["z"][0] + b["z"][1]); yc = 0.5 * (b["y"][0] + b["y"][1]); Q = [p for p in P if NOSCR(p)]
    V = DW.view(s, 52, 200, k, "front", (0, 0, zc), 420, 810, Q, label="① von vorn")
    V.dim((b["x"][0], b["z"][0]), (b["x"][1], b["z"][0]), -5, "h", text=f"{c_(b['gesamt'][0])} (Rumpf mit Scheiben {c_(b['rumpf'][0])})"); V.dim((b["x"][0], b["z"][0]), (b["x"][0], b["z"][1]), -6, "v", text=c_(b["gesamt"][2]))
    V = DW.view(s, 153, 200, k, "right", (0, yc, zc), 680, 810, Q, label="② von rechts"); V.dim((b["y"][0], b["z"][0]), (b["y"][1], b["z"][0]), -5, "h", text=f"{c_(b['gesamt'][1])} (Filamentbox bis Schaltschrank; Rahmen 840)")
    V = DW.view(s, 262, 212, k, "top", (0, yc, 0), 420, 680, [p for p in Q if not p["name"].startswith(ROOF) and p["grp"] not in ("Waende", "Daemmung", "Innenwand")], label="③ von oben (ohne Dach und Wände)")
    DW.view(s, 355, 205, 0.062, R5.iso(-38, 20), (0, -60, zc), 760, 960, Q, label="④")
    g = j["gewicht15"]; rows = [(de(k_), c_(v, 1)) for k_, v in g["zusammen"].items()] + [("nicht modelliert: " + de(k_).split(" (")[0][:80], c_(v, 1)) for k_, v in g["nicht_modelliert"].items()] + [("GESAMT leer (ohne Spulen)", c_(g["gesamt_leer"], 1)), ("mit 8 Spulen", c_(g["mit_8_spulen"], 1))]
    s.table(14, 100, (118, 14), rows, header=("Gewicht aus dem Modell (jedes Teil mit Werkstoff)", "kg"), fs=3.0, rh=3.45, align=("left", "right"))
    rows = [("Teile im Modell", str(b["teile"])), ("davon Schrauben, Muttern, Scheiben, Nutensteine", str(b["gruppen"]["Schrauben"])), ("verschiedene Körper", str(b["verschiedene"])), ("Profile 40 x 40 / 40 x 80 / 80 x 80", f"{c_(g['profil_m']['p40'], 2)} / {c_(g['profil_m']['p80'], 2)} / {c_(g['profil_m'].get('p8080', 0.78), 2)} m"),
            ("Breite / Tiefe / Höhe", f"{c_(b['gesamt'][0])} / {c_(b['gesamt'][1])} / {c_(b['gesamt'][2])}"), ("Druckraum", "Ø 420 x 500"), ("Arme / Schienen", f"{D.L_ARM:.0f} / HGR20 x {D.RAIL_L:.0f}")]
    s.table(150, 100, (62, 40), rows, header=("Kennwert", "v15"), fs=3.0, rh=3.45, align=("left", "right"))
    s.note(150, 68, [f"Breite {c_(b['gesamt'][0])}: Türscharniere links, Verschlussgriffe rechts. Höhe {c_(b['gesamt'][2])}: Heberollen 102 + Rollenplatte 8 (v14: Lenkrolle 65).",
                     "Gegenüber v14 neu (Auftrag 04.12.): Wände unten Doppelscheibe Polycarbonat, oben Alu-Verbund + 40 Steinwolle + Innenblech; Decke und Boden gedämmt;",
                     "eine Türklappe (links angeschlagen, Silikondichtung, 2 Kompressionsverschlüsse rechts); Rahmen stumpf gestoßen mit Bosch-Winkeln, Stirnblöcken,",
                     "Fußplatten; Bodenquerholm 80 x 80; Heberollen; Riemenspanner M8 mit gelagerter Umlenkscheibe; Riemenklemmen am Wagen; Motorlüfter; 2 Anschlagstifte",
                     "am Bett; 3 Kameras (K3 tief, waagrecht); Licht: Dockleiste 420, 2 Seitenleisten, Deckenleuchte; 1 Kammerheizer hinten; mobiler Not-Halt.",
                     "Kinematik, Kopf, Gelenke, Docks unverändert aus v13o / v14."], fs=3.0, lh=3.5)
    return s
def blatt2(P, j):
    s = Sheet("Rahmen: Stöße, Winkel, Stirnblöcke, Fußplatten, Rollen", NR + "-02", "1 : 3 … 1 : 10", 2, TOT, "alle Profile 90° geschnitten und stumpf gestoßen; rechtwinklige Stöße: Bosch-Winkel 40 x 40; schräge Stöße: gedruckter Stirnblock (M12 axial + M6)")
    FR = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme") or (p["grp"] == "Schrauben" and p["name"].startswith(("Schraube_Stirnblock", "Schraube_Fussplatte", "Schraube_Rollenplatte", "Schraube_Heberolle", "Schraube_Schiene")))]
    DW.view(s, 60, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmax < D.Z_PROF0 + 60 and p["shape"].BoundingBox().zmin > D.Z_BASE - 5 and p["grp"] != "Tuerme"], label="① Boden von oben (Grundrahmen, Querholm 80 x 80, Längsholme)")
    DW.view(s, 150, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmin > D.Z_FR - 90 and p["grp"] != "Tuerme"], label="② Dach von oben (Kopfrahmen, Dachholme)")
    V = DW.view(s, 248, 225, 1 / 3.0, R5.iso(35, 25), (-345, -219, -55), 150, 120, FR, label="③ Turmfuß A: Fußplatte, Stirnblöcke"); mark(s, V, (-300, -219, -31), "Querholm 80 x 80", 14, 12)
    DW.view(s, 362, 225, 1 / 3.0, R5.iso(-140, 25), (-345, -219, 570), 150, 120, FR + [p for p in P if p["grp"] == "Antrieb"], label="④ Turm A am Ring 570 (von außen): Stirnblöcke mit Ohren")
    DW.view(s, 248, 125, 1 / 3.0, R5.iso(40, 28), (0, D.Y_CROSS, -70), 150, 110, FR, label="⑤ Querholm / Längsholme: Winkel 40 x 40")
    V = DW.view(s, 362, 125, 1 / 3.0, R5.iso(-35, 18), (370, -413.5, -140), 150, 110, FR, label="⑥ Ecke vorn rechts: Rollenplatte, Heberolle"); mark(s, V, (370, -413.5, -200), "FOOT MASTER GD-80F", -30, -6)
    pr = {}
    for p in P:
        if "plen" in p: kk = ("80 x 80" if "80x80" in p["bez"] else "40 x 80" if "40x80" in p["bez"] else "40 x 40", round(p["plen"], 1)); a = pr.setdefault(kk, [0, []]); a[0] += 1; a[1].append(de(p["name"]))
    rows = [(k_[0], c_(k_[1]), str(v[0]), ", ".join(v[1])[:150]) for k_, v in sorted(pr.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
    s.table(14, 132, (14, 14, 9, 146), [r[:3] + (r[3][:118],) for r in rows], header=("Profil", "Länge", "Stück", "Verwendung"), fs=2.5, rh=3.0, align=("left", "right", "right", "left"))
    st = j.get("stoesse", []); nw = sum(1 for p in P if p["name"].startswith("Winkel_")); nsb = sum(1 for p in P if p["name"].startswith("Stirnblock_")); nax = sum(r[4] for r in st if r[3] == "Stirnblock"); noh = sum(r[5] for r in st if r[3] == "Stirnblock")
    s.note(204, 82, [f"{nw} Winkel 40 x 40 (Bosch Rexroth 3 842 529 383, Set mit 2 Hammerschrauben M8 + Bundmuttern): in der Wandebene bzw. im Sockel / Dach; jeder Sitz ist gegen alle anderen Teile geprüft.",
                    f"{nsb} Stirnblöcke (PA-CF) an den schrägen Stößen: füllen genau den Keil zwischen gerade geschnittenem Profilende und schrägem Träger – keine Lücke. {nax} x M12 x 25 axial in die Kernbohrung, {noh} x M6 x 16 durch die Ohren in Nutensteine.",
                    "3 Fußplatten (Stahl 8, Laserteil): Turm steht stumpf darauf, 2 x M12 von unten in seine Kernbohrungen, Senkschrauben M8 in die Nutensteine der Holme. 4 Rollenplatten (Stahl 8) unter den Ecken.",
                    "Montage: Boden → Pfosten / Türme → Ringe → Kopfrahmen → Dach; alle Winkel und Ohren sind von innen bzw. von der offenen Seite mit dem Schlüssel erreichbar. Liste aller Stöße: Stückliste, Blatt „Stöße“.",
                    "Heberollen FOOT MASTER GD-80F (Platte 90 x 90, Lochbild 70 x 70): Rolle zum Fahren, Stellfuß per Rändelrad zum Abstellen und Ausrichten.",
                    "Offen: Kernbohrung der Profile für Gewinde M12 am Reststück prüfen (Kernloch 10,2); Steifigkeit des Rahmens nicht gerechnet – die verschraubten Platten wirken als Schubfelder."], fs=2.9, lh=3.4)
    return s
def blatt3(P, j):
    s = Sheet("Hülle: Doppelscheibe, Dämmung, Decke, Boden", NR + "-03", "1 : 1 … 1 : 10", 3, TOT, "unten Polycarbonat 4 + 40 Luft + Polycarbonat 3 (durchsichtig); oben Alu-Verbund 4 + 40 Steinwolle + Alu-Innenblech 1; Decke 40, Boden 80 Steinwolle")
    HG = ("Waende", "Tueren", "Dichtung", "Innenwand", "Daemmung"); HP = [p for p in P if p["grp"] in HG]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme")]
    FARB = lambda p: dict(p, alpha=1.0, col="#D9C98A" if p["grp"] == "Daemmung" else "#5DADE2" if p.get("wk") in ("pc", "pct") else p["col"])
    cut = lambda z0, z1: (lambda p: p["shape"].BoundingBox().zmin < z1 and p["shape"].BoundingBox().zmax > z0); bx = lambda p: p["shape"].BoundingBox()
    S1 = [FARB(p) for p in HP if cut(290, 310)(p) and "Boden" not in p["name"]] + [p for p in FRM if cut(290, 310)(p)]; S2 = [FARB(p) for p in HP if cut(790, 810)(p)] + [p for p in FRM if cut(790, 810)(p)]
    DW.view(s, 52, 226, 0.08, "top", (0, -10, 0), 430, 460, S1, label="① Schnitt z 300: Doppelscheibe")
    DW.view(s, 52, 140, 0.08, "top", (0, -10, 0), 430, 460, S2, label="② Schnitt z 800: Dämmung")
    V = DW.view(s, 128, 244, 1.0, "top", (G.XS + 2, G.YK + 6, 0), 27, 17, [p for p in S1 if bx(p).xmax > 300 and bx(p).ymax > -260], label="③ Knick am Turm B, z 300 (1 : 1)")
    mark(s, V, (G.XS + 22.5, G.YK - 14, 300), "PC 4 auf Dichtband", 6, -8); mark(s, V, (G.XS - 22.0, G.YK - 14, 300), "Innenscheibe PC 3", -6, -8)
    V = DW.view(s, 196, 244, 1.0, "top", (G.XB - 6, G.YBP - 4, 0), 31, 18, [p for p in S2 if bx(p).xmax > 180 and bx(p).ymax > 300], label="④ Ecke hinten rechts, z 800 (1 : 1)")
    mark(s, V, (G.XB - 30, G.YBP + 22.5, 800), "Alu-Verbund 4", -4, 6); mark(s, V, (G.XB - 32, G.YBP, 800), "Steinwolle 40", -4, -3); mark(s, V, (G.XB - 30, G.YBP - 20.5, 800), "Innenblech Alu 1", -4, -6)
    QW = [FARB(p) for p in HP if bx(p).xmin < -140 and bx(p).xmax > -160 and bx(p).ymax > 330 and cut(520, 640)(p)] + [p for p in FRM if bx(p).xmin < -140 and bx(p).xmax > -160 and bx(p).ymax > 330 and cut(520, 640)(p)]
    V = DW.view(s, 264, 212, 0.9, "right", (-150, G.YBP, 578), 34, 50, QW, label="⑤ Rückwand bei x −150: Stoß am Ring 570")
    mark(s, V, (-150, G.YBP + 22.5, 625), "Alu-Verbund 4", 8, 6); mark(s, V, (-150, G.YBP + 26, 590), "H-Stoßprofil", 10, 0); mark(s, V, (-150, G.YBP + 22.5, 545), "Polycarbonat 4", 8, -6); mark(s, V, (-150, G.YBP, 620), "Steinwolle 40", -22, 12); mark(s, V, (-150, G.YBP - 21.5, 535), "Innenscheibe PC 3", -8, -8); mark(s, V, (-150, G.YBP - 24, 610), "Innenblech Alu 1", -10, 2)
    QB = lambda z0, z1: [FARB(p) for p in HP if bx(p).xmin < 160 and bx(p).xmax > 140 and bx(p).ymin < -250 and cut(z0, z1)(p)] + [p for p in FRM if bx(p).xmin < 160 and bx(p).xmax > 140 and bx(p).ymin < -250 and cut(z0, z1)(p)]
    V = DW.view(s, 164, 182, 0.5, "right", (150, -335, -70), 112, 52, QB(-125, -15), label="⑥ Boden bei x 150 (1 : 2)")
    mark(s, V, (150, -330, -29), "Boden PC 5 getönt", 10, 10); mark(s, V, (150, -330, -70), "Steinwolle 80", 0, -26); mark(s, V, (150, -300, -112.5), "Bodenblech Alu 1,5", 20, -8); mark(s, V, (150, -219, -70), "Querholm 80 x 80", 14, 14)
    V = DW.view(s, 164, 110, 0.5, "right", (150, -335, 1368), 112, 52, QB(1315, 1412), label="⑦ Decke bei x 150 (1 : 2)")
    mark(s, V, (150, -330, 1408), "Deckel Alu-Verbund 4", 10, 8); mark(s, V, (150, -330, 1383), "Steinwolle 40", 0, -24); mark(s, V, (150, -300, 1362.5), "Deckenblech Alu 1", 20, -12)
    rows = []
    for p in P:
        if p.get("wk") in ("pc", "pct", "av", "aluin") and p["grp"] in ("Waende", "Tueren", "Innenwand"):
            bb = bx(p); f = sorted(p["shape"].Faces(), key=lambda q: -q.Area())[0]; th = p["shape"].Volume() / f.Area(); rows.append((de(p["name"]), {"pc": "PC klar", "pct": "PC getönt", "av": "Alu-Verbund", "aluin": "Alu-Blech"}[p["wk"]], c_(th, 1 if th < 2 else 0), f"{math.hypot(bb.xlen, bb.ylen) if bb.zlen > 50 else max(bb.xlen, bb.ylen):.0f} x {bb.zlen if bb.zlen > 50 else min(bb.xlen, bb.ylen):.0f}", c_(G.wk(p)[2], 2)))
    s.table(302, 262, (42, 19, 9, 22, 11), rows, header=("Platte", "Werkstoff", "Dicke", "Hüllmaß", "kg"), fs=2.45, rh=2.85, align=("left", "left", "right", "right", "right"))
    w = j.get("waerme", {})
    s.note(14, 66, ["Aufbau Wand: außen wie v14 auf Dichtband verschraubt, aber in Höhe 590 geteilt (H-Stoßprofil): unten Polycarbonat klar, oben Alu-Verbund. Innen auf den Profil-Innenflächen: unten Polycarbonat 3 (steht im U-Profil am Boden),",
                    "oben Alu-Blech 1; beide überlappen am Ring 570 und teilen sich dort eine Schraubreihe. Dazwischen unten 40 mm stehende Luft, oben Steinwolle 40 (WLG 040, nicht brennbar), um Streben und Verbinder ausgeschnitten.",
                    "Decke: Deckenblech Alu 1 unter den Dachholmen, 40 Steinwolle zwischen den Holmen, Deckel Alu-Verbund. Boden: PC 5 getönt, darunter 80 Steinwolle im Sockel auf dem Bodenblech Alu 1,5 (schließt den Sockel).",
                    f"Wärmeverlust rund {c_(w.get('UA_W_je_K', 0))} W/K (v14: 20,6) – davon {c_(100 * w.get('anteil_waermebruecken', 0), 0)} % über die Alu-Profile, die innen und außen nur von der Haut bedeckt sind (Blatt 10). Verbesserung später möglich: Dämmstreifen 3 mm zwischen Profil und Innenhaut.",
                    "Durchgänge in Innenhaut und Decke (Leitungen, Schläuche, Abluftstutzen) sind im Modell ausgeschnitten: Stückliste, Blatt „Durchgänge“; Tüllen / Kantenschutz vorsehen. Alu-Verbund hat einen PE-Kern (bis rund 70 – 80 °C): liegt außen hinter der Dämmung.",
                    "DXF aller Platten und Bleche mit Bohrbild im Ordner Scheiben_DXF. Polycarbonat und Alu-Verbund sägen / fräsen; Bohrungen D 5,8 für M5 (Wärmedehnung)."], fs=2.9, lh=3.4)
    return s
def blatt4(P, j):
    s = Sheet("Tür: eine Klappe, Scharniere links, Verschlüsse rechts", NR + "-04", "1 : 1 … 1 : 8", 4, TOT, "ein Flügel PC 6 über die ganze Front mit Innenscheibe PC 3 (Doppelscheibe); 3 Aushängescharniere am linken Pfosten; 2 Kompressionsverschlüsse rechts")
    T_ = [p for p in P if p["grp"] == "Tueren" or p["name"].startswith(("Schraube_Scharnier", "Schraube_Griff", "Mutter_Scharnier", "Schraube_Tueranschlag", "Schraube_Tuer", "Tuerkontakt"))]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder")]; bx = lambda p: p["shape"].BoundingBox()
    V = DW.view(s, 70, 180, 0.125, "front", (0, 0, 355), 420, 470, opak([p for p in T_ if p["name"].startswith(("Tuer_PC", "Tuer_Innen"))], "#BFE3F2") + [p for p in T_ if not p["name"].startswith(("Tuer_PC", "Tuer_Innen"))] + [p for p in FRM if bx(p).ymin < -390], label="① Tür von vorn (1 : 8)")
    V.dim((-390, HU.Z_T0), (390, HU.Z_T0), -5, "h", text=f"{2 * G.XS + 40:.0f}"); V.dim((-390, HU.Z_T0), (-390, HU.Z_T1), -5, "v", text=c_(HU.Z_T1 - HU.Z_T0))
    for z in (20.0, 355.0, 690.0): mark(s, V, (-383, 0, z), f"Scharnier z {z:.0f}", -9, 3, fs=2.8)
    for z in (150.0, 600.0): mark(s, V, (G.XS - 50, 0, z), f"Verschluss z {z:.0f}", 16, 6, fs=2.8)
    mark(s, V, (G.XS - 32, 0, 375), "Bügelgriff 128", 12, -4); mark(s, V, (250, 0, 770), "Türkontakt (Reed)", 12, 8); mark(s, V, (0, 0, 400), "Innenscheibe PC 3 mit Abstandsrahmen 20", 10, 30)
    R1 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Innenwand") or p["name"].startswith(("Schraube_Scharnier", "Mutter_Scharnier"))) and bx(p).xmin < -330 and bx(p).zmin < 60 and bx(p).zmax > -20]
    V = DW.view(s, 162, 240, 1.0, "top", (-372, HU.Y_FF - 4, 0), 22, 15, opak(R1), label="② Scharnier links unten, von oben (1 : 1)")
    mark(s, V, (-(HU.XS + 13), HU.Y_TUER - 13, 20), "Achse 7 vor der Tür", -6, -9); mark(s, V, (-(HU.XS - 14), HU.Y_FF - 1, 20), "Silikon-Dichtprofil", 10, 12)
    R6 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Innenwand") or p["name"].startswith("Schraube_Tuer")) and bx(p).xmax > 300 and bx(p).zmin < 170 and bx(p).zmax > 130]
    V = DW.view(s, 232, 236, 1.0, "top", (G.XS - 26, HU.Y_FF - 2, 0), 36, 22, opak(R6), label="③ Verschluss rechts bei z 150, von oben (1 : 1)")
    mark(s, V, (G.XS - 50, HU.Y_TUER - HU.T_TUER - 20, 150), "Knebelgriff", -8, -8); mark(s, V, (G.XS - 30, HU.Y_TUER + 15.5, 150), "Zunge hinter dem Schließblech", 30, 8); mark(s, V, (G.XS - 14, HU.Y_FF - 1, 150), "Silikon-Dichtprofil", 10, -10)
    R2 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Sensoren", "Verbinder", "Innenwand", "Daemmung") or p["name"].startswith(("Schraube_Tueranschlag", "Schraube_Front", "Tragholm", "FB_Wanne"))) and bx(p).zmax > 740 and bx(p).zmin < 840 and bx(p).ymin < -380]
    V = DW.view(s, 162, 180, 1.0, "right", (250, HU.Y_FF - 8, 792), 22, 22, [p for p in opak(R2) if bx(p).xmin < 262 and bx(p).xmax > 236], label="④ Schnitt oben bei x 250 (1 : 1)")
    mark(s, V, (250, HU.Y_FF + 1, 775), "Anschlagwinkel 20 x 20 x 2", 12, -14); mark(s, V, (250, HU.Y_TUER - 3, 770), "Türflügel PC 6", -12, -14); mark(s, V, (250, HU.Y_FF - 3, 800), "Frontplatte oben Alu-Verbund 4", -14, 10)
    R3 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende")) and bx(p).zmin < -20 and bx(p).ymin < -380 and bx(p).xmin < 162 and bx(p).xmax > 138]
    V = DW.view(s, 232, 178, 1.0, "right", (150, HU.Y_FF - 8, -62), 22, 22, opak(R3), label="⑤ Schnitt unten bei x 150 (1 : 1)"); mark(s, V, (150, HU.Y_FF - 1, -56), "Silikon-Dichtprofil", 12, -8)
    R7 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung") ) and bx(p).zmin < 420 and bx(p).zmax > 400 and bx(p).ymin < -390 and bx(p).xmax > 150]
    V = DW.view(s, 204, 112, 0.5, "top", (270, HU.Y_FF + 4, 0), 130, 44, opak(R7), label="⑥ Schnitt z 410, rechte Hälfte (1 : 2)"); mark(s, V, (200, HU.Y_TUER + 21.5, 410), "Innenscheibe PC 3", -8, 12); mark(s, V, (200, HU.Y_TUER + 10, 410), "20 Luft", 6, 18); mark(s, V, (G.XS - 55, HU.Y_TUER + 10, 410), "Abstandsrahmen 20 x 10", 10, 22)
    rows = [(f"Türflügel PC 6, {2 * G.XS + 40:.0f} x {HU.Z_T1 - HU.Z_T0:.1f}".replace(".", ","), "1"), ("Innenscheibe PC 3 + Abstandsrahmen Alu-Rohr 20 x 10", "1 + 1"), ("Aushängescharnier (Profil 40 / Fläche 6)", "3"), ("Kompressionsverschluss mit Knebel (Southco E3 o. gl.)", "2"), ("Schließblech Edelstahl 3, M6 in die Pfostennut", "2"), ("Bügelgriff 128, M5", "1"),
            ("Türdichtung Silikon-Hohlprofil 10 x 4", "3,4 m"), ("Anschlagwinkel Alu 20 x 20 x 2 + 2 Eckstücke", "1"), ("Türkontakt Reed + Magnet", "1")]
    s.table(300, 262, (78, 14), rows, header=("Tür: Teil", "Stück"), fs=2.9, rh=3.4, align=("left", "right"))
    s.note(14, 60, ["Eine Klappe statt zwei Flügel: links 3 Aushängescharniere, rechts 2 Kompressionsverschlüsse (Vierteldrehung, ziehen den Flügel 4 … 6 mm auf die Dichtung). Die Mittelleiste und die Magnete entfallen.",
                    "Dichtlinie geschlossen um die Öffnung: Silikon-Hohlprofil 10 x 4 (bis 200 °C) an beiden Pfosten, unten auf dem Grundrahmen, oben auf dem Anschlagwinkel. Lichte Öffnung 700 x 811.",
                    "Doppelscheibe: Innenscheibe PC 3 auf einem verklebten Abstandsrahmen aus Alu-Rohr 20 x 10 (20 mm Luft) – der Rahmen steift den Flügel aus; Trockenmittelbeutel in den Zwischenraum.",
                    "Die Klappe schwenkt 780 mm nach links aus. Türoberkante 781: 4 Luft unter dem Tragholm der Filamentbox. Aushängen: Scharnierstifte ziehen.",
                    "Türkontakt (Reed am Anschlag oben) geht auf Q2 / die Steuerung. Offen: Bei 780 Breite liegt der Flügel oben und unten in der Mitte nur über seine Steifigkeit an – beim Bau prüfen, notfalls 3. Verschluss oben.",
                    "Scharnier- und Verschlussmaße sind Katalogmaße einer üblichen Bauart – am gekauften Teil prüfen (3 Ausschnitte 27 x 32, 2 Bohrungen D 20,5, Zungenlänge)."], fs=2.9, lh=3.4)
    return s
def blatt5(P, j):
    s = Sheet("Turm: Antrieb, Spanner, Riemenklemme, Motorlüfter", NR + "-05", "1 : 1,5 … 1 : 8", 5, TOT, "v15: Spanner M8 mit gelagerter Umlenkscheibe; Riemenenden unter 2 Klemmplatten am Wagen; Umluftlüfter je Motor")
    n = "C"; bx = lambda p: p["shape"].BoundingBox(); nah = lambda p: abs(bx(p).center.x) < 130 and bx(p).center.y > 215
    T_ = [p for p in P if (p["grp"] in ("Tuerme", "Antrieb", "Wagen", "Sensoren") and IST(p, n)) or (p["grp"] == "Schrauben" and nah(p) and p["name"].startswith(("Schraube_Schiene", "Schraube_Spann", "Schraube_Motor", "Schraube_Laterne", "Schraube_Flansch", "Schraube_Wagen", "Schraube_Riemenklemme"))) or p["name"] in ("Dachholm_laengs",)] + [p for p in P if p["name"].startswith(("Arm_C", "Kugelachse_Wagen_C", "Fuehrungswagen_C", "Feder_Wagen_C"))]
    DW.view(s, 45, 165, 0.125, "front", (0, 0, 860), 150, 560, T_, label="① Turm C von vorn (1 : 8)")
    DW.view(s, 105, 165, 0.125, "right", (0, 320, 860), 170, 560, T_, label="② von rechts")
    V = DW.view(s, 190, 222, 1 / 1.5, R5.iso(40, 22), (0, 320, D.Z_DRIVE), 78, 60, T_, label="③ Antrieb oben (1 : 1,5)")
    mark(s, V, D.tw(n, (-20.0 * D.SR[n], D.Y_MOT + 40, D.Z_DRIVE)), "NEMA 23 Closed Loop, 4 x M5 x 16", 10, 12); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 50, D.Z_DRIVE + 20)), "KFL08, 2 x M4", -16, 14); mark(s, V, D.tw(n, (20.0 * D.SR[n], 30, D.RAIL_Z0 + D.RAIL_L - 4)), "Endschalter", 14, -4)
    V = DW.view(s, 318, 222, 1 / 1.5, R5.iso(140, 18), (0, 300, D.Z_DRIVE - 10), 88, 60, T_, label="④ Motorlüfter 60 x 60 mit Haube (1 : 1,5)")
    V = DW.view(s, 190, 132, 1 / 1.5, R5.iso(40, 22), (0, 335, D.Z_IDLER - 30), 78, 62, T_, label="⑤ Spanner unten (1 : 1,5)")
    mark(s, V, D.tw(n, (-20.0 * D.SR[n], 30, D.Z_IDLER)), "Scheibe 22 Z auf Welle 8, 2 x Lager 688", 14, 14); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 30, D.Z_IDLER - 70)), "Spannschraube M8 x 65 + Kontermutter", 14, -4); mark(s, V, D.tw(n, (20.0 * D.SR[n], 12, D.Z_IDLER - 100)), "Spannanker: 3 x M6 in Nutensteine", 12, -12)
    g = D.lage((0.0, 0.0, 150.0)); zc = g["zc"][2]
    V = DW.view(s, 318, 132, 1 / 1.5, R5.iso(35, 20), (0, 300, zc), 88, 62, T_, label="⑥ Wagen: Riemenklemmen, Kugelachse (1 : 1,5)"); mark(s, V, D.tw(n, (20.0 * D.SR[n] + 16, 50, zc + 25)), "4 x M5 x 12 in den HGH20HA", 12, 12)
    mark(s, V, D.tw(n, (-16.0 * D.SR[n], 28, zc + 3)), "Klemmplatte oben, 4 x M4 x 16", -14, 16); mark(s, V, D.tw(n, (-16.0 * D.SR[n], 28, zc - 30)), "Klemmplatte unten, 4 x M4 x 16", -14, -14)
    ns = sum(1 for p in P if p["name"].startswith("Schraube_Schiene_C") and "Nutenstein" not in p["name"])
    rows = [("Profilschiene HGR20, L 910", "1", "M5 x 16 in Nutensteine, Bohrbild 60", str(ns)), ("Führungswagen HGH20HA", "1", "M5 x 12 (Wagenplatte)", "4"), ("Zahnriemen AT3-10 Stahlcord", "2,03 m", "2 Klemmplatten am Wagen (gezahnt)", "8 x M4"), ("Antriebslaterne (gedruckt)", "1", "M6 x 16 in die Turmnut / M6 x 14 unter den Dachholm", "2 / 2"),
            ("Motor NEMA 23 Closed Loop 2,0 Nm", "1", "M5 x 16 in Einschmelzgewinde", "4"), ("Flanschlager KFL08 + Lager 688", "1 + 1", "M4 x 12", "2"), ("Spannanker + Spannschlitten (gedruckt PA-CF)", "1 + 1", "M6 x 14 in Nutensteine (Anker), M6 Führung (Schlitten)", "3 / 1"),
            ("Spannschraube M8 x 65 + Mutter M8", "1", "zieht den Schlitten nach unten, gekontert", "–"), ("Umlenkscheibe AT3 22 Zähne, Welle 8 x 40, 2 x Lager 688", "1", "Welle beidseitig im Schlitten gelagert", "–"), ("Motorlüfter 60 x 60 x 15, 24 V + Haube", "1", "M4 x 20 in Einschmelzgewinde der Haube", "4"), ("Endschalter (Mikroschalter)", "1", "Halter in der Turmnut", "1")]
    s.table(14, 86, (60, 12, 74, 12), rows, header=("je Turm", "Stück", "Befestigung", "Stück"), fs=2.6, rh=3.2, align=("left", "right", "left", "right"))
    s.note(180, 84, [f"Schiene z {D.RAIL_Z0:.0f} … {D.RAIL_Z0 + D.RAIL_L:.0f}; Wagenmitte fährt {D.ZC_LO:.0f} … {D.ZC_HI:.0f}; Wellenmitte {D.Z_DRIVE:.0f}; Umlenkscheibe {D.Z_IDLER:.0f}.",
                     "Spanner neu: Spannschraube M8 (statt M5); die Umlenkscheibe läuft auf einer Welle 8 in 2 Rillenkugellagern 688 im Schlitten (zweischnittig)",
                     "statt auf einer Achsschraube. Spannen von vorn mit Schlüssel 13, danach kontern.",
                     "Riemenenden: je Ende eine gezahnte Klemmplatte (rund 10 Zähne im Eingriff) vor einer glatten Anlage am Wagen; 4 x M4 x 16 je Platte in",
                     "Einschmelzgewinde, von der Riemenseite erreichbar – der Riemen lässt sich ohne Ausbau des Wagens nachsetzen.",
                     "Motorlüftung: 60-mm-Lüfter mit Haube bläst Kammerluft über Geber und Motor (Umluft, kein Loch nach außen). Rund 10 W Verlust je Motor:",
                     "mit erzwungener Strömung rund 65 °C am Gehäuse bei 55 °C Kammer (Schätzung); der Fühler am Motor überwacht.",
                     "Kinematik, Schienen, Antrieb wie v13o / v14 (dort geprüft)."], fs=2.8, lh=3.3)
    return s
def blatt6(P, j):
    s = Sheet("Werkzeugwechsel mit Armen: alle 8 Docks", NR + "-06", "1 : 2 … 1 : 4", 6, TOT, "Antwort auf die Frage zu v13o Blatt 4 Ansicht ⑤: Die Arme gehen ÜBER die Nachbarwerkzeuge hinweg; kleinster Abstand an allen 8 Docks 13 mm")
    def lage(k, weg=0.0):
        tcp = (-281.5 + weg, 175.0 - 50.0 * k, 518.0); Pm, g = M.beweglich(tcp); return [p for p in M.fest() if p.get("slot") != k and (p["grp"] in ("Docks",) or p["name"].startswith(("Dockholm", "Schlauchhalter_T", "Ring_1080_vorn", "Ring_570")))] + Pm
    for i, (k, cx, lab) in enumerate(((7, 62, "① Dock T8 (außen rechts): Kopf angedockt, von oben"), (3, 172, "② Dock T4 (Mitte), von oben"))):
        Q = lage(k); V = DW.view(s, cx, 232, 0.25, "top", (-175.0 + 50.0 * k, -235, 0), 205, 118, [p for p in Q if p["grp"] != "Schrauben"], label=lab)
    Q7 = lage(7); x7 = 175.0
    V = DW.view(s, 62, 128, 0.25, "front", (x7 - 60, 0, 700), 205, 235, [p for p in Q7 if p["grp"] != "Schrauben"], label="③ Dock T8 von vorn: Arme steigen über die Nachbarn")
    mark(s, V, (125, 0, 650), "Führungsbogen T7 (geparkt)", -22, 14); mark(s, V, (175, 0, 705), "Gelenkplatte", 14, 8)
    V = DW.view(s, 172, 128, 0.25, "right", (x7, -230, 700), 205, 235, [p for p in Q7 if p["grp"] != "Schrauben" and p["shape"].BoundingBox().xmin < 420], label="④ Dock T8 von rechts")
    DW.view(s, 322, 212, 0.3, R5.iso(-25, 28), (120, -250, 700), 280, 200, [p for p in Q7 if p["grp"] != "Schrauben"], label="⑤ Dock T8, Blick von vorn oben")
    dk = j.get("dock", {}); rows = []
    for t in ("T1", "T2", "T3", "T4", "T5", "T6", "T7", "T8"):
        d = dk.get(t, {}); g_ = lambda a: c_(d[a]["min"], 1) if a in d else "> 45"
        rows.append((t, g_("Gelenkplatte / Fuehrungsbogen"), g_("Arm / Fuehrungsbogen"), g_("Sattel / Fuehrungsbogen"), g_("Kugelachse / Fuehrungsbogen"), g_("Arm / Filamentschlauch"), g_("Zugfeder / Fuehrungsbogen"), g_("Arm / Werkzeug")))
    s.table(238, 120, (10, 22, 20, 20, 22, 22, 22, 20), rows, header=("Dock", "Platte / Bogen", "Arm / Bogen", "Sattel / Bogen", "Kugelachse / Bogen", "Arm / Schlauch", "Feder / Bogen", "Arm / Werkzeug"), fs=2.8, rh=3.5, align=("left",) + ("right",) * 7)
    s.note(238, 84, ["Kleinster Abstand in mm über den ganzen Anfahrweg (waagrecht 125 mm in Schritten von 6,5) gegen die 7 geparkten Werkzeuge, ihre Führungsbögen, Docks und Schläuche.",
                     "In der Draufsicht (①, ②) liegen die Kugelachsen der Türme A / B scheinbar auf den Nachbarwerkzeugen – sie sitzen aber 171 … 191 über der Düse, also ÜBER den",
                     "geparkten Werkzeugen (Ansicht ③, ④); die vorderen Kugeln liegen zwischen den Führungsbögen. Die Arme laufen von dort schräg nach oben zu den Wagen.",
                     "Die Schläuche sind als ruhende Bögen gerechnet. Ein pendelnder Schlauch kann näher kommen – deshalb sitzen die Schläuche oben fest im Halter am Ring 1080;",
                     "beim Einfahren die Docks T1 / T8 langsam anteachen und auf den Nachbarschlauch achten (Abstand Arm / Schlauch dort 20 mm)."], fs=2.9, lh=3.4)
    return s
def blatt7(P, j):
    s = Sheet("Reinigungsstation mit Fallschacht und Schublade", NR + "-07", "1 : 1,5 … 1 : 5", 7, TOT, "am Boden vorn links unter der Dockreihe, 65 mm vor der Bettkante; Düse wischt auf z 23; Pellets fallen durch Boden und Sockel in die Schublade")
    ST = [p for p in P if p["grp"] == "Reinigung" or p["name"].startswith(("Lichtschranke", "Schalter_Schublade", "Licht_Dock", "Anschlagstift"))]; UM = [p for p in P if p["grp"] in ("Rahmen", "Bett", "Verbinder") and p["shape"].BoundingBox().zmax < 80] + opak([p for p in P if p["name"] == "Boden_PC_getoent"], "#4A5560", 1.0)
    xs = AN.STATION_X; Pm, g = M.beweglich((AN.Y0S, -xs[1], 23.0)); KO = [p for p in Pm if p["grp"] == "Kopf"]
    V = DW.view(s, 84, 222, 0.2, "top", (-90, -300, 0), 330, 190, UM + ST, label="① von oben (1 : 5)")
    mark(s, V, (xs[0], AN.Y0S, 14), "Schacht 70 x 60", -20, 18); mark(s, V, (xs[1], AN.Y0S + 20, 14), "Abstreiflippe", 2, 24); mark(s, V, (xs[2], AN.Y0S, 14), "2 Düsenwischer", 24, 14); mark(s, V, (-165, -430, -140), "Schublade 264 x 250 x 53 = 3,5 l", -6, -14)
    Q = ST + [p for p in UM if p["shape"].BoundingBox().ymin < -230] + KO + [p for p in P if p["grp"] == "Tueren" and p["name"].startswith("Tuer_PC")]
    V = DW.view(s, 215, 215, 1 / 3.0, "front", (-120, 0, -30), 260, 180, [p for p in Q if p["shape"].BoundingBox().ymax > AN.Y0S - 40 and p["shape"].BoundingBox().ymin < AN.Y0S + 40 or p["grp"] in ("Reinigung", "Kopf")], label="② von vorn, Düse an der Lippe (1 : 3)")
    mark(s, V, (xs[1], 0, 24.5), "Lippe 1,5 Überdeckung", 16, 14); mark(s, V, (xs[0], 0, -70), "Fallschacht", -26, 6); mark(s, V, (-75 + AN.XST, 0, G.ZB + 22), "IR-Lichtschranke", -30, -10); mark(s, V, (-250, 0, -145), "Schublade unter dem Grundrahmen", -4, -14)
    V = DW.view(s, 345, 215, 1 / 3.0, "right", (xs[0], -310, -30), 200, 180, [p for p in Q if p["shape"].BoundingBox().xmin < 30 and p["shape"].BoundingBox().xmax > -330], label="③ von rechts (1 : 3)")
    mark(s, V, (0, -438, -145), "Griff, nach vorn herausziehen", -20, -14)
    DW.view(s, 96, 112, 0.3, R5.iso(-35, 30), (-110, -300, -40), 250, 165, ST + UM + KO, label="④")
    rows = [("Düsenwischer Silikon (Bambu Lab A1 Nozzle Wiper)", "2", "C1"), ("Abstreiflippe VMQ 60 Shore 2 x 52 x 16,5", "1", "C2"), ("IR-Lichtschranke 3 mm (Sender + Empfänger)", "1", "C3"), ("Halter, Fallschacht, 2 Schubladenschienen, Schublade (Druckteile)", "5", "–"), ("Mikroschalter „Schublade eingesetzt“", "1", "–"), ("LED-Leiste 420 unter dem Dockholm (Kanal light_dock) beleuchtet auch die Station", "1", "B1 / B2")]
    s.table(190, 140, (88, 12, 20), rows, header=("Station: Teil", "Stück", "Hardware-Auswahl"), fs=2.9, rh=3.4, align=("left", "right", "left"))
    pr = j.get("pruefung", {}).get("station", {}); mn = min((v["min"] for v in pr.values()), default=None)
    s.note(190, 112, [f"Ablauf: Purge über dem Schacht (x {xs[0]:.0f}), Fahrt nach rechts: die Lippe (x {xs[1]:.1f}) schert das Pellet ab, dann über die 2 Wischer (x {xs[2]:.0f} / {xs[3]:.0f}). Alle 4 Punkte liegen bei y {AN.Y0S:.0f}.",
                      f"Zur Frage „kommt der Drucker da hin?“: ja. Wagen C steht dort bei z {D.lage((AN.Y0S, -xs[0], 23.0))['zc'][2]:.0f} (2 mm unter der untersten Drucklage {D.ZC_LO:.0f}, noch rund 10 mm vor dem Schienenende); alle 7 Lagen der Station sind mit den Körpern geprüft (Blatt 14).",
                      f"Die Wischer liegen {-D.B.R_PLATE - AN.Y0S if hasattr(D.B, 'R_PLATE') else 65:.0f} mm vor der Bettkante. Näher ans Bett geht nicht: unter der Bettkante liegt der Querholm 80 x 80, der Fallschacht muss davor durch den Boden. Der Schacht ist deshalb hinten kürzer (Flansch 12 vor dem Holm).",
                      "Kollision geprüft (7 Lagen): Kopf, Arme und Wagen frei; die Düse taucht gewollt 1,5 in die Lippe und läuft 1 mm tief über die Wischer.",
                      "Schublade 3,5 l: 10 000 Pellets brauchen lose rund 1,0 … 1,9 l (Annahme aus eurer Hardware-Auswahl). Füllstand: Lichtschranke im Schacht + Zähler.",
                      "Der Schacht ist ein geschlossenes Rohr vom Boden bis über die Schublade; Schubladenrand mit Moosgummi – dort bleibt ein kleiner Spalt (2 mm) zur Raumluft.",
                      "Bett: 2 Anschlagstifte D 3 hinten (bei 50° und 130°, R 215) – das PEI-Blech hat dort 2 Kerben und vorn eine Grifflasche: Blech hinten an die Stifte legen und ablassen."], fs=2.9, lh=3.4)
    return s
def blatt8(P, j):
    s = Sheet("Filamentbox: 8 Spulen, 4 Abteile, Schlauchweg", NR + "-08", "1 : 2 … 1 : 6", 8, TOT, "Aufbau wie v12 (beheizte Abteile, Silikagel, motorische Einzüge); v15: Deckel mit Friktionsscharnieren (halten in jeder Stellung) und Bügelgriff")
    FB = [p for p in P if p["grp"] == "Filamentbox" or p["name"].startswith("FB_")]; FR = [p for p in P if p["grp"] in ("Rahmen", "Verbinder") and p["shape"].BoundingBox().ymin < -350 and p["shape"].BoundingBox().zmax > 740 and p["shape"].BoundingBox().zmin < 1180]
    V = DW.view(s, 100, 220, 1 / 6.0, "front", (0, 0, 960), 420, 190, [p for p in FB if "Deckel" not in p["name"] and "Enddeckel" not in p["name"]] + FR, label="① von vorn, ohne Deckel (1 : 6)")
    PN = opak([p for p in P if p["name"] == "Wand_PC_Front_oben"], "#5DADE2")
    V = DW.view(s, 236, 205, 0.5, "right", (48.5, -570, 950), 165, 150, [p for p in FB + FR + PN + [q for q in P if q["name"].startswith(("Tuer_PC", "Tueranschlag", "Filamentschlauch_T5"))] if p["shape"].BoundingBox().xmin < 60 and p["shape"].BoundingBox().xmax > 30], label="② Schnitt durch Abteil 3 bei x 48,5 (1 : 2)")
    mark(s, V, (48.5, AN.Y_PF, 1015), "Schottverschraubung", 10, 16); mark(s, V, (48.5, AN.YH2, 805), "Tragholm 805", 6, -14); mark(s, V, (48.5, AN.YH2, 1080), "Scharnierholm 1080", 4, 16); mark(s, V, (48.5, -690, 890), "Silikagel-Lüfter 40 x 40 x 20", -6, 22); mark(s, V, (48.5, -700, 850), "Schublade", -8, -12); mark(s, V, (48.5, -395, 1048), "Schlauchhalter innen", 20, -10)
    V = DW.view(s, 366, 226, 0.4, R5.iso(-55, 20), (372, -450, 1090), 100, 100, [p for p in FB + FR + PN + [q for q in P if q["name"].startswith(("Schraube_Anbau",))] if p["shape"].BoundingBox().xmax > 250], label="③ Konsole, Kabelhaube (1 : 2,5)")
    DW.view(s, 98, 118, 0.17, R5.iso(-30, 22), (0, -560, 950), 480, 250, FB + FR, label="④")
    rows = [("Wanne, Trennwände, Deckel, Rollen, Einzüge, Heizmodule (Stand v12)", "301 Teile"), ("Tragholm 805 + Scharnierholm 1080 (40 x 40, L 820)", "2"), ("Konsole oben, Beilagen, M8 x 60 durch die Scheibe", "2 / 4 / 6"), ("Schott-Steckverschraubung PTFE 4, Schlauchstück, Halter innen", "je 8"),
            ("Silikagel-Lüfter Sunon MF40202V2 + Halter (Ideenliste 2, E1)", "4"), ("Friktionsscharnier Ganter GN 437-ZD-40-40 (2 Nm) / Bügelgriff 64 je Deckel", f"{sum(1 for p in P if p['name'].startswith('FB_Scharnier') or p['name'].startswith('Scharnier_') and p['grp'] == 'Filamentbox')} / 4"), ("Kabelverschraubung M16 + Kabelhaube", "2 + 1"), ("Not-Halt am rechten Endfach", "1")]
    s.table(250, 112, (104, 22), rows, header=("Filamentbox", "Stück"), fs=2.9, rh=3.4, align=("left", "right"))
    g = j["gewicht15"]["zusammen"]["Filamentbox leer (mit Holmen, Luefter, Durchfuehrungen)"]
    s.note(14, 62, [f"Gewicht leer {c_(g, 1)} kg, mit 8 Spulen rund {c_(g + 10, 0)} kg. Die Box liegt hinten auf dem Tragholm 805 und hängt oben am Scharnierholm 1080 (wie in v12 zwischen Holm und Ring).",
                     "Die Frontplatte (Alu-Verbund, dahinter Dämmung und Innenblech) läuft hinter der Box durch – die Kammer bleibt dort zu. Durch die Wand gehen nur die 8 Schläuche (Schottverschraubung), 2 Kabelverschraubungen und die Holmschrauben.",
                     "Schlauchweg: Einzug → Schottverschraubung (z 1015) → Bogen nach innen / oben → Halter an der Innennut des Rings 1080 (z 1050) → großer Bogen von oben ins Werkzeug.",
                     "Silikagel-Lüfter: drückt Abteilluft von oben durch die Schublade; bei mehr als 65 °C im Abteil schaltet ihn die Steuerung ab (Lüfter nur bis 70 °C).",
                     "Leitungen: aus dem rechten Endfach oben heraus, unter der Kabelhaube durch 2 Verschraubungen in die Kammer, im Kanal an der rechten Wand nach oben. 4 x SHT31 brauchen einen I²C-Multiplexer.",
                     "Deckel: Friktionsscharniere mit einstellbarem Reibmoment statt der Stützen – der Deckel bleibt in jeder Stellung stehen; Bügelgriff vorn an jedem Deckel. Tiefe der Box 280: der Drucker ist damit 1311 tief."], fs=2.9, lh=3.4)
    return s
def main():
    from . import sheets_15_b as SB
    j = J(); P = teile(); fn = os.path.join(OUT, "D5X-TC_v15_Zeichnungen.pdf"); nur = [int(a) for a in sys.argv[1:]]
    B = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7, blatt8, SB.blatt9, SB.blatt10, SB.blatt11, SB.blatt12, SB.blatt13, SB.blatt14, SB.blatt15, SB.blatt16]
    with PdfPages(fn if not nur else os.path.join(OUT, "v15_test.pdf")) as pdf:
        for i, b in enumerate(B):
            if nur and i + 1 not in nur: continue
            b(P, j).save(pdf, os.path.join(OUT, f"v15_blatt{i + 1}.png")); print("Blatt", i + 1, flush=True)
    print(fn)
if __name__ == "__main__": main()
