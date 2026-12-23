#!/usr/bin/env python3
# Copyright (C) 2026 Hendrik Schuster, Tom Denner
# SPDX-License-Identifier: AGPL-3.0-or-later
"""DTC (5X) v24: Toleranz- und Wärmerechnung (Issue 147, Punkt 10).

Rechnet, wie weit die Düse danebenliegt, wenn ein Maß der echten Maschine vom Sollmaß abweicht,
was eine Kalibrierung davon wegnimmt und was die Wärme in der Kammer ausmacht.

    python3 toleranz_v24.py                  alles rechnen, schreibt nach ergebnis/
    python3 toleranz_v24.py --form A         schräge statt gerade Seiten
    python3 toleranz_v24.py --masse x.json   andere Maßdatei

Alle Maße stehen in masse_v24.json, Toleranzen, Werkstoffe und Quellen in annahmen.json.
Braucht numpy, für die Bilder matplotlib.

Modell: 3 Wagen, 6 Arme mit Kugelgelenken, Kopf mit 6 Freiheitsgraden. Die Firmware rechnet mit den
Sollmaßen die Wagenhöhen aus. Aus diesen Höhen und den wahren Maßen folgt die wahre Lage der Düse
samt Kippen des Kopfs (Newton-Verfahren, nicht linearisiert).
"""
import argparse
import json
import math
import os

for _v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
    os.environ.setdefault(_v, "1")                                        # viele kleine Matrizen: ein Faden ist am schnellsten
import numpy as np

HIER = os.path.dirname(os.path.abspath(__file__))
TUERME = "ABC"
EZ = np.array([0.0, 0.0, 1.0])


def lade(name):
    with open(name, encoding="utf-8") as f:
        return json.load(f)


# ------------------------------------------------------------------------------------ Geometrie
class Maschine:
    """Sollmaße aus der Maßdatei; wahre Lage der Gelenke mit Abweichungen."""

    def __init__(self, masse, form=None):
        m = self.m = masse
        f = self.f = m["formen"][form or m["form"]]
        self.form = form or m["form"]
        w = np.radians(f["turmwinkel"])
        self.u = np.column_stack([np.cos(w), np.sin(w), 0 * w])          # vom Bett zum Turm
        self.t = np.column_stack([-np.sin(w), np.cos(w), 0 * w])         # quer dazu
        w = np.radians(f["achswinkel"])                                  # Kugelachsen, in Form B anders als die Türme
        self.ku = np.column_stack([np.cos(w), np.sin(w), 0 * w])
        self.kt = np.column_stack([-np.sin(w), np.cos(w), 0 * w])
        mitte = np.array([0.0, f["turmmitte_y"], 0.0])
        self.turm = np.array([mitte + f["turmradius_ab"] * self.u[0], mitte + f["turmradius_ab"] * self.u[1],
                              [0.0, f["turm_c_y"], 0.0]])
        self.c, self.p = float(m["gelenk_vor_turm"]), float(m["halber_kugelabstand"])
        self.re = [m["gelenkkreis_kopf_ab"]] * 2 + [m["gelenkkreis_kopf_c"]]
        self.h, self.L = float(m["gelenkebene_ueber_duese"]), float(m["armlaenge"])
        self.cx = float(m["gelenkmitte_hinter_duese"])
        self.z_fuss = m["turm_z"][0]
        self.z_ref = m["endschalter_z"]
        self.idx = [(n, s) for n in range(3) for s in (-1, 1)]           # Arm j: Turm n, Seite s

    def kopf(self, d):
        """Gelenke am Kopf, Ursprung Düsenspitze"""
        B = []
        for n, s in self.idx:
            r = self.re[n] + g(d, "re", n)
            q = self.p + g(d, "p_kopf", n)
            B.append(np.array([0, self.cx + g(d, "cx", 0), self.h + g(d, "h", 0)]) + r * self.ku[n] + s * q * self.kt[n])
        return np.array(B)

    def wagen(self, zc, d):
        """Gelenke am Wagen für die Wagenhöhen zc (n x 3), wie sie die Firmware will"""
        P = np.empty((len(zc), 6, 3))
        for j, (n, s) in enumerate(self.idx):
            z = zc[:, n]
            # Weg vom Endschalter nach unten: Riementeilung und Ausdehnung des Turms, dazu Endschalterfehler
            zw = self.z_ref + g(d, "z_schalter", n) + (z - self.z_ref) * (1.0 + 1e-3 * g(d, "teilung", n))
            hoch = (z - self.z_fuss) / 1000.0                              # Meter über dem Turmfuß
            yaw = math.radians(g(d, "dreh", n))
            u = self.u[n] * math.cos(yaw) + self.t[n] * math.sin(yaw)
            t = -self.ku[n] * math.sin(yaw) + self.kt[n] * math.cos(yaw)
            radial = g(d, "r_turm", n) + g(d, "schief_r", n) * hoch + bogen(d, "bogen_r", n, z)
            quer = g(d, "t_turm", n) + g(d, "schief_t", n) * hoch + bogen(d, "bogen_t", n, z)
            fuss = self.turm[n] + np.outer(radial, self.u[n]) + np.outer(quer, self.t[n])
            q = self.p + g(d, "p_wagen", n)
            P[:, j] = fuss - (self.c + g(d, "c", n)) * u + s * q * t
            P[:, j, 2] = zw + s * 0.5 * g(d, "achse", n)
        return P

    def arme(self, d):
        return np.array([self.L + g(d, "arm", n) + s * 0.5 * g(d, "arm_paar", n) for n, s in self.idx])

    def soll_hoehen(self, Q):
        """Rückwärtsrechnung der Firmware mit Sollmaßen: Wagenhöhen (n x 3)"""
        B = self.kopf({})
        out = []
        for n in range(3):
            P = self.turm[n] - self.c * self.u[n]
            b = B[2 * n:2 * n + 2].mean(0)
            dxy = Q[:, :2] + b[:2] - P[:2]
            out.append(Q[:, 2] + b[2] + np.sqrt(self.L ** 2 - (dxy ** 2).sum(1)))
        return np.array(out).T

    def armwinkel(self, Q):
        zc = self.soll_hoehen(Q)
        P = self.wagen(zc, {})
        a = P - (Q[:, None, :] + self.kopf({})[None])
        return np.degrees(np.arccos(np.clip(a[:, :, 2] / self.L, -1, 1))).max(1)

    def fehler(self, Q, d):
        """Abweichung der Düse (n x 3, mm) und Kippen des Kopfs (n x 3, rad) bei den Abweichungen d"""
        P, B, L = self.wagen(self.soll_hoehen(Q), d), self.kopf(d), self.arme(d)
        x = np.zeros((len(Q), 6))
        for _ in range(12):
            R = drehung(x[:, 3:])
            r = np.einsum("nij,kj->nki", R, B)
            a = Q[:, None] + x[:, None, :3] + r - P
            f = (a ** 2).sum(2) - L ** 2
            J = np.concatenate([2 * a, 2 * np.cross(r, a)], 2)
            dx = np.linalg.solve(J, -f[..., None])[..., 0]
            x += dx
            if np.abs(dx).max() < 1e-11:
                break
        else:
            raise RuntimeError("Vorwärtsrechnung läuft nicht zusammen, Abweichung zu groß")
        return x[:, :3], x[:, 3:]


