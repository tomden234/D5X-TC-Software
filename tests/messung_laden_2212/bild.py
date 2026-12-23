"""Vergleichsbild aus vorher.json und nachher.json: python bild.py"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

D = Path(__file__).parent
a, b = (json.loads((D / f"{n}.json").read_text(encoding="utf-8")) for n in ("vorher", "nachher"))
OLD, NEW, INK, SOFT = "#8a8984", "#2a78d6", "#1f1e1c", "#5f5e5a"
plt.rcParams.update({"font.family": "DejaVu Sans", "text.color": INK, "axes.labelcolor": SOFT, "xtick.color": SOFT, "ytick.color": INK})
fig, ax = plt.subplots(1, 2, figsize=(12, 4.6), gridspec_kw={"width_ratios": [3, 2]})
for x, title, rows, unit in (
        (ax[0], "Zeit ab dem Hochladen (s)", (("hochladen_s", "Datei angenommen"), ("bis_ablauf_s", "Wiedergabe startet"), ("bis_pruefung_s", "Prüfung fertig")), "s"),
        (ax[1], "Spitzenspeicher des Twin (GB)", (("spitze_mb", "ganzer Ablauf"),), "GB")):
    for i, (k, name) in enumerate(rows):
        for d, col, o in ((a, OLD, -.19), (b, NEW, .19)):
            v = d[k] / (1000 if unit == "GB" else 1)
            x.barh(i + o, v, .34, color=col)
            x.text(v, i + o, f"  {v:.1f} {unit}".replace(".", ","), va="center", fontsize=11)
    x.set_yticks(range(len(rows)), [n for _, n in rows], fontsize=11)
    x.invert_yaxis()
    x.set_title(title, loc="left", fontsize=12)
    x.set_xlim(0, max(a[k] for k, _ in rows) / (1000 if unit == "GB" else 1) * 1.2)
    x.spines[["top", "right", "bottom"]].set_visible(False)
    x.set_xticks([])
ax[1].set_ylim(.9, -.9)
fig.legend([plt.Rectangle((0, 0), 1, 1, color=c) for c in (OLD, NEW)], ["vorher", "nachher"], loc="upper right", ncols=2, frameon=False, fontsize=11)
fig.suptitle("Große Datei im Twin laden: 212 MB, 8,0 Mio. Zeilen, 2717 Werkzeugwechsel", x=.01, ha="left", fontsize=14)
fig.text(.01, .02, "Erzeugte Testdatei, gemessen in der Cloud (4 Kerne), je ein Lauf über den Server. Ergebnis alt und neu bitgenau gleich.", color=SOFT, fontsize=10)
fig.tight_layout(rect=(0, .05, 1, .97))
fig.savefig(D / "vorher_nachher.png", dpi=110, facecolor="white")
