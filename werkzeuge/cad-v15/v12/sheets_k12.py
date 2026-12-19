"""D5X-TC v12 - Konzeptzeichnung mit Machbarkeitspruefung.   D5X_VAR=v11 python3 -m v12.sheets_k12 [Blattnummern]"""
import os, sys, json, math
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from v11 import frame11 as F, chamber11 as K, elec11 as E, bed11 as B, head11 as H, spool11 as S, total11 as T, dwg11 as D
from v11.dwg11 import view, PM, single
from v11.norm11 import loc, box, cyl
from v5 import rend5 as R
from v7 import cad7 as C7
from . import konzept12 as Q

TOT = 7; NR = "D5X-12-K"; EZ = np.array([0, 0, 1.0]); OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
NEU = "#C05A12"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Konzept zur Freigabe (Änderungen gegenüber v11)", status="Konzept – Hüllkörper, noch keine Fertigungsgeometrie", **k)
def bbx(p): return p["shape"].BoundingBox()
def rect(V, pts, color="k", lw=0.5, ls="-"):
    q = np.array([V.p2(p) for p in pts] + [V.p2(pts[0])]); V.ax.plot(q[:, 0], q[:, 1], color=color, lw=lw, ls=ls, zorder=75)
def grey(P, c="#D8DBDF"): return [dict(p, col=c) for p in P]

def blatt1(alt, neu):
    s = Sheet("Übersicht der Änderungen v12", NR + "-01", "1 : 12,5", 1, TOT, "orange / farbig = neu oder versetzt; grau = unverändert aus v11")
    P = grey(alt) + neu; lo, hi = T.bbox(alt + neu); zc = (lo[2] + hi[2]) / 2; k = 0.08
    V = view(s, 96, 160, k, R.iso(-38, 20), (0, -30, zc), 900, 1150, P, label="von vorn links")
    V.leader((0, Q.BY[0], 900), -60, 100, "Filamentbox: 4 Abteile zu je 2 Spulen,\neigene Heizung / Lüfter / Silikagel,\nmotorisierter Einzug (Blatt 2)", fs=3.5)
    V.leader((Q.D1[0], K.Y_FF, Q.D1[1]), 26, 44, "Display bündig vorn oben (Blatt 6)", fs=3.5)
    V.leader((-470, -100, 100), -10, -60, "Seiten unten klar:\nDoppelscheibe PC (Blatt 4)", fs=3.5)
    V.leader((0, -300, K.Z_FL + 100), 20, -70, "Teilewanne 480 x 242 x 110 (Blatt 4)", fs=3.5)
    V = view(s, 252, 160, k, R.iso(142, 20), (0, 60, zc), 900, 1150, P, label="von hinten rechts")
    V.leader((0, 640, 600), 46, 20, "E-Box an der Rückwand", fs=3.5); V.leader((Q.DUCT[0], 640, 1270), 30, 46, "Abluftfilter an der Rückwand", fs=3.5)
    V.leader((470, 0, 100), -30, -84, "Seite rechts: keine Anbauten mehr", fs=3.5)
    V = view(s, 352, 200, k * 0.8, "top", (0, (lo[1] + hi[1]) / 2, 0), 640, 720, P, label="von oben, 1 : 15,6")
    V.dim((lo[0], lo[1]), (hi[0], lo[1]), -6, "h", text=f"{hi[0] - lo[0]:.0f}"); V.dim((hi[0], lo[1]), (hi[0], hi[1]), 6, "v", text=f"{hi[1] - lo[1]:.0f}")
    s.table(286, 118, (50, 28, 36), [("Breite über alles", "1147", f"{hi[0] - lo[0]:.0f}"), ("Tiefe über alles", "1196", f"{hi[1] - lo[1]:.0f}"), ("Höhe über alles", "1886", f"{hi[2] - lo[2]:.0f}  (mit INDX +15: −15)"),
                                     ("E-Box / Filter", "Seiten", "Rückwand"), ("Spindeln Bett", "seitlich (±68 / 10)", "mittig (0 / 78)"), ("Filamentbox", "1 Raum, 8 Spulen", "4 Abteile à 2 Spulen"),
                                     ("Teilewanne", "254 x 50 x 50", "480 x 242 x 110")], header=("", "v11", "v12 (Konzept)"), fs=3.6, rh=4.6)
    s.note(22, 52, ["Geprüft: 83 Konzeptkörper gegen das v11-Modell in 10 Stellungen von Kopf und Bett (eben, 4 x Bett gekippt 15°, Kopf + Bett gekippt, Kopf unten / Ecke / gekippt an der Tür / hinten): keine Durchdringung.",
                    "Konzeptkörper sind Hüllkörper mit den geplanten Hauptmaßen. Bohrbilder, Halter, Dichtungen, Kabel und alle Gewinde (Einschmelzgewinde in Druckteilen, Blatt 7) entstehen erst in der CAD-Version nach deiner Freigabe."], "Stand der Prüfung", fs=3.6, lh=3.6)
    return s

