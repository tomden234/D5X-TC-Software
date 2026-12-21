"""Zeichnungen zur Studie fw22 (Seitenansicht, Vorderansicht, Speicher-Schema). python bild22.py <ausgabeordner>"""
import sys, math, json
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, FancyArrowPatch
import geo as G, fw22 as S
out = sys.argv[1]
POSEN = [("Mitte unten", (0, 0, 0)), ("vorn unten", (0, -210, 0)), ("hinten unten", (0, 210, 0)), ("links unten", (-210, 0, 0)), ("rechts unten", (210, 0, 0)),
         ("Mitte z 500", (0, 0, 500)), ("hinten z 500", (0, 210, 500)), ("vorn z 500", (0, -210, 500))]
FARBE = plt.cm.tab10(np.linspace(0, 1, 10))
def rahmen(ax, i, j):
    lab = "xyz"
    if (i, j) == (1, 2):
        ax.plot([-393.5, -393.5], [849, 1016], color="#888", lw=3); ax.text(-398, 930, "Tür oben", rotation=90, ha="right", va="center", fontsize=7)
        ax.plot([-262.5, -262.5], [1100, 1345], color="#555", lw=3); ax.text(-268, 1220, "Nischenwand (ACE dahinter)", rotation=90, ha="right", va="center", fontsize=7)
        ax.add_patch(Rectangle((-385.5, 550), 40, 40, fc="#bbb", ec="#555")); ax.add_patch(Rectangle((-301.5, 520), 30, 114, fc="#ddd", ec="#555"))
        ax.text(-287, 500, "Dockreihe", ha="center", va="top", fontsize=7)
    else:
        for k in range(10):
            if k == 4: continue
            ax.add_patch(Rectangle((S.xk(k) - 10, 520), 20, 114, fc="#ddd", ec="#555")); ax.text(S.xk(k), 505, "T%d" % k, ha="center", va="top", fontsize=6)
    ax.plot([-330, 330], [1345, 1345], color="#555", lw=3); ax.text(0, 1352, "Decke (frei bis z 1345)", ha="center", fontsize=7)
    ax.plot([-220, 220], [0, 0], color="#a67", lw=4); ax.text(0, -22, "Bett Ø 440", ha="center", va="top", fontsize=7)
    ax.set_xlabel(lab[i] + " [mm]" + ("   (Tür links, hinten rechts)" if i == 1 else "")); ax.set_ylabel("z [mm]"); ax.set_aspect("equal"); ax.grid(alpha=.25)
    ax.set_xlim(-430, 340); ax.set_ylim(-60, 1400)
def zeichne(var, Af, titel, datei, T=1):
    fig, axs = plt.subplots(1, 2, figsize=(13, 9))
    for ax, (i, j) in zip(axs, ((1, 2), (0, 2))):
        rahmen(ax, i, j)
        for k in S.FED:                                                    # geparkte Schlaeuche: straff vom Austritt zum Dock
            X = S.schlauch(Af(k), np.array([S.xk(k), G.Y_ROW, G.Z_TIP]) + S.ST, 3.0, 20)[0]
            ax.plot(X[:, i], X[:, j], color="#999", lw=1.2, zorder=2)
            ax.plot(*Af(k)[[i, j]], "v", color="k", ms=4)
        for n, (nm, p) in enumerate(POSEN):
            p = np.array(p, float); X = S.schlauch(Af(T), p + S.ST, 3.0, 30)[0]
            ax.plot(X[:, i], X[:, j], color=FARBE[n], lw=1.8, label=nm if ax is axs[0] else None, zorder=3)
            ax.add_patch(Rectangle((p[i] - (30 if i == 1 else 45), p[j]), (90 if i == 1 else 90), 200, fc="none", ec=FARBE[n], lw=.8))
            q = G.ik(p)
            for h, c in q["arms"]: ax.plot([h[i], c[i]], [h[j], c[j]], color=FARBE[n], lw=.5, alpha=.35)
        ax.set_title(("Seitenansicht (y-z)" if i == 1 else "Vorderansicht (x-z)"), fontsize=10)
    axs[0].legend(title="Schlauch T%d, Kopf bei" % T, fontsize=7, title_fontsize=8, loc="lower right")
    fig.suptitle(titel + "\nGrau: Schläuche der geparkten Werkzeuge. Farbig: Schlauch von T%d in 8 Kopflagen, dünn die Arme, Kasten = Kopf. Zugkraft 3 N." % T, fontsize=10)
    fig.tight_layout(); fig.savefig(out + "/" + datei, dpi=110); plt.close(fig)
