"""Bild für den Pull Request: python bild.py (braucht muster.json und matplotlib)"""

import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HIER = Path(__file__).resolve().parent
TINTE, GRAU, FLAECHE = "#0b0b0b", "#52514e", "#fcfcfb"
HOCH, TIEF, NULL = "#2a78d6", "#e34948", "#f0efec"  # höher, tiefer, Mitte
WINKEL = (210, 330, 90)


def main():
    form = json.loads((HIER / "muster.json").read_text("utf-8"))["v24 Form B"]
    plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": TINTE})
    fig, achsen = plt.subplots(1, 3, figsize=(11, 4.9), facecolor=FLAECHE)
    fig.text(0.03, 0.93, "Jeder Turm hinterlässt sein eigenes Muster", fontsize=15, weight="bold")  # fmt: skip
    fig.text(
        0.03,
        0.875,
        "v24, Blick von oben. Höhe der Düse gegen die Bettmitte in mm, wenn ein Endschalter 0,2 mm zu hoch sitzt (gerechnet)",
        fontsize=10,
        color=GRAU,
    )
    for n, ax in enumerate(achsen):
        ax.set_aspect("equal")
        ax.axis("off")
        ax.set_xlim(-262, 262)
        ax.set_ylim(-215, 290)
        ax.add_patch(plt.Circle((0, 0), 200, fc="white", ec="#c3c2b7", lw=1))
        werte = form["Endschalter %s 0,2 mm" % "ABC"[n]]["gegen_die_mitte"]
        for k, w in enumerate(WINKEL):
            c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
            hoch = werte[k] > 0
            ax.add_patch(
                plt.Circle(
                    (118 * c, 118 * s), 46, fc=HOCH if hoch else TIEF, ec="none"
                )
            )
            ax.text(118 * c, 118 * s, ("%+.2f" % werte[k]).replace(".", ",").replace("-", "−"),
                    color="white", ha="center", va="center", fontsize=11, weight="bold")  # fmt: skip
            schuld = k == n
            ax.text(
                232 * c,
                232 * s + (8 if k == 2 else -22),
                "ABC"[k],
                ha="center",
                va="center",
                fontsize=15 if schuld else 11,
                weight="bold" if schuld else "normal",
                color=TINTE if schuld else GRAU,
            )
        ax.add_patch(plt.Circle((0, 0), 26, fc=NULL, ec="#c3c2b7", lw=1))
        ax.text(0, 0, "0", ha="center", va="center", fontsize=11, color=GRAU)
        ax.set_title("Turm %s verrutscht" % "ABC"[n], fontsize=12, color=TINTE, y=-0.08)  # fmt: skip
    fig.legend(
        handles=[
            plt.Line2D([], [], marker="o", ls="", ms=9, color=HOCH, label="Düse zu hoch"),
            plt.Line2D([], [], marker="o", ls="", ms=9, color=TIEF, label="Düse zu tief"),
        ],
        loc="upper right", bbox_to_anchor=(0.985, 0.985), ncol=2, frameon=False, fontsize=10,
    )  # fmt: skip
    fig.subplots_adjust(left=0.02, right=0.98, top=0.85, bottom=0.08, wspace=0.05)  # fmt: skip
    fig.savefig(HIER / "muster_v24.png", dpi=130, facecolor=FLAECHE)


if __name__ == "__main__":
    main()
