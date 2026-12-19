"""D5X-TC v13o - Zeichnungssatz.   python3 -m v12.sheets_13o [Blattnummern]  ->  v12/out/D5X-TC_v13o_Zeichnungen.pdf"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle, Rectangle
from v5 import rend5 as R5
from . import frame12 as F, dwg12 as D, head12 as H, delta13o as M, delta13n as M1, delta13m as M0
OUT = F.OUT; NR = "D5X-13O"; TOT = 9
def Sheet(*a, zusatz=False, **k):
    return D.Sheet(*a, line="D5X-TC v13o  |  Delta, festes Bett, Kopf ohne Neigung, Rahmen ganz aus Profilen", status="Zusatz: nur Skizze, nicht geprüft" if zusatz else "Entwurf v13o – CAD-Modell geprüft, Freigabe durch den Nutzer offen", date="2026-12-04", **k)
c_ = lambda v, n=1: f"{v:.{n}f}".replace(".", ",")
EZ = M.EZ
def J(): return json.load(open(M.JS))
def teile(tcp=(0.0, 0.0, 150.0)): return [p for p in M.fest() if p.get("slot") != 3] + M.beweglich(tcp)[0]
def name_de(s): return s.replace("ae", "ä").replace("oe", "ö").replace("ue", "ü").replace("Daemmung", "Dämmung").replace("_", " ").replace("qü", "que")
def blatt1(P, j):
    s = Sheet("Gesamtansicht, Außenmaße, Gewicht", NR + "-01", "1 : 10", 1, TOT, "Rahmen, Boden und Dach aus Profilen 40 x 40 / 40 x 80; Wände, Türen, Deckel, Boden aus Polycarbonat")
    m = j["masse"]; k = 0.1; lo = np.array([m["gesamt_x"][0], m["gesamt_y"][0], m["gesamt_z"][0]], float); hi = np.array([m["gesamt_x"][1], m["gesamt_y"][1], m["gesamt_z"][1]], float); zc = 0.5 * (lo[2] + hi[2]); yc = 0.5 * (lo[1] + hi[1]); cy = 196.0
    inner = [p for p in P if p["grp"] not in ("Anbauten", "Huelle", "Waende")]; roof = ("Dachholm", "Kopfrahmen", "Kabelkanal_Dach", "Knoten_Dach")
    V = D.view(s, 62, cy, k, "top", (0, yc, 0), 440, 700, [p for p in inner if not p["name"].startswith(roof) and not (p["name"].startswith("Knoten") and p["name"].endswith("oben"))], label="von oben (ohne Dach)")
    pp = lambda pts: [tuple(V.p2((q[0], q[1], 0))) for q in pts]
    s.ax.add_patch(Polygon(pp(M1.OUTLINE), closed=True, fc="none", ec="#C0392B", lw=0.6, ls="--", zorder=45)); s.ax.add_patch(Circle(tuple(V.p2((0, 0, 0))), 210 * k, fc="none", ec="#1E7B34", lw=0.6, ls="--", zorder=46))
    s.note(14, cy - 74, ["Rot gestrichelt: Rahmen der Studie v13n. Grün: Druckfläche Ø 420.", f"Turmkreis {abs(M.TC):.0f} zur Front versetzt, Düse {M.CX:.0f} vor der Gelenkmitte (v13n: 60)."], fs=3.3, lh=3.7)
    V = D.view(s, 158, cy, k, "front", (0, 0, zc), 430, 830, inner, label="von vorn (ohne Scheiben)")
    V.dim((lo[0], lo[2]), (hi[0], lo[2]), -5, "h", text=f"{m['gesamt'][0]} (Filamentbox; Rumpf mit Scheiben {m['ohne_anbauten'][0]})"); V.dim((lo[0], lo[2]), (lo[0], hi[2]), -7, "v", text=f"{m['gesamt'][2]}")
    V = D.view(s, 270, cy, k, "right", (0, yc, zc), 660, 830, [p for p in P if p["grp"] != "Huelle"], label="von rechts (Anbauten als Umriss)")
    V.dim((lo[1], lo[2]), (hi[1], lo[2]), -5, "h", text=f"{m['gesamt'][1]} mit Filamentbox und Schaltschrank (Rahmen {m['rahmen'][1]})")
    D.view(s, 375, 200, 0.062, R5.iso(-38, 20), (0, -20, zc), 600, 900, [p for p in P if p["grp"] not in ("Huelle", "Anbauten")], label="")
    rows = [("Breite gesamt", "1048", "814", str(m["gesamt"][0])), ("Rahmen Breite x Tiefe", "1014 x 951", "780 x 860", f"{m['rahmen'][0]} x {m['rahmen'][1]}"), ("Tiefe mit Filamentbox + Schaltschrank", "1368", "1277", str(m["gesamt"][1])),
            ("Höhe Rollen bis Deckel", "1887", "1614", str(m["gesamt"][2])), ("Armlänge / Schienenlänge", "–", "520 / 920 (2 x)", f"{m['L_ARM']:.0f} / {m['RAIL_L']:.0f} (1 x)")]
    s.table(14, 112, (56, 20, 26, 26), rows, header=("Maß", "v13j", "v13n", "v13o"), fs=3.3, rh=4.0, align=("left", "right", "right", "right"))
    g = j["gewicht"]; rows = [(name_de(k_.split(" (")[0])[:70], c_(v)) for k_, v in g["mechanik"].items()] + [("Wände, Türen, Deckel, Boden aus Polycarbonat (12 Scheiben)", c_(g["waende_summe"]))] + [(name_de(k_.split(" (")[0]), c_(v)) for k_, v in g["nicht_modelliert"].items()]
    rows += [("Drucker ohne Anbauten", c_(g["drucker_ohne_anbauten"]))] + [(name_de(k_.split(" (")[0])[:70], c_(v)) for k_, v in g["anbauten"].items()] + [("GESAMT leer (ohne Spulen)", c_(g["gesamt_leer"]))]
    s.table(14, 86, (112, 16), rows, header=("Gewicht", "kg"), fs=3.1, rh=3.55, align=("left", "right"))
    s.note(150, 94, [f"Gewicht leer {c_(g['gesamt_leer'])} kg (v13n: 209 … 215 kg, Stand v12: 278 kg); Drucker ohne Anbauten {c_(g['drucker_ohne_anbauten'])} kg.",
                     f"Profile: {c_(g['profil_m']['p40'])} m 40 x 40 und {c_(g['profil_m']['p80'])} m 40 x 80 (Aluminium). Alle Teile haben Werkstoff und Dichte (STEP, Teileliste).",
                     "Aus dem Modell: Profile, Knoten, Schienen, Antriebe, Kopf, Bett, Dock, Scheiben, Kabelkanäle. Übernommen aus v12: Schaltschrank, Filamentbox, Kabel. Geschätzt: Schrauben, Beschläge.",
                     f"Breite: Rumpf mit Scheiben {m['ohne_anbauten'][0]}, Filamentbox {m['gesamt'][0]}. Lichte Breite einer Zarge für ein Türblatt 860 (DIN 18101): 811 → rund 9 mm Luft je Seite.",
                     "Der Elektrik-Kasten der Filamentbox sitzt jetzt auf der Box (in v12 seitlich, das machte v13n 814 breit); die Türbänder liegen innerhalb der Breite.",
                     f"Höhe {m['gesamt'][2]}: Boden 34 tiefer (Bett 10 über dem Boden), Antrieb 35 flacher, Arme +20 (Tempo am Rand), Dachholme liegen 40 hoch auf dem Rahmen.",
                     "Dachholme liegend über den Motoren: Ein Längsholm auf Rahmenhöhe liefe durch den Antrieb von Turm C."], fs=3.2, lh=3.7)
    return s
def blatt2(P, j):
    s = Sheet("Rahmen: Bodenkreuz, Dachkreuz, Knoten", NR + "-02", "1 : 10, Einzelheiten 1 : 3", 2, TOT, "Profile gerade geschnitten, gedruckte Knoten (zweiteilig, verschraubt), nichts steht über die Außenflächen")
    FE = M.fest(); k = 0.1
    bod = [p for p in FE if (p["grp"] in ("Rahmen", "Verbinder") and p["shape"].BoundingBox().zmax < M.ZB_TOP + 70) or p["grp"] == "Bett" or p["name"] == "Kabelkanal_Boden" or p["name"].startswith("Lenkrolle")]
    V = D.view(s, 62, 205, k, "top", (0, -30, 0), 440, 470, [p for p in bod if p["grp"] != "Bett"] + [p for p in FE if p["name"].startswith("Turm_")], label="① Boden von oben")
    for (x, y) in ((0.0, -150.0), (-130.0, M.Y_REAR), (130.0, M.Y_REAR)): s.ax.add_patch(Circle(tuple(V.p2((x, y, 0))), 1.6, fc="#C0392B", ec="none", zorder=90))
    s.ax.add_patch(Circle(tuple(V.p2((0, 0, 0))), 22.0, fc="none", ec="#1E7B34", lw=0.5, ls="--", zorder=89)); s.note(14, 150, ["Rot: 3 Stellschrauben des Betts (auf Längsholm und hinterem Querholm). Grün: Bettplatte Ø 440."], fs=3.2)
    dach = [p for p in FE if (p["grp"] in ("Rahmen", "Verbinder", "Kabel") and p["shape"].BoundingBox().zmin > M.Z_FR - 90) or p["grp"] == "Antrieb" and p["shape"].BoundingBox().zmin > M.Z_DRIVE - 60 or p["name"].startswith("Turm_")]
    D.view(s, 160, 205, k, "top", (0, -30, 0), 440, 470, dach, label="② Dach von oben")
    zb = M.Z_BASE + 40
    cA = M.tw("A", (0, -8, 0)); D.view(s, 250, 236, 0.22, R5.iso(40, 28), (cA[0] + 30, cA[1], zb + 40), 170, 125, [p for p in FE if p["grp"] in ("Rahmen", "Verbinder", "Tuerme") and np.linalg.norm(np.array(p["shape"].Center().toTuple())[:2] - cA[:2]) < 420 and p["shape"].BoundingBox().zmin < 200], label="③ Turmfuß A: Turm, Querholm, 2 Streben")
    cC = M.tw("C", (0, -8, 0)); D.view(s, 345, 236, 0.22, R5.iso(-140, 28), (cC[0], cC[1] - 40, zb + 40), 170, 125, [p for p in FE if p["grp"] in ("Rahmen", "Verbinder", "Tuerme") and abs(p["shape"].Center().x) < 330 and p["shape"].Center().y > 60 and p["shape"].BoundingBox().zmin < 200], label="④ Turmfuß C mit Längsholm")
    D.view(s, 250, 164, 0.22, R5.iso(-40, 30), (0, M.Y_CROSS, zb), 170, 125, [p for p in FE if p["grp"] in ("Rahmen", "Verbinder") and p["shape"].BoundingBox().zmax < M.ZB_TOP + 5 and abs(p["shape"].Center().x) < 400 and abs(p["shape"].Center().y - M.Y_CROSS) < 260], label="⑤ Bodenkreuz vorn")
    D.view(s, 345, 164, 0.22, R5.iso(-40, 30), (0, M.Y_CROSS, M.Z_FR), 170, 125, [p for p in FE if p["grp"] in ("Rahmen", "Verbinder") and p["shape"].BoundingBox().zmin > M.Z_FR - 60 and p["name"].startswith(("Dachholm", "Knoten_Dachkreuz"))], label="⑥ Dachkreuz")
    cut = {}
    for p in FE:
        if "plen" in p: key = ("40 x 80" if "40x80" in p["bez"] else "40 x 40", round(p["plen"], 1)); cut.setdefault(key, []).append(name_de(p["name"]))
    rows = [(kd, c_(L), str(len(v)), ", ".join(v)[:118]) for (kd, L), v in sorted(cut.items(), key=lambda kv: (kv[0][0], -kv[0][1]))]
    h = len(rows) // 2 + len(rows) % 2
    s.table(14, 142, (14, 14, 8, 150), rows[:h], header=("Profil", "Länge", "Stück", "Verwendung"), fs=2.7, rh=3.15, align=("left", "right", "right", "left"))
    s.table(206, 122, (14, 14, 8, 150), rows[h:], header=("Profil", "Länge", "Stück", "Verwendung"), fs=2.7, rh=3.15, align=("left", "right", "right", "left"))
    nk = len([p for p in FE if p["grp"] == "Verbinder"])
    s.note(14, 92, [f"{nk} gedruckte Knoten (PA-CF, Einschmelzgewinde M6, Schrauben in Nutensteine): Hülsen um die Profilenden, außen offen, an den Türmen vorn frei für Schiene und Riemen.",
                     "Im Modell sind die Knoten als ein Körper dargestellt; gedruckt werden sie zweiteilig (Teilung in der Profilmitte), damit sie sich um die Profile legen lassen.",
                     "Offen: Steifigkeit des Rahmens mit gedruckten Knoten ist nicht gerechnet (Scheiben wirken als Schubfelder, wenn sie eng verschraubt sind)."], fs=3.1, lh=3.6)
    return s
def blatt3(P, j):
    s = Sheet("Turm: Schiene, Riemen, Antrieb, Spanner", NR + "-03", "1 : 2 … 1 : 3", 3, TOT, "Schiene HGR20 auf der einen Nut des Profils 40 x 80, Riemen AT3-10 vor der anderen")
    FE = M.fest(); n = "C"; fa = lambda p: p["grp"] in ("Tuerme", "Antrieb") and p["name"].endswith("_C")
    Pw = lambda zc: [dict(name=nm, shape=sh.moved(M.loc(t=(0, 0, zc))), col=F.COL["rail"] if nm.startswith("Fuehr") else F.COL["steel"] if nm.startswith("Kugel") else F.COL["druck"], alpha=1.0, grp="Wagen") for nm, sh in M.wagenteile(n)]
    tC = M.tw(n, (0, 0, 0)); y0 = float(tC[1])
    dk = [p for p in FE if p["name"] in ("Dachholm_laengs", "Knoten_Turm_C_oben", "Kopfrahmen_hinten_L")]
    D.view(s, 60, 232, 0.36, "right", (0, y0 - 95, M.Z_DRIVE - 30), (-150, 140), (-110, 90), [p for p in FE if fa(p)] + dk + Pw(M.ZC_HI), label="① Turmkopf C von der Seite, Wagen in der höchsten Lage (Referenzfahrt)")
    D.view(s, 60, 150, 0.36, "front", (0, y0, M.Z_DRIVE - 30), (-75, 75), (-110, 90), [p for p in FE if fa(p) and not p["name"].startswith(("Motor", "Kupplung"))] + [q for q in Pw(M.ZC_HI) if not q["name"].startswith("Kugel")], label="② Turmkopf C von vorn (ohne Motor): Schiene rechts, Riemen links")
    D.view(s, 60, 62, 0.36, "right", (0, y0 - 80, M.Z_IDLER + 40), (-150, 140), (-125, 110), [p for p in FE if fa(p)] + Pw(M.ZC_LO), label="③ Turmfuß C: Umlenkrolle im Spannschlitten, Spannschraube M5 von unten, Wagen in der tiefsten Lage")
    D.view(s, 172, 228, 0.6, "top", (0, y0 - 45, 0), 75, (-80, 45), [p for p in FE if fa(p) and p["name"].startswith(("Turm", "Schiene", "Zahnriemen"))] + Pw(800.0), label="④ Schnitt von oben: Wagen, Riemenklemme, Kugelachse")
    D.view(s, 176, 128, 0.24, R5.iso(-150, 22), (0, y0 - 60, M.Z_DRIVE - 60), 150, 170, [p for p in FE if fa(p)] + dk + Pw(M.ZC_HI - 60), label="⑤ Antrieb räumlich")
    D.view(s, 176, 44, 0.5, "front", (0, y0, M.Z_IDLER - 15), (-60, 60), (-60, 45), [p for p in FE if fa(p)], label="⑥ Spanner von vorn")
    d = j["dyn"]; g = j["gewicht"]
    rows = [("Profilschiene HGR20", f"L = {M.RAIL_L:.0f}, direkt auf der Nut (M5, Nutensteine, Teilung 60)", "3"), ("Führungswagen HGH20HA", "lang, 92 x 44 x 30, leichte Vorspannung (Z0 / ZA)", "3"), ("Zahnriemen AT3-10 Stahlcord", f"offen, je {2 * (M.Z_DRIVE - M.Z_IDLER) + 80:.0f}", "3"),
            ("Zahnscheibe AT3 22 Zähne, Bohrung 8", "66 mm je Umdrehung", "3"), ("Umlenkrolle AT3 22 Zähne, 2 x MR105", "im Spannschlitten zweischnittig", "3"), ("Schrittmotor NEMA 23 Closed Loop", "2,0 Nm, 5,0 A, 76 lang, Geber 1000", "3"),
            ("Wellenkupplung 8 / 8 spielfrei", "D 25 x 25", "3"), ("Welle 8 h6 x 51", "Lager 688-2Z am Turm + Flanschlager KFL08", "3"), ("Antriebslaterne, Wagen, Spanngehäuse, Spannschlitten", "gedruckt PA-CF, Einschmelzgewinde", "je 3")]
    s.table(244, 262, (58, 82, 12), rows, header=("Teil je Turm", "Ausführung", "Stück"), fs=3.0, rh=3.7, align=("left", "left", "right"))
    s.note(244, 218, [f"Hub des Wagens {M.ZC_LO} … {M.ZC_HI:.0f} (davon 12 Referenzweg); Schiene {M.RAIL_L:.0f} = Hub + Wagenlänge 92 + je 5 Reserve – kürzer geht bei Druckhöhe 500 und Armen {M.L_ARM:.0f} nicht.",
                      "Eine Schiene statt zwei: kein Verspannen durch schief zueinander stehende Schienen, kein Schienenträger; die Schiene liegt in der Nutflucht.",
                      "Schiene an Turm A / B auf der Seite der schrägen Wand, Riemen und Antrieb auf der Seite zur Front (dort weicht die gerade Wand zurück).",
                      "Der Wagen sitzt 20 neben der Turmmitte, das Armpaar bleibt mittig. Der lange Wagen nimmt das Moment auf (zulässig 0,35 kNm, vorhanden unter 0,01 kNm).",
                      "Antrieb: Motor → Kupplung → Welle Ø 8 → Lager 688 in der Grundplatte der Laterne und Flanschlager KFL08, Zahnscheibe dazwischen (zweischnittig).",
                      "Die Laterne ist auf die Turmnut der Riemenseite geschraubt und zusätzlich von oben am Dachholm; über dem Wagen ist sie ausgespart (4 mm Luft am Referenzpunkt).",
                      "Spanner: Die Umlenkrolle sitzt im Spannschlitten zwischen zwei Wangen; die Schraube M5 zieht den Schlitten nach unten. Alles liegt vor dem Turm innerhalb seiner Breite + 10.",
                      f"Wagen bewegt {c_(d['masse_wagen_kg'], 2)} kg (v13n: 0,49): Führungswagen 0,39, Druckteil {g['wagen']['Wagen gedruckt (80 % gefuellt)']} g, Kugelachse 28 g."], fs=3.1, lh=3.6)
    tu = j.get("turm", {}); rows = [(name_de(k_.replace("->", "→").replace("fest: ", "")), c_(v[0], 1)) for k_, v in sorted(tu.items(), key=lambda kv: kv[1][0]) if not k_.startswith("fest: Tuerme") and "Innenhaut" not in k_][:12]
    s.table(244, 150, (120, 14), rows, header=("kleinste Abstände am Turm (Körper; 0,0 … 0,1 = Anlage / verschraubt)", "mm"), fs=2.9, rh=3.4, align=("left", "right"))
    return s
def main():
    j = J(); P = teile(); fn = os.path.join(OUT, "D5X-TC_v13o_Zeichnungen.pdf"); nur = [int(a) for a in sys.argv[1:]]
    from . import sheets_13o_b as SB
    B = [blatt1, blatt2, blatt3, SB.blatt4, SB.blatt5, SB.blatt6, SB.blatt7, SB.blatt8, SB.blatt9]
    with PdfPages(fn if not nur else os.path.join(OUT, "v13o_test.pdf")) as pdf:
        for i, b in enumerate(B):
            if nur and i + 1 not in nur: continue
            b(P, j).save(pdf, os.path.join(OUT, f"v13o_blatt{i + 1}.png")); print("Blatt", i + 1, flush=True)
    print(fn)
if __name__ == "__main__":
    main()