def blatt2(alt, neu):
    s = Sheet("Filamentbox mit 4 Trockenabteilen", NR + "-02", "1 : 4 / 1 : 2,5", 2, TOT, "Außenmaß wie v11 (780 x 280 x 235); je Abteil 2 Spulen, Heizmodul, Lüfter, Silikagel-Schublade, eigener Deckel")
    bx = [p for p in neu if p["grp"] == "Filamentbox"]; ctx = grey([p for p in alt if p["name"] in ("Ring_vorn_1080", "Traegerholm_Spuleneinheit_805", "Aussenblech_vorn_oben", "Innenblech_vorn_oben", "Daemmplatte_vorn_oben")])
    k = 0.25
    V = view(s, 118, 222, k, "front", (0, 0, 942), 420, 135, [p for p in bx if p["name"] != "Filamentbox_Wanne"], label="von vorn (Wanne ausgeblendet), 1 : 4")
    rect(V, [(Q.BX[0], 0, Q.BZ[0]), (Q.BX[1], 0, Q.BZ[0]), (Q.BX[1], 0, Q.BZ[1]), (Q.BX[0], 0, Q.BZ[1])], lw=0.6)
    for i, cx in enumerate(Q.CH_X0): V.dim((cx, 0, Q.BZ[1]), (cx + Q.CH_W, 0, Q.BZ[1]), 5, "h", text=f"Abteil {i + 1}: 160")
    V.dim((Q.BX[0], 0, Q.BZ[0]), (Q.BX[1], 0, Q.BZ[0]), -7, "h", text="780"); V.dim((Q.BX[0], 0, Q.BZ[0]), (Q.BX[0], 0, Q.BZ[1]), -6, "v", text="235")
    V.dim((Q.SP_X[0], 0, Q.Z_SP), (Q.SP_X[1], 0, Q.Z_SP), 0, "h", text="75")
    V.leader((Q.CH_X0[1] - 6, 0, 1000), 6, -52, "Trennwand 12\n(Blech / Dämmung / Blech)", fs=3.4); V.leader((Q.CH_X0[2] + 80, 0, 850), 10, -24, "Heizmodul PTC + Lüfter\n(hinten unten)", fs=3.4)
    V.leader((Q.CH_X0[0] + 80, 0, 845), -30, -22, "Silikagel-Schublade\n(von vorn)", fs=3.4); V.leader((Q.SP_X[7] + 30, 0, 1000), 26, 16, "Einzug mit Motor", fs=3.4)
    V.leader((Q.BX[1] - 20, 0, 930), 14, -30, "Endfach: Platine", fs=3.4)
    V = view(s, 128, 104, k, "top", (0, (Q.BY[0] + Q.BY[1]) / 2, 0), 420, 160, [p for p in bx if not p["name"].startswith("Deckel")] + ctx, label="von oben (Deckel ausgeblendet), 1 : 4")
    V.dim((Q.BX[0], Q.BY[0]), (Q.BX[0], Q.BY[1]), -6, "v", text="280"); V.leader((Q.SP_X[2], Q.BY[1] + 14, 0), 8, 20, "8 Auslässe → Schlauchhalter\n(x = ±48,5 / ±123,5 / ±220,5 / ±295,5)", fs=3.4)
    x4 = Q.CH_X0[3]; side = [p for p in bx if p["name"] not in ("Filamentbox_Wanne", "Elektronikfach_Platine", "Trennwand_4", "Trennwand_3") and bbx(p).xmin >= x4 - 1 and bbx(p).xmax <= x4 + Q.CH_W + 40]
    k2 = 0.4; V = view(s, 316, 190, k2, "right", (0, (Q.BY[0] + Q.BY[1]) / 2 + 20, 942), (-175, 185), 150, side + ctx, flt=lambda p: bbx(p).xmax > x4, label="Schnitt durch ein Abteil, von rechts, 1 : 2,5")
    rect(V, [(0, Q.BY[0], Q.BZ[0]), (0, Q.BY[1], Q.BZ[0]), (0, Q.BY[1], Q.BZ[1]), (0, Q.BY[0], Q.BZ[1])], lw=0.6); rect(V, [(0, Q.BY[0], Q.Z_TUB), (0, Q.BY[1], Q.Z_TUB)], lw=0.4, ls="--")
    V.leader((0, Q.BY[1] - 34, 1010), -20, 34, "Einzug: Filament von der Spule nach oben,\nDoppelrad, Umlenkung zum Auslass z 1015", fs=3.4); V.leader((0, Q.BY[1] - 40, 852), 16, -28, "Heizmodul: Luft unter den\nSpulen nach vorn, oben zurück", fs=3.4)
    V.leader((0, Q.BY[0] + 24, 850), -14, -30, "Silikagel 150 x 52 x 42", fs=3.4); V.leader((0, Q.Y_SP, Q.Z_SP), -40, 44, "Spule Ø 200 x 67\nauf 2 Rollen", fs=3.4); V.leader((0, Q.BY[1] + 14, 1045), 14, 22, "Schlauchhalter\n(wie v11)", fs=3.4)
    V.leader((0, Q.BY[0] + 60, 1040), -34, 18, "Deckel je Abteil, PC klar", fs=3.4)
    s.note(232, 100, ["Aufbau: Wanne aus Alublech, außen gedämmt; 3 Trennwände + 2 Endwände je 12 mm (Blech 2 / Dämmung 8 / Blech 2). 4 Deckel einzeln zu öffnen → die anderen Abteile bleiben warm und trocken.",
                      "Je Abteil: PTC-Heizmodul ca. 100 W mit Lüfter 40 x 40, Temperatur- / Feuchtesensor, Übertemperaturschalter; Regelung je Abteil getrennt (z. B. 50 °C PLA, 65 °C PETG, 80 – 90 °C PA / PC).",
                      "Silikagel: Schublade je Abteil in der Frontwand, ohne Öffnen des Deckels wechselbar (ca. 0,3 l ≈ 200 g Kugeln), mit Dichtung und Magnetverschluss.",
                      "Einzug: je Spule ein Antrieb hinten oben (Schrittmotor flach, Wicklung Klasse H, + Doppelrad) mit Filamentsensor; fördert zum Tool, läuft beim Drucken mit und zieht beim Entladen zurück.",
                      "Platz geprüft: Spule Ø 200 lässt hinten oben 60 x 80 (Einzug), hinten unten 73 x 50 (Heizmodul) und vorn unten 56 x 46 (Silikagel) frei; alle Körper kollisionsfrei.",
                      "Offen für die CAD-Version: Motor bei 85 °C Abteiltemperatur (Datenblatt prüfen, sonst Motor außerhalb des Abteils), zweite Treiberplatine für 8 Einzüge, Spulenmaterial bei > 70 °C,",
                      "Schlauchstudie mit den neuen Auslasspositionen (ändern sich um höchstens 27 mm)."], "Funktion und Prüfung", fs=3.5, lh=3.5)
    return s

