import math, sys, numpy as np
sys.path.insert(0, "/home/claude/d5x")
from v3.kin3 import Hexa, Bed3PRS, rot_tilt
from v3.study_hexa import evaluate
for r, p, h in ((75, 60, 184), (80, 70, 184), (85, 65, 184), (90, 70, 184)):
    evaluate(f"r{r} p{p} h{h}", r_eff=r, p_eff=p, h=h)
# --- Bett oben gekippt gegen Docks (Modulhuelle = Paketmass als Obergrenze / realistischer 300x340)
bed = Bed3PRS()
print("\nBett: q-Bereich und Vorderkante bei Kippung (Bett oben z=0)")
for env_y in (377.4, 340.0):
    for az in (90, 60, 120):
        k = bed.solve(az, 15.0, 0.0)
        R, p = k["R"], k["p"]
        worst = None
        for x in (-166, 0, 166):
            for (yy, zz) in ((-env_y / 2, 0.0), (-env_y / 2, -28.0), (-env_y / 2 + 15, 0.0)):
                P = R @ np.array([x, yy, zz]) + p
                if worst is None or P[2] > worst[2]: worst = P
        print(f"  Huelle Y {env_y}: Kippung 15 nach az {az}: hoechster Punkt Vorderkante x {worst[0]:.0f} y {worst[1]:.1f} z {worst[2]:.1f}  q {k['q'].round(1)} lean {k['lean'].round(1)} xy-Versatz {p[:2].round(1)}")
qs = []
for az in range(0, 360, 15):
    for z in (0, -400):
        k = bed.solve(az, 15.0, z); qs.append(k["q"])
qs = np.array(qs); print("  q gesamt:", qs.min().round(1), qs.max().round(1))
# --- Turm-Eigenfrequenz 40x80L (schwache Achse radial), mit 2 Schienen MGN15
E, I, m = 70e9, 13.5e-8, 2.9 + 2 * 1.06   # I schwache Achse ~13-17 cm4 (Katalog pruefen), kg/m
for L, name in ((1.508, "frei 1508"), (0.754, "1 Abstuetzung Mitte"), (0.503, "2 Abstuetzungen")):
    f_pp = (math.pi / 2) * math.sqrt(E * I / (m * L ** 4)); f_cc = 2.27 * f_pp
    print(f"  Turm {name}: gelenkig {f_pp:.0f} Hz ... eingespannt {f_cc:.0f} Hz")
# --- Haltekraft Wagen stromlos
mh, ma, mc = 1.17, 0.045, 0.19
hx = Hexa(); k = hx.ik((0, 0, 50)); th = math.radians(k["theta"][0])
Fz = (mh / 6 + ma / 2 + mc) * 9.81
print(f"  Gewichtskraft je Wagen ca. {Fz:.1f} N; Rastmoment NEMA17 ~0,02 Nm an Scheibe r 6,37 -> {0.02/0.00637:.1f} N")
# --- Kammer: Eigenwaerme Bett + INDX, Kuehlbedarf
UA = 439.0 / 40.0
for P in (200, 310, 450):
    print(f"  Abwaerme {P} W ohne Heizung: Kammer {20 + P / UA:.0f} C; fuer 35 C noetig Luft {P / (1.2 * 1005 * 15) * 3600:.0f} m3/h (dT 15 K)")
