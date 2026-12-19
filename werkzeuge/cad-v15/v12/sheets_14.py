"""D5X-TC v14 - Zeichnungssatz Teil 1 (Blatt 1 - 8).   python3 -m v12.sheets_14 [Blattnummern]  ->  v12/out/D5X-TC_v14_Zeichnungen.pdf"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as DW, head12 as H, delta14 as D, g14 as G, modell14 as M, huelle14 as HU, anbau14 as AN, elek14 as EL
OUT = F.OUT; NR = "D5X-14"; TOT = 16; EZ = G.EZ; de = G.de
def Sheet(*a, zusatz=False, **k):
    a = list(a)
    if len(a) > 5 and len(a[5]) > 118:                                   # Untertitel passt nur bis rund 118 Zeichen in das Schriftfeld
        t = a[5][:118]; cut = max(t.rfind("; "), t.rfind(", "), t.rfind(": ")); a[5] = t[:cut] if cut > 60 else t
    return DW.Sheet(*a, line="D5X-TC v14  |  Vollversion mit allen Anbauten (Detail-CAD)", status="Option: nur Zeichnung, nicht im CAD-Modell" if zusatz else "Detail-CAD v14 – mit den Körpern geprüft, Freigabe offen", date="2026-12-04", **k)
c_ = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
def J(): return json.load(open(D.JS))
def teile(tcp=(0.0, 0.0, 150.0)): return M.modell(tcp)
def opak(P, col=None, a=1.0): return [dict(p, alpha=a, **({"col": col} if col else {})) for p in P]
def mark(s, V, p3, txt, dx=10.0, dy=6.0, fs=3.0):
    x, y = V.p2(np.asarray(p3, float)); s.ax.plot([x, x + dx], [y, y + dy], color="k", lw=0.25, zorder=70); s.ax.plot([x], [y], "o", ms=1.0, color="k", zorder=71); s.text(x + dx + (0.6 if dx >= 0 else -0.6), y + dy, txt, fs, ha="left" if dx >= 0 else "right")
NOSCR = lambda p: p["grp"] not in ("Schrauben", "Dichtung", "Huelle")
ROOF = ("Dachholm", "Kopfrahmen", "Kabelkanal_Dach", "Knoten_Dach", "Deckel", "CPAP", "Schlauchanker", "Leitung_", "Knoten_Pfosten", "Knoten_Turm")
def blatt1(P, j):
    s = Sheet("Gesamtansicht, Außenmaße, Gewicht", NR + "-01", "1 : 12", 1, TOT, "Vollversion mit allen Anbauten: Hülle geschlossen, Türen, Filamentbox, Schaltschrank, Abluft, Reinigungsstation, Kameras, Licht, Kammerheizung")
    b = j["bau"]; k = 1 / 12.0; zc = 0.5 * (b["z"][0] + b["z"][1]); yc = 0.5 * (b["y"][0] + b["y"][1]); Q = [p for p in P if NOSCR(p)]
    V = DW.view(s, 52, 200, k, "front", (0, 0, zc), 420, 810, Q, label="① von vorn")
    V.dim((b["x"][0], b["z"][0]), (b["x"][1], b["z"][0]), -5, "h", text=f"{c_(b['gesamt'][0])} (Rumpf mit Scheiben {c_(b['rumpf'][0])})"); V.dim((b["x"][0], b["z"][0]), (b["x"][0], b["z"][1]), -6, "v", text=c_(b["gesamt"][2]))
    V = DW.view(s, 153, 200, k, "right", (0, yc, zc), 680, 810, Q, label="② von rechts"); V.dim((b["y"][0], b["z"][0]), (b["y"][1], b["z"][0]), -5, "h", text=f"{c_(b['gesamt'][1])} (Filamentbox bis Schaltschrank; Rahmen 840)")
    V = DW.view(s, 262, 212, k, "top", (0, yc, 0), 420, 680, [p for p in Q if not p["name"].startswith(ROOF) and p["grp"] not in ("Waende",)], label="③ von oben (ohne Dach)")
    DW.view(s, 355, 205, 0.062, R5.iso(-38, 20), (0, -60, zc), 760, 960, Q, label="④")
    g = j["gewicht14"]; rows = [(de(k_), c_(v, 1)) for k_, v in g["zusammen"].items()] + [("nicht modelliert: " + de(k_).split(" (")[0][:80], c_(v, 1)) for k_, v in g["nicht_modelliert"].items()] + [("GESAMT leer (ohne Spulen)", c_(g["gesamt_leer"], 1)), ("mit 8 Spulen", c_(g["mit_8_spulen"], 1))]
    s.table(14, 100, (118, 14), rows, header=("Gewicht aus dem Modell (jedes Teil mit Werkstoff)", "kg"), fs=3.0, rh=3.45, align=("left", "right"))
    rows = [("Teile im Modell", str(b["teile"])), ("davon Schrauben, Muttern, Scheiben, Nutensteine", str(b["gruppen"]["Schrauben"])), ("verschiedene Körper", str(b["verschiedene"])), ("Profile 40 x 40 / 40 x 80", f"{c_(g['profil_m']['p40'], 2)} m / {c_(g['profil_m']['p80'], 2)} m"),
            ("Breite / Tiefe / Höhe", f"{c_(b['gesamt'][0])} / {c_(b['gesamt'][1])} / {c_(b['gesamt'][2])}"), ("Druckraum", "Ø 420 x 500"), ("Arme / Schienen", f"{D.L_ARM:.0f} / HGR20 x {D.RAIL_L:.0f}")]
    s.table(150, 100, (62, 40), rows, header=("Kennwert", "v14"), fs=3.0, rh=3.45, align=("left", "right"))
    s.note(150, 68, ["Breite 795,5: Schraubenköpfe der Seitenscheiben. Zarge für ein Türblatt 860 (lichte Breite 811): rund 8 mm Luft je Seite.",
                     "Gegenüber v13o neu: Knoten als geschlossene Eckblöcke, Scheiben auf Stoß mit Eckleisten und Dichtband, Boden um die Knoten",
                     "ausgeschnitten, 2 echte Türflügel, alle Schrauben als Körper, Filamentbox / Schaltschrank / Abluft / Station / Kameras /",
                     "Licht / Kammerheizung / CPAP / Display als Detailteile, Leitungswege. Oberer Ring wieder auf 1080 (Filamentbox).",
                     "Mechanik (Kinematik, Kopf, Gelenke, Antrieb, Dock) unverändert aus v13o."], fs=3.0, lh=3.5)
    return s
def blatt2(P, j):
    s = Sheet("Rahmen: Profile, Knoten, Verschraubung", NR + "-02", "1 : 3 … 1 : 10", 2, TOT, "Profile gerade geschnitten; Knoten als Eckblöcke (gedruckt, zweiteilig), M6 in Nutensteine; nichts steht über die Außenflächen")
    FR = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme") or (p["grp"] == "Schrauben" and p["name"].startswith(("Schraube_Knoten", "Schraube_Schiene")))]
    DW.view(s, 60, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmax < D.Z_PROF0 + 60 and p["grp"] != "Tuerme"], label="① Boden von oben (Grundrahmen, Bodenkreuz, Knoten)")
    DW.view(s, 150, 205, 0.1, "top", (0, -10, 0), 420, 450, [p for p in FR if p["shape"].BoundingBox().zmin > D.Z_FR - 90 and p["grp"] != "Tuerme"], label="② Dach von oben (Kopfrahmen, Dachkreuz)")
    V = DW.view(s, 248, 225, 1 / 3.0, R5.iso(35, 25), (-345, -219, -45), 150, 120, FR, label="③ Turmfuß A: Eckblock mit Schrauben"); mark(s, V, (-300, -219, -31), "M6 x 14 in Nutenstein", 14, 12)
    DW.view(s, 362, 225, 1 / 3.0, R5.iso(-140, 25), (-345, -219, 570), 150, 120, FR + [p for p in P if p["grp"] == "Antrieb"], label="④ Turm A am Ring 570 (von außen)")
    DW.view(s, 248, 125, 1 / 3.0, R5.iso(40, 28), (0, D.Y_CROSS, -70), 150, 110, FR, label="⑤ Bodenkreuz")
    DW.view(s, 362, 125, 1 / 3.0, R5.iso(-35, 25), (370, -413.5, 1080), 150, 110, FR, label="⑥ Frontpfosten rechts am Ring 1080")
    pr = {}
    for p in P:
        if "plen" in p: kk = ("40 x 80" if "40x80" in p["bez"] else "40 x 40", round(p["plen"], 1)); a = pr.setdefault(kk, [0, []]); a[0] += 1; a[1].append(de(p["name"]))
    rows = [(k_[0], c_(k_[1]), str(v[0]), ", ".join(v[1])[:150]) for k_, v in sorted(pr.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
    s.table(14, 132, (14, 14, 9, 146), [r[:3] + (r[3][:118],) for r in rows], header=("Profil", "Länge", "Stück", "Verwendung"), fs=2.5, rh=3.0, align=("left", "right", "right", "left"))
    nk = sum(1 for p in P if p["grp"] == "Verbinder"); ns = sum(1 for p in P if p["name"].startswith("Schraube_Knoten") and "Nutenstein" not in p["name"])
    s.note(204, 80, [f"{nk} Knoten (PA-CF, Einschmelzgewinde, zweiteilig um die Profile): der Raum zwischen den Profilenden ist jetzt gefüllt – keine offenen Fugen mehr.",
                    f"{ns} Schrauben M6 x 14 mit Nutenstein an den Knoten (automatisch auf freie Nuten gesetzt, je Profilende 1 – 2). Bohrungen in Druckteilen und Profilen sind nicht ausgeschnitten.",
                    "Die 4 Pfosten sitzen am Fuß und am Kopf in den Knoten der Rahmenstreben (dort keine freie Nut für eine eigene Schraube) – beim Bau je 1 Stirnverschraubung M8 in den Kern vorsehen.",
                    "Offen: Steifigkeit des Rahmens mit gedruckten Knoten ist nicht gerechnet; die verschraubten Scheiben wirken als Schubfelder."], fs=2.9, lh=3.4)
    return s
def blatt3(P, j):
    s = Sheet("Hülle: Scheiben, Ecken, Boden, Deckel – geschlossen", NR + "-03", "1 : 1 … 1 : 10", 3, TOT, "Polycarbonat 4 (Wände, Deckel, Front oben), 6 (Türen), 5 getönt (Boden); auf Dichtband verschraubt, Gehrungsfugen mit Eckleiste abgedeckt")
    HP = [p for p in P if p["grp"] in ("Waende", "Tueren", "Dichtung") or p["name"].startswith(("Schraube_Wand", "Schraube_Front", "Schraube_Deckel", "Schraube_Boden"))]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder", "Tuerme")]
    W_ = opak([p for p in HP if p["grp"] in ("Waende", "Tueren")]); cut = lambda z0, z1: (lambda p: p["shape"].BoundingBox().zmin < z1 and p["shape"].BoundingBox().zmax > z0)
    V = DW.view(s, 62, 205, 0.1, "top", (0, -10, 0), 430, 460, opak([p for p in W_ if p["name"] != "Deckel_PC" and "Boden" not in p["name"]], "#5DADE2") + [p for p in FRM if cut(560, 580)(p)], label="① Grundriss in Höhe 570: 5 Wandscheiben, 2 Türen, 4 Eckleisten")
    V = DW.view(s, 160, 235, 1.0, "top", (G.XS + 12, G.YK + 6, 0), 34, 30, opak([p for p in W_ if "Seite" in p["name"] or "Eck" in p["name"]], None) + [p for p in FRM + HP if cut(560, 580)(p) and p["grp"] != "Waende"], label="② Knick am Turm B (1 : 1)")
    mark(s, V, (G.XS + 24, G.YK + 8, 570), "Eckleiste Alu 2", 8, 10); mark(s, V, (G.XS + 22.5, G.YK - 12, 570), "PC 4 auf Dichtband 1", 8, -8)
    V = DW.view(s, 250, 235, 1.0, "top", (G.XB + 8, G.YBP + 4, 0), 44, 30, opak([p for p in W_ if "schraeg_R" in p["name"] or "Rueck" in p["name"] or "hinten_R" in p["name"]], None) + [p for p in FRM + HP if cut(560, 580)(p) and p["grp"] != "Waende"], label="③ Ecke hinten rechts (1 : 1)")
    mark(s, V, (G.XB + 27, G.YBP - 2, 570), "Eckleiste 48 / 20: deckt das Ende der schrägen Scheibe", -4, -16)
    V = DW.view(s, 345, 235, 1.0, "top", (G.XS + 6, HU.Y_FF - 2, 0), 34, 30, opak([p for p in W_ if "gerade_R" in p["name"] or "Tuer_PC_R" in p["name"]], None) + [p for p in P if (p["grp"] in ("Rahmen", "Tueren", "Dichtung") or p["name"].startswith("Schraube_Scharnier")) and cut(340, 372)(p) and not p["name"].startswith("Tuer_PC")], label="④ Ecke vorn rechts mit Scharnier (1 : 1)")
    V = DW.view(s, 160, 150, 0.1, "top", (0, -10, 0), 430, 460, opak([p for p in P if p["name"] == "Boden_PC_getoent"], "#4A5560") + [p for p in P if p["grp"] in ("Bett",) or p["name"].startswith(("Station_Halter", "Duesenw", "Abstreif"))], label="⑤ Boden: um Türme, Pfosten, Knoten ausgeschnitten")
    V = DW.view(s, 262, 150, 0.1, "top", (0, -10, 0), 430, 460, opak([p for p in P if p["name"] == "Deckel_PC"], "#BFE3F2") + [p for p in P if p["name"].startswith("Schraube_Deckel")], label="⑥ Deckel mit Schraubenbild")
    rows = []
    for p in P:
        if p.get("wk") in ("pc", "pct"):
            bb = p["shape"].BoundingBox(); f = sorted(p["shape"].Faces(), key=lambda q: -q.Area())[0]; th = p["shape"].Volume() / f.Area(); nb = sum(1 for e in f.innerWires()); rows.append((de(p["name"]), "getönt" if p["wk"] == "pct" else "klar", c_(th, 0), f"{math.hypot(bb.xlen, bb.ylen) if bb.zlen > 50 else max(bb.xlen, bb.ylen):.0f} x {bb.zlen if bb.zlen > 50 else min(bb.xlen, bb.ylen):.0f}", str(nb), c_(G.wk(p)[2], 2)))
    s.table(300, 205, (40, 13, 9, 22, 14, 11), rows, header=("Scheibe", "PC", "Dicke", "Hüllmaß", "Ausschn.", "kg"), fs=2.7, rh=3.3, align=("left", "left", "right", "right", "right", "right"))
    s.note(14, 62, ["Keine Öffnung in der Hülle: Wandscheiben stoßen an den Knicken auf Gehrung, Eckleisten (Alu 2, geklebt) decken die Fugen. Vorn deckt der Türflügel die Pfostenfront.",
                    "Hinten steht der Pfosten 40 x 40 mit seiner Kante 3,5 über die schräge Wandebene: die schräge Scheibe endet 24 vor der Ecke, die Eckleiste (48 / 20) schließt.",
                    "Boden: liegt auf Grundrahmen und Bodenkreuz, Ausschnitte folgen den Knoten (Fuge mit Silikon), Durchbrüche nur für den Fallschacht der Station (Flansch) und 3 Bettstützen.",
                    "Durchführungen (alle mit Tülle / Verschraubung): 8 Schlauch-Schottverschraubungen und 2 Kabelverschraubungen vorn, Display-Tülle, Abluftstutzen D 80 mit Klappe, Kabelrahmen hinten rechts.",
                    "Sockel (unter dem Boden) ist nach unten offen: dort hängt die Schublade der Reinigungsstation; die Wandscheiben reichen bis zur Unterkante des Grundrahmens.",
                    "DXF aller Scheiben mit Bohrbild im Ordner Scheiben_DXF. Polycarbonat sägen / fräsen, nicht lasern; Bohrungen D 5,8 für M5 (Wärmedehnung)."], fs=2.9, lh=3.4)
    return s
def blatt4(P, j):
    s = Sheet("Türen: Scharniere, Dichtung, Magnete, Kontakte", NR + "-04", "1 : 1 … 1 : 8", 4, TOT, "Flügel PC 6 aufliegend vor der Front; je 3 Aushängescharniere am Pfosten; Anschlag oben am Winkel unter dem Holm 805, unten am Grundrahmen")
    T_ = [p for p in P if p["grp"] == "Tueren" or p["name"].startswith(("Schraube_Scharnier", "Schraube_Griff", "Schraube_Mittelleiste", "Mutter_", "Schraube_Tueranschlag", "Tuerkontakt"))]; FRM = [p for p in P if p["grp"] in ("Rahmen", "Verbinder")]
    V = DW.view(s, 70, 180, 0.125, "front", (0, 0, 355), 420, 470, opak([p for p in T_ if p["name"].startswith("Tuer_PC")], "#BFE3F2") + [p for p in T_ if not p["name"].startswith("Tuer_PC")] + [p for p in FRM if p["shape"].BoundingBox().ymin < -390], label="① Türen von vorn (1 : 8)")
    V.dim((-390, HU.Z_T0), (390, HU.Z_T0), -5, "h", text="2 x 388,5 + Spalt 3"); V.dim((-390, HU.Z_T0), (-390, HU.Z_T1), -5, "v", text=c_(HU.Z_T1 - HU.Z_T0))
    for z in (20.0, 355.0, 690.0): mark(s, V, (383, 0, z), f"Scharnier z {z:.0f}", 9, 3, fs=2.8)
    mark(s, V, (60, 0, 360), "Bügelgriff 128", 12, -10); mark(s, V, (0, 0, 600), "Mittelleiste 30 x 3 am linken Flügel", 14, 8); mark(s, V, (150, 0, 771), "Topfmagnet D 10", 10, 10); mark(s, V, (250, 0, 770), "Türkontakt (Reed)", 12, 4); mark(s, V, (150, 0, -41.5), "Topfmagnet D 16", 10, -8)
    R1 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende") or p["name"].startswith(("Schraube_Scharnier", "Mutter_Scharnier"))) and p["shape"].BoundingBox().xmax > 330 and p["shape"].BoundingBox().zmin < 60 and p["shape"].BoundingBox().zmax > -20]
    V = DW.view(s, 205, 228, 1.0, "top", (372, HU.Y_FF - 4, 0), 34, 30, opak(R1), label="② Scharnier rechts unten, von oben (1 : 1)")
    mark(s, V, (HU.XS + 13, HU.Y_TUER - 13, 20), "Achse 7 vor der Tür", 6, -9); mark(s, V, (HU.XS - 14, HU.Y_FF - 1, 20), "Dichtprofil am Pfosten innen", -10, 12); mark(s, V, (G.XS + 23, HU.Y_FF + 12, 20), "Seitenscheibe", 6, 8)
    DW.view(s, 300, 228, 0.9, R5.iso(-50, 20), (383, -440, 12), 42, 40, opak(R1), label="③ Scharnier (aushängbar: Stift ziehen)")
    R2 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende", "Sensoren", "Verbinder") or p["name"].startswith(("Schraube_Tueranschlag", "Schraube_Front", "Tragholm", "FB_Wanne"))) and abs(p["shape"].BoundingBox().center.x - 250) < 420 and p["shape"].BoundingBox().zmax > 740 and p["shape"].BoundingBox().zmin < 840 and p["shape"].BoundingBox().ymin < -380]
    V = DW.view(s, 205, 140, 1.0, "right", (250, HU.Y_FF - 8, 792), 44, 44, [p for p in opak(R2) if p["shape"].BoundingBox().xmin < 262 and p["shape"].BoundingBox().xmax > 236], label="④ Schnitt oben bei x 250 (1 : 1)")
    mark(s, V, (250, HU.Y_FF + 1, 775), "Anschlagwinkel 20 x 20 x 2", 12, -14); mark(s, V, (250, HU.Y_TUER - 3, 770), "Türflügel PC 6", -12, -14); mark(s, V, (250, HU.Y_FF - 3, 800), "Frontscheibe oben PC 4", -14, 10); mark(s, V, (250, AN.YH2, 805), "Tragholm der Filamentbox", -10, 16)
    R3 = [p for p in P if (p["grp"] in ("Tueren", "Rahmen", "Dichtung", "Waende") ) and p["shape"].BoundingBox().zmin < -20 and p["shape"].BoundingBox().ymin < -380 and p["shape"].BoundingBox().xmin < 162 and p["shape"].BoundingBox().xmax > 138]
    V = DW.view(s, 300, 140, 1.0, "right", (150, HU.Y_FF - 8, -62), 44, 44, opak(R3), label="⑤ Schnitt unten bei x 150 (1 : 1)"); mark(s, V, (150, HU.Y_FF - 1, -56), "Dichtprofil", 12, -8); mark(s, V, (150, HU.Y_FF - 1, -41.5), "Magnet + Haftscheibe", 12, 8)
    rows = [("Türflügel PC 6, 388,5 x 852,5", "2"), ("Aushängescharnier (Profil 40 / Fläche 6)", "6"), ("Bügelgriff 128, M5", "2"), ("Topfmagnet D 16 / D 10 (SmCo) + Haftscheibe", "2 / 2"), ("Tüdichtung EPDM-Hohlprofil 10 x 4", "3,4 m"), ("Anschlagwinkel Alu 20 x 20 x 2, L 636 + 2 Eckstücke", "1"), ("Mittelleiste Alu 30 x 3, L 844,5", "1"), ("Türkontakt Reed + Magnet", "2")]
    s.table(340, 205, (56, 14), rows, header=("Tür: Teil", "Stück"), fs=2.9, rh=3.4, align=("left", "right"))
    s.note(14, 60, ["Die Dichtlinie läuft geschlossen um die Öffnung: Pfosten innen (neben den Scharnieren), unten auf dem Grundrahmen, oben auf dem Anschlagwinkel und den Eckstücken unter den Knoten.",
                    "Zwischen den Flügeln deckt die Mittelleiste (am linken Flügel) den Spalt 3; der rechte Flügel schließt zuerst. Lichte Öffnung 700 x 811.",
                    "Türoberkante 781: 4 Luft unter dem Tragholm der Filamentbox (785). Aushängen: Scharnierstifte ziehen (Anheben geht wegen des Holms nicht).",
                    "Türkontakte (2 Reed-Schalter am Anschlag innen) gehen auf Q2 / die Steuerung: Antriebe halten bei offener Tür (Einrichtbetrieb überbrückbar).",
                    "Scharniermaße sind Katalogmaße einer üblichen Bauart – am gekauften Teil prüfen und die 3 Ausschnitte 27 x 32 je Flügel anpassen."], fs=2.9, lh=3.4)
    return s
def blatt5(P, j):
    s = Sheet("Turm: Schiene, Riemen, Antrieb, Spanner", NR + "-05", "1 : 1,5 … 1 : 8", 5, TOT, "je Turm 1 Schiene und 1 Riemen nebeneinander auf dem 40 x 80; Motor NEMA 23 Closed Loop, Welle zweischnittig gelagert; Spanner an der Umlenkrolle")
    n = "C"; T_ = [p for p in P if (p["name"].endswith("_" + n) or f"_{n}_" in p["name"] or p["name"] in ("Dachholm_laengs", "Deckel_PC")) and p["grp"] in ("Tuerme", "Antrieb", "Wagen", "Schrauben", "Sensoren", "Rahmen")] + [p for p in P if p["name"].startswith(("Arm_C", "Kugelachse_Wagen_C", "Fuehrungswagen_C", "Feder_Wagen_C"))]
    DW.view(s, 45, 165, 0.125, "front", (0, 0, 860), 150, 560, T_, label="① Turm C von vorn (1 : 8)")
    DW.view(s, 105, 165, 0.125, "right", (0, 320, 860), 170, 560, T_, label="② von rechts")
    V = DW.view(s, 205, 215, 1 / 1.5, R5.iso(40, 22), (0, 320, D.Z_DRIVE), 100, 75, T_, label="③ Antrieb oben (1 : 1,5)")
    mark(s, V, D.tw(n, (-20.0 * D.SR[n], D.Y_MOT + 40, D.Z_DRIVE)), "NEMA 23 Closed Loop, 4 x M5 x 16", 10, 12); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 50, D.Z_DRIVE + 20)), "KFL08, 2 x M4", -16, 14); mark(s, V, D.tw(n, (20.0 * D.SR[n], 30, D.RAIL_Z0 + D.RAIL_L - 4)), "Endschalter", 14, -4)
    V = DW.view(s, 345, 215, 1 / 1.5, R5.iso(40, 22), (0, 330, D.Z_IDLER - 10), 100, 75, T_, label="④ Spanner unten (1 : 1,5)"); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 28, D.Z_IDLER - 64)), "Spannschraube M5", 10, -8); mark(s, V, D.tw(n, (-20.0 * D.SR[n], 12, D.Z_IDLER - 45)), "2 x Senkschraube M5 in Nutenstein", 14, 4)
    g = D.lage((0.0, 0.0, 150.0)); zc = g["zc"][2]
    V = DW.view(s, 205, 110, 1 / 1.5, R5.iso(35, 20), (0, 300, zc), 100, 75, T_, label="⑤ Wagen mit Kugelachse (1 : 1,5)"); mark(s, V, D.tw(n, (20.0 * D.SR[n] + 16, 50, zc + 25)), "4 x M5 x 12 in den HGH20HA", 12, 12)
    ns = sum(1 for p in P if p["name"].startswith("Schraube_Schiene_C") and "Nutenstein" not in p["name"])
    rows = [("Profilschiene HGR20, L 910", "1", "M5 x 16 in Nutensteine, Bohrbild 60", str(ns)), ("Führungswagen HGH20HA", "1", "M5 x 12 (Wagenplatte)", "4"), ("Zahnriemen AT3-10 Stahlcord", "2,03 m", "Riemenklemme am Wagen", "2 x M3"), ("Antriebslaterne (gedruckt)", "1", "M6 x 16 in die Turmnut / M6 x 14 unter den Dachholm", "2 / 2"),
            ("Motor NEMA 23 Closed Loop 2,0 Nm", "1", "M5 x 16 in Einschmelzgewinde", "4"), ("Flanschlager KFL08 + Lager 688", "1 + 1", "M4 x 12", "2"), ("Spanner: Gehäuse, Schlitten, M5 x 40", "1", "Senkschraube M5 x 12 in Nutenstein", "2"), ("Umlenkrolle AT3 22 Zähne", "1", "Achse M5 x 30", "1"), ("Endschalter (Mikroschalter)", "1", "Halter in der Turmnut", "1")]
    s.table(280, 150, (52, 14, 56, 12), rows, header=("je Turm", "Stück", "Befestigung", "Stück"), fs=2.8, rh=3.4, align=("left", "right", "left", "right"))
    s.note(280, 108, [f"Schiene z {D.RAIL_Z0:.0f} … {D.RAIL_Z0 + D.RAIL_L:.0f}; Wagenmitte fährt {D.ZC_LO:.0f} … {D.ZC_HI:.0f}; Wellenmitte {D.Z_DRIVE:.0f}; Umlenkrolle {D.Z_IDLER:.0f}.", "Mechanik wie v13o (dort geprüft); neu sind die Schrauben als Körper, der Endschalter und der Fühler am Motor.",
                      "Riemenklemme und Sattelkappe am Wagen: Kleinteile, in der Stückliste unter „Zusatz“."], fs=2.9, lh=3.4)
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
    s = Sheet("Reinigungsstation mit Fallschacht und Schublade", NR + "-07", "1 : 1,5 … 1 : 5", 7, TOT, "am Boden vorn links unter der Dockreihe; Düse wischt auf z 23; Pellets fallen durch Boden und Sockel in die Schublade (von außen entleerbar)")
    ST = [p for p in P if p["grp"] == "Reinigung" or p["name"].startswith(("Lichtschranke", "Schalter_Schublade", "Licht_Station"))]; UM = [p for p in P if p["grp"] in ("Rahmen", "Bett", "Verbinder") and p["shape"].BoundingBox().zmax < 80] + opak([p for p in P if p["name"] == "Boden_PC_getoent"], "#4A5560", 1.0)
    xs = AN.STATION_X; Pm, g = M.beweglich((AN.Y0S, -xs[1], 23.0)); KO = [p for p in Pm if p["grp"] == "Kopf"]
    V = DW.view(s, 84, 222, 0.2, "top", (-90, -300, 0), 330, 190, UM + ST, label="① von oben (1 : 5)")
    mark(s, V, (xs[0], AN.Y0S, 14), "Schacht 70 x 60", -20, 18); mark(s, V, (xs[1], AN.Y0S + 20, 14), "Abstreiflippe", 2, 24); mark(s, V, (xs[2], AN.Y0S, 14), "2 Düsenwischer", 24, 14); mark(s, V, (-165, -430, -140), "Schublade 264 x 250 x 53 = 3,5 l", -6, -14)
    Q = ST + [p for p in UM if p["shape"].BoundingBox().ymin < -230] + KO + [p for p in P if p["grp"] == "Tueren" and p["name"].startswith("Tuer_PC")]
    V = DW.view(s, 215, 215, 1 / 3.0, "front", (-120, 0, -30), 260, 180, [p for p in Q if p["shape"].BoundingBox().ymax > AN.Y0S - 40 and p["shape"].BoundingBox().ymin < AN.Y0S + 40 or p["grp"] in ("Reinigung", "Kopf")], label="② von vorn, Düse an der Lippe (1 : 3)")
    mark(s, V, (xs[1], 0, 24.5), "Lippe 1,5 Überdeckung", 16, 14); mark(s, V, (xs[0], 0, -70), "Fallschacht", -26, 6); mark(s, V, (-75 + AN.XST, 0, G.ZB + 22), "IR-Lichtschranke", -30, -10); mark(s, V, (-250, 0, -145), "Schublade unter dem Grundrahmen", -4, -14)
    V = DW.view(s, 345, 215, 1 / 3.0, "right", (xs[0], -310, -30), 200, 180, [p for p in Q if p["shape"].BoundingBox().xmin < 30 and p["shape"].BoundingBox().xmax > -330], label="③ von rechts (1 : 3)")
    mark(s, V, (0, -438, -145), "Griff, nach vorn herausziehen", -20, -14)
    DW.view(s, 96, 112, 0.3, R5.iso(-35, 30), (-110, -300, -40), 250, 165, ST + UM + KO, label="④")
    rows = [("Düsenwischer Silikon (Bambu Lab A1 Nozzle Wiper)", "2", "C1"), ("Abstreiflippe VMQ 60 Shore 2 x 52 x 16,5", "1", "C2"), ("IR-Lichtschranke 3 mm (Sender + Empfänger)", "1", "C3"), ("Halter, Fallschacht, 2 Schubladenschienen, Schublade (Druckteile)", "5", "–"), ("Mikroschalter „Schublade eingesetzt“", "1", "–"), ("LED-Leiste 250 unter dem Dockholm (Kanal light_station)", "1", "B1 / B2")]
    s.table(190, 140, (88, 12, 20), rows, header=("Station: Teil", "Stück", "Hardware-Auswahl"), fs=2.9, rh=3.4, align=("left", "right", "left"))
    pr = j.get("pruefung", {}).get("station", {}); mn = min((v["min"] for v in pr.values()), default=None)
    s.note(190, 112, [f"Ablauf: Purge über dem Schacht (x {xs[0]:.0f}), Fahrt nach rechts: die Lippe (x {xs[1]:.1f}) schert das Pellet ab, dann über die 2 Wischer (x {xs[2]:.0f} / {xs[3]:.0f}). Alle 4 Punkte liegen bei y {AN.Y0S:.0f}.",
                      f"Erreichbar: Wagen C steht dort bei z {D.lage((AN.Y0S, -xs[0], 23.0))['zc'][2]:.0f} (unterste Lage {D.ZC_LO:.0f}). Weiter vorn als y {AN.Y0S:.0f} geht auf Düsenhöhe 23 nicht.",
                      "Kollision geprüft (7 Lagen): Kopf, Arme und Wagen frei; die Düse taucht gewollt 1,5 in die Lippe und läuft 1 mm tief über die Wischer.",
                      "Schublade 3,5 l: 10 000 Pellets brauchen lose rund 1,0 … 1,9 l (Annahme aus eurer Hardware-Auswahl). Füllstand: Lichtschranke im Schacht + Zähler.",
                      "Der Schacht ist ein geschlossenes Rohr vom Boden bis über die Schublade; Schubladenrand mit Moosgummi – dort bleibt ein kleiner Spalt (2 mm) zur Raumluft.",
                      "„Reinigungsturm“: Weil das Bett fest ist, sitzt die Station jetzt am Boden statt auf einem Pfosten; zum Düsenwechsel fährt der Kopf von der Dockhöhe 518 herunter (rund 0,5 s)."], fs=2.9, lh=3.4)
    return s
def blatt8(P, j):
    s = Sheet("Filamentbox: 8 Spulen, 4 Abteile, Schlauchweg", NR + "-08", "1 : 2 … 1 : 6", 8, TOT, "Aufbau wie v12 (beheizte Abteile, Silikagel, motorische Einzüge); neu: sitzt vor der Frontscheibe auf 2 eigenen Holmen, Silikagel-Lüfter, Deckelstützen")
    FB = [p for p in P if p["grp"] == "Filamentbox" or p["name"].startswith("FB_")]; FR = [p for p in P if p["grp"] in ("Rahmen", "Verbinder") and p["shape"].BoundingBox().ymin < -350 and p["shape"].BoundingBox().zmax > 740 and p["shape"].BoundingBox().zmin < 1180]
    V = DW.view(s, 100, 220, 1 / 6.0, "front", (0, 0, 960), 420, 190, [p for p in FB if "Deckel" not in p["name"] and "Enddeckel" not in p["name"]] + FR, label="① von vorn, ohne Deckel (1 : 6)")
    PN = opak([p for p in P if p["name"] == "Wand_PC_Front_oben"], "#5DADE2")
    V = DW.view(s, 236, 205, 0.5, "right", (48.5, -570, 950), 165, 150, [p for p in FB + FR + PN + [q for q in P if q["name"].startswith(("Tuer_PC", "Tueranschlag", "Filamentschlauch_T5"))] if p["shape"].BoundingBox().xmin < 60 and p["shape"].BoundingBox().xmax > 30], label="② Schnitt durch Abteil 3 bei x 48,5 (1 : 2)")
    mark(s, V, (48.5, AN.Y_PF, 1015), "Schottverschraubung", 10, 16); mark(s, V, (48.5, AN.YH2, 805), "Tragholm 805", 6, -14); mark(s, V, (48.5, AN.YH2, 1080), "Scharnierholm 1080", 4, 16); mark(s, V, (48.5, -690, 890), "Silikagel-Lüfter 40 x 40 x 20", -6, 22); mark(s, V, (48.5, -700, 850), "Schublade", -8, -12); mark(s, V, (48.5, -395, 1048), "Schlauchhalter innen", 20, -10)
    V = DW.view(s, 366, 226, 0.4, R5.iso(-55, 20), (372, -450, 1090), 100, 100, [p for p in FB + FR + PN + [q for q in P if q["name"].startswith(("Schraube_Anbau",))] if p["shape"].BoundingBox().xmax > 250], label="③ Konsole, Kabelhaube (1 : 2,5)")
    DW.view(s, 98, 118, 0.17, R5.iso(-30, 22), (0, -560, 950), 480, 250, FB + FR, label="④")
    rows = [("Wanne, Trennwände, Deckel, Rollen, Einzüge, Heizmodule (Stand v12)", "301 Teile"), ("Tragholm 805 + Scharnierholm 1080 (40 x 40, L 820)", "2"), ("Konsole oben, Beilagen, M8 x 60 durch die Scheibe", "2 / 4 / 6"), ("Schott-Steckverschraubung PTFE 4, Schlauchstück, Halter innen", "je 8"),
            ("Silikagel-Lüfter Sunon MF40202V2 + Halter (Ideenliste 2, E1)", "4"), ("Deckelstütze mit 2 Rasten (Ideenliste 1, D1)", "4"), ("Kabelverschraubung M16 + Kabelhaube", "2 + 1"), ("Not-Halt am rechten Endfach", "1")]
    s.table(250, 112, (104, 22), rows, header=("Filamentbox", "Stück"), fs=2.9, rh=3.4, align=("left", "right"))
    g = j["gewicht14"]["zusammen"]["Filamentbox leer (mit Holmen, Luefter, Durchfuehrungen)"]
    s.note(14, 62, [f"Gewicht leer {c_(g, 1)} kg, mit 8 Spulen rund {c_(g + 10, 0)} kg. Die Box liegt hinten auf dem Tragholm 805 und hängt oben am Scharnierholm 1080 (wie in v12 zwischen Holm und Ring).",
                     "Die Frontscheibe läuft hinter der Box durch – die Kammer bleibt dort zu. Durch die Scheibe gehen nur die 8 Schläuche (Schottverschraubung), 2 Kabelverschraubungen und die Holmschrauben.",
                     "Schlauchweg: Einzug → Schottverschraubung (z 1015) → Bogen nach innen / oben → Halter an der Innennut des Rings 1080 (z 1050) → großer Bogen von oben ins Werkzeug.",
                     "Silikagel-Lüfter: drückt Abteilluft von oben durch die Schublade; bei mehr als 65 °C im Abteil schaltet ihn die Steuerung ab (Lüfter nur bis 70 °C).",
                     "Leitungen: aus dem rechten Endfach oben heraus, unter der Kabelhaube durch 2 Verschraubungen in die Kammer, im Kanal an der rechten Wand nach oben. 4 x SHT31 brauchen einen I²C-Multiplexer.",
                     "Tiefe der Box 280: der Drucker wird damit 1314 tief. Breite der Box 780 + Schraubenköpfe = wie der Rumpf."], fs=2.9, lh=3.4)
    return s
def main():
    from . import sheets_14_b as SB
    j = J(); P = teile(); fn = os.path.join(OUT, "D5X-TC_v14_Zeichnungen.pdf"); nur = [int(a) for a in sys.argv[1:]]
    B = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7, blatt8, SB.blatt9, SB.blatt10, SB.blatt11, SB.blatt12, SB.blatt13, SB.blatt14, SB.blatt15, SB.blatt16]
    with PdfPages(fn if not nur else os.path.join(OUT, "v14_test.pdf")) as pdf:
        for i, b in enumerate(B):
            if nur and i + 1 not in nur: continue
            b(P, j).save(pdf, os.path.join(OUT, f"v14_blatt{i + 1}.png")); print("Blatt", i + 1, flush=True)
    print(fn)
if __name__ == "__main__": main()