def blatt3(alt, neu, altT, neuT):
    s = Sheet("Bettantrieb – Spindel mittig vor dem Turm", NR + "-03", "1 : 2,5 / 1 : 4", 3, TOT, "Spindel, Mutter, Drehgelenk und Kugel liegen in der Mittelebene des Turms: kein Kippmoment mehr um die Radialachse")
    R_, t_ = F.tower_frame("C"); ex, ey = R_[:, 0], R_[:, 1]; c0 = F.tw("C", (0, 0, 0)); q = lambda x, y, z: ex * x + ey * y + c0 + EZ * z
    names = ("Bodenplatte", "Bettstern", "Infinity_Bed_Huellkoerper", "Foerderband_Druckflaeche")
    fl = lambda p: p["name"].endswith("_C") or "_C_" in p["name"] or "_C1" in p["name"] or "_C2" in p["name"] or p["name"] in names or p["name"].startswith(("Turm_C", "Schiene_C", "Schienentraeger_C"))
    def tower_view(cx, cy, al, ne, lab):
        P = grey([p for p in al if fl(p) and "Kopf" not in p["name"] and "Wagen" not in p["name"]]) + [p for p in ne if p["grp"] == "Bettantrieb" and p["name"].endswith("_C")]
        return view(s, cx, cy, 0.4, PM(-ey, EZ), q(0, 110, -150), (-200, 120), (-285, 215), P, label=lab)
    V = tower_view(92, 168, alt, neu, "Turm C von der Seite, Bett eben, 1 : 2,5")
    zh = -80.0
    V.dim(q(0, B.Y_HNG, -215), q(0, Q.Y_S, -215), -4, "h", text="52"); V.dim(q(0, Q.Y_S, -215), q(0, 20, -215), -4, "h", text="58")
    V.leader(q(0, Q.Y_S, 40), -26, 26, "Spindel SFU1204 auf der Turmachse,\n78 vor dem Turmursprung (R 322)", fs=3.4); V.leader(q(0, Q.Y_S, zh + 26), 26, 34, "Mutter im Arm des Schlittens", fs=3.4)
    V.leader(q(0, B.Y_HNG, zh), -44, -20, "Drehgelenk R 270", fs=3.4); V.leader(q(0, Q.Y_S, -276), -40, 10, "Festlager FK10", fs=3.4); V.leader(q(0, Q.Y_S, -350), -40, -10, "Laterne + NEMA 17 mit Bremse\n(nicht mehr gedreht)", fs=3.4)
    V = tower_view(240, 168, altT, neuT, "Bett 15° nach hinten gekippt (Schlitten C unten)")
    top = lambda al, ne: grey([p for p in al if (fl(p) or p["name"].startswith(("Innenblech_hinten", "Ring_hinten"))) and bbx(p).zmin < -40 and bbx(p).zmax > -120 and "Bett" != p["name"][:4]]) + [p for p in ne if p["grp"] == "Bettantrieb" and p["name"].endswith("_C") and bbx(p).zmax > -120]
    V = view(s, 366, 214, 0.25, "top", (0, 330, 0), 150, 150, top(alt, neu), label="Schnitt z −80 von oben, 1 : 4")
    V.leader((0, 400 - Q.Y_S, 0), 20, -34, "Spindel mittig", fs=3.4); V.leader((68, 390, 0), 16, 16, "v11: Spindel hier\n(68 seitlich)", fs=3.4, color="0.45")
    V.ax.plot(*np.array([V.p2((68, 390, 0))]).T, marker="x", color="0.45", ms=5, zorder=80)
    s.note(296, 150, ["v11: Spindel 68 neben und 120 hinter dem Drehgelenk → die Mutter zieht außermittig, der Schlitten wird", "    um die Radialachse verdreht (Führungswagen tragen das als Moment).",
                      "v12: Spindel (0 / 78), Drehgelenk (0 / 130), Schienenebene (±25 / 20) – alles symmetrisch zur Turmachse.", "    Es bleibt nur ein Nickmoment (52 mm Hebel), das beide Führungswagen gleich aufnehmen.",
                      "Platz: zwischen Schlittenplatte (y 46) und Gabel (y 119) im Arm; Mutterngehäuse 46 x 46.", "    Abstand Spindel – Bettstern ≥ 31 in allen Kippstellungen; Festlager jetzt 97 vor der Seitenwand (v11: 2,5).",
                      "Motor unter der Bodenplatte sitzt frei im Sockel, die 42,5°-Drehung an Turm A / B entfällt.", "Geprüft in 6 Bettstellungen und 4 Kopfstellungen: keine Durchdringung.",
                      "Folge: Bodenplatte neues Bohrbild (Stand D), Schlitten neu, Laterne / Motor / FK10 / Spindel unverändert."], "Vergleich und Prüfung", fs=3.5, lh=3.5)
    return s

