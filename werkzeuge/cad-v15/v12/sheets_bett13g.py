"""D5X-TC Entwurf v13g - Bett mit passiven Schienen: Spindel SEITLICH neben dem Turm (S) gegen Spindel MITTIG vor dem Turm (M = v13f); Druckraum, Hebel, Zusammenspiel Bett + Kopf.
   D5X_VAR=v12 python3 -m v12.sheets_bett13g [Blattnummern]  ->  v12/out/D5X-TC_v13g_Bett_Spindel_seitlich.pdf"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle, Polygon, Circle
from v7 import cad7 as C7
from . import frame12 as F, dwg12 as D, bett13g as E, bett13f as EM, head12 as H12
from .dwg12 import view, PM
from .norm12 import loc, box, cyl
from v5 import rend5 as R
from v5.kin5 import rot_tilt

TOT = 3; NR = "D5X-13G-E"; OUT = F.OUT; M = C7.M; RZ = C7.RZ
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Entwurf v13g  |  Bett mit passiven Schienen, Spindel seitlich", status="Entwurf v13g – Studie, CAD v12 unverändert", date="2026-12-02", **k)
def c_(v):
    if isinstance(v, (int, float)): return f"{v:.1f}".replace(".", ",") if abs(v - round(v)) > 0.04 else f"{round(v):d}"
    return str(v)
def sg(v): return ("+" if v >= 0 else "−") + c_(abs(v))
J = E.load(); JM = EM.load(); AW = J.get("auswertung", {}); AWT = J.get("auswertung" + E.TAG, {}); GEO = J.get("geo" + E.TAG, {}); G50 = J.get("geo", {})
COL = dict(Stern="#9AA3AD", Platte="#7C8590", Blech="#E2C36B", Daemmung="#E3D9A6", Heizmatte="#C65D3B", Kugelbock="#6F7780", Kugel="#F2F2F2", Hals="#4A4F57", Schraube="#4A4F57", Schulter="#8D939A", Turmschlitten="#A7B8CF", Arm="#8FB0E0",
           Schienenwagen="#4CAF7A", Schiene="#5E6670", Mutter="#D9A441", Saeule="#F0A85A", Gehaeuse="#B9C4D0", Haltering="#C99A45", Sitzring="#EADBA0", Wellfeder="#6D7C8C", Spindel="#C8CCD2",
           Turmschiene="#8D939A", Turm="#3A3D42", Boden="#DADDE1", Festlager="#55585E", DeltaWagen="#D7C4E8", Spannbock="#B7A6CC", Riemen="#2B2B2B", Fuehrungswagen="#8D939A")
def col(nm):
    for k, v in COL.items():
        if nm.startswith(k): return v
    return "#CCCCCC"
def parts(P): return [dict(name=p["name"], shape=p["shape"], col=col(p["name"]), alpha=1.0) for p in P]
def umgebung(legs="ABC", delta="", zc=F.ZC_MIN, ztop=520.0):
    """Vereinfachte Umgebung: Turmprofil, Turmschienen (Ende z -212), Bodenplatte; delta: Tuerme, an denen Delta-Wagen (tiefste Lage), Spannbock und Riemen gezeigt werden."""
    P = []
    for n in legs:
        Rt, _ = F.tower_frame(n); T = loc(Rt, F.tw(n, (0, 0, 0)))
        P.append(dict(name=f"Turm_{n}", shape=box(-40, 40, -28, 12, F.Z_FLOOR, ztop).fuse(box(-40, 40, 12, 20, -230, ztop)).moved(T)))
        for sx in (-25.0, 25.0): P.append(dict(name=f"Turmschiene_{n}{sx:.0f}", shape=box(sx - 7.5, sx + 7.5, 20, 30, F.RAIL_Z0, ztop).moved(T)))
        if n in delta:
            for s in (-1, 1):
                P.append(dict(name=f"DeltaWagen_{n}{s}", shape=H12.carriage(s).moved(loc(Rt, F.tw(n, (0, 0, zc))))))
                P.append(dict(name=f"Spannbock_{n}{s}", shape=box(min(s * 46, s * 84), max(s * 46, s * 84), -21, 22, F.Z_IDLER - 40, F.Z_IDLER + 55).moved(T)))
                P.append(dict(name=f"Riemen_{n}{s}", shape=box(s * 66 - 5, s * 66 + 5, 9.5, 11, F.Z_IDLER, ztop).fuse(box(s * 66 - 5, s * 66 + 5, -11, -9.5, F.Z_IDLER, ztop)).moved(T)))
    P.append(dict(name="Boden", shape=cyl((0, 0, F.Z_FLOOR), (0, 0, F.Z_FLOOR + F.T_BP), 430.0)))
    return P
def az_bein(i, T, hoch=True, lage=E.lage):
    best = None
    for az in range(0, 360, 2):
        z = float(lage(az, T)["S"][i, 2])
        if best is None or (z > best[0] if hoch else z < best[0]): best = (z, az)
    return best[1]
def leader(s, V):
    def L(P_, xy, txt, ha="left"):
        s.ax.annotate(txt, xy=tuple(V.p2(P_)), xytext=xy, fontsize=3.1, ha=ha, va="center", zorder=80, arrowprops=dict(arrowstyle="-|>", lw=0.25, mutation_scale=3.5, shrinkA=0.5, shrinkB=0))
    return L

# ====================================================================== Blatt 1: Variante S - Bein C in drei Lagen + Draufsicht am Turm
def blatt1():
    i = 2; n = "C"; T = E.T_DES
    s = Sheet("Spindel seitlich – Bein in drei Lagen", NR + "-01", "1 : 3,8", 1, TOT, f"Auslegung {c_(T)}°: Seitenansicht in der Ebene von Turm C (eben, Bein oben, Bein unten), Draufsicht am Turm")
    i = 2; k = 0.26; env = umgebung("C", delta="C", ztop=470.0); st = E.stack(); sd = E.SIDE[n]
    tw = lambda q: F.tw(n, q)
    for nr, (cx, az, t, txt) in enumerate(((60.5, 0.0, 0.0, "① Bett eben"), (157.5, az_bein(i, T, True), T, f"② {c_(T)}°, Bein C oben"), (254.5, az_bein(i, T, False), T, f"③ {c_(T)}°, Bein C unten"))):
        bd = E.lage(az, t); P = E.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1])); yb = 400.0 - r
        V = view(s, cx, 112, k, PM((0, 1, 0), (0, 0, 1)), (0, 250, -40), (-175, 170), (-262, 500), parts(P) + parts(env), label=txt + f" – Kugel R {c_(r)}, z {c_(zk)}" + (f", Bett {c_(bd['dz'])} hoch" if bd["dz"] > 0.5 else ""))
        L = leader(s, V)
        if nr == 0:
            L(tw((sd * 25, 40, F.ZC_MIN - 20)), (17, 236), f"Delta-Wagen in tiefster Lage (z {c_(F.ZC_MIN)});\nSpannbock / Umlenkrolle darunter (z 325 … 420)")
            L(tw((sd * E.XS, E.YS, E.Z_SPI_TOP - 2)), (17, 196), f"Spindel SFU1210 neben dem Turm,\nGewinde bis z +{c_(E.Z_SPI_TOP)} (für {c_(T)}°)")
            L(tw((sd * 30, 46, zk + st["top"] - 12)), (17, 176), "Turmschlitten: Platte 10 mit 4 x MGN15H\n(2 Reihen, 80 Abstand)")
            L(S + [0, 5, 4], (17, 158), "Kugel Ø 16 am Kugelbock neben der Platte\n(20 unter der Druckfläche, ISO 4762 M5 radial)")
            L(tw((0, yb - 12, zk + 9)), (64, 146.5), "Gehäuse BK waagerecht,\nÖffnung zur Bettmitte")
            L(tw((0, yb - 26, zk - 40)), (64, 137), "Säule 20 x 20 (Vierkant,\nZapfen BK eingeklebt)")
            L(tw((0, yb - E.OFF_W - 10, zk + st["rail_top"])), (17, 98), "Wagen MGN12H, passiv –\n30 außerhalb der Kugel")
            L(tw((0, 400 - 170, zk + st["rail_top"] - 3)), (17, 72), f"Schiene MGN12, L {c_(E.R_RAIL[1] - E.R_RAIL[0])} (R {c_(E.R_RAIL[0])} … {c_(E.R_RAIL[1])})")
            L(tw((0, 400 - 220, zk + st["arm_bot"] + 12)), (17, 65.5), "Arm 30 x 40 (7075), an der Schlittenplatte verschraubt")
            L(tw((sd * E.XS, E.YS + 10, zk + st["fl"] + 20)), (64, 58), "Mutter SFU1210 im Ansatz\nder Schlittenplatte")
            L(tw((0, 25, F.RAIL_Z0)), (64, 50), "Ende der Turm-\nschienen z −212")
        if nr == 1:
            L(tw((sd * 25, 40, zk + st["top"])), (114, 212), f"Oberkante Bettschlitten z {c_(zk + st['top'])} –\n{c_(F.ZC_MIN - 32 - zk - st['top'])} unter dem Delta-Wagen")
            L(tw((sd * E.XS, E.YS, E.Z_SPI_TOP)), (114, 122), f"Spindelende z +{c_(E.Z_SPI_TOP)} –\nhinter der Schlittenplatte")
        if nr == 2:
            L(tw((0, 400 - 200, zk + st["arm_bot"])), (238, 152), f"Arm {c_(zk + st['arm_bot'] - E.Z_FLOOR_TOP)} über der Bodenplatte")
            L(tw((sd * E.XS, E.YS + 14, zk + st["fl"])), (262, 68), "Mutterflansch 3 über\ndem Festlager FK10")
    # Draufsicht am Turm C (Bett eben)
    bd = E.lage(0.0, 0.0); P = E.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2])
    V = view(s, 356, 196, 0.42, "top", tuple(F.tw(n, (0, 60, 0))), (-118, 118), (-100, 100), parts(P) + parts(umgebung("C", ztop=300.0)), label="④ Draufsicht am Turm C, Bett eben, 1 : 2,4 (ohne Delta-Wagen)")
    L = leader(s, V)
    L(tw((sd * E.XS, E.YS, 200)), (306, 147), f"Spindel: {c_(E.XS)} neben der Turmmitte,\n{c_(E.YS)} vor der Profilfläche (R 359)")
    L(tw((-sd * 40, -8, 300)), (366, 147), "Turmprofil 80 x 40; Riemen bei\nx ±66 erst ab z 365 aufwärts")
    L(tw((0, 150, zk)), (372, 163), "Kugel R 250,\nGehäuse BK")
    L(tw((-sd * 25, 25, 300)), (372, 228), "Turmschienen\nMGNR15, x ±25")
    L(tw((0, 100, zk - 110)), (372, 185), "Schiene MGN12 auf\ndem Arm 30 x 40")
    L(tw((sd * 75, 41, zk)), (306, 228), "Schlittenplatte mit\nMutteransatz")
    rows = []
    for t in ("30", "35", "40", "45", "50"):
        q = GEO.get(t)
        if not q: continue
        rows.append((t + "°", c_(q["hub"]), c_(q["schiene_weg"]), c_(q["bett_hoch"]), c_(q["mitte_wandert"]), sg(q["spindel_oben"]), c_(q["schlitten_oben"])))
    if rows:
        y = s.table(305, 132, (12, 13, 14, 15, 13, 15, 17), rows, header=("Neigung", "Hub", "Schiene", "Bett hoch", "Mitte", "Spindel z", "Schlitten z"), fs=3.1, rh=3.9, align=("left",) + ("right",) * 6)
        s.note(305, y - 2.5, ["Hub = Weg des Turmschlittens; Schiene = Weg des Wagens;", "Mitte = Wandern der Bettmitte; Schlitten z = Oberkante", "des Bettschlittens in der höchsten Lage (Delta-Wagen ≥ 393)."], fs=3.0, lh=2.9)
    gT = GEO.get(f"{T:.0f}", {}); g5 = G50.get("50", {})
    if E.TAG:
        kT = J.get("kraft" + E.TAG, {}).get("S", {}).get("steif", {}); k5 = J.get("kraft", {}).get("S", {}).get("steif", {})
        rws = [("Schienen-Oberkante unter der Kugel", c_(E.H_R), "108"), ("Schiene MGN12, Länge", c_(E.R_RAIL[1] - E.R_RAIL[0]), "237"), ("Hub Turmschlitten", c_(gT.get("hub", 0)), c_(g5.get("hub", 0))),
               ("Spindelgewinde bis z", sg(gT.get("spindel_oben", 0)), sg(g5.get("spindel_oben", 0))), ("Bett fährt hoch", c_(gT.get("bett_hoch", 0)), c_(g5.get("bett_hoch", 0))),
               ("Bettmitte wandert", c_(gT.get("mitte_wandert", 0)), c_(g5.get("mitte_wandert", 0))), ("Reserve Gelenk BK", f"{c_(E.BK_LIM - T)}°", "6,75°"),
               ("Steifigkeit je Bein quer / senkrecht (N/mm, Abschätzung)", f"{c_(kT.get('tangential_N_mm', 0))} / {c_(kT.get('senkrecht_N_mm', 0))}", f"{c_(k5.get('tangential_N_mm', 0))} / {c_(k5.get('senkrecht_N_mm', 0))}")]
        s.table(305, 92, (61, 19, 19), rws, header=("Auslegung für", f"{c_(T)}°", "50°"), fs=3.0, rh=3.8, align=("left", "right", "right"))
    s.note(15, 283.5, ["Spindel seitlich neben dem Turm (Türme A und B zur Tür hin, Turm C weg vom Kabelschacht) statt mittig davor: der Platz vor dem Turm gehört ganz der Schiene. Die Kugel rückt von R 240 unter dem Stern auf R 250 neben die Platte,",
                     f"die Schiene reicht bis R 353 (statt 308), der Wagen sitzt 30 außerhalb der Kugel. Dadurch wandert die Bettmitte beim Kippen weniger ({c_(T)}°: {c_(gT.get('mitte_wandert', 0))} statt 65 mm), und kein Spindelende steht mehr im Arbeitsraum.",
                     f"Gezeichnet ist die Auslegung für {c_(T)}° Bettneigung (Empfehlung, Blatt 3): Schienen-Oberkante {c_(E.H_R)} unter der Kugel, Bett fährt bei {c_(T)}° um {c_(gT.get('bett_hoch', 0))} mm hoch. Auslegung für 50° (geprüft): Schiene L 237, {c_(108)} unter der Kugel, Säule 33 länger, Bett {c_(g5.get('bett_hoch', 0))} hoch."], fs=3.4, lh=3.3)
    PR = J.get(f"pruefung_{T:.0f}{E.TAG}", {}); pr = PR.get("min", {}); g = lambda k_: c_(pr[k_][0]) if k_ in pr else "–"
    um = J.get(f"umfeld_{T:.0f}{E.TAG}", J.get("umfeld_50", {}))
    s.note(15, 268, [f"Geht im vorhandenen Gehäuse: {PR.get('lagen', 27)} Lagen bei {c_(T)}° mit exakten Körpern ohne Berührung (ebenso die Auslegung für 50°) – Säule → Stern {g('Saeule->Stern')}, Haltering → Stern {g('Haltering->Stern')}, Schiene → Stern {g('Schiene->Stern')}, Arm → Stern {g('Arm->Stern')} mm.",
                     f"Gelenk BK: Bedarf = Bettneigung, Anschlag 56,75° → bei {c_(T)}° noch {c_(E.BK_LIM - T)}° Reserve (Luft Haltering → Hals {g('gelenk')} mm). Rahmen, Kammer, Schaltschrank: kein Eingriff; die Kabelschläuche zu Bett und Bettmotor (im Modell starr) werden neu gelegt.",
                     "Spindel, Mutter und Festlager liegen ganz unter dem Delta-Antrieb (Spannbock ab z 325) und neben dem Riemen – kein Eingriff in den Delta-Hub. Neu an v12: 3 Bohrungen in der Bodenplatte für die versetzten Festlager."], title="Ergebnis", fs=3.5, lh=3.4)
    return s

# ====================================================================== Blatt 2: Vergleich M - S
def blatt2():
    s = Sheet("Spindel mittig oder seitlich – Vergleich", NR + "-02", "1 : 5", 2, TOT, "Beide Varianten bei 50° (Bein C oben) in der Draufsicht; Geometrie, Kräfte, Druckraum")
    T = E.T_DES
    from . import sheets_bett13f as SF
    azm = az_bein(2, T, True, EM.lage); bdm = EM.lage(azm, T); Pm = SF.parts(EM.aufbau(bdm)) + SF.parts(SF.umgebung())
    azs = az_bein(2, T, True); bds = E.lage(azs, T); Ps = parts(E.aufbau(bds)) + parts(umgebung())
    Vm = view(s, 100, 193, 0.19, "top", (0, 0, 0), (-440, 440), (-330, 440), Pm, label=f"① M – Spindel mittig vor dem Turm (R 322), Kugel R 240 unter dem Stern; Bettmitte hier {c_(float(np.hypot(*bdm['p'][:2])))} verschoben")
    Vs = view(s, 296, 193, 0.19, "top", (0, 0, 0), (-440, 440), (-330, 440), Ps, label=f"② S – Spindel seitlich (R 359), Kugel R 250 neben der Platte; Bettmitte hier {c_(float(np.hypot(*bds['p'][:2])))} verschoben")
    for V, bd in ((Vm, bdm), (Vs, bds)):
        c = V.p2(RZ @ np.array([0.0, 0.0, 300.0])); p = V.p2(RZ @ (bd["p"] + np.array([0, 0, 300.0])))
        s.ax.plot([c[0] - 3, c[0] + 3], [c[1], c[1]], color="#C00000", lw=0.4, zorder=85); s.ax.plot([c[0], c[0]], [c[1] - 3, c[1] + 3], color="#C00000", lw=0.4, zorder=85)
        s.ax.annotate("", xy=tuple(p), xytext=tuple(c), zorder=86, arrowprops=dict(arrowstyle="-|>", lw=0.5, color="#C00000", mutation_scale=4))
    K = J.get("kraft", {}); A = AW.get("vergleich", {}); km, ks = K.get("M", {}), K.get("S", {})
    gm, gs = JM.get("kin2", {}).get("50", {}), J.get("geo", {}).get("50", {})
    f = lambda v: "–" if v is None or v < 0 else ("Mitte" if v == 0 else c_(v))
    dd = lambda key: " / ".join(f(A[key]["d"][k_]) for k_ in (0, 2, 3, 4, 5)) if key in A else "–"
    ll = lambda key: f"{c_(A[key]['liter_alle'])} / {c_(A[key]['liter_mittel'])}" if key in A else "–"
    blk = lambda key: str(A[key]["gruende"].get("Bettantrieb", 0)) if key in A else "–"
    rows = [("Spindel", "R 322, mittig vor dem Turm", "R 359, 66 seitlich neben dem Turm", "wie M"),
            ("Kugel am Bett", "R 240, 57 unter der Fläche (unter dem Sternarm)", "R 250, 20 unter der Fläche (neben der Platte)", "R 270"),
            ("Schiene MGN12 / Wagen", "L 227, R 84 … 311; Wagen unter der Kugel", f"L {c_(E.R_RAIL[1] - E.R_RAIL[0])}, R {c_(E.R_RAIL[0])} … {c_(E.R_RAIL[1])}; Wagen 30 außerhalb", "– (Strebe)"),
            ("Bettmitte wandert bei 30 / 40 / 50°", " / ".join(c_(JM.get("kin2", {}).get(t, {}).get("mitte_wandert", 0)) for t in ("30", "40", "50")), " / ".join(c_(J.get("geo", {}).get(t, {}).get("mitte_wandert", 0)) for t in ("30", "40", "50")), "28 (30°)"),
            ("Bett fährt hoch bei 30 / 40 / 50°", " / ".join(c_(JM.get("kin2", {}).get(t, {}).get("bett_angehoben_max", 0)) for t in ("30", "40", "50")), " / ".join(c_(J.get("geo", {}).get(t, {}).get("bett_hoch", 0)) for t in ("30", "40", "50")), "0"),
            ("Hub Turmschlitten / Spindelgewinde bis z (50°)", f"{c_(gm.get('hub', 0))} / {sg(gm.get('spindel_oben', 0))}", f"{c_(gs.get('hub', 0))} / {sg(gs.get('spindel_oben', 0))}", "270 / +52 (30°)"),
            ("Vom Bettantrieb gesperrte Lagen (50°, von 8160)", f"{blk('M50_50')} – Spindelende im Arbeitsraum", f"{blk('S50_50')} – Gehäuse BK neben der Platte; Spindelende ohne Einfluss", "–"),
            ("Turmschlitten", "2 x MGN15H in einer Reihe, Oberkante 2 über der Kugel", "4 x MGN15H in 2 Reihen, Oberkante 60 über der Kugel", "2 x MGN15H"),
            ("Größte Kugelkraft senkrecht / quer (50°)", f"{c_(km.get('50', {}).get('V_max', 0))} / {c_(km.get('50', {}).get('H_max', 0))} N", f"{c_(ks.get('50', {}).get('V_max', 0))} / {c_(ks.get('50', {}).get('H_max', 0))} N", "107 N (Strebe)"),
            ("Kippmoment am Turmschlitten: nicken / rollen (50°)", f"{c_(km.get('50', {}).get('M_nick_Turmschlitten_Nm', 0))} / {c_(km.get('50', {}).get('M_roll_gier_Turmschlitten_Nm', 0))} Nm", f"{c_(ks.get('50', {}).get('M_nick_Turmschlitten_Nm', 0))} / {c_(ks.get('50', {}).get('M_roll_gier_Turmschlitten_Nm', 0))} Nm", "≈ 6 Nm"),
            ("Steifigkeit je Bein senkrecht / quer (Abschätzung)", f"{c_(km.get('steif', {}).get('senkrecht_N_mm', 0))} / {c_(km.get('steif', {}).get('tangential_N_mm', 0))} N/mm", f"{c_(ks.get('steif', {}).get('senkrecht_N_mm', 0))} / {c_(ks.get('steif', {}).get('tangential_N_mm', 0))} N/mm", "nicht gerechnet"),
            ("Haltemoment an der Spindel (Steigung 10)", f"{km.get('50', {}).get('M_halte_Nm', 0):.2f} Nm".replace(".", ","), f"{ks.get('50', {}).get('M_halte_Nm', 0):.2f} Nm".replace(".", ","), "0,08 Nm"),
            ("Druckbarer Ø in jeder Richtung, 30° (Höhe 0 / 50 / 100 / 150 / 200)", dd("M50_30"), dd("S50_30"), dd("V30_30")),
            ("… 40°", dd("M50_40"), dd("S50_40"), "–"),
            ("… 50°", dd("M50_50"), dd("S50_50"), "–"),
            ("Druckraum 30 / 40 / 50° (Liter: jede Richtung / Mittel)", " · ".join(ll(f"M50_{t}") for t in (30, 40, 50)), " · ".join(ll(f"S50_{t}") for t in (30, 40, 50)), ll("V30_30") + " (30°)"),
            ("Sonderteile je Bein", "Schlittenplatte, Arm, Säule (Drehteil)", "Schlittenplatte mit Mutteransatz, Arm, Säule (Vierkant), Kugelbock (Flachstange)", "Strebe, Kugelbock")]
    s.table(15, 124, (74, 96, 106, 34), rows, header=("", "M – Spindel mittig (v13f)", "S – Spindel seitlich (v13g)", "Streben v13e"), fs=3.05, rh=3.75, bold_first=True)
    s.note(15, 49, ["Druckraum: Kopf senkrecht, Bett in 12 Richtungen geneigt, 8 mm Luft (Kapselmodell), Delta-Wagen ≥ 425, Gelenke BK ≤ 55°. Ohne Neigung: 47 Liter.",
                    "Steifigkeit: Kragarm + Kippen der Führungswagen; die Quersteifigkeit hängt vor allem am Rollen des kleinen Wagens MGN12H (Annahme 3 Nm/mrad) – mit dem breiten MGW12H etwa 3- bis 4-mal steifer.",
                    "M ließe sich mit einer zweiten Wagenreihe ebenso steif machen – der Schlitten wird dann so hoch wie bei S. S sperrt direkt über der Platte einige Randpunkte bei den drei Beinen (Gehäuse BK neben der Platte: Ø 280 statt 350 in Höhe 0), im Volumen liegt S vorn.",
                    f"Empfohlene Auslegung S für 40° (Blatt 1; Säule 33 kürzer, Schiene L 191): je Bein senkrecht / quer ≈ {c_(J.get('kraft_t40', {}).get('S', {}).get('steif', {}).get('senkrecht_N_mm', 0))} / {c_(J.get('kraft_t40', {}).get('S', {}).get('steif', {}).get('tangential_N_mm', 0))} N/mm; Druckraum wie S bei gleicher Neigung."], fs=3.2, lh=3.1)
    return s


# ====================================================================== Blatt 3: Druckraum, Hebel, Zusammenspiel Bett + Kopf
def skizze(s, x0, y0, k, T, H, titel, rho=110.0):
    """Massstaeblicher Schnitt in der Kippebene (Richtung Turm C): Bett um T von Turm C weg geneigt, Kopf um H zu Turm C hin; Duese senkrecht auf einer Kuppel R rho in der Bettmitte."""
    ax = s.ax; RC = E._rc(); bd, A2, B2, R2, top = E.bettlage("S", 180.0, T, None, E.T_DES); st = E.stack(); Rb = bd["R"]; p = bd["p"]; Rh = rot_tilt(0.0, H); a = Rh @ np.array([0, 0, 1.0]); n = Rb @ np.array([0, 0, 1.0])
    tip = p + rho * a; q = RC.pose(tuple(tip), Rh); zmax = 880.0
    P = lambda v: (x0 + k * (v[0] + 440.0), y0 + k * (min(v[2], zmax) + 290.0))
    poly = lambda pts, **kw: ax.add_patch(Polygon([P(np.asarray(v, float)) for v in pts], closed=True, **kw))
    ax.plot([x0, x0 + k * 880], [y0, y0], color="k", lw=0.5, zorder=20)
    poly([(372, 0, -290), (440, 0, -290), (440, 0, zmax), (372, 0, zmax)], fc="#3A3D42", ec="none", zorder=10)
    poly([(-234, 0, -290), (-166, 0, -290), (-166, 0, zmax), (-234, 0, zmax)], fc="#D9DBDE", ec="none", zorder=5)
    Sc = bd["S"][0] if False else bd["S"][int(np.argmax([u @ E.u3(0.0) for u in [E.u3(t_) for t_ in M.TOW_ANG]]))]; zk = float(Sc[2])
    poly([(349, 0, zk + st["arm_bot"]), (359, 0, zk + st["arm_bot"]), (359, 0, zk + st["top"]), (349, 0, zk + st["top"])], fc="#A7B8CF", ec="k", lw=0.2, zorder=12)
    poly([(E.R_RAIL[0], 0, zk + st["arm_bot"]), (353, 0, zk + st["arm_bot"]), (353, 0, zk + st["rail_top"]), (E.R_RAIL[0], 0, zk + st["rail_top"])], fc="#8FB0E0", ec="k", lw=0.2, zorder=12)
    poly([(Sc[0] + 13, 0, zk + st["rail_top"]), (Sc[0] + 33, 0, zk + st["rail_top"]), (Sc[0] + 33, 0, zk + 10), (Sc[0] + 13, 0, zk + 10)], fc="#F0A85A", ec="k", lw=0.2, zorder=13)
    ax.add_patch(Circle(P(Sc), 8 * k, fc="white", ec="k", lw=0.25, zorder=14))
    for i in range(3):
        if abs(bd["S"][i][1]) > 1.0: ax.add_patch(Circle(P(bd["S"][i]), 8 * k, fc="white", ec="0.4", lw=0.2, zorder=14))
    ex = Rb @ np.array([1.0, 0, 0])
    poly([p - 220 * ex, p + 220 * ex, p + 220 * ex - 30 * n, p - 220 * ex - 30 * n], fc="#9AA3AD", ec="k", lw=0.25, zorder=15)
    poly([p - 210 * ex, p + 210 * ex, p + 210 * ex + 1.5 * n, p - 210 * ex + 1.5 * n], fc="#E2C36B", ec="none", zorder=16)
    dome = [p + rho * (math.cos(t_) * ex + math.sin(t_) * n) for t_ in np.linspace(0, math.pi, 40)]
    poly(dome, fc="#F3C9A8", ec="#B5651D", lw=0.3, zorder=17)
    b0, b1, _, _, _, bz = M.INDX_BOX
    hd = lambda x, z: tip + Rh @ np.array([x, 0.0, z])
    poly([hd(0, 0), hd(-7, 8), hd(b0, 8), hd(b0, bz), hd(b1, bz), hd(b1, 8), hd(7, 8)], fc="#5B6570", ec="k", lw=0.25, zorder=30)
    ax.plot(*zip(P(tip - 30 * a), P(tip + 260 * a)), color="#C00000", lw=0.3, ls="-.", zorder=31)
    ax.plot(*zip(P(p), P(p + 200 * n)), color="#1F5FA8", lw=0.3, ls="-.", zorder=31)
    txt = "nicht erreichbar"
    if q is not None:
        kk = q["kk"]
        for j in range(6):
            ax.plot(*zip(P(kk["Bw"][j]), P(kk["top"][j])), color="0.25", lw=0.45, zorder=25, solid_capstyle="round")
            if kk["top"][j][2] < zmax: ax.add_patch(Rectangle((P(kk["top"][j])[0] - 2.2 * k * 10, P(kk["top"][j])[1] - 3.5 * k * 10), 4.4 * k * 10, 7 * k * 10, fc="#D7C4E8", ec="k", lw=0.2, zorder=26))
        Bw = np.array(kk["Bw"]); ax.plot(*zip(P(Bw[np.argmin(Bw[:, 0])]), P(Bw[np.argmax(Bw[:, 0])])), color="k", lw=0.9, zorder=27)
        txt = f"Wagen z {c_(round(q['zc'][0]))} … {c_(round(q['zc'][1]))}, Armwinkel bis {c_(round(q['theta']))}°"
    s.text(x0, y0 + k * (zmax + 290) + 6.5, titel, 5.2, bold=True); s.text(x0, y0 + k * (zmax + 290) + 2.6, f"Bettmitte {c_(float(np.hypot(p[0], p[1])))} verschoben, {c_(float(bd['dz']))} angehoben; {txt}", 3.2)
    s.text(P(p + 215 * n)[0], P(p + 215 * n)[1], "Bettnormale", 2.8, color="#1F5FA8", ha="center"); s.text(P(tip + 275 * a)[0], P(tip + 275 * a)[1], "Düsenachse", 2.8, color="#C00000", ha="center")
    s.text(x0 + k * 846, y0 + 3, "Turm C", 2.8, color="white", ha="center", z=40)
def blatt3():
    s = Sheet("Druckraum und Zusammenspiel Bett + Kopf", NR + "-03", "1 : 12", 3, TOT, "Relativneigung = Bettneigung + Kopfneigung; Druckraum je Aufteilung; Hebel Spindellänge und Delta-Hub")
    C = dict(AW.get("zusammenspiel", {})); C.update({k_: v_ for k_, v_ in AWT.get("zusammenspiel", {}).items() if k_.startswith("S_")} if E.TAG else {}); Bh = AW.get("hebel", {}); HN = AW.get("hoehe_noetig", {}); ax = s.ax; TM = int(E.T_DES)
    for x0, T, H in ((15, 40, 20), (106, 35, 25), (197, 25, 35)) if TM == 40 else ((15, 50, 10), (106, 35, 25), (197, 25, 35)):
        skizze(s, x0, 176, 0.085, T, H, f"60° relativ = Bett {T}° + Kopf {H}°: {c_(C.get(f'S_{T}_{H}', {}).get('liter_alle', 0))} l")
    # Matrix Variante S: Liter in jeder Richtung
    Ts = tuple(range(0, TM + 1, 10)); Hs = (0, 10, 20, 30, 35); mx, my, cw, ch = 300, 262, 19.5, 9.0
    s.text(mx - 9, my + 13.5, f"Druckraum S (Auslegung {TM}°) in Litern – in jeder Neigerichtung (klein: Mittel, Relativneigung)", 3.6, bold=True)
    s.text(mx + cw * 2.5, my + 8.5, "Kopfneigung", 3.3, ha="center"); s.text(mx - 7.5, my - ch * 3, "Bettneigung", 3.3, ha="center", rot=90)
    for jx, H in enumerate(Hs): s.text(mx + cw * (jx + 0.5), my + 3.5, f"{H}°", 3.5, bold=True, ha="center")
    for iy, T in enumerate(Ts):
        s.text(mx - 2.5, my - ch * (iy + 0.5), f"{T}°", 3.5, bold=True, ha="right")
        for jx, H in enumerate(Hs):
            q = C.get(f"S_{T}_{H}"); x, y = mx + cw * jx, my - ch * (iy + 1)
            if not q: ax.add_patch(Rectangle((x, y), cw, ch, fc="#F2F2F2", ec="0.5", lw=0.2, zorder=50)); continue
            v = q["liter_alle"] / 47.2; fc = (1.0 - 0.55 * v, 0.62 + 0.3 * v, 0.55 - 0.1 * v) if v > 0.5 else (0.97, 0.55 + 0.6 * v, 0.45 + 0.2 * v)
            ax.add_patch(Rectangle((x, y), cw, ch, fc=fc, ec="0.4", lw=0.2, zorder=50))
            s.text(x + cw / 2, y + ch * 0.62, c_(q["liter_alle"]), 4.3, bold=True, ha="center"); s.text(x + cw / 2, y + ch * 0.22, f"({c_(q['liter_mittel'])})  {T + H}°", 2.7, ha="center", color="0.2")
    # beste Aufteilung je Relativneigung
    def best(var, th, tmax):
        c = [(q["liter_alle"], q["liter_mittel"], T, H) for T in range(0, tmax + 1, 5) for H in (0, 10, 20, 25, 30, 35) for q in [C.get(f"{var}_{T}_{H}")] if q and T + H == th]
        return max(c) if c else None
    def one(var, T, H):
        q = C.get(f"{var}_{T}_{H}"); return f"{c_(q['liter_alle'])} ({c_(q['liter_mittel'])})" if q else "–"
    fb = lambda b: "–" if not b else f"{b[2]}° + {b[3]}°: {c_(b[0])} ({c_(b[1])})"
    rows = []
    for th in (20, 30, 40, 45, 50, 60, 65, 70, 75, 80):
        hn = HN.get(str(th)); rows.append((f"{th}°", one("S", th, 0) if th <= 50 else "–", one("S", 0, th) if th <= 35 else "–", fb(best("S", th, TM)), (lambda b_: one("M", b_[2], b_[3]) if b_ else "–")(best("S", th, TM)), fb(best("V", th, 30)), f"{c_(hn['min'])} … {c_(hn['max'])}" if hn else ""))
    y = s.table(15, 160, (22, 28, 28, 46, 36, 46, 34), rows, header=("Relativneigung", "S: nur Bett", "S: nur Kopf", "S: beste Aufteilung Bett + Kopf", "M bei gleicher Aufteilung", "Streben (Bett ≤ 30°): beste", "nötige Höhe über Platte"), fs=3.1, rh=3.8, bold_first=True)
    s.note(15, y - 2.5, ["Liter, die in JEDER Neigerichtung erreichbar sind (in Klammern: Mittel über die 12 Richtungen); ohne Neigung 47,2 Liter (Ø 420 x 325). 8 mm Luft, Delta-Wagen ≥ 425, Gelenke BK ≤ 55°, Armwinkel ≤ 68°.",
                         "Nötige Höhe: so hoch muss die Düsenspitze über der Bettplatte stehen, damit Kopfhülle und Gelenkplatte bei dieser Relativneigung nicht aufsetzen (beste … ungünstigste Richtung; Hüllkörper des INDX) – gilt für jede Aufteilung."], fs=3.1, lh=3.0)
    # Hebel
    rows = []
    for T in (30, 40, 50):
        for e, nm in (("x", "nur so hoch wie nötig"), ("-60", "tiefster Rand ≥ −60"), ("-30", "tiefster Rand ≥ −30"), ("0", "tiefster Rand ≥ 0")):
            q = Bh.get(f"S_{T}_0_{e}_425")
            if not q: continue
            rows.append((f"{T}°", nm, c_(q["bett_hoch"]), sg(q["spindel_oben"])) + tuple(c_(Bh[f"S_{T}_0_{e}_{zc}"]["liter_alle"]) + f" ({c_(Bh[f'S_{T}_0_{e}_{zc}']['liter_mittel'])})" for zc in (425, 400, 375, 350)) + (c_(q["schlitten_luft_min"]),))
    if rows:
        y2 = s.table(15, y - 14, (14, 36, 17, 19, 25, 25, 25, 25, 26), rows, header=("Bett", "Bett anheben", "Bett hoch", "Spindel bis z", "Wagen ≥ 425", "≥ 400", "≥ 375", "≥ 350", "Luft Schlitten"), fs=3.1, rh=3.7, bold_first=True)
        s.note(15, y2 - 2.5, ["Hebel (Variante S in der Auslegung für 50°, Kopf senkrecht): Liter in jeder Richtung (Mittel) je nach Anheberegel des Betts (= Spindellänge) und unterer Grenze der Delta-Wagen (= Umlenkrolle tiefer setzen).",
                              "Luft Schlitten = kleinster Abstand Unterkante Delta-Wagen – Oberkante Bettschlitten über alle erreichbaren Lagen (bei Wagen ≥ 425)."], fs=3.1, lh=3.0)
    q = lambda k_: C.get(k_, {}).get("liter_alle", 0)
    s.note(262, 160, ["Das Bett kippt von der Düse weg, der Kopf zur Düse hin – die Winkel addieren sich zur Relativneigung.",
                      "Das Bett hat keine Drehachse: für jede Neigerichtung am Bauteil kippen Bett und Kopf in genau dieser Richtung.",
                      f"Nur Bett: die Druckpunkte wandern seitlich und nach unten – Arme, Türme und Kammer begrenzen (40°: {c_(q('S_40_0'))} l).",
                      f"Nur Kopf: die Gelenke BK am Kopf begrenzen (Anschlag 56,75°) – 30° gehen nur in der Mitte ({c_(q('S_0_30'))} l).",
                      f"Geteilt: 40° relativ als 20° + 20° → {c_(q('S_20_20'))} l; 50° → {c_(q('S_30_20'))} l; 60° → {c_(q('S_35_25'))} l; 70° → {c_(q('S_40_30'))} l.",
                      "Regel für den Slicer: bis 40° relativ gleich teilen; darüber Kopf 20 … 25° und das Bett den Rest",
                      "(bis 40°); erst ab 70° relativ geht der Kopf auf 30 … 35°.",
                      "Nah an der Platte geht große Relativneigung nie (Spalte „nötige Höhe“) – unabhängig von der Aufteilung."], title="So spielen Bett und Kopf zusammen", fs=3.2, lh=3.25)
    s.note(262, 118, ["Delta-Wagen tiefer (Umlenkrolle bis 75 tiefer): +0,4 … +1,6 l – lohnt nicht.",
                      "Bett beim Kippen höher fahren (Spindeln 77 … 137 länger): −1 … +1,4 l – lohnt nicht.",
                      "Armwinkel 68° → 76°: höchstens +0,3 l. Spindelende: bei S ohne Einfluss.",
                      "Bett mehr als 40°: bringt erst über 75° relativ etwas (45° + 35° = 80°: 25 l), kostet aber eine",
                      "33 längere Säule, 75 statt 14 mm Höhenausgleich und die halbe Quersteifigkeit.",
                      "Was wirklich wirkt, ist die Aufteilung Bett / Kopf – und die kostet nichts.",
                      "Empfehlung: Variante S, ausgelegt für 40° Bettneigung (Blatt 1)."], title="Kleine Änderungen – was sie bringen", fs=3.2, lh=3.25)
    return s
BL = {1: blatt1, 2: blatt2, 3: blatt3}
def main():
    """Jedes Blatt als eigene PDF (Blatt 1 und 3 mit D5X_S_TMAX=40 = empfohlene Auslegung, Blatt 2 ohne = Vergleich bei 50 Grad); zusammenfuegen: pdfunite."""
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(BL)
    for nb in nums:
        fn = os.path.join(OUT, f"v13g_blatt{nb}.pdf")
        with PdfPages(fn) as pdf:
            s = BL[nb](); s.save(pdf, os.path.join(OUT, f"v13g_blatt{nb}.png")); print("Blatt", nb, fn, flush=True)
if __name__ == "__main__":
    main()