def g(d, name, n):
    v = d.get(name, 0.0)
    return float(v[n]) if isinstance(v, (list, tuple, np.ndarray)) else float(v)


def bogen(d, name, n, z):
    """Krummer Turm: entweder Stichmaß (halbe Sinuswelle über den Turm) oder fertige Biegelinie (z, w)"""
    v = d.get(name)
    if v is None:
        return np.zeros_like(z)
    v = v[n]
    if np.isscalar(v):
        return v * np.sin(np.pi * np.clip((z + 21.5) / 1183.5, 0, 1))
    return np.interp(z, v[0], v[1])


def drehung(w):
    """Drehmatrizen aus Drehvektoren (n x 3)"""
    a = np.linalg.norm(w, axis=1)
    k = np.where(a[:, None] > 1e-15, w / np.maximum(a, 1e-15)[:, None], 0)
    K = np.zeros((len(w), 3, 3))
    K[:, 0, 1], K[:, 0, 2], K[:, 1, 2] = -k[:, 2], k[:, 1], -k[:, 0]
    K = K - K.transpose(0, 2, 1)
    s, c = np.sin(a)[:, None, None], (1 - np.cos(a))[:, None, None]
    return np.eye(3)[None] + s * K + c * (K @ K)


# ------------------------------------------------------------------------------------ Messpunkte
def raum(m, zs=None, nr=(1 / 3, 2 / 3, 1.0), na=12):
    """Punkte im Druckraum: Mitte und Ringe in mehreren Höhen"""
    zs = np.linspace(0, m["druckhoehe"], 6) if zs is None else zs
    ph = np.linspace(0, 2 * np.pi, na, endpoint=False)
    e = [(0.0, 0.0)] + [(r * m["druckradius"] * math.cos(a), r * m["druckradius"] * math.sin(a)) for r in nr for a in ph]
    return np.array([(x, y, z) for z in zs for x, y in e]), len(e)


def ohne_lage(Q, e):
    """Verschieben und Verdrehen des ganzen Drucks herausrechnen: das macht ein Teil nicht ungenau"""
    n = len(Q)
    A = np.zeros((2 * n, 3))
    A[:n, 0], A[n:, 1] = 1, 1
    A[:n, 2], A[n:, 2] = -Q[:, 1], Q[:, 0]
    b = np.concatenate([e[:, 0], e[:, 1]])
    r = b - A @ np.linalg.lstsq(A, b, rcond=None)[0]
    return np.column_stack([r[:n], r[n:]])


class Kalibrierung:
    """Zieht vom Fehlerfeld ab, was die Firmware durch Anpassen ihrer Maße wegnehmen kann.

    keine: nur Z-Null in der Mitte · z: Antasten des Betts (3 Endschalter, Radius gemeinsam, 2 Turmwinkel,
    wie DELTA_CALIBRATE) · voll: dazu Messplatte (je Turm Radius, Winkel und Armlänge, dazu Riementeilung)"""
    STUFEN = {
        "z": [("z_schalter", 0), ("z_schalter", 1), ("z_schalter", 2), ("r_turm", None), ("t_turm", 0), ("t_turm", 1)],
        "voll": [(k, n) for k in ("z_schalter", "r_turm", "t_turm", "arm") for n in range(3)] + [("teilung", None)],
    }

    def __init__(self, M):
        self.M = M
        self.Q, self.ne = raum(M.m)                                     # Auswertung im ganzen Druckraum
        self.Qb, _ = raum(M.m, zs=[0.0], nr=(0.35, 0.65, 0.95), na=12)  # Antastpunkte auf dem Bett
        self.Qh = np.array([(x, y, 200.0) for x, y in ((0, 0), (120, 0), (0, 120), (-120, 0), (0, -120))])  # Messkörper 200 hoch
        # Punktpaare mit 80 bis 130 mm Abstand in einer Schicht: daraus der Maßfehler auf 100 mm
        xy = self.Q[:self.ne, :2]
        i, j = np.triu_indices(self.ne, 1)
        ab = np.linalg.norm(xy[i] - xy[j], axis=1)
        w = (ab > 80) & (ab < 130)
        self.pi, self.pj, self.pd = i[w], j[w], ab[w]
        self.pr = (xy[self.pi] - xy[self.pj]) / self.pd[:, None]
        self.G = {}
        for s, par in self.STUFEN.items():
            felder = [self._feld(self._einzel(k, n, 0.1)) for k, n in par]
            self.G[s] = [np.array([f[i] / 0.1 for f in felder]).T for i in range(3)]

    @staticmethod
    def _einzel(k, n, v):
        return {k: v if n is None else [v if i == n else 0.0 for i in range(3)]}

    def _feld(self, d):
        """[Messwerte Bett Z], [Messwerte Platte XY + Höhe], [Auswertefeld x, y, z je Punkt]"""
        eb, _ = self.M.fehler(self.Qb, d)
        eh, _ = self.M.fehler(self.Qh, d)
        e, _ = self.M.fehler(self.Q, d)
        return eb[:, 2], np.concatenate([ohne_lage(self.Qb, eb).ravel(), eh[:, 2]]), e.ravel()

    def rest(self, d, stufe, rausch=None, sig=(0.01, 0.05)):
        """Fehlerfeld nach der Kalibrierung (x, y ohne Lage; z gegen Bettmitte), dazu Kippen in Grad"""
        fz, fx, f = self._feld(d)
        _, kipp = self.M.fehler(self.Q, d)
        if stufe != "keine":
            Gz, Gx, Ge = self.G[stufe]
            if rausch is not None:
                fz, fx = fz + rausch.normal(0, sig[0], len(fz)), fx + rausch.normal(0, sig[1], len(fx))
            if stufe == "z":
                A, b = Gz / sig[0], fz / sig[0]
            else:
                A, b = np.vstack([Gz / sig[0], Gx / sig[1]]), np.concatenate([fz / sig[0], fx / sig[1]])
            # schwache Vorgabe: Maße liegen innerhalb rund 1 mm, das hält nicht beobachtbare Richtungen fest
            A, b = np.vstack([A, np.eye(A.shape[1])]), np.concatenate([b, np.zeros(A.shape[1])])
            f = f - Ge @ np.linalg.lstsq(A, b, rcond=None)[0]
        e = f.reshape(-1, 3).copy()
        e[:, 2] -= e[0, 2]
        e[:, :2] = ohne_lage(self.Q, e)
        return e, np.degrees(np.hypot(kipp[:, 0], kipp[:, 1]))

    def kenn(self, d, stufe="keine", **k):
        """xy: größter Lagefehler im Druckraum · mass: größter Maßfehler auf 100 mm Teilelänge · bett: Welligkeit in Z auf dem Bett (nimmt das Bettnetz weg)
        hoehe: größter Höhenfehler oberhalb, nach Abzug des Bettnetzes · kipp: größtes Kippen des Kopfs in Grad"""
        e, kipp = self.rest(d, stufe, **k)
        ne = self.ne
        netz = e[:ne, 2]
        exy = e[:, :2].reshape(-1, ne, 2)
        mass = max(float(np.abs(((v[self.pi] - v[self.pj]) * self.pr).sum(1) / self.pd * 100).max()) for v in exy)
        return dict(xy=float(np.hypot(e[:, 0], e[:, 1]).max()), mass=mass, bett=float(np.abs(netz).max()),
                    hoehe=float(np.abs(e[:, 2].reshape(-1, ne) - netz).max()), kipp=float(kipp.max()))