def blatt4(alt, neu):
    s = Sheet("Rückwand, klare Seiten, Teilewanne", NR + "-04", "1 : 12,5 / 1 : 8", 4, TOT, "Seiten ohne Anbauten; unter Ring 500 Doppelscheibe PC 4 / Luft 40 / PC 5")
    P = grey(alt) + neu; k = 0.08
    V = view(s, 70, 180, k, "back", (0, 0, 490), 600, (-950, 960), P, label="von hinten, 1 : 12,5")
    w, h, d, z0 = Q.EBH
    V.leader((0, 650, z0 + 500), -20, -106, "E-Box 400 x 960 x 150\nan Ring 500 / 1080", fs=3.4); V.leader((Q.DUCT[0], 650, 1380), -10, 26, "Abluftfilter 300 x 300 x 140\nam Kopfrahmen, Stutzen Ø 80\nbei x −160 / z 1250", fs=3.4)
    V = view(s, 178, 180, k, "right", (0, -30, 490), 720, (-950, 960), P, label="von rechts")
    V.leader((0, 0, 100), -10, -92, "Seitenfeld unter Ring 500 klar\n(875 x 770, Doppelscheibe)", fs=3.4); V.leader((0, 600, 600), 12, 60, "E-Box", fs=3.4)
    lo, hi = T.bbox(alt + neu); V.dim((0, lo[1], F.Z_CAST), (0, hi[1], F.Z_CAST), -7, "h", text=f"{hi[1] - lo[1]:.0f}")
    cutp = [p for p in P if bbx(p).zmin < -200 < bbx(p).zmax or p["name"] in ("Teilewanne_gross",) or p["name"].startswith(("FK10_12", "Kammerheizer_hinten"))]
    V = view(s, 322, 186, 0.125, "top", (0, 15, 0), 560, (-520, 560), cutp, label="Schnitt z −200 von oben, 1 : 8")
    x0, x1, y0, y1, th = Q.TRAY
    V.dim((x0, y0), (x1, y0), -5, "h", text="480"); V.dim((x1, y0), (x1, y1), 5, "v", text="242"); V.leader((0, (y0 + y1) / 2), -70, -34, "Teilewanne, 110 hoch\n(lose auf dem Boden)", fs=3.4)
    V.leader((Q.HEAT_X, 414), 30, -20, "2 Kammerheizer\nan der Rückwand", fs=3.4); V.leader((0, 322), -60, 20, "Spindeln jetzt vor\nden Türmen", fs=3.4)
    s.note(232, 96, ["Rückwand: E-Box mittig (4 x M8 in die Ringe 500 / 1080 wie bisher), Filter darüber links am Kopfrahmen, Abluftstutzen durch die Rückwand neben Turm C. Kabel aus der E-Box",
                     "gehen direkt nach oben in den Kopfraum (Delta-Motoren, Rechner, CPAP) und nach unten in den Sockel (Bettmotoren) – keine Kabel mehr über die Seiten.",
                     "Kammerheizer von den Seitenwänden an die Rückwand (links / rechts von Turm C, z −250 … −110), damit die klaren Seiten frei bleiben.",
                     "Seiten: unter Ring 500 je eine Doppelscheibe (PC 4 innen, PC 5 außen, 40 Luft) auf denselben Schraubenreihen wie die Bleche; darüber unverändert Blech / Steinwolle / Blech.",
                     "Wärme: die zwei Scheiben (zusammen 1,35 m²) verlieren bei 40 K Übertemperatur rund 100 W mehr als die gedämmte Wand – mit 2 x 400 W Heizung unkritisch.",
                     "Teilewanne: 480 x 242 x 110 (ca. 12 l). Hinterkante 19 mm hinter der Bandkante (Teile fallen sicher hinein), 14 mm Luft zu den Festlagern A / B, mindestens 22 mm zu den Bettschlitten und 27 mm zum Bett in jeder Kippstellung.",
                     f"Außenmaße v12: {hi[0] - lo[0]:.0f} breit (v11: 1147), {hi[1] - lo[1]:.0f} tief (v11: 1196) – die Maschine wird 100 schmaler und 154 tiefer. Alternative: E-Box 120 tief → 30 weniger."], "Erläuterung und Prüfung", fs=3.5, lh=3.5)
    return s

