"""Compares png2plot.js with a numpy re-write of png2plot.py (stiftmodul, after its description).
Needs numpy + Pillow (venv C:\\dev\\venvs\\d5x-zeichnen) and node on PATH:
    python vergleich_python.py [bild.png]
Prints lines, points and drawing length (mm, picture 300 mm wide) per mode for both and the difference."""
import json, math, subprocess, sys, os
import numpy as np
from PIL import Image

HIER = os.path.dirname(os.path.abspath(__file__))

def laden(pfad, maxseite=400):
    im = Image.open(pfad).convert("RGBA"); bg = Image.new("RGBA", im.size, (255, 255, 255, 255))
    im = Image.alpha_composite(bg, im).convert("L"); s = max(im.size) / maxseite
    if s > 1: im = im.resize((int(im.width / s), int(im.height / s)), Image.LANCZOS)
    return np.asarray(im, dtype=np.float32) / 255.0

def dunkel(g):
    h, _ = np.histogram(g, bins=256, range=(0, 1)); p = h / h.sum(); w = np.cumsum(p); m = np.cumsum(p * np.arange(256))
    sb = (m[-1] * w - m) ** 2 / (w * (1 - w) + 1e-9)
    return g < np.argmax(sb) / 255.0

def nachbarn(b):
    q = np.pad(b, 1).astype(np.uint8); H, W = b.shape
    s = lambda dy, dx: q[1 + dy:1 + dy + H, 1 + dx:1 + dx + W]
    return [s(-1, 0), s(-1, 1), s(0, 1), s(1, 1), s(1, 0), s(1, -1), s(0, -1), s(-1, -1)]  # p2..p9

def skelett(b):
    b = b.copy()
    while True:
        geaendert = False
        for pas in (0, 1):
            p2, p3, p4, p5, p6, p7, p8, p9 = nachbarn(b); nb = p2 + p3 + p4 + p5 + p6 + p7 + p8 + p9
            r = [p2, p3, p4, p5, p6, p7, p8, p9, p2]; a = sum(((r[k] == 0) & (r[k + 1] == 1)).astype(np.uint8) for k in range(8))
            c = (p2 & p4 & p6) | (p4 & p6 & p8) if pas == 0 else (p2 & p4 & p8) | (p2 & p6 & p8)
            weg = b & (nb >= 2) & (nb <= 6) & (a == 1) & (c == 0)
            if weg.any(): b[weg] = False; geaendert = True
        if not geaendert: return b

def rand(b):
    p2, _, p4, _, p6, _, p8, _ = nachbarn(b)
    return b & ~(b & (p2 == 1) & (p6 == 1) & (p8 == 1) & (p4 == 1))

NB = [(1, 0), (0, 1), (-1, 0), (0, -1), (1, 1), (-1, 1), (-1, -1), (1, -1)]
def pixel_zu_linien(b):
    H, W = b.shape; rest = set(zip(*np.nonzero(b)[::-1])); aus = []  # (x, y)
    def lauf(x, y):
        l = []
        while True:
            for dx, dy in NB:
                if (x + dx, y + dy) in rest: x += dx; y += dy; rest.discard((x, y)); l.append((x, y)); break
            else: return l
    while rest:
        x0, y0 = min(rest, key=lambda p: (p[1], p[0])); rest.discard((x0, y0))
        a = lauf(x0, y0); b2 = lauf(x0, y0); l = b2[::-1] + [(x0, y0)] + a
        if len(l) >= 4: aus.append(l)
    return aus

def vereinfachen(l, tol=0.8):
    if len(l) < 3: return list(l)
    a, b = np.array(l[0], float), np.array(l[-1], float); d = b - a; n = math.hypot(*d); P = np.array(l, float)
    dist = np.abs(d[0] * (a[1] - P[:, 1]) - d[1] * (a[0] - P[:, 0])) / n if n > 1e-12 else np.hypot(*(P - a).T)
    i = int(np.argmax(dist[1:-1])) + 1
    if dist[i] <= tol: return [l[0], l[-1]]
    return vereinfachen(l[:i + 1], tol)[:-1] + vereinfachen(l[i:], tol)

def schraffur(g, abstand=3, winkel=45, stufen=3):
    H, W = g.shape; cx, cy = W / 2, H / 2; R = math.hypot(W, H) / 2 + 1; aus = []
    for k in range(stufen):
        grenze = (k + 1) / (stufen + 1); a = math.radians(winkel + k * 180 / stufen); dx, dy = math.cos(a), math.sin(a); nx, ny = -dy, dx
        sp = abstand * (1 + 0.5 * (stufen - 1 - k)); s = np.arange(-R, R + 1 + 1e-9, 1.0); t = -R
        while t <= R:
            x = cx + nx * t + dx * s; y = cy + ny * t + dy * s; xi = np.floor(x).astype(int); yi = np.floor(y).astype(int)
            ok = (xi >= 0) & (yi >= 0) & (xi < W) & (yi < H); on = np.zeros(len(s), bool)
            on[ok] = 1 - g[yi[ok], xi[ok]] > grenze
            i = 0
            while i < len(s):
                if on[i]:
                    j = i
                    while j + 1 < len(s) and on[j + 1]: j += 1
                    if j - i >= 1: aus.append([(x[i], y[i]), (x[j], y[j])])
                    i = j + 1
                else: i += 1
            t += sp
    return aus

def kennzahlen(linien, w, breite=300.0):
    s = breite / w; weg = sum(math.dist(p, q) for l in linien for p, q in zip(l, l[1:])) * s
    return dict(linien=len(linien), punkte=sum(len(l) for l in linien), weg_mm=round(weg, 1))

def main():
    bild = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HIER, "testbild.png")
    g = laden(bild); H, W = g.shape; py = {}
    py["kontur"] = kennzahlen([vereinfachen(l) for l in pixel_zu_linien(rand(dunkel(g)))], W)
    py["mittellinie"] = kennzahlen([vereinfachen(l) for l in pixel_zu_linien(skelett(dunkel(g)))], W)
    py["schraffur"] = kennzahlen([vereinfachen(l) for l in schraffur(g)], W)
    js = json.loads(run_js(g))
    for m in py:
        a, b = py[m], js[m]
        print(f"{m:12s} Python {a}  JS {b}  Abweichung Linien {b['linien'] - a['linien']:+d}, Weg {100 * (b['weg_mm'] - a['weg_mm']) / max(a['weg_mm'], 1e-9):+.2f} %")

def run_js(g):
    H, W = g.shape; f = os.path.join(HIER, "_grau.json")
    json.dump({"w": W, "h": H, "g": [round(float(v), 6) for v in g.ravel()]}, open(f, "w"))
    try: return subprocess.check_output(["node", os.path.join(HIER, "vergleich_js.js"), f])
    finally: os.remove(f)

if __name__ == "__main__": main()
