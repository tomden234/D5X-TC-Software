"""Issue 17 (Tom 20.12. 16:50): Filamentweg je Frage drei Varianten A/B/C mit Bildern. Rechnet mit fwstudie/code (fw22, geo).
python fw_varianten.py <ausgabe>  -> <ausgabe>/filamentweg_zugkraft, filamentweg_speicherort, filamentweg_leiste"""
import sys, os, math, json
sys.path.insert(0, "/home/user/fwstudie/code")
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
import geo as G, fw22 as S
OUT = sys.argv[1]; R = {}
E = json.load(open("/home/user/fwstudie/code/fw22_ergebnis.json"))
Z = E["Z"]["F"]["3"]["gesamt"]; WS = E["Z"]["winkelsumme_speicher_grad"]
# ---------- Frage 1: Zugkraft
d1 = os.path.join(OUT, "filamentweg_zugkraft"); os.makedirs(d1, exist_ok=True)
K = {F: S.kraefte(Z["L_max"], Z["hub"], WS, F) for F in (3.0, 5.0, 8.0)}
R["zugkraft"] = {str(F): k for F, k in K.items()}
for lab, F in (("A", 3.0), ("B", 5.0), ("C", 8.0)):
    k = K[F]; fig, axs = plt.subplots(1, 3, figsize=(12, 3.8))
    names = ["Durchhang waagrecht\n(1,22 m frei) mm", "Ausschlag bei 18 m/s²\nquer mm", "Eigenfrequenz Hz"]
    vals = [[K[f]["durchhang_waagrecht_mm"] for f in K], [K[f]["ausschlag_18ms2_mm"] for f in K], [K[f]["f1_Hz"] for f in K]]
    for ax, nm, v in zip(axs, names, vals):
        cols = ["#c60" if f == F else "#bbb" for f in K]; ax.bar(["3 N", "5 N", "8 N"], v, color=cols); ax.set_title(nm, fontsize=9)
        for i, x in enumerate(v): ax.text(i, x, "%g" % x, ha="center", va="bottom", fontsize=8)
    fig.suptitle("Variante %s: Federzug %g N je Schlauch (Speicher mit loser Rolle: Feder %g N). Kraft auf Kopf/geparktes Werkzeug: %g N, Filamentreibung im Schlauch unabhängig davon ×%.1f–%.1f" %
                 (lab, F, 2 * F, F, k["reibfaktor_mu0.1"], k["reibfaktor_mu0.2"]), fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(d1, "%s_%gN.png" % (lab, F)), dpi=110); plt.close(fig)
