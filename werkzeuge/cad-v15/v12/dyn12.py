"""D5X-TC v12 - Dynamikstudie: erreichbare Geschwindigkeit / Beschleunigung ueber dem Rundbett fuer mehrere Motoren und Riemenscheiben,
Armkraefte und Reserve der Magnetkugelgelenke, erste Eigenfrequenz aus der Riemensteifigkeit.   D5X_VAR=v12 python3 -m v12.dyn12
Modell: starre Koerper, Kopf als Punktmasse im Schwerpunkt (6 Stabkraefte aus Kraft- und Momentengleichgewicht), Wagen + Riemen + Rotor je Turmseite.
Motor: nutzbares Moment 0,7 x Haltemoment bis zur Eckdrehzahl n_c = U / (2 L I 200), darueber ~ 1/n (Naeherung, +-30 %); Sicherheit 2 gegen Schrittverlust.
Massen aus den CAD-Volumen (Stand v12), INDX-Kopf und Kopfversorgung ANGENOMMEN (siehe MASS)."""
import os, sys, math, json
os.environ.setdefault("D5X_VAR", "v12")
import numpy as np
G = 9.81
MASS = dict(Gelenkplatte=0.547, INDX_Traeger=0.281, INDX_Smart_Head_ANNAHME=0.300, Werkzeug_ANNAHME=0.030, CPAP_Teile_Schlauch_Halter=0.062, Kugelbolzen_6=0.062, Schrauben=0.012,
            Arme_halb=0.127, Kopfversorgung_Anteil_ANNAHME=0.150)
M_EFF = sum(MASS.values()); COM = np.array([40.0, 0.0, 147.0])                # Schwerpunkt im Kopfsystem ab Duesenspitze (x_k zur Plattenmitte), abgeschaetzt
M_CAR = 0.197 + 0.100 + 0.007 + 0.010 + 0.010 + 0.021 + 0.040               # Wagen 7075, MGN15H, Klemmplatten, Bolzen, Schrauben, Arm halb, Riemenanteil
F_FRIC = 3.0                                                                 # Reibung je Wagen (Fuehrung + Riemen), ANGENOMMEN
U_BUS = 48.0; SF = 2.0
MOTORS = {  # Haltemoment Nm, Strom A, Induktivitaet H, Rotortraegheit kg m2, Masse kg, Quelle
    "NEMA 17, 48 mm, 2,0 A (LDO-42STH48-2004AC) - Stand v12": dict(T=0.59, I=2.0, L=3.0e-3, J=85e-7, m=0.35, note="59 Ncm, 85 gcm2 lt. Datenblatt; L 3,0 mH ANGENOMMEN"),
    "NEMA 17, 48 mm, 2,5 A (LDO-42STH48-2504AC)": dict(T=0.55, I=2.5, L=1.5e-3, J=85e-7, m=0.35, note="55 Ncm; L 1,5 mH wie 2504MAC; J ANGENOMMEN"),
    "NEMA 17, 60 mm, 2,0 A (LDO-42STH60-2004BH)": dict(T=0.83, I=2.0, L=3.3e-3, J=120e-7, m=0.50, note=">= 8,5 kgcm, 3,3 mH lt. Datenblatt; J ANGENOMMEN"),
    "NEMA 23, 56 mm, 2,8 A (23HS22-2804S)": dict(T=1.26, I=2.8, L=2.5e-3, J=300e-7, m=0.70, note="1,26 Nm, 2,5 mH lt. Haendler; J ANGENOMMEN"),
    "NEMA 23, 76 mm, 2,8 A (23HS30-2804S)": dict(T=1.90, I=2.8, L=5.4e-3, J=480e-7, m=1.05, note="1,9 Nm, 5,4 mH lt. Haendler; J ANGENOMMEN")}
PULLEYS = (20, 32, 40)                                                       # GT2-Zaehne (40 / 64 / 80 mm je Umdrehung)
EA_BELT = 1400.0 * 9.0                                                       # N, GT2 9 mm Glasfaser (Naeherung aus der v5-Studie: 1400 N je mm Breite)
def setup():
    from v7 import cad7                                                       # setzt den v12-Parametersatz
    from v5 import study5 as S
    return S.M, S.hexa()
def state(hx, tcp, R=np.eye(3)):
    k = hx.ik(tcp, R); u = np.asarray(k["arm"]); B = np.asarray(k["Bw"]); c = np.asarray(tcp, float) + R @ COM
    A = np.vstack([u.T, np.cross(B - c, u).T]); return k, u, B, c, np.linalg.inv(A)
