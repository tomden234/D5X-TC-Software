"""D5X-TC v14 - Rechnungen: Waermebilanz der Kammer (Polycarbonat einfach), elektrische Auslegung (Stromkreise, Netzteile, Absicherung), Dynamik (aus delta14), Kippkopf als Option (Mehraufwand).
python3 -m v12.rechnung14"""
import json, math
import numpy as np
from . import delta14 as D, g14 as G, elek14 as EL, anbau14 as AN
def _save(k, v): d = json.load(open(D.JS)); d[k] = v; json.dump(d, open(D.JS, "w"), indent=1, ensure_ascii=False)
def waerme(T_raum=22.0, T_soll=55.0):
    o = np.array(G.off(20.0)); n = len(o); per = sum(np.linalg.norm(o[(i + 1) % n] - o[i]) for i in range(n)) / 1000.0; ar = 0.5 * abs(sum(o[i][0] * o[(i + 1) % n][1] - o[(i + 1) % n][0] * o[i][1] for i in range(n))) / 1e6
    h = (G.ZT - D.ZB_TOP) / 1000.0; a_w = per * h; a_fb = 0.78 * 0.235; a_sch = 0.40 * 0.97; a_tuer = 0.78 * (D.Z_HOLM - 24.0 - D.ZB_TOP) / 1000.0
    U = lambda t, rsi, rse: 1.0 / (rsi + t / 0.20 + rse)                                  # PC: 0,20 W/mK
    fl = [("Wandscheiben PC 4 (ohne Tueren, Filamentbox, Schrank)", a_w - a_tuer - a_fb - a_sch, U(0.004, 0.10, 0.13)), ("Tueren PC 6", a_tuer, U(0.006, 0.10, 0.13)), ("Deckel PC 4 (Waerme steigt)", ar, U(0.004, 0.09, 0.10)),
          ("Boden PC 5 ueber dem Sockel", ar, 1.0 / (0.17 + 0.005 / 0.20 + 0.25)), ("Flaeche hinter dem Schaltschrank (Schrankluft ca. 35 Grad C)", a_sch, U(0.004, 0.10, 0.13) * 0.6), ("Flaeche hinter der Filamentbox (Box 50 Grad C und mehr)", a_fb, 0.0)]
    ua = sum(a * u for _, a, u in fl); vol = ar * h; leck = 2.0 * vol * 1.2 * 1005.0 / 3600.0; UA = ua + leck
    q_bett100 = 0.152 * 12.0 * (100.0 - T_soll) + 0.9 * 5.67e-8 * 0.152 * ((373.15) ** 4 - (T_soll + 273.15) ** 4) + 20.0; q_bett60 = 0.152 * 12.0 * 5.0 + 5.0
    quellen = dict(bett_100=round(q_bett100), bett_60=round(q_bett60), motoren=30, duese=35, licht=19, panda_je=300)
    q0 = q_bett100 + 84.0; gl = lambda q: T_raum + q / UA
    C = 50.0 * 900 * 0.6 + 26.0 * 1200 * 0.5 + 8.0 * 900 + vol * 1.2 * 1005                # wirksame Waermekapazitaet J/K (Profile 60 %, Scheiben 50 %, Bett, Luft)
    tau = C / UA; dT_inf = (q0 + 600.0) / UA; t55 = -tau * math.log(max(1e-9, 1.0 - (T_soll - T_raum) / dT_inf)) / 60.0 if dT_inf > T_soll - T_raum else None; t50 = -tau * math.log(1.0 - (50.0 - T_raum) / dT_inf) / 60.0 if dT_inf > 28 else None
    ua2 = sum(a * (1.0 / (1.0 / u + 0.17) if u > 0 and "Boden" not in nm else u) for nm, a, u in fl) + leck          # Option Innenscheibe: zusaetzliche Luftschicht R 0,17
    e = dict(flaechen=[dict(name=nm, m2=round(a, 2), U=round(u, 2), W_je_K=round(a * u, 2)) for nm, a, u in fl], umfang_m=round(per, 2), grundflaeche_m2=round(ar, 3), hoehe_m=round(h, 2), volumen_m3=round(vol, 2), leckage_W_je_K=round(leck, 2), UA_W_je_K=round(UA, 1),
             bedarf_55=round(UA * (T_soll - T_raum)), bedarf_50=round(UA * 28.0), quellen=quellen, ohne_heizer=round(gl(q0), 1), ein_panda=round(gl(q0 + 300.0), 1), zwei_panda=round(gl(q0 + 600.0), 1), ein_panda_bett60=round(gl(q_bett60 + 84 + 300.0), 1), zwei_panda_bett60=round(gl(q_bett60 + 84 + 600.0), 1),
             reserve_55=round(q0 + 600.0 - UA * (T_soll - T_raum)), kapazitaet_kJ_je_K=round(C / 1000.0, 1), tau_min=round(tau / 60.0), aufheizen_50_min=None if t50 is None else round(t50), aufheizen_55_min=None if t55 is None else round(t55),
             option_innenscheibe=dict(UA=round(ua2, 1), bedarf_55=round(ua2 * 33.0), ein_panda=round(T_raum + (q0 + 300.0) / ua2, 1)), annahmen="Raum 22 Grad C; PC 0,20 W/mK; Uebergang innen 0,10 (Umluft), aussen 0,13 m2K/W; Luftwechsel 2 je h; Bett 100 Grad C gibt bei 55 Grad C Kammer rund 150 W ab; PTC des Panda Breath bringt seine 300 W nur bei kuehler Ansaugluft")
    _save("waerme", e); print(json.dumps(e, indent=1, ensure_ascii=False)); return e