# ---------- Frage 2: Speicherort (Schema, Annahmen im LIESMICH)
d2 = os.path.join(OUT, "filamentweg_speicherort"); os.makedirs(d2, exist_ok=True)
HUB = Z["hub"]; ROLLE = HUB / 2
ORTE = {"A": ("Auf dem Dach über der Kammer (waagrecht)", 0, 90), "B": ("In der ACE-Nische hinter der Nischenwand (senkrecht)", 90, 0), "C": ("Außen an der Rückwand (senkrecht)", 90, 90)}
R["speicherort"] = {}
for lab, (nm, extra_umlenk, extra_weg) in ORTE.items():
    w = WS + extra_umlenk; R["speicherort"][lab] = dict(name=nm, winkelsumme_grad=w, reib_mu01=round(math.exp(.1 * math.radians(w)), 2), reib_mu02=round(math.exp(.2 * math.radians(w)), 2), rollenweg_mm=round(ROLLE))
    fig, ax = plt.subplots(figsize=(8, 6))
    ax.add_patch(Rectangle((-435, 0), 870, 1345, fc="#f7f7f7", ec="#555")); ax.text(0, 650, "Kammer", ha="center", color="#888")
    ax.add_patch(Rectangle((-435, 1100), 172, 245, fc="#e8eef8", ec="#557")); ax.text(-349, 1360, "ACE-Nische", ha="center", fontsize=8)
    ax.add_patch(Rectangle((-420, 1180), 140, 120, fc="#9ab", ec="#345")); ax.text(-350, 1240, "ACE", ha="center", fontsize=8)
    ax.plot([-210 + 0, -210], [1345, 1345], "v", color="k"); ax.text(-210, 1300, "Deckenleiste\ny −210", fontsize=7, ha="center")
    if lab == "A": box = (-300, 1370, 600, 60); path = [(-280, 1300), (-280, 1400), (-210, 1400), (-210, 1345)]
    elif lab == "B": box = (-430, 1110, 40, ROLLE * 0.0 + 230); path = [(-350, 1180), (-410, 1180), (-410, 1110), (-262, 1330), (-210, 1345)]
    else: box = (440, 1345 - ROLLE - 60, 60, ROLLE + 60); path = [(-280, 1300), (-280, 1440), (470, 1440), (470, 1345), (-210, 1440), (-210, 1345)]
    ax.add_patch(Rectangle(box[:2], box[2], box[3], fc="#fde3c8", ec="#c60", lw=1.5)); ax.text(box[0] + box[2] / 2, box[1] + box[3] + 15, "Speicher (Rollenweg %.0f mm)" % ROLLE, ha="center", fontsize=8, color="#c60")
    P = np.array(path); ax.plot(P[:, 0], P[:, 1], color="#d60", lw=2)
    ax.set_xlim(-520, 560); ax.set_ylim(900, 1500); ax.set_aspect("equal"); ax.set_xlabel("y [mm] (Tür links, hinten rechts)  – Schema, nicht maßstäblich gezeichnete Wege"); ax.set_ylabel("z [mm]")
    ax.set_title("Variante %s: %s\nUmlenkungen gesamt %d° → Filamentreibung ×%.1f (µ 0,1) bis ×%.1f (µ 0,2)" % (lab, nm, w, R["speicherort"][lab]["reib_mu01"], R["speicherort"][lab]["reib_mu02"]), fontsize=9)
    fig.tight_layout(); fig.savefig(os.path.join(d2, "%s_%s.png" % (lab, ["dach", "nische", "rueckwand"]["ABC".index(lab)])), dpi=110); plt.close(fig)
# ---------- Frage 3: Lage der Leiste (Kollisionsrechnung fw22 mit 8536 Kopflagen je Variante)
d3 = os.path.join(OUT, "filamentweg_leiste"); os.makedirs(d3, exist_ok=True)
sys.argv = [sys.argv[0], d3]
import importlib
LV = {"A": ("Deckenleiste vor der Nischenwand y −210, z 1340 (Empfehlung 20.12.)", S.A_mitte, S.DA_DOWN),
      "B": ("Deckenleiste vorn über der Dockreihe y −300, z 1340", S.A_decke_dock, S.DA_DOWN),
      "C": ("Wandtüllen unter dem ACE-Fenster y −252, z 1135", S.A_wand, S.DA_WAND)}
R["leiste"] = {}
for lab, (nm, Af, dA) in LV.items():
    r = S.werte(Af, dA, 3.0); z = S.zusammen(r)
    R["leiste"][lab] = dict(name=nm, kollisionen=int(z["koll"]), knapp=int(z["knapp"]), lagen=int(z["lagen"]), L_max=float(z["L_max"]), hub=float(z["hub"]), luft={a: float(b) for a, b in z["luft"].items()})
src = open("/home/user/fwstudie/code/bild22.py").read().split("zeichne(\"W\"")[0]
ns = {"__name__": "bild"}; sys.argv = ["bild22.py", d3]; exec(compile(src, "bild22", "exec"), ns)
for lab, (nm, Af, dA) in LV.items():
    x = R["leiste"][lab]; ns["zeichne"](lab, Af, "Variante %s: %s – %d Kollisionen in %d Lagen, Arme min. %.0f mm" % (lab, nm, x["kollisionen"], x["lagen"], x["luft"]["arme"]), "%s_%s.png" % (lab, ["mitte", "dockreihe", "wand"]["ABC".index(lab)]))
json.dump(R, open(os.path.join(OUT, "filamentweg_varianten_ergebnis.json"), "w"), indent=1, ensure_ascii=False, default=float)
print(json.dumps({k: {a: {c: d for c, d in b.items() if c != "luft"} if isinstance(b, dict) else b for a, b in v.items()} for k, v in R.items()}, indent=0, ensure_ascii=False, default=float)[:2500])
