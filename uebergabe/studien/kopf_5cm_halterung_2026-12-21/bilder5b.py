"""Bilder zur Studie Kopf 5 cm hoeher in der Halterung (kopf5b.py muss vorher gelaufen sein)."""
import sys, os, json, math
import numpy as np
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle, Polygon
sys.argv = [sys.argv[0], sys.argv[1] if len(sys.argv) > 1 else "out"]; OUT = sys.argv[1]
import kopf5b as K
R = json.load(open(os.path.join(OUT, "kopf5b_ergebnis.json")))
# 1 Draufsicht
fig, ax = plt.subplots(figsize=(7, 7))
for T in K.TEILE: ax.add_patch(Polygon(T, closed=True, fc="#ddd", ec="#888"))
ax.add_patch(Rectangle((K.KOPF["x"][0], K.KOPF["y"][0]), K.KOPF["x"][1] - K.KOPF["x"][0], K.KOPF["y"][1] - K.KOPF["y"][0], fc="#5E606755", ec="#333", lw=1.5))
ax.text(0, 50, "INDX-Kopf\n(Umriss)", ha="center", fontsize=9)
for j, l in zip(K.J, R["Kopf 50 hoeher (141)"]["kopf_platte"]["luft_gabelfuss_kopf"]):
    ax.add_patch(Circle(j, K.R_FUSS, fc="#cc660030", ec="#c60")); ax.plot(*j, "o", color="#c60")
    ax.text(j[0], j[1] - 22 if j[1] < 0 else j[1] + 17, "%.1f mm" % l, ha="center", fontsize=8, color="#a40")
ax.plot(0, 0, "k+", ms=12); ax.text(3, -8, "Düse", fontsize=8)
for dx in (-42, 42): ax.add_patch(Rectangle((dx - 10, -15), 20, 20.5, fc="#b8bcc2", ec="#555")); ax.text(dx, -24, "Nachbar\nim Dock", ha="center", va="top", fontsize=7)
ax.set_aspect("equal"); ax.set_xlim(-110, 110); ax.set_ylim(-70, 120); ax.set_xlabel("x [mm]"); ax.set_ylabel("y [mm] (unten = Docks/Tür)")
ax.set_title("Draufsicht Gelenkplatte (grau) und INDX-Kopf. Zahlen: Luft Gabelfuß (R 14) zum Kopfumriss.\nReicht der Kopf in die Platte (ab etwa 17 mm höher), stehen die vorderen Gabelfüße 0,1 mm daneben.", fontsize=9)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "k1_draufsicht_platte.png"), dpi=120); plt.close(fig)
# 2 Seitenansicht beim Andocken (x-z, Blick von der Tuer), heute und +50
fig, axs = plt.subplots(1, 2, figsize=(12, 5.5), sharey=True)
for ax, (name, H) in zip(axs, K.FALL.items()):
    d = 191.0 - H
    for dx in (-42, 0, 42):
        ax.add_patch(Rectangle((dx - 10, 0), 20, 106, fc="#b8bcc2" if dx else "#9aa0a8", ec="#555")); ax.plot([dx, dx], [106, 199.5], color="#d60", lw=3)
    ax.add_patch(Rectangle((K.KOPF["x"][0], K.KOPF["z"][0]), 74.4, K.KOPF["z"][1] - K.KOPF["z"][0], fc="#5E606755", ec="#333")); ax.text(0, K.KOPF["z"][1] - 14, "INDX-Kopf", ha="center", fontsize=8)
    ax.add_patch(Rectangle((-77, H - 21), 154, 7, fc="#bbbbbb", ec="none")); ax.add_patch(Rectangle((-37, H - 21), 74, 7, fc="#1E1E1E"))
    ax.text(80, H - 18, "Gelenkplatte\nschwarz: Dockseite ±37\ngrau: hinten ±77", fontsize=7, va="center")
    ax.axhline(H, color="#888", ls=":"); ax.text(-118, H + 3, "Gelenkebene %d" % H, fontsize=8)
    for s_ in (-1, 1): ax.plot([s_ * 40, s_ * 150], [H, H + 260], color="#1E1E1E", lw=4)
    ax.set_title("%s: Platte %d–%d mm über der Düse" % ("heute" if d == 0 else "Kopf 50 mm höher", H - 21, H - 14), fontsize=10)
    ax.set_aspect("equal"); ax.set_xlim(-120, 120); ax.set_ylim(-10, 330); ax.set_xlabel("x [mm] (Werkzeug im Dock, Nachbarn bei ±42)")
axs[0].set_ylabel("Höhe über der Düse [mm]")
fig.suptitle("Beim Andocken: Werkzeug, Nachbarwerkzeuge mit Schlauchstummel (orange), Kopf (grau, vereinfacht), Gelenkplatte (schwarz)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "k2_andocken_seite.png"), dpi=120); plt.close(fig)
# 3 Verlauf ueber die Anhebung
A = R["anhebung"]; mm = [a["mm"] for a in A]
fig, axs = plt.subplots(1, 3, figsize=(13, 4))
axs[0].plot(mm, [a["arme_kopf"] for a in A], "o-", color="#c33", label="Arm – Kopf (Quader)"); axs[0].plot(mm, [a["andocken_fein"] for a in A], "s-", color="#36c", label="Platte – Nachbarwerkzeug")
axs[0].plot(mm, [a["kopf_unter_platte"] for a in A], "^-", color="#666", label="Kopf-Oberkante unter Platte"); axs[0].axhline(0, color="k", lw=.8); axs[0].axhline(5, color="#c33", ls=":", lw=.8)
axs[0].set_ylim(-30, 40); axs[0].set_title("kleinste Luft [mm]", fontsize=9); axs[0].legend(fontsize=7)
axs[1].plot(mm, [a["r_max_bei_z0"] for a in A], "o-", color="#2a6"); axs[1].axhline(210, color="k", ls=":"); axs[1].axhline(200, color="#c60", ls=":")
axs[1].text(1, 211, "Bettrand R 210", fontsize=7); axs[1].text(1, 201, "Zeichengrenze R 200", fontsize=7, color="#c60"); axs[1].set_title("größter Radius auf z 0 (Wagen ≥ 455 mm)", fontsize=9)
axs[2].plot(mm, [a["z_max_rand"] for a in A], "o-", color="#a4c"); axs[2].set_title("größte Druckhöhe am Rand [mm]", fontsize=9)
for ax in axs: ax.set_xlabel("Kopf höher in der Halterung [mm]"); ax.axvline(15, color="#c60", lw=1, alpha=.5)
fig.suptitle("Was sich ändert, wenn der INDX-Kopf in seiner Halterung höher sitzt (orange Linie: 15 mm, ohne Plattenumbau)", fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, "k3_verlauf.png"), dpi=120); plt.close(fig)
print("ok")
