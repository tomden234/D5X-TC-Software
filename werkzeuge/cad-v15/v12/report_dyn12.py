"""D5X-TC v12 - Bericht zur Dynamikstudie (PDF, 2 Seiten A4 quer) aus v12/out/dyn12.json und mag12.json.   python3 -m v12.report_dyn12"""
import json, os
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
O = os.path.join(os.path.dirname(__file__), "out"); D = json.load(open(os.path.join(O, "dyn12.json"))); G = json.load(open(os.path.join(O, "mag12.json")))
INK, INK2, BLUE, GRID = "#191919", "#666666", "#257de0", "#e4e4e4"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "text.color": INK, "axes.edgecolor": GRID, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2})
def num(v): return f"{v:,.0f}".replace(",", ".")
import textwrap
def wr(t, w): return "\n".join(textwrap.wrap(t, w))
def page1(pdf):
    fig = plt.figure(figsize=(11.69, 8.27)); fig.text(0.05, 0.93, "D5X-TC v12 – Dynamikstudie: Geschwindigkeit, Motoren, Magnetgelenke", fontsize=15, weight="bold")
    fig.text(0.05, 0.895, "Starrkörpermodell über dem Rundbett Ø 420 (z 0 … 500), 48 V, Sicherheit 2 gegen Schrittverlust. Schätzwerte – Annahmen siehe unten.", color=INK2)
    g, n = D["gelenk_senkrecht"], D["gelenk_bedarf_N"]; e = D["eigenfrequenz_Hz"]
    txt = [("Bewegte Massen", f"Kopf {D['masse_kopf_kg']:.2f} kg (davon Gelenkplatte 0,55 kg und INDX-Träger 0,28 kg), je Wagen {D['masse_wagen_kg']:.2f} kg."),
           ("Übersetzung Wagen / Kopf", f"höchstens {D['uebersetzung']['mitte']:.2f} in der Bettmitte (r ≤ 105) und {D['uebersetzung']['ganz']:.2f} am Rand – der Wagen läuft also nie viel schneller als der Kopf."),
           ("Motoren", "Schon der NEMA 17 aus v12 reicht rechnerisch für über 800 mm/s bei 10.000 mm/s² auf dem ganzen Bett. Größere Motoren bringen nur mehr Kraftreserve."),
           ("Eigentliche Grenze 1: Riemen", f"Erste Eigenfrequenz nur aus der Riemendehnung: {e['min']:.0f} … {e['max']:.0f} Hz (GT2 9 mm, lange Riemen, schwerer Kopf). Für saubere Oberflächen sind damit nur etwa 600 … 1800 mm/s² sinnvoll."),
           ("Eigentliche Grenze 2: Magnetgelenke", f"Die Arme sind ungleich belastet: schon in Ruhe bis {g['zug_ruhe_max_N']:.0f} N Zug an einem Gelenk (Kopf senkrecht), bis {n['geneigt_a0']:.0f} N bei geneigtem Kopf. Der Ringmagnet 10 x 3 x 5 hält rechnerisch nur etwa {G['A  v12: Ring 10 x 3 x 5 hinter der Kugel, Spalt 0,25']:.0f} N."),
           ("Hotend", "INDX laut Bondtech 40 mm³/s: 0,4er-Düse bis etwa 440 mm/s, 0,6er-Düse bis etwa 200 mm/s.")]
    y = 0.86
    for h, t in txt: w = wr(t, 128); fig.text(0.05, y, h, weight="bold", va="top"); fig.text(0.27, y, w, va="top", linespacing=1.35); y -= 0.024 * (w.count("\n") + 1) + 0.012
    ax = fig.add_axes([0.05, 0.10, 0.9, 0.44]); ax.axis("off")
    rows = []; best = {}
    for r in D["motoren"]: best.setdefault(r["motor"], []).append(r)
    for m, rs in best.items():
        for r in rs:
            if r["a_max_ganz"] < 3000: continue
            rows.append([m.replace(" - Stand v12", "  (Stand v12)"), f"{r['zaehne']} Z ({r['zaehne'] * 2} mm/U)", num(r["v_wagen_eck"]), num(r["a_max_ganz"]), num(r["v_ganz_a3000"]) if r["v_ganz_a3000"] else "–", num(r["v_ganz_a10000"]) if r["v_ganz_a10000"] else "–", num(r["v_mitte_a10000"]) if r["v_mitte_a10000"] else "–"])
    tb = ax.table(cellText=rows, colLabels=["Motor", "Riemen-\nscheibe", "Wagen bei\nEckdrehzahl\nmm/s", "max. Beschl.\n(langsam)\nmm/s²", "Tempo bei\n3.000 mm/s²,\nganzes Bett", "Tempo bei\n10.000 mm/s²,\nganzes Bett", "Tempo bei\n10.000 mm/s²,\nBettmitte"], loc="upper left", cellLoc="right", colWidths=[0.40, 0.10, 0.10, 0.10, 0.10, 0.10, 0.10])
    tb.auto_set_font_size(False); tb.set_fontsize(8)
    for (i, j), c in tb.get_celld().items():
        c.set_edgecolor(GRID); c.set_height(0.115 if i == 0 else 0.062)
        if i == 0: c.set_facecolor("#f3f5f8"); c.set_text_props(weight="bold", color=INK)
        if j == 0: c.set_text_props(ha="left"); c._loc = "left"
    fig.text(0.05, 0.553, "Was die Motoren könnten (ohne Riemen- und Gelenkgrenze) – nur Kombinationen mit mindestens 3.000 mm/s² Reserve; Tempo in mm/s", weight="bold", fontsize=10)
    fig.text(0.05, 0.085, wr("Motormodell: nutzbares Moment 0,7 × Haltemoment bis zur Eckdrehzahl U / (2·L·I·200), darüber ∝ 1/n – oberhalb der doppelten Eckdrehzahl optimistisch. NEMA 23 ist 57 mm hoch; der Kopfraum hat 57 mm, "
             "also keine Luft: Kopfrahmen etwa 15 mm höher und neue Antriebsböcke nötig. Kraken: nach meinem Stand 4 Treiber bis 8 A und 4 bis 3 A – für sechs 2,8-A-Motoren am Datenblatt prüfen. "
             "Rotorträgheiten und die Induktivität des v12-Motors sind angenommen (siehe dyn12.py).", 190), color=INK2, fontsize=7.5, va="top", linespacing=1.4)
    pdf.savefig(fig); plt.close(fig)