def head_parts(Hv, hose=True):
    M = H.M; h0 = M.H_FRAME; M.H_FRAME = Hv
    try: pl = H.plate(); ca = H.carrier()
    finally: M.H_FRAME = h0
    sh = H.indx("head").moved(loc(H.RS, (0, 0, 31.5))).Solids(); P = []
    for i, so in enumerate(sh):
        if i in (16, 17): continue
        P.append(dict(name=f"indx{i}", shape=so, col="#E8833A" if i in (13, 14, 15) else "#4A4F57", alpha=1.0))
    P.append(dict(name="tool", shape=H.indx("toolh").moved(loc(H.RS, (0, 0, 31.5))), col="#9AA3AD", alpha=1.0)); P.append(dict(name="bow", shape=H.bow(), col="#2F5FB3", alpha=1.0))
    P.append(dict(name="plate", shape=pl, col="#B9C4D0", alpha=1.0)); P.append(dict(name="carrier", shape=ca, col="#8FB0E0", alpha=1.0))
    if hose: P.append(dict(name="hose", shape=cyl((21.5, 0, 136), (23.7 + 0.194 * (Hv + 34 - 147.3), 0, Hv + 34), 10.0).cut(cyl((21.3, 0, 135), (23.7 + 0.194 * (Hv + 35 - 147.3), 0, Hv + 35), 7.5)), col="#F5F5F5", alpha=1.0))
    return P
