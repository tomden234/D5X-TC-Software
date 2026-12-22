import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

V = json.load(open("abbruch_klipper_vorher.json"))
N = json.load(open("abbruch_klipper_nachher.json"))
lab = [
    "Abbruch während\nDüse heizt (M109)",
    "Abbruch während\nBett heizt (M190)",
]
v = [r["bis_abgebrochen_s"] for r in V]
n = [r["bis_abgebrochen_s"] for r in N]
i = np.arange(2)
fig, a = plt.subplots(figsize=(13, 7.5))
a.bar(i - 0.2, v, 0.4, color="#c0392b", label="vorher")
a.bar(i + 0.2, n, 0.4, color="#008334", label="nachher")
for k in range(2):
    a.text(i[k] - 0.2, v[k] + 2, f"{v[k]:.0f} s", ha="center", fontsize=15)
    a.text(i[k] + 0.2, n[k] + 2, f"{n[k]:.2f} s", ha="center", fontsize=15)
a.axhline(2, color="gray", ls=":")
a.text(1.42, 4, "Ziel 2 s", color="gray", fontsize=12)
a.set_xticks(i, lab, fontsize=14)
a.set_ylabel("Abbruch bis Druck beendet (s)", fontsize=13)
a.legend(fontsize=13)
a.grid(axis="y", alpha=0.3)
a.set_title(
    "Stopp aus Slicer/Mainsail (Moonraker) in der Vorbereitung, Klipper-Simulation (Cloud)\n"
    "vorher: wartete hinter dem laufenden Heiz-Befehl (Antwort > 120 s), nachher: Sofort-Stopp",
    fontsize=14,
)
fig.tight_layout()
fig.savefig("abbruch_vorher_nachher.png", dpi=110)
