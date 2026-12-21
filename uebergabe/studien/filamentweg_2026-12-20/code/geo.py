"""D5X-TC - Filamentweg frei (Idee Hendrik 09.12.2026): Geometrie- und Rechenmodell (nur numpy).
Welt: x rechts, y nach hinten (Front = -y), z hoch, z 0 = Druckflaeche, Bettmitte (0, 0).
Kinematik wie v14/v15 (ENTWURF_v14 Abschn. 7: Turmkreis 390 mit 20 Versatz zur Front, Arme 540, Gelenkkreis Kopf 50,
Duese 30 vor der Gelenkmitte, Gelenkebene 191 ueber der Duese, Wagengelenke 110 vor dem Turm, +-40 Paarabstand)."""
import math
import numpy as np

RT, TC, C_OFF, P_ARM, L_ARM, RE, CX, H_J = 390.0, -20.0, 110.0, 40.0, 540.0, 50.0, 30.0, 191.0
TANG = dict(A=210.0, B=330.0, C=90.0)
R_ARM = 8.0                      # Arm als Linie Kugel-Kugel, r 8 (wie arme16)
def u3(a): a = math.radians(a); return np.array([math.cos(a), math.sin(a), 0.0])
def t3(a): u = u3(a); return np.array([-u[1], u[0], 0.0])
C0 = np.array([0.0, TC, 0.0])

def ik(p):
    """Duesenspitze p -> 6 Arme (Kopfgelenk, Wagengelenk), Wagenhoehen"""
    p = np.asarray(p, float); hc = p + np.array([0.0, CX, H_J]); arms = []; zc = {}
    for n, a in TANG.items():
        u, t = u3(a), t3(a)
        for s in (-1, 1):
            hj = hc + RE * u + s * P_ARM * t
            cj = C0 + (RT - C_OFF) * u + s * P_ARM * t
            d = np.linalg.norm(cj[:2] - hj[:2])
            if d >= L_ARM: return None
            cj = cj.copy(); cj[2] = hj[2] + math.sqrt(L_ARM ** 2 - d ** 2); zc[n] = cj[2]
            arms.append((hj, cj))
    return dict(arms=arms, zc=zc)

# ---------------- Werkzeuge / Docks (v12/v15: Teilung 50, Reihe y -281,5, Duese geparkt z 520, Werkzeug 115 hoch)
N_T, PITCH, Y_ROW, Z_TIP, TOOL_H = 8, 50.0, -281.5, 520.0, 115.0
def xk(k): return (k - 3.5) * PITCH
# PTFE-Stummel am Werkzeug (~10 cm): Bogen R 60 ueber 40 Grad nach vorn + 60 gerade = Fuehrungsbogen v10 -> Ende 52,6 vor / 199,6 ueber der Duese
def stub(n=12):
    R, a = 60.0, math.radians(40.0); P = []
    for i in range(n + 1):
        t = a * i / n; P.append((0.0, -R * (1 - math.cos(t)), TOOL_H + R * math.sin(t)))
    d = np.array([0.0, -math.sin(a), math.cos(a)]); P.append(tuple(np.array(P[-1]) + 60.0 * d))
    return np.array(P), d
def stub_gerade(L=100.0, back_deg=0.0, n=8):
    """Hendrik 09.12. 16:37: Stummel gerade nach oben (back_deg 0) oder leicht nach hinten (+y) geneigt, Laenge L ueber Werkzeugoberkante"""
    a = math.radians(back_deg); d = np.array([0.0, math.sin(a), math.cos(a)])
    P = [np.array([0.0, 0.0, TOOL_H]) + d * L * i / n for i in range(n + 1)]
    return np.array(P), d
STUB_MODE = "gerade"
def set_stub(mode="gerade", back_deg=0.0):
    global STUB, STUB_D, STUB_END, STUB_MODE
    STUB_MODE = mode
    STUB, STUB_D = stub() if mode == "vorn" else stub_gerade(back_deg=back_deg)
    STUB_END = STUB[-1]
set_stub("gerade")
def stub_end(p): return np.asarray(p, float) + STUB[-1]

# ---------------- Lagen
def lagen_druck(dz=50.0, rs=(0.0, 52.5, 105.0, 157.5, 210.0), na=24):
    P = []
    for z in np.arange(0.0, 500.1, dz):
        for r in rs:
            for i in range(na if r else 1):
                a = 2 * math.pi * i / na; P.append(np.array([r * math.cos(a), r * math.sin(a), z]))
    return P
def lagen_dock(k, n=11):
    """Anfahrt an Dock k: 125 waagrecht auf Dockhoehe (v14: 125 mm Anfahrweg)"""
    import geo as _g
    return [np.array([xk(k), _g.Y_ROW + 125.0 * (1 - i / (n - 1)), _g.Z_TIP]) for i in range(n)]
def lagen_station():
    return [np.array([x, -285.0, 23.0]) for x in (-125.0, -74.5, -46.0, -14.0)] + [np.array([-125.0, -285.0, 30.0]), np.array([-14.0, -285.0, 40.0])]

# ---------------- Abstaende
def seg_seg(p1, q1, p2, q2):
    """kleinster Abstand zweier Strecken (vektorisiert ueber die erste Achse moeglich: hier skalar)"""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2; a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    c = d1 @ r; b = d1 @ d2; den = a * e - b * b
    s = np.clip((b * f - c * e) / den, 0, 1) if den > 1e-12 else 0.0
    t = (b * s + f) / e
    if t < 0: t = 0.0; s = np.clip(-c / a, 0, 1)
    elif t > 1: t = 1.0; s = np.clip((b - c) / a, 0, 1)
    return float(np.linalg.norm((p1 + d1 * s) - (p2 + d2 * t)))
def seg_box(p, q, lo, hi, n=60):
    """Abstand Strecke - Quader (Stichproben entlang der Strecke)"""
    T = np.linspace(0, 1, n)[:, None]; X = p + (q - p) * T
    d = np.maximum(np.maximum(lo - X, 0), X - hi); return float(np.linalg.norm(d, axis=1).min())
