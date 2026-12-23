# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Leitungslaengen v24 aus den Hauptmassen (masse_v24.md, Schrank und Durchfuehrungen aus dem CAD-Code v24).
Rechtwinkliger Weg ueber feste Punkte + 10 % + 0,25 m im Schrank. Beide Gehaeuseformen: A = schraeg, B = gerade hinten.
Steht die Form fest, nur FORM setzen ('A' oder 'B'); 'max' nimmt je Leitung die laengere (fuer den Einkauf)."""
import math
FORM = "max"
# ---- Schrank (hinten, in beiden Formen gleich) ----
Y_WAND = 361; Z_DACH = 1188; X_DF = 225; Z_DF = 1132          # Rueckwand innen, Leitungsebene Dach, Durchfuehrung oben (x, z)
S_OBEN = (209, 420, 906); S_UNTEN = (-130, 420, 300); DF_UNTEN = (-150, 247)
# ---- Tuerme: Bezugspunkt und Winkel je Form ----
TURM = {"A": dict(A=(-288.4, -184.0, 30), B=(288.4, -184.0, 150), C=(0, 333, 270), xs=298, xk=333),
        "B": dict(A=(-271.2, -214.2, 40), B=(271.2, -214.2, 140), C=(0, 333, 270), xs=321, xk=321)}


def punkte(form):
    t = TURM[form]
    def motor(n):                                             # Motor sitzt 141 mm vor dem Turm, seitlich versetzt (wie v23)
        x, y, w = t[n]; ux, uy = math.cos(math.radians(w)), math.sin(math.radians(w)); q = {"A": -20, "B": 20, "C": 16}[n]
        return (round(x + 141 * ux - q * uy), round(y + 141 * uy + q * ux), Z_DACH)
    e = lambda n: (t[n][0], t[n][1] + (15 if n != "C" else -20), 1145)
    ring = t["xk"] - 75
    return dict(Motor_A=(motor("A"), 1), Motor_B=(motor("B"), 1), Motor_C=(motor("C"), 1), End_A=(e("A"), 1), End_B=(e("B"), 1), End_C=(e("C"), 1),
                K1=((147, 285, 1178), 1), K4=((-235, -330, 635), 1), K2=((t["xk"] - 90, -240, 190), 1), K3=((-75, 304, 10), 0), Bett=((60, 45, -12), 0), Panda=((154, 330, 20), 0),
                Bettrand=((0, 212, -12), 0), Station=((-100, -226, 0), 0), Schranke=((-198, -150, -60), 0), Lichtsch=((-198, -150, -60), 0),
                Tuer_u=((235, -357, 535), 1), Tuer_o=((235, -357, 1168), 1), Dock=((205, -319, 580), 1), Kammer_o=((-120, 315, 1060), 1), Kammer_u=((-196, 250, 25), 0),
                LD=((168, -333, 535), 1), LR_L=((-ring, 121, 560), 1), LR_R=((ring, 121, 560), 1), LDecke=((-70, -8, 1168), 1), CPAP=((-225, 134, 1193), 1),
                Link=((250, -40, Z_DACH), 1))                              # INDX Link Board und USB-Hub -A2.3 vorn rechts auf dem Dach hinter dem ACE


def weg(*p): return sum(sum(abs(a - b) for a, b in zip(p[i], p[i + 1])) for i in range(len(p) - 1)) / 1000


def laenge(key, form=None):
    form = form or FORM
    if form == "max": return max(laenge(key, "A"), laenge(key, "B"))
    p, oben = punkte(form)[key]
    if oben: w = weg(p, (p[0], p[1], Z_DACH), (X_DF, p[1], Z_DACH), (X_DF, Y_WAND + 8, Z_DF), (X_DF, Y_WAND + 25, Z_DF), (X_DF, Y_WAND + 25, 916), S_OBEN)
    else: w = weg(p, (p[0], p[1], -15), (DF_UNTEN[0], p[1], -15), (DF_UNTEN[0], Y_WAND - 3, -15), (DF_UNTEN[0], Y_WAND - 3, DF_UNTEN[1]), (DF_UNTEN[0], S_UNTEN[1], DF_UNTEN[1]), S_UNTEN)
    return math.ceil((w * 1.1 + 0.25) * 10) / 10


SCHLUESSEL = list(punkte("A"))
if __name__ == "__main__":
    for k in SCHLUESSEL: print(f"{k:10s} A {laenge(k, 'A'):.1f}  B {laenge(k, 'B'):.1f}  max {laenge(k):.1f}", punkte("A")[k][0], punkte("B")[k][0])