# ------------------------------------------------------------------------------------ Wärme
def verbund(W, seite=1.0, dT=1.0, gegen=(), halt=None):
    """Turm (Alu) mit aufgeschraubter Stahlschiene als Verbundstab.
    Rückgabe: freie Krümmung radial / quer je mm, Biegesteifigkeiten, Kraft in der Schiene.
    gegen: Stäbe als Gegengewicht, je (Querschnitt mm2, y, x) ab Profilmitte, y zur Schiene hin, x zur Schienenseite hin,
           aus Stahl oder mit eigenem (…, E, Ausdehnung in 10^-6/K)
    halt: so viel Kraft (N) halten die Schrauben eines Stabs an dieser Stelle; was mehr zieht, rutscht. None: rutscht nie"""
    a, s = W["turmprofil"], W["schiene"]
    e_a = a["alpha"] * 1e-6 * dT
    staebe = [(s["E"] * s["A"], s["y"], s["x"] * seite, s["alpha"] * 1e-6 * dT)]
    for A_, y, x, *w in gegen:
        E_, al = w or (s["E"], s["alpha"])
        staebe.append((E_ * A_, y, x * seite, al * 1e-6 * dT))
    v = [np.array([1.0, y, x]) for _, y, x, _ in staebe]
    Er, Eq = a["E"] * a["I_radial"] + s["E"] * s["I"], a["E"] * a["I_quer"] + s["E"] * s["I"]
    rutscht = [False] * len(staebe)
    voll = None
    while True:
        K, F = np.diag([a["E"] * a["A"], Er, Eq]), np.array([a["E"] * a["A"] * e_a, 0.0, 0.0])
        for (EA, _, _, e_s), vi, r in zip(staebe, v, rutscht):
            if r:
                F = F - math.copysign(halt, e_a - e_s) * vi      # gerutschter Stab zieht nur noch mit der Reibkraft
            else:
                K = K + EA * np.outer(vi, vi)
                F = F + EA * e_s * vi
        voll = K if voll is None else voll
        u = np.linalg.solve(K, F)
        kraft = [math.copysign(halt, e_a - e_s) if r else EA * (vi @ u - e_s) for (EA, _, _, e_s), vi, r in zip(staebe, v, rutscht)]
        neu = [r or (halt is not None and abs(f) > halt + 1e-9) for r, f in zip(rutscht, kraft)]
        if neu == rutscht:
            break
        rutscht = neu
    S = np.linalg.inv(np.linalg.inv(voll)[1:, 1:])               # Biegesteifigkeit um die Schwerachsen
    return u[1], u[2], S[0, 0], S[1, 1], kraft[0]