def page2(pdf):
    fig = plt.figure(figsize=(11.69, 8.27)); n = D["gelenk_bedarf_N"]
    ax = fig.add_axes([0.43, 0.585, 0.52, 0.30]); keys = [k for k in G if k[:2] in ("A ", "B ", "C ", "D ", "F ", "G ", "H ")]; vals = [G[k] for k in keys]; lab = [k[3:].replace(" (0,1 abgehoben)", "").replace(" (Luft 0,1)", "") for k in keys]
    ax.barh(range(len(keys)), vals, height=0.5, color=BLUE); ax.set_yticks(range(len(keys))); ax.set_yticklabels(lab, color=INK); ax.invert_yaxis(); ax.set_xlim(0, 70)
    for i, v in enumerate(vals): ax.text(v + 0.8, i, f"{v:.0f} N", va="center", color=INK)
    for x, t, dy in ((n["senkrecht_a0"], "Ruhe,\nKopf senkrecht", 0), (n["geneigt_a0"], "Ruhe,\nKopf geneigt", 0), (n["geneigt_a5"], "5 m/s²,\ngeneigt", 0), (2 * n["geneigt_a5"], "5 m/s², geneigt,\nSicherheit 2", 0)):
        ax.axvline(x, color=INK2, lw=0.8, ls=(0, (4, 3))); ax.text(x, -0.75, f"{t}\n{x:.0f} N", ha="center", va="bottom", color=INK2, fontsize=7.5)
    ax.set_xlabel("Haftkraft in Achsrichtung (N), gerechnet"); ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    fig.text(0.05, 0.955, "Magnetgelenke: gerechnete Haftkraft je Bauform (Kugel 12,7) gegen den Bedarf am höchstbelasteten Gelenk", weight="bold", fontsize=11)
    fig.text(0.05, 0.515, wr("Rechnung: rotationssymmetrische Magnetostatik, N45SH (1,33 T), Stahl ohne Sättigung – die Prüfrechnung „Scheibe 10 x 5 auf Stahlplatte“ liegt rund 25 % über dem Katalogwert, reale Werte also eher niedriger. "
             "Topfsitz = Scheibenmagnet in einem Stahltopf, die Kugel liegt auf der Topfkante (magnetischer Rückschluss über die Kugel). Kein Magnet an dieser Kugel erreicht den Bedarf mit Sicherheit 2.", 190), color=INK2, fontsize=7.5, va="top", linespacing=1.4)
    ax = fig.add_axes([0.43, 0.155, 0.52, 0.24]); E = D["eigenfrequenz_varianten_Hz"]; ks = list(E)
    for i, k in enumerate(ks):
        a, b = E[k]; ax.plot([a, b], [i, i], color=BLUE, lw=6, solid_capstyle="round"); ax.text(b + 2.5, i, f"{a:.0f} … {b:.0f} Hz   →  etwa {num(round(2.9 * a * a, -2))} … {num(round(2.9 * b * b, -2))} mm/s²", va="center", color=INK)
    ax.set_yticks(range(len(ks))); ax.set_yticklabels(ks, color=INK); ax.invert_yaxis(); ax.set_xlim(0, 330); ax.set_xlabel("erste Eigenfrequenz aus der Riemensteifigkeit (Hz), Spanne über das Bett"); ax.grid(axis="x", color=GRID, lw=0.6); ax.set_axisbelow(True)
    for s in ("top", "right", "left"): ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    fig.text(0.05, 0.435, "Riemen und Kopfmasse: erste Eigenfrequenz und daraus sinnvolle Beschleunigung", weight="bold", fontsize=11)
    fig.text(0.05, 0.085, wr("Beschleunigung nach der Faustformel a ≈ 2,9 · f² (Größenordnung der Klipper-Empfehlung für den Input Shaper MZV). Nur die Riemen sind gerechnet; mit Stahlcord-Riemen begrenzen dann Arme, Gelenke und Rahmen – "
             "realistisch bleiben 40 … 60 Hz. EA: GT2 1.400 N je mm Breite (Näherung), T5 16 mm Stahlcord 280 kN (Datenblattwert aus dem Projektstand v5). Messen ersetzt diese Rechnung: Input-Shaper-Messung am fertigen Gerät.", 190), color=INK2, fontsize=7.5, va="top", linespacing=1.4)
    pdf.savefig(fig); plt.close(fig)
if __name__ == "__main__":
    fn = os.path.join(O, "D5X-TC_v12_Dynamikstudie.pdf")
    with PdfPages(fn) as pdf: page1(pdf); page2(pdf)
    print(fn)
