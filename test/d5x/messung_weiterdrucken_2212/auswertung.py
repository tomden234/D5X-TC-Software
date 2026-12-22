"""Auswertung der Abbrüche: python auswertung.py [FALL ...]  (liest FALL.json von lauf.py)
Grundlage sind die gezählten Schritte der virtuellen Motoren, nicht die Meldungen von Klipper.
  bahn     größter XY-Abstand der Düse von der Bahn der Datei nach dem Fortsetzen (Teil, 3D-Bahn gleicher Höhe)
  stelle   XY-Abstand zwischen Halteort beim Ausfall und Stelle, an der es weitergeht
  luecke   längstes Stück einer Druckbahn, das weder vorher noch nachher gefahren wurde
  zug      Messpunkte vor dem Fortsetzen unter der Oberkante des Teils, außer senkrecht über Halteort/Fortsetzpunkt"""

import json
import math
import multiprocessing
import pathlib
import re
import sys

import numpy as np
import sim

BASE_OUT = sim.BASE.parent / "ergebnis"
X0, X1, Y0, Y1 = -20.0, 40.0, -10.0, 30.0


def file_path(path):
    """Alle Fahrten der Datei: Anfang, Ende, druckt, Schicht, Werkzeug."""
    pos, rows, layer, tool = [None] * 3, [], 0, 1
    for text in open(path):
        m = re.match(r"T(\d+)$", text.strip())
        if m:
            tool, pos = (
                int(m.group(1)),
                [None, None, 80.0],
            )  # von der Station, Höhe egal
        m = re.search(r"CURRENT_LAYER=(\d+)", text)
        if m:
            layer = int(m.group(1))
        if not text.startswith("G1 "):
            continue
        a = {k: float(v) for k, v in re.findall(r"([XYZE])([-0-9.]+)", text)}
        new = [a.get(k, p) for k, p in zip("XYZ", pos)]
        if None not in pos and None not in new:
            rows.append(
                (
                    *pos,
                    *new,
                    a.get("E", 0) > 0 and new[:2] != pos[:2],
                    layer,
                    tool,
                )
            )
        pos = new
    return rows


def seg_dist(p, a, b):
    """XY-Abstand der Punkte p (n,2) von den Strecken a-b (m,2): (n,m)"""
    d = b - a
    l2 = np.maximum((d**2).sum(1), 1e-12)
    t = np.clip(((p[:, None] - a) * d).sum(2) / l2, 0, 1)
    q = a + t[..., None] * d
    return np.sqrt(((p[:, None] - q) ** 2).sum(2))


def heads(rows):
    return np.array([(t, *sim.head(s)) for t, s in rows])


def werte(case):
    return main(case)[0]


