"""DTC (5X) Filamentweg Version 2 (Tom 21.12.2026, Issue 17: "bitte richtig berechnen und aufarbeiten").
Belegung (Tom, dauerhaft): T0 0,25 - T1 0,5 - T2 0,5 - T3 0,5 - T4 leer - T5 Stift - T6 0,5 - T7 0,5 - T8 0,5 - T9 1,0 mm.
Rechnet (1) Zugkraft-Fenster des Schlauchs, (2) Foerderkraft des Filaments je Speicher-Variante (Kapstan + Steifigkeit),
(3) massstaebliche Seitenansichten der Speicher-Varianten. Geometrie der Kammer aus CAD v21, freie Schlauchlaengen aus fw22 (Studie 20.12.).
python fw_v2.py <ausgabe>"""
import sys, os, math, json
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Arc, FancyBboxPatch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from steif import kontakt
OUT = sys.argv[1] if len(sys.argv) > 1 else "out"; os.makedirs(OUT, exist_ok=True)

# ---------------- Annahmen (Wert, Bereich, Quelle) ----------------
ANN = {
 "schlauch_masse_kg_m": (0.0245, None, "PTFE 4/2 mit PLA 1,75 (Studie 20.12., gerechnet aus Dichten)"),
 "L_frei_max_m": (1.218, None, "fw22: weiteste Kopflage, Deckenleiste y -210 / z 1340"),
 "hub_m": (0.584, None, "fw22: Unterschied laengste/kuerzeste freie Laenge ueber alle 8536 Lagen"),
 "a_max": (18.0, None, "printer_v15.cfg max_accel 18000 mm/s2"),
 "luft_min_mm": (16.0, None, "fw22: kleinste Luft Schlauch-Arme (geparkte Werkzeuge 8 mm, aber dort steht der Kopf)"),
 "kopf_masse_kg": (0.345, None, "Kopf mit Werkzeug, Studie 20.12."),
 "werkzeug_gewicht_N": (1.5, (1.0, 2.0), "ANNAHME: INDX-Werkzeug rund 150 g (nicht gewogen)"),
 "dock_magnet_N": (20.0, (10.0, 30.0), "ANNAHME: 2 Magnete je Dock (Bondtech nennt keine Kraft), je 5-15 N"),
 "mu": (0.15, (0.10, 0.25), "ANNAHME: PLA auf PTFE, Literatur 0,05-0,3, kein belastbarer Messwert gefunden"),
 "E_PLA_GPa": (3.5, (3.0, 4.0), "Datenblaetter PLA 3-4 GPa"),
 "spiel_mm": (0.125, (0.10, 0.20), "radial: Schlauch innen 2,0, Filament 1,75"),
 "spule_N": (1.0, (0.5, 1.5), "ANNAHME: Abrollwiderstand der Spule im ACE"),
 "extruder_N": (34.0, None, "Bondtech LGX Datenblatt: 3,5 kg Schubkraft bei 700 mA; INDX-Wert unbekannt (Frage an Tom)"),
 "reibung_anteil": (0.25, None, "ANNAHME Entwurfsregel: Reibung hoechstens 1/4 der Schubkraft, Rest fuer Duese und Reserve"),
}
A = {k: v[0] for k, v in ANN.items()}
MU_S = A["schlauch_masse_kg_m"]; L = A["L_frei_max_m"]; HUB = A["hub_m"]; AM = A["a_max"]
EI = A["E_PLA_GPa"] * 1e9 * math.pi * (1.75e-3) ** 4 / 64

