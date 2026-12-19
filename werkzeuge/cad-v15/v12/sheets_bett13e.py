"""D5X-TC Entwurf v13e - Bettgelenke mit wenigen Sonderteilen (BK quer), Strebe, Kugelbock, Anschlagstifte PEI-Blech, Bettmotor.
   D5X_VAR=v12 python3 -m v12.sheets_bett13e [Blattnummern]  ->  v12/out/D5X-TC_v13e_Bettgelenke.pdf"""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Polygon, Circle
from v7 import cad7 as C7
from . import frame12 as F, dwg12 as D, bett13e as E, bed12 as B, gelenk3d12 as G3
from .dwg12 import view, PM
from .norm12 import loc, box, cyl
from v5 import rend5 as R

TOT = 3; NR = "D5X-13E-E"; OUT = F.OUT; M = C7.M
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC Entwurf v13e  |  Bettgelenke mit wenigen Sonderteilen", status="Entwurf v13e – Studie mit Machbarkeitsprüfung, CAD v12 unverändert", date="2026-12-02", **k)
def c_(v):
    if isinstance(v, (int, float)): return f"{v:.1f}".replace(".", ",") if abs(v - round(v)) > 0.04 else f"{round(v):d}"
    return str(v)
J = E.load()
COL = dict(Stern="#9AA3AD", Platte="#7C8590", Blech="#E2C36B", Kugelbock="#B9C4D0", Kugel="#D9DCE0", Passscheiben="#8D939A", Schraube="#4A4F57", Scheibe="#8D939A",
           Strebe="#8FB0E0", Lager608="#6D7C8C", Gehaeuse="#B9C4D0", Haltering="#C99A45", Sitzring="#EADBA0", Wellfeder="#6D7C8C", Schlitten="#A7B8CF", Stift="#4A4F57",
           Spindel="#C8CCD2")
def col(nm):
    for k, v in COL.items():
        if nm.startswith(k): return v
    return "#CCCCCC"
def parts(P, keep=None):
    out = []
    for p in P:
        if keep and not keep(p): continue
        out.append(dict(name=p["name"], shape=p["shape"], col=col(p["name"]), alpha=1.0))
    return out
def leg_extreme(i=2):
    best = (0, 0.0)
    for az in range(0, 360, 5):
        bd = E.BED.solve(float(az), 30.0, 0.0); b = E.bein(bd, i); a = E.ang(b["ex"], b["tb"])
        if a > best[1]: best = (az, a)
    return best