def jac(hx, tcp, R=np.eye(3), e=0.5):
    """q' (6 x 3) und zweite Ableitungen q'' (6 x 3 x 3) der Wagenhoehen nach der Kopfposition (mm/mm, 1/mm)."""
    p = np.asarray(tcp, float); q0 = np.asarray(hx.ik(p, R)["zc"]); J = np.zeros((6, 3)); Hh = np.zeros((6, 3, 3)); E = np.eye(3) * e; qp = {}
    for a in range(3):
        qa, qb = np.asarray(hx.ik(p + E[a], R)["zc"]), np.asarray(hx.ik(p - E[a], R)["zc"]); J[:, a] = (qa - qb) / (2 * e); Hh[:, a, a] = (qa - 2 * q0 + qb) / e ** 2; qp[a] = (qa, qb)
    for a in range(3):
        for b in range(a + 1, 3):
            f = lambda sa, sb: np.asarray(hx.ik(p + sa * E[a] + sb * E[b], R)["zc"])
            Hh[:, a, b] = Hh[:, b, a] = (f(1, 1) - f(1, -1) - f(-1, 1) + f(-1, -1)) / (4 * e ** 2)
    return J, Hh
def grid(rmax, zs=(0.3, 250.0, 500.0)):
    P = [(0.0, 0.0)] + [(r * math.cos(math.radians(a)), r * math.sin(math.radians(a))) for r in np.arange(35.0, rmax + 1, 35.0) for a in range(0, 360, 30)]
    return [(x, y, z) for z in zs for (x, y) in P]
DIRS = [np.array([math.cos(math.radians(a)), math.sin(math.radians(a)), 0.0]) for a in range(0, 360, 15)]
def arm_loads(hx, pts, tilt=None):
    """Stabkraefte (Zug +) je N Gewicht / je m/s2: Rueckgabe max. Zug bei Ruhe, Zuwachs je m/s2 waagerecht (unguenstigste Richtung), je N Querkraft an der Duese."""
    from v5.kin5 import rot_tilt
    res = []
    for p in pts:
        Rs = [np.eye(3)] if not tilt else [rot_tilt(az, tilt(math.hypot(p[0], p[1]))) for az in range(0, 360, 45) if tilt(math.hypot(p[0], p[1])) > 0]
        for R in Rs:
            k, u, B, c, Ai = state(hx, p, R); fg = Ai @ np.r_[0, 0, M_EFF * G, 0, 0, 0]
            Fa = Ai[:, :3] * M_EFF                                             # N je m/s2
            ka = np.hypot(Fa[:, 0], Fa[:, 1]); kz = Fa[:, 2]
            tip = np.asarray(p, float); Kn = np.array([Ai @ np.r_[d, np.cross(tip - c, d)] for d in DIRS])      # N Stabkraft je N Kraft an der Duese (Reaktion: -F auf den Kopf)
            res.append(dict(p=p, tilt=not np.allclose(R, np.eye(3)), fg=fg, ka=ka, kz=kz, kn=np.abs(Kn).max(axis=0), uz=u[:, 2]))
    return res
def motor_T(mo, n): nc = U_BUS / (2 * mo["L"] * mo["I"] * 200.0); return 0.7 * mo["T"] * min(1.0, nc / max(n, 1e-9)), nc
def feasible(hx, pre, mo, teeth, v, a):
    """True, wenn in allen vorberechneten Lagen / Richtungen Tempo v (mm/s) mit Beschleunigung a (mm/s2, beide Vorzeichen) ohne Schrittverlust geht."""
    r = teeth * 2.0 / (2 * math.pi) * 1e-3; Jr = mo["J"] + 2 * 0.5 * (0.004 * teeth / 20.0) * r ** 2 * (teeth / 20.0)
    for (J, Hh, Ai, uz) in pre:
        for d in DIRS:
            q1 = J @ d; q2 = np.einsum("iab,a,b->i", Hh, d, d)
            for sg in (1.0, -1.0):
                qd = q1 * v * 1e-3; qdd = (q1 * a * sg + q2 * v * v) * 1e-3                     # m/s, m/s2
                f = Ai @ np.r_[M_EFF * (d * a * sg * 1e-3 + np.array([0, 0, G])), 0, 0, 0]
                Fb = M_CAR * (qdd + G) + f * uz + F_FRIC * np.sign(qd + 1e-12)
                tau = np.abs(Fb * r + Jr * qdd / r); n = np.abs(qd) / (2 * math.pi * r)
                for i in range(6):
                    if tau[i] * SF > motor_T(mo, n[i])[0]: return False
    return True
def vmax(hx, pre, mo, teeth, a, hi=3000.0):
    if not feasible(hx, pre, mo, teeth, 20.0, a): return 0.0
    lo = 20.0
    if feasible(hx, pre, mo, teeth, hi, a): return hi
    for _ in range(11):
        mid = 0.5 * (lo + hi)
        if feasible(hx, pre, mo, teeth, mid, a): lo = mid
        else: hi = mid
    return lo
def amax(hx, pre, mo, teeth, v=50.0):
    lo, hi = 0.0, 200000.0
    for _ in range(14):
        mid = 0.5 * (lo + hi)
        if feasible(hx, pre, mo, teeth, v, mid): lo = mid
        else: hi = mid
    return lo
