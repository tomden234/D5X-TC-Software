# WERKZEUG-/DUESENBELEGUNG (Tom, dauerhaft): T0 0,25 mm · T1 0,5 · T2 0,5 · T3 0,5 · T4 leer · T5 Stift · T6 0,5 · T7 0,5 · T8 0,5 · T9 1,0 mm
"""Turmmotor 23HS30-5004D-E1000-B280 bei 4,5 A: Eigenwaerme und Luft um den Motor, wenn er in der Kammer haengt oder in einer Haube mit Aussenluft.
Grundlage: Datenblatt (0,42 Ohm bei 25 °C, hoechstens 80 K Eigenerwaermung), Isolierungsstudie Fassung 2, Variante N1 (388 W bei 60 °C und 22 °C Raum).
Annahmen (*): zugeordnete Haube 0,075 m2 je Motor, 10 mm Daemmung 0,035 W/mK, 3 mm Wand, Waermebruecke am Motorflansch 0,14 W/K, Leitungen 0,05 W/K, Luft 1,15 kg/m3 · 1007 J/kgK."""
import math
R25, AL, CP = 0.42, 0.00393, 1.15 * 1007
UA = 387.94 / 38.0                                                  # W/K Kammer (60 - 22 °C)
def wicklung(i_eff, t): return 2 * i_eff ** 2 * R25 * (1 + AL * (t - 25))
RTH = 80.0 / wicklung(5.0, 25 + 80)                                 # K/W aus dem Datenblatt: 80 K bei 5 A je Phase, beide Phasen
def motor(i_eff, umgebung):
    """eingeschwungene Verlustleistung W und Wicklungstemperatur °C ohne Luefter (vorsichtig)"""
    t = umgebung + 50
    for _ in range(60): p = wicklung(i_eff, t); t = umgebung + RTH * p
    return p, t
A_H, DAEMM = 0.075, 0.010
def k_haube(d): return A_H / (1 / 8 + d / 0.035 + 0.003 / 0.25 + 1 / 15) + 0.14 + 0.05      # W/K Kammer -> Haubenluft
def haube(t_k, t_r, p_mot, m3h, d=DAEMM):
    """(Lufttemperatur am Austritt, Waerme aus der Kammer W) je Motor"""
    c, k = m3h / 3600 * CP, k_haube(d); t = (c * t_r + k * t_k + p_mot) / (c + k); return t, k * (t_k - t)
def luft_noetig(t_k, t_r, p_mot, t_max, d=DAEMM):
    return (k_haube(d) * (t_k - t_max) + p_mot) / (t_max - t_r) / CP * 3600
def _k(n, x, N=4000):
    """Besselfunktion K_n(x) als Integral"""
    h = 12.0 / N; return h * sum((0.5 if j in (0, N) else 1) * math.exp(-x * math.cosh(j * h)) * math.cosh(n * j * h) for j in range(N + 1))
def polster(i_eff, t_k, t_r, h_oben, lam=3.0, dicke=0.0045, h_unten=2.5, blech=0.002, k_blech=140.0):
    """Waermeleitpolster zwischen Motor und Dachblech: (Gehaeuse °C, Wicklung °C, Waerme ins Blech W, Blech weitab °C).
    Annahmen (*): Auflage 45 x 76 mm, zwei Drittel des Waermewiderstands liegen zwischen Gehaeuse und Luft, Blech als grosse Rippe."""
    a = 0.045 * 0.076; r = math.sqrt(a / math.pi); w = math.sqrt((h_oben + h_unten) / (k_blech * blech))
    g = 2 * math.pi * r * k_blech * blech * w * _k(1, w * r) / _k(0, w * r); rp = dicke / (lam * a) + 1 / g
    fern = (h_oben * t_r + h_unten * t_k) / (h_oben + h_unten); tw = t_k + 50
    for _ in range(80):
        p = wicklung(i_eff, tw); tg = (p + t_k / (RTH * 2 / 3) + fern / rp) / (1.5 / RTH + 1 / rp); tw = tg + p * RTH / 3
    return tg, tw, (tg - fern) / rp, fern
def luefter(i_eff, t_k, h=25.0, a=0.037):
    """Mit dem heutigen Motorluefter, der Kammerluft umwaelzt: (Gehaeuse °C, Wicklung °C). h = 25 W/m2K vorsichtig (*)"""
    ra, tw = 1 / (h * a), t_k + 50
    for _ in range(80): p = wicklung(i_eff, tw); tg = t_k + p * ra; tw = tg + p * RTH / 3
    return tg, tw
def wasser(i_eff, t_k, t_w=30.0, r_block=0.3):
    """Wasserkuehler am Motor: (Gehaeuse °C, Wicklung °C, Waerme ins Wasser W). Wasser 30 °C, Block und Pad 0,3 K/W (*)"""
    ra, tw = RTH * 2 / 3, t_k + 50
    for _ in range(80): p = wicklung(i_eff, tw); tg = (p + t_k / ra + t_w / r_block) / (1 / ra + 1 / r_block); tw = tg + p * RTH / 3
    return tg, tw, (tg - t_w) / r_block
if __name__ == "__main__":
    print(f"Rth {RTH:.2f} K/W, UA {UA:.2f} W/K")
    for n, i in (("4,5 A Spitze (3,18 eff)", 4.5 / math.sqrt(2)), ("4,5 A effektiv", 4.5), ("5 A effektiv", 5.0)):
        print(n, {u: tuple(round(x, 1) for x in motor(i, u)) for u in (25, 48, 50, 55, 60)})
    for i in (4.5 / math.sqrt(2), 4.5):
        for tk in (55, 60):
            for tr in (22, 30):
                p = motor(i, 35)[0]; print(f"i {i:.2f} Kammer {tk} Raum {tr} P {p:.0f} W | noetig fuer 45 °C {luft_noetig(tk, tr, p, 45):.1f} m3/h |", {f: tuple(round(x, 1) for x in haube(tk, tr, p, f)) for f in (4, 8, 12, 20)})
    for d in (0, .010): print("Daemmung", d, "k", round(k_haube(d), 2), "3 Hauben bei 55/27", round(3 * k_haube(d) * 28))
    for tk in (48, 55, 60): print("Kammerbedarf", tk, round(UA * (tk - 22)), "W; mit 3 Hauben 8 m3/h", round(UA * (tk - 22) + 3 * haube(tk, 22, motor(4.5, 35)[0], 8)[1]))
    lw = lambda *x: 10 * math.log10(sum(10 ** (v / 10) for v in x))
    print("Laerm: Geraet 40,3 +", {f"3 Luefter je {L} dB(A)": round(lw(40.3, L, L, L), 1) for L in (19.3, 25, 30, 33)})
    for name, h in (("Blech frei", 8.0), ("Blech unter ACE auf Gummimatte*", 1.5)):
        for i in (4.5 / math.sqrt(2), 4.5): print("Polster 55 °C,", name, f"{i:.2f} A eff", tuple(round(x, 1) for x in polster(i, 55, 22, h)), "ohne Polster Wicklung", round(motor(i, 55)[1], 1))
    for i in (4.5 / math.sqrt(2), 4.5):
        for tk in (48, 55, 60): print(f"{i:.2f} A eff, Kammer {tk}: ohne Kuehlung Gehaeuse {tk + motor(i, tk)[0] * RTH * 2 / 3:.0f} / Wicklung {motor(i, tk)[1]:.0f} | Luefter", [round(x) for x in luefter(i, tk)], "| Wasser", [round(x) for x in wasser(i, tk)])
