import sys, numpy as np
from v5 import rend5 as R5
from . import delta15 as D, dwg12 as DW
import matplotlib.pyplot as plt
P = D.fest() + D.beweglich((0.0, 0.0, 150.0))[0]
for l in D._c["stoesse"]:
    if (l[3] == "Winkel" and l[4] == 0) or (l[3] == "Stirnblock" and (l[4] == 0 or l[5] == 0)): print("PRUEFEN", l)
def vorschau(P, fn, views, titel):
    s = DW.Sheet(titel, "D5X-15-V", "-", 1, 1, "", line="Vorschau", status="", date="")
    for (cx, cy, k, pm, ref, hu, hv, flt) in views: DW.view(s, cx, cy, k, pm, ref, hu, hv, [p for p in P if flt is None or flt(p)], label="")
    s.fig.savefig(fn, dpi=110); plt.close(s.fig)
NS = lambda p: p["grp"] not in ("Huelle",) and not p["name"].startswith(("Filamentschlauch",))
O = "v12/out/vor/"; zb = D.Z_BASE
which = sys.argv[1:] or ["a", "b", "c"]
if "a" in which: vorschau(P, O + "v15_rahmen.png", [(105, 150, 0.115, R5.iso(-38, 20), (0, -60, 620), 760, 960, NS), (310, 150, 0.115, R5.iso(142, 25), (0, -60, 620), 760, 960, NS)], "v15 Rahmen")
cB = D.tw("B", (0, 0, 0))
if "b" in which: vorschau(P, O + "v15_stoesse1.png", [(75, 215, 0.5, R5.iso(-40, 25), (D.XS, D.YFP, zb + 40), 130, 120, NS), (215, 215, 0.42, R5.iso(60, 28), (cB[0], cB[1], zb + 60), 160, 140, NS), (345, 215, 0.42, R5.iso(-30, 35), (0, D.Y_CROSS, zb + 40), 160, 140, NS),
                                       (75, 85, 0.5, R5.iso(60, 20), (cB[0], cB[1], 570), 130, 120, NS), (215, 85, 0.5, R5.iso(150, 25), (D.XB, D.YBP, 570), 130, 120, NS), (345, 85, 0.42, R5.iso(-120, 30), (cB[0], cB[1], D.Z_TOPP - 40), 160, 140, NS)], "v15 Stoesse: Ecke vorn / Turm B unten / Bodenkreuz / Turm B 570 / Ecke hinten 570 / Turm B oben")
if "c" in which: vorschau(P, O + "v15_antrieb.png", [(75, 215, 0.75, R5.iso(150, 15), D.tw("B", (0, 30, D.Z_IDLER - 30)), 90, 100, NS), (215, 215, 0.75, R5.iso(-170, 10), D.tw("B", (0, 30, D.Z_IDLER - 30)), 90, 100, NS), (345, 215, 0.6, R5.iso(170, 15), D.tw("B", (0, 60, D.lage((0, 0, 150.0))["zc"][1])), 110, 110, NS),
                                       (75, 85, 0.4, R5.iso(140, 20), D.tw("B", (0, 60, D.Z_DRIVE)), 170, 150, NS), (215, 85, 0.4, R5.iso(-60, 30), (-D.XB, D.YBP, zb), 170, 150, NS), (345, 85, 0.3, R5.iso(20, 40), (0, 80, 0), 260, 230, lambda p: p["grp"] == "Bett")], "v15 Spanner / Wagen / Antrieb / Heberolle / Bett")