def blatt5(alt, neu):
    s = Sheet("Kopf – INDX höher in der Platte, CPAP", NR + "-05", "1 : 1,6 / 1 : 2,2", 5, TOT, "Bondtech-CPAP-Kanäle (orange) aus dem Referenzmodell; Schlauchstutzen unter dem Fenster der Platte")
    k = 0.62
    for cx, Hv, lab in ((80, 200.0, "v11: Gelenkebene 200 über der Düse"), (196, 185.0, "v12: Gelenkebene 185 (INDX 15 höher)")):
        P = head_parts(Hv); V = view(s, cx, 170, k, "front", (40, 0, 115), (-90, 100), (-120, 115), P, label=lab)
        V.zlevel(0, -40, 130, "Düse 0", fs=3.2); V.zlevel(Hv, -40, 130, f"Gelenke {Hv:.0f}", fs=3.2); V.zlevel(152.5, -40, 130, "INDX oben 152,5", fs=3.2)
        V.dim((140, 0, 152.5), (140, 0, Hv - 28), 4, "v", text=f"{Hv - 28 - 152.5:.1f}".replace(".", ","))
        if Hv == 200: V.leader((23, 0, 146), -40, 40, "CPAP-Stutzen Ø 15\n(Bondtech, 11° geneigt)", fs=3.3); V.leader((-6, 0, 60), -26, -10, "CPAP-Kanal\nlinks / rechts", fs=3.3); V.leader((60, 0, 185), 30, 20, "Platte 10 + Trägerflansch 8", fs=3.3)
        else: V.leader((34, 0, Hv + 24), 30, 4, "Schlauch ID 15 durch das\nFenster nach oben", fs=3.3); V.leader((66, 0, 120), 16, -22, "Träger 15 kürzer,\nsonst unverändert", fs=3.3)
    M = H.M; pl = [dict(name="plate", shape=H.plate(), col="#B9C4D0", alpha=1.0)]
    V = view(s, 322, 208, 0.45, "top", (48, 0, 0), (-95, 95), 110, pl, label="Gelenkplatte von oben, 1 : 2,2")
    for (x, y, r, t) in ((23.7, 0.0, 7.5, "CPAP"), (48.0, 1.9, 6.2, "Kabel")):
        a = np.linspace(0, 2 * math.pi, 40); q = np.array([V.p2((x + r * math.cos(u), y + r * math.sin(u), 0)) for u in a]); V.ax.plot(q[:, 0], q[:, 1], color=NEU, lw=0.6, zorder=80)
    rect(V, [(-10.2, -16.8, 0), (54.2, -16.8, 0), (54.2, 16.8, 0), (-10.2, 16.8, 0)], color=NEU, lw=0.4, ls="--")
    V.leader((36, 14, 0), 44, 44, "Fenster 34 x 28: CPAP-Schlauch + Kabel;\nauf x 16 … 56 verlängern", fs=3.3); V.leader((-36, 0, 0), -20, -40, "Spalt für den Führungsbogen\n(Werkzeugwechsel)", fs=3.3)
    V.leader((108, 0, 0), 4, -44, "Erleichterung", fs=3.3); V.leader((20, -17, 0), -44, -24, "gestrichelt: Umriss des\nINDX-Aufbaus (z 104 … 152)", fs=3.3, color=NEU)
    sc = [json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), f"scan12_H{h}.json"))) for h in (200, 182, 165, 150)]
    rows = [(f"{d['H']:.0f}", f"{d['kin']['zc'][0]:.0f} … {d['kin']['zc'][1]:.0f}", f"{d['kin']['theta']:.1f}", f"{d['kin']['coneE']:.1f} / {d['kin']['coneC']:.1f}", f"{d['kin']['amp_med']:.2f} / {d['kin']['amp_max']:.2f}",
             " / ".join(f"{v:g}" for v in d["rows"]["0.0"]), " / ".join(f"{min(d['rows']['-117.5'][i], d['rows']['117.5'][i]):g}" for i in range(3)), f"{d['gelenk_tief']:.0f}") for d in sc]
    s.table(22, 84, (16, 30, 16, 26, 30, 36, 40, 30), rows, header=("H", "Wagenhöhe z", "Arm θ max", "Gelenkkegel", "Verstärkung med / max", "Neigung Mitte (x 0 / 63 / 127)", "Neigung vorn / hinten (Minimum)", "Gelenk über Düsenebene"), fs=3.4, rh=4.4)
    s.note(22, 54, ["Ergebnis: Höher setzen kostet keinen Kippwinkel – die Grenzen bleiben gleich oder steigen um 2,5°, die Fehlerverstärkung sinkt, die Wagen fahren 15 … 44 tiefer (Maschine entsprechend niedriger).",
                    "Empfehlung H 185 (+15 mm): Platte unverändert, nur der Träger wird kürzer; 4,5 mm Luft zwischen INDX und Trägerflansch. Ab H 165 müsste der INDX-Aufbau durch ein Fenster 70 x 40 in der Platte ragen (Platte dann vorn",
                    "bis zur Mitte offen → 12 mm dick + Rippe); das würde ich nur machen, wenn dir die 15 mm nicht reichen."], "Kinematik-Scan (Rechenmodell aus v7 / v11, 1657 Stellungen je H)", fs=3.5, lh=3.5)
    s.note(236, 128, ["CPAP: funktioniert mit der Platte – das Fenster sitzt genau über dem Bondtech-Stutzen (x 23,7 / y 0, Oberkante z 148).", "    Im v11-Modell waren zusätzlich die 40x10-Lüfterkanäle des Referenzmodells enthalten; mit CPAP entfallen sie (Kopf ±31 statt ±37 breit).",
                      "Freier Neigewinkel des INDX gegen eine ebene Fläche unter der Düse (aus der Bondtech-Geometrie gerechnet):", "    mit CPAP-Kanälen 9° seitlich, 18° nach hinten, 23° nach vorn; ohne Kühlkanäle 16 … 26°.",
                      "    Die 30 – 35° der Kinematik sind also nur nutzbar, wo das Bauteil unter dem Kopf zurückweicht (Überhänge, Kanten).", "    Das liegt am INDX selbst und ändert sich mit der Plattenhöhe nicht.",
                      "Bondtech gibt für den Smart Head höchstens 60 °C Umgebung an → Kammertemperatur ≤ 60 °C."], "CPAP und Neigung – Befund", fs=3.5, lh=3.5)
    return s