# ====================================================================== Blatt 1: Aufbau je Bein
def blatt1():
    s = Sheet("Bettgelenk BK quer – Aufbau je Bein", NR + "-01", "1 : 1,5 / 1 : 2", 1, TOT, "BK quer zur Strebe (gleiche Teile wie Kopf / Arme), Strebe mit 2 x 608-2Z, Kugelbock am Stern")
    i = 2; n = "C"
    bd0 = E.BED.solve(0.0, 0.0, 0.0); P0 = E.aufbau(bd0, legs=(i,), bett=True); b0 = E.bein(bd0, i)
    keep = lambda p: p.get("leg", i) == i and not p["name"].startswith(("Platte", "Blech", "Stift_0", "Stift_1", "Spindel"))
    S = b0["S"]; ref = S + np.array([0, 0, -40.0])
    V = view(s, 88, 178, 0.9, R.iso(-58, 22), ref, (-70, 70), (-78, 62), parts(P0, keep), label="① Bein C, Bett eben (Bettplatte und Spindel ausgeblendet), 1 : 1,1")
    Rt, _ = F.tower_frame(n); Ra = E.arm_frame(np.eye(3) @ (C7.RZ @ bd0["R"]), i); pb = C7.RZ @ bd0["p"]
    A = lambda q: pb + Ra @ np.asarray(q, float)
    V.leader(A((275, -18, -9)), 62, 2, "Kugelbock 6082 (Flachstange,\n2 x M5 von unten durch den Lappen)", fs=3.3)
    V.leader(A((250, -20, -42)), 44, -26, "Bettstern v12 + Lappen bis R 286\n(gleiche Platte 10)", fs=3.3)
    V.leader(S + b0["ex"] * 6 + np.array([0, 0, 9.0]), 66, -6, "Gehäuse + Haltering BK\n(wie Arme), quer liegend", fs=3.3)
    V.leader(S, 70, -16, "Kugel Ø 16 an M5 aus dem Bock,\nPasscheiben DIN 988 5 x 10", fs=3.3)
    V.leader(b0["ph"] + b0["ex"] * E.XS + b0["e"] * 45, 50, -10, "Strebe 7075 (einziges neues\nSonderteil je Bein)", fs=3.3)
    V.leader(b0["ph"] + b0["ex"] * (E.XS + 15), 40, -6, "Gabel am Schlitten, Stift 8 m6 x 30,\n2 x 608-2Z im Strebenauge", fs=3.3)
    az, a = leg_extreme(i); bd = E.BED.solve(float(az), 30.0, 0.0); P1 = E.aufbau(bd, legs=(i,), bett=True); b1 = E.bein(bd, i)
    view(s, 322, 178, 0.9, R.iso(-58, 22), b1["S"] + np.array([0, 0, -40.0]), (-70, 70), (-78, 62), parts(P1, keep),
         label=f"② Bein C bei 30° Bettneigung quer zur Drehachse – Gelenk {c_(a)}° geschwenkt")
    # Schema (Draufsicht entlang der Bettnormale, ebenes Bett)
    s.text(15, 115, "③ Schema in der Ebene durch die Kugelmitte (Blick von oben, Bett eben), 2 : 1", 6.2, bold=True)
    o = np.array([78.0, 78.0]); k = 2.0
    def rect(x0, x1, y0, y1, fc, hatch=None, z=10): s.ax.add_patch(Polygon((np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)]) * k + o), closed=True, fc=fc, ec="k", lw=0.35, hatch=hatch, zorder=z))
    rect(-E.FACE - 14, -E.FACE, -14, 14, COL["Kugelbock"], "////")
    rect(-E.FACE, -E.FACE + E.SHIM_T, -5, 5, COL["Passscheiben"])
    rect(-E.FACE - 15, -E.FACE - 14, -5, 5, COL["Scheibe"]); rect(-E.FACE - 20, -E.FACE - 15, -4.25, 4.25, COL["Schraube"]); rect(-E.FACE - 15, -1.5, -2.5, 2.5, "#8D939A", z=11)
    s.ax.add_patch(Circle(tuple(o), 8 * k, fc=COL["Kugel"], ec="k", lw=0.35, zorder=12))
    p = G3.BVAR["BK"]; Rb_, gam = p["Rb"], p["gam"]; ro, rh, zt = Rb_ + 3.0, Rb_ + 1.8, Rb_ * 0.55
    for sg in (-1, 1):
        rect(-0.6, 4.5, sg * (Rb_ + 0.15), sg * ro, COL["Haltering"], "\\\\\\\\", 13); rect(4.5, zt + 9.0, sg * (Rb_ + 0.15), sg * rh, COL["Gehaeuse"], "////", 13)
    rect(zt + 4.0, zt + 9.0, -(Rb_ + 0.15), Rb_ + 0.15, COL["Gehaeuse"], "////", 13); rect(E.ZAP[0], E.ZAP[1], -4, 4, COL["Gehaeuse"], "////", 14)
    rect(E.ZAP[0], E.ZAP[1], -7, 7, COL["Strebe"], None, 12)
    s.ax.plot([o[0] - 40 * k, o[0] + 32 * k], [o[1], o[1]], color="0.35", lw=0.25, ls=(0, (9, 2, 1.5, 2)), zorder=30)
    def dim(x0, x1, y, t):
        s.ax.annotate("", xy=(o[0] + x0 * k, o[1] + y * k), xytext=(o[0] + x1 * k, o[1] + y * k), arrowprops=dict(arrowstyle="<|-|>", lw=0.25, mutation_scale=3), zorder=40)
        s.text(o[0] + (x0 + x1) / 2 * k, o[1] + y * k + 1.4, t, 3.4, ha="center")
    dim(-E.FACE, 0, -17, c_(E.FACE)); dim(-E.FACE, -E.FACE + E.SHIM_T, 9, f"Paket {c_(round(E.SHIM_T, 1))}"); dim(0, E.ZAP[1], -17, c_(E.ZAP[1])); dim(E.ZAP[0], E.ZAP[1], 11, "Zapfen Ø 8 x 12")
    s.text(o[0] - 18.5 * k, o[1] + 15.2 * k, "Kugelbock", 3.5, ha="center"); s.text(o[0] + 19.4 * k, o[1] - 12 * k, "Strebe", 3.5, ha="center")
    s.text(o[0] + 6 * k, o[1] + 14.5 * k, "Haltering / Gehäuse", 3.5, ha="center"); s.text(o[0] + 2, o[1] - 30, "Achse = Drehachse des Schlittens (Turm-Tangente)", 3.3)
    rows = [("Kaufteil", "Kugel Ø 16 Edelstahl, Gewinde M5", "1", "gleich Kopf / Arme"),
            ("Normteil", "ISO 4762 M5 x 25 12.9, Scheibe ISO 7089 M5", "1 + 1", "Loctite 243"),
            ("Normteil", "Passscheiben DIN 988 5 x 10 (Paket ≈ 3,9)", "~4", "stellen die Kugelmitte genau ein"),
            ("Kaufteil", "Wellfeder (Bett: ≥ 80 N Vorspannung)", "1", "gleiche Einbaumaße wie Arme"),
            ("Drehteile", "Gehäuse Alu + Haltering CuSn8 (BK)", "1 + 1", "gleiche Zeichnung wie Arme"),
            ("Drucken / Kauf", "Sitzring iglidur bzw. PEEK", "1", "Bett: PEEK gedreht (Wärme)"),
            ("Normteil", "Rillenkugellager 608-2Z, Zylinderstift ISO 8734 8 x 30", "2 + 1", "Passscheiben DIN 988 8 x 14"),
            ("Normteil", "2 x ISO 4762 M5 x 16 (Bock), Gewindestift ISO 4026 M4 x 5", "2 + 1", "Zapfen + Loctite 638"),
            ("Sonderteil", "Strebe 7075 (Blatt 2)", "1", "neu"),
            ("Halbzeug", "Kugelbock 6082, Flachstange gesägt + 3 Bohrungen", "1", "neu, ohne Fräsen"),
            ("geändert", "Bettstern (Lappen), Bettschlitten (Gabel versetzt)", "–", "ohnehin Sonderteile")]
    y = s.table(160, 108, (20, 84, 12, 52), rows, header=("Art", "Teil je Bein (3 Beine)", "Stk.", "Bemerkung"), fs=3.3, rh=4.1)
    s.note(160, y - 3, ["Entfallen gegenüber v12 je Bein: Gabelbock, Kreuzstück 42CrMo4, Strebengabel, alte Strebe, 2 Distanzringe (6 Sonderteile),",
                        "4 x 686-2Z, 2 x 688-2Z, 5 Sicherungsringe.  Sonderteile Bettgelenke: v12 6 Zeichnungen / 18 Teile → v13e 2 / 6."], fs=3.3, lh=3.1)
    return s