# ---------------- (1) Zugkraft-Fenster ----------------
F = np.linspace(1, 12, 221)
m_bew = MU_S * (L + HUB / 2) + 0.010 / 2       # freier Schlauch + halbe Speicherstrecke (lose Rolle laeuft halb so weit) + halbe Rolle
unten = {
 "straff bei 18 m/s² mit Faktor 2": 2 * m_bew * AM + 0.5,
 "Ausschlag quer ≤ halbe Luft (8 mm)": MU_S * AM * L * L / (8 * (A["luft_min_mm"] / 2 / 1000)) / 2,   # mittlerer Ausschlag = halber Grosswert
 "Durchhang waagrecht ≤ 15 mm": MU_S * 9.81 * L * L / (8 * 0.015),
}
oben = {"Dock hält (Magnete %g N, Faktor 2)" % fm: (fm + A["werkzeug_gewicht_N"]) / 2 for fm in (10.0, 20.0, 30.0)}
oben["Zug ≤ Trägheitskraft des Kopfes bei 18 m/s²"] = A["kopf_masse_kg"] * AM
f_unten = max(unten.values()); f_oben_min = min(oben.values())
R = {"annahmen": {k: dict(wert=v[0], bereich=v[1], quelle=v[2]) for k, v in ANN.items()},
     "zugkraft": dict(untergrenzen=unten, obergrenzen=oben, fenster=[f_unten, f_oben_min], m_bewegt_kg=m_bew)}
fig, ax = plt.subplots(figsize=(11, 4.4))
zeilen = [("mindestens: " + n, v, "u") for n, v in unten.items()] + [("höchstens: " + n, v, "o") for n, v in oben.items()]
for i, (n, v, art) in enumerate(zeilen):
    y = len(zeilen) - 1 - i
    if art == "u": ax.plot([1, v], [y, y], color="#bbb", lw=6); ax.plot([v, 12], [y, y], color="#2a6", lw=6)
    else: ax.plot([1, v], [y, y], color="#2a6", lw=6); ax.plot([v, 12], [y, y], color="#d88", lw=6)
    ax.text(min(v, 11.4), y + 0.28, "%.1f N" % v, ha="center", fontsize=8)
ax.axvspan(f_unten, f_oben_min, color="#cfe8d4", zorder=0); ax.axvline(5.5, color="#c60", lw=2, zorder=0)
ax.text(5.5, len(zeilen) - 0.35, "Empfehlung 5,5 N (Feder an der Rolle 11 N)", ha="center", fontsize=9, color="#c60", fontweight="bold")
ax.set_yticks(range(len(zeilen))); ax.set_yticklabels([z[0] for z in zeilen][::-1], fontsize=8)
ax.set_xlim(1, 12); ax.set_ylim(-0.6, len(zeilen)); ax.set_xlabel("Zugkraft am Schlauch je Werkzeug [N]   (grün = diese Bedingung ist erfüllt)")
ax.set_title("Zugkraft: erlaubtes Fenster %.1f bis %.1f N, wenn die Dock-Magnete nur 10 N halten; bei 20 N Magnetkraft bis %.1f N" % (f_unten, f_oben_min, min(oben["Dock hält (Magnete 20 N, Faktor 2)"], oben["Zug ≤ Trägheitskraft des Kopfes bei 18 m/s²"])), fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "1_zugkraft_fenster.png"), dpi=120); plt.close(fig)

# ---------------- (2) Foerderkraft je Variante ----------------
CACHE_DATEI = os.path.join(os.path.dirname(os.path.abspath(__file__)), "steif_cache.json")
NCACHE = {tuple(json.loads(k)): v for k, v in json.load(open(CACHE_DATEI)).items()} if os.path.exists(CACHE_DATEI) else {}
def n_steif(Rmm, c=A["spiel_mm"], EIv=EI):
    k = (round(Rmm), round(c, 3), round(EIv, 7))
    if k not in NCACHE: NCACHE[k] = kontakt(Rmm, 60, EI=EIv, c_mm=c, ds_mm=0.5, frei_mm=40)[0]
    return NCACHE[k]
