"""D5X-TC Entwurf v13f - Bett mit passiven Radialschienen statt Streben (3-PPS): Machbarkeit im vorhandenen Gehaeuse.
   D5X_VAR=v12 python3 -m v12.sheets_bett13f [Blattnummern]  ->  v12/out/D5X-TC_v13f_Bett_Schienenvariante.pdf"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from v7 import cad7 as C7
from . import frame12 as F, dwg12 as D, bett13f as E, bed12 as B
from .dwg12 import view, PM
from .norm12 import loc, box, cyl
from v5 import rend5 as R

TOT = 2; NR = "D5X-13F-E"; OUT = F.OUT; M = C7.M; RZ = C7.RZ
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Entwurf v13f  |  Bett mit passiven Schienen (wie Multipole Archer)", status="Entwurf v13f – Machbarkeitsstudie, CAD v12 unverändert", date="2026-12-02", **k)
def c_(v):
    if isinstance(v, (int, float)): return f"{v:.1f}".replace(".", ",") if abs(v - round(v)) > 0.04 else f"{round(v):d}"
    return str(v)
J = E.load()
COL = dict(Stern="#9AA3AD", Platte="#7C8590", Blech="#E2C36B", Daemmung="#E3D9A6", Heizmatte="#C65D3B", Kugel="#F2F2F2", Hals="#4A4F57", Schulter="#8D939A", Turmschlitten="#A7B8CF", Arm="#8FB0E0",
           Schiene="#5E6670", Mutter="#D9A441", Schienenwagen="#4CAF7A", Saeule="#F0A85A", Gehaeuse="#B9C4D0", Haltering="#C99A45", Sitzring="#EADBA0", Wellfeder="#6D7C8C", Spindel="#C8CCD2",
           Turm="#3A3D42", Boden="#DADDE1", Festlager="#55585E", Turmschiene="#8D939A")
def col(nm):
    for k, v in COL.items():
        if nm.startswith(k): return v
    return "#CCCCCC"
def parts(P): return [dict(name=p["name"], shape=p["shape"], col=col(p["name"]), alpha=1.0) for p in P]
def umgebung(legs="ABC"):
    """Vereinfachte Umgebung: Turmprofil, Turmschienen (Ende z -212), Festlager, Bodenplatte."""
    P = []
    for n in legs:
        Rt, _ = F.tower_frame(n); T = loc(Rt, F.tw(n, (0, 0, 0)))
        P.append(dict(name=f"Turm_{n}", shape=box(-40, 40, -28, 12, F.Z_FLOOR, 520).fuse(box(-40, 40, 12, 20, -230, 520)).moved(T)))
        for sx in (-25.0, 25.0): P.append(dict(name=f"Turmschiene_{n}{sx:.0f}", shape=box(sx - 7.5, sx + 7.5, 20, 30, F.RAIL_Z0, 520).moved(T)))
        c = F.tw(n, (0, F.Y_SPI, 0)); P.append(dict(name=f"Festlager_{n}", shape=B.fk10().moved(loc(Rt, (c[0], c[1], B.Z_PL)))))
    P.append(dict(name="Boden", shape=cyl((0, 0, F.Z_FLOOR), (0, 0, F.Z_FLOOR + F.T_BP), 430.0)))
    return P
def az_bein(i, T, hoch=True):
    best = None
    for az in range(0, 360, 2):
        z = float(E.lage(az, T)["S"][i, 2])
        if best is None or (z > best[0] if hoch else z < best[0]): best = (z, az)
    return best[1]

# ====================================================================== Blatt 1: Bein C in drei Lagen (Seitenansicht in der Turmebene)
def blatt1():
    s = Sheet("Bett mit passiven Schienen – Bein in drei Lagen", NR + "-01", "1 : 2,8", 1, TOT, "Seitenansicht in der Ebene von Turm C: Bett eben, 50° mit Bein oben, 50° mit Bein unten")
    i = 2; n = "C"; T = E.T_DES; k = 0.36; env = umgebung("C")
    tw = lambda q: F.tw(n, q)
    for nr, (cx, az, t, txt) in enumerate(((77, 0.0, 0.0, "① Bett eben"), (211, az_bein(i, T, True), T, f"② Bett {c_(T)}°, Bein C oben"), (345, az_bein(i, T, False), T, f"③ Bett {c_(T)}°, Bein C unten"))):
        bd = E.lage(az, t); P = E.aufbau(bd, legs=(i,), bett=True); S = RZ @ bd["S"][i]; zk = float(S[2]); r = float(np.hypot(S[0], S[1]))
        V = view(s, cx, 138.5, k, PM((0, 1, 0), (0, 0, 1)), (0, 250, -40), (-175, 170), (-262, 250), parts(P) + parts(env), label=txt + f" – Kugel R {c_(r)}, z {c_(zk)}" + (f", Bett {c_(bd['dz'])} angehoben" if bd["dz"] > 0.5 else ""))
        def L(P_, xy, txt):
            s.ax.annotate(txt, xy=tuple(V.p2(P_)), xytext=xy, fontsize=3.1, ha="left", va="center", zorder=80, arrowprops=dict(arrowstyle="-|>", lw=0.25, mutation_scale=3.5, shrinkA=0.5, shrinkB=0))
        if nr == 0:
            L(tw((0, F.Y_SPI, E.Z_SPI_TOP - 2)), (40, 214), f"Spindel SFU1210 bis z +{c_(E.Z_SPI_TOP)} (für 50°;\nStreben v13e bei 30°: +52)")
            L(tw((0, 41, zk - 30)), (40, 202), "Turmschlitten auf den Turmschienen (2 x MGN15H)")
            L(S + [0, 0, 5], (16, 132.6), "Kugel Ø 16 unter dem Sternarm\n(Gewindestift M5, Schulter Ø 10)")
            L(S + [0, 0, -8], (16, 124.5), "Gehäuse + Haltering BK,\nAchse senkrecht")
            L(tw((0, 400 - r, zk - 55)), (16, 116), "Säule Ø 20 x 74 (Drehteil,\nZapfen BK eingeklebt)")
            L(tw((0, 400 - r + 14, zk + E.Z_CAR_TOP - 4)), (16, 107.5), "Wagen MGN12H, passiv")
            L(tw((0, 400 - 118, zk + E.Z_RAIL_TOP - 3)), (16, 76), "Schiene MGN12, L 224 (R 84 … 308), waagerecht radial")
            L(tw((0, 400 - 150, zk + E.Z_ARM_BOT_IN + 5)), (16, 69), "Arm 7075, innen 30 x 30, an der Spindel 30 x 12")
            L(tw((0, F.Y_SPI + 8, zk + E.Z_ARM_BOT_SP - 4)), (50, 61), "Mutter SFU1210 im Arm (Flansch unten)")
            L(tw((0, 25, F.RAIL_Z0)), (72, 53), "Ende der Turmschienen z −212")
        if nr == 1: L(tw((0, F.Y_SPI, E.Z_SPI_TOP)), (190, 224), "höchste Lage: Mutter endet 3 unter dem Spindelende")
        if nr == 2:
            L(tw((0, 400 - 200, zk + E.Z_ARM_BOT_IN)), (284, 40.2), f"Arm {c_(zk + E.Z_ARM_BOT_IN - (F.Z_FLOOR + F.T_BP))} über der Bodenplatte")
            L(tw((0, F.Y_SPI + 14, zk + E.Z_ARM_BOT_SP - 8)), (312, 84), "Mutterflansch 3 über\ndem Festlager FK10")
    s.note(15, 284, ["Prinzip wie im Video (Multipole Archer): je Turm ein angetriebener Schlitten (Spindel wie bisher), darauf eine waagerechte radiale Schiene; der Wagen mit dem Kugelgelenk gleitet frei und gleicht den",
                     "Abstand beim Kippen aus. Die Streben entfallen. Die Kugelmitte bleibt in der Ebene ihres Turms – die Bettkinematik (und der Slicer) rechnen wie bisher. Kugel R 240 statt 270, damit die Schiene vor der Spindel endet;",
                     "die Kugel hängt unter dem Sternarm (57 unter der Druckfläche), damit sich die Säule beim Kippen frei unter dem Bett bewegt. Unten reicht der Platz nicht für die volle Neigung – das Bett fährt beim Kippen selbsttätig hoch."], fs=3.4, lh=3.3)
    s.note(15, 268, ["Geht im vorhandenen Gehäuse bis 50° Bettneigung. Grenzen: Kugelgelenk BK (Anschlag 56,75°) und die Schiene, die 10 vor der Spindel enden muss.",
                     "Bedingungen: Kugel R 240 unter dem Stern; Bett fährt beim Kippen hoch (50°: 73 mm); Spindelgewinde bis z +94 (357 lang); Schiene MGN12 224 lang; Schlittenhub 318.",
                     "Preis: Bettmitte wandert 86 mm (Streben bei 30°: 28). Druckbarer Durchmesser in JEDER Neigerichtung bei 50°: 280 am Bett, 210 in 100 Höhe, 120 in 150 Höhe (Blatt 2).",
                     "Offen: Steifigkeit des Kragarms (Kugel bis 211 vor der Spindel), Kopf- und Bettneigung zugleich, Lage der Spindel (vor dem Turm sperrt sie Randpunkte am tiefen Bettrand)."], title="Ergebnis", fs=3.6, lh=3.5)
    return s

# ====================================================================== Blatt 2: Gesamtbild, Tabellen, Ergebnis
def blatt2():
    s = Sheet("Bett mit passiven Schienen – Bauraum und Ergebnis", NR + "-02", "1 : 5", 2, TOT, "Bett 50° geneigt mit allen drei Beinen; Hub, Schienenweg, erreichbarer Bereich, Prüfungen")
    T = E.T_DES; az = az_bein(2, T, True); bd = E.lage(az, T); P = parts(E.aufbau(bd)) + parts(umgebung())
    view(s, 104, 196, 0.2, R.iso(0, 30), (0, 0, 0), (-440, 440), (-330, 400), P, label=f"① Bett {c_(T)}° – Bein C (hinten) oben, Blick von vorn zwischen den Türmen A und B, 1 : 5")
    view(s, 305, 196, 0.2, "top", (0, 0, 0), (-440, 440), (-380, 380), P, label="② Draufsicht – Schienen radial, Spindeln R 322 vor den Türmen")
    kin = J.get("kin2", {}); rows = []
    for t in ("30", "35", "40", "45", "50"):
        q = kin.get(t)
        if not q: continue
        rows.append((t + "°", f"{c_(q['kugel_z'][0])} … {c_(q['kugel_z'][1])}", c_(q["hub"]), c_(q["schiene_weg"]), f"R {c_(q['schiene_innen_R'])} … {c_(q['schiene_aussen_R'])}", c_(q["bett_angehoben_max"]), c_(q["mitte_wandert"]), ("+" if q["spindel_oben"] >= 0 else "−") + c_(abs(q["spindel_oben"])), f"{c_(q['bk_reserve'])}°"))
    y = s.table(15, 116, (13, 30, 17, 19, 28, 19, 17, 19, 17), rows, header=("Neigung", "Kugel z", "Hub", "Weg Schiene", "Schiene nötig", "Bett hoch", "Mitte wandert", "Spindel bis z", "BK-Reserve"), fs=3.3, rh=4.1,
                align=("left",) + ("right",) * 8)
    s.note(15, y - 3, ["Kugel R 240, 57 unter der Druckfläche; tiefste Kugel z −147,6 (Arm 12 über der Bodenplatte, 3 zum Festlager).", "Zum Vergleich Streben v13e (30°): Hub 270, Mitte wandert 28, Spindel bis +52."], fs=3.2, lh=3.0)
    rows = []
    for t, sp in (("30", "-7"), ("40", "42"), ("45", "69"), ("50", "94")):
        a = J.get(f"raum_zc425_spi{sp}", {}).get(t); b = J.get("raum_zc425_spi0", {}).get(t)
        if not a: continue
        f = lambda v: "–" if v < 0 else ("Mitte" if v == 0 else c_(v))
        rows.append((t + "°",) + tuple(f(a["durchmesser_frei"][k]) + ("" if not b or b["durchmesser_frei"][k] == a["durchmesser_frei"][k] else f" ({f(b['durchmesser_frei'][k])})") for k in (0, 2, 3, 4, 5, 6)))
    y2 = s.table(212, 116, (13, 22, 22, 22, 22, 22, 22), rows, header=("Neigung", "Höhe 0", "50", "100", "150", "200", "250"), fs=3.3, rh=4.1, align=("left",) + ("right",) * 6)
    s.note(212, y2 - 3, ["Druckbarer Durchmesser (mm), der in JEDER Neigerichtung erreichbar ist, je Höhe über dem Bett; Kopf senkrecht,",
                         "8 mm Luft (Kapselmodell). Streben v13e bei 30°: 380 / 380 / 350 / 280 / 210 / 120. Die Spindel vor dem Turm ändert",
                         "diese Werte nicht; sie sperrt nur Randpunkte am tiefen Bettrand: 0 / 0 / 6 / 22 von 8160 Lagen (30 / 40 / 45 / 50°)."], fs=3.2, lh=3.0)
    pr = J.get("pruefung_50", {}).get("min", {}); um = J.get("umfeld_50", {}); sp = J.get("spindel", {}).get("je_hoehe", {})
    g = lambda k: c_(pr[k][0]) if k in pr else "–"
    rows = [("Kinematik", "gleiche Zwangsbedingung wie mit Streben (Kugel bleibt in der Turmebene) – Slicer / Klipper rechnen gleich", "geht"),
            ("Kugelgelenk BK, Achse senkrecht", f"Bedarf = Bettneigung; Anschlag 56,75° → bis 50° mit 6,75° Reserve", "geht bis 50°"),
            ("Bett gegen Beine (exakte Körper, 14 Lagen bei 50°)", f"Arm → Stern {g('fest->Stern')}, Haltering → Stern {g('gehaeuse->Stern')}, Säule → Stern {g('wagen->Stern')} mm", "frei"),
            ("Bett + Beine gegen Rahmen, Kammer, Schaltschrank, Kabel", f"kein Eingriff; nächste Stelle: Arm → Schutzschlauch des Bettkabels {c_(um.get('min', {}).get('Arm', [0])[0])} mm (wird neu verlegt)", "frei"),
            ("Platz unten (Bodenplatte −290, Festlager −263, Schienenende −212)", "reicht nur bis etwa 23° – darüber fährt das Bett beim Kippen hoch (30°: 22, 50°: 73 mm)", "geht mit Ausgleich"),
            ("Spindel vor dem Turm, Bett eben, Düse über Ø 420, z 0 … 500", f"Spindel bis z +130: kleinste Luft zu Armen / Kopf {c_(sp.get('130', {}).get('min', 0))} mm", "frei"),
            ("Spindel vor dem Turm, Bett geneigt", "am tiefen Bettrand taucht der Kopf unter z 0; die Gelenkplatte stößt dort ans Spindelende → Randpunkte gesperrt", "Einschränkung"),
            ("Delta-Wagen unten (Grenze 425)", "am tiefen Bettrand müsste der Wagen bis z 311 → Randpunkte gesperrt (in der Tabelle enthalten)", "Einschränkung"),
            ("Kragarm", "Kugel bis 211 mm vor der Spindel → Kippmoment bis rund 23 Nm am Turmschlitten (Überschlag; Streben: 6 Nm); Steifigkeit NICHT gerechnet", "offen")]
    s.table(15, 80, (72, 146, 26), rows, header=("Prüfpunkt", "Ergebnis", "Urteil"), fs=3.1, rh=3.9)
    return s

BL = {1: blatt1, 2: blatt2}
if __name__ == "__main__":
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(BL)
    fn = os.path.join(OUT, "D5X-TC_v13f_Bett_Schienenvariante.pdf")
    with PdfPages(fn) as pdf:
        for nb in nums:
            s = BL[nb](); s.save(pdf, os.path.join(OUT, f"v13f_blatt{nb}.png")); print("Blatt", nb, flush=True)
    print(fn)
