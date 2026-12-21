import json, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image
R = json.load(open("vergleich.json"))
fig = plt.figure(figsize=(16, 11)); gs = fig.add_gridspec(2, 2, height_ratios=[0.55, 1])
for c, (n, t) in enumerate((("vorher_klipper_temps.png", "vorher: „Bett außen – / –“ (Klipper hat keine zweite Bettzone)"),
                            ("nachher_klipper_temps.png", "nachher: nur Werte mit Quelle, Bett = Klippers heater_bed"))):
    a = fig.add_subplot(gs[0, c]); a.imshow(Image.open(n)); a.axis("off"); a.set_title(t, fontsize=13)
a = fig.add_subplot(gs[1, :]); t = [r["t"] for r in R]
for n, col, lab in (("extruder", "#c0392b", "Düse T0"), ("heater_bed", "#2c7fb8", "Bett"), ("heater_generic chamber", "#7f7f7f", "Kammer")):
    a.plot(t, [r["klipper"][n]["ist"] for r in R], color=col, lw=4, alpha=.35, label=f"{lab} Klipper Ist")
    a.plot(t, [next(h["temperature"] for h in r["twin"] if h["name"] == n) for r in R], color=col, lw=1.5, ls="--", label=f"{lab} Twin-Anzeige")
    a.plot(t, [r["klipper"][n]["soll"] for r in R], color=col, lw=1, ls=":", label=f"{lab} Soll (Klipper = Slicer)")
a.set_xlabel("Zeit ab Druckstart (s)", fontsize=12); a.set_ylabel("°C", fontsize=12); a.grid(alpha=.3); a.legend(ncol=3, fontsize=10)
a.set_title("Twin-Anzeige gegen Klipper, 192 Proben im Sekundentakt: größte Abweichung Düse 0,75 °C, Bett 0,09 °C, Kammer 0,01 °C; Soll 0 Abweichung", fontsize=13)
fig.suptitle("Temperaturen im Twin: Abgleich mit Klipper und Slicer (Cloud-Simulation, Benchy 3 Lagen)", fontsize=16)
fig.tight_layout(); fig.savefig("twin_temperaturen.png", dpi=110)
