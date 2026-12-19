"""D5X-TC v11 - Zeichnungssatz Baugruppe 4c (E-Box, Abluftfilter, Heizung, CPAP, Teilewanne).   D5X_VAR=v11 python3 -m v11.sheets_bg4c"""
import os, sys
os.environ.setdefault("D5X_VAR", "v11")
import numpy as np
from matplotlib.backends.backend_pdf import PdfPages
from . import frame11 as F, chamber11 as K, elec11 as E, dwg11 as D
from .dwg11 import view, PM, single

TOT = 2; NR = "D5X-11-BG4c"; EZ = np.array([0, 0, 1.0])
def Sheet(*a, **k): return D.Sheet(*a, line="D5X-TC v11  |  Baugruppe 4c: E-Box, Abluftfilter, Heizung, CPAP, Teilewanne", **k)
def zr(p): b = p["shape"].BoundingBox(); return b.zmin, b.zmax
def blatt1(P, G):
    s = Sheet("E-Box, Abluftfilter, Heizer – Lage und Aufbau", NR + "-01", "1 : 10 / 1 : 5", 1, TOT, "Gehäuse, Halter, Durchführungen konstruiert; Geräte, Filterelemente, Heizer, Gebläse als Hüllkörper (Platzreservierung)")
    cutp = [p for p in P + G if zr(p)[0] < 1090 < zr(p)[1]]
    V = view(s, 100, 205, 0.1, "top", (0, 15, 0), 720, (-520, 500), cutp, label="Schnitt z = 1090 von oben, 1 : 10")
    c = K.wl("R", (E.EB[0] + E.EB[1]) / 2, 0, E.W0 + 75); V.leader((c[0], c[1]), 4, 36, "E-Box 400 x 960 x 150\nan Ring 500 / 1080 (4 x M8)", fs=3.4)
    c = K.wl("L", K.U_DUCT, 0, E.W0 + 70); V.leader((c[0], c[1]), -8, -50, "Abluftfilter 300 x 300 x 140\nan Ring 1080 (2 x M8)", fs=3.4)
    bb = (-720, 720, -520, 500); V.dim((K.wl("L", K.U_DUCT, 0, E.W0 + 141.5)[0], -470), (K.wl("R", 500, 0, E.W0 + 151.5)[0], -470), -8, "h", text="Breite über Filter und E-Box")
    R_ = K.WALL["R"]; inner = [p for p in P if p["grp"] == "E-Box" and "Deckel" not in p["name"]]
    V = view(s, 262, 152, 0.2, PM(R_["t"], EZ), K.wl("R", (E.EB[0] + E.EB[1]) / 2, 630, 0), 230, 500, inner, label="E-Box ohne Deckel, von außen, 1 : 5")
    u = lambda x: float(K.wl("R", x, 0, 0) @ R_["t"])
    V.dim((u(E.EB[0]), E.EB[2]), (u(E.EB[1]), E.EB[2]), -8, "h", text="400"); V.dim((u(E.EB[0]), E.EB[2]), (u(E.EB[0]), E.EB[3]), -8, "v", text="960")
    for (x, z, t, dx, dy) in ((E.PL[0] + 140, 1000, "Hutschiene 1: FI/LS, 4 LS, 2 Schütze,\nSicherheitsrelais", 44, 16), (E.PL[0] + 200, 860, "Hutschiene 2: Klemmen, Sicherungen,\nKoppelrelais, DC/DC 5 V", 44, 0), (E.PL[0] + 80, 600, "Netzteil 24 V / 750 W", -40, 30),
                              (E.PL[0] + 190, 560, "Netzteil 48 V / 350 W", 40, -34), (E.PL[1] - 60, 570, "3 Halbleiterrelais\nauf Kühlkörper", 34, 10), (E.PL[0] + 100, 300, "Hauptplatine", 40, -10), (K.EB_U[0], 500, "M8 in die Ringnut\n(durch das Außenblech)", -40, -14)):
        V.leader((u(x), z), dx, dy, t, fs=3.4)
    L_ = K.WALL["L"]; filt = [p for p in P if p["grp"] == "Abluft"] + [dict(p, col="#D8DBDF") for p in G if p["name"] in ("Innenblech_links", "Aussenblech_links", "Daemmplatte_links_3", "Ring_1080_Seite_L")]
    V = view(s, 366, 176, 0.2, PM(L_["n"], EZ), K.wl("L", K.U_DUCT, 1150, 80), (-110, 130), 190, filt, flt=lambda p: p["name"] not in ("Filter_Gehaeuse", "Filter_Deckel"), label="Abluftfilter (Gehäuse ausgeblendet), 1 : 5")
    w = lambda x: float(K.wl("L", K.U_DUCT, 0, x) @ L_["n"])
    for (x, z, t, dx, dy) in ((E.W0 + 44, 1270, "HEPA H13", -22, 22), (E.W0 + 86, 1270, "Aktivkohle", 6, 28), (E.W0 + 125, 1150, "Lüfter 120", 10, -40), (20, K.Z_DUCT, "Stutzen Ø 80", -8, -44)): V.leader((w(x), z), dx, dy, t, fs=3.4)
    s.note(22, 84, ["E-Box: Gehäuse 1,5 mm mit Montageplatte auf 6 Einpressbuchsen und 2 Hutschienen; sitzt mit 4 Distanzscheiben 4 mm vor dem Außenblech der rechten Seitenwand, 4 x M8 in die Außennuten der Ringe 500 und 1080.",
                    "Abluft: Stutzen Ø 80 durch Innenblech, Dämmung und Außenblech der linken Seitenwand (z 1210) in das Filtergehäuse; Luftweg Kammer → HEPA → Aktivkohle → Lüfter 120 im Deckel. Deckel ab = Kassetten wechseln.",
                    "Kammerheizer: je ein PTC-Umluftheizer 400 W unten an beiden Seitenwänden (z −250 … −110, 594 hinter der Frontecke). CPAP-Gebläse und Rechner liegen im Kopfraum über der Decke (z 1366 …).",
                    "Teilewanne 254 x 50 x 50 steht lose auf dem Kammerboden vor dem Bett. Geräte, Filterkassetten, Heizer und Gebläse sind nur als Hüllkörper eingesetzt – Typen und Verdrahtung folgen mit der Elektroplanung.",
                    "Nicht modelliert: Kabelwege (E-Box → Kopfraum / Kammer), Kabelverschraubungen, CPAP-Schlauch zum Kopf, Befestigung der Heizer am Innenblech."], "Hinweise", fs=3.5, lh=3.4)
    return s
