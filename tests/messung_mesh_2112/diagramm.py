"""Diagramm zu mesh_messung.json (nachher, festes Objekt) und mesh_messung_vorher.json (Bild-Zwischenspeicher + Grobkopie)."""
import json, os, sys
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
D = os.path.dirname(os.path.abspath(__file__)); suf = sys.argv[1] if len(sys.argv) > 1 else ""
N = json.load(open(f"{D}/mesh_messung{suf}.json")); V = json.load(open(f"{D}/mesh_messung_vorher.json")) if os.path.exists(f"{D}/mesh_messung_vorher.json") and not suf else None
mio = lambda R: [m["linien"] / 1e6 for m in R["messungen"]]
fig, ax = plt.subplots(1, 3, figsize=(19, 6.2))
a = ax[0]
a.plot(mio(N), [m["bild_stehend"]["p50_ms"] for m in N["messungen"]], "o-", c="#007A30", lw=2.5, label="nachher: Kamera steht")
a.plot(mio(N), [m["bild_drehend"]["p50_ms"] for m in N["messungen"]], "s-", c="#1AA6B3", lw=2.5, label="nachher: Kamera dreht")
a.plot(mio(N), [m["bild_nach_loslassen"]["max_ms"] for m in N["messungen"]], "^:", c="#007A30", label="nachher: längstes Bild nach Loslassen")
if V:
    a.plot(mio(V), [m["bild_stehend"]["p50_ms"] for m in V["messungen"]], "o--", c="#999", label="vorher: Kamera steht (fertiges Bild)")
    a.plot(mio(V), [m["bild_drehend"]["p50_ms"] for m in V["messungen"]], "s--", c="#D93340", label="vorher: Kamera dreht (Grobkopie)")
    a.plot(mio(V), [m["bild_nach_loslassen"]["max_ms"] for m in V["messungen"]], "^--", c="#E5731A", label="vorher: längstes Bild nach Loslassen (Neuaufbau)")
a.set_xlabel("gedruckte Linien (Mio.)"); a.set_ylabel("Bildzeit (ms, Median bzw. Maximum)")
a.set_title("Bildzeit " + ("mit Grafikkarte" if N["gpu"] else "ohne Grafikkarte (Cloud, SwiftShader)"), fontsize=12); a.grid(alpha=.3); a.legend(fontsize=8.5)
b = ax[1]
b.bar([x - 0.12 for x in mio(N)], [m["linien"] / 1e3 for m in N["messungen"]], 0.24, color="#bbb", label="Linien im G-Code (Tsd.)")
b.bar([x + 0.12 for x in mio(N)], [m["zeilen_auf_karte"] / 1e3 for m in N["messungen"]], 0.24, color="#007A30", label="Zeilen im festen Objekt (Tsd.)")
b2 = b.twinx(); b2.plot(mio(N), [m["puffer_mb"] for m in N["messungen"]], "o-", c="#338CE6", label="Puffer auf der Karte (MB)")
b2.plot(mio(N), [m["js_heap_mb"][2] for m in N["messungen"]], "s-", c="#8C59CC", label="JS-Speicher nach 2× Drehen (MB)")
b.set_xlabel("gedruckte Linien (Mio.)"); b.set_ylabel("Tausend"); b2.set_ylabel("MB"); b.set_title("Größe des festen Objekts, Speicher", fontsize=12)
h1, l1 = b.get_legend_handles_labels(); h2, l2 = b2.get_legend_handles_labels(); b.legend(h1 + h2, l1 + l2, fontsize=8.5, loc="upper left")
c = ax[2]
c.plot(mio(N), [m["hochladen_ms"] for m in N["messungen"]], "o-", c="#338CE6", lw=2, label="einmal hochladen auf die Karte")
c.plot(mio(N), [m["zusammenfassen_ms"] for m in N["messungen"]], "s-", c="#007A30", lw=2, label="einmal zusammenfassen (0,05 mm)")
c.axhline(0.0, c="#E5731A", lw=2, label="Anhängen beim Drucken / Kamera: 0 (nichts neu)")
c.set_xlabel("gedruckte Linien (Mio.)"); c.set_ylabel("ms"); c.set_title("Aufbau (einmal je Druckauftrag)", fontsize=12); c.grid(alpha=.3); c.legend(fontsize=8.5)
fig.suptitle("Twin: Gedrucktes als ein festes Objekt auf der Grafikkarte (Optik A), 21.12." + ("" if N["gpu"] else "  ·  Cloud ohne Grafikkarte, nicht Toms Laptop"), fontsize=14)
fig.tight_layout(); fig.savefig(f"{D}/mesh_diagramm{suf}.png", dpi=110); print("ok")