def blatt6(alt, neu):
    s = Sheet("Display – Lage und Größen", NR + "-06", "1 : 5", 6, TOT, "alle Größen sind lieferbare Modelle; Rechner (Raspberry Pi 5) bleibt im Kopfraum direkt darüber")
    P = grey([p for p in alt if bbx(p).zmax > 760]) + [p for p in neu if p["grp"] in ("Filamentbox", "Display")]
    V = view(s, 150, 190, 0.2, "front", (0, 0, 1110), 560, (-330, 340), P, label="Front oben, 1 : 5")
    cols = {"7": "#1F77B4", "10": "#C05A12", "13": "#2CA02C"}
    for kx, c in cols.items():
        w, h, t, nm = Q.DISP[kx]; x, z = Q.D1; rect(V, [(x - w / 2, 0, z - h / 2), (x + w / 2, 0, z - h / 2), (x + w / 2, 0, z + h / 2), (x - w / 2, 0, z + h / 2)], color=c, lw=0.9)
        V.leader((x + w / 2, 0, z + h / 2 - 8 - 14 * list(cols).index(kx)), 34 + 10 * list(cols).index(kx), 20 - 12 * list(cols).index(kx), f"{kx if kx != '10' else '10,1'} Zoll: {w:g} x {h:g}".replace(".", ","), fs=3.5, color=c)
    V.leader((Q.D2[0], 0, Q.D2[1]), 26, -30, "B: 5 Zoll hochkant\n91,5 x 143,5, aufgesetzt", fs=3.5)
    xa = 560.0; za = 1040.0; w7, h7 = Q.DISP["7"][:2]; rect(V, [(xa - 30, 0, za - h7 / 2), (xa + w7 - 30, 0, za - h7 / 2), (xa + w7 - 30, 0, za + h7 / 2), (xa - 30, 0, za + h7 / 2)], color="0.35", lw=0.7, ls="--")
    V.leader((xa + 60, 0, za - 60), 4, -30, "C: Schwenkarm am rechten\nPfosten (VESA), 7 – 10 Zoll", fs=3.5, color="0.35")
    V.zlevel(Q.D1[1], -560, -470, f"Mitte A: {Q.D1[1] - F.Z_CAST:.0f} über Boden", fs=3.3, side="left"); V.zlevel(Q.D2[1], 470, 560, f"Mitte B: {Q.D2[1] - F.Z_CAST:.0f}", fs=3.3)
    s.text(38, 256, "A: festes Feld über Ring 1080, frei 934 x 241 – Display bündig eingelassen (Umrisse: 7 / 10,1 / 13,3 Zoll)", 3.6)
    Pa = grey(alt) + neu
    V = view(s, 345, 215, 0.065, R.iso(-30, 14), (0, -200, 800), 760, (-700, 800), Pa, label="Lage am Gerät")
    sidep = grey([p for p in alt if p["name"] in ("Ring_vorn_1080", "Kopfrahmen_vorn", "Aussenblech_vorn_oben", "Innenblech_vorn_oben", "Daemmplatte_vorn_oben", "Deckenblech")]) + [p for p in neu if p["name"] == "Display_vorn_oben"]
    V = view(s, 385, 104, 0.35, "right", (0, -444, 1221), (-40, 50), 150, sidep, label="Schnitt A")
    V.leader((0, K.Y_FF + 5, 1221), -34, -10, "Display 15 tief in der Wand 44,\ndahinter 25 Dämmung", fs=3.4); V.leader((0, -430, 1352), -30, 8, "Kabel nach oben\nin den Kopfraum", fs=3.4)
    rows = [("A", "Raspberry Pi Touch Display 2, 10,1\"", "248,1 x 166,9", "1200 x 1920", "DSI (nur Pi 5 / CM)", "−20 … 70 °C; empfohlen"),
            ("A", "Raspberry Pi Touch Display 2, 7\"", "189,5 x 120 x 15", "720 x 1280", "DSI + 5 V vom GPIO", "kleiner, gleiche Technik"),
            ("A", "13,3\" HDMI-Touch (z. B. Waveshare 13.3inch HDMI LCD (H))", "ca. 330 x 200 (prüfen)", "1920 x 1080", "HDMI + USB-Touch, 12 V", "größte Variante, 100 x 100 M4"),
            ("B", "Raspberry Pi Touch Display 2, 5\"", "143,5 x 91,5 x 16", "720 x 1280", "DSI + 5 V vom GPIO", "nur Statusanzeige"),
            ("C", "7\" oder 10,1\" am Schwenkarm", "wie oben", "", "", "ragt 200 – 300 vor / zur Seite")]
    s.table(22, 96, (10, 88, 38, 26, 40, 50), rows, header=("Ort", "Modell", "Außenmaß mm", "Auflösung", "Anschluss", "Bemerkung"), fs=3.5, rh=4.6)
    s.note(22, 60, ["A (Empfehlung): mittig im festen Feld vorn oben, Mitte 1666 mm über dem Boden = Augenhöhe im Stehen; Platz reicht bis 13,3 Zoll. Bündig eingelassen, damit die Deckel der Filamentbox davor aufklappen können",
                    "(durch die klaren Deckel bleibt es lesbar). B: klein, in Griffhöhe (1398 mm), sitzt 16 mm vor dem rechten Füllfeld. C: frei schwenkbar, aber die Seite ist dann nicht mehr ganz frei und das Gerät wird breiter.",
                    "Bedienung über KlipperScreen; die Raspberry-Displays werden von Raspberry Pi OS direkt unterstützt (10,1 Zoll nur am Pi 5 / Compute Module). Kabelweg A: 0,3 – 0,4 m zum Rechner im Kopfraum (DSI-Kabel dieser Länge oder HDMI)."], "Vorschläge", fs=3.5, lh=3.5)
    return s

