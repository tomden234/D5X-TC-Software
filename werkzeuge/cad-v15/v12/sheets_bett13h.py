"""D5X-TC Entwurf v13h - Bett mit passiven Schienen, Spindel seitlich, Kugelgelenk UNTER dem Bett wie im Video (Kugel auf senkrechter Saeule am Wagen, Pfanne am Stern).
   D5X_VAR=v12 python3 -m v12.sheets_bett13h [Blattnummern]  ->  v12/out/D5X-TC_v13h_Bett_Kugel_unten.pdf"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12"); os.environ.pop("D5X_S_TMAX", None)
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import bett13h as K                     # zuerst: setzt die Masse der Variante K in bett13g
from . import sheets_bett13g as SG, frame12 as F, dwg12 as D
from .dwg12 import view, PM
from .norm12 import box
G = K.G; RZ = K.RZ; c_ = SG.c_; sg = SG.sg; parts = SG.parts; umgebung = SG.umgebung; leader = SG.leader
TOT = 2; NR = "D5X-13H-E"; OUT = F.OUT
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Entwurf v13h  |  Bett mit passiven Schienen, Kugel unter dem Bett", status="Entwurf v13h – Studie, CAD v12 unverändert", date="2026-12-02", **k)
J = K.load(); JS_ = json.load(open(os.path.join(OUT, "bett13g.json")))
def az_bein(i, T, hoch=True):
    best = None
    for az in range(0, 360, 2):
        z = float(K.lage(az, T)["S"][i, 2])
        if best is None or (z > best[0] if hoch else z < best[0]): best = (z, az)
    return best[1]

# ====================================================================== Blatt 1: Bein C in drei Lagen + Draufsicht
def blatt1():
    i = 2; n = "C"; T = K.T_DES; k = 0.26; env = umgebung("C", delta="C", ztop=470.0); st = K.stack(); sd = G.SIDE[n]; tw = lambda q: F.tw(n, q)
    s = Sheet("Kugel unter dem Bett – Bein in drei Lagen", NR + "-01", "1 : 3,8", 1, TOT, f"Wie im Video: Kugel auf senkrechter Säule am Wagen, Pfanne am Stern; Spindel seitlich; Auslegung {c_(T)}°")
    for nr, (cx, az, t, txt) in enumerate(((60.5, 0.0, 0.0, "① Bett eben"), (157.5, az_bein(i, T, True), T, f"② {c_(T)}°, Bein C oben"), (254.5, az_bein(i, T, False), T, f"③ {c_(T)}°, Bein C unten"))):
        bd = K.lage(az, t); P = K.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); yb = 400.0 - r
        V = view(s, cx, 112, k, PM((0, 1, 0), (0, 0, 1)), (0, 250, -40), (-175, 170), (-262, 500), parts(P) + parts(env), label=txt + f" – Kugel R {c_(r)}, z {c_(zk)}" + (f", Bett {c_(bd['dz'])} hoch" if bd["dz"] > 0.5 else ""))
        L = leader(s, V)
        if nr == 0:
            L(tw((sd * 25, 40, F.ZC_MIN - 20)), (17, 236), f"Delta-Wagen in tiefster Lage (z {c_(F.ZC_MIN)});\nSpannbock / Umlenkrolle darunter (z 325 … 420)")
            L(tw((sd * G.XS, G.YS, K.Z_SPI_TOP - 2)), (17, 200), f"Spindel SFU1210 neben dem Turm,\nGewinde bis z +{c_(K.Z_SPI_TOP)} (für {c_(T)}°)")
            L(tw((sd * 30, 46, zk + st["top"] - 12)), (17, 184), "Turmschlitten: Platte 10 mit 4 x MGN15H\n(2 Reihen, 80 Abstand)")
            L(S + [0, 0, 8], (17, 158), "Pfanne = Gehäuse BK + Haltering unter dem\nSternarm (R 240), Öffnung nach unten")
            L(tw((0, yb, zk - 18)), (17, 126), "Kugel Ø 16 auf Schulter Ø 10 /\nSäule Ø 20, senkrecht")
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
    L(tw((0, 160, zk + 30)), (366, 147), "Sternarm bis R 252, darunter\ndie Pfanne mit der Kugel (R 240)")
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
    s.note(15, 283.5, ["Wie im Video: Die Kugel steht auf einer kurzen senkrechten Säule direkt auf dem Wagen der waagerechten Schiene; das Bett trägt die Pfanne (Gehäuse BK + Haltering, Öffnung nach unten) unter dem Sternarm.",
                       "Es gibt keinen Kugelbock neben der Platte und keine hohe Säule mehr. Spindel, Turmschlitten, Schiene und Arm bleiben wie in v13g (Spindel seitlich). Die Kugel liegt 56 unter der Druckfläche bei R 240,",
                       f"die Schienen-Oberkante nur {c_(K.H_R)} unter der Kugelmitte (v13g: 75). Preis: die Bettmitte wandert bei {c_(T)}° um {c_(J.get('geo', {}).get('40', {}).get('mitte_wandert', 0))} statt 42 mm (Vergleich auf Blatt 2)."], fs=3.4, lh=3.3)
    s.note(15, 268, [f"Geht im vorhandenen Gehäuse: {PR.get('lagen', 27)} Lagen bei {c_(T)}° mit exakten Körpern ohne Berührung – Schiene → Stern {g('Schiene->Stern')}, Arm → Stern {g('Arm->Stern')}, Wagen → Stern {g('Schienenwagen->Stern')}, Säule → Stern {g('Saeule->Stern')} mm.",
                     f"Gelenk: Bedarf = Bettneigung, Anschlag 56,75° → bei {c_(T)}° noch {c_(G.BK_LIM - T)}° Reserve (Luft Haltering → Hals / Schulter {g('gelenk')} mm). Die Pfanne bewegt sich nicht mehr gegen das Bett – nur noch der schlanke Hals.",
                     "Neu an v12: 3 Bohrungen in der Bodenplatte für die versetzten Festlager; im Stern je Arm eine Bohrung Ø 8 H7 für den Zapfen des Gehäuses (eingeklebt wie im Armrohr). " + um_txt], title="Ergebnis", fs=3.5, lh=3.4)
    return s

# ====================================================================== Blatt 2: Gelenk im Schnitt + Vergleich
def blatt2():
    i = 2; n = "C"; T = K.T_DES; k = 0.7; st = K.stack(); tw = lambda q: F.tw(n, q)
    s = Sheet("Kugel unter dem Bett – Gelenk im Schnitt, Vergleich", NR + "-02", "1 : 1,4", 2, TOT, "Schnitt in der Ebene von Turm C: eben, 40° Bein oben, 40° Bein unten; Vergleich mit v13g (Kugel neben der Platte)")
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
        bd = K.lage(az, t); P = cutp(K.aufbau(bd, legs=(i,), bett=True)); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); yb = 400.0 - r
        V = view(s, cx, 212, k, PM((0, 1, 0), (0, 0, 1)), tuple(S), (-78, 72), (-112, 62), parts(P), label=txt)
        L = leader(s, V)
        if nr == 0:
            L(S + [0, 9, 18.5], (92, 247), "Sternarm 10 dick,\nBohrung Ø 8 H7")
            L(S + [0, 7, 10], (92, 237), "Gehäuse BK, Zapfen Ø 8\nim Stern eingeklebt")
            L(S + [0, 10.5, 1], (92, 225), "Haltering CuSn8, 12°")
            L(S + [0, 2, -7], (92, 207), "Hals = Gewindestift M5")
            L(S + [0, 4, -18], (92, 198), "Schulter Ø 10")
            L(S + [0, 18, st["rail_top"] + 1], (92, 188), "Wagen MGN12H")
            L(S + [0, -5, 2], (19, 211), "Kugel Ø 16 mit M5,\nmit Lehre eingestellt")
            L(S + [0, -8, -32], (19, 198), "Säule Ø 20 mit Fuß 27 x 27\n(ein Drehteil), 4 x M3")
            L(S + [0, -30, st["rail_top"] - 4], (19, 186), "Schiene MGN12")
            s.text(22, 212 + k * (st["arm_bot"] + 18), "Arm 30 x 40 (7075)", 3.1, color="white", z=85)
    A = J.get("auswertung", {}); AS = JS_.get("auswertung_t40", {}).get("zusammenspiel", {}); gk = J.get("geo", {}).get("40", {}); gs = JS_.get("geo_t40", {}).get("40", {})
    kk_ = J.get("kraft_K", {}); ks = JS_.get("kraft_t40", {}).get("S", {}); pk = J.get("pruefung_40", {}).get("min", {}); ps = JS_.get("pruefung_40_t40", {}).get("min", {})
    f = lambda v: "–" if v is None or v < 0 else ("Mitte" if v == 0 else c_(v))
    dk = lambda key: " / ".join(f(A[key]["d"][j]) for j in (0, 2, 3, 4, 5)) if key in A else "–"
    ds = lambda key: " / ".join(f(AS[key]["d"][j]) for j in (0, 2, 3, 4, 5)) if key in AS else "–"
    lk = lambda key: f"{c_(A[key]['liter_alle'])} ({c_(A[key]['liter_mittel'])})" if key in A else "–"
    ls = lambda key: f"{c_(AS[key]['liter_alle'])} ({c_(AS[key]['liter_mittel'])})" if key in AS else "–"
    bl = lambda d, key: str(d[key]["gruende"].get("Bettantrieb", 0)) if key in d else "–"
    rows = [("Kugel", "R 250 neben der Platte, 20 unter der Fläche, am Kugelbock; Gehäuse waagerecht auf der Säule", "R 240 unter dem Sternarm, 56 unter der Fläche, auf der Säule; Pfanne am Stern, Öffnung unten"),
            ("Schienen-Oberkante unter der Kugel / Säule", "75 / Vierkant 20 x 20, 80 hoch, Wagen 30 außerhalb der Kugel", f"{c_(K.H_R)} / Drehteil Ø 20 / Ø 10, 34 hoch, Wagen direkt unter der Kugel"),
            ("Schiene MGN12", "L 191 (R 162 … 353)", f"L {c_(K.R_RAIL[1] - K.R_RAIL[0])} (R {c_(K.R_RAIL[0])} … {c_(K.R_RAIL[1])})"),
            ("Bettmitte wandert bei 40°", c_(gs.get("mitte_wandert", 0)), c_(gk.get("mitte_wandert", 0))),
            ("Bett fährt hoch / Hub / Spindel bis z", f"{c_(gs.get('bett_hoch', 0))} / {c_(gs.get('hub', 0))} / {sg(gs.get('spindel_oben', 0))}", f"{c_(gk.get('bett_hoch', 0))} / {c_(gk.get('hub', 0))} / {sg(gk.get('spindel_oben', 0))}"),
            ("Kleinste Luft Bett ↔ Bein (27 Lagen, exakte Körper)", f"Haltering → Stern {c_(ps.get('Haltering->Stern', [0])[0])}", " · ".join([f"{k_.replace('->', ' → ')} {c_(v_[0])}" for k_, v_ in sorted(pk.items(), key=lambda kv: kv[1][0]) if k_ != "gelenk"][:2])),
            ("Steifigkeit je Bein quer / senkrecht (Abschätzung)", f"{c_(ks.get('steif', {}).get('tangential_N_mm', 0))} / {c_(ks.get('steif', {}).get('senkrecht_N_mm', 0))} N/mm", f"{c_(kk_.get('steif', {}).get('tangential_N_mm', 0))} / {c_(kk_.get('steif', {}).get('senkrecht_N_mm', 0))} N/mm"),
            ("Druckbarer Ø in jeder Richtung, Bett 30°, Kopf senkrecht (Höhe 0 / 50 / 100 / 150 / 200)", ds("S_30_0"), dk("30_0")),
            ("Vom Bettantrieb gesperrte Lagen, Bett 30° / 40° (von 8160)", f"{bl(AS, 'S_30_0')} / {bl(AS, 'S_40_0')}", f"{bl(A, '30_0')} / {bl(A, '40_0')}"),
            ("Druckraum nur Bett 30° / 40° (Liter in jeder Richtung, Mittel)", f"{ls('S_30_0')} / {ls('S_40_0')}", f"{lk('30_0')} / {lk('40_0')}"),
            ("Druckraum 40° relativ = 20° + 20°", ls("S_20_20"), lk("20_20")),
            ("Druckraum 50° relativ = 30° + 20°", ls("S_30_20"), lk("30_20")),
            ("Druckraum 60° relativ = 35° + 25°", ls("S_35_25"), lk("35_25")),
            ("Druckraum 70° relativ = 40° + 30°", ls("S_40_30"), lk("40_30")),
            ("Sonderteile je Bein", "Schlittenplatte, Arm, Säule (Vierkant), Kugelbock", "Schlittenplatte, Arm, Säule (Drehteil)")]
    s.table(15, 128, (92, 128, 128), rows, header=("", "v13g – Kugel neben der Platte (Auslegung 40°)", "v13h – Kugel unter dem Bett wie im Video (Auslegung 40°)"), fs=3.05, rh=3.75, bold_first=True)
    s.note(15, 60, ["Druckraum: Kapselmodell mit 8 mm Luft, 12 Neigerichtungen, Delta-Wagen ≥ 425, Gelenke BK ≤ 55°; ohne Neigung 47,2 Liter. Steifigkeit: Kragarm + Kippen der Führungswagen, Rollen des Wagens MGN12H mit 3 Nm/mrad angenommen.",
                    "Die Pfanne kann auch auf der Säule sitzen und die Kugel am Bett hängen (so war v13f gezeichnet) – die Kinematik ist dieselbe. Öffnung nach unten ist gewählt, damit nichts in die Pfanne fällt."], fs=3.2, lh=3.1)
    return s
BL = {1: blatt1, 2: blatt2}
def main():
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(BL)
    for nb in nums:
        fn = os.path.join(OUT, f"v13h_blatt{nb}.pdf")
        with PdfPages(fn) as pdf:
            s = BL[nb](); s.save(pdf, os.path.join(OUT, f"v13h_blatt{nb}.png")); print("Blatt", nb, fn, flush=True)
if __name__ == "__main__":
    main()