def main(case):
    res = json.loads((BASE_OUT / (case + ".json")).read_text())
    segs = file_path(
        sim.BASE.parent / "laeufe" / case / "printer_data/gcodes/klotz.gcode"
    )
    S = np.array([r[:6] for r in segs])
    druck = np.array([r[6] for r in segs])
    vor, nach = heads(res["weg_vor"]), heads(res["weg_nach"])
    vor = vor[vor[:, 0] <= res["wall_tot"] + 0.05]
    last = res["nachher"]["d5x_resume"]["letztes"]
    p = res["gefragt"]["d5x_resume"]["pending"]
    if "halt_2" in res:
        nach = nach[1:]
    halt, punkt = np.array(res["halt"]), np.array(last["punkt"])
    top = p["teil_hoch"]
    # Z-Versatz: Bett-Mitte beim Druckstart angetastet. War der Kopf gerade
    # oben an der Station, ist "hoehe" die Teilhöhe und nicht die Kopfhöhe.
    off = min(punkt[2], top) - p["hoehe"]
    # Beginn des Druckens: erstmals wieder auf Druckhöhe im Teil
    inside = (
        (nach[:, 1] > X0 - 1)
        & (nach[:, 1] < X1 + 1)
        & (nach[:, 2] > Y0 - 1)
        & (nach[:, 2] < Y1 + 1)
    )
    at_halt = np.hypot(nach[:, 1] - halt[0], nach[:, 2] - halt[1]) < 0.3
    left = np.argmax(nach[:, 3] > max(top, halt[2]) + 20)
    low = np.where(
        inside & (nach[:, 3] < top + 0.25) & (np.arange(len(nach)) > left)
    )[0]
    start = low[0]
    first = nach[start]
    # 1. Zug durch das Teil, bis es weitergeht
    before = nach[:start]
    col = np.hypot(before[:, 1] - first[1], before[:, 2] - first[2]) < 0.3
    bad = inside[:start] & (before[:, 3] < top + 2.0) & ~at_halt[:start] & ~col
    up = before[: left + 1]
    seit = (
        np.hypot(up[:, 1] - halt[0], up[:, 2] - halt[1]).max() if left else 0.0
    )
    # 2. Bahntreue vor dem Ausfall (Vergleich) und nach dem Fortsetzen
    zlo, zhi = np.minimum(S[:, 2], S[:, 5]), np.maximum(S[:, 2], S[:, 5])

    def treue(run):
        n = np.arange(len(run))
        a, b = run[np.maximum(n - 8, 0)], run[np.minimum(n + 8, len(run) - 1)]
        step = np.hypot(b[:, 1] - a[:, 1], b[:, 2] - a[:, 2])
        steil = np.abs(b[:, 3] - a[:, 3]) > 0.05
        run = run[(run[:, 1] > X0 - 1) & (run[:, 1] < X1 + 1) & (run[:, 2] > Y0 - 1) & (run[:, 2] < Y1 + 1)
                  & (run[:, 3] < 3.5) & (step > 0.1) & ~steil]  # fmt: skip
        dev = []  # senkrechte Stücke (Abheben zum Dock, Absenken) zählen nicht zur Bahn
        for k in range(0, len(run), 400):
            q = run[k : k + 400]
            d = seg_dist(q[:, 1:3], S[:, :2], S[:, 3:5])
            z = (q[:, 3] - off)[:, None]
            d[(z < zlo - 0.09) | (z > zhi + 0.09)] = 99
            dev.append(d.min(1))
        dev = np.concatenate(dev) if dev else np.zeros(1)
        for i in np.where(dev > 0.1)[0][:: max(1, (dev > 0.1).sum() // 6)]:
            print("  ab", dev[i], run[i, 1:], file=sys.stderr)
        return dev

    anfang = np.where(
        (np.hypot(vor[:, 1] + 20, vor[:, 2] + 10) < 0.05) & (vor[:, 3] < 0.6)
    )[0][0]
    first_layer = vor[anfang:]
    dev0, dev = treue(first_layer), treue(nach[start:])

    # 3. alles gedruckt: jede Druckbahn alle 0,2 mm abgetastet, Abstand zum gefahrenen Weg gleicher Höhe
    def layer_of(z):
        n = np.round((z - off) / 0.2).astype(int)
        return np.where(np.abs(z - off - 0.2 * n) < 0.06, n, -1)

    longest = 0.0  # nur ab der Schicht des Ausfalls; früher sind es Aussetzer der Aufzeichnung
    doppelt = 0.0
    way = {}
    for name, w in (("vor", vor), ("nach", nach[start:])):
        L = layer_of(w[:, 3])
        for n in range(1, 13):
            i = np.where((L[:-1] == n) & (L[1:] == n))[0]
            way[name, n] = (w[i, 1:3], w[i + 1, 1:3])
    for r in [r for r in segs if r[6]]:
        a, b = np.array(r[:2]), np.array(r[3:5])
        n = int(round(r[5] / 0.2))
        ln = math.dist(a, b)
        t = np.linspace(0, 1, max(2, int(ln / 0.2) + 1))[:, None]
        q = a + t * (b - a)
        hit = {}
        for name in ("vor", "nach"):
            u, v = way[name, n]
            if not len(u):
                hit[name] = np.zeros(len(q), bool)
                continue
            box = (
                (np.minimum(u, v) <= np.maximum(a, b) + 0.2)
                & (np.maximum(u, v) >= np.minimum(a, b) - 0.2)
            ).all(1)
            hit[name] = (
                seg_dist(q, u[box], v[box]).min(1) < 0.1
                if box.any()
                else np.zeros(len(q), bool)
            )
        miss = ~(hit["vor"] | hit["nach"])
        run_len = best = 0
        for m in miss:
            run_len = run_len + 1 if m else 0
            best = max(best, run_len)
        if n < p["schicht"]:
            continue
        if best * ln / (len(q) - 1) > 1.0:
            print(
                "  Lücke",
                n,
                r[:6],
                round(best * ln / (len(q) - 1), 1),
                file=sys.stderr,
            )
        longest = max(longest, best * ln / (len(q) - 1))
        if n == p["schicht"]:
            doppelt += (hit["vor"] & hit["nach"]).mean() * ln
    gone = [r for r in segs if r[6]]
    out = {
        "fall": case,
        "schicht_vor": p["schicht"],
        "schicht_nach": res["nachher"]["print_stats"]["info"]["current_layer"],
        "werkzeug_vor": p["werkzeug"],
        "werkzeug_nach": res["nachher"]["d5x_kinematics"]["tool"],
        "halt": [round(float(v), 3) for v in halt],
        "weiter": [round(float(v), 3) for v in first[1:]],
        "stelle_mm": round(float(np.hypot(*(first[1:3] - halt[:2]))), 3)
        if last["gefunden"]
        else None,
        "bahn_vorher_max_mm": round(float(dev0.max()), 3),
        "bahn_max_mm": round(float(dev.max()), 3),
        "bahn_99_mm": round(float(np.quantile(dev, 0.99)), 3),
        "zug_punkte": int(bad.sum()),
        "seitlich_beim_abheben_mm": round(float(seit), 3),
        "groesste_luecke_mm": round(longest, 2),
        "doppelt_mm": round(doppelt, 1),
        "druckbahnen": len(gone),
        "ende": res["fertig"]["print_stats"]["state"],
    }
    print(json.dumps(out, ensure_ascii=False))
    return out, vor, nach, start, off


if __name__ == "__main__":
    faelle = sys.argv[1:] or ("fuellung", "wechsel", "rand")
    with multiprocessing.Pool() as pool:
        alle = pool.map(werte, faelle)
    pathlib.Path(__file__).with_name("ergebnis.json").write_text(
        json.dumps(alle, indent=1, ensure_ascii=False) + "\n"
    )
