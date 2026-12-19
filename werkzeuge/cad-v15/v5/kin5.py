"""D5X-TC v5 - Kinematik: Hexapod-Delta (Tuerme frei drehbar, Delta-Mitte versetzt) + 3-PRS-Bett.  Nur numpy."""
import itertools, math
import numpy as np

def rot_tilt(az_deg, tilt_deg):
    a, az = math.radians(tilt_deg), math.radians(az_deg)
    k = np.array([-math.sin(az), math.cos(az), 0.0])
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(a) * K + (1 - math.cos(a)) * K @ K

def rotvec(w):
    th = np.linalg.norm(w)
    if th < 1e-12: return np.eye(3)
    k = w / th
    K = np.array([[0, -k[2], k[1]], [k[2], 0, -k[0]], [-k[1], k[0], 0]])
    return np.eye(3) + math.sin(th) * K + (1 - math.cos(th)) * K @ K

class Hexa:
    """Wagenpunkte P (Welt), Effektorgelenke B (Effektor-System, Ursprung ueber dem TCP in Hoehe h)."""
    def __init__(self, tow=(120.0, 240.0, 0.0), center=(0.0, 0.0), L=520.0, r_car=290.0, p_car=40.0, r_eff=65.0, p_eff=70.0, h=178.0, B=None):
        self.L, self.h, self.tow, self.center = L, h, tow, np.array([center[0], center[1], 0.0])
        P, Bl = [], []
        for phi in tow:
            u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0]); t = np.array([-u[1], u[0], 0.0])
            for s in (-1, 1):
                P.append(self.center + r_car * u + s * p_car * t)
                Bl.append(r_eff * u + s * p_eff * t)
        self.P = np.array(P)
        self.B = np.array(Bl) if B is None else np.array([[b[0], b[1], 0.0] for b in B])   # B: Gelenke relativ zur Duesenachse (x, y)
        self.names = ["A1", "A2", "B1", "B2", "C1", "C2"]
    def ik(self, tcp, R=np.eye(3)):
        pf = np.asarray(tcp, float) + R @ np.array([0, 0, self.h])
        Bw = pf + (R @ self.B.T).T
        d = np.linalg.norm(self.P[:, :2] - Bw[:, :2], axis=1)
        if np.any(d >= self.L): return None
        zc = Bw[:, 2] + np.sqrt(self.L ** 2 - d ** 2)
        top = self.P.copy(); top[:, 2] = zc
        return dict(zc=zc, Bw=Bw, top=top, pf=pf, R=R, theta=np.degrees(np.arcsin(d / self.L)), arm=(top - Bw) / self.L)
    def amp(self, tcp, R=np.eye(3), eps=1e-4):
        q0 = self.ik(tcp, R)["zc"]; J = np.zeros((6, 6))
        for i in range(6):
            d = np.zeros(6); d[i] = eps
            J[:, i] = (self.ik(np.asarray(tcp, float) + d[:3], rotvec(d[3:]) @ R)["zc"] - q0) / eps
        Ji = np.linalg.inv(J); A = Ji[:3]
        worst = max(np.linalg.norm(A @ np.array(s)) for s in itertools.product((-1, 1), repeat=6))
        return worst, math.sqrt((A ** 2).sum()), float(np.degrees(np.abs(Ji[3:]).sum(1).max()))

def min_cone(V):
    a = V.mean(0); a /= np.linalg.norm(a)
    for it in range(400):
        i = np.argmin(V @ a); a = a + 0.02 * (V[i] - a); a /= np.linalg.norm(a)
    return a, math.degrees(math.acos(np.clip((V @ a).min(), -1, 1)))

def seg_dist(p1, q1, p2, q2):
    """kleinster Abstand zweier Strecken."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = d1 @ d1, d2 @ d2, d2 @ r
    if a < 1e-12 and e < 1e-12: return np.linalg.norm(r)
    if a < 1e-12: s, t = 0.0, np.clip(f / e, 0, 1)
    else:
        c = d1 @ r
        if e < 1e-12: t, s = 0.0, np.clip(-c / a, 0, 1)
        else:
            b = d1 @ d2; den = a * e - b * b
            s = np.clip((b * f - c * e) / den, 0, 1) if den > 1e-12 else 0.0
            t = (b * s + f) / e
            if t < 0: t, s = 0.0, np.clip(-c / a, 0, 1)
            elif t > 1: t, s = 1.0, np.clip((b - c) / a, 0, 1)
    return float(np.linalg.norm(p1 + d1 * s - p2 - d2 * t))

class Bed3PRS:
    def __init__(self, tow=(120.0, 240.0, 0.0), center=(0.0, 0.0), rs=270.0, zs=-20.0, rr=270.0, ls=60.0):
        self.rs, self.zs, self.rr, self.ls = rs, zs, rr, ls
        self.c = np.array([center[0], center[1], 0.0])
        self.u = np.array([[math.cos(math.radians(p)), math.sin(math.radians(p)), 0] for p in tow])
        self.t = np.array([[-u[1], u[0], 0] for u in self.u])
        self.sP = self.rs * self.u + np.array([0, 0, zs])       # Kugeln im Plattform-System (Ursprung = Sternmitte, z 0 = Bandebene)
    def solve(self, az, tilt, z=0.0):
        Rt = rot_tilt(az, tilt); x = np.zeros(3)
        def f(x):
            R = Rt @ rotvec(np.array([0, 0, x[2]])); p = np.array([x[0], x[1], z])
            S = (R @ self.sP.T).T + p
            return np.einsum("ij,ij->i", S, self.t), S, R, p
        for it in range(30):
            f0 = f(x)[0]; Jm = np.zeros((3, 3))
            for i in range(3):
                d = np.zeros(3); d[i] = 1e-5
                Jm[:, i] = (f(x + d)[0] - f0) / 1e-5
            x = x - np.linalg.solve(Jm, f0)
        f0, S, R, p = f(x)
        dr = np.einsum("ij,ij->i", S, self.u) - self.rr
        zh = S[:, 2] - np.sqrt(self.ls ** 2 - dr ** 2)
        return dict(R=R, p=p + self.c, S=S + self.c, zh=zh, lean=np.degrees(np.arcsin(dr / self.ls)), q=zh - (self.zs - self.ls))
