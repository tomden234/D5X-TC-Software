"""DTC (5X) v21 - Machbarkeitsstudie Filamentweg (Toms Nachtrag 3, 20.12.2026): straff gefuehrter PTFE-Schlauch.
Belegung (Tom, dauerhaft): T0 0,25 - T1 0,5 - T2 0,5 - T3 0,5 - T4 leer - T5 Stift - T6 0,5 - T7 0,5 - T8 0,5 - T9 1,0 mm.
ACE 1 -> T0-T3, ACE 2 -> T6-T9. Dock-x = -189 + 42 T. Welt: x rechts, y nach hinten (Tuer = -y), z hoch, z 0 = Bett.
Nur numpy. Geometrie/Kinematik aus geo.py (wie Studie 18.12., fw21.py). Statisch + einfache Dynamik, nichts am Drucker gemessen.
python3 fw22.py  ->  fw22_ergebnis.json"""
import json, math, itertools
import numpy as np
import geo as G

G.set_stub("vorn"); G.Y_ROW = -281.5; G.Z_TIP = 520.0
FED = (0, 1, 2, 3, 6, 7, 8, 9)
def xk(T): return -189.0 + 42.0 * T
def port(T):
    j = T if T <= 3 else T - 6; return (-184.0 if T <= 3 else 184.0) + (j - 1.5) * 15.0
ST, DH = G.STUB_END.copy(), G.STUB_D.copy()          # Schlauchanschluss am Werkzeug: 52,6 vor / 199,5 ueber der Duese, Richtung 40 Grad nach vorn
W_N, EI, R_T = 0.24, 0.007, 2.0                      # PTFE 4/2 mit Filament: 0,24 N/m (24,5 g/m), EI 0,007 N m2, Radius 2 mm
MU = W_N / 9.81
Z_DECKE, Y_FRONT, Y_WAND = 1345.0, -393.5, -262.5
V_PRINT, V_TRAVEL, A_MAX = 300.0, 1000.0, 18000.0    # mm/s, mm/s2 (printer_v15.cfg: 1000 mm/s, 18000 mm/s2)

def posen():
    P = [("druck", p) for p in G.lagen_druck() if G.ik(p) is not None]
    P += [("reinigung", np.array([-176.9, -170.9, -5.0])), ("xy-station", np.array([-88.2, -229.7, 23.0]))]
    return P
def dockposen(T, n=11):
    return [("dock", np.array([xk(T), G.Y_ROW + 125.0 * (1 - i / (n - 1)), G.Z_TIP])) for i in range(n)]

def pt_seg(D, a, b):
    ab = b - a; t = np.clip((D - a) @ ab / (ab @ ab), 0, 1); return np.linalg.norm(D - (a + t[:, None] * ab), axis=1)
def box_d(D, lo, hi): return np.linalg.norm(np.maximum(lo - D, 0) + np.maximum(D - hi, 0), axis=1)

def schlauch(A, H, F, n=40):
    """Mittellinie des gespannten Schlauchs von Austritt A zum Anschluss H bei Zugkraft F [N]: Sehne + Durchhang aus Eigengewicht
    (Parabel, quer zur Sehne in der senkrechten Ebene). Rueckgabe Punkte [mm], groesster Durchhang [mm]."""
    A, H = np.asarray(A, float), np.asarray(H, float); c = H - A; L = np.linalg.norm(c); e = c / L
    g = np.array([0, 0, -1.0]); gn = g - (g @ e) * e; wn = np.linalg.norm(gn)          # Anteil der Schwerkraft quer zur Sehne
    xi = np.linspace(0, 1, n)[:, None]
    sag = (W_N * wn) * (L / 1000.0) ** 2 / (2 * F) * 1000.0                             # w L^2 / (2F) * xi (1 - xi)
    X = A + c * xi + (gn / wn if wn > 1e-9 else 0) * sag * xi * (1 - xi)
    return X, sag / 4.0

def luft(X, p, T):
    """kleinste Luft [mm] Schlauch - Hindernisse bei Duesenlage p, aktives Werkzeug T"""
    q = G.ik(p); out = {}
    D = X[2:-2]                                                                          # Enden liegen in Tuelle bzw. Fuehrungsbogen
    out["arme"] = min(pt_seg(D, h, c).min() for h, c in q["arms"]) - R_T - G.R_ARM
    pp = np.asarray(p, float)
    out["kopf"] = box_d(X[2:-6], pp + np.array([-45, -30, 0]), pp + np.array([45, 60, 200])).min() - R_T
    wz = 9e9
    for k in range(10):
        if k in (T, 4): continue
        x = xk(k); d = box_d(D, np.array([x - 10, -301.5, G.Z_TIP]), np.array([x + 10, -271.5, G.Z_TIP + 114])).min()
        if k != 5:
            S = np.array([x, G.Y_ROW, G.Z_TIP]) + G.STUB
            d = min(d, min(pt_seg(D, a, b).min() for a, b in zip(S[:-1], S[1:])) - 5.5)
        wz = min(wz, d - R_T)
    out["geparkte Werkzeuge"] = wz
    out["dockholm"] = box_d(D, np.array([-350.0, -385.5, 550.0]), np.array([350.0, -345.5, 590.0])).min() - R_T
    out["tuer"] = float(D[:, 1].min()) - Y_FRONT - R_T
    MOT = [(np.r_[G.u3(a)[:2] * 290.0, 1325.0], np.r_[G.u3(a)[:2] * 95.0, 1325.0]) for a in (210.0, 330.0, 90.0)]
    out["motoren"] = min(pt_seg(D, a, b).min() for a, b in MOT) - R_T - 45.0
    return out

