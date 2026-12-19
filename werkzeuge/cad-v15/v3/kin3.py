"""D5X-TC v3 - Kinematik (Hexapod-Delta allgemein + 3-PRS-Kippbett), nur numpy."""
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

TOW = (210.0, 330.0, 90.0)

class Hexa:
    def __init__(self, L=520.0, r_car=290.0, p_car=40.0, r_eff=65.0, p_eff=40.0, h=178.0, off=(0.0, 0.0)):
        self.L, self.h = L, h
        P, B = [], []
        for phi in TOW:
            u = np.array([math.cos(math.radians(phi)), math.sin(math.radians(phi)), 0.0]); t = np.array([-u[1], u[0], 0.0])
            for s in (-1, 1):
                P.append(r_car * u + s * p_car * t)
                B.append(r_eff * u + s * p_eff * t + np.array([off[0], off[1], 0.0]))
        self.P, self.B = np.array(P), np.array(B)
        self.names = ["A1", "A2", "B1", "B2", "C1", "C2"]
    def ik(self, tcp, R=np.eye(3)):
        pf = np.asarray(tcp, float) + R @ np.array([0, 0, self.h])
        Bw = pf + (R @ self.B.T).T
        d = np.linalg.norm(self.P[:, :2] - Bw[:, :2], axis=1)
        if np.any(d >= self.L): return None
        zc = Bw[:, 2] + np.sqrt(self.L ** 2 - d ** 2)
        top = self.P.copy(); top[:, 2] = zc
        arm = top - Bw
        return dict(zc=zc, Bw=Bw, top=top, pf=pf, R=R, theta=np.degrees(np.arcsin(d / self.L)), arm=arm / self.L)
    def amp(self, tcp, R=np.eye(3), eps=1e-4):
        """Fehlerverstaerkung: max |dTCP| bei +-1 Fehler an allen 6 Wagen; ausserdem Konditionszahl."""
        q0 = self.ik(tcp, R)["zc"]
        J = np.zeros((6, 6))
        for i in range(6):
            d = np.zeros(6); d[i] = eps
            Rm = rotvec(d[3:]) @ R
            q = self.ik(np.asarray(tcp, float) + d[:3], Rm)["zc"]
            J[:, i] = (q - q0) / eps
        Ji = np.linalg.inv(J)
        A = Ji[:3]
        worst = max(np.linalg.norm(A @ np.array(s)) for s in itertools.product((-1, 1), repeat=6))
        rms = math.sqrt((A ** 2).sum())
        return worst, rms, np.degrees(np.abs(Ji[3:]).sum(1).max())  # Grad Neigefehler je mm (worst)

def min_cone(V):
    """kleinster Kegel (Achse, Halbwinkel) um Einheitsvektoren V (n,3)."""
    a = V.mean(0); a /= np.linalg.norm(a)
    for it in range(400):
        c = V @ a; i = np.argmin(c)
        a = a + 0.02 * (V[i] - a); a /= np.linalg.norm(a)
    return a, math.degrees(math.acos(np.clip((V @ a).min(), -1, 1)))

class Bed3PRS:
    """Plattform mit 3 Kugeln (Radius rs, zs unter Flaeche), jede Kugel bleibt in der Radialebene ihres Turms.
    Strebe (Laenge ls) vom Drehgelenk (Radius rr auf senkrechtem Schlitten) zur Kugel."""
    def __init__(self, rs=270.0, zs=-20.0, rr=270.0, ls=60.0):
        self.rs, self.zs, self.rr, self.ls = rs, zs, rr, ls
        self.u = np.array([[math.cos(math.radians(p)), math.sin(math.radians(p)), 0] for p in TOW])
        self.t = np.array([[-u[1], u[0], 0] for u in self.u])
        self.sP = self.rs * self.u + np.array([0, 0, zs])
    def solve(self, az, tilt, z):
        """Flaechenmitte auf Hoehe z, Normale um tilt in Richtung az; parasitaere x, y, psi so, dass Kugeln in Ebenen."""
        Rt = rot_tilt(az, tilt)
        x = np.zeros(3)
        for it in range(30):
            def f(x):
                R = Rt @ rotvec(np.array([0, 0, x[2]])); p = np.array([x[0], x[1], z])
                S = (R @ self.sP.T).T + p
                return np.einsum("ij,ij->i", S, self.t), S, R, p
            f0, S, R, p = f(x)
            Jm = np.zeros((3, 3))
            for i in range(3):
                d = np.zeros(3); d[i] = 1e-5
                Jm[:, i] = (f(x + d)[0] - f0) / 1e-5
            x = x - np.linalg.solve(Jm, f0)
        f0, S, R, p = f(x)
        rad = np.einsum("ij,ij->i", S, self.u)
        dr = rad - self.rr
        if np.any(np.abs(dr) >= self.ls): return None
        zh = S[:, 2] - np.sqrt(self.ls ** 2 - dr ** 2)
        return dict(R=R, p=p, S=S, zh=zh, lean=np.degrees(np.arcsin(dr / self.ls)), q=zh - (self.zs - self.ls))