def elektrik():
    V = [("230 V", "F1 / K1, K2", "Bettheizung Silikonmatte D 400, 2 Zonen", 400, 1200, "nur beim Aufheizen voll, danach ca. 30 %"), ("230 V", "F2 / K3, K4", "2 x BIQU Panda Breath (je 330 W)", 500, 660, "Zweipunkt ueber Kammerfuehler; Geraete selbst auf Maximum"),
         ("48 V G1", "F3 / Q2", "3 x Closed-Loop-Treiber CL57T + NEMA 23 2,0 Nm", 180, 480, "Mittel 60 W je Achse, Spitze beim Beschleunigen ca. 160 W je Achse"), ("24 V G2", "F4", "A2 Octopus Pro, A3 Octopus, INDX Link (60 W), 8 Einzuege (1 aktiv)", 110, 220, ""),
         ("24 V G3", "F5", "4 x PTC-Heizmodul der Trockenabteile (je 100 W)", 200, 400, "Trocknen: alle 4 gleichzeitig moeglich"), ("24 V G4", "F4", "CPAP-Geblaese (bis 100 W), Abluft- und Schrankluefter, 4 Silikagel-Luefter, 4 Lichtkanaele (19 W), Servo", 80, 190, ""),
         ("5 V G5", "F4", "USB-Hub, 3 Kameras, Kleinverbraucher", 12, 25, ""), ("12 V G6", "F4", "Intel-Mini-PC (N100, typ. 10 - 25 W), Display 13,3 Zoll (6 - 12 W)", 22, 40, "Reserve knapp: bei staerkerem Rechner eigenes Netzteil des Mini-PC nehmen")]
    eta = 0.9; pm = sum(v[3] / (eta if "V G" in v[0] else 1.0) for v in V); px = sum(v[4] / (eta if "V G" in v[0] else 1.0) for v in V)
    nt = []
    for nm, bez, typ, L, H, T, pw, kg in EL.NETZTEILE:
        last = sum(v[4] for v in V if v[0].endswith(nm)); nt.append(dict(nt=nm, typ=typ, nenn_W=pw, last_max_W=last, auslastung=round(last / pw, 2), aufgabe=bez))
    e = dict(verbraucher=[dict(kreis=a, schutz=b, was=c, mittel_W=d, max_W=f, hinweis=h) for a, b, c, d, f, h in V], netz_mittel_W=round(pm), netz_max_W=round(px), strom_max_A=round(px / 230.0, 1), strom_mittel_A=round(pm / 230.0, 1), netzteile=nt,
             schutz="Einspeisung C20 16 A -> Q0 -> F0 (FI/LS C16 / 30 mA) -> F1 ... F5; Q1 trennt alle 230-V-Heizkreise, Q2 die 48 V der Antriebe (Not-Halt, Tuerkontakte); T1 begrenzt den Einschaltstrom der 6 Netzteile",
             last="Alles gleichzeitig auf Maximum waeren %.1f A - das passt unter 16 A, laesst aber kaum Reserve. Regel fuer die Firmware: Bett und Kammer zuerst aufheizen, die Trockenabteile danach freigeben; im Druck liegt die Aufnahme bei rund %.1f A." % (px / 230.0, pm / 230.0))
    _save("elektrik", e); print(json.dumps(e, indent=1, ensure_ascii=False)); return e
if __name__ == "__main__": waerme(); elektrik()