BUNDEL = {tuple(round(c, 1) for c in (np.array(v["pts"][-1]) - np.array([0, 30, 247]))): np.array(v["pts"])
          for v in json.load(open(__file__.replace("fw22.py", "kabel20_bundel.json")))["lagen"].values()}   # Kopfleitung/CPAP je Lage (Studie kabel20), r 12
def bundel_luft(X, p):
    B = BUNDEL.get(tuple(round(float(c), 1) for c in p))
    if B is None: return None
    return min(pt_seg(X[2:-2], a, b).min() for a, b in zip(B[:-1], B[1:])) - R_T - 12.0

def winkel(u, v): return math.degrees(math.acos(max(-1, min(1, float(u @ v) / (np.linalg.norm(u) * np.linalg.norm(v))))))

def werte(Afun, dA, F, tools=FED, geparkt_fest=True):
    """Alle Werkzeuge, ganzer Bauraum: Laengen, Hub, Winkel, Luft, Durchhang. geparkt_fest: die Schlaeuche der geparkten Werkzeuge
    stehen straff vom Austritt zu ihrem Dock und zaehlen als Hindernis."""
    res = {}
    for T in tools:
        A = np.asarray(Afun(T), float); Hd = np.array([xk(T), G.Y_ROW, G.Z_TIP]) + ST
        andere = []
        if geparkt_fest:
            for k in FED:
                if k != T: andere.append(schlauch(Afun(k), np.array([xk(k), G.Y_ROW, G.Z_TIP]) + ST, F, 14)[0])
        r = dict(L_dock=float(np.linalg.norm(Hd - A)), L=[], luft={}, sag=0.0, w_aus=0.0, w_wz=0.0, eng=None, n=0, n_knapp=0, n_koll=0, knapp=[])
        mn = 9e9; Xpark = schlauch(A, Hd, F, 24)[0]
        extra = [("bundel", np.asarray(k, float)) for k in BUNDEL if G.ik(np.asarray(k, float)) is not None
                 and not (abs(k[2] - G.Z_TIP) < 1 and abs(k[0] - xk(T)) > 1)]          # fremde Docks faehrt der Kopf mit diesem Werkzeug nicht an
        for art, p in posen() + dockposen(T) + extra:
            H = p + ST; X, sag = schlauch(A, H, F); L = float(np.linalg.norm(H - A)); r["L"].append(L)
            r["sag"] = max(r["sag"], sag); r["w_aus"] = max(r["w_aus"], winkel(H - A, dA)); r["w_wz"] = max(r["w_wz"], winkel(A - H, DH))
            lf = luft(X, p, T)
            lf["geparkter Schlauch - Arme"] = min(pt_seg(Xpark[1:-1], h, c).min() for h, c in G.ik(p)["arms"]) - R_T - G.R_ARM
            b = bundel_luft(X, p)
            if b is not None: lf["Kopfleitung/CPAP"] = b
            if art == "druck":
                m = min(v for k, v in lf.items() if k != "kopf"); r["n"] += 1
                if m < 0: r["n_koll"] += 1; r["knapp"].append([round(float(c), 1) for c in p])
                elif m < 5: r["n_knapp"] += 1; r["knapp"].append([round(float(c), 1) for c in p])
            if andere:
                lf["andere Schlaeuche"] = min(float(np.linalg.norm(X[2:-2][:, None, :] - Y[None, 1:-1, :], axis=2).min()) for Y in andere) - 2 * R_T
            for k, v in lf.items():
                key = k if art in ("druck",) else k
                r["luft"][key] = min(r["luft"].get(key, 9e9), v)
                if v < mn and k != "kopf": mn = v; r["eng"] = (k, art, [round(float(c), 1) for c in p], round(v, 1))
        Ls = np.array(r["L"]); r.update(L_min=float(Ls.min()), L_max=float(Ls.max()), hub=float(Ls.max() - r["L_dock"]))
        del r["L"]; r["luft"] = {k: round(v, 1) for k, v in r["luft"].items()}
        res["T%d" % T] = {k: (round(v, 1) if isinstance(v, float) else v) for k, v in r.items()}
    return res

