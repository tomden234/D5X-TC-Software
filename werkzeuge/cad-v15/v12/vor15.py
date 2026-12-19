import sys, numpy as np
from v5 import rend5 as R5
from . import modell15 as M, g15 as G, delta15 as D, anbau15 as AN
P = M.modell(); O = "v12/out/vor/"; w = sys.argv[1] if len(sys.argv) > 1 else "a"
NS = lambda p: p["grp"] not in ("Huelle",)
IN = lambda p: p["grp"] not in ("Huelle", "Waende", "Tueren", "Daemmung", "Innenwand", "Dichtung", "Filamentbox", "Schaltschrank", "Steuerung", "Netzteile", "Schaltgeraete", "Klemmen", "Abluft") or p["name"].startswith(("Boden_PC",))
HU = lambda p: p["grp"] in ("Waende", "Tueren", "Daemmung", "Innenwand", "Rahmen", "Tuerme", "Dichtung")
if w == "a":
    G.vorschau(P, O + "v15_gesamt.png", [(105, 150, 0.105, R5.iso(-38, 20), (0, -60, 600), 800, 1000, NS), (310, 150, 0.105, R5.iso(142, 20), (0, -60, 600), 800, 1000, NS)], "v15 gesamt")
if w == "b":
    G.vorschau(P, O + "v15_innen.png", [(105, 150, 0.115, R5.iso(-38, 20), (0, -60, 620), 760, 960, IN), (310, 150, 0.115, R5.iso(142, 25), (0, -60, 620), 760, 960, IN)], "v15 innen (ohne Huelle)")
if w == "c":
    k3 = AN.KAM["K3"][0]
    G.vorschau(P, O + "v15_details.png", [(75, 215, 0.42, R5.iso(150, 25), (130, 330, 570), 170, 150, IN), (215, 215, 0.42, R5.iso(-150, 20), (0, 300, 0), 170, 150, IN), (345, 215, 0.30, R5.iso(-35, 20), (0, -330, 560), 240, 200, IN),
                                          (75, 85, 0.30, R5.iso(-38, 35), (0, -300, 20), 240, 200, IN), (215, 85, 0.30, R5.iso(30, -25), (0, -150, 1330), 240, 200, IN), (345, 85, 0.30, R5.iso(60, 15), (300, 150, 570), 240, 200, IN)], "v15 Heizer / K3 / Dock-Licht / Station / Decke / Licht Seite")