def biegelinie(masse, W, dT, k_ring, schlupf=True, gegen=(), schrauben=None, n=120):
    """Biegelinie des Turms radial und quer (z, w): unten und oben gelenkig, in der Mitte Feder k_ring (N/mm).
    Mit Schlupf trägt jede Schraube nur ihre Reibkraft, die Kraft baut sich von den Enden her auf.
    schrauben: Reibkraft jeder Schienenschraube einzeln (N), sonst alle gleich nach Anzugsmoment"""
    z0, z1 = masse["turm_z"]
    s0, s1 = masse["schiene_z"]
    _, _, EIr, EIq, kraft = verbund(W, 1.0, dT, gegen)
    r = W["schienenschrauben"]
    reib = r["mu"] * r["moment_Nmm"] / (r["K"] * r["d"])
    z = np.linspace(z0, z1, n + 1)
    zm = 0.5 * (z[1:] + z[:-1])
    auf = (zm > s0) & (zm < s1)
    # Haltekraft: Reibung aller Schrauben zwischen der Stelle z und dem Schienenende, die schwächere Seite zählt
    zs = np.arange(s0 + r["rand"], s1, r["teilung"])
    rs = np.full(len(zs), reib) if schrauben is None else np.asarray(schrauben, float)
    halt = np.array([min(rs[zs < q].sum(), rs[zs > q].sum()) for q in zm])
    je = {k: verbund(W, 1.0, dT, gegen, k if schlupf else None)[:2] for k in set(halt[auf])}
    kap = np.array([je[k] if d else (0.0, 0.0) for k, d in zip(halt, auf)])
    alu = W["turmprofil"]
    out = []
    for q, EI_v, EI_a in ((0, EIr, alu["E"] * alu["I_radial"]), (1, EIq, alu["E"] * alu["I_quer"])):
        h = np.diff(z)
        EI = np.where(auf, EI_v, EI_a)
        K, F = np.zeros((2 * n + 2,) * 2), np.zeros(2 * n + 2)
        for i in range(n):
            l, e = h[i], EI[i]
            k = e / l ** 3 * np.array([[12, 6 * l, -12, 6 * l], [6 * l, 4 * l * l, -6 * l, 2 * l * l],
                                       [-12, -6 * l, 12, -6 * l], [6 * l, 2 * l * l, -6 * l, 4 * l * l]])
            ii = slice(2 * i, 2 * i + 4)
            K[ii, ii] += k
            # Dehnung e0 + kap * y mit y zur Schiene hin, dann ist w'' = kap für w von der Schiene weg
            F[ii] += e * kap[i, q] * np.array([0, -1, 0, 1])
        im = int(np.argmin(np.abs(z - masse["mittelring_z"])))
        K[2 * im, 2 * im] += k_ring
        frei = [i for i in range(2 * n + 2) if i not in (0, 2 * n)]
        w = np.zeros(2 * n + 2)
        w[frei] = np.linalg.solve(K[np.ix_(frei, frei)], F[frei])
        out.append((z, w[0::2]))
    return out, dict(kraft=kraft, reib=reib, noetig=abs(kraft) / reib)


def waerme(M, W, T, arm="CFK", k_ring=2000.0, schlupf=True, gegen=(), bogen_an=True, plast=None, quer_schicht=False,
           schrauben=None):
    """Abweichungen der Maschine gegen den Zustand bei 20 Grad.
    T: Temperaturen von arm, turm, rahmen_unten, rahmen_oben, kopf (Grad C)"""
    m, a = M.m, W["alpha"]
    d = {}
    d20 = {k: v - 20.0 for k, v in T.items()}
    al = a["alu_profil"] * 1e-6
    # Arm: Rohr und die beiden Gelenkschalen aus Kunststoff
    lk = m["arm_kunststoff_je_ende"]["wie_CAD"] if plast is None else plast
    d["arm"] = d20["arm"] * 1e-6 * (a["arm_" + arm] * (M.L - 2 * lk) + 2 * lk * a["schale"])
    # Kopfplatte
    d["re"] = [r * a["kopfplatte"] * 1e-6 * d20["kopf"] for r in M.re]
    d["p_kopf"] = M.p * a["kopfplatte"] * 1e-6 * d20["kopf"]
    d["p_wagen"] = M.p * a["stahl"] * 1e-6 * d20["arm"]
    # Rahmen wächst von der Bettmitte weg; ist er oben wärmer als unten, stehen die Türme schief
    r_, t_, sr, st = [], [], [], []
    hoch = (m["turm_z"][1] - m["turm_z"][0]) / 1000.0
    for n in range(3):
        for liste, ri in ((r_, M.u[n]), (t_, M.t[n])):
            liste.append(al * d20["rahmen_unten"] * float(M.turm[n] @ ri))
        for liste, ri in ((sr, M.u[n]), (st, M.t[n])):
            liste.append(al * (d20["rahmen_oben"] - d20["rahmen_unten"]) * float(M.turm[n] @ ri) / hoch)
    d["r_turm"], d["t_turm"], d["schief_r"], d["schief_t"] = r_, t_, sr, st
    # Wagen aus gedrucktem PA-CF
    d["c"] = m["wagen_kunststoff"] * 1e-6 * d20["arm"] * a["druck_quer" if quer_schicht else "druck_laengs"]
    # Der Riemen läuft zwischen zwei Rollen am Turm und wird mit ihm gedehnt: jeder Weg wächst wie der Turm
    d["teilung"] = al * d20["turm"] * 1e3
    d["z_schalter"] = al * d20["turm"] * (M.z_ref - m["bodenring_z"]) - al * d20["rahmen_unten"] * (0 - m["bodenring_z"])
    if bogen_an:
        # gegen: für alle Türme gleich oder als dict je Turm
        lin = [biegelinie(m, W, d20["turm"], k_ring, schlupf, gegen.get(n, ()) if isinstance(gegen, dict) else gegen, schrauben)[0] for n in TUERME]
        sg = [-1, 1, 1]                                                   # Seite der Schiene am Turm (CAD)
        # Biegelinie zählt von der Schiene weg: radial also nach außen, quer zur schienenlosen Seite
        d["bogen_r"] = [l[0] for l in lin]
        d["bogen_t"] = [(l[1][0], -s * l[1][1]) for s, l in zip(sg, lin)]
    return d


