"""Bild zu den drei Abbrüchen: python bild.py -> weiterdrucken_vorher_nachher.png (nimmt fuellung, wechsel, rand)."""

import json
import pathlib

import auswertung as A
import matplotlib
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Rectangle  # noqa: E402

INK, GREY, GRID, FLAECHE = "#191919", "#666666", "#e7e7e7", "#ffffff"
VOR, NACH, HALT = "#257de0", "#f47230", "#191919"
FAELLE = [
    ("fuellung", "Abbruch 1: mitten in der Füllung"),
    ("wechsel", "Abbruch 2: beim Werkzeugwechsel"),
    ("rand", "Abbruch 3: in der Außenwand"),
]
HIER = pathlib.Path(__file__).parent
WERTE = {e["fall"]: e for e in json.loads((HIER / "ergebnis.json").read_text())}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "text.color": INK, "axes.labelcolor": GREY,
                     "xtick.color": GREY, "ytick.color": GREY, "axes.edgecolor": GRID, "axes.facecolor": FLAECHE,
                     "figure.facecolor": FLAECHE})  # fmt: skip


def stuecke(w, z0, z1):
    """Der Weg in einem Höhenband; außerhalb Lücken statt Verbindungslinien."""
    xy = w[:, 1:3].copy()
    xy[(w[:, 3] < z0) | (w[:, 3] > z1)] = np.nan
    return xy


fig, axs = plt.subplots(
    3, 3, figsize=(15, 13.2), gridspec_kw={"height_ratios": [1, 1, 0.95]}
)
for k, (fall, titel) in enumerate(FAELLE):
    d = json.loads((A.BASE_OUT / (fall + ".json")).read_text())
    erg = WERTE[fall]
    vor, nach = A.heads(d["weg_vor"]), A.heads(d["weg_nach"])
    vor = vor[vor[:, 0] <= d["wall_tot"] + 0.05]
    p, halt = d["gefragt"]["d5x_resume"]["pending"], np.array(d["halt"])
    punkt = d["nachher"]["d5x_resume"]["letztes"]["punkt"]
    top, n = p["teil_hoch"], p["schicht"]
    off = min(punkt[2], top) - p["hoehe"]
    z = 0.2 * n + off
    im_teil = halt[2] < top + 1
    # erst ab dem Ende der Schicht darunter, sonst zählen deren Leerfahrten mit
    vor = vor[np.where(np.abs(vor[:, 3] - z + 0.2) < 0.09)[0][-1] :]
    for zeile in (0, 1):
        ax = axs[zeile, k]
        ax.add_patch(
            Rectangle((-20, -10), 60, 40, fc="none", ec=GRID, lw=6, zorder=0)
        )
        a = stuecke(vor, z - 0.09, z + 0.09)
        ax.plot(a[:, 0], a[:, 1], color=VOR, lw=1.6)
        if zeile:
            low = np.where((nach[:, 3] < z + 0.09) & (nach[:, 3] > z - 0.09) & (nach[:, 1] > -21) & (nach[:, 2] > -11))[0]  # fmt: skip
            b = stuecke(nach[low[0] :], z - 0.09, z + 0.09)
            ax.plot(b[:, 0], b[:, 1], color=NACH, lw=1.6, zorder=1)
        if im_teil:
            ax.plot(*halt[:2], "o", ms=9, color=HALT, mec=FLAECHE, mew=2)
        elif not zeile:
            ax.text(10, 10, "Schicht 7 noch nicht begonnen,\nder Kopf stand im Dock (z = 520 mm)",
                    ha="center", va="center", color=GREY)  # fmt: skip
        ax.set_xlim(-23, 43)
        ax.set_ylim(-13, 33)
        ax.set_aspect("equal")
        if not zeile:
            ax.set_title(
                "%s\nSchicht %d von 12, Werkzeug T%d"
                % (titel, n, erg["werkzeug_vor"]),
                loc="left",
                fontsize=12,
                color=INK,
            )
            ax.set_xlabel("Vorher: Hier war der Druck verloren.")
        else:
            wo = erg["bahn_max_mm"]
            ax.set_xlabel(
                "Nachher: Schicht %d, T%d, höchstens %s mm neben der Bahn"
                % (
                    erg["schicht_nach"],
                    erg["werkzeug_nach"],
                    ("%.2f" % wo).replace(".", ","),
                )  # fmt: skip
            )
    ax = axs[2, k]
    ax.add_patch(Rectangle((-20, 0), 60, top, fc="#c2c2c2", ec="none"))
    t = nach[:, 0]
    low = np.where((nach[:, 3] < top + 0.25) & (nach[:, 1] > -21) & (nach[:, 1] < 41) & (nach[:, 2] > -11) & (nach[:, 2] < 31)
                   & (np.arange(len(t)) > np.argmax(nach[:, 3] > max(top, halt[2]) + 20)))[0]  # fmt: skip
    r = nach[: low[0] + 1]
    ax.plot(r[:, 1], r[:, 3], color=NACH, lw=1.6)
    ax.plot(halt[0], halt[2], "o", ms=9, color=HALT, mec=FLAECHE, mew=2)
    ax.set_xlim(-160, 60)
    ax.set_ylim(-6, 32)
    ax.set_xlabel("x in mm (Seitenansicht, nur die unteren 32 mm)")
axs[0, 0].set_ylabel("Draufsicht, y in mm")
axs[1, 0].set_ylabel("Draufsicht, y in mm")
axs[2, 0].set_ylabel("Weg vom Halt bis zum Weiterdrucken, z in mm")
for ax in axs.flat:
    for s in ax.spines.values():
        s.set_visible(False)
    ax.grid(color=GRID, lw=0.5)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
h = [
    plt.Line2D([], [], color=VOR, lw=2, label="gefahren vor dem Stromausfall"),
    plt.Line2D([], [], color=NACH, lw=2, label="gefahren nach dem Neustart"),
    plt.Line2D([], [], color=HALT, marker="o", ls="", ms=8, label="Halteort des Kopfes"),
    Rectangle((0, 0), 1, 1, fc="#c2c2c2", label="schon gedrucktes Teil"),
]  # fmt: skip
fig.suptitle(
    "Druck nach Stromausfall fortsetzen (simuliert, nicht am Drucker)",
    x=0.05, y=0.985, ha="left", fontsize=16, fontweight="bold",
)  # fmt: skip
fig.legend(handles=h, loc="upper left", bbox_to_anchor=(0.045, 0.965), ncol=4, frameon=False, fontsize=11)  # fmt: skip
fig.tight_layout(rect=(0.03, 0.01, 0.99, 0.935), h_pad=2)
fig.savefig(
    HIER / "weiterdrucken_vorher_nachher.png",
    dpi=100,
)