def blatt7(alt, neu):
    s = Sheet("Einschmelzgewinde und Freigabeliste", NR + "-07", "–", 7, TOT, "gilt ab v12 für alle im FDM-Verfahren gedruckten Teile")
    rows = [("M2", "3,2", "", "Sensoren, kleine Platinen"), ("M2,5 / M3", "4,0", "", "Standard für Deckel, Halter, Lüfter, Platinen"), ("M4", "5,6", "", "Griffe, Gehäuse, Laterne"),
            ("M5", "6,4", "", "Scharniere, Halter an Profilen"), ("M6", "8,0", "", "tragende Halter"), ("M8", "9,6", "≥ 4,5", "nur wo M8 nötig ist (Einsatz M8 x 12,7)")]
    s.table(22, 280, (26, 34, 26, 96), rows, header=("Gewinde", "Aufnahmebohrung Ø", "Wand mind.", "Verwendung"), fs=3.8, rh=5.0)
    s.note(22, 236, ["1. In Druckteilen gibt es keine direkt geschnittenen oder geformten Gewinde und keine Blechschrauben – jede Verschraubung in Kunststoff bekommt einen Messing-Einschmelzeinsatz.",
                     "2. Aufnahmebohrungen nach der Tabelle (Maße der ruthex-Einsätze; z. B. RS PRO nennt für M3 … M6 dieselben Bohrungen). Bohrungstiefe = Einsatzlänge + 1 mm, darunter Freiraum für die Schraube.",
                     "3. Wandstärke um die Bohrung mindestens 2 mm bis M4, 3 mm ab M5, 4,5 mm bei M8; Einsatz von der Seite einschmelzen, von der die Schraube NICHT zieht, wo es geht (Einsatz stützt sich im Teil ab).",
                     "4. Wo eine Schraube durch ein Druckteil hindurch in Metall geht (Nutenstein, Alu-Gewinde), bleibt es bei der Durchgangsbohrung mit Scheibe – dort wird nicht in Kunststoff geschraubt.",
                     "5. Druckteile in der Filamentbox und in der Kammer aus temperaturfestem Material (PA-CF / PC / PPS-CF); Einsätze halten dort, solange das Teil unter seiner Erweichungstemperatur bleibt."], "Regel (in der Projekterinnerung abgelegt)", fs=3.7, lh=3.9)
    rows = [("Eckverbinder 40 / 80 (16)", "M8 durch das Teil in Nutensteine", "bleibt – kein Gewinde im Kunststoff"), ("INDX-Dock mit Flansch (8)", "2 x M3 in die Dockleiste (Alu)", "bleibt; Dock-Zubehör von Bondtech nutzt Vierkantmutter"),
            ("Führungsbogen am Werkzeug (8)", "Klemmung", "prüfen, Klemmschraube → Einsatz M3"), ("Umlenkbogen / Schlauchhalter (8)", "2 x M3 in die Rückwand (Alu)", "bleibt"),
            ("Scharnierhälfte Scheibe (4)", "2 x Gewinde M5 im Teil", "wenn gedruckt: Einsatz M5, Bohrung 6,4, Teil 8 dick"), ("Magnethalter (4)", "Gewinde M3 im Teil", "wenn gedruckt: Einsatz M3, Bohrung 4,0"),
            ("Motorlaterne (3)", "4 x M3 Motor, 4 x M4 Bodenplatte", "Alu gefräst; wenn gedruckt: Durchgangsbohrungen"), ("Abluftklappe Spuleneinheit (1)", "Servo, Deckel", "entfällt in v12"),
            ("neu in v12", "Einzugsgehäuse, Silikagel-Schubladen, Heizmodulhalter, Display-Rahmen, Kabelkanäle", "von Anfang an mit Einsätzen")]
    s.table(22, 186, (70, 110, 120), rows, header=("Druckteil in v11 (Stück)", "Verschraubung heute", "v12"), fs=3.6, rh=4.8)
    s.note(22, 128, ["☐ 1  Filamentbox: 4 Abteile à 2 Spulen, je Heizung / Lüfter / Silikagel-Schublade vorn, 8 motorisierte Einzüge hinten oben, 4 Deckel (Blatt 2)",
                     "☐ 2  Bett: Spindel mittig vor dem Turm bei (0 / 78), Mutter im Schlittenarm (Blatt 3)",
                     "☐ 3  E-Box und Abluftfilter an die Rückwand, Kammerheizer an die Rückwand; Tiefe wächst auf 1350 (Blatt 4)",
                     "☐ 4  Seiten unter Ring 500 als klare Doppelscheibe (Blatt 4)",
                     "☐ 5  Teilewanne 480 x 242 x 110 (Blatt 4)",
                     "☐ 6  INDX 15 mm höher (H 185), Bondtech-CPAP-Kanäle, Fenster der Platte auf x 16 … 56 (Blatt 5) – oder weiter hoch mit Fenster in der Platte",
                     "☐ 7  Display: Ort A / B / C und Größe (Blatt 6)",
                     "☐ 8  Einschmelzgewinde nach der Tabelle oben in allen Druckteilen"], "Freigabe – bitte je Punkt ja / nein / ändern", fs=3.9, lh=4.6)
    return s
SHEETS = [blatt1, blatt2, blatt3, blatt4, blatt5, blatt6, blatt7]
if __name__ == "__main__":
    sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    alt, neu = Q.build("ref"); tilt = Q.build("bett_hinten") if 3 in sel else (None, None)
    fn = os.path.join(OUT, "D5X-TC_v12_Konzept_Zeichnungen.pdf" if len(sel) == TOT else "k12_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel:
            sh = SHEETS[i - 1](alt, neu, *tilt) if i == 3 else SHEETS[i - 1](alt, neu); sh.save(pdf, os.path.join(OUT, f"k12_blatt{i}.png")); print("Blatt", i, flush=True)
    print(fn)
