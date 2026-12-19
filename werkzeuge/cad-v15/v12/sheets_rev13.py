"""D5X-TC Entwurf v13 - Zeichnungen mit Machbarkeitspruefung: Bett mit Riementrieb, Kopf mit Gelenkboecken, Fachwerk-Gelenkplatte, leichter Traeger.
   D5X_VAR=v12 python3 -m v12.sheets_rev13 [Blattnummern]"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from v7 import cad7 as C7
from . import frame12 as F, bed12 as B, norm12 as N, dwg12 as D, head12 as H, kreuz12 as KZ, rev13_bett as RB, rev13_kopf as RK
from .dwg12 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3
from v5 import rend5 as R
from v3.dwg3 import PH, DS

EZ = np.array([0, 0, 1.0]); TOT = 9; NR = "D5X-13-E"; OUT = F.OUT
def Sheet(*a, line="D5X-TC Entwurf v13  |  Bett mit Riementrieb", **k): return D.Sheet(*a, line=line, status="Entwurf v13 – Zeichnung mit Machbarkeitsprüfung, CAD v12 unverändert", date="2026-12-01", **k)
def SheetK(*a, **k): return Sheet(*a, line="D5X-TC Entwurf v13  |  Kopf: Gelenkböcke, Gelenkplatte, Träger", **k)
def js(name): p = os.path.join(OUT, name); return json.load(open(p)) if os.path.exists(p) else {}
c_ = lambda v: f"{v:.1f}".replace(".", ",") if isinstance(v, float) and abs(v - round(v)) > 0.04 else (f"{round(v):d}" if isinstance(v, (int, float)) else str(v))
Rc, tc = F.tower_frame("C"); exc, eyc = Rc[:, 0], Rc[:, 1]
def q(x, y, z): return tc + Rc @ np.array([x, y, z], float)
UF = lambda xl: -xl                 # Ansicht von der Maschinenmitte auf Turm C: u = -x (Turm lokal)
US = lambda yl: 400.0 - yl          # Seitenansicht Turm C (von x lokal -): u = 400 - y
PFRONT, PSIDE = PM(-exc, EZ), PM(-eyc, EZ)
_cache = {}
def frame_parts():
    if "F" not in _cache: _cache["F"] = F.build().parts
    return _cache["F"]
def bed(pose):
    if pose not in _cache: _cache[pose] = RB.build(pose).parts
    return _cache[pose]
def head(pose="ref"):
    k = ("h", pose)
    if k not in _cache: _cache[k] = RK.build(pose).parts
    return _cache[k]
FR_C = ("Turm_C", "Schienentraeger_C", "Schiene_C1", "Schiene_C2", "Bodenplatte")
def fl_c(front=False):
    def f(p):
        n = p["name"]
        if n in FR_C: return True
        if n.startswith(("Bettplatte", "Bettstern", "Federstahl", "Heizmatte", "Bettdaemmung", "Distanzhuelse", "Bettmagnet", "Temperatur", "Ringkabel", "Scheibe_Bettstern", "Mutter_Bettplatte", "Schraube_Bettplatte", "Schraube_Temperatur", "Schraube_Schutz")): return False
        if front and n.startswith(("Strebe", "Kreuzstueck", "Gabelbock", "Lager_686", "Sicherungsring_13", "Schraube_Gabelbock")): return False
        return ("_C" in n) and "Kopf" not in n
    return f

# ====================================================================== Blatt 1: Bett mit Riementrieb - Uebersicht
def blatt1():
    s = Sheet("Bett mit Riementrieb – Übersicht und Funktion", NR + "-01", "1 : 2,5 / 1 : 5", 1, TOT, "statt SFU1204: je Turm 2 Riemen AT3 10, Querwelle, Untersetzung 3 : 1, Bremsmotor unter der Bodenplatte")
    P = bed("ref") + frame_parts(); k = 0.4
    V = view(s, 104, 150, k, PFRONT, q(0, 30, -120), (-112, 112), (-242, 242), P, flt=fl_c(True), label="Turm C von der Maschinenmitte aus (Bett ausgeblendet), Bett eben, 1 : 2,5")
    for z, t in ((RB.ZI, "Umlenkrollen z 72"), (40.5, "Drehgelenk höchstens +40,5"), (-109.6, "Drehgelenk eben −109,6"), (-229.5, "Drehgelenk tiefstens −229,5"), (RB.ZD, "Querwelle z −266"), (-290, "OK Bodenplatte −290"), (RB.ZM, "Motorachse z −334,8")):
        V.zlevel(z, 92, 104, t, fs=3.2)
    V.dim((UF(66), RB.ZM - 22), (UF(-66), RB.ZM - 22), -5, "h", text="132 (Riemenebenen x ±66)", fs=3.4)
    L = lambda P_, y, t: V.leader(P_, 55 - V.p2(P_)[0], y - V.p2(P_)[1], t, fs=3.3)
    L((UF(66), 0), 205, "Riemen AT3 10 Stahlcord,\n2 je Turm, offen")
    L((UF(66), RB.ZI + 20), 232, "Spannbock + Umlenkrolle AT3 22 Z,\nspannen mit M5 von oben")
    L((UF(70), -109.6), 150, "Riemenarm am Schlitten,\n2 Klemmplatten AT3 je Seite")
    L((UF(62), RB.ZD + 6), 92, "Lagerbock mit 2 x 688-2Z,\nScheibe AT3 22 Z")
    L((UF(8), RB.ZD + 14), 78, "GT2 60 Z auf der Querwelle Ø 8")
    L((UF(40), RB.ZM + 10), 58, "NEMA 17 mit Federkraftbremse\nunter der Bodenplatte (GT2 20 Z)")
    V = view(s, 228, 150, k, PSIDE, q(0, 60, -120), (-100, 100), (-242, 242), P, flt=fl_c(False), label="Turm C von der Seite, Bett eben, 1 : 2,5")
    V.dim((US(B.Y_HNG), -150), (US(RB.YS), -150), -6, "h", text="102 (Welle → Drehgelenk)", fs=3.3); V.dim((US(12), -312), (US(RB.YS), -312), -5, "h", text="24", fs=3.3)
    V.leader((US(RB.Y_F), -60), 22, 6, "vorderes Trum: beide Enden\nam Schlitten geklemmt;\nhinteres Trum läuft frei", fs=3.3); V.leader((US(RB.YS), RB.ZM - 12), 22, -6, "GT2 9 mm, 220 geschlossen\n(Achsabstand 68,8)", fs=3.3)
    V.leader((US(B.Y_HNG + 6), -80), -14, 30, "Strebe 90 und Kreuzgelenk\nunverändert (v12, 30°)", fs=3.3)
    fl = lambda p: (fl_c(False)(p) or p["name"].startswith(("Bettplatte", "Bettstern", "Federstahl"))) and p["name"] != "Bodenplatte"
    view(s, 352, 196, 0.19, R.iso(-125, 16), q(10, 60, -110), (-280, 280), (-330, 240), bed("ref") + frame_parts(), flt=fl, label="Turm C, Isometrie (Bett eben), 1 : 5")
    s.note(282, 134, ["• Kinematik unverändert (3-PRS): Hub −120 … +150, Strebe 90,", "  Kreuzgelenk am Stern – Bett bis 30° in jede Richtung.",
                      "• Je Turm zwei offene Riemen in den Ebenen x ±66 neben dem", "  Turmprofil (unter den Delta-Spannböcken, frei bis z 300).",
                      "• Vorderes Trum mit beiden Enden am Riemenarm des Schlittens", "  geklemmt → symmetrischer Zug, kein Kippen um die Turmachse.",
                      "• Unten Querwelle Ø 8, zwei Scheiben AT3 22 Z, jede zweischnittig", "  (2 Lagerböcke, 4 x 688-2Z) – beide Riemen laufen synchron.",
                      "• Untersetzung 3 : 1 (GT2 20 → 60 Z) durch einen Schlitz in der", "  Bodenplatte; Motor mit Federkraftbremse UNTER der Bodenplatte",
                      "  (außerhalb der warmen Kammer). Bremse hält das Bett stromlos.", "• Oben Umlenkrolle im Spannbock an der Seitennut des Turms",
                      "  (2 x M8); gespannt wird an der Umlenkrolle, nicht am Motor.", "• Entfällt je Turm: Spindel SFU1204, Mutter, Festlager FK10,",
                      "  Kupplung, Laterne – und das Spindelende über der Druckebene."], "Funktion", fs=3.4, lh=3.25)
    return s

# ====================================================================== Blatt 2: Antrieb unten, Umlenkung oben, Bodenplatte
def blatt2():
    s = Sheet("Bettantrieb – unten, oben, Bodenplatte", NR + "-02", "1 : 1,25 / 1 : 3,5", 2, TOT, "Turm C gezeichnet, A / B gleich; Turmsystem: x tangential, y zur Mitte, z hoch; Profil y −28 … 12")
    P = bed("ref") + frame_parts(); k = 0.8; fl0 = fl_c(True)
    noS = lambda p: not p["name"].startswith(("Bettschlitten", "Klemmplatte", "Schraube_Klemme", "Strebe", "Kreuz", "Gabelbock"))
    V = view(s, 98, 210, k, PFRONT, q(0, 36, -300), (-100, 100), (-62, 50), P, flt=lambda p: fl0(p) and noS(p), label="Antrieb unten, von der Mitte gesehen, 1 : 1,25")
    V.dim((UF(-48.5), RB.ZD + 16), (UF(-76), RB.ZD + 16), 8, "h", text="27,5", fs=3.3); V.dim((UF(-66), -357), (UF(66), -357), -4, "h", text="132", fs=3.3)
    V.dim((UF(-90), -290), (UF(-90), RB.ZD), 4, "v", text="24", fs=3.3); V.dim((UF(-90), RB.ZD), (UF(-90), RB.ZM), 4, "v", text="68,8", fs=3.3)
    V.leader((UF(-49), RB.ZD + 10), 30, 26, "2 x 688-2Z je Lagerbock,\nSitz Ø 16 H7 x 5", fs=3.3); V.leader((UF(-84), RB.ZD), 12, 24, "Querwelle Ø 8 h6 x 168,\nDIN 471-8 außen", fs=3.3)
    V.leader((UF(-6), RB.ZD - 14), 50, -26, "GT2 60 Z, Gewindestifte\nauf Abflachung", fs=3.3); V.leader((UF(-5), RB.ZM - 6), 46, -10, "GT2 20 Z mit Bord", fs=3.3)
    V.leader((UF(60), RB.ZM - 12), 0, -14, "17BK05-07, Bremse 0,5 Nm\n(Länge mit Bremse ca. 100 – prüfen)", fs=3.3)
    V = view(s, 268, 210, k, PSIDE, q(0, 36, -300), (-60, 60), (-62, 50), P, flt=lambda p: fl_c(False)(p) and noS(p), label="Antrieb unten, von der Seite, 1 : 1,25")
    V.dim((US(RB.YS + 20), -290), (US(RB.YS - 20), -290), 22, "h", text="Schlitz 40 (x 13) in der Bodenplatte", fs=3.3); V.dim((US(12), -258), (US(RB.YS), -258), 6, "h", text="24", fs=3.3)
    V.leader((US(RB.YS + 15.5), RB.ZM + 15.5), -30, 10, "Motorwinkel: 4 Langlöcher 3,4 x 6\nsenkrecht – GT2-Riemen spannen", fs=3.3); V.leader((US(RB.MW_Y[1]), -305), 30, -6, "2 x M5 von unten", fs=3.3)
    V = view(s, 98, 100, k, PFRONT, q(0, 36, 85), (-100, 100), (-38, 48), P, flt=lambda p: fl0(p) and p["name"] != "Bodenplatte", label="Umlenkung oben, von der Mitte, 1 : 1,25 (rot: Oberkante Riemenarm in der höchsten Lage)")
    V.line([(UF(-82), 54.5), (UF(82), 54.5)], color="#C00000", lw=0.35, ls=DS); V.label((UF(0), 50.5), "Riemenarm höchstens z 54,5 → 5,5 Luft zum Spannbock", fs=3.2, color="#C00000")
    V.dim((UF(-51), RB.Z_SB[1]), (UF(-81), RB.Z_SB[1]), 5, "h", text="30", fs=3.3); V.dim((UF(-90), RB.Z_SB[0]), (UF(-90), RB.Z_SB[1]), 4, "v", text="52", fs=3.3)
    V.leader((UF(-66), RB.Z_SB[1]), 24, 9, "Spannschraube M5 x 25 von oben", fs=3.3); V.leader((UF(66), RB.ZI - 8), 12, -30, "Achse Ø 5 im Langloch 5,2 x 16, Rolle AT3 22 Z mit 2 x MR105", fs=3.3)
    V.leader((UF(43), RB.ZI + 26), -34, 16, "Flansch an der Seitenfläche des\nTurmprofils, 2 x M8 in die Nut", fs=3.3)
    V = view(s, 268, 100, k, PSIDE, q(0, 30, 85), (-60, 60), (-38, 48), P, flt=lambda p: fl_c(False)(p) and p["name"] != "Bodenplatte" and noS(p), label="Umlenkung oben, von der Seite, 1 : 1,25")
    V.dim((US(0), RB.Z_SB[0]), (US(52), RB.Z_SB[0]), -5, "h", text="52", fs=3.3); V.dim((US(-28), RB.Z_SB[0]), (US(12), RB.Z_SB[0]), -12, "h", text="40 (Profil)", fs=3.3)
    PB = [p for p in frame_parts() if p["name"] == "Bodenplatte"]; P2 = lambda x, y: q(x, y, -290)
    V = view(s, 366, 236, 1 / 3.5, PM(-exc, eyc), q(0, 40, -290), (-120, 120), (-80, 110), PB, label="Bodenplatte am Turm C, von oben, 1 : 3,5")
    for sx in (-1, 1):
        for x in RB.LB_X:
            for y in RB.LB_Y: V.circle(P2(sx * x, y), 3.0, ec="#C00000", lw=0.45)
    for y in RB.MW_Y: V.circle(P2(40, y), 3.0, ec="#0050C0", lw=0.45)
    V.line([P2(-6.5, RB.YS - 20), P2(6.5, RB.YS - 20), P2(6.5, RB.YS + 20), P2(-6.5, RB.YS + 20), P2(-6.5, RB.YS - 20)], color="#C00000", lw=0.5)
    V.circle(P2(0, B.Y_SCR), 26.0, ec="0.45", lw=0.4, ls=DS)
    V.leader(P2(6.5, RB.YS + 14), 10, 12, "Schlitz 13 x 40", fs=3.2, color="#C00000"); V.leader(P2(-70, RB.LB_Y[1]), -6, 10, "8 x M5", fs=3.2, color="#C00000")
    V.leader(P2(40, RB.MW_Y[0]), -8, -10, "2 x M5", fs=3.2, color="#0050C0"); V.leader(P2(-20, B.Y_SCR + 18), -14, 8, "Bohrbild v12 entfällt", fs=3.2, color="0.4")
    s.note(316, 192, ["Bodenplatte (BG 1): je Turm 8 x M5 (Lagerböcke),", "2 x M5 (Motorwinkel), Schlitz 13 x 40 R 3; Bohrbild", "der Spindel v12 (R 322) entfällt.",
                      "Bodendämmung (BG 4b): Ausschnitt 120 x 64 je Turm", "für Motorwinkel und Motor (statt Ø 100).", "Kabel (BG 5): Wellschläuche der Bettmotoren unter",
                      "der Bodenplatte neu verlegen (Schlauch zu Motor A", "kreuzt heute den Motorwinkel C – Blatt 4).", "",
                      "Montage: Lager in die Lagerböcke, Welle mit Scheiben", "einschieben, Sicherungsringe; Scheiben auf x ±66", "ausrichten, Gewindestifte auf die Abflachungen.",
                      "GT2-Riemen auflegen, Motor im Langloch spannen.", "AT3-Riemen: unteres Ende klemmen, über Scheibe und", "Rolle führen, oberes Ende klemmen; mit M5 auf ca.",
                      "80 N vorspannen (Frequenz messen, beide Seiten gleich)."], "Änderungen an anderen Baugruppen, Montage", fs=3.35, lh=3.25)
    return s

# ====================================================================== Blatt 3: Fertigungsteile Bettantrieb
def blatt3():
    s = Sheet("Bettantrieb – Fertigungsteile", NR + "-03", "1 : 2 / 1 : 1,67 / 1 : 1", 3, TOT, "Schlitten EN AW-7075 T6; Böcke, Winkel, Klemmen EN AW-6082 T6; rechts gezeichnet, links spiegelbildlich")
    Vf, Vt, Vr = part3(s, RB.schlitten13(), 62, 240, 0.5, "Bettschlitten v13 (3 Stück), 1 : 2", "#8FB0E0", (-80, 80, 36, 147, -14, 87), gap=10)
    Vf.leader((66, 0), 4, -14, "Riemenarm: 2 x 2 M3 x 6", fs=3.3); Vt.dim((-80, 36), (80, 36), -6, "h", text="160", fs=3.3)
    Vr.leader((B.Y_HNG, 0), 4, 20, "Gabel 18, Ø 8 H7 (wie v12)", fs=3.3); Vr.leader((62, 40), 14, 22, "Knotenblech 8 statt\nMutterngehäuse", fs=3.3)
    Vt.dim((80, 36), (80, RB.Y_ARM + 6), 6, "v", text="17,05", fs=3.2); Vf.dim((53.5, -14), (80, -14), -4, "h", text="26,5", fs=3.2)
    Vf, Vt, Vr = part3(s, RB.spannbock(1), 45, 100, 0.6, "Spannbock oben (6 Stück, 3 + 3 gespiegelt), 1 : 1,67", "#8FB0E0", (40, 81, -28, 52, RB.Z_SB[0], RB.Z_SB[1]), gap=8)
    Vr.leader((RB.YS, RB.ZI), 12, -14, "Langloch 5,2 x 16 (Achse)", fs=3.2); Vr.leader((-8, RB.SB_SCR[1]), -4, 14, "2 x Ø 9 (M8 Seitennut)", fs=3.2); Vt.leader((66, RB.YS), 14, 6, "Ø 5,5 (Spannschraube)", fs=3.2)
    Vf, Vt, Vr = part3(s, RB.lagerbock(1), 200, 245, 0.75, "Lagerbock unten (6 Stück, 3 + 3 gespiegelt), 1 : 1,33", "#8FB0E0", (44, 80, 10, 62, -290, -252), gap=8)
    Vr.leader((RB.YS, RB.ZD), 16, 10, "Ø 16 H7 x 5 / Ø 11\n(Mitte y 36, z −266)", fs=3.2); Vt.leader((55, 16), -10, -8, "4 x Ø 5,5", fs=3.2)
    Vf, Vt, Vr = part3(s, RB.motorwinkel(), 200, 132, 0.6, "Motorwinkel (3 Stück), 1 : 1,67", "#8FB0E0", (13, 50, 4, 68, RB.ZM - 26, -300), gap=8)
    Vr.leader((RB.YS + 15.5, RB.ZM + 15.5), 14, 12, "4 Langlöcher 3,4 x 6,\nAusschnitt 22,5 x 28,5", fs=3.2); Vt.leader((40, RB.MW_Y[0]), 12, -8, "2 Langlöcher 5,5 x 8", fs=3.2)
    Vf, Vt, Vr = part3(s, RB.spannschlitten(1), 318, 252, 1.0, "Spannschlitten (6 Stück), 1 : 1", "#E0806F", (55.4, 76.6, RB.YS - 9, RB.YS + 9, RB.ZI - 6, RB.ZI + 20), gap=6)
    Vf.leader((66, RB.ZI + 17), 8, 8, "M5", fs=3.2); Vf.leader((57, RB.ZI), -6, -12, "2 x Ø 5 (Achse)", fs=3.2)
    Vf, Vt, Vr = part3(s, RB.klemme(1), 318, 182, 1.0, "Klemmplatte AT3 (12 Stück), 1 : 1", "#E0806F", (54, 78, 40.65, 44.65, -6.25, 6.25), gap=6)
    Vf.leader((57, 0), -4, -12, "2 x Ø 3,4; Klemmfläche mit\nAT3-Verzahnung (4 Zähne)", fs=3.2)
    s.note(296, 140, ["Querwelle Ø 8 h6 x 168 (3 Stück, 1.4305 / C45", "geschliffen): 2 Nuten 8,2 x 0,9 für DIN 471-8 bei", "x ±81,5; 3 Abflachungen 0,5 tief (x −56 / 0 / +56).",
                      "Umlenkrolle (6 Stück): Zeichnungsteil aus der", "Scheibe AT3 22 Z (Bord Ø 25, Breite 14), Bohrung", "Ø 10 H7 für 2 x MR105-2Z; Achse Passschraube",
                      "ISO 7379 Ø 5 x 30 + Mutter.", "Toleranzen: Lagersitze H7, koaxial 0,02; Wangen", "des Lagerbocks parallel 0,02; Anlage am Turm-",
                      "profil eben 0,05.  Alle Kanten 0,3 x 45°.", "Einschmelzgewinde: keine Druckteile in diesem", "Antrieb (alle Teile Alu / Stahl)."], "Hinweise", fs=3.35, lh=3.25)
    return s

# ====================================================================== Blatt 4: Machbarkeit Bett
def blatt4():
    s = Sheet("Bett mit Riementrieb – Machbarkeitsprüfung", NR + "-04", "–", 4, TOT, "Rechnung rev13_bett.py (Kräfte, Motor, Bremse, Steifigkeit), Prüfung chk_rev13_bett.py mit den exakten Körpern")
    o = js("rev13_bett.json"); ch = js("chk_rev13_bett.json"); K_ = o.get("kraefte", {}); Mo = o.get("motor", {}); A_ = o.get("aufloesung", {}); St = o.get("steifigkeit", {}); Ri = o.get("riemen", {}); We = o.get("welle", {})
    rows = [("Riemenkraft je Turm (Bett 9,3 kg mit 3 kg Teil, +1 m/s²)", " / ".join(f"{c_(t)}°: {c_(a)} … {c_(b)} N" for t, a, b in K_.get("riemenkraft_je_turm_N", [])[::2] + K_.get("riemenkraft_je_turm_N", [])[-1:]), f"höchstens {c_(K_.get('max_N', 0))} N", "Grundlage"),
            ("Motor 17BK05-07, 0,72 Nm, über 3 : 1", f"nötig {c_(Mo.get('noetiges_moment_Nm', 0))} Nm (Wirkungsgrad 0,9)", f"Sicherheit {c_(Mo.get('sicherheit_motor', 0))} mit 50 % Haltemoment", "in Ordnung"),
            ("Bremse 0,5 Nm (stromlos zu), über 3 : 1", f"hält {c_(Mo.get('haltekraft_bremse_N', 0))} N je Turm", f"Sicherheit {c_(Mo.get('sicherheit_bremse', 0))}", "in Ordnung"),
            ("Riemen AT3 10 Stahlcord (F_Tzul 400 N)", f"Vorspannung 80 N + halbe Last → {c_(Ri.get('max_trumkraft_N', 0))} N", f"Sicherheit {c_(Ri.get('sicherheit', 0))}; Zuschnitt ca. 800 (Pfad {c_(Ri.get('laenge_mm', 0))})", "in Ordnung"),
            ("GT2 9 mm, 20 → 60 Z (Achsabstand 68,8)", f"Riemenkraft {c_(Ri.get('gt2_kraft_N', 0))} N", "GT2 9 Glasfaser zul. ca. 200 N (Gates, prüfen)", "in Ordnung"),
            ("Querwelle Ø 8, Lager 688-2Z (C0 1080 N)", f"Lagerkraft ca. {c_(We.get('lagerkraft_N', 0))} N", f"Durchbiegung {c_(We.get('durchbiegung_um', 0))} µm", "in Ordnung"),
            ("Auflösung / Weg", f"{c_(Mo.get('weg_je_umdrehung_mm', 0))} mm je Motorumdrehung", f"{A_.get('mm_je_mikroschritt_16', 0) * 1000:.1f} µm je 1/16-Schritt (Spindel v12: 1,25 µm)".replace(".", ","), "reicht für die Neigung"),
            ("Geschwindigkeit bei 600 U/min", f"{c_(A_.get('v_bei_600_U_min_mm_s', 0))} mm/s", "Spindel v12: 40 mm/s → Bett 5,5 x schneller", "Vorteil")]
    for L in St.get("lagen", []):
        rows.append((f"Steifigkeit je Turm, Drehgelenk z {c_(L['drehgelenk_z'])}", f"{c_(L['k_turm_N_mm'])} N/mm (Riemen {c_(L['k_riemen_N_mm'])}, Motor {c_(St.get('k_motor_N_mm', 0))}, GT2 {c_(St.get('k_gt2_N_mm', 0))})",
                     f"Bett senkrecht {c_(L['f_bett_senkrecht_Hz'])} Hz; {c_(L['durchsenkung_um_je_N_an_der_Duese'])} µm/N", "in Ordnung"))
    y = s.table(14, 280, (92, 118, 118, 40), rows, header=("Prüfpunkt", "Last / Wert", "Tragfähigkeit / Ergebnis", "Urteil"), fs=4.0, rh=5.6)
    bt = ch.get("bett", {}); um = ch.get("umfeld", {}); kp = ch.get("kopf", {})
    nb = sum(1 for v in bt.values() if not v["durchdringungen"]); L = {}
    for v in bt.values():
        for k, d in v["luft"].items(): L[k] = min(L.get(k, 99.0), d)
    rows2 = [("Baugruppe Bett: eben + 30° in 12 Richtungen", f"{len(bt)} Lagen, {nb} ohne Durchdringung (ohne Gewinde / Zahneingriff)", "Luft Schlitten / Riemenarm → " + ", ".join(f"{k.replace('_unten', '').replace('_', ' ')} {c_(v)}" for k, v in sorted(L.items()) if k != "Strebe/Antrieb")),
             ("Strebe / Strebengabel → Riemen, Spannbock, Lagerbock", "alle Lagen", f"kleinste Luft {c_(L.get('Strebe/Antrieb', 0))} mm")]
    if um:
        rl = um.get("luft_ref", {}); rows2.append(("Antrieb gegen Rahmen, Kammer A, Schaltschrank, Kabel\n(eben + 6 Lagen bei 30°)", "nur erwartete Eingriffe: Bodendämmung (Ausschnitt neu),\nBodenplatte (Schlitz neu), Wellschlauch Motor A (neu verlegen)", "Spannbock → Seitenscheibe " + c_(rl.get("Spannbock", [0])[0]) + " mm,\nLagerbock → Innenblech " + c_(rl.get("Lagerbock", [0])[0]) + " mm"))
    if kp: rows2.append(("Kopf, Wagen, Arme (33 Lagen) gegen die neuen Antriebsteile", "keine Durchdringung", f"kleinster Abstand {c_(kp['kleinster'][0])} mm\n({kp['kleinster'][1]} ↔ {kp['kleinster'][2]})"))
    y = s.table(14, y - 8, (118, 140, 110), rows2, header=("Kollisionsprüfung (exakte Körper)", "Umfang / Ergebnis", "kleinste Luft / Bemerkung"), fs=4.0, rh=5.6)
    s.note(14, y - 8, ["Vergleich mit v12 (Spindel): + 5,5 x schneller, kein Spindelende über der Druckebene, kein Umkehrspiel (Riemen vorgespannt), leiser, Motoren außerhalb der Kammer wie bisher;",
                       "− weicher als die Spindel (Bett senkrecht 64 … 80 Hz, 0,4 … 0,7 µm je N an der Düse) – für Druckkräfte < 5 N unkritisch (< 4 µm);",
                       "− 6 Riemen und 6 Spannstellen statt 3 Spindeln; Bremse ist Pflicht (Riemen sind nicht selbsthemmend – v12 hatte sie bereits).",
                       "Klipper: stepper_bed_a/b/c mit rotation_distance 66 und gear_ratio 60:20 (bisher Spindel 4 mm); Bremse wie bisher über d5x_brakes (vor dem Abschalten schließen).",
                       "Offen: Länge 17BK05-07 mit Bremse (100 angenommen) und Lieferbarkeit der Scheibe AT3 22 Z mit Bohrung 8; Riemenfrequenz für 80 N am Muster bestimmen.",
                       "Gewicht des Betts trägt der Riemen dauerhaft: Dehnung bei 50 N je Turm ca. 0,1 mm – beim Referenzieren ausgeglichen; Kriechen des Stahlcords vernachlässigbar."], "Bewertung", fs=4.0, lh=4.4)
    return s

# ====================================================================== Kopf
def blatt5():
    s = SheetK("Kopf v13 – Übersicht und Vergleich mit v12", NR + "-05", "1 : 1,67 / 1 : 1,54", 5, TOT, "Gelenkböcke statt geklebter Gabelfüße, Fachwerk-Gelenkplatte, leichterer Träger")
    P = head("ref"); RKm = C7.RZ; tK = C7.RZ @ C7.v5(C7.POSES["ref"]["tcp"])
    K = lambda p: RKm @ np.asarray(p, float) + tK
    fk = lambda p: p["grp"] == "Kopf" or p["name"].startswith(("Kreuzstueck_", "Armgabel_", "Armzapfen_", "Lager_MR74", "Lager_685", "Sicherungsring_11", "Distanzring"))
    Pm = R.iso(-140, 24); view(s, 95, 192, 0.6, Pm, K((40, 0, 120)), (-125, 125), (-125, 125), P, flt=lambda p: fk(p) and "Werkzeug" not in p["name"] and "Fuehrungsbogen" not in p["name"], label="Kopf v13, Isometrie (ohne Armrohre), 1 : 1,67")
    Pt = PM(RKm @ np.array([0, -1.0, 0]) * -1 if False else RKm @ np.array([1.0, 0, 0]), RKm @ np.array([0, 1.0, 0]))
    V = view(s, 290, 182, 0.65, Pt, K((48, 0, 175)), (-105, 105), (-112, 112), P, flt=lambda p: fk(p) and p["name"] not in ("INDX_Smart_Head", "CPAP_Kanaele") and "Werkzeug" not in p["name"] and "Fuehrungsbogen" not in p["name"], label="Kopf von oben (Kopf-System: x nach rechts, Docks links), 1 : 1,54")
    ol = H.outline(); pts = [ol.Edges()[i].positionAt(t) for i in range(len(ol.Edges())) for t in np.linspace(0, 1, 8)]
    V.line([K((p.x, p.y, H.Z_PT + 0.5)) for p in pts], color="#C00000", lw=0.35, ls=PH); V.label(K((-20, 60, 171)), "Umriss v12 (strichpunktiert)", fs=3.3, color="#C00000")
    m = js("rev13_kopf.json").get("massen", {}); fe = js("rev13_kopf.json").get("fe", {})
    rows = [("Gelenkplatte CFK 7", c_(m.get("gelenkplatte_g", [0, 0])[0]), c_(m.get("gelenkplatte_g", [0, 0])[1]), "Fachwerk, Umriss innerhalb v12"),
            ("Kopfträger (5 CFK-Platten)", c_(m.get("traeger_g", [0, 0])[0]), c_(m.get("traeger_g", [0, 0])[1]), "Fenster in allen Platten"),
            ("Gelenkfüße / Gelenkböcke (7075)", c_(m.get("gelenkfuesse_g", [0, 0])[0]), c_(m.get("gelenkfuesse_g", [0, 0])[1]), "4 Böcke statt 6 Füße"),
            ("Summe Kopfstruktur", c_(m.get("summe_g", [0, 0])[0]), c_(m.get("summe_g", [0, 0])[1]), f"− {c_(m.get('summe_g', [0, 0])[0] - m.get('summe_g', [0, 0])[1])} g")]
    for nm, r in fe.items():
        if nm.startswith("v12"): f0 = r["f_Hz"][0]
    for nm, r in fe.items(): rows.append((f"FE 1. Eigenfrequenz: {nm}", "", f"{c_(r['f_Hz'][0])} Hz", f"Düse {c_(r.get('duese_um_je_ms2_z', 0))} µm je m/s² (z)"))
    y = s.table(18, 100, (78, 22, 26, 66), rows, header=("Masse in g / Eigenfrequenz", "v12", "v13", "Bemerkung"), fs=3.8, rh=5.0, align=("left", "right", "right", "left"))
    s.note(214, 92, ["Was sich ändert:", "• Gelenke: Lage über Passstifte Ø 3, Befestigung M3 von unten – kein Kleber mehr. Jedes Gelenk wird als Einheit",
                     "  vormontiert (Kreuz, 4 x MR74, Armgabel mit 2 x 685) und kann einzeln gewechselt werden.", "• Hinten trägt ein Bock zwei Gelenke (A1 + C2, B2 + C1): weniger Teile, die Gelenke",
                     "  eines Paares liegen zueinander fest. Vorn bleibt der Filamentspalt frei – dort je ein Bock.", "• Gelenkplatte: gleiche Dicke 7, gleiche Bohrungen für Träger und Schlauchhalter, Umriss",
                     "  innerhalb v12 (Prüfung gegen Docks bleibt gültig), Fenster mit R 4, Außenecken R 4.", "• Kopfträger: gleiche 5 Platten, Zapfen und Verschraubung wie v12; Wangen als Fachwerk.",
                     "• Kreuzgelenke, Arme, Wagen und INDX-Anbindung unverändert."], fs=3.7, lh=3.6)
    return s
def _expl():
    """Explosionsbild eines hinteren Gelenkbocks (A1 + C2) mit Kreuz, Lagern, Armgabel, Armzapfen, Stiften, Schrauben - Kopf-System."""
    js_ = (0, 5); parts = [dict(name="Bock", shape=RK.block(js_), col="#6F9BD8", alpha=1.0)]
    for j in js_:
        Rb, c = RK.jframe(j); a = Rb[:, 2]; off = lambda d: loc_(a * d)
        Rk = np.column_stack([Rb[:, 0], np.cross(a, Rb[:, 0]), a]); u = a
        sh = KZ.kreuz().moved(N.loc(Rk, c + a * 26)); parts.append(dict(name="Kreuz", shape=sh, col="#BFC2C7", alpha=1.0))
        for sg in (-1, 1):
            parts.append(dict(name="MR74", shape=KZ.ring(4.0, 7.0, 2.5).moved(N.loc(N.frame(c + sg * 7.45 * Rb[:, 0] + sg * 16 * Rb[:, 0], Rb[:, 0], a)[0], c + sg * 7.45 * Rb[:, 0] + sg * 16 * Rb[:, 0])), col="#8D939A", alpha=1.0))
        parts.append(dict(name="Armgabel", shape=KZ.armgabel().moved(N.loc(Rk, c + a * 52)), col="#6F9BD8", alpha=1.0))
        parts.append(dict(name="Armzapfen", shape=KZ.armzapfen().moved(N.loc(Rk, c + a * 72)), col="#BFC2C7", alpha=1.0))
    for i, p in enumerate(RK.holes_of(js_)[1]): parts.append(dict(name="Stift", shape=N.pin(3.0, 8.0).moved(N.loc(None, (p[0], p[1], RK.ZPB - 18.0))), col="#BFC2C7", alpha=1.0))
    for i, p in enumerate(RK.holes_of(js_)[0]): parts.append(dict(name="Schraube", shape=N.screw("M3", 10).moved(N.loc(np.diag([1.0, -1.0, -1.0]), (p[0], p[1], RK.ZPB - 30.0))), col="#55585E", alpha=1.0))
    pl = RK.plate13().intersect(N.box(60, 140, 40, 110, RK.ZPB - 1, RK.ZPT + 1)).moved(N.loc(None, (0, 0, -12.0))); parts.append(dict(name="Platte", shape=pl, col="#2A2A2A", alpha=1.0))
    return parts
def loc_(v): return N.loc(None, v)
def blatt6():
    s = SheetK("Gelenkböcke – Aufbau und Montage", NR + "-06", "1,5 : 1 / 1 : 1", 6, TOT, "EN AW-7075 T6, 5-Achs-gefräst; Wangen und Lager wie v12; Stifte Ø 3, M3 von unten, ohne Kleber")
    P1 = single(RK.block((0, 5)), "#8FB0E0", True)
    b = RK.block((0, 5)).BoundingBox(); c = ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2)
    Vt = view(s, 70, 222, 1.5, "top", c, 28, 28, P1, label="Gelenkbock hinten A1 + C2 (B2 + C1 spiegelbildlich), von oben, 1,5 : 1")
    sc, pi = RK.holes_of((0, 5))
    for i, p in enumerate(sc): Vt.leader((p[0], p[1]), 8 if p[0] > c[0] else -8, 6, "M3", fs=3.2)
    for p in pi: Vt.leader((p[0], p[1]), -10, -8, "Ø 3 H7", fs=3.2)
    for j in (0, 5): Vt.cross((M.EFF_J[j][0], M.EFF_J[j][1]), 2.5); Vt.label((M.EFF_J[j][0], M.EFF_J[j][1] + 4), f"Gelenk {C7.HX.names[j]}", fs=3.2, color="#C00000")
    d = np.linalg.norm(RK.foot(5)[1] - RK.foot(0)[1]); Vt.dim(tuple(RK.foot(0)[1]), tuple(RK.foot(5)[1]), -14, "h", text=f"{c_(abs(RK.foot(5)[1][0] - RK.foot(0)[1][0]))} (Stiftabstand {c_(d)})", fs=3.2)
    Pm = R.iso(-35, 25); view(s, 165, 222, 1.2, Pm, c, 30, 30, P1, label="Isometrie, 1,2 : 1")
    P2 = single(RK.block((1,)), "#8FB0E0", True); b = RK.block((1,)).BoundingBox(); c2 = ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2)
    V2 = view(s, 70, 140, 1.5, "top", c2, 20, 18, P2, label="Gelenkbock vorn A2 (B1 spiegelbildlich), 1,5 : 1"); view(s, 150, 140, 1.5, Pm, c2, 18, 22, P2)
    sc2, pi2 = RK.holes_of((1,))
    for p in sc2: V2.leader((p[0], p[1]), 8, 6, "M3", fs=3.2)
    V2.leader((pi2[0][0], pi2[0][1]), -12, -10, "2 x Ø 3 H7 (Stifte)", fs=3.2)
    E = _expl(); Pe = R.iso(-55, 18); be = np.array([[q["shape"].BoundingBox().center.x, q["shape"].BoundingBox().center.y, q["shape"].BoundingBox().center.z] for q in E]).mean(0)
    view(s, 320, 200, 0.95, Pe, be, 70, 75, E, label="Explosion: Gelenkbock A1 + C2 mit Kreuz, Lagern, Armgabeln, Stiften, Schrauben, 1 : 1")
    s.note(22, 92, ["Montage je Bock (auf der Werkbank, vor dem Einbau):",
                    "1. Stifte Ø 3 m6 x 8 in den Fuß einpressen (stehen 5 nach unten vor).",
                    "2. Kreuzstück zwischen die Wangen setzen, Lager MR74-2Z von außen auf die Zapfen Ø 4 h6 und in die Wangen Ø 7 H7 (Loctite 641 mittelfest – lösbar, statt 648).",
                    "3. Armgabel mit 2 x 685-2Z, Distanzringen und Sicherungsring DIN 472-11 vormontiert auf die freien Zapfen des Kreuzes, Lager MR74 von außen.",
                    "4. Gelenk von Hand durchbewegen (beide Achsen frei, kein Spiel), Armzapfen mit Klebezapfen Ø 8 in die Armgabel, M3 x 6 + Scheibe.",
                    "Einbau: Bock mit den Stiften in die Bohrungen Ø 3 F7 der CFK-Platte setzen, von unten 2 (vorn) bzw. 4 (hinten) x M3 x 10 ISO 4762 mit Scheibe, 1,2 Nm,",
                    "Schraubensicherung mittelfest. Armrohre wie v12 in der Lehre auf die Armzapfen kleben.  Tausch eines Gelenks: Armrohr am Wagen lösen, M3 von unten, Bock abnehmen.",
                    "Gewinde M3 im Fuß 3 mm tief (7075, Einschraubtiefe 1 d) – bei häufigem Lösen Gewindeeinsätze M3 x 1,5 d (Fuß dann 4,5)."], "Montageablauf", fs=3.35, lh=3.15)
    return s
def blatt7():
    s = SheetK("Gelenkplatte CFK 7 v13 – Fachwerk", NR + "-07", "1 : 1,25", 7, TOT, "CFK 7 quasiisotrop, CNC-gefräst; Fensterecken R 4, Innenecken R 6, außen R 4; kein Gewinde")
    pl = RK.plate13(); P1 = single(pl, "#3A3A3A", True)
    V = view(s, 150, 160, 0.8, "top", (48, 0, RK.ZPT), 102, 112, P1, label="Gelenkplatte von oben (Kopf-System, Düse im Ursprung), 1 : 1,25")
    ol = H.outline(); pts = [ol.Edges()[i].positionAt(t) for i in range(len(ol.Edges())) for t in np.linspace(0, 1, 8)]
    V.line([(p.x, p.y) for p in pts], color="#C00000", lw=0.3, ls=PH); V.cross((0, 0), 5); V.label((0, -6), "Düse (0 / 0)", fs=3.2)
    bb = pl.BoundingBox(); V.dim((bb.xmin, bb.ymin), (bb.xmax, bb.ymin), -8, "h", fs=3.4); V.dim((bb.xmax, bb.ymin), (bb.xmax, bb.ymax), 8, "v", fs=3.4)
    H3 = [h for h in holes(pl, 2) if h[2] < 5.0]; hole_marks(V, H3, lambda a, b: (a, b, RK.ZPT), fs=3.0)
    hole_table(s, 300, 270, H3, cols=2, names=("x", "y"), fs=3.2, rh=3.0, note=lambda d: " F7 (Stift)" if abs(d - 3.0) < 0.05 else (" (M3 von unten)" if abs(d - 3.2) < 0.05 else (" (M4 Träger)" if abs(d - 4.3) < 0.05 else "")))
    V.leader((36, 0), -30, -40, "Fenster 40 x 28 (CPAP-Schlauch, INDX-Kabel)", fs=3.3); V.leader((-20, 0), -10, 40, "Filamentspalt 20 breit (wie v12)", fs=3.3)
    V2 = view(s, 150, 40, 0.8, "front", (48, 0, RK.ZPT - 3.5), 102, 8, P1); V2.dim((bb.xmax, RK.ZPB), (bb.xmax, RK.ZPT), 6, "v", text="7", fs=3.3)
    m = js("rev13_kopf.json").get("massen", {})
    s.note(300, 92, [f"Masse {c_(m.get('gelenkplatte_g', [0, 0])[1])} g (v12: {c_(m.get('gelenkplatte_g', [0, 0])[0])} g, ρ 1,55 g/cm³).", "Rot strichpunktiert: Umriss v12 – die neue Platte liegt ganz innerhalb,",
                     "deshalb bleibt die Prüfung gegen Docks / Arme aus v12 gültig.", "Stifte Ø 3: Bohrung F7 (Schiebesitz, Stift steckt im Bock).", "Träger: 4 x M4 mit Mutter (wie v12), Schlauchhalter 2 x M3.",
                     "Fräsen: Vollhartmetall, Gleichlauf, Absaugung; Kanten der", "Fenster 0,3 x 45° brechen, Schnittkanten mit dünnflüssigem", "Epoxid versiegeln (Feuchte)."], "Hinweise", fs=3.35, lh=3.2)
    return s
def blatt8():
    s = SheetK("Kopfträger v13 – 5 CFK-Platten", NR + "-08", "1 : 1 / 1 : 1,33", 8, TOT, "Platten, Zapfen, Verklebung und Bohrungen wie v12 – nur Fachwerkfenster neu")
    C = {nm: (sh, bz, dm) for nm, sh, bz, dm in RK.carrier13()}
    sh = C["Traeger_Wange_rechts"][0]; b = sh.BoundingBox(); P1 = single(sh, "#3A3A3A", True)
    V = view(s, 70, 180, 1.0, "right" if False else PM((1, 0, 0), (0, 0, 1)), ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2), 24, 74, P1, label="Wange rechts (links spiegelbildlich), 1 : 1")
    V.dim((b.xmin, b.zmin), (b.xmax, b.zmin), -6, "h", fs=3.3); V.dim((b.xmax, b.zmin), (b.xmax, b.zmax), 6, "v", fs=3.3)
    for w in RK.WANGE_WIN[:2]: V.leader(tuple(np.mean(np.array(w), 0)), 26, 0, "Fenster (Stege 5, R 3)", fs=3.2)
    for nm, x, y, pm, hu, hv, lab in (("Traeger_Rueckwand", 160, 180, PM((0, 1, 0), (0, 0, 1)), 36, 50, "Rückwand, 1 : 1"), ("Traeger_Anschraubplatte", 245, 214, PM((0, 1, 0), (0, 0, 1)), 36, 26, "Anschraubplatte (INDX, 4 x M3 von hinten), 1 : 1"),
                                       ("Traeger_Flansch", 245, 130, PM((1, 0, 0), (0, 1, 0)), 26, 54, "Flanschplatte (unter der Gelenkplatte), 1 : 1")):
        sh = C[nm][0]; b = sh.BoundingBox(); Vx = view(s, x, y, 1.0, pm, ((b.xmin + b.xmax) / 2, (b.ymin + b.ymax) / 2, (b.zmin + b.zmax) / 2), hu, hv, single(sh, "#3A3A3A", True), label=lab)
    Pi = [dict(name=nm, shape=sh, col="#3A3A3A", alpha=1.0) for nm, (sh, bz, dm) in C.items()]
    view(s, 345, 200, 0.75, R.iso(-140, 22), (50, 0, 95), 70, 80, Pi, label="Träger zusammengesetzt, 1 : 1,33")
    m = js("rev13_kopf.json").get("massen", {}); rows = [(nm.replace("Traeger_", "").replace("_", " "), C[nm][2] if False else "", c_(g)) for nm, g in m.get("einzel_traeger", [])]
    s.table(300, 100, (48, 2, 16), rows + [("Summe v13 / v12", "", f"{c_(m.get('traeger_g', [0, 0])[1])} / {c_(m.get('traeger_g', [0, 0])[0])} g")], header=("Platte", "", "Masse g"), fs=3.4, rh=4.2, align=("left", "left", "right"))
    return s
def blatt9():
    s = SheetK("Kopf v13 – Machbarkeitsprüfung", NR + "-09", "–", 9, TOT, "FE (NGSolve, CFK E 50 GPa, Arme starr) und Kollisionsprüfung aller 33 Lagen")
    o = js("rev13_kopf.json"); fe = o.get("fe", {}); m = o.get("massen", {}); ck = js("chk_rev13_kopf.json")
    rows = [(nm, f"{c_(r['masse_kg'].get('plate', 0) * 1000)} / {c_(r['masse_kg'].get('carrier', 0) * 1000)}", " / ".join(c_(f) for f in r["f_Hz"][:3]), " / ".join(c_(r.get(f"duese_um_je_ms2_{a}", 0)) for a in "xyz")) for nm, r in fe.items()]
    y = s.table(14, 280, (110, 44, 62, 70), rows, header=("FE-Modell (gleiche Lagerung alt / neu)", "Platte / Träger g", "Eigenfrequenzen Hz", "Düse µm je m/s² (x / y / z)"), fs=4.0, rh=5.6)
    n_ok = sum(1 for v in ck.values() if not v.get("durchdringungen")); L = {}
    for v in ck.values():
        for k, (d, nm) in v.get("luft", {}).items():
            kk = "Armgabeln" if k.startswith("Armgabel") else k
            if d < L.get(kk, (99, ""))[0]: L[kk] = (d, nm)
    rows2 = [("Lagen geprüft (Arm- und Gelenkteile gegen Böcke, Stifte,\nSchrauben, Platte, Träger)", f"{len(ck)} von 33", f"{n_ok} ohne Durchdringung; Lage ref zusätzlich vollständig\n(alle Teilepaare der Baugruppe): keine Durchdringung")]
    TXT = {"Gelenkbock eigenes Gelenk": "Armgabel → eigene Wange (Wangen wie v12: gleicher Wert)", "Gelenkplatte": "Armgabel → Gelenkplatte", "Stift eigenes Gelenk": "Armgabel → Passstift (bündig)", "Schraube eigenes Gelenk": "Gelenkteile → Schraube M3"}
    for k, (d, nm) in sorted(L.items()): rows2.append((TXT.get(k, k), c_(d) + " mm", nm.replace("_unten", "")[:80]))
    rows2.append(("Gelenkböcke → Arm- / Gelenkteile fremder Gelenke", "> 12 mm", "in allen Lagen"))
    y = s.table(14, y - 8, (110, 30, 146), rows2, header=("Kollisionsprüfung chk_rev13_kopf / chk_rev13_kopf2", "kleinste Luft", "Lage / Gegenstück"), fs=4.0, rh=5.6)
    s.note(14, y - 8, ["Bewertung:", "• Platte und Träger zusammen 92 g leichter; die erste Eigenfrequenz der Kopfstruktur sinkt um ca. 5 % (110 → 104 Hz) und bleibt weit über den",
                       "  Riemen / Schrittmotoren (39 … 58 Hz, DYNAMIK / KRAFTSTUDIE v12) – die bestimmen die Maschine. Weniger bewegte Masse hebt diese um ca. 3 … 4 %.",
                       "• Gelenkböcke ohne Kleber: Lage über 2 Stifte je Bock (hinten 35 mm Abstand) – wiederholgenau beim Tausch; Zugkräfte im Arm übertragen die M3 (je 2,9 kN Vorspannkraft).",
                       "• Umriss liegt innerhalb v12 → Docks, Arme, Werkzeugwechsel wie geprüft. Wangen und Lager der Kreuzgelenke sind geometrisch unverändert.",
                       "Offen / vor der CAD-Freigabe: Gewindeeinsätze ja / nein; Tragzahlen MR74 / 685 (aus v12 offen); Fertigung der Fachwerkfenster beim CFK-Lieferanten anfragen",
                       "(Mindeststeg 5 bei 7 mm Dicke); Kopf und Bett zugleich geneigt (aus v12 offen)."], fs=4.0, lh=4.2)
    return s
M = H.M
SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7, blatt8, blatt9]
if __name__ == "__main__":
    sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(OUT, "D5X-TC_v13_Entwurf_Bett_Riementrieb_Kopf.pdf" if len(list(sel)) == TOT else "rev13_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1]().save(pdf, os.path.join(OUT, f"rev13_blatt{i}.png")); print("Blatt", i, flush=True)
    print(fn)