def stiffness(hx, pts, zm, zi):
    f = []
    for p in pts:
        J, Hh = jac(hx, p); q = np.asarray(hx.ik(p, np.eye(3))["zc"]); Lb = (zm - zi) * 1e-3
        kc = np.array([EA_BELT / (max(zm - qi, 30.0) * 1e-3) + EA_BELT / (max(qi - zi, 30.0) * 1e-3 + Lb) for qi in q])
        K = J.T @ np.diag(kc) @ J; Mm = M_EFF * np.eye(3) + J.T @ (M_CAR * np.eye(6)) @ J
        w = np.linalg.eigvals(np.linalg.solve(Mm, K)).real.min(); f.append(math.sqrt(w) / (2 * math.pi))
    return f
def run():
    M, hx = setup(); from . import frame12 as F, kin12
    out = dict(masse_kopf_kg=round(M_EFF, 3), massen=MASS, masse_wagen_kg=round(M_CAR, 3))
    zones = dict(mitte=grid(105.0), ganz=grid(210.0)); pre = {}
    for zn, pts in zones.items():
        pre[zn] = []
        for p in pts:
            J, Hh = jac(hx, p); k, u, B, c, Ai = state(hx, p); pre[zn].append((J, Hh, Ai, u[:, 2]))
    # Uebersetzung Wagen / Kopf
    out["uebersetzung"] = {zn: round(float(max(np.abs(J @ d).max() for (J, Hh, Ai, uz) in pre[zn] for d in DIRS)), 2) for zn in zones}
    out["uebersetzung_z"] = {zn: round(float(max(np.abs(J[:, 2]).max() for (J, Hh, Ai, uz) in pre[zn])), 2) for zn in zones}
    # Karte: Uebersetzung je Bettpunkt (z = 0,3)
    out["karte"] = [dict(x=p[0], y=p[1], ratio=round(float(max(np.abs(J @ d).max() for d in DIRS)), 3)) for p, (J, Hh, Ai, uz) in zip(zones["ganz"], pre["ganz"]) if p[2] < 1]
    # Gelenke
    L0 = arm_loads(hx, zones["ganz"]); Lt = arm_loads(hx, zones["ganz"], tilt=kin12.spec)
    def summ(Ls): return dict(zug_ruhe_max_N=round(float(max(l["fg"].max() for l in Ls)), 2), zug_ruhe_min_N=round(float(min(l["fg"].min() for l in Ls)), 2),
                              zuwachs_je_ms2_N=round(float(max(l["ka"].max() for l in Ls)), 3), zuwachs_je_ms2_hoch_N=round(float(max(np.abs(l["kz"]).max() for l in Ls)), 3), je_N_duese=round(float(max(l["kn"].max() for l in Ls)), 2))
    out["gelenk_senkrecht"] = summ(L0); out["gelenk_geneigt"] = summ(Lt)
    def reserve(Ls, Fm):
        amin = min(float(((Fm - l["fg"]) / np.maximum(l["ka"], 1e-9)).min()) for l in Ls); fmin = min(float(((Fm - l["fg"]) / np.maximum(l["kn"], 1e-9)).min()) for l in Ls); return round(amin, 2), round(fmin, 2)
    out["gelenk_grenzen"] = {f"{Fm:.0f} N": dict(senkrecht=reserve(L0, Fm), geneigt=reserve(Lt, Fm)) for Fm in (5.5, 8.0, 12.0, 20.0, 40.0)}
    # Eigenfrequenz
    fs = stiffness(hx, [p for p in zones["ganz"]], F.Z_DRIVE, F.Z_IDLER); out["eigenfrequenz_Hz"] = dict(min=round(min(fs), 1), max=round(max(fs), 1), mitte_z0=round(fs[0], 1))
    # Motoren
    tab = []
    for nm, mo in MOTORS.items():
        for t in PULLEYS:
            row = dict(motor=nm, zaehne=t, n_eck_rps=round(motor_T(mo, 1)[1], 1), v_wagen_eck=round(motor_T(mo, 1)[1] * t * 2.0, 0))
            for zn in zones:
                row[f"a_max_{zn}"] = round(amax(hx, pre[zn], mo, t), -2)
                for a in (3000.0, 10000.0): row[f"v_{zn}_a{a:.0f}"] = round(vmax(hx, pre[zn], mo, t, a), -1)
            tab.append(row); print(row, flush=True)
    out["motoren"] = tab
    json.dump(out, open(os.path.join(F.OUT, "dyn12.json"), "w"), ensure_ascii=False, indent=1, default=float); return out
if __name__ == "__main__":
    o = run(); print(json.dumps({k: v for k, v in o.items() if k not in ("motoren", "karte")}, ensure_ascii=False, indent=1))