def blatt2(P, G):
    s = Sheet("Stückliste Baugruppe 4c", NR + "-02", "–", 2, TOT, "Quelle der CAD-Geometrie je Position angegeben")
    rows = [(i + 1, len(v), k[0][:84], (k[1] or k[2])[:56], k[3][:40], k[4][:34]) for i, (k, v) in enumerate(F.bom(P))]
    s.table(14, 282, (7, 9, 138, 96, 72, 66), rows, header=("Pos.", "St.", "Benennung", "Norm / Bestell-Nr. / Maß", "Werkstoff", "CAD-Quelle"), fs=3.5, rh=4.8, align=("right", "right", "left", "left", "left", "left"))
    return s
SHEETS = [blatt1, blatt2]
if __name__ == "__main__":
    P = E.build().parts; sel = [int(a) for a in sys.argv[1:] if a.isdigit()] or list(range(1, TOT + 1))
    G = [dict(p, col="#D8DBDF") for p in F.build().parts + K.build().parts] if 1 in sel else []
    fn = os.path.join(F.OUT, "D5X-TC_v11_BG4c_EBox_Filter_Zeichnungen.pdf" if len(sel) == TOT else "bg4c_test.pdf")
    with PdfPages(fn) as pdf:
        for i in sel: SHEETS[i - 1](P, G).save(pdf, os.path.join(F.OUT, f"bg4c_blatt{i}.png")); print("Blatt", i)
    print(fn)