def gleitend(W, reib):
    """Reibkraft je Schienenschraube, wenn nur die mittlere fest sitzt und die übrigen gleiten"""
    q = W["schiene_gleitend"]
    f = np.full(q["schrauben"], float(reib))
    r = W["schienenschrauben"]
    f[q["schrauben"] // 2] = r["mu"] * r["moment_Nmm"] / (r["K"] * r["d"])
    return f


def schienenlast(M, W):
    """Größte Kräfte (N) und Momente (Nm) der Arme auf einen Wagen bei der angenommenen Kraft an der Düse, beliebige Richtung.
    Daraus die Vorspannung je Schraube, bei der die Schiene gerade noch überall aufliegt."""
    q, m = W["schiene_gleitend"], M.m
    D = np.array([(x, m["dock_y"], m["dock_z"]) for x in m["docks_x"].values()])
    Q = np.vstack([raum(m)[0], D])
    P, B = M.wagen(M.soll_hoehen(Q), {}), M.kopf({})
    seite = [-1, 1, 1]
    richtung = [(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a), 0, 0, 0)
                for a in np.linspace(0, np.pi, 9) for b in np.linspace(0, 2 * np.pi, 16, endpoint=False)]
    out = []
    for i, x in enumerate(Q):
        l = P[i] - x - B
        l /= np.linalg.norm(l, axis=1)[:, None]                            # vom Kopf zum Wagen
        S = np.linalg.solve(np.vstack([l.T, np.cross(B, l).T]), -q["kraft_duese"] * np.array(richtung).T)  # Zug positiv
        for n in range(3):
            js = [j for j, (k, _) in enumerate(M.idx) if k == n]
            quer = M.t[n] * seite[n]
            F = -S[js, :, None] * l[js][:, None, :]                        # Kraft auf den Wagen, Arm x Richtung x xyz
            zug, seit, z = F @ -M.u[n], F @ quer, F[..., 2]
            ab = ((P[i][js] - M.turm[n]) @ quer)[:, None] - W["schiene"]["x"]
            laengs = (seit * (m["gelenk_vor_turm"] - q["schiene_mitte_y"]) - zug * ab).sum(0)
            nick = z.sum(0) * (m["gelenk_vor_turm"] - q["riemen_y"])
            out.append([np.abs(S[js]).max(0), zug.sum(0), np.abs(seit.sum(0)), np.abs(laengs) / 1e3, np.abs(nick) / 1e3])
    o = np.concatenate(out, axis=1).max(axis=1)
    noetig = o[1] / 2 + o[3] * 1e3 / 2 / q["halbe_auflage"] + o[4] * 1e3 / W["schienenschrauben"]["teilung"]
    return dict(zip(("arm", "zug", "quer", "laengs_Nm", "nick_Nm"), o.tolist()), noetig=float(noetig))


def temperaturen(W, T_kammer, anteil=None, oben=None):
    r = W["rahmen_anteil"] if anteil is None else anteil
    o = W["rahmen_oben_mehr"] if oben is None else oben
    dT = T_kammer - 20.0
    return dict(arm=T_kammer, turm=T_kammer, kopf=T_kammer, rahmen_unten=20 + r * dT, rahmen_oben=20 + min(1.0, r + o) * dT)


def dockversatz(M, W, T, d, x):
    """Wohin rückt das Dock gegen die Düse, wenn beide bei 20 Grad genau übereinander lagen (x, y, z)"""
    m, al = M.m, W["alpha"]["alu_profil"] * 1e-6
    q = np.array([[x, m["dock_y"], m["dock_z"]]])
    e, _ = M.fehler(np.vstack([q, [[0, 0, 0]]]), d)
    du, do = T["rahmen_unten"] - 20, T["rahmen_oben"] - 20
    dT = 0.5 * (du + do)
    dock = np.array([al * dT * x,
                     al * dT * m["dockholm_innen_y"] + W["alpha"]["druck_laengs"] * 1e-6 * (T["arm"] - 20) * (m["dock_y"] - m["dockholm_innen_y"]),
                     al * dT * (m["dockholm_z"] - m["bodenring_z"]) - al * du * (0 - m["bodenring_z"])])
    duese = e[0] - np.array([0, 0, e[1, 2]])                               # Z-Null in der Bettmitte neu angetastet
    return dock - duese


def aufwaermen(M, W, T_ziel, arm, zeiten, anteil=None, k_ring=2000.0):
    """Höhe der Düse über der Bettmitte beim Aufheizen, jede Baugruppe mit eigener Zeitkonstante (Minuten)"""
    tau = W["zeitkonstanten_min"]
    end = temperaturen(W, T_ziel, anteil)
    z = []
    for t in zeiten:
        def erw(name, ziel):
            # Reihe aus Kammerluft und Bauteil
            a, b = tau["luft"], tau[name]
            return 20 + (ziel - 20) * (1 - (b * math.exp(-t / b) - a * math.exp(-t / a)) / (b - a))
        T = dict(arm=erw("arm", end["arm"]), kopf=erw("arm", end["kopf"]), turm=erw("turm", end["turm"]),
                 rahmen_unten=erw("rahmen", end["rahmen_unten"]), rahmen_oben=erw("rahmen", end["rahmen_oben"]))
        e, _ = M.fehler(np.zeros((1, 3)), waerme(M, W, T, arm, k_ring))
        z.append(e[0, 2])
    return np.array(z)


# ------------------------------------------------------------------------------------ Auswertung
def zeilen_rechnen(K, A):
    """Je Maß: Wirkung einer üblichen Abweichung ohne, mit einfacher und mit voller Kalibrierung"""
    out = []
    for z in A["masse"]:
        v = z["ueblich"]
        # 'je': jeder Turm einmal allein, der schlechteste zählt
        faelle = [{z["groesse"]: v}] if z["art"] == "alle" else [{z["groesse"]: [v * (i == n) for i in range(3)]} for n in range(3)]
        w = {}
        for s in ("keine", "z", "voll"):
            r = [K.kenn(f, "keine" if z.get("wechselnd") else s) for f in faelle]
            w[s] = {k: max(q[k] for q in r) for k in r[0]}
        out.append(dict(z, wirkung=w))
    return out


def wuerfeln(A, art, rng):
    """Eine Maschine mit zufälligen Abweichungen, gleichverteilt in den Grenzen. art: 'ueblich' oder 'soll'"""
    d = {}
    for z in A["masse"]:
        tol = z.get(art)
        if tol is None or z.get("nicht_in_summe"):
            continue
        name = z["groesse"]
        v = rng.uniform(-tol, tol) * np.ones(3) if z["art"] == "alle" else rng.uniform(-tol, tol, 3)
        d[name] = np.asarray(d.get(name, np.zeros(3))) + v
    return {k: list(v) for k, v in d.items()}


def docklage(M, A, art, n=400, seed=1):
    """Wie weit steht der Kopf neben dem Dock, bevor es eingelernt ist (Z-Null in der Bettmitte), 95 von 100 Maschinen"""
    rng = np.random.default_rng(seed)
    m = M.m
    Q = np.array([(x, m["dock_y"], m["dock_z"]) for x in m["docks_x"].values()] + [(0, 0, 0)])
    w = []
    for _ in range(n):
        e, dreh = M.fehler(Q, wuerfeln(A, art, rng))
        e = np.abs(e[:-1] - [0, 0, e[-1, 2]]).max(axis=0)
        w.append([*e, np.degrees(np.linalg.norm(dreh[:-1], axis=1)).max()])
    return dict(zip(("seitlich", "tiefe", "hoehe", "kipp"), np.quantile(w, 0.95, axis=0).tolist()))


