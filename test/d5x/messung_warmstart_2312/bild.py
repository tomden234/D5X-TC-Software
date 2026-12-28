"""warmstart.png aus ergebnis.json (Fall mit vollem Wärmeweg)."""

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

HIER = Path(__file__).resolve().parent
r = json.loads((HIER / "ergebnis.json").read_text())["asa_voller_waermeweg"]
h = r["warmstart"]["hoehen"]
t = [a for a, _ in h]
z = [h[0][1] - b for _, b in h]  # wie weit die Düse gestiegen ist
INK, GRAU, LINIE = "#191919", "#666666", "#e7e7e7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 11})
fig, ax = plt.subplots(figsize=(8, 4.4), dpi=130)
ax.plot(t, z, color="#257de0", lw=2, marker="o", ms=6, mec="white", mew=1.2)
ax.set_ylim(-0.05, 0.41)
ax.set_xlim(-2, 90)
ax.set_xlabel("Minuten, seit Kammer (50 °C) und Bett warm sind", color=GRAU)
ax.set_ylabel("Düse gestiegen, mm", color=GRAU)
ax.grid(axis="y", color=LINIE, lw=0.8)
ax.set_axisbelow(True)
for s in ax.spines.values():
    s.set_visible(False)
ax.tick_params(colors=GRAU, length=0)
ax.yaxis.set_major_formatter(lambda v, _: ("%.2f" % v).replace(".", ","))
pfeil = {"arrowstyle": "-", "color": GRAU, "lw": 0.8}
ax.annotate("Bisher: Druck beginnt hier", (t[0], z[0]), (14, 0.005), color=INK, arrowprops=pfeil)  # fmt: skip
ax.annotate("Jetzt: Druck beginnt hier,\nin 15 min nur noch 0,02 mm", (t[-1], z[-1]), (56, 0.22), color=INK, arrowprops=pfeil)  # fmt: skip
ax.set_title("Erst warm werden, dann messen (Simulation, Wärmeweg gerechnet)", loc="left", color=INK, fontsize=12)  # fmt: skip
fig.tight_layout()
fig.savefig(HIER / "warmstart.png")
