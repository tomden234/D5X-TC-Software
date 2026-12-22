"""Diagramm Duese M109 S220 in der Cloud-Sim: vorher (Zeitraffer 5x auf ganzer Strecke) gegen nachher (neues Modell)."""

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

v = json.load(open("vorher_5x.json"))
n5 = json.load(open("m109_neu5.json"))
n20 = json.load(open("m109_neu20.json"))
alt = json.load(open("m109_alt.json"))
fig, ax = plt.subplots(figsize=(12, 6.5), dpi=150)
ax.plot(
    [r[0] for r in v],
    [r[1] for r in v],
    color="#c0392b",
    lw=2,
    label="vorher, Zeitraffer 5x: schwingt 215,7–223,9 °C, M109 nie fertig (Messung startete bei 192 °C)",
)
ax.plot(
    [r[0] for r in alt["rows"]],
    [r[1] for r in alt["rows"]],
    color="#7f8c8d",
    lw=1.6,
    label="vorher, Twin-Stufenregler 20/6/2: M109 nach 100 s, max 224,0 °C",
)
ax.plot(
    [r[0] for r in n5["rows"]],
    [r[1] for r in n5["rows"]],
    color="#008334",
    lw=2.6,
    label="nachher, 5x: M109 nach 31 s, max 220,3 °C",
)
ax.plot(
    [r[0] for r in n20["rows"]],
    [r[1] for r in n20["rows"]],
    color="#2e86c1",
    lw=1.6,
    ls="--",
    label="nachher, 20x: M109 nach 88 s, max 222,0 °C",
)
ax.axhspan(219, 221, color="#008334", alpha=0.08)
ax.axhline(220, color="k", lw=0.6)
ax.axvline(108.1, color="k", lw=1, ls=":")
ax.text(109.5, 140, "Echtzeit 1x:\nM109 nach 108 s", fontsize=10)
ax.set_xlim(0, 150)
ax.set_ylim(20, 232)
ax.set_xlabel("Zeit ab M104 S220 [s]")
ax.set_ylabel("Düse [°C]")
ax.set_title(
    "Sim-Heizmodell, Düse auf 220 °C (nur Simulation, echte PID-Werte unverändert)"
)
ax.legend(loc="lower right", fontsize=10)
ax.grid(alpha=0.3)
ins = ax.inset_axes([0.42, 0.42, 0.3, 0.28])
for d, c in ((v, "#c0392b"), (n5["rows"], "#008334")):
    ins.plot([r[0] for r in d], [r[1] for r in d], color=c, lw=1.5)
ins.set_xlim(20, 150)
ins.set_ylim(214, 226)
ins.axhline(220, color="k", lw=0.5)
ins.set_title("Ausschnitt 214–226 °C", fontsize=9)
ins.grid(alpha=0.3)
fig.tight_layout()
fig.savefig("heizmodell_vorher_nachher.png")
