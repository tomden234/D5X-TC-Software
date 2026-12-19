"""D5X-TC Entwurf v13i - Bett mit passiven Schienen, Spindel seitlich; Gelenk umgekehrt aus Kaufteilen: Kugel am Bett, Kegelsitz mit Magnet auf dem Wagen (Schwerkraft + Magnet).
   D5X_VAR=v12 python3 -m v12.sheets_bett13i [Blattnummern]  ->  v12/out/D5X-TC_v13i_Bett_Kugel_im_Magnetsitz.pdf"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12"); os.environ.pop("D5X_S_TMAX", None)
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import bett13i as K                     # zuerst: setzt die Masse in bett13g
from . import sheets_bett13g as SG, frame12 as F, dwg12 as D
from .dwg12 import view, PM
from .norm12 import box
G = K.G; RZ = K.RZ; c_ = SG.c_; sg = SG.sg; umgebung = SG.umgebung; leader = SG.leader
TOT = 2; NR = "D5X-13I-E"; OUT = F.OUT
EXTRA = dict(Magnet="#C0392B", Huelse="#8D939A", Saeule="#F0A85A")
def parts(P): return [dict(name=p["name"], shape=p["shape"], col=next((v for k, v in EXTRA.items() if p["name"].startswith(k)), SG.col(p["name"])), alpha=1.0) for p in P]
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Entwurf v13i  |  Bett mit passiven Schienen, Kugel im Magnetsitz", status="Entwurf v13i – Studie, CAD v12 unverändert", date="2026-12-02", **k)
J = K.load(); JH = json.load(open(os.path.join(OUT, "bett13h.json")))
def az_bein(i, T, hoch=True):
    best = None
    for az in range(0, 360, 2):
        z = float(K.lage(az, T)["S"][i, 2])
        if best is None or (z > best[0] if hoch else z < best[0]): best = (z, az)
    return best[1]

# ====================================================================== Blatt 1: Bein C in drei Lagen + Draufsicht
def blatt1():
    i = 2; n = "C"; T = K.T_DES; k = 0.26; env = umgebung("C", delta="C", ztop=470.0); st = K.stack(); sd = G.SIDE[n]; tw = lambda q: F.tw(n, q)
    s = Sheet("Kugel im Magnetsitz – Bein in drei Lagen", NR + "-01", "1 : 3,8", 1, TOT, f"Kugel am Bett, Kegelsitz mit Magnet auf dem Wagen (Öffnung oben); Spindel seitlich; Auslegung {c_(T)}°")
    for nr, (cx, az, t, txt) in enumerate(((60.5, 0.0, 0.0, "① Bett eben"), (157.5, az_bein(i, T, True), T, f"② {c_(T)}°, Bein C oben"), (254.5, az_bein(i, T, False), T, f"③ {c_(T)}°, Bein C unten"))):
        bd = K.lage(az, t); P = K.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); yb = 400.0 - r
        V = view(s, cx, 112, k, PM((0, 1, 0), (0, 0, 1)), (0, 250, -40), (-175, 170), (-262, 500), parts(P) + parts(env), label=txt + f" – Kugel R {c_(r)}, z {c_(zk)}" + (f", Bett {c_(bd['dz'])} hoch" if bd["dz"] > 0.5 else ""))
        L = leader(s, V)
        if nr == 0:
            L(tw((sd * 25, 40, F.ZC_MIN - 20)), (17, 236), f"Delta-Wagen in tiefster Lage (z {c_(F.ZC_MIN)});\nSpannbock / Umlenkrolle darunter (z 325 … 420)")
            L(tw((sd * G.XS, G.YS, K.Z_SPI_TOP - 2)), (17, 200), f"Spindel SFU1210 neben dem Turm,\nGewinde bis z +{c_(K.Z_SPI_TOP)} (für {c_(T)}°)")
            L(tw((sd * 30, 46, zk + st["top"] - 12)), (17, 184), "Turmschlitten: Platte 10 mit 4 x MGN15H\n(2 Reihen, 80 Abstand)")
            L(S + [0, 0, 4], (17, 158), "Kugelknopf Stahl Ø 20 unter dem Sternarm\n(R 240), von oben verschraubt")
            L(tw((0, yb, zk - 25)), (17, 126), "Sitzsäule mit Kegel 90° und Magnet,\nÖffnung nach oben")
            L(tw((0, yb + 12, zk + st["rail_top"])), (17, 110), "Wagen MGN12H, passiv –\ndirekt unter der Kugel")
            L(tw((0, 400 - 150, zk + st["rail_top"] - 3)), (17, 84), f"Schiene MGN12, L {c_(K.R_RAIL[1] - K.R_RAIL[0])} (R {c_(K.R_RAIL[0])} … {c_(K.R_RAIL[1])})")
            L(tw((0, 400 - 200, zk + st["arm_bot"] + 12)), (17, 70), "Arm 30 x 40 (7075), an der Schlittenplatte verschraubt")
            L(tw((sd * G.XS, G.YS + 10, zk + st["fl"] + 20)), (64, 60), "Mutter SFU1210 im Ansatz\nder Schlittenplatte")
            L(tw((0, 25, F.RAIL_Z0)), (64, 50), "Ende der Turm-\nschienen z −212")
        if nr == 1:
            L(tw((sd * 25, 40, zk + st["top"])), (114, 212), f"Oberkante Bettschlitten z {c_(zk + st['top'])} –\n{c_(F.ZC_MIN - 32 - zk - st['top'])} unter dem Delta-Wagen")
        if nr == 2:
            L(tw((0, 400 - 200, zk + st["arm_bot"])), (238, 152), f"Arm {c_(zk + st['arm_bot'] - G.Z_FLOOR_TOP)} über der Bodenplatte")
            L(tw((sd * G.XS, G.YS + 14, zk + st["fl"])), (262, 68), "Mutterflansch 3 über\ndem Festlager FK10")
    bd = K.lage(0.0, 0.0); P = K.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2])
    V = view(s, 356, 196, 0.42, "top", tuple(F.tw(n, (0, 60, 0))), (-118, 118), (-100, 100), parts(P) + parts(umgebung("C", ztop=300.0)), label="④ Draufsicht am Turm C, Bett eben, 1 : 2,4 (ohne Delta-Wagen)")
    L = leader(s, V)
    L(tw((sd * G.XS, G.YS, 200)), (306, 147), f"Spindel: {c_(G.XS)} neben der Turmmitte,\n{c_(G.YS)} vor der Profilfläche (R 359)")
    L(tw((0, 160, zk + 30)), (366, 147), "Sternarm bis R 252 mit der\nSchraube der Kugel (R 240)")
    L(tw((0, 100, zk - 60)), (372, 190), "Schiene MGN12 auf\ndem Arm 30 x 40")
    L(tw((sd * 75, 41, zk)), (306, 228), "Schlittenplatte mit\nMutteransatz")
    rows = []
    for t in ("30", "35", "40"):
        q = J.get("geo", {}).get(t)
        if q: rows.append((t + "°", c_(q["hub"]), c_(q["schiene_weg"]), c_(q["bett_hoch"]), c_(q["mitte_wandert"]), sg(q["spindel_oben"]), c_(q["schlitten_oben"])))
    if rows:
        y = s.table(305, 132, (12, 13, 14, 15, 13, 15, 17), rows, header=("Neigung", "Hub", "Schiene", "Bett hoch", "Mitte", "Spindel z", "Schlitten z"), fs=3.1, rh=3.9, align=("left",) + ("right",) * 6)
        s.note(305, y - 2.5, ["Hub = Weg des Turmschlittens; Schiene = Weg des Wagens;", "Mitte = Wandern der Bettmitte; Schlitten z = Oberkante", "des Bettschlittens in der höchsten Lage (Delta-Wagen ≥ 393)."], fs=3.0, lh=2.9)
    PR = J.get("pruefung_40", {}); pr = PR.get("min", {}); g = lambda k_: c_(pr[k_][0]) if k_ in pr else "–"
    um = J.get("umfeld_40"); fest = [e for e in (um or {}).get("eingriffe", []) if "Schutzschlauch" not in e[1]]
    um_txt = "" if um is None else ("Rahmen, Kammer, Schaltschrank: kein Eingriff; die Kabelschläuche zu Bett und Bettmotor (im Modell starr) werden neu gelegt." if not fest else "Umfeld: Eingriff " + ", ".join(f"{e[0]} / {e[1]}" for e in fest[:3]))
    s.note(15, 283.5, ["Umgekehrt zu v13h: Die Kugel hängt am Bett (Kugelknopf aus Stahl, von oben durch den Sternarm verschraubt), der Sitz steht auf dem Wagen der waagerechten Schiene und ist nach oben offen.",
                       "So drückt das Gewicht des Betts die Kugel bei jeder Neigung senkrecht in den Sitz; ein Scheibenmagnet unter der Kugel gibt zusätzlichen Halt. Das Bett lässt sich nach oben abheben.",
                       "Je Gelenk bleibt ein einziges Drehteil (die Sitzsäule), alles andere sind Kauf- und Normteile. Spindel, Turmschlitten, Schiene und Arm bleiben wie in v13g / v13h."], fs=3.4, lh=3.3)
    s.note(15, 268, [f"Geht im vorhandenen Gehäuse: {PR.get('lagen', 27)} Lagen bei {c_(T)}° mit exakten Körpern ohne Berührung – Schiene → Stern {g('Schiene->Stern')}, Arm → Stern {g('Arm->Stern')}, Wagen → Stern {g('Schienenwagen->Stern')} mm; Sitzsäule → Stern / Hülse {g('gelenk')} mm.",
                     "Kein Anschlag im Gelenk: der Sitz endet 5,6 unter der Kugelmitte, die Hülse beginnt 8 darüber – geometrisch frei bis rund 90°. Die Bettneigung begrenzen Schiene und Arm (Auslegung 40°).",
                     "Neu an v12: 3 Bohrungen in der Bodenplatte für die versetzten Festlager; im Stern je Arm ein Durchgang Ø 5,5 bei R 240. " + um_txt], title="Ergebnis", fs=3.5, lh=3.4)
    return s

# ====================================================================== Blatt 2: Gelenk im Schnitt, Teile, Halt
def blatt2():
    i = 2; n = "C"; T = K.T_DES; k = 0.7; st = K.stack()
    s = Sheet("Kugel im Magnetsitz – Gelenk im Schnitt, Teile, Halt", NR + "-02", "1 : 1,4", 2, TOT, "Schnitt in der Ebene von Turm C; Teile je Gelenk; Halt durch Schwerkraft und Magnet")
    half = box(-600, 0.0, -600, 600, -400, 700)
    def cutp(P):
        o = []
        for p in P:
            try:
                sh = p["shape"].intersect(half)
                if sh.Volume() > 1e-3: o.append(dict(name=p["name"], shape=sh, grp=p.get("grp")))
            except Exception: o.append(p)
        return o
    for nr, (cx, az, t, txt) in enumerate(((72, 0.0, 0.0, "① Bett eben"), (188, az_bein(i, T, True), T, f"② {c_(T)}°, Bein C oben"), (304, az_bein(i, T, False), T, f"③ {c_(T)}°, Bein C unten"))):
        bd = K.lage(az, t); P = cutp(K.aufbau(bd, legs=(i,), bett=True)); S = RZ @ bd["S"][i]
        V = view(s, cx, 212, k, PM((0, 1, 0), (0, 0, 1)), tuple(S), (-78, 72), (-112, 62), parts(P), label=txt)
        L = leader(s, V)
        if nr == 0:
            L(S + [0, 3.5, K.Z_FLAT + K.L_SLEEVE + 10 + 3.5], (92, 250), "ISO 4762 M5 x 25 mit Scheibe,\nvon oben")
            L(S + [0, 9.5, K.Z_FLAT + K.L_SLEEVE + 5], (92, 240), "Sternarm 10 dick,\nDurchgang Ø 5,5")
            L(S + [0, 4.6, K.Z_FLAT + 3], (92, 230), "Distanzhülse Ø 10 x 6")
            L(S + [0, 9, 2], (92, 220.5), "Kugelknopf Stahl Ø 20, M5\n(Planfläche Ø 12 oben)")
            L(S + [0, 7.6, -6.6], (92, 208), "Kegelsitz 90°")
            L(S + [0, 3, -13], (92, 199), "Scheibenmagnet Ø 10 x 5,\nGüte SH, Spalt 0,4")
            L(S + [0, 18, st["rail_top"] + 1], (92, 187), "Wagen MGN12H")
            L(S + [0, -9, -28], (19, 205), "Sitzsäule (Drehteil, Stahl):\nKörper Ø 22, Flansch Ø 38 x 5")
            L(S + [0, -15.5, -42.5], (19, 193), "4 x M3 im Bild 20 x 20")
            L(S + [0, -30, st["rail_top"] - 4], (19, 184), "Schiene MGN12")
            s.text(22, 212 + k * (st["arm_bot"] + 18), "Arm 30 x 40 (7075)", 3.1, color="white", z=85)
    # Teile je Gelenk
    rows = [("1", "Kugelknopf Stahl ähnlich DIN 319 Form C, Ø 20, M5 (Ganter DIN 319-ST-20-M5-C), magnetisch", "Kaufteil"),
            ("1", "Zylinderschraube ISO 4762 M5 x 25 + Scheibe ISO 7089 5 (8 mm im Kugelknopf, Loctite 243)", "Normteil"),
            ("1", "Distanzhülse Ø 10 x 5,3 x 6, Stahl", "Kaufteil"),
            ("1", "Sitzsäule: Stahl (z. B. 11SMn30, brüniert), Flansch Ø 38 x 5, Körper Ø 22, Kegel 90°, Tasche Ø 10,1 x 6, Durchgang Ø 3,2", "Drehteil"),
            ("1", "Scheibenmagnet NdFeB N45SH Ø 10 x 5, axial, bis 150 °C (Brugger: 27 N auf Stahlplatte)", "Kaufteil"),
            ("4", "Zylinderschraube ISO 4762 M3 x 8 (Sitzsäule auf den Wagen MGN12H)", "Normteil")]
    y = s.table(15, 130, (10, 152, 22), rows, header=("Stück", "Teile je Gelenk", "Art"), fs=3.05, rh=3.75, align=("right", "left", "left"))
    Hh = J.get("halt", {}); pr = J.get("pruefung_40", {}).get("min", {}); ph = JH.get("pruefung_40", {}).get("min", {}); gk = J.get("geo", {}).get("40", {}); gh = JH.get("geo", {}).get("40", {})
    rows = [("Sonderteile je Gelenk", "3: Gehäuse, Haltering, Säule (dazu Kaufkugel, Feder, Sitzring)", "1: Sitzsäule"),
            ("Rückhalt", "formschlüssig (Haltering 261 N), spielfrei durch Wellfeder", "Schwerkraft + Magnet; Bett nach oben abnehmbar"),
            ("Grenze im Gelenk", "Anschlag 56,75°", "kein Anschlag (frei bis rund 90°)"),
            ("Kleinste Luft Bett ↔ Bein (27 Lagen)", " · ".join([f"{k_.replace('->', ' → ')} {c_(v_[0])}" for k_, v_ in sorted(ph.items(), key=lambda kv: kv[1][0]) if k_ != "gelenk"][:2]), " · ".join([f"{k_.replace('->', ' → ')} {c_(v_[0])}" for k_, v_ in sorted(pr.items(), key=lambda kv: kv[1][0]) if k_ != "gelenk"][:2])),
            ("Bettmitte wandert bei 40° / Hub", f"{c_(gh.get('mitte_wandert', 0))} / {c_(gh.get('hub', 0))}", f"{c_(gk.get('mitte_wandert', 0))} / {c_(gk.get('hub', 0))}"),
            ("Druckraum, Steifigkeit", "siehe v13h Blatt 2", "wie v13h (gleiche Kugellage bis auf 0,6 mm)")]
    s.table(15, y - 6, (46, 70, 68), rows, header=("", "v13h – Pfanne am Bett, Gelenk BK", "v13i – Kugel am Bett, Magnetsitz"), fs=3.05, rh=3.75, bold_first=True)
    rows = []
    for T_ in (30, 40):
        for fq in (5, 10, 20, 30):
            q = Hh.get(f"{T_}_{fq}")
            if q: rows.append((f"{T_}°", f"{fq} N", f"{c_(q['V_min'])} N", f"{c_(q['schraeg'])}°" if q["V_min"] > 0 else "hebt ab", f"{c_(q['magnet'])} N", f"{c_(q['magnet_reibung'])} N"))
    y2 = s.table(212, 130, (16, 24, 34, 36, 38, 38), rows, header=("Bett", "Querkraft Düse", "kleinste Auflagekraft", "Kraft schräg zum Sitz", "Magnet nötig (ohne Reibung)", "… mit Reibung 0,12"), fs=3.05, rh=3.75, align=("left",) + ("right",) * 5)
    sc = Hh.get("schraube", {})
    s.note(212, y2 - 2.5, ["Bett 9,3 kg + Bauteil 2 kg; Querkraft an der Düse in allen Richtungen, R 150, 100 über dem Bett. Der Kegel 90° trägt",
                           "ohne Magnet Kräfte bis 45° zur Senkrechten. Beim Drucken (bis rund 10 N) reicht die Schwerkraft allein;",
                           "der Magnet deckt Stöße ab. Die Haltekraft der Kugel Ø 20 über dem Magnet (0,4 Spalt, Stahlsitz als",
                           "Rückschluss) ist NICHT belegt – vor der Freigabe messen; Ziel ≥ 17 N (deckt 30 N bei 40°).",
                           f"Schraube M5: Querkraft {c_(sc.get('H', 0))} N am Hebel {c_(sc.get('hebel', 0))} → Biegespannung rund {c_(sc.get('spannung_MPa', 0))} MPa.",
                           "Offen: Verschleiß am Sitz (Kugel dreht unter 20 … 60 N; Sitz leicht fetten), Fangblech gegen",
                           "Ausheben, falls gewünscht."], fs=3.1, lh=3.05)
    return s
BL = {1: blatt1, 2: blatt2}
def main():
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(BL)
    for nb in nums:
        fn = os.path.join(OUT, f"v13i_blatt{nb}.pdf")
        with PdfPages(fn) as pdf:
            s = BL[nb](); s.save(pdf, os.path.join(OUT, f"v13i_blatt{nb}.png")); print("Blatt", nb, fn, flush=True)
if __name__ == "__main__":
    main()
