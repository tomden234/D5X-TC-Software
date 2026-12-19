"""D5X-TC v12 - Zeichnungssatz Baugruppe 3 (Spuleneinheit).   D5X_VAR=v12 python3 -m v12.sheets_bg3"""
import os, sys, math
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame12 as F, head12 as Hd, spool12 as S, norm12 as N, dwg12 as D
from .dwg12 import view, PM, single, holes, hole_marks, hole_table, fmt
from .sheets_bg1 import part3, zin
from v5 import rend5 as R

TOT = 3; NR = "D5X-12-BG3"
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v12  |  Baugruppe 3: Filamentbox", **k)
def blatt1(P, PF, PH):
    s = Sheet("Filamentbox – Einbau und Schnitt", NR + "-01", "1 : 2,5 / 1 : 6", 1, TOT, "4 getrennte Abteile zu je 2 Spulen: je Abteil Heizung, Lüfter, Silikagel, Sensor, Deckel; je Spule ein motorisierter Einzug")
    G = [dict(p, col="#D8DBDF") for p in PF if p["grp"] in ("Rahmen",) and "Schraube" not in p["name"]]; DK = [p for p in PH if p["grp"] == "Docks"]
    keep = ("Wanne", "Deckstreifen", "Deckel_Abteil_3", "Traegerholm_Spuleneinheit_805", "Ring_vorn_1080", "Tuersturz_500", "Dockleiste", "Welle_vorn", "Welle_hinten", "Heizmodul_3", "Silikagel_Schublade_3", "Sensor_T_rF_3", "Temperaturfuehler_Abteil_3")
    fx = lambda p: (p["shape"].BoundingBox().xmin > 10 and p["shape"].BoundingBox().xmax < 86) or p["name"] in keep
    V = view(s, 118, 158, 0.4, "right", (48.5, -520, 800), (-210, 240), (-300, 285), P + G + DK, flt=fx, clip=60.0, label="Schnitt bei Spule 5 (x 48,5), Blick nach links, 1 : 2,5")
    for z, t in ((825, "OK Trägerholm 825"), (1060, "UK Ring 1080"), (S.Z_SP, f"Spulenmitte {S.Z_SP:.0f}"), (S.Z_SH, f"Wellen {S.Z_SH:.0f}"), (S.Z_OUT, f"Einzug / Auslass {S.Z_OUT:.0f}"), (520, "Düsen geparkt 520")): V.zlevel(z, -730, -270, t, fs=3.5)
    V.dim((S.Y_V, 800), (S.Y_R, 800), -6, "h", text="280"); V.dim((S.Y_V, 825), (F.YFP - 20, 825), -16, "h", text="238 vor der Rahmenfront"); V.dim((S.Y_R, 760), (Hd.P7.Y_ROW, 760), -6, "h", text="110 Schlauchraum")
    V.leader((S.Y_SP, S.Z_SP + 60), -40, -30, "Spule 200 x 67 auf 2 Laufrollen", fs=3.7); V.leader((S.Y_R + 10, S.Z_H - 12), 40, -16, "Umlenkbogen R 35:\nSchlauch 4 x 2 geht nach oben ab", fs=3.7)
    V.leader((S.Y_R - 26, 860), 44, -50, "PTC-Heizmodul 24 V / 100 W\nmit Lüfter 40 (je Abteil)", fs=3.7); V.leader((S.Y_HINGE, 1063), -60, 6, "Scharnier, Deckel PC 3 je Abteil", fs=3.7)
    V.leader((S.Y_V + 26, 848), 10, -52, "Silikagel-Schublade,\nvon vorn herausziehbar", fs=3.7); V.leader((S.Y_R - 25, S.Z_OUT + 10), 46, 24, "Einzug: Doppelrad + NEMA 14,\nFilamentsensor am Einlauf", fs=3.7)
    V = view(s, 318, 222, 1 / 6.0, "front", (0, S.Y_V, 940), 500, (-150, 150), P + G, flt=lambda p: p["grp"] != "Rahmen" or "Pfosten" in p["name"] or p["name"] in ("Traegerholm_Spuleneinheit_805", "Ring_vorn_1080"), label="Ansicht von vorn, 1 : 6")
    V.dim((-390, 825), (390, 825), -10, "h", text="780")
    for k in range(8): V.label((S.xs(k), S.Z_SP), f"S{k + 1}", fs=3.6, bold=True, color="#C00000")
    for i in range(4): V.label((S.CH_X0[i] + 80, 1075), f"Abteil {i + 1}", fs=3.8, bold=True)
    V = view(s, 318, 118, 1 / 6.0, "top", (0, -540, 0), 500, (-190, 250), P + G, flt=lambda p: not p["name"].startswith(("Deckel_Abteil", "Enddeckel", "Scharnier")) and p["name"] not in ("Deckstreifen", "Ring_vorn_1080") and "1080" not in p["name"] and "Kopfrahmen" not in p["name"] and zin(p, 500, 1100), clip=1100.0, label="Draufsicht ohne Deckel, 1 : 6")
    V.dim((S.CH_X0[2], S.Y_V - 30), (S.CH_X0[2] + 160, S.Y_V - 30), -4, "h", text="160 licht"); V.dim((S.xs(4), S.Y_R + 40), (S.xs(5), S.Y_R + 40), 4, "h", text="75"); V.leader((S.PART_X[2] + 6, S.Y_SP + 60), -30, 36, "Trennwand 12:\nBlech 2 / Dämmung 8 / Blech 2", fs=3.5)
    V.leader((S.CH_X0[3] + 180, S.Y_SP), -30, -52, "Endfach rechts: Klemmen X20,\nKabel zum Schaltschrank", fs=3.5)
    s.note(22, 46, ["Funktion: Jede Spule liegt auf zwei kugelgelagerten Laufrollen. Das Filament läuft oben von der Spule in den Einzug an der Rückwand (z 1015): Mikroschalter meldet Filament, Doppelrad mit NEMA 14 schiebt es",
                    "durch den PTFE-Schlauch 4 x 2 über den Umlenkbogen in den Schlauchraum zum Werkzeug und zieht es beim Entladen zurück. Spule k versorgt Tool k.",
                    "Jedes Abteil ist für sich geregelt (NTC im Luftstrom des Heizmoduls, SHT31 für Temperatur / Feuchte): z. B. PLA 45 °C neben PA 80 °C. Silikagel in der Schublade vorn, ohne Öffnen des Deckels zu tauschen.",
                    "Befestigung wie v11: Wanne mit 4 x M8 auf dem Trägerholm 805, Deckstreifen mit 4 x M8 unter dem Ring 1080."], fs=3.7, lh=3.2)
    return s