# ====================================================================== Blatt 2: Sonderteile
def blatt2():
    s = Sheet("Strebe, Kugelbock, Änderung Stern und Schlitten", NR + "-02", "1 : 1", 2, TOT, "Neue Sonderteile: Strebe (7075) und Kugelbock (Flachstange); Stern / Schlitten geändert")
    sb = E.strebe13e(); P = [dict(name="Strebe", shape=sb, col=COL["Strebe"], alpha=1.0)]
    V = view(s, 70, 194, 1.0, PM((1, 0, 0), (0, 0, 1)), (19.4, 0, 45), (-30, 30), (-62, 62), P, label="① Strebe – Ansicht quer zur Drehachse, 1 : 1")
    V.dim((E.XS - 9, 0, -15), (E.XS + 9, 0, -15), -6, "h", "18"); V.dim((E.ZAP[0], 0, E.LS), (E.ZAP[1], 0, E.LS), 10, "h", "12")
    V.dim((E.XS + 9, 0, 0), (E.ZAP[1], 0, E.LS), 10, "v", "90 (Drehachse – Kugelmitte)")
    V.leader((E.XS, 0, 0), -26, -6, "Bohrung 22 H7, Bund Ø 20 x 4,\n2 x 608-2Z (O-Anordnung, über\nPassscheiben leicht vorgespannt)", fs=3.2)
    V.leader((E.ZAP[0] + 6, 0, E.LS + 7), -30, 8, "Kopf Ø 14, Bohrung 8 H7 x 12\n(Zapfen Gehäuse, Loctite 638),\nGewindestift M4 von oben", fs=3.2)
    V.leader((E.XS, 0, 45), 14, 0, "Schaft 12 x 12", fs=3.2)
    view(s, 170, 194, 1.0, PM((0, 1, 0), (0, 0, 1)), (19.4, 0, 45), (-22, 22), (-62, 62), P, label="② Blick entlang der Drehachse")
    # Kugelbock
    kb = E.kugelbock(); Pk = [dict(name="Kugelbock", shape=kb, col=COL["Kugelbock"], alpha=1.0)]
    V2 = view(s, 262, 196, 1.3, PM((1, 0, 0), (0, 0, 1)), (270, 0, -20), (-20, 20), (-16, 16), Pk, label="③ Kugelbock – Ansicht von der Kugel her, 1,3 : 1")
    V2.dim((E.KB["x0"], 0, -B.ES), (E.KB["x1"], 0, -B.ES), -6, "h", "28"); V2.dim((E.KB["x1"], 0, -B.ES), (E.KB["x1"], 0, E.KB["z1"]), 6, "v", c_(E.KB["z1"] + B.ES))
    V2.dim((270, 0, -B.ES), (270, 0, M.BED_ZS), -30, "v", c_(M.BED_ZS + B.ES)); V2.leader((270, 0, M.BED_ZS), 22, 10, "Ø 5,5 durch (Kugelschraube)", fs=3.2)
    V3 = view(s, 350, 196, 1.3, PM((0, 1, 0), (0, 0, 1)), (270, -18, -20), (-12, 12), (-16, 16), Pk, label="④ Seitenansicht")
    V3.dim((270, E.KB["y0"], -B.ES), (270, E.KB["y1"], -B.ES), -6, "h", "14"); V3.leader((270, -18.5, -B.ES), 12, -8, "2 x M5 x 10 von unten", fs=3.2)
    # Stern
    st = E.stern13e(); Ps = [dict(name="Stern", shape=st.intersect(box(150, 300, -60, 60, -60, 0)), col=COL["Stern"], alpha=1.0), dict(name="Kugelbock", shape=kb, col=COL["Kugelbock"], alpha=1.0)]
    V4 = view(s, 90, 74, 0.85, "top", (240, 0, -40), (-70, 60), (-40, 40), Ps, label="⑤ Sternarm (Arm-System) mit Lappen und Kugelbock, 1 : 1,2")
    V4.dim((B.R_ARM, -28, -40), (E.LAP["x1"], -28, -40), -8, "h"); V4.leader((262, -18.5, -32.8), -20, -16, "2 x Ø 5,5 (statt 4 x Gabelbock)", fs=3.2)
    V4.leader((270, 0, -32.8), 14, 14, "Kugelmitte R 270", fs=3.2)
    # Gabel am Schlitten
    gb = E.gabel13e(); Pg = [dict(name="Schlitten", shape=gb, col=COL["Schlitten"], alpha=1.0)]
    V5 = view(s, 262, 74, 1.0, "top", (E.XS, E.Y_HNG - 12, 0), (-40, 40), (-26, 44), Pg, label="⑥ Gabel am Bettschlitten (Turm lokal, Draufsicht), 1 : 1")
    V5.dim((E.XS - 15.2, E.Y_HNG, 0), (E.XS + 15.2, E.Y_HNG, 0), 14, "h", "30,4"); V5.dim((0, E.Y_HNG, 0), (E.XS, E.Y_HNG, 0), 22, "h", c_(E.XS))
    V5.leader((E.XS, E.Y_HNG, 0), 30, 8, "Stift ISO 8734 8 m6 x 30 (Presssitz in beiden Wangen)", fs=3.2)
    s.note(196, 46, ["Die Drehachse des Schlittens ist eine Linie – wo das Strebenauge auf ihr sitzt, ändert die Kinematik nicht.",
                     "Deshalb rückt die Gabel um 19,4 zur Seite, die Strebe bleibt gerade und trägt das Gehäuse in Achsrichtung.",
                     "Mutternsitz für Steigung 10 und die übrigen Maße des Schlittens folgen mit der CAD-Freigabe."], fs=3.2, lh=3.0)
    return s