# Biegungen in Foerderrichtung (ACE -> Werkzeug): (Name, Winkel Grad, Radius mm)
GEMEINSAM_ENDE = [("Trompete in der Deckenleiste (bis 34°)", 34, 100), ("Bogen am Werkzeug-Anschluss (bis 53°, R 37 bei 5 N)", 53, 37)]
VAR = {
 "A": dict(name="Turm senkrecht über der Leiste", wege=[("ACE-Ausgang nach oben", 90, 120), ("Rolle oben im Turm R 100", 180, 100)] + GEMEINSAM_ENDE),
 "B": dict(name="Speicher liegend auf dem Dach", wege=[("ACE-Ausgang nach oben", 90, 120), ("nach hinten auf das Dach", 90, 120), ("lose Rolle R 100", 180, 100),
                                                       ("zurück, über der Leiste nach unten", 90, 120)] + GEMEINSAM_ENDE),
 "C": dict(name="Filament frei, kein Schlauch im Bauraum (Stand v21)", wege=[("Austritt ACE-Fenster", 20, 80), ("Bogen am Werkzeug-Anschluss", 40, 37)]),
}
# Vergleich: dieselben Wege mit den engen Radien der Studie vom 20.12. (Rolle R 50, Boegen R 80, Trompete R 50)
ENG = {"A": [("ACE", 90, 80), ("Rolle", 180, 50), ("Trompete", 34, 50), ("Werkzeug", 53, 37)],
       "B": [("ACE", 90, 80), ("Dach", 90, 80), ("Rolle", 180, 50), ("runter", 90, 80), ("Trompete", 34, 50), ("Werkzeug", 53, 37)]}
def foerder(wege, mu, c=A["spiel_mm"], spule=A["spule_N"], EIv=EI):
    T = spule; teile = []
    for n, th, r in wege:
        Ns = n_steif(r, c, EIv); T1 = (T + mu * Ns) * math.exp(mu * math.radians(th)); teile.append((n, T1 - T)); T = T1
    return T, teile
for k, v in VAR.items():
    v["winkel_summe"] = sum(w[1] for w in v["wege"])
    v["kraft"] = {}
    for mu in (0.10, 0.15, 0.25):
        T, teile = foerder(v["wege"], mu); v["kraft"]["%.2f" % mu] = round(T, 2)
    if k in ENG: v["kraft_enge_radien_mu0.15"] = round(foerder(ENG[k], 0.15)[0], 2)
    v["kraft_kapstan_ohne_steif_mu0.15"] = round(A["spule_N"] * math.exp(0.15 * math.radians(v["winkel_summe"])), 2)
    # ungünstig: mu 0,25, Spiel 0,10, E 4 GPa, Spule 1,5 N
    v["kraft_unguenstig"] = round(foerder(v["wege"], 0.25, c=0.10, spule=1.5, EIv=4.0e9 * math.pi * (1.75e-3) ** 4 / 64)[0], 2)
R["varianten"] = {k: {a: b for a, b in v.items()} for k, v in VAR.items()}
budget = A["extruder_N"] * A["reibung_anteil"]
fig, ax = plt.subplots(figsize=(11, 4.8)); xs = np.arange(3); w = 0.22
for j, (mu, col) in enumerate(((0.10, "#9cc7a4"), (0.15, "#e0a458"), (0.25, "#c55"))):
    vals = [VAR[k]["kraft"]["%.2f" % mu] for k in "ABC"]
    b = ax.bar(xs + (j - 1) * w, vals, w, color=col, label="µ = %.2f" % mu)
    for x, y in zip(xs + (j - 1) * w, vals): ax.text(x, y + 0.2, "%.1f" % y, ha="center", fontsize=8)
