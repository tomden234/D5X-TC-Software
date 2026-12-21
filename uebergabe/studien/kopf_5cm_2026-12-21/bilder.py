import sys, math, json
sys.path.insert(0, "/home/user/fwstudie/code")
import numpy as np, geo as G
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
ZMAX=1266.0
def seite(ax, hj, p, titel):
    G.H_J = hj; q = G.ik(p)
    ax.axhspan(ZMAX, 1400, color="#f3d5d5"); ax.axhline(ZMAX, color="#b00", lw=1); ax.text(-480, ZMAX+12, "Wagen oben 1266", color="#b00", fontsize=8)
    ax.axhline(1345, color="#555", lw=1, ls="--"); ax.text(-480, 1352, "Decke frei 1345", fontsize=8, color="#555")
    ax.add_patch(plt.Rectangle((-210, 0), 420, 500, fill=False, ec="#2a7", lw=1, ls=":")); ax.text(-205, 505, "Bauraum Ø420 × 500", fontsize=8, color="#2a7")
    ax.plot([-220, 220], [0, 0], color="#a77", lw=4)
    for h, c in q["arms"]: ax.plot([h[0], c[0]], [h[2], c[2]], color="#246", lw=1.2)
    hc = np.asarray(p) + np.array([0, G.CX, hj])
    ax.add_patch(plt.Rectangle((p[0]-45, p[2]+15), 90, hj-15+25, color="#888", alpha=.5)); ax.plot([p[0]], [p[2]], "v", color="k")
    zc = max(q["zc"].values()); ax.set_title("%s\nGelenkebene %d mm über Düse · höchster Wagen %.0f mm" % (titel, hj, zc), fontsize=9, color="#b00" if zc > ZMAX else "k")
    ax.set_xlim(-500, 500); ax.set_ylim(-30, 1400); ax.set_aspect("equal"); ax.tick_params(labelsize=7)
for name, p in (("druck_oben", (210.0, 0.0, 500.0)), ("dock_T0", (-189.0, -281.5, 520.0))):
    f, A = plt.subplots(1, 2, figsize=(10, 7))
    for ax, hj, t in zip(A, (191, 241), ("heute", "Kopf 5 cm höher")):
        seite(ax, hj, p, ("Druck z 500 am Rand" if name == "druck_oben" else "Werkzeug T0 im Dock z 520") + " – " + t)
    f.tight_layout(); f.savefig("kopf5_%s.png" % name, dpi=110); plt.close(f)
r = json.load(open("kopf5_ergebnis.json"))
f, ax = plt.subplots(figsize=(6, 3.6)); rr = [0, 105, 157.5, 210]
for h, c in (("191", "#246"), ("241", "#c60")): ax.plot(rr, [r[h]["zmax_print"][str(x)] for x in rr], "o-", color=c, label="Gelenkebene %s mm" % h)
ax.axhline(500, color="#2a7", ls=":"); ax.text(2, 503, "Soll 500", color="#2a7", fontsize=8)
ax.set_xlabel("Abstand von der Bettmitte mm"); ax.set_ylabel("höchste druckbare z mm"); ax.legend(fontsize=8); ax.set_title("Bauhöhe bei Wagenhub bis 1266", fontsize=9)
f.tight_layout(); f.savefig("kopf5_bauhoehe.png", dpi=110)
