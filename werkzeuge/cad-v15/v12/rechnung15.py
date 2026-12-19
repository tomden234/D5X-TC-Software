"""D5X-TC v15 - Rechnungen: Waermebilanz der Kammer (v15: doppelt verglast / gedaemmt, Waermebruecken), elektrische Auslegung (Stromkreise, Netzteile, Absicherung), Dynamik (aus delta15), Kippkopf als Option (Mehraufwand).
python3 -m v12.rechnung15"""
import json, math
import numpy as np
from . import delta15 as D, g15 as G, elek15 as EL, anbau15 as AN
def _save(k, v): d = json.load(open(D.JS)); d[k] = v; json.dump(d, open(D.JS, "w"), indent=1, ensure_ascii=False)
def waerme(T_raum=22.0, T_soll=55.0, P_heiz=300.0):
    """Waermebilanz v15: untere Wandhaelfte und Tuer doppelt verglast (PC + Luft + PC), obere Haelfte / Decke / Boden mit Steinwolle; Alu-Profile als Waermebruecken eigens gerechnet."""
    o = np.array(G.off(20.0)); n = len(o); per = sum(np.linalg.norm(o[(i + 1) % n] - o[i]) for i in range(n)) / 1000.0; ar = 0.5 * abs(sum(o[i][0] * o[(i + 1) % n][1] - o[(i + 1) % n][0] * o[i][1] for i in range(n))) / 1e6
    z0, zs, zd = D.ZB_TOP / 1000.0, G.Z_SPLIT / 1000.0, G.ZF / 1000.0; h = zd - z0; hu, ho = zs - z0, zd - zs; bt = 0.70; zt1 = (D.Z_HOLM - 20.0) / 1000.0
    P = {p["name"]: p for p in D.fest() if "plen" in p}; L = lambda pre: sum(p["plen"] for nm, p in P.items() if nm.startswith(pre)) / 1000.0
    a_pf = (4 * 0.04 + 3 * 0.08) * h; a_r570 = L("Ring_570") * 0.04; a_ro = (L("Ring_1080") + L("Kopfrahmen") + L("Traegerholm")) * 0.04                     # Profilflaechen in der Wand (Pfosten, Tuerme, Ringe, Kopfrahmen untere Haelfte)
    a_tu, a_to = bt * hu, bt * (zt1 - zs); a_fb = 0.78 * 0.235; a_su, a_so = 0.40 * (zs - 0.130), 0.40 * (1.100 - zs)
    a_u = per * hu - a_tu - a_pf * hu / h - a_r570 - a_su; a_o = per * ho - a_to - a_fb - a_pf * ho / h - a_ro - a_so
    a_dp = (L("Dachholm") * 0.08); a_bp = (L("Bodenholm_quer") * 0.08 + (L("Bodenholm_laengs") + L("Bodenholm_hinten") + L("Grundrahmen")) * 0.04)
    lam_w = 0.040; R_luft = 0.18; r_pc = lambda t: t / 0.20; r_av = 0.004 / 0.35; r_band = G.T_BAND / 1000.0 / 0.05
    U_dopp = 1.0 / (0.10 + r_pc(G.T_IN / 1000.0) + R_luft + r_pc(G.T_PC / 1000.0) + 0.13); U_tuer = 1.0 / (0.10 + r_pc(0.003) + 0.17 + r_pc(0.006) + 0.13); U_w = 1.0 / (0.10 + 0.040 / lam_w + r_av + 0.13)
    U_d = 1.0 / (0.10 + 0.040 / lam_w + r_av + 0.10); U_b = 1.0 / (0.17 + r_pc(0.005) + 0.080 / lam_w + 0.17); U_br = 1.0 / (0.10 + r_pc(G.T_IN / 1000.0) / 2 + r_band + r_av + 0.13); U_brb = 1.0 / (0.17 + r_pc(0.005) + 0.17)
    fl = [("Wand unten: Innenscheibe PC 3 + 40 Luft + Scheibe PC 4", a_u, U_dopp), ("Tuer: PC 6 + 20 Luft + Innenscheibe PC 3", a_tu + a_to, U_tuer), ("Wand oben: Innenblech + 40 Steinwolle + Alu-Verbund 4", a_o, U_w),
          ("Alu-Profile in der Wand (Pfosten, Tuerme, Ringe, Kopfrahmen) als Waermebruecke", a_pf + a_r570 + a_ro, U_br), ("Decke: Deckenblech + 40 Steinwolle + Deckel", ar - a_dp, U_d), ("Dachholme als Waermebruecke", a_dp, U_br),
          ("Boden: PC 5 + 80 Steinwolle + Bodenblech", ar - a_bp, U_b), ("Bodenholme / Grundrahmen als Waermebruecke", a_bp, U_brb), ("Flaeche hinter dem Schaltschrank (Schrankluft ca. 35 Grad C)", a_su + a_so, (a_su * U_dopp + a_so * U_w) / (a_su + a_so) * 0.6),
          ("Flaeche hinter der Filamentbox (Box 50 Grad C und mehr)", a_fb, 0.0)]
    ua = sum(a * u for _, a, u in fl); vol = ar * h; leck = 1.5 * vol * 1.2 * 1005.0 / 3600.0; UA = ua + leck
    q_bett100 = 0.152 * 12.0 * (100.0 - T_soll) + 0.9 * 5.67e-8 * 0.152 * ((373.15) ** 4 - (T_soll + 273.15) ** 4) + 20.0; q_bett60 = 0.152 * 12.0 * 5.0 + 5.0; q_n = 30 + 35 + 22 + 7
    quellen = dict(bett_100=round(q_bett100), bett_60=round(q_bett60), motoren=30, duese=35, licht=22, motorluefter=7, heizer_bei_55=round(P_heiz), heizer_kalt=400)
    q0 = q_bett100 + q_n; gl = lambda q: T_raum + q / UA; g = json.load(open(D.JS)).get("gewicht15", {}).get("gruppen", {})
    m_al = g.get("Rahmen", 46.0) + g.get("Tuerme", 17.4) + g.get("Verbinder", 10.5); m_in = g.get("Innenwand", 10.6); m_w = g.get("Waende", 28.2) + g.get("Tueren", 7.9)
    C = m_al * 900 * 0.6 + m_in * 1000 + m_w * 1200 * 0.3 + g.get("Daemmung", 4.0) * 840 * 0.5 + 8.0 * 900 + vol * 1.2 * 1005          # wirksame Waermekapazitaet J/K: Alu-Geruest 60 %, Innenhaut ganz, Aussenhaut 30 %, Wolle 50 %, Bett, Luft
    tau = C / UA
    def zeit(q, T):
        dT = q / UA; return None if dT <= T - T_raum else round(-tau * math.log(1.0 - (T - T_raum) / dT) / 60.0)
    v14 = dict(UA=20.6, bedarf_55=680)
    e = dict(flaechen=[dict(name=nm, m2=round(a, 3), U=round(u, 2), W_je_K=round(a * u, 2)) for nm, a, u in fl], umfang_m=round(per, 2), grundflaeche_m2=round(ar, 3), hoehe_m=round(h, 2), volumen_m3=round(vol, 2), leckage_W_je_K=round(leck, 2), UA_W_je_K=round(UA, 1),
             anteil_waermebruecken=round(sum(a * u for nm, a, u in fl if "Waermebruecke" in nm) / UA, 2), bedarf_55=round(UA * (T_soll - T_raum)), bedarf_50=round(UA * 28.0), quellen=quellen, ohne_heizer_bett100=round(gl(q0), 1), mit_heizer_bett100=round(gl(q0 + P_heiz), 1),
             ohne_heizer_bett60=round(gl(q_bett60 + q_n), 1), mit_heizer_bett60=round(gl(q_bett60 + q_n + P_heiz), 1), reserve_55_W=round(q0 + P_heiz - UA * (T_soll - T_raum)), kapazitaet_kJ_je_K=round(C / 1000.0, 1), tau_min=round(tau / 60.0),
             aufheizen_50_min=zeit(q0 + 80.0 + 350.0, 50.0), aufheizen_55_min=zeit(q0 + 80.0 + 350.0, 55.0), aufheizen_luft_hinweis="Die Zeiten gelten fuer das durchgewaermte Geruest (Massstab wie v14); die Luft selbst ist deutlich frueher warm. Beim Aufheizen: Bett 100 Grad C gibt in die kuehle Kammer rund 80 W mehr ab, der PTC liefert kalt rund 350 - 400 W.",
             vergleich_v14=v14, annahmen="Raum 22 Grad C; PC 0,20, Steinwolle 0,040, Alu-Verbund 0,35 W/mK; Luftschicht 40 mm R 0,18; Uebergang innen 0,10 (Umluft), aussen 0,13 m2K/W; Waermebruecken: Profil als ideal leitend, nur Haut + Dichtband + Uebergaenge (zur sicheren Seite ohne Rippenwirkung nach aussen gerechnet - eher 20 % mehr moeglich); Luftwechsel 1,5 je h (Tuer mit Silikondichtung); PTC-Heizluefter 400 W nenn, bei 55 Grad C Ansaugluft mit 300 W angesetzt (Annahme, Kennlinie im Datenblatt pruefen)")
    _save("waerme", e); print(json.dumps(e, indent=1, ensure_ascii=False)); return e