def zufall(K, A, art, stufe, n=400, seed=1, rausch=True):
    """Alle Toleranzen gleichzeitig, ausgewertet im Druckraum"""
    rng = np.random.default_rng(seed)
    werte = []
    for _ in range(n):
        werte.append(K.kenn(wuerfeln(A, art, rng), stufe, rausch=rng if rausch else None))
    return {k: float(np.quantile([w[k] for w in werte], 0.95)) for k in werte[0]}


def f2(x, n=2):
    return f"{x:.{n}f}".replace(".", ",")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--masse", default=os.path.join(HIER, "masse_v24.json"))
    ap.add_argument("--annahmen", default=os.path.join(HIER, "annahmen.json"))
    ap.add_argument("--form", choices=["A", "B"])
    ap.add_argument("--aus", default=os.path.join(HIER, "ergebnis"))
    ap.add_argument("--n", type=int, default=400, help="Zahl der gewürfelten Maschinen")
    ap.add_argument("--ohne-bilder", action="store_true")
    a = ap.parse_args()
    m, A = lade(a.masse), lade(a.annahmen)
    W = A["werkstoffe"]
    M = Maschine(m, a.form)
    K = Kalibrierung(M)
    os.makedirs(a.aus, exist_ok=True)
    E = dict(form=M.form)

    # 1 Prüfung der Grundlage: Armwinkel im Druckraum und an den Docks
    D = np.array([(x, m["dock_y"], m["dock_z"]) for x in m["docks_x"].values()])
    E["armwinkel"] = dict(druckraum=float(M.armwinkel(K.Q).max()), docks=float(M.armwinkel(D).max()))

    # 2 Einzelwirkung und Summe
    E["zeilen"] = zeilen_rechnen(K, A)
    E["summe"] = {f"{art}/{s}": zufall(K, A, art, s, a.n) for art in ("ueblich", "soll") for s in ("keine", "z", "voll")}

    nut, cfk = W["gegenstaebe"]["nut_hinten"], W["gegenstaebe"]["nut_hinten_cfk"]
    gl = W["schiene_gleitend"]
    lose = gleitend(W, gl["vorspannung"] * gl["mu"])
    # 3 Wärme: kalt eingestellt, warm benutzt / warm eingestellt
    E["waerme"] = []
    for T in A["kammer"]:
        t = temperaturen(W, T)
        for arm in ("CFK", "Alu", "Stahl"):
            d = waerme(M, W, t, arm)
            e0, _ = M.fehler(np.zeros((1, 3)), d)
            E["waerme"].append(dict(T=T, arm=arm, arm_mm=d["arm"], duese_z=float(e0[0, 2]), gleitend={s: K.kenn(waerme(M, W, t, arm, schrauben=lose), s) for s in ("keine", "voll")},
                                    **{s: K.kenn(d, s) for s in ("keine", "z", "voll")}))
    # 4 Beitrag jeder Baugruppe bei höchster Temperatur
    T = max(A["kammer"])
    voll = temperaturen(W, T)
    E["anteile"] = []
    d = waerme(M, W, voll)
    for name, keys in (("Arme (CFK-Rohr und Schalen)", ["arm"]), ("Turm wird länger", ["teilung", "z_schalter"]),
                       ("Rahmen wird größer", ["r_turm", "t_turm"]), ("Rahmen oben wärmer als unten", ["schief_r", "schief_t"]),
                       ("gedruckter Wagen", ["c"]), ("Turm biegt sich (Stahlschiene auf Alu)", ["bogen_r", "bogen_t"]),
                       ("Kopfplatte und Gelenkbolzen", ["re", "p_kopf", "p_wagen"])):
        q = {k: d[k] for k in keys}
        e0, _ = M.fehler(np.zeros((1, 3)), q)
        E["anteile"].append(dict(name=name, duese_z=float(e0[0, 2]), **K.kenn(q)))
    # 5 Verbiegung des Turms, verschiedene Annahmen
    E["bogen"] = []
    for name, kw in (("Turm frei, Schiene rutscht nicht (Obergrenze)", dict(k_ring=0.0, schlupf=False)),
                     ("Turm frei, Schiene rutscht an den Enden", dict(k_ring=0.0)),
                     ("Mittelring hält mit 2.000 N/mm (Rechenwert)", dict(k_ring=2000.0)),
                     *[(f"dazu Schiene gleitend, {gl['vorspannung']:.0f} N je Schraube, Reibwert {f2(mu)}", dict(k_ring=2000.0, schrauben=gleitend(W, gl["vorspannung"] * mu)))
                       for mu in (gl["mu_von"], gl["mu"], gl["mu_bis"])],
                     ("Schiene fest, dazu 2 CFK-Flachstäbe 18 × 6 in den hinteren Nuten", dict(k_ring=2000.0, gegen=cfk)),
                     ("wie davor, eingeklebt und Schiene rutscht nicht", dict(k_ring=2000.0, schlupf=False, gegen=cfk)),
                     ("Schiene fest, dazu 2 Flachstähle 18 × 6 in den hinteren Nuten", dict(k_ring=2000.0, gegen=nut))):
        lin, info = biegelinie(m, W, T - 20.0, **kw)
        d = waerme(M, W, voll, **kw)
        q = {k: d[k] for k in ("bogen_r", "bogen_t")}
        E["bogen"].append(dict(name=name, radial=float(np.abs(lin[0][1]).max()), quer=float(np.abs(lin[1][1]).max()),
                               ohne=K.kenn(q), voll=K.kenn(q, "voll"), **info))
    # Firmware rechnet die Biegeform heraus, trifft aber nur 70 % des Betrags
    q = {k: [(z, 0.3 * w) for z, w in waerme(M, W, voll)[k]] for k in ("bogen_r", "bogen_t")}
    E["bogen"].append(dict(name="Schiene fest, Firmware rechnet die Biegung heraus (Betrag um 30 % falsch)", radial=float(max(np.abs(w).max() for _, w in q["bogen_r"])),
                           quer=float(max(np.abs(w).max() for _, w in q["bogen_t"])), ohne=K.kenn(q), voll=K.kenn(q, "voll")))
    E["schienenlast"] = schienenlast(M, W)
    # 6 Docks: bei 55 Grad eingelernt, bei anderer Temperatur angefahren
    E["docks"] = []
    v = {}
    for T_ in [20] + A["kammer"]:
        t = temperaturen(W, T_)
        d = waerme(M, W, t) if T_ > 20 else {}
        v[T_] = {k: dockversatz(M, W, t, d, x) for k, x in m["docks_x"].items()}
    for T_ in v:
        diff = np.array([v[T_][k] - v[T][k] for k in v[T_]])
        E["docks"].append(dict(T=T_, seitlich=float(np.abs(diff[:, 0]).max()), tiefe=float(np.abs(diff[:, 1]).max()),
                               hoehe=float(np.abs(diff[:, 2]).max())))
    E["docklage"] = {art: docklage(M, A, art, a.n) for art in ("ueblich", "soll")}
    # 7 Aufwärmen
    zeit = np.arange(0, 241, 5.0)
    E["aufwaermen"] = dict(zeit=zeit.tolist(), **{arm: aufwaermen(M, W, T, arm, zeit).tolist() for arm in ("CFK", "Alu", "Stahl")})
    # 8 Riemenspannung beim Aufheizen
    EA, ab = W["riemen"]["EA"], W["riemen"]["alpha"] * 1e-6
    al = W["alpha"]["alu_profil"] * 1e-6
    dT = T - 20.0
    E["riemen"] = dict(vor=W["riemen"]["vorspannung"], warm=W["riemen"]["vorspannung"] + EA * (al - ab) * dT,
                       turm_kalt=W["riemen"]["vorspannung"] - EA * ab * dT, erlaubt=W["riemen"]["erlaubt"])
    # 9 Empfindlichkeit gegen die unsicherste Annahme: Temperatur des Rahmens
    E["rahmen_anteil"] = []
    for r in (0.3, 0.5, 0.8):
        d = waerme(M, W, temperaturen(W, T, r))
        E["rahmen_anteil"].append(dict(anteil=r, **K.kenn(d), voll=K.kenn(d, "voll")))
    # 10 Kunststoff in der Kette
    E["kunststoff"] = []
    for name, kw in (("Schale 30 mm je Ende wie im CAD", {}), ("Rohr bis 14 mm an die Kugel", dict(plast=m["arm_kunststoff_je_ende"]["Vorschlag"])),
                     ("Wagen mit Schichten quer zum Ausleger gedruckt", dict(quer_schicht=True))):
        d = waerme(M, W, voll, **kw)
        E["kunststoff"].append(dict(name=name, arm=d["arm"], wagen=d["c"], **K.kenn(d)))

    with open(os.path.join(a.aus, "ergebnis.json"), "w", encoding="utf-8") as f:
        json.dump(E, f, ensure_ascii=False, indent=1)
    bericht(E, M, A, os.path.join(a.aus, "tabellen.md"))
    if not a.ohne_bilder:
        import bilder
        bilder.alle(E, M, A, a.aus)
    print(open(os.path.join(a.aus, "tabellen.md"), encoding="utf-8").read())