zeichne("W", S.A_wand, "Austritt W: Wandtüllen unter dem ACE-Fenster (z 1135)", "01_austritt_W_wand.png")
zeichne("Z", S.A_mitte, "Austritt Z (empfohlen): Deckenleiste vor der Nischenwand (y -210, z 1340)", "02_austritt_Z_decke.png")

# Speicher-Schema: Schlauchspeicher mit loser Rolle (Flaschenzug), Schlauchlaenge und Filamentweg bleiben gleich
fig, axs = plt.subplots(1, 2, figsize=(13, 4.6))
for ax, hub, txt in zip(axs, (0.0, 292.0), ("Werkzeug geparkt: Rolle hinten, 584 mm Schlauch im Speicher", "Kopf ganz unten: Rolle vorn, Schlauch ausgegeben")):
    xr = 520 - hub                                                         # Lage der losen Rolle
    ax.add_patch(Rectangle((-20, -75), 640, 150, fc="#f4f4f4", ec="#555")); ax.text(300, 82, "Speicherkassette außerhalb der Kammer, je Schlauch eine Bahn (8 Bahnen × 8 mm)", ha="center", fontsize=8)
    ax.add_patch(Circle((xr, 0), 50, fc="none", ec="#06c", lw=1.5)); ax.plot([xr], [0], "o", color="#06c")
    ax.plot([-20, xr], [50, 50], color="#d60", lw=3); ax.plot([xr, 40], [-50, -50], color="#d60", lw=3)
    th = np.linspace(-math.pi / 2, math.pi / 2, 30); ax.plot(xr + 50 * np.cos(th), 50 * np.sin(th), color="#d60", lw=3)
    ax.plot([40, 40, 10], [-50, -50, -110], color="#d60", lw=3); ax.text(-25, 56, "vom ACE (fest)", fontsize=8, ha="left", va="bottom")
    ax.annotate("Trompete R 50\nin der Decke", (40, -60), (110, -128), fontsize=8, arrowprops=dict(arrowstyle="->"))
    ax.plot([10, -60], [-110, -200], color="#d60", lw=3, ls="--"); ax.text(-60, -215, "zum Werkzeug (straff)", fontsize=8, ha="center")
    ax.add_patch(FancyArrowPatch((xr + 55, 0), (640, 0), arrowstyle="->", mutation_scale=14, color="#090")); ax.text(636, -14, "Rollfeder 2 × F (6 bis 10 N)", fontsize=8, ha="right", va="top", color="#090")
    ax.text(xr, 0, "lose Rolle\nR 50", fontsize=7, ha="center", va="center")
    ax.set_title(txt, fontsize=9); ax.set_xlim(-120, 680); ax.set_ylim(-235, 105); ax.set_aspect("equal"); ax.axis("off")
fig.suptitle("Idee C: Schlauchspeicher mit loser Rolle. Hub des Schlauchs 584 mm (+ 15 % Reserve = 670 mm), Weg der Rolle die Hälfte (292 bzw. 335 mm)", fontsize=10)
fig.tight_layout(); fig.savefig(out + "/03_speicher_schema.png", dpi=110); plt.close(fig)

# Laenge ueber dem Bauraum (Werkzeug T0 und T3, Austritt Z): Karte Hub ueber y und z in der Mittelebene x = 0
fig, axs = plt.subplots(1, 2, figsize=(12, 4.8))
for ax, T in zip(axs, (0, 3)):
    ys = np.linspace(-210, 210, 43); zs = np.linspace(0, 500, 51); A = S.A_mitte(T); Ld = np.linalg.norm(np.array([S.xk(T), G.Y_ROW, G.Z_TIP]) + S.ST - A)
    Z = np.array([[np.linalg.norm(np.array([0, y, z]) + S.ST - A) - Ld for y in ys] for z in zs])
    im = ax.contourf(ys, zs, Z, levels=12, cmap="viridis"); cs = ax.contour(ys, zs, Z, levels=[100, 200, 300, 400, 500], colors="w", linewidths=.7); ax.clabel(cs, fmt="%d", fontsize=7)
    fig.colorbar(im, ax=ax, label="ausgegebene Schlauchlänge gegenüber geparkt [mm]"); ax.set_xlabel("y der Düse [mm] (vorn links)"); ax.set_ylabel("z der Düse [mm]"); ax.set_title("T%d, Düse in der Ebene x = 0" % T, fontsize=9)
fig.suptitle("Austritt Z: wie viel Schlauch der Speicher ausgibt (0 = geparkt). Größter Wert im ganzen Bauraum: 584 mm", fontsize=10)
fig.tight_layout(); fig.savefig(out + "/04_ausgabe_ueber_bauraum.png", dpi=110); plt.close(fig)
