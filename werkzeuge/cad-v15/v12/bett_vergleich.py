"""D5X-TC v13b - Bettantrieb: Vergleich Kugelgewindetrieb Steigung 4 (v12) / Steigung 10 / Riementrieb (Entwurf v13).
Gleiche Grundlage wie rev13_bett.rechnung: Last je Turm 52,8 N (30 Grad, Bett 9,3 kg mit 3 kg Teil), Bett / Streben / Turm starr, nur der Antriebsstrang federt.
Motor fuer alle: NEMA 17, 48 mm, 2 A, 0,59 Nm, L 3 mH, J 85 gcm2 an 24 V (Modell wie dyn12: 0,7 x Haltemoment bis zur Eckdrehzahl, darueber ~1/n)."""
import json, math, os
OUT = os.path.join(os.path.dirname(__file__), "out"); os.makedirs(OUT, exist_ok=True)
F_LAST = 52.8; M_T = 9.3 / 3 + 0.546; MM_PRO_GRAD = 6.25; MM_PRO_GRAD_MITTEL = 4.36; A_KIPP = 600.0     # Grad/s2 (Annahme wie Dynamikstudie)
T_H, L_H, I_A, U, J_R = 0.59, 3.0e-3, 2.0, 24.0, 85e-7; SF = 2.0
NC = U / (2 * L_H * I_A * 200.0)                                     # Eckdrehzahl 1/s
def T_av(n, th=None): return 0.7 * (th or T_H) * min(1.0, NC / max(n, 1e-9))
E, DR, M_BED = 210000.0, 9.6, 9.3                                    # Kerndurchmesser SFU12xx ~ 9,6
def k_spindel(p, L, k_mutter=30e3, k_fk=50e3, k_kuppl_rad=100.0):
    k_s = E * math.pi / 4 * DR ** 2 / L                               # N/mm
    w = (2 * math.pi / (p / 1000.0)) ** 2                            # (rad/m)^2
    k_mot = T_H * 2 * math.pi / math.radians(7.2) * w / 1000.0        # N/mm (magnetische Feder, 4 Vollschritte Periode)
    k_kup = k_kuppl_rad * w / 1000.0
    return 1.0 / (1 / k_s + 1 / k_mutter + 1 / k_fk + 1 / k_mot + 1 / k_kup), k_mot
def f_bett(k): return math.sqrt(3 * k * 1000.0 / M_BED) / (2 * math.pi)
def vmax(s_mm, J_extra, eta, n_max, th=None, sf=SF):
    a = A_KIPP * MM_PRO_GRAD / 1000.0                                # m/s2 Wagen
    best = 0.0
    for v in range(5, 1500, 5):
        n = v / s_mm                                                   # 1/s
        if n * 60 > n_max: break
        T_need = (F_LAST + M_T * a) * s_mm / 1000.0 / (2 * math.pi * eta) + (J_R + J_extra) * a * 2 * math.pi / (s_mm / 1000.0)
        if sf * T_need <= T_av(n, th): best = v
    return best
J_SP = math.pi / 32 * 7850 * 0.012 ** 4 * 0.316                       # Spindel D 12 x 316
N_CR = 0.8 * 3.4 * DR / 316.0 ** 2 * 1e7                              # 1/min, Festlager unten, oben frei
res = {}
for nm, p in (("Spindel_4", 4.0), ("Spindel_10", 10.0)):
    ks = [k_spindel(p, L)[0] for L in (42.0, 312.0)]
    v = vmax(p, J_SP, 0.9, min(N_CR, 3000.0)); v15 = vmax(p, J_SP, 0.9, min(N_CR, 3000.0), sf=1.5)
    res[nm] = dict(weg_je_U=p, k_turm_N_mm=[round(min(ks)), round(max(ks))], f_bett_Hz=[round(f_bett(min(ks))), round(f_bett(max(ks)))],
                   durchsenkung_um_je_N=[round(1000 / (3 * max(ks)), 3), round(1000 / (3 * min(ks)), 3)], v_max_mm_s=v, v_max_sf15_mm_s=v15, n_bei_vmax=round(v / p * 60),
                   kipp_grad_s_ungunst=round(v / MM_PRO_GRAD, 1), kipp_grad_s_mittel=round(v / MM_PRO_GRAD_MITTEL, 1), um_je_mikroschritt16=round(p / 3200 * 1000, 2),
                   moment_halten_Nm=round(F_LAST * p / 1000 / (2 * math.pi) * 0.9, 3), k_motor_N_mm=round(k_spindel(p, 100)[1]))
B = json.load(open(os.path.join(os.path.dirname(__file__), "..", "v12", "out", "rev13_bett.json")))
kb = [l["k_turm_N_mm"] for l in B["steifigkeit"]["lagen"]]
vb = vmax(21.99, 10e-7, 0.95, 3000.0, th=0.72); vb15 = vmax(21.99, 10e-7, 0.95, 3000.0, th=0.72, sf=1.5)
res["Riemen_v13"] = dict(weg_je_U=21.99, k_turm_N_mm=[min(kb), max(kb)], f_bett_Hz=[63.9, 80.1], durchsenkung_um_je_N=[0.42, 0.67], v_max_mm_s=vb, v_max_sf15_mm_s=vb15, motor='17BK05-07 0,72 Nm', n_bei_vmax=round(vb / 21.99 * 60),
                         kipp_grad_s_ungunst=round(vb / MM_PRO_GRAD, 1), kipp_grad_s_mittel=round(vb / MM_PRO_GRAD_MITTEL, 1), um_je_mikroschritt16=6.87, moment_halten_Nm=round(F_LAST * 21.99 / 1000 / (2 * math.pi) / 0.95, 3))
res["_grundlagen"] = dict(n_kritisch_spindel_U_min=round(N_CR), eckdrehzahl_U_min=round(NC * 60), mm_je_grad_ungunst=MM_PRO_GRAD, mm_je_grad_mittel=MM_PRO_GRAD_MITTEL,
                          annahmen="Mutter SFU 30 N/um (ohne Vorspannung, Last immer in eine Richtung: Gewicht), FK10 50 N/um, Kupplung 100 Nm/rad; Bett/Streben/Turm starr wie Riemenrechnung; Motor +-30 %")
json.dump(res, open(os.path.join(OUT, "bett_vergleich.json"), "w"), indent=1)
for k, v in res.items(): print(k, v)
