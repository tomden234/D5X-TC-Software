# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Bedarf an Motormoment je Turm (v24, Form B) gegen Motorwahl bei 55 Grad C.  Starre Koerper, Kopf als Punktmasse.
Annahmen (*): Kopf 0,83 kg laut Faktenblatt + 0,15 Kabel/Schlauch* + halbe Arme 0,10*; Wagen 0,65 kg (Rechnung v14); Reibung 15 N je Wagen* (HGR20 mit Dichtungen);
nutzbar 70 % des Haltemoments bis zur Eckdrehzahl n = U / (2 L I 200), darueber 1/n (Naeherung, +-30 %)."""
import math, numpy as np
G = 9.81; MK, MW, FR, R = 0.83 + 0.15 + 0.10, 0.65, 15.0, 10.5e-3; U = 24.0; L = 465.0
AW = np.array([217.550, 322.450, 90.0]); RAD = 179.84; YM = -31.84           # Klipper-Werte Form B (masse_v24.md)
TW = np.c_[RAD * np.cos(np.radians(AW)), RAD * np.sin(np.radians(AW)) + YM]
MOT = {"23HS30-5004D (heute), 4,5 A": (2.0 * 4.5 / 5, 1.70e-3, 4.5, 480e-7), "Festo EMMB-ST-57-L-SB, 55 °C (−30 %)": (1.8 * .7, 0.95e-3, 5.0 * .7, 480e-7),
       "Festo, 60 °C (−40 %)": (1.8 * .6, 0.95e-3, 5.0 * .6, 480e-7)}
D = [np.array([math.cos(a), math.sin(a), 0]) for a in np.radians(range(0, 360, 15))]
def z(p): d = TW - p[:2]; return p[2] + np.sqrt(L ** 2 - (d ** 2).sum(1))
def bedarf(v, a, J0, punkte):
    """groesstes Moment Nm und Drehzahl; v mm/s, a mm/s2"""
    best = (0, 0)
    for p in punkte:
        p = np.array(p, float); z0 = z(p); arm = np.c_[TW - p[:2], z0 - p[2]] / L          # Kopf -> Wagen
        A = np.linalg.inv(arm.T); J = np.array([(z(p + e) - z(p - e)) / 2 for e in np.eye(3)]).T
        for d in D:
            zz = (z(p + d) - 2 * z0 + z(p - d))
            for s in (1, -1):
                f = A @ (MK * (d * a * s * 1e-3 + [0, 0, G])); q1 = J @ d * v * 1e-3; q2 = (J @ d * a * s + zz * v * v) * 1e-3
                t = np.abs((MW * (q2 + G) + f * arm[:, 2] + FR * np.sign(q1 + 1e-9)) * R + J0 * q2 / R); i = t.argmax()
                if t[i] > best[0]: best = (t[i], abs(q1[i]) / (2 * math.pi * R))
    return best
def kann(m, n): T, Li, I, _ = m; return .7 * T * min(1, U / (2 * Li * I * 200) / max(n, 1e-9))
P = [(r * math.cos(w), r * math.sin(w), 0) for r in (0, 70, 140, 210) for w in np.radians(range(0, 360, 30))]
if __name__ == "__main__":
    for v, a in ((0, 0), (200, 5000), (300, 10000), (500, 10000), (300, 20000)):
        print(f"v {v} a {a}", {k: (round(float(bedarf(v, a, m[3], P)[0]), 2), round(float(kann(m, bedarf(v, a, m[3], P)[1])), 2)) for k, m in MOT.items()})