# ====================================================================== Blatt 3: PEI-Anschlag, Werte, Pruefung, Motor
def blatt3():
    s = Sheet("Anschlag PEI-Blech, Werte, Prüfung, Bettmotor", NR + "-03", "1 : 3,3", 3, TOT, "2 Anschlagstifte hinten, Rechnung und Prüfung der Bettgelenke, Motor Bett")
    Pb = [dict(name="Platte", shape=E.platte13e(), col=COL["Platte"], alpha=1.0), dict(name="Blech", shape=E.blech13e(), col=COL["Blech"], alpha=1.0)] + \
         [dict(name=f"Stift_{k}", shape=sh, col="#202020", alpha=1.0) for k, sh in enumerate(E.stifte())]
    Rz = np.array([[0, -1, 0], [1, 0, 0], [0, 0, 1.0]])                          # Bett-System -> Blatt: hinten (Turm C) nach oben
    Pw = [dict(p, shape=p["shape"].moved(loc(Rz))) for p in Pb]
    V = view(s, 92, 186, 0.3, "top", (0, 0, 0), (-240, 240), (-240, 240), Pw, label="① Bett von oben (hinten = Turm C oben, Tür unten), 1 : 3,3")
    for a in E.PIN_A:
        q = Rz @ (E.PIN_R * E.u3(a)); V.leader((q[0], q[1], 0), 16 if q[0] > 0 else -16, 10, "Stift ISO 8734 3 m6 x 8", fs=3.1)
    q = Rz @ (225 * E.u3(180.0)); V.leader((q[0], q[1], 0), 18, -6, "Grifflasche vorn mittig", fs=3.1)
    Rk = Rz @ np.column_stack([E.u3(30.0), np.cross(E.EZ, E.u3(30.0)), E.EZ]); c = Rk @ np.array([E.PIN_R, 0, 0])
    V2 = view(s, 205, 215, 3.0, PM(Rk[:, 0], Rk[:, 1]), c, (-9, 9), (-7, 7), Pw, label="② Kerbe und Stift, 3 : 1")
    V2.dim(Rk @ np.array([E.PIN_R, -1.6, 0]), Rk @ np.array([E.PIN_R, 1.6, 0]), -14, "v", "3,2")
    s.note(178, 182, ["Blech nach hinten schieben, bis beide Kerben an den Stiften anliegen –",
                      "Lage und Drehung sind damit festgelegt; Magnete halten wie bisher.",
                      f"Stifte R {c_(E.PIN_R)} bei ±30° um hinten, {c_(E.PIN_UP - B.T_SH)} über der PEI-Oberfläche,",
                      "5 mm außerhalb der Druckfläche Ø 420; Abstand zu den Magneten ≥ 24 mm.",
                      "Blech symmetrisch zur Mitte → beidseitig nutzbar (glatt / strukturiert).",
                      "Kerben und Lasche werden beim Blech (Sondermaß Ø 440) mitbestellt."], fs=3.3, lh=3.1)
    w = J.get("winkel_30", {}); kf = J.get("kraft", {}); g = J.get("grenze_bett", {}); pr = J.get("pruefung", {})
    need = w.get("quer_max_grad", 30.0); lim = g.get("anschlag_grad", 41.5)
    rows = [(f"Schwenkwinkel BK quer ({w.get('quer_lagen', 2595)} Lagen, Bett bis 30°)", f"{c_(need)}°"), ("dasselbe Gelenk längs zur Strebe (beste feste Achse)", f"{c_(w.get('laengs_beste_achse_grad', 60.9))}° – geht nicht"),
            ("Anschlag (Haltering an Schraube / Passscheiben)", f"{c_(lim)}° → Reserve {c_(lim - need)}°"),
            ("Strebe Druck / Zug höchstens (9,3 kg, +1 m/s²)", f"{c_(kf.get('strebe_druck_max_N', 107))} / {c_(kf.get('strebe_zug_max_N', 6))} N"),
            ("Last längs der Gehäuseachse (Halterand 261 N)", f"{c_(kf.get('quer_laengs_gehaeuse_max_N', 35))} N"),
            ("Schraube M5 an der Bockfläche, 107 N quer (12.9)", "≈ 190 MPa (Rp 1080)"),
            ("Lager 608-2Z (C0 1370 N), je Lager", f"≈ {c_(kf.get('quer_laengs_gehaeuse_max_N', 35) * 90 / 11 + kf.get('strebe_druck_max_N', 107) / 2)} N")]
    y = s.table(15, 92, (90, 46), rows, header=("Rechnung (bett13e.py)", "Wert"), fs=3.3, rh=4.0, align=("left", "right"))
    mn = pr.get("min", {}); hp = pr.get("hoechster_punkt_bett_z", None)
    def m_(k): v = mn.get(k); return f"{c_(v[0])} mm" if v else "–"
    rows = [("Lagen", f"eben + 15/20/25/30° in 12 Richtungen ({len(pr.get('lagen', []))})"),
            ("Strebe → Bett (Stern, Bock, Platte)", m_("strebe->bett")), ("Strebe → Kugelschraube / Passscheiben", m_("strebe->kugel")),
            ("Gehäuse / Haltering → Bett", m_("gehaeuse->bett")), ("Gehäuse / Haltering → Schraube, Passscheiben", m_("gehaeuse->kugel")),
            ("Strebenauge → Gabel (Spalt für Passscheiben)", m_("strebe->schlitten")), ("Strebenschaft → Schlitten (stärkste Strebenneigung)", f"{c_(J.get('schaft', {}).get('schaft_min_mm', 0))} mm"), ("Lager → Bett", m_("lager->bett")),
            ("Bett / Bock → Schlitten, Spindel", f"{m_('bett->schlitten')} / {m_('bett->spindel')}"),
            ("höchster Punkt von Strebe / Gehäuse im Bett-System", f"{c_(hp)} (unter der Druckebene)" if hp is not None else "–")]
    s.table(158, 92, (86, 70), rows, header=("Kollisionsprüfung (exakte Körper)", "kleinste Luft"), fs=3.3, rh=4.0, align=("left", "right"))
    s.note(15, y - 4, ["Bettmotor: Steigung 10 ist nicht selbsthemmend – stromlos sinkt das Bett ab (Halten 0,076 Nm je Motor). v12 hatte deshalb Bremsmotoren.",
                       "Einen NEMA 17 mit 3 A UND Bremse gibt es als Katalogteil nicht; die Kraken gibt es nur mit langer Welle (S37 / S55).",
                       "Vorschlag: StepperOnline 17BK05-07 – 0,72 Nm (Kraken 0,78), Welle 5 x 24, Federkraftbremse 0,5 Nm / 24 V, 2 A → läuft an den TMC2209.",
                       "Alternative ohne Bremse: Kraken S37 auch am Bett (3 A, TMC5160/2160 nötig) – dann sinkt das Bett beim Abschalten."], fs=3.3, lh=3.1)
    return s

BL = {1: blatt1, 2: blatt2, 3: blatt3}
if __name__ == "__main__":
    nums = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(BL)
    fn = os.path.join(OUT, "D5X-TC_v13e_Bettgelenke.pdf")
    with PdfPages(fn) as pdf:
        for nb in nums:
            s = BL[nb](); s.save(pdf, os.path.join(OUT, f"v13e_blatt{nb}.png")); print("Blatt", nb, flush=True)
    print(fn)