# ---------------------------------------------------------------- Austritt-Varianten
def A_wand(T): return np.array([port(T), -252.0, 1135.0])                 # wie Studie 18.12.: Wandtuelle unter dem ACE-Fenster
DA_WAND = np.array([0.0, 0.7071, -0.7071])
def A_decke_dock(T): return np.array([xk(T) * 0.6, -300.0, 1340.0])       # Deckenleiste vorn ueber der Dockreihe
DA_DOWN = np.array([0.0, 0.0, -1.0])
def A_mitte(T):
    """Deckenleiste vor der Nischenwand (Ergebnis der Suche such22.py und der Feinsuche): y -210, z 1340, 8 Tuellen mit Teilung 20,
    T0..T3 bei x 10..70, T6..T9 bei x 90..150 (nach rechts versetzt, weg vom Federzug-Haken der Kopfleitung bei x -150)."""
    j = T if T <= 3 else T - 6; return np.array([(10.0 + 20.0 * j) if T <= 3 else (90.0 + 20.0 * j), -210.0, 1340.0])
def A_wand_hoch(T): return np.array([port(T), -252.0, 1320.0])            # Wandtuelle ganz oben

def kraefte(L_max, hub, w_sum_deg, F):
    """Kennwerte fuer Zugkraft F: Durchhang, Eigenfrequenz, Ausschlag bei Querbeschleunigung, Traegheit des Speichers, Reibfaktor Filament"""
    L = L_max / 1000.0
    out = dict(F=F, durchhang_waagrecht_mm=round(W_N * L * L / (8 * F) * 1000, 1), f1_Hz=round(math.sqrt(F / MU) / (2 * L), 1),
               ausschlag_18ms2_mm=round(MU * (A_MAX / 1000.0) * L * L / (8 * F) * 1000, 1),
               r_min_anschluss_mm=round(math.sqrt(EI / F) * 1000, 0))
    m = MU * (L + hub / 1000.0) + 0.010                                    # bewegte Masse: freier Schlauch + Speicherstrecke + Rolle 10 g
    out["traegheit_18ms2_N"] = round(m * A_MAX / 1000.0, 2)
    out["a_grenz_ms2"] = round(max(F - 0.5, 0) / m, 1)                      # Beschleunigung Richtung Austritt, bis zu der der Schlauch straff bleibt (0,5 N Reibung)
    for mu in (0.1, 0.2):
        out["reibfaktor_mu%.1f" % mu] = round(math.exp(mu * math.radians(w_sum_deg)), 2)
    return out

def zusammen(r):
    lf = {}
    for v in r.values():
        for k, x in v["luft"].items(): lf[k] = round(float(min(lf.get(k, 9e9), x)), 1)
    return dict(L_dock=(min(v["L_dock"] for v in r.values()), max(v["L_dock"] for v in r.values())), L_max=max(v["L_max"] for v in r.values()),
                hub=max(v["hub"] for v in r.values()), durchhang=max(v["sag"] for v in r.values()), w_aus=max(v["w_aus"] for v in r.values()),
                w_wz=max(v["w_wz"] for v in r.values()), knapp=sum(v["n_knapp"] for v in r.values()), koll=sum(v["n_koll"] for v in r.values()),
                lagen=sum(v["n"] for v in r.values()), luft=lf)

if __name__ == "__main__":
    VAR = {"W": ("Wand unter dem ACE-Fenster (z 1135, wie 18.12.)", A_wand, DA_WAND), "Z": ("Deckenleiste vor der Nischenwand (y -210, z 1340)", A_mitte, DA_DOWN)}
    E = {}
    for k, (nm, Af, dA) in VAR.items():
        E[k] = dict(name=nm, austritte={"T%d" % T: [float(c) for c in Af(T)] for T in FED}, F={})
        for F in (2.0, 3.0, 5.0):
            r = werte(Af, dA, F); z = zusammen(r); E[k]["F"]["%g" % F] = dict(je_werkzeug=r, gesamt=z)
            print(k, F, {a: b for a, b in z.items() if a != "luft"}, z["luft"])
        z = E[k]["F"]["3"]["gesamt"]
        # Summe der Umlenkwinkel des Filaments: fester Weg ACE -> Speicher 90 (Annahme), Speicherschlaufe 180, Austritt, Anschluss am Werkzeug, Fuehrungsbogen 40
        E[k]["kraefte"] = {"%g" % F: kraefte(z["L_max"], z["hub"], 90 + 180 + z["w_aus"] + z["w_wz"] + 40, F) for F in (2.0, 3.0, 5.0)}
        E[k]["winkelsumme_speicher_grad"] = round(90 + 180 + z["w_aus"] + z["w_wz"] + 40); E[k]["winkelsumme_teleskop_grad"] = round(90 + z["w_aus"] + z["w_wz"] + 40)
        print(k, E[k]["kraefte"])
    def clean(o):
        if isinstance(o, dict): return {a: clean(b) for a, b in o.items()}
        if isinstance(o, (list, tuple)): return [clean(b) for b in o]
        if isinstance(o, (np.floating, np.integer)): return round(float(o), 2)
        return o
    json.dump(clean(E), open("fw22_ergebnis.json", "w"), indent=1)
