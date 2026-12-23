# -*- coding: utf-8 -*-
# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Auslegung der 230-V-Heizmatte fuer DTC (5X) v24: Aufheizzeit, Haltebedarf, Randabfall, Fehlerfall.
Modell: rotationssymmetrisch, Ringe von 5 mm, drei Schichten (Matte, Gussplatte, PEI-Federstahl), explizite Zeitschritte.
Aufruf: python3 heizmatte_rechnung.py [Zielordner]  schreibt heizmatte_ergebnis.json und kurven.json."""
import json, sys, math
import numpy as np

# ---- Geometrie v24 (masse_v24.md / CAD) ----
R_PL, D_PL = 0.220, 0.008      # EN AW-5083 Guss, Ø 440 × 8
R_MA, D_MA = 0.200, 0.0015     # Silikonmatte Ø 400 × 1,5
D_PEI = 0.0008                 # Federstahl mit PEI
D_DAE, K_DAE = 0.006, 0.045    # Daemmung unter der Matte, Leitwert Annahme (Silikonschaum/Faser)
# ---- Stoffwerte ----
RHO_AL, CP_AL, K_AL = 2660., 900., 117.
RHO_SI, CP_SI = 1700., 1100.   # Silikon mit Glasgewebe und Draht (Annahme)
RHO_ST, CP_ST, K_ST = 7850., 470., 45.
H_MP = 0.25 / (D_MA / 2)       # Matte -> Platte: halbe Mattendicke, 0,25 W/mK (Annahme) + Kleber darin enthalten
H_PP = 400.                    # Platte -> PEI-Blech, Magnetfolie/Luftspalt (Annahme)
EPS = 0.90
SIG = 5.67e-8
DR = 0.005
r = (np.arange(int(R_PL / DR)) + .5) * DR
RA = np.arange(int(R_PL / DR) + 1) * DR
A = math.pi * (RA[1:]**2 - RA[:-1]**2)
M = r < R_MA                   # Ringe mit Matte


def h_oben(T, Tu):             # freie Konvektion waagerechte Platte oben + Strahlung
    a, b_ = T + 273.15, Tu + 273.15
    return 1.52 * np.abs(T - Tu)**(1 / 3) + EPS * SIG * (a * a + b_ * b_) * (a + b_)


def lauf(P230=850., U=230., Tu=25., T0=None, ziel=120., t_end=3600., regel=True, h_mult=1., stop=None, dt=0.2):
    """regel=True: Zweipunkt/Begrenzung auf Ziel am NTC (Matte-Platte-Grenze, r 50 mm). regel=False: Dauer-Ein (SSR durchlegiert)."""
    P = P230 * (U / 230.)**2
    q = np.where(M, P / A[M].sum(), 0.)
    Tm, Tp, Ts = [np.full(r.size, float(Tu if T0 is None else T0)) for _ in range(3)] if np.isscalar(T0) or T0 is None else [x.copy() for x in T0]
    cm, cp, cs = RHO_SI * CP_SI * D_MA, RHO_AL * CP_AL * D_PL, RHO_ST * CP_ST * D_PEI
    gp = 2 * math.pi * RA[1:-1] * K_AL * D_PL / DR; gs = 2 * math.pi * RA[1:-1] * K_ST * D_PEI / DR
    kn = int(0.05 / DR); aus = []; e = 0.; ein = 0.; t = 0.; I = 0.
    n = int(t_end / dt)
    for i in range(n):
        ntc = .5 * (Tm[kn] + Tp[kn])
        if regel:
            f = ziel - ntc; d = 0.25 * f + I
            if 0 < d < 1: I += 0.25 * f / 25 * dt
            d = min(1., max(0., d))
        else: d = 1.
        ho = h_oben(Ts, Tu) * h_mult
        hu = 1 / (D_DAE / K_DAE + 1 / 8.) * h_mult
        q_mp = np.where(M, H_MP * (Tm - Tp), 0.)
        q_ps = H_PP * (Tp - Ts)
        fl = np.zeros(r.size + 1); fl[1:-1] = gp * (Tp[:-1] - Tp[1:])
        fs = np.zeros(r.size + 1); fs[1:-1] = gs * (Ts[:-1] - Ts[1:])
        rand = np.zeros(r.size); rand[-1] = 2 * math.pi * R_PL * (D_PL + D_PEI) * 12. * h_mult * (Tp[-1] - Tu)
        unten = np.where(M, 0., 10. * h_mult * (Tp - Tu))       # freier Rand 20 mm unten
        Tm = np.where(M, Tm + dt / cm * (d * q - q_mp - hu * (Tm - Tu)), Tp)
        Tp = Tp + dt / cp * (q_mp - q_ps - unten + (fl[:-1] - fl[1:] - rand) / A)
        Ts = Ts + dt / cs * (q_ps - ho * (Ts - Tu) + (fs[:-1] - fs[1:]) / A)
        t += dt; e += d * P * dt
        if i % round(1 / dt) == 0:
            aus.append((t, ntc, Tp[0], Tp[-1], Tp[-3], Tm[0], Ts[0], Ts[-1], d * P))
            if stop and stop(aus[-1]): break
    return dict(v=np.array(aus), T=(Tm, Tp, Ts), E=e)


def zeit(v, sp, ziel): 
    i = np.argmax(v[:, sp] >= ziel); return float(v[i, 0]) if v[i, sp] >= ziel else None


if __name__ == "__main__":
    ziel_ord = sys.argv[1] if len(sys.argv) > 1 else "."
    erg = {}
    m = RHO_AL * math.pi * R_PL**2 * D_PL
    C = m * CP_AL + RHO_SI * CP_SI * D_MA * math.pi * R_MA**2 + RHO_ST * CP_ST * D_PEI * math.pi * R_PL**2
    erg["masse_platte_kg"] = m; erg["waermekapazitaet_J_K"] = C
    for P in (800., 850.):
        for Tu in (25., 60.):
            for z in ((60, 80, 100, 120) if Tu == 25. else (100, 120)):
                L = lauf(P, Tu=Tu, T0=Tu if Tu == 60. else 20., ziel=z, t_end=3600); v = L["v"]
                k = f"{P:.0f}W_Kammer{Tu:.0f}_auf{z}"
                # NTC am Ziel (-1,5 K); bereit = Oberflaeche Mitte 2 K und Randabfall 2 K an ihrem Endwert
            ntc = zeit(v, 1, z - 1.5); e_, r_ = v[-1, 6], v[-1, 6] - v[-1, 7]
            g = [w for w in v if w[6] >= e_ - 2 and w[6] - w[7] <= r_ + 2]
            erg[k] = dict(t_ntc_min=ntc / 60, t_bereit_min=g[0][0] / 60,
                              halteleistung_W=float(v[-300:, 8].mean()), rand_diff_ruhe_K=float(v[-1, 6] - v[-1, 7]), platte_mitte_ruhe=float(v[-1, 2]), oberfl_ruhe=float(v[-1,6]),
                              rand_diff_ntc_K=float(v[int(ntc), 6] - v[int(ntc), 7]), matte_max=float(v[:, 5].max()))
    for U in (207., 253.):
        v = lauf(850., U=U, T0=20.)["v"]; erg[f"850W_{U:.0f}V_auf120"] = dict(t_ntc_min=zeit(v, 1, 118.5) / 60, P=850 * (U / 230)**2, I=850 * (U / 230)**2 / U)
    # Empfindlichkeit Verluste
    for hm in (.7, 1.5):
        L = lauf(850., T0=20., h_mult=hm)["v"]; erg[f"850W_Verlust_x{hm}"] = dict(t_ntc_min=zeit(L, 1, 118.5) / 60, halt=float(L[-300:, 8].mean()))
    # Fehlerfall: ab Ruhe 120 Dauer-Ein, Kammer 60 und 25, U 253
    F = {}
    for Tu in (25., 60.):
        ruhe = lauf(850., Tu=Tu, T0=20. if Tu == 25 else 60., t_end=3600)["T"]
        for U in (230., 253.):
            v = lauf(850., U=U, Tu=Tu, T0=ruhe, regel=False, t_end=7200)["v"]
            def fuehl(tau):          # Schalter am freien Rand (r 212 mm) mit Zeitkonstante tau
                y = v[0, 4]; o = []
                for w in v: y += (w[4] - y) / tau; o.append(y)
                return np.array(o)
            f7, f5 = fuehl(40.), fuehl(40.)
            d = {}
            for n, y, T in (("F7_125", f7, 125.), ("F7_135", f7, 135.), ("F5_147", f5, 147.), ("F5_152", f5, 152.)):
                i = int(np.argmax(y >= T)); d[n] = dict(t_s=float(v[i, 0]), platte_mitte=float(v[i, 2]), matte=float(v[i, 5]), rand=float(v[i, 4]))
            d["ohne_Schutz_2h"] = dict(platte=float(v[-1, 2]), matte=float(v[-1, 5]))
            F[f"Kammer{Tu:.0f}_{U:.0f}V"] = d
    # Fehler direkt aus dem Kaltstart: Relais dauernd ein ab 20 C
    v = lauf(850., U=253., Tu=25., T0=20., regel=False, t_end=3600)["v"]; y = 20.; o = []
    for w in v: y += (w[4] - y) / 40.; o.append(y)
    o = np.array(o); d = {}
    for n, T in (("F7_135", 135.), ("F5_152", 152.)):
        i = int(np.argmax(o >= T)); d[n] = dict(t_s=float(v[i, 0]), platte_mitte=float(v[i, 2]), matte=float(v[i, 5]), rand=float(v[i, 4]))
    F["Kaltstart_253V"] = d
    erg["fehlerfall"] = F
    k1 = lauf(850., T0=20., t_end=1800)["v"][::5]; k2 = lauf(850., U=253., Tu=60., T0=lauf(850., Tu=60., T0=60.)["T"], regel=False, t_end=900)["v"][::5]
    json.dump(dict(auf=k1.tolist(), fehler=k2.tolist()), open(f"{ziel_ord}/kurven.json", "w"))
    # Elektrik
    R = 230**2 / 850; el = dict(R_ohm=R, I_230=850 / 230, I_253=253 / R, P_253=253**2 / R, W_cm2=850 / (math.pi * 20**2))
    el["SSR_Verlust_W"] = 1.6 * 253 / R
    la = lambda l, q: 2 * 0.0225 * l / q       # Ohm, Cu bei ca. 70 C, Hin und Rueck
    el["dU_3m_1_5mm2_V"] = la(3, 1.5) * 850 / 230; el["R_Schleife_Geraet_Ohm"] = la(2.0 + 0.6 + 3.0, 1.5)
    el["Zs_max_B16_Ohm"] = 230 / 80; el["Zs_mit_Zuschlag_2_3_Ohm"] = 230 / 80 * 2 / 3
    el["Leitungsschutz_I2t_1_5mm2_Silikon_A2s"] = (141 * 1.5)**2; el["I2t_1_5mm2_PVC_A2s"] = (115 * 1.5)**2
    erg["elektrik"] = el
    json.dump(erg, open(f"{ziel_ord}/heizmatte_ergebnis.json", "w"), indent=1, ensure_ascii=False)
    print(json.dumps(erg, indent=1, ensure_ascii=False))