def blatt2(P, PF, PH):
    s = Sheet("Filamentbox – Fertigungsteile", NR + "-02", "1 : 5 / 1 : 2,5 / 1 : 1", 2, TOT, "Bleche EN AW-5754 / 1.4301, Seitenwände EN AW-5083, Rollen POM; Einzug, Schublade, Umlenkbogen gedruckt")
    w = S.wanne(); V = view(s, 110, 240, 0.2, PM((1, 0, 0), (0, 0, 1)), (0, S.Y_R, 942), 400, 125, single(w, "#C9CDD2", fine=False), label="Wanne – Rückwand von der Kammer gesehen (gespiegelt: x nach rechts), 1 : 5")
    V.dim((-382, 825), (382, 825), -6, "h"); V.dim((382, 825), (382, 1058), 6, "v"); V.dim((S.xs(4), S.Z_OUT + 14), (S.xs(5), S.Z_OUT + 14), 4, "h", text="75"); V.dim((-382, 825), (-382, S.Z_OUT), -6, "v", text=fmt(S.Z_OUT - 825))
    V.leader((S.xs(7), S.Z_OUT), 20, 20, "8 x Ø 8 (Schlauch) mit je 2 x Ø 3,4 (±8)", fs=3.4); V.leader((S.CH_X0[3] + 80, 975), 40, -4, "4 x Ø 12,5 (Kabeltülle)", fs=3.4); V.leader((S.CH_X0[3] + 100, 858), 36, -12, "je Abteil 2 x Ø 3,4 (Heizmodul)", fs=3.4)
    V = view(s, 110, 172, 0.2, "top", (0, (S.Y_V + S.Y_R) / 2, 0), 400, 150, single(w, "#C9CDD2", fine=False), label="Wanne – Boden von oben")
    V.dim((-382, S.Y_V), (-382, S.Y_R), -6, "v", text="280"); V.leader((S.PART_X[1] - 6, S.Y_V + 125), 30, -16, "20 x Ø 4,3 (Trennwände): je Wand x −6 / +18,\ny 125 / 222 ab Vorderkante", fs=3.4); V.leader((-310, F.YFP), 30, 12, "4 x Ø 9 (Holm): x ±140 / ±310", fs=3.4)
    V = view(s, 110, 112, 0.2, "front", (0, S.Y_V, 870), 400, 50, single(w, "#C9CDD2", fine=False), label="Wanne – Frontlippe: 4 Fenster 152 x 42 für die Schubladen")
    tb = S.trennblech(1); V = view(s, 268, 232, 0.4, "right", (0, (S.Y_V + S.Y_R) / 2, 941), 146, 122, single(tb, "#BFC2C7", fine=False), label="Trennblech (5 + 5 gespiegelt), 1 : 2,5")
    V.dim((S.Y_V + 3.5, 828), (S.Y_R - 3.5, 828), -6, "h"); V.dim((S.Y_R - 3.5, 828), (S.Y_R - 3.5, 1055), 6, "v"); V.dim((S.Y_SP - 50, S.Z_SH), (S.Y_SP + 50, S.Z_SH), 10, "h", text="100 (2 x Ø 8,5)")
    V.leader((S.Y_V + 125, 829), -10, -18, "Bodenlaschen 12 x 50 / 12 x 71, je 1 x Ø 4,3", fs=3.4)
    fgp = [dict(name="g", shape=S.einzug_gehaeuse(), col="#F0B878", alpha=1.0), dict(name="c", shape=S.einzug_deckel(), col="#E0A060", alpha=1.0), dict(name="m", shape=S.einzug_motor(), col="#3F4046", alpha=1.0), dict(name="r", shape=S.einzug_raeder(), col="#BFC2C7", alpha=1.0)]
    V = view(s, 248, 142, 1.0, "right", (0, -28, 0), (-34, 30), 26, fgp, flt=lambda p: p["name"] != "c", label="Einzug (8 Stück), Ansicht von der Deckelseite, 1 : 1"); V.dim((-56, -22), (0, -22), -5, "h", text="56"); V.dim((0, -22), (0, 22), 5, "v", text="44")
    V.leader((-50, 0), -14, 16, "Einlauftrichter,\nKanal Ø 2,2", fs=3.4); V.leader((-10, 0), 20, 22, "Sitz PTFE Ø 4,1 x 20", fs=3.4)
    V = view(s, 352, 142, 1.0, "top", (10, -28, 0), (-30, 30), (-34, 30), fgp, label="von oben"); V.dim((-18, 2), (35, 2), 5, "h", text="53")
    V.leader((25, -23), 6, 22, "NEMA 14 rund,\nKlasse H", fs=3.4)
    dr = single(S.schublade(), "#F0B878"); V = view(s, 222, 80, 0.4, "front", (0, 0, 21), 82, 26, dr, label="Silikagel-Schublade (4 Stück), 1 : 2,5"); V.dim((-79, -2.5), (79, -2.5), -5, "h", text="158"); V.dim((79, -2.5), (79, 45.5), 5, "v", text="48")
    V = view(s, 222, 44, 0.4, "top", (0, 19, 0), 82, 36, dr); V.dim((-75, 0), (-75, 52), -5, "v", text="52"); V.leader((0, -9), 30, -8, "Griffleiste", fs=3.4)
    ub = single(S.umlenkbogen(), "#F0B878"); V = view(s, 330, 76, 1.0, "front", (0, 0, 15), 14, 26, ub, label="Umlenkbogen (8 Stück), 1 : 1"); V.dim((-8, -6), (8, -6), -6, "h", text="16 (2 x Ø 3,4)")
    V = view(s, 372, 76, 1.0, "right", (0, 9, 15), 12, 26, ub); V.leader((14, 35), -4, 16, "Schlauchende 14 vor der Wand,\n35 über dem Auslass", fs=3.4)
    s.note(22, 62, ["Einschmelzgewinde (Regel v12): Einzugsgehäuse 2 x M3 hinten (Bohrung Ø 4,0 x 6) – die Schrauben M3 x 12 kommen von der Kammerseite durch Umlenkbogen",
                    "und Rückwand; 3 x M3 (Ø 4,0 x 6) für den Deckel; 2 x M2 (Ø 3,2 x 4) für den Mikroschalter. Schublade und Umlenkbogen haben nur Durchgangsbohrungen bzw. keine Verschraubung.",
                    "Trennwand: zwei Bleche 1.4301 mit je zwei Bodenlaschen (M4 x 12 von unten + Mutter), dazwischen 8 mm Dämmung; die beiden Wellen Ø 8 laufen durch alle Wände.",
                    "Druckteile in der Box aus PPS-CF oder PA-CF (Abteiltemperatur bis 85 °C); Heizmodul mit eigenem Temperaturbegrenzer."], "Hinweise", fs=3.5, lh=3.3)
    return s
def blatt3(P, PF, PH):
    s = Sheet("Stückliste Baugruppe 3", NR + "-03", "–", 3, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:74], (k[1] or k[2])[:64], k[3][:36], k[4][:40]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 118, 106, 72, 76), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.4, rh=4.3, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2, blatt3]
if __name__ == "__main__":
    P = S.build().parts; PF = F.build().parts; PH = Hd.build("ref").parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or range(1, TOT + 1)
    fn = os.path.join(F.OUT, "D5X-TC_v12_BG3_Filamentbox_Zeichnungen.pdf" if len(list(sel)) == TOT else "bg3_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, PF, PH).save(pdf, os.path.join(F.OUT, f"bg3_blatt{i}.png")); print("Blatt", i)
    print(fn)
