"""DTC (5X) Fehlererkennung: synthetische Beispielbilder für Tests und Probeläufe (KEINE echten Daten).

    python synth.py daten_probe --drucke 4 --bilder 6
    python synth.py drucke_probe --folgen 6           # ganze Drucke als Bildfolge K1/K2 + info.json

Bildordner wie im Trainingsplan: <ziel>/<klasse>/<druck>/<Kamera>_<t>.png.
Die Fehlerbilder sind grob (Spaghetti = Linienknäuel, Schichtversatz = verschobene obere Hälfte, ...);
sie prüfen nur, dass die Skripte laufen und lernen können.
"""
import argparse
import json
import math
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from gemeinsam import KLASSEN


def bild(klasse, rng, g=96):
    hell = rng.uniform(0.75, 1.15)
    hg = tuple(int(c * hell) for c in (70, 74, 80))
    im = Image.new("RGB", (g, g), hg)
    d = ImageDraw.Draw(im)
    # Bett
    d.rectangle([0, int(g * 0.72), g, g], fill=tuple(int(c * hell) for c in (35, 38, 42)))
    farbe = tuple(int(c * hell) for c in rng.choice([(220, 120, 40), (40, 160, 200), (200, 200, 200), (90, 200, 90)]))
    bx = rng.randint(int(g * 0.25), int(g * 0.4))
    bw = rng.randint(int(g * 0.25), int(g * 0.35))
    bh = rng.randint(int(g * 0.25), int(g * 0.4))
    y1 = int(g * 0.74)
    y0 = y1 - bh
    if klasse == "layer_shift":
        mid = (y0 + y1) // 2
        dx = rng.choice([-1, 1]) * rng.randint(int(g * 0.08), int(g * 0.14))
        d.rectangle([bx, mid, bx + bw, y1], fill=farbe)
        d.rectangle([bx + dx, y0, bx + bw + dx, mid], fill=farbe)
    elif klasse == "abloesung":
        lift = rng.randint(int(g * 0.05), int(g * 0.09))
        d.polygon([(bx, y0 - lift), (bx + bw, y0), (bx + bw, y1), (bx, y1 - lift)], fill=farbe)
        d.polygon([(bx, y1 - lift), (bx + bw, y1), (bx, y1)], fill=(10, 10, 10))
    else:
        d.rectangle([bx, y0, bx + bw, y1], fill=farbe)
    # Schichtlinien
    dunkler = tuple(max(0, c - 40) for c in farbe)
    for y in range(y0, y1, 3):
        d.line([(bx, y), (bx + bw, y)], fill=dunkler)
    if klasse == "unterextrusion":
        for _ in range(rng.randint(6, 10)):
            y = rng.randint(y0, y1 - 2)
            d.rectangle([bx + rng.randint(0, bw // 3), y, bx + bw - rng.randint(0, bw // 3), y + 1], fill=hg)
    elif klasse == "klumpen":
        for _ in range(rng.randint(3, 6)):
            r = rng.randint(3, 6)
            x, y = rng.randint(bx, bx + bw), rng.randint(y0, y1)
            d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(min(255, c + 30) for c in farbe))
    elif klasse == "spaghetti":
        x, y = rng.randint(int(g * 0.2), int(g * 0.8)), rng.randint(int(g * 0.2), int(g * 0.6))
        pkt = [(x, y)]
        for _ in range(rng.randint(40, 70)):
            a = rng.uniform(0, 2 * math.pi)
            x = min(g - 1, max(0, x + int(6 * math.cos(a))))
            y = min(g - 1, max(0, y + int(6 * math.sin(a))))
            pkt.append((x, y))
        d.line(pkt, fill=farbe, width=1)
    # Störungen: Rauschen, leichte Unschärfe
    im = im.filter(ImageFilter.GaussianBlur(rng.uniform(0.0, 0.6)))
    px = im.load()
    for _ in range(g * g // 12):
        x, y = rng.randrange(g), rng.randrange(g)
        r, gg, b = px[x, y]
        n = rng.randint(-18, 18)
        px[x, y] = (max(0, min(255, r + n)), max(0, min(255, gg + n)), max(0, min(255, b + n)))
    return im


def erzeuge_ordner(ziel, drucke=4, bilder=6, seed=1, klassen=KLASSEN, g=96):
    rng = random.Random(seed)
    ziel = Path(ziel)
    n = 0
    for kl in klassen:
        for di in range(drucke):
            druck = f"{kl[:3]}{di:03d}"
            for bi in range(bilder):
                kam = "K1" if bi % 2 == 0 else "K2"
                p = ziel / kl / druck / f"{kam}_{bi * 10:06d}.png"
                p.parent.mkdir(parents=True, exist_ok=True)
                bild(kl, rng, g).save(p)
                n += 1
    return n


def erzeuge_folgen(ziel, folgen=6, dauer_s=600, dt=10, seed=2, g=96):
    """Ganze Drucke: <ziel>/<druck>/K1_<t>.png, K2_<t>.png und info.json {klasse, fehler_ab}."""
    rng = random.Random(seed)
    ziel = Path(ziel)
    for i in range(folgen):
        fehler = i % 2 == 1
        kl = KLASSEN[1 + (i // 2) % (len(KLASSEN) - 1)] if fehler else ""
        ab = rng.randint(dauer_s // 3, dauer_s * 2 // 3) // dt * dt if fehler else None
        d = ziel / f"druck{i:03d}"
        d.mkdir(parents=True, exist_ok=True)
        for t in range(0, dauer_s, dt):
            for kam in ("K1", "K2"):
                k = kl if fehler and t >= ab else "ok"
                bild(k, rng, g).save(d / f"{kam}_{t:06d}.png")
        (d / "info.json").write_text(json.dumps({"klasse": kl, "fehler_ab": ab}), encoding="utf-8")
    return folgen


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("ziel")
    ap.add_argument("--drucke", type=int, default=4)
    ap.add_argument("--bilder", type=int, default=6)
    ap.add_argument("--folgen", type=int, default=0, help="statt Klassenordnern ganze Drucke als Bildfolge")
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args(argv)
    if a.folgen:
        print(erzeuge_folgen(a.ziel, a.folgen, seed=a.seed), "Drucke als Bildfolge in", a.ziel)
    else:
        print(erzeuge_ordner(a.ziel, a.drucke, a.bilder, a.seed), "Bilder in", a.ziel)


if __name__ == "__main__":
    main()