def bericht(E, M, A, ziel):
    T, W = max(A["kammer"]), A["werkstoffe"]
    L = [f"# Rechenergebnis Toleranzen und Wärme, v24 Form {E['form']}", "",
         "Automatisch geschrieben von toleranz_v24.py. Alles gerechnet, nichts gemessen.", "",
         f"Größter Armwinkel: Druckraum {f2(E['armwinkel']['druckraum'], 1)}°, Docks {f2(E['armwinkel']['docks'], 1)}°.", "",
         "## Wirkung je Maß", "",
         "Seitlich = größter Lagefehler im Druckraum (Ø 420 × 500), Verschieben und Verdrehen des ganzen Teils herausgerechnet.",
         "Höhe = Höhenfehler oberhalb des Betts nach Abzug des Bettnetzes. Alles in mm, Kippen in Grad.", "",
         "| Nr. | Maß | Soll | übliche Abweichung | seitlich ohne Kal. | Welle auf dem Bett | seitlich nach voller Kal. | Maßfehler auf 100 mm nach voller Kal. | Kippen | kalibrierbar | geforderte Toleranz |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    # Lage der Türme hängt von der Form ab
    r = np.hypot(*M.turm[:, :2].T)
    je_form = {"Turmabstand zur Bettmitte, ein Turm": "A/B {}, C {}".format(f2(r[0], 1), f2(r[2], 1)),
               "Turmwinkel (Turm seitlich versetzt)": " / ".join(f"{w}°" for w in M.f["turmwinkel"])}
    for i, z in enumerate(E["zeilen"], 1):
        z = dict(z, soll_text=je_form.get(z["name"], z["soll_text"]))
        w = z["wirkung"]
        L.append(f"| {i} | {z['name']} | {z['soll_text']} | {z['ueblich_text']} | {f2(w['keine']['xy'])} | {f2(w['keine']['bett'])} | "
                 f"{f2(w['voll']['xy'])} | {f2(w['voll']['mass'])} | {f2(w['keine']['kipp'])} | {z['kalibrierbar']} | {z['toleranz_text']} |")
    L += ["", "## Alle Abweichungen zusammen (95 von 100 gewürfelten Maschinen sind besser)", "",
          "| Teile | Kalibrierung | seitlich | Maßfehler auf 100 mm | Welle auf dem Bett | Höhe | Kippen |", "|---|---|---|---|---|---|---|"]
    nam = dict(ueblich="übliche Abweichungen", soll="geforderte Toleranzen")
    sn = dict(keine="nur Z-Null", z="Bett antasten", voll="Bett antasten und Messplatte")
    for k, v in E["summe"].items():
        a, s = k.split("/")
        L.append(f"| {nam[a]} | {sn[s]} | {f2(v['xy'])} | {f2(v['mass'])} | {f2(v['bett'])} | {f2(v['hoehe'])} | {f2(v['kipp'])}° |")
    L += ["", "## Wärme: bei 20 °C eingestellt, warm gedruckt", "",
          "| Kammer | Arme | Arm länger | Düse in der Mitte | seitlich | Maßfehler auf 100 mm | Welle auf dem Bett | seitlich, warm voll kalibriert | Schiene gleitend, kalt eingestellt | Schiene gleitend, warm voll kalibriert |", "|---|---|---|---|---|---|---|---|---|---|"]
    for r in E["waerme"]:
        L.append(f"| {r['T']} °C | {r['arm']} | {f2(r['arm_mm'])} | {f2(r['duese_z'])} | {f2(r['keine']['xy'])} | {f2(r['keine']['mass'])} | {f2(r['keine']['bett'])} | {f2(r['voll']['xy'])} | {f2(r['gleitend']['keine']['xy'])} | {f2(r['gleitend']['voll']['xy'])} |")
    L += ["", f"## Woher es kommt (Kammer {T} °C, CFK-Arme)", "", "| Ursache | Düse in der Mitte | seitlich | Welle auf dem Bett |", "|---|---|---|---|"]
    for r in E["anteile"]:
        L.append(f"| {r['name']} | {f2(r['duese_z'])} | {f2(r['xy'])} | {f2(r['bett'])} |")
    b0 = E["bogen"][0]
    L += ["", f"## Turm mit Stahlschiene bei {T} °C", "",
          f"Kraft in der Schiene ohne Schlupf {abs(b0['kraft']):.0f} N, Reibkraft je Schraube {b0['reib']:.0f} N.", "",
          "| Annahme | Biegung radial | Biegung quer | seitlich ohne Kal. | seitlich nach voller Kal. | Maßfehler auf 100 mm nach voller Kal. |", "|---|---|---|---|---|---|"]
    for r in E["bogen"]:
        L.append(f"| {r['name']} | {f2(r['radial'])} | {f2(r['quer'])} | {f2(r['ohne']['xy'])} | {f2(r['voll']['xy'])} | {f2(r['voll']['mass'])} |")
    q, w = W["schiene_gleitend"], E["schienenlast"]
    L += ["", "## Reicht die Vorspannung der gleitenden Schiene?", "",
          f"Kraft an der Düse {q['kraft_duese']:.0f} N in jede Richtung (Annahme), Druckraum und Docks. Größte Kraft im Arm {f2(w['arm'], 0)} N. Je Wagen höchstens: "
          f"Zug von der Schiene weg {f2(w['zug'], 0)} N, seitlich {f2(w['quer'], 0)} N, Moment um die Längsachse {f2(w['laengs_Nm'], 1)} Nm, Nickmoment {f2(w['nick_Nm'], 1)} Nm.",
          f"Verteilt auf 2 Schrauben braucht jede {f2(w['noetig'], 0)} N, damit die Schiene nicht abhebt. Vorgesehen sind {q['vorspannung']:.0f} N, das sind {f2(q['vorspannung'] * W['schienenschrauben']['K'] * W['schienenschrauben']['d'] / 1e3, 1)} Nm."]
    L += ["", "## Docklage: so weit steht der Kopf neben dem Dock, bevor es eingelernt ist", "",
          "Nur die Abweichungen der Kinematik, 95 von 100 Maschinen sind besser. Die Montage des Docks kommt 1 zu 1 dazu.", "",
          "| Teile | seitlich | Tiefe | Höhe | Kippen des Kopfs |", "|---|---|---|---|---|"]
    for k, v in E["docklage"].items():
        L.append(f"| {nam[k]} | {f2(v['seitlich'])} | {f2(v['tiefe'])} | {f2(v['hoehe'])} | {f2(v['kipp'])}° |")
    L += ["", f"## Docks: bei {T} °C eingelernt, bei anderer Temperatur angefahren", "", "| Kammer | seitlich | Tiefe | Höhe |", "|---|---|---|---|"]
    for r in E["docks"]:
        L.append(f"| {r['T']} °C | {f2(r['seitlich'])} | {f2(r['tiefe'])} | {f2(r['hoehe'])} |")
    z = E["aufwaermen"]
    L += ["", "## Höhe der Düse beim Aufheizen (Bettmitte)", "", "| Arme | " + " | ".join(f"{t:.0f} min" for t in z["zeit"][::6]) + " |", "|---" * (1 + len(z["zeit"][::6])) + "|"]
    for arm in ("CFK", "Alu", "Stahl"):
        L.append(f"| {arm} | " + " | ".join(f2(v) for v in z[arm][::6]) + " |")
    r = E["riemen"]
    L += ["", f"## Riemenspannung", "", f"Eingestellt {r['vor']:.0f} N je Trum. Turm und Riemen {T} °C: {r['warm']:.0f} N. Riemen schon warm, Turm noch kalt: {r['turm_kalt']:.0f} N. Erlaubt {r['erlaubt']:.0f} N.",
          "", "## Wie unsicher ist die Rahmentemperatur?", "", "| Rahmen nimmt von der Kammererwärmung an | seitlich ohne Kal. | seitlich warm voll kalibriert |", "|---|---|---|"]
    for q in E["rahmen_anteil"]:
        L.append(f"| {q['anteil'] * 100:.0f} % | {f2(q['xy'])} | {f2(q['voll']['xy'])} |")
    L += ["", "## Kunststoff in der Maßkette", "", "| Ausführung | Arm länger | Gelenk rückt vor | seitlich ohne Kal. |", "|---|---|---|---|"]
    for q in E["kunststoff"]:
        L.append(f"| {q['name']} | {f2(q['arm'])} | {f2(q['wagen'])} | {f2(q['xy'])} |")
    L += ["", "## So werden die Toleranzen erreicht", "", "| Nr. | Maß | geforderte Toleranz | Weg dahin | Woher die übliche Abweichung kommt |", "|---|---|---|---|---|"]
    for i, z in enumerate(A["masse"], 1):
        L.append(f"| {i} | {z['name']} | {z['toleranz_text']} | {z['umsetzung']} | {z['quelle']} |")
    L += ["", "## Quellen", ""] + [f"{i}. {wert}: [{titel}]({url})" for i, (wert, titel, url) in enumerate(A["quellen"], 1)]
    with open(ziel, "w", encoding="utf-8") as f:
        f.write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