ax.scatter(xs, [VAR[k]["kraft_unguenstig"] for k in "ABC"], marker="_", s=900, color="k", zorder=5, label="ungünstig (µ 0,25, Spiel 0,1, E 4 GPa, Spule 1,5 N)")
ax.axhline(budget, color="#c33", ls="--"); ax.text(2.45, budget + 0.3, "Grenze %.1f N = ¼ von 34 N (Bondtech LGX, INDX unbekannt)" % budget, fontsize=8, color="#922", ha="right")
ax.set_xticks(xs); ax.set_xticklabels(["%s: %s\n%d° Umlenkung" % (k, VAR[k]["name"], VAR[k]["winkel_summe"]) for k in "ABC"], fontsize=8)
ax.set_ylabel("Zugkraft am Filament vor dem Extruder [N]"); ax.legend(fontsize=8, loc="upper right")
ax.set_title("Wie stark muss der Extruder ziehen? Reibung im Schlauch je Variante (Spule 1 N + Umlenkungen + Steifigkeit des Filaments)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "2_foerderkraft.png"), dpi=120); plt.close(fig)

# ---------------- (3) Seitenansichten (y-z, massstaeblich) ----------------
def grund(ax, titel):
    ax.add_patch(Rectangle((-435.5, -31.5), 871, 1376.5, fc="#f6f6f6", ec="#777", lw=1))
    ax.add_patch(Rectangle((-460, 1345), 920, 59, fc="#e9e2c9", ec="#aa9", lw=0.8)); ax.text(300, 1372, "Kopfrahmen + Dämmung", fontsize=7, color="#776")
    ax.add_patch(Rectangle((-460, 1404), 920, 2, fc="#555", ec="#555")); ax.text(300, 1412, "Dach z 1406", fontsize=7)
    ax.add_patch(Rectangle((-435.5, 1100), 173, 245, fc="#e8eef8", ec="#557")); ax.text(-349, 1105, "ACE-Nische", ha="center", fontsize=7, color="#446")
    ax.add_patch(Rectangle((-425, 1150), 150, 260, fc="#9ab", ec="#345", alpha=.8)); ax.text(-350, 1270, "ACE", ha="center", fontsize=9, color="w")
    ax.add_patch(Rectangle((-301.5, 520), 30, 114, fc="#bbb", ec="#555")); ax.text(-286, 500, "Werkzeug\ngeparkt", ha="center", fontsize=7, va="top")
    ax.add_patch(Rectangle((-210, 0), 420, 6, fc="#7a9", ec="#575")); ax.text(0, 15, "Bett", ha="center", fontsize=7)
    ax.plot([-210], [1340], "kv", ms=7); ax.text(-200, 1300, "Leiste y −210", fontsize=7)
    ax.set_aspect("equal"); ax.set_xlabel("y [mm]  (links Tür vorn, rechts hinten)"); ax.set_ylabel("z [mm]"); ax.set_title(titel, fontsize=9)
def linie(ax, pts, col="#d60", lw=2.2): P = np.array(pts, float); ax.plot(P[:, 0], P[:, 1], color=col, lw=lw, solid_capstyle="round")
def bogen(ax, c, r, a0, a1, col="#d60"): ax.add_patch(Arc(c, 2 * r, 2 * r, theta1=a0, theta2=a1, color=col, lw=2.2))
def frei(ax):  # Schlauch frei: geparkt (gerade) und weiteste Lage (gestrichelt)
    linie(ax, [(-210, 1340), (-286, 720)], "#d60", 1.6); ax.plot([-210, 150], [1340, 260], color="#d60", lw=1.2, ls="--")
    ax.text(-60, 820, "Schlauch frei 0,63–1,22 m\n(gestrichelt: weiteste Kopflage)", fontsize=7, color="#a40")
ROLLE = HUB / 2 * 1000
# A Turm
fig, ax = plt.subplots(figsize=(7.5, 9)); grund(ax, "A: Turm senkrecht über der Leiste (Rolle R 100, Rollenweg %.0f mm)" % ROLLE)
yA, yL, r = -410, -210, 100; zt = 1406 + ROLLE + 120
linie(ax, [(yA, 1410), (yA, zt)]); ax.text(yA - 10, 1425, "ACE-Ausgang\n(Annahme: oben)", fontsize=6, ha="right"); bogen(ax, (yA + r, zt), r, 0, 180); linie(ax, [(yL, zt), (yL, 1340)])
ax.add_patch(Rectangle((yA - 25, 1406), 250, zt - 1406 + r + 40, fc="none", ec="#c60", lw=1.2, ls=":"))
ax.add_patch(Rectangle((yA + r - 12, zt - ROLLE), 24, ROLLE, fc="#fde3c8", ec="none", alpha=.6)); ax.text(yA + 2 * r + 30, zt - ROLLE / 2, "Rolle wandert\n%.0f mm\nFeder 11 N" % ROLLE, fontsize=7, color="#a40")
ax.text(yA + 270, zt - 40, "Turm ~250 × 64 mm\nOberkante z ≈ %.0f\n(+%.0f mm über Dach)" % (zt + r + 40, zt + r + 40 - 1406), fontsize=7, color="#a40")
frei(ax); ax.set_xlim(-480, 470); ax.set_ylim(-60, zt + 160)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "3A_turm.png"), dpi=110); plt.close(fig)
# B Dach liegend
fig, ax = plt.subplots(figsize=(9.5, 6.5)); grund(ax, "B: Speicher liegend auf dem Dach (Rolle R 100, Rollenweg %.0f mm)" % ROLLE)
zh = 1440; yR = -210 + 60 + ROLLE + 60
linie(ax, [(-350, 1400), (-350, zh)]); linie(ax, [(-350, zh), (yR, zh)]); bogen(ax, (yR, zh + 100), 100, -90, 90); linie(ax, [(yR, zh + 200), (-210, zh + 200)])
linie(ax, [(-210, zh + 200), (-210, 1340)]); ax.add_patch(Rectangle((-230, 1410), yR - (-230) + 120, 240, fc="none", ec="#c60", ls=":"))
ax.text(-200, zh + 230, "Kassette ~%.0f × 250 × 64 mm auf dem Dach (Rolle R 100), Rolle wandert %.0f mm" % (yR + 330, ROLLE), fontsize=7, color="#a40")
ax.text(-200, 1395, "Hin- und Rückweg liegen in x nebeneinander", fontsize=6, color="#a40", va="top")
frei(ax); ax.set_xlim(-480, 640); ax.set_ylim(-60, 1720)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "3B_dach.png"), dpi=110); plt.close(fig)
# C frei
fig, ax = plt.subplots(figsize=(7.5, 7)); grund(ax, "C: Filament frei ohne Schlauch im Bauraum (Stand v21)")
linie(ax, [(-300, 1200), (-286, 720)], "#d60", 1.0); ax.plot([-300, 150], [1200, 260], color="#d60", lw=0.8, ls="--")
ax.text(-120, 900, "nur Filament, kein Schlauch:\nACE muss bis 0,64 m nachschieben\nund zurückziehen", fontsize=7, color="#a40")
ax.set_xlim(-480, 470); ax.set_ylim(-60, 1500)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "3C_frei.png"), dpi=110); plt.close(fig)

json.dump({json.dumps(list(k)): v for k, v in NCACHE.items()}, open(CACHE_DATEI, "w"))
R["steifigkeit_kontaktkraft_N"] = {"R%d" % k[0]: round(v, 2) for k, v in NCACHE.items() if k[1] == round(A["spiel_mm"], 3) and abs(k[2] - round(EI, 7)) < 1e-9}
json.dump(R, open(os.path.join(OUT, "ergebnis_v2.json"), "w"), indent=1, ensure_ascii=False, default=float)
print(json.dumps({"fenster": R["zugkraft"]["fenster"], "unten": unten, "oben": oben,
                  "varianten": {k: (v["winkel_summe"], v["kraft"], v["kraft_unguenstig"], v["kraft_kapstan_ohne_steif_mu0.15"], v.get("kraft_enge_radien_mu0.15")) for k, v in VAR.items()},
                  "steif": R["steifigkeit_kontaktkraft_N"]}, ensure_ascii=False, indent=1, default=float))
