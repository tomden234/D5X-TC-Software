"""D5X-TC v12 - Gelenke im Detail (Studie, vor der Aenderung am CAD): Option B und C genau, Gesamtansicht am Kopf (CFK-Sandwich dick / duenn, Traeger PPA-CF) und am Wagen,
Pruefung der Bewegung, Bettgelenke, Riemen 1,5 mm.   D5X_VAR=v12 python3 -m v12.sheets_gelenk12 [Blatt ...]  ->  v12/out/D5X-TC_v12_Gelenke_Detail.pdf"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from .dwg12 import Sheet as _Sheet, view, PM
from . import sheets_kraft12 as S, gelenk3d12 as G
from .sheets_kraft12 import tr, poly, both, circ, line, lead, tube, axisline, c, ALU, STEEL, BRONZE, PEEK, RED
from .norm12 import loc
O = S.O; K = json.load(open(os.path.join(O, "kraft12.json"))); G3 = json.load(open(os.path.join(O, "gelenk3d12.json"))); FE = json.load(open(os.path.join(O, "kopf_fe12.json")))
TOT = 5; NR = "D5X-12-GD"; W = K["winkel"]; thE, thC = max(W["kopf_max"]), max(W["wagen_max"])
def Sheet(title, no, scale, sub=""): return _Sheet(title, f"{NR}-{no:02d}", scale, no, TOT, sub, line="D5X-TC v12  |  Gelenke im Detail – Option B und C", status="Studie – keine Änderung am CAD-Stand v12", date="2026-12-01")
ISO = PM((0.7071, -0.7071, 0.0), (0.4082, 0.4082, 0.8165)); ISO2 = PM((0.7071, 0.7071, 0.0), (-0.4082, 0.4082, 0.8165)); FRONT = PM((1.0, 0, 0), (0, 0, 1.0)); SIDE = PM((0, 1.0, 0), (0, 0, 1.0)); TOP = PM((1.0, 0, 0), (0, 1.0, 0))
def P(lst, R=None, t=(0, 0, 0)): return [dict(name=n, shape=sh.moved(loc(np.eye(3) if R is None else R, t)), col=col, alpha=1.0) for n, sh, col in lst]

# ================================================================ Blatt 1: Option B genau
def secB(s, org, k, th, var, ptilt=0.0, ptop=10.0):
    p = G.BVAR[var]; Rb, rn, e, gam, rsh = p["Rb"], p["rn"], p["e"], p["gam"], p["rsh"]; g = math.radians(gam); zc = -Rb * math.sin(g); ro, rh, zt = Rb + 3.0, Rb + 1.8, Rb * 0.55
    S.stud(s, org, k, Rb, rn, e, rsh, plate_w=16.0, boss=2 * rsh + 1.2, ptilt=ptilt, ptop=ptop)
    ring = S.arc(Rb, 90 + gam, 90, 6) + [(Rb + 0.15, 1.0), (rh, 1.0), (rh, 4.5), (ro, 4.5), (ro, -0.6), (Rb * math.cos(g) + 1.2, zc - G.LIP), (Rb * math.cos(g) + 0.3, zc - G.LIP)]
    both(s, ring, org, k, th, fc=BRONZE, hatch="\\\\\\\\", z=16)
    both(s, S.arc(Rb, 22, 58, 8) + [(Rb + 0.1, Rb * math.cos(math.radians(58))), (Rb + 0.1, zt + 3.2), (Rb * math.sin(math.radians(22)), zt + 3.2)], org, k, th, fc=PEEK, hatch="....", z=15)
    both(s, [(1.5, zt + 3.2), (Rb + 0.1, zt + 3.2), (Rb + 0.1, zt + 4.0), (1.5, zt + 4.0)], org, k, th, fc="#6D7C8C", z=15)
    hs = [(-(Rb + 0.15), 1.0), (-rh, 1.0), (-rh, zt + 9.0), (-4, zt + 9.0), (-4, zt + 21), (4, zt + 21), (4, zt + 9.0), (rh, zt + 9.0), (rh, 1.0), (Rb + 0.15, 1.0), (Rb + 0.15, zt + 4.0), (-(Rb + 0.15), zt + 4.0)]
    poly(s, hs, org, k, th, fc=ALU, hatch="////", z=14); tube(s, org, k, th, zt + 9.0, zt + 17); axisline(s, org, k, th, -5, zt + 21); axisline(s, org, k, 0, -e - 12, Rb + 5)
    return zt, ro, rh
def blatt1(pdf):
    s = Sheet("Option B – geschlossenes Kugelgelenk", 1, "3 : 1", "Nach der 3D-Prüfung überarbeitet: schlanker Hals, Schulter tiefer, kurze Haltelippe")
    A = G3["anschlag"]; k = 3.0; s.text(15, 279, "Option B im Schnitt – Kopfgelenk mit dünner Platte (Kugel 16) und mit dicker Platte (Kugel 12,7)", 7.5, bold=True)
    o1 = (58, 186); zt, ro, rh = secB(s, o1, k, 0, "B16", 30.0, 13.0); s.text(18, 271, "① Kopf: Kugel Ø 16, dünne Platte (Oberseite 13 unter der Kugelmitte), gerade", 5.0, bold=True); s.text(18, 266, "Bolzen 30° schräg im Alu-Hartpunkt des Sandwichs (M5)", 3.9)
    lead(s, tr([(ro, 2.0)], o1, k)[0], (o1[0] + 40, o1[1] + 14), "Haltering Bronze Ø 22,\nM20 x 0,75 auf dem Gehäuse", fs=3.5); lead(s, tr([(6.0, 6.2)], o1, k)[0], (o1[0] + 40, o1[1] + 30), "Sitzring PEEK / iglidur", fs=3.5)
    lead(s, tr([(5.0, zt + 3.6)], o1, k)[0], (o1[0] + 40, o1[1] + 42), "Wellfeder 5 … 10 N", fs=3.5); lead(s, tr([(-rh, 9)], o1, k)[0], (o1[0] - 44, o1[1] + 44), "Gehäuse Alu Ø 19,6;\nZapfen Ø 8 x 12\nins CFK-Rohr", fs=3.5)
    lead(s, tr([(-2.0, -9.0)], o1, k)[0], (o1[0] - 44, o1[1] - 20), "Hals Ø 4,\nSchulter Ø 10,\n13 unter der\nKugelmitte", fs=3.5); lead(s, tr([(-7.9, -1.5)], o1, k)[0], (o1[0] - 44, o1[1] + 6), "Halterand 15°\nhinter dem Äquator,\nLippe 0,8", fs=3.5)
    o2 = (176, 186); secB(s, o2, k, thE, "B16", 30.0, 13.0); s.text(134, 271, f"② wie ①, {c(thE)}° zur Platte hin geschwenkt", 5.0, bold=True)
    s.text(134, 266, f"Anschlag bei {c(A['B16']['anschlag_grad'])}° (Haltering am Hals) → Reserve {c(A['B16']['anschlag_grad'] - thE)}°; Platte ≥ {c(G3['Kopf B Kugel 16, Platte duenn (7, Oberseite 13 unter der Gelenkebene)']['kleinster_abstand_platte_mm'])} mm frei", 3.9)
    o3 = (292, 186); secB(s, o3, k, thE, "B127", 30.0, 10.0); s.text(248, 271, f"③ Kopf: Kugel 12,7, Hals Ø 3,5, dicke Platte (Oberseite 10), {c(thE)}°", 5.0, bold=True)
    s.text(248, 266, f"Anschlag bei {c(A['B127']['anschlag_grad'])}° → Reserve {c(A['B127']['anschlag_grad'] - thE)}°; Platte ≥ {c(G3['Kopf B Kugel 12,7, Platte dick (10, Oberseite 10)']['kleinster_abstand_platte_mm'])} mm frei", 3.9)
    # 3D-Ansicht des Gelenks
    B = G.B_parts("B16", 10.0); t = math.radians(30.0); u = np.array([math.sin(t), 0, math.cos(t)])
    view(s, 376, 200, 1.5, ISO, (0, 0, 4), 18, (-24, 30), P(B["fix"]) + P(B["mov"], G.fz(u, (0, 1.0, 0))), label="④ Kugel 16, 1,5 : 1")
    def F(R, gam, p=30.0): return math.pi * R ** 2 * math.sin(math.radians(gam)) ** 2 * p
    def Fh(rn, lev, th): return 400.0 * math.pi * (2 * rn) ** 3 / 32 / (math.sin(math.radians(th)) * lev)
    rows = [("Kugel / Hals / Schulter unter Kugelmitte", "Ø 16 / Ø 4 / 13", "Ø 12,7 / Ø 3,5 / 11", "Ø 12,7 / Ø 6 / 9 (Bolzen v12)", "Ø 16 / Ø 4 / 13"), ("Halterand hinter dem Äquator", "15°", "12°", "15°", "22°"),
            ("nötiger Schwenkwinkel (alle 5677 Lagen)", f"{c(thE)}°", f"{c(thE)}°", f"{c(thC)}°", f"{c(thC)}°"),
            ("Anschlagwinkel aus dem 3D-Modell", f"{c(A['B16']['anschlag_grad'])}°", f"{c(A['B127']['anschlag_grad'])}°", f"{c(A['B127W']['anschlag_grad'])}°", f"{c(A['B16W']['anschlag_grad'])}°"),
            ("Reserve", f"{c(A['B16']['anschlag_grad'] - thE)}°", f"{c(A['B127']['anschlag_grad'] - thE)}°", f"{c(A['B127W']['anschlag_grad'] - thC)}°", f"{c(A['B16W']['anschlag_grad'] - thC)}°"),
            ("Tragkraft Halterand (30 N/mm²) / Hals (400 N/mm²)", f"{F(8, 15):.0f} N / {Fh(2.0, 11.0, thE):.0f} N", f"{F(6.35, 12):.0f} N / {Fh(1.75, 9.0, thE):.0f} N", f"{F(6.35, 15):.0f} N / {Fh(3.0, 9.0, thC):.0f} N", f"{F(8, 22):.0f} N / {Fh(2.0, 11.0, thC):.0f} N"),
            ("gegen dicke Platte (Oberseite 10)", f"stößt an ({G3['Kopf B Kugel 16, Platte dick (10, Oberseite 10)']['gegen_platte']} von 332 Lagen)", f"frei, ≥ {c(G3['Kopf B Kugel 12,7, Platte dick (10, Oberseite 10)']['kleinster_abstand_platte_mm'])} mm", "–", "–"),
            ("gegen dünne / tiefer gesetzte Platte (Oberseite 13)", f"frei, ≥ {c(G3['Kopf B Kugel 16, Platte duenn (7, Oberseite 13 unter der Gelenkebene)']['kleinster_abstand_platte_mm'])} mm", f"frei, ≥ {c(G3['Kopf B Kugel 12,7, Platte duenn (7, Oberseite 13)']['kleinster_abstand_platte_mm'])} mm", "–", "–"),
            ("gegen den Wagen", "–", "–", f"frei, ≥ {c(G3['Wagen B Kugel 12,7 (Bolzen v12)']['kleinster_abstand_wagen_mm'])} mm", f"frei, ≥ {c(G3['Wagen B Kugel 16']['kleinster_abstand_wagen_mm'])} mm (knapp)")]
    s.text(15, 108, "Werte aus dem 3D-Modell (Durchdringungsprüfung der Körper in den äußersten Lagen)", 4.6, bold=True)
    s.table(15, 104, (70, 44, 44, 46, 40), rows, header=("", "Kopf: Kugel 16", "Kopf: Kugel 12,7", "Wagen: Kugel 12,7", "Wagen: Kugel 16"), fs=3.6, rh=4.5)
    s.note(264, 106, ["Geändert gegenüber dem ersten Entwurf: die Prüfung am 3D-Körper zeigte, dass", "die Nase des Halterings zuerst an der Bolzenschulter anschlägt. Deshalb:", "Schulter 2 mm tiefer, Hals schlanker (Ø 4 statt Ø 5), Haltelippe nur 0,8 mm.",
                      "", "Kugel 16 braucht die dünne oder tiefer gesetzte Platte (Oberseite 13 unter", "der Gelenkebene) – mit der dicken Platte stößt der Haltering an.", "Kugel 12,7 passt auf die dicke Platte, hat aber nur 0,7 mm Luft und trägt",
                      "weniger (Halterand 12°).", "", "Stückliste je Gelenk: Kugelbolzen (Sonderdrehteil, gehärtet), Gehäuse Alu,", "Haltering CuSn8, Sitzring PEEK, Wellfeder, Gewindestift M3 zum Sichern."], fs=3.7, lh=3.6)
    s.save(pdf, os.path.join(O, "gd_blatt1.png"))

# ================================================================ Blatt 2: Option C genau
def C_single(al=0.0, be=0.0, Lt=12.0):
    Cp = G.C_parts(Lt); u = np.array([math.sin(math.radians(be)), math.cos(math.radians(be)) * math.sin(math.radians(al)), math.cos(math.radians(be)) * math.cos(math.radians(al))])
    Rb, Rc, Rf, a_, b_ = G.C_frames(np.array([0, 0, 1.0]), np.array([1.0, 0, 0]), u); return P(Cp["base"], Rb) + P(Cp["cross"], Rc) + P(Cp["fork"], Rf)
def blatt2(pdf):
    s = Sheet("Option C – Kreuzgelenk mit Kugellagern", 2, "2 : 1", "4 x MR74 (4 x 7 x 2,5) in zwei gekreuzten Achsen, Drehlager 2 x MR105 im Arm; Fuß mit M5")
    A = G3["anschlag"]["C"]; Cc = K["C_kreuzgelenk"]; k = 2.0; s.text(15, 279, "Option C in drei Ansichten (Grundstellung) und voll geschwenkt", 7.5, bold=True)
    V = view(s, 50, 190, k, FRONT, (0, 0, 8), 14, (-31, 38), C_single(), label="① Blick längs Achse 1")
    lead(s, V.p2((8.7, 0, 0)), (80, 182), "Achse 2 (fest), Stift Ø 4,\n2 x MR74 in der Grundgabel", fs=3.5); lead(s, V.p2((7.5, 0, -8)), (80, 160), "Grundgabel Alu, 18 x 8,4,\nGelenkmitte 13 über der Anlage", fs=3.5)
    lead(s, V.p2((0, 0, -18)), (80, 138), "Gewinde M5 + Passstift Ø 3\n(Richtung der Achse 2)", fs=3.5); lead(s, V.p2((0, 0, 0)), (16, 200), "Kreuz Stahl\n11 x 8 x 7", fs=3.5, ha="left")
    V = view(s, 148, 190, k, SIDE, (0, 0, 8), 14, (-31, 38), C_single(), label="② Blick längs Achse 2")
    lead(s, V.p2((0, 7.2, 0)), (174, 182), "Achse 1 (am Arm),\n2 x MR74 in der Armgabel", fs=3.5); lead(s, V.p2((0, 6.0, 23)), (174, 228), "Drehlager 2 x MR105\n(5 x 10 x 4), Gehäuse Ø 12,4", fs=3.5)
    lead(s, V.p2((0, 5.0, 36)), (174, 252), "Zapfen Ø 8 ins CFK-Rohr", fs=3.5); lead(s, V.p2((0, 7.5, 15.5)), (174, 206), "Armgabel Alu, außen 15 breit,\nBrücke 14 über der Gelenkmitte", fs=3.5)
    view(s, 236, 150, k, TOP, (0, 0, 0), 13, 11, C_single(Lt=2.0), label="③ Draufsicht")
    view(s, 296, 190, k, ISO, (0, 0, 8), 18, (-30, 38), C_single(), label="④ Grundstellung")
    view(s, 366, 190, k, ISO, (0, 0, 8), 22, (-30, 38), C_single(51.0, 46.0), label="⑤ α 51°, β 46°")
    aE = max(max(abs(x) for x in r["alpha"]) for r in Cc["kopf"]); bE = max(r["beta_max"] for r in Cc["kopf"]); aC = max(max(abs(x) for x in r["alpha"]) for r in Cc["wagen"]); bC = max(r["beta_max"] for r in Cc["wagen"])
    rows = [("Winkel um Achse 2 (α): nötig Kopf / Wagen", f"±{c(aE)}° / ±{c(aC)}°", f"Anschlag {c(A['alpha_anschlag_bei_beta_46'])}° (bei β 46°)", f"Reserve {c(A['alpha_anschlag_bei_beta_46'] - aE)}°"),
            ("Winkel um Achse 1 (β): nötig Kopf / Wagen", f"±{c(bE)}° / ±{c(bC)}°", f"Anschlag {c(A['beta_anschlag_bei_alpha_51'])}° (bei α 51°)", f"Reserve {c(A['beta_anschlag_bei_alpha_51'] - bE)}°"),
            ("gegen dicke Platte (Oberseite 10)", f"frei, ≥ {c(G3['Kopf C Kreuzgelenk, Platte dick (10, Oberseite 10)']['kleinster_abstand_platte_mm'])} mm", "332 Lagen geprüft", ""),
            ("gegen dünne Platte (Oberseite 13)", f"frei, ≥ {c(G3['Kopf C Kreuzgelenk, Platte duenn (7, Oberseite 13)']['kleinster_abstand_platte_mm'])} mm", "332 Lagen geprüft", ""),
            ("gegen den Wagen (Bolzenauge wird Gabelfuß)", f"frei, ≥ {c(G3['Wagen C Kreuzgelenk']['kleinster_abstand_wagen_mm'])} mm", "86 Lagen geprüft", ""),
            ("Tragkraft", "ca. 100 N", "2 Lager MR74 je Achse, statische Tragzahl ca. 100 N je Lager (Richtwert – am Katalog prüfen), Sicherheit 2", ""),
            ("Länge Gelenkmitte bis Rohranfang", "30,5 mm", "Armrohr wird je Ende 14,5 kürzer als heute", "")]
    s.text(15, 112, "Werte aus dem 3D-Modell", 4.6, bold=True); s.table(15, 108, (74, 40, 104, 30), rows, header=("", "Wert", "Bemerkung", ""), fs=3.6, rh=4.5)
    s.note(272, 112, ["Erster Entwurf (Lager MR84) war zu breit: die Armgabel lief beim Schwenken", "um Achse 2 in den Gabelfuß. Jetzt Lager MR74, Gelenkmitte 13 über der", "Anlage, Stiele der Grundgabel schmal, Brücke der Armgabel höher.",
                      "", "Die feste Achse 2 muss je Gelenk in einer bestimmten Richtung stehen", "(Werte in kraft12.json) – dafür der Passstift im Fuß.", "", "Spielfrei: Lagerpaare mit Passscheiben anstellen. Reibung fast null.",
                      "Stückliste je Gelenk: Grundgabel, Kreuz, Armgabel, 2 Stifte Ø 4,", "4 x MR74, 2 x MR105 (nur an einem Armende), Armzapfen, Sicherungsringe."], fs=3.7, lh=3.6)
    s.save(pdf, os.path.join(O, "gd_blatt2.png"))

# ================================================================ Blatt 3: Gesamtansicht Kopf
def blatt3(pdf):
    s = Sheet("Gesamtansicht Kopf mit Option B und C", 3, "1 : 2,5 / 1 : 1", "CFK-Sandwich mit Alu-Hartpunkten, Träger PPA-CF, INDX; Arme als Stummel, Grundstellung")
    s.text(15, 279, "Kopf mit sechs Gelenken – Option B (dünne / dicke Platte) und Option C", 7.5, bold=True); ref = (48.0, 0.0, 150.0); k = 0.4
    f1 = FE["wand8d | Platte: CFK-Sandwich 7 (2 x 1 mm CFK, Kern 5) - Ersatzwerte | Traeger: PPA-CF / PPS-CF FDM (E 8 GPa)"]["f_Hz"][0]; f0 = FE["wand8 | Platte: CFK-Sandwich 10 (2 x 1 mm CFK, Kern 8) - Ersatzwerte | Traeger: PPA-CF / PPS-CF FDM (E 8 GPa)"]["f_Hz"][0]
    view(s, 76, 196, k, ISO, ref, 160, 150, G.head_parts("B16", 7.0, 3.0), label="① Option B, Kugel 16, dünne Platte (Sandwich 7, Oberseite 13 unter der Gelenkebene)")
    view(s, 208, 196, k, ISO, ref, 160, 150, G.head_parts("B127", 10.0, 0.0), label="② Option B, Kugel 12,7, dicke Platte (Sandwich 10)")
    view(s, 340, 196, k, ISO, ref, 160, 150, G.head_parts("C", 10.0, 0.0), label="③ Option C, dicke Platte (Sandwich 10)")
    s.text(22, 126, f"Eigenfrequenz Kopf {f1:.0f} Hz; Platte + Träger ca. 0,30 kg", 4.0); s.text(154, 126, f"Eigenfrequenz Kopf {f0:.0f} Hz; Platte + Träger ca. 0,31 kg", 4.0); s.text(286, 126, f"Eigenfrequenz Kopf {f0:.0f} Hz", 4.0)
    rj = (-28.8, 0.0, 190.0); kk = 1.0
    view(s, 66, 78, kk, ISO2, rj, 50, 40, G.head_parts("B16", 7.0, 3.0, Lt=40.0, indx=False, only=(1, 2)), label="④ Gelenkpaar A2 / B1, Option B Kugel 16, 1 : 1")
    view(s, 186, 78, kk, ISO2, rj, 50, 40, G.head_parts("C", 10.0, 0.0, Lt=30.0, indx=False, only=(1, 2)), label="⑤ Gelenkpaar A2 / B1, Option C, 1 : 1")
    N = K["nachbar_kopf"]
    s.note(262, 112, ["Die Kopfbolzen stehen 20 … 31° schräg zur Platte (Richtung der mittleren Armlage).", "Bei Option B sitzt die Bolzenschulter im Hartpunkt, bei Option C ist die Grundgabel", "in den Hartpunkt eingelassen.", "",
                      f"Kleinster Abstand zwischen Nachbargelenken über alle Lagen:", f"  B Kugel 16: {c(N['B Kugel 16 (Gehaeuse D 22)']['gelenk_gelenk'])} mm,  B Kugel 12,7: {c(N['B Kugel 12,7 / Hals 4 (D 19)']['gelenk_gelenk'])} mm,  C: {c(N['C Kreuzgelenk (Gabel + Drehlager)']['gelenk_gelenk'])} mm",
                      "", "Dünne Platte: Sandwich 7 statt 10 – Unterseite und Träger bleiben, Oberseite 3 tiefer.", f"Kostet {f0 - f1:.0f} Hz Eigenfrequenz. Gleichwertig: Sandwich 10 behalten und samt Träger", "3 mm tiefer setzen (Träger 3 mm kürzer) – dann bleibt die Steifigkeit der dicken Platte."], fs=3.8, lh=3.7)
    s.save(pdf, os.path.join(O, "gd_blatt3.png"))

# ================================================================ Blatt 4: Gesamtansicht Turm / Wagen
def blatt4(pdf):
    s = Sheet("Gesamtansicht Wagen (Turm) mit Option B und C", 4, "1 : 1,25", "Wagen v12 mit MGN15H; Gelenk am schrägen Bolzensitz (30°), Arm in Mittellage und voll geschwenkt")
    s.text(15, 279, "Wagen am Turm – Option B (Bolzen v12 bleibt) und Option C (Gabelfuß statt Bolzen)", 7.5, bold=True); ref = (30.0, 70.0, 0.0); k = 0.8
    view(s, 58, 196, k, ISO, ref, 48, (-78, 50), G.carriage_parts("B127W", 1, 0.0), label="① Option B, Arm in Mittellage")
    view(s, 156, 196, k, SIDE, (0, 80.0, 0.0), (-52, 60), (-78, 50), G.carriage_parts("B127W", 1, thC, 90.0), label=f"② Option B, {c(thC)}° geschwenkt (Seitenansicht)")
    view(s, 258, 196, k, ISO, ref, 48, (-78, 50), G.carriage_parts("C", 1, 0.0), label="③ Option C, Arm in Mittellage")
    view(s, 356, 196, k, SIDE, (0, 80.0, 0.0), (-52, 60), (-78, 50), G.carriage_parts("C", 1, thC, 90.0), label=f"④ Option C, {c(thC)}° geschwenkt (Seitenansicht)")
    A = G3["anschlag"]
    rows = [("Option B, Kugel 12,7 (Bolzen v12, Hals Ø 6), Halterand 15°", f"{c(thC)}°", f"{c(A['B127W']['anschlag_grad'])}°", f"{c(A['B127W']['anschlag_grad'] - thC)}°", f"≥ {c(G3['Wagen B Kugel 12,7 (Bolzen v12)']['kleinster_abstand_wagen_mm'])} mm", "Wagen bleibt unverändert, nur die Pfanne wird ersetzt"),
            ("Option B, Kugel 16 (Hals Ø 4), Halterand 22°", f"{c(thC)}°", f"{c(A['B16W']['anschlag_grad'])}°", f"{c(A['B16W']['anschlag_grad'] - thC)}°", f"≥ {c(G3['Wagen B Kugel 16']['kleinster_abstand_wagen_mm'])} mm", "gleiche Kugel wie am Kopf, aber knapp am Ausleger – Auge 2 mm länger"),
            ("Option C, Kreuzgelenk", "±37,3° / ±29,1°", f"{c(A['C']['alpha_anschlag_bei_beta_46'])}° / {c(A['C']['beta_anschlag_bei_alpha_51'])}°", "> 14°", f"≥ {c(G3['Wagen C Kreuzgelenk']['kleinster_abstand_wagen_mm'])} mm", "Bolzenauge des Wagens wird zum Sitz der Grundgabel (Ø 21, Passstift)")]
    s.text(15, 112, "Bewegung am Wagen (86 Lagen am 3D-Körper geprüft, keine Durchdringung)", 4.6, bold=True)
    s.table(15, 108, (92, 28, 30, 20, 26, 150), rows, header=("Gelenk", "nötig", "Anschlag", "Reserve", "Abstand Wagen", "Bemerkung"), fs=3.7, rh=4.6)
    s.save(pdf, os.path.join(O, "gd_blatt4.png"))

# ================================================================ Blatt 5: Pruefung, Bettgelenke, Riemen
def blatt5(pdf):
    s = Sheet("Prüfung der Bewegung, Bettgelenke, Riemen 1,5 mm", 5, "–", "Zusammenfassung der Rechnungen vom 01.12.")
    A = G3["anschlag"]; N = K["nachbar_kopf"]; Bt = K["bettgelenke"]; s.text(15, 279, "Volle Bewegung – alle Gelenke", 7.0, bold=True)
    def g(key, f): return G3[key][f]
    rows = [("Kopf B Kugel 16 + dünne Platte", f"{c(thE)}°", f"{c(A['B16']['anschlag_grad'])}°", f"{c(A['B16']['anschlag_grad'] - thE)}°", f"≥ {c(g('Kopf B Kugel 16, Platte duenn (7, Oberseite 13 unter der Gelenkebene)', 'kleinster_abstand_platte_mm'))} mm", f"{c(N['B Kugel 16 (Gehaeuse D 22)']['gelenk_gelenk'])} mm", "frei"),
            ("Kopf B Kugel 16 + dicke Platte", f"{c(thE)}°", f"{c(A['B16']['anschlag_grad'])}°", f"{c(A['B16']['anschlag_grad'] - thE)}°", "stößt an", "–", "NICHT frei"),
            ("Kopf B Kugel 12,7 + dicke Platte", f"{c(thE)}°", f"{c(A['B127']['anschlag_grad'])}°", f"{c(A['B127']['anschlag_grad'] - thE)}°", f"≥ {c(g('Kopf B Kugel 12,7, Platte dick (10, Oberseite 10)', 'kleinster_abstand_platte_mm'))} mm", f"{c(N['B Kugel 12,7 / Hals 4 (D 19)']['gelenk_gelenk'])} mm", "frei, knapp"),
            ("Kopf B Kugel 12,7 + dünne Platte", f"{c(thE)}°", f"{c(A['B127']['anschlag_grad'])}°", f"{c(A['B127']['anschlag_grad'] - thE)}°", f"≥ {c(g('Kopf B Kugel 12,7, Platte duenn (7, Oberseite 13)', 'kleinster_abstand_platte_mm'))} mm", f"{c(N['B Kugel 12,7 / Hals 4 (D 19)']['gelenk_gelenk'])} mm", "frei"),
            ("Kopf C + dicke Platte", "±50,9° / ±46,1°", f"{c(A['C']['alpha_anschlag_bei_beta_46'])}° / {c(A['C']['beta_anschlag_bei_alpha_51'])}°", "> 14°", f"≥ {c(g('Kopf C Kreuzgelenk, Platte dick (10, Oberseite 10)', 'kleinster_abstand_platte_mm'))} mm", f"{c(N['C Kreuzgelenk (Gabel + Drehlager)']['gelenk_gelenk'])} mm", "frei"),
            ("Kopf C + dünne Platte", "±50,9° / ±46,1°", f"{c(A['C']['alpha_anschlag_bei_beta_46'])}° / {c(A['C']['beta_anschlag_bei_alpha_51'])}°", "> 14°", f"≥ {c(g('Kopf C Kreuzgelenk, Platte duenn (7, Oberseite 13)', 'kleinster_abstand_platte_mm'))} mm", f"{c(N['C Kreuzgelenk (Gabel + Drehlager)']['gelenk_gelenk'])} mm", "frei"),
            ("Wagen B Kugel 12,7 (Bolzen v12)", f"{c(thC)}°", f"{c(A['B127W']['anschlag_grad'])}°", f"{c(A['B127W']['anschlag_grad'] - thC)}°", f"Wagen ≥ {c(g('Wagen B Kugel 12,7 (Bolzen v12)', 'kleinster_abstand_wagen_mm'))} mm", "80 mm", "frei"),
            ("Wagen C", "±37,3° / ±29,1°", f"{c(A['C']['alpha_anschlag_bei_beta_46'])}° / {c(A['C']['beta_anschlag_bei_alpha_51'])}°", "> 14°", f"Wagen ≥ {c(g('Wagen C Kreuzgelenk', 'kleinster_abstand_wagen_mm'))} mm", "80 mm", "frei"),
            ("Bett: Winkelgelenk DIN 71802 CS 13", f"{c(Bt['querwinkel_max_grad'])}° quer", "15° (mit Bügel)", f"{c(15.0 - Bt['querwinkel_max_grad'])}°", "–", "–", "KEINE Reserve")]
    s.table(15, 273, (66, 34, 36, 22, 36, 34, 30), rows, header=("Gelenk", "nötig", "Anschlag (3D-Modell)", "Reserve", "kleinster Abstand\nzur Platte", "Nachbargelenk", "Urteil"), fs=3.7, rh=4.4,
            fills=["white", "#F6C7C7", "#FBE3B5", "white", "white", "white", "white", "white", "#F6C7C7"])
    s.note(282, 273, ["Geprüft: Winkel in allen 5677 Lagen; Körper gegen Platte, Hartpunkte,", "Bolzen und Wagen in 332 (Kopf) bzw. 86 (Wagen) Lagen – darunter je", "Gelenk die 30 flachsten und die 12 am weitesten geschwenkten.",
                      "Nicht geprüft: Gelenke gegen INDX, Schlauch und Kabel am Kopf –", "folgt mit der Durchdringungsprüfung, wenn das CAD umgebaut wird."], fs=3.7, lh=3.6)
    s.text(15, 218, "Gelenke am Bett (3 Streben 60 mm: Drehgelenk am Schlitten, Winkelgelenk DIN 71802 CS 13 am Bettstern)", 7.0, bold=True)
    rows = [("Querwinkel am Kugelzapfen bei 15° Bettneigung", f"{c(Bt['querwinkel_max_grad'])}°", "zulässig 15° mit Sicherungsbügel (Form CS), 18° ohne Bügel (Form C)", "Anschlag wird erreicht → Bettneigung im Slicer auf 13° begrenzen oder Gelenk wie am Kopf (Option B) einbauen"),
            ("Strebenkraft (Bett 9,3 kg mit 3 kg Druckteil, +1 m/s²)", f"{c(Bt['strebe_druck_N'][0])} … {c(Bt['strebe_druck_N'][1])} N Druck", "zulässig statisch 1211 N, dynamisch 881 N", "Sicherheit > 25; immer Druck, nie Zug"),
            ("Tangentialkraft am Gelenk", f"≤ {c(Bt['tangentialkraft_max_N'])} N", "–", "unkritisch"), ("Strebe zur Senkrechten / Hub der Schlitten", f"0 … {c(Bt['strebe_zur_senkrechten_grad'][1])}° / {c(Bt['hub_mm'][0])} … +{c(Bt['hub_mm'][1])} mm", "Drehgelenk frei", "in Ordnung"),
            ("Spiel", "nicht spielfrei (Normgelenk)", "Bettgewicht drückt das Spiel zu", "bei schnellem Kippen und beim Abheben von Teilen kann es klappern → für hohe Genauigkeit Option B auch hier")]
    s.table(15, 213, (70, 40, 86, 150), rows, header=("", "Wert", "Grenze", "Urteil"), fs=3.7, rh=4.4)
    s.text(15, 176, "Riemen mit 1,5 mm Teilung (Gates 1.5GT) – gegen VFA – im Vergleich", 7.0, bold=True)
    rows = []
    for r in K["riemen"]:
        if any(t in r["riemen"] for t in ("GT2 9", "1.5GT", "AT3 10")):
            rows.append((r["riemen"].replace("1.5GT", "1,5GT"), f"{r['EA_kN']:.0f} kN" + ("" if "BRECO" in r["riemen"] else " *"), f"{r['scheibe'].replace('.', ',')}", f"{r['mm_je_U']:.0f} mm", f"{r['f_mit_motor_v12'][0]:.0f} … {r['f_mit_motor_v12'][1]:.0f}", f"{r['f_mit_motor_leicht'][0]:.0f} … {r['f_mit_motor_leicht'][1]:.0f}",
                         f"{r['a_sinnvoll_leicht'][0]:.0f} … {r['a_sinnvoll_leicht'][1]:.0f}", f"{r['a_max_motor']:.0f}"))
    s.table(15, 171, (62, 26, 30, 20, 34, 38, 46, 30), rows, header=("Riemen", "Dehnsteifigkeit", "Scheibe", "Weg je U", "1. Eigenfrequenz\nKopf v12, Hz", "1. Eigenfrequenz\nleichter Kopf, Hz", "sinnvolle Beschleunigung\nmm/s² (leichter Kopf)", "Motorgrenze\nmm/s² (S 2)"), fs=3.7, rh=4.4)
    s.note(15, 128, ["* Für GT2 und 1,5GT gibt es keinen Datenblattwert der Dehnsteifigkeit – angenommen 1,4 kN je mm Breite (Glasfaser), für beide gleich.", "Die feine Teilung macht den Zahneingriff feiner (VFA), der Riemen bleibt aber so weich wie GT2: erste Eigenfrequenz 20 … 33 Hz statt 39 … 58 Hz mit Stahlcord AT3.",
                     "Vorschlag in deinem Sinn: Gates 1,5GT, 12 mm breit, Scheibe 26 Zähne (39 mm je Umdrehung – fast wie heute). Wer mehr Steifigkeit will, legt zwei 12-mm-Riemen nebeneinander.",
                     "Mit Input Shaping sind höhere Beschleunigungen möglich als die Faustformel (2,9 · f²) angibt."], fs=3.8, lh=3.8)
    s.save(pdf, os.path.join(O, "gd_blatt5.png"))
if __name__ == "__main__":
    which = [int(a) for a in sys.argv[1:]] or [1, 2, 3, 4, 5]
    with PdfPages(os.path.join(O, "D5X-TC_v12_Gelenke_Detail.pdf") if len(which) == 5 else os.path.join(O, "gd_test.pdf")) as pdf:
        for i in which: globals()[f"blatt{i}"](pdf); print("Blatt", i, flush=True)
