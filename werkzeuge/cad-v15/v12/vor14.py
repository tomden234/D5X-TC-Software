import sys, numpy as np
from v5 import rend5 as R5
from . import modell14 as M, g14 as G, delta14 as D
P = M.modell()
NS = lambda p: p["grp"] not in ("Huelle",)
FR = lambda p: p["grp"] in ("Rahmen", "Tuerme", "Verbinder", "Antrieb", "Schrauben", "Bett", "Wagen", "Arme", "Kopf", "Docks")
O = "v12/out/vor/"
G.vorschau(P, O + "v14_gesamt.png", [(105, 150, 0.115, R5.iso(-38, 20), (0, -60, 620), 760, 960, NS), (310, 150, 0.115, R5.iso(142, 20), (0, -60, 620), 760, 960, NS)], "v14 gesamt")
G.vorschau(P, O + "v14_rahmen.png", [(105, 150, 0.115, R5.iso(-38, 20), (0, -60, 620), 760, 960, FR), (310, 150, 0.115, R5.iso(142, 25), (0, -60, 620), 760, 960, FR)], "v14 Rahmen")
c1 = (D.XS, D.YFP, D.Z_BASE + 40); cA = D.tw("B", (0, 0, D.Z_BASE + 40)); cs = D.tw("B", (0, 30, D.Z_IDLER)); cw = D.tw("B", (0, 60, D.lage((0, 0, 150.0))["zc"][1]))
G.vorschau(P, O + "v14_knoten.png", [(75, 215, 0.55, R5.iso(-40, 25), c1, 120, 110, FR), (215, 215, 0.45, R5.iso(60, 25), cA, 150, 130, FR), (345, 215, 0.45, R5.iso(-30, 30), (0, D.Y_CROSS, D.Z_BASE + 40), 150, 130, FR),
                                       (75, 85, 0.8, R5.iso(150, 15), cs, 80, 90, FR), (215, 85, 0.6, R5.iso(150, 15), cw, 110, 110, FR), (345, 85, 0.4, R5.iso(140, 20), D.tw("B", (0, 40, D.Z_DRIVE)), 170, 150, FR)], "v14 Knoten / Spanner / Wagen / Antrieb")