def elektrik():
    V = [("230 V", "F1 / K1, K2", "Bettheizung Silikonmatte D 400, 2 Zonen", 400, 1200, "nur beim Aufheizen voll, danach ca. 30 %"), ("230 V", "F2 / K3", "Kammerheizer: 1 Heizluefter PTC 400 W (STEGO CSL 028)", 250, 400, "Zweipunkt ueber Kammerfuehler; PTC begrenzt sich selbst, Einschaltstrom kurz hoeher (B6 reicht)"),
         ("48 V G1", "F3 / Q2", "3 x Closed-Loop-Treiber CL57T + NEMA 23 2,0 Nm", 180, 480, "Mittel 60 W je Achse, Spitze beim Beschleunigen ca. 160 W je Achse"), ("24 V G2", "F4", "A2 Octopus Pro, A3 Octopus, INDX Link (60 W), 8 Einzuege (1 aktiv)", 110, 220, ""),
         ("24 V G3", "F5", "4 x PTC-Heizmodul der Trockenabteile (je 100 W)", 200, 400, "Trocknen: alle 4 gleichzeitig moeglich"), ("24 V G4", "F4", "CPAP-Geblaese (bis 100 W), Abluft- und Schrankluefter, 4 Silikagel-Luefter, 3 Motorluefter 60 mm (7 W), 3 Lichtkanaele (22 W), Servo", 90, 200, "v15: G4 eine Stufe groesser (LRS-350-24, gleiche Bauform)"),
         ("5 V G5", "F4", "USB-Hub, 3 Kameras, Kleinverbraucher", 12, 25, ""), ("12 V G6", "F4", "Intel-Mini-PC (N100, typ. 10 - 25 W), Display 13,3 Zoll (6 - 12 W)", 22, 40, "Reserve knapp: bei staerkerem Rechner eigenes Netzteil des Mini-PC nehmen")]
    eta = 0.9; pm = sum(v[3] / (eta if "V G" in v[0] else 1.0) for v in V); px = sum(v[4] / (eta if "V G" in v[0] else 1.0) for v in V)
    nt = []
    for nm, bez, typ, L, H, T, pw, kg in EL.NETZTEILE:
        last = sum(v[4] for v in V if v[0].endswith(nm)); nt.append(dict(nt=nm, typ=typ, nenn_W=pw, last_max_W=last, auslastung=round(last / pw, 2), aufgabe=bez))
    e = dict(verbraucher=[dict(kreis=a, schutz=b, was=c, mittel_W=d, max_W=f, hinweis=h) for a, b, c, d, f, h in V], netz_mittel_W=round(pm), netz_max_W=round(px), strom_max_A=round(px / 230.0, 1), strom_mittel_A=round(pm / 230.0, 1), netzteile=nt,
             schutz="Einspeisung C20 16 A -> Q0 -> F0 (FI/LS C16 / 30 mA) -> F1 ... F5; Q1 trennt alle 230-V-Heizkreise, Q2 die 48 V der Antriebe (Not-Halt fest + mobil in Reihe, Tuerkontakt); T1 begrenzt den Einschaltstrom der 6 Netzteile",
             not_halt="Zwei Not-Halt-Geraete in Reihe, je 2 Oeffner (zweikanalig): fest an der Filamentbox, mobil ueber M12 an der rechten Schrankseite. Ohne Bedienteil steckt der Brueckenstecker; das abgezogene Bedienteil wegschliessen (EN ISO 13850).",
             last="Alles gleichzeitig auf Maximum waeren %.1f A - das passt unter 16 A. Im Druck liegt die Aufnahme bei rund %.1f A." % (px / 230.0, pm / 230.0))
    _save("elektrik", e); print(json.dumps(e, indent=1, ensure_ascii=False)); return e
if __name__ == "__main__": waerme(); elektrik()
