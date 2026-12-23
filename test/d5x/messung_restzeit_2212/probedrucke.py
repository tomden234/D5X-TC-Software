"""Test prints as our profile writes them (T<dock>, D5X_PRIME_STATION, M73 with 14 s per change).

python probedrucke.py <gcodes folder of the simulation>
"""

import math
import random
import sys
from pathlib import Path

sys.path.insert(
    0, str(Path(__file__).resolve().parents[3] / "moonraker/components")
)
import d5x_restzeit as rz

LIM = {
    "max_velocity": 1000,
    "max_accel": 18000,
    "square_corner_velocity": 8,
    "minimum_cruise_ratio": 0.5,
}
TEMP = {0: 220, 1: 220, 2: 220, 3: 220, 6: 220, 7: 220, 8: 220, 9: 225}


def ring(o, cx, cy, r, v, n=72, w=0.05):
    o.append(f"G1 X{cx + r:.3f} Y{cy:.3f} F30000")
    o.append("G1 E.8 F1800")
    o.append(f"G1 F{v * 60:.0f}")
    seg = 2 * math.pi * r / n
    for k in range(1, n + 1):
        a = 2 * math.pi * k / n
        o.append(
            f"G1 X{cx + r * math.cos(a):.3f} Y{cy + r * math.sin(a):.3f} E{seg * w:.4f}"
        )
    o.append("G1 E-.8 F1800")


def fill(o, cx, cy, r, v, step, ang, w=0.05):
    pts = []
    y = -r + step
    s = 1
    c, sn = math.cos(ang), math.sin(ang)
    while y < r - step / 2:
        h = math.sqrt(r * r - y * y) * s
        pts += [(-h, y), (h, y)]
        s = -s
        y += step
    q = [(cx + c * a - sn * b, cy + sn * a + c * b) for a, b in pts]
    o.append(f"G1 X{q[0][0]:.3f} Y{q[0][1]:.3f} F30000")
    o.append("G1 E.8 F1800")
    o.append(f"G1 F{v * 60:.0f}")
    for a, b in zip(q, q[1:]):
        o.append(f"G1 X{b[0]:.3f} Y{b[1]:.3f} E{math.dist(a, b) * w:.4f}")
    o.append("G1 E-.8 F1800")


def write(path, layers, plan, first=0, h=0.25):
    """plan(n) -> list of (tool, [calls])"""
    used = sorted({t for n in range(layers) for t, _ in plan(n)})
    cur = plan(0)[0][0]
    o = [
        "; HEADER_BLOCK_START",
        f"; total layer number: {layers}",
        "; HEADER_BLOCK_END",
        f"SET_PRINT_STATS_INFO TOTAL_LAYER={layers}",
        f"PRINT_START BED=60 CHAMBER=0 EXTRUDER=220 TOOL={cur} TOOLS={','.join(map(str, [cur] + [u for u in used if u != cur]))} PRINT_MIN=-60,-60 PRINT_MAX=60,60",
        "G90",
        "M83",
        "G21",
    ]
    for n in range(layers):
        z = h * (n + 1)
        o += [
            ";LAYER_CHANGE",
            f";Z:{z:.2f}",
            "G92 E0",
            f"G1 Z{z:.3f} F9000",
            f"SET_PRINT_STATS_INFO CURRENT_LAYER={n + 1}",
        ]
        for t, calls in plan(n):
            if t != cur:
                o += [
                    f"G1 Z{z + 0.4:.3f} F9000",
                    f"T{t}",
                    f"D5X_PRIME_STATION TOOL={t} TEMP={TEMP[t]} MM3=10.5 TYPE=PLA",
                ]
                cur = t
            for a in calls:
                o.append("M204 S%d" % (8000 if a[0] == "r" else 12000))
                o.append(f"G1 Z{z:.3f} F9000")
                (ring if a[0] == "r" else fill)(o, *a[1:])
    o += ["PRINT_END", ""]
    open(path, "w").write("\n".join(o))
    # M73 like the slicer: moves + 14 s per change
    t = rz.read_gcode(path, LIM)
    est = rz.Estimator(t, 1.0, 14.0, 0.0)
    total = est.rest(0)
    out = []
    off = 0
    lastp = -1
    for l in open(path):
        r = est.rest(off)
        pc = int(100 * (1 - r / total))
        if pc != lastp and off:
            out.append(f"M73 P{pc} R{r / 60:.0f}\n")
            lastp = pc
        out.append(l)
        off += len(l)
    out.append(
        f"; estimated printing time (normal mode) = {int(total // 3600)}h {int(total // 60 % 60)}m {int(total % 60)}s\n"
    )
    open(path, "w").writelines(out)
    t = rz.read_gcode(path, LIM)
    print(
        path,
        "plan %.0f s, %d Wechsel, Slicer %.0f s"
        % (t["plan"][-1], sum(b[2] == "change" for b in t["blocks"]), total),
    )


L = 40


def big(n, v=1.0, r=40):
    return [
        ("r", 0, 0, r, 150 * v),
        ("r", 0, 0, r - 0.5, 200 * v),
        ("f", 0, 0, r - 1, 250 * v, 1.6 if n % 2 else 1.2, n * math.pi / 4),
    ]


def small(n):
    return [
        ("r", 30 * math.cos(a), 30 * math.sin(a), 4, 60)
        for a in (0, 1.57, 3.14, 4.71)
    ]


D = sys.argv[1]
if __name__ == "__main__":
    # A: 2 Farben, jede Schicht 1 Wechsel, Teil wird nach oben kleiner
    write(
        D + "/A_zwei_farben.gcode",
        L,
        lambda n: [
            (t, big(n, r=45 - n * 0.6)) for t in ((0, 7) if n % 2 else (7, 0))
        ],
    )
    # B: erst einfarbig, Farbe nur oben
    write(
        D + "/B_farbe_nur_oben.gcode",
        50,
        lambda n: (
            [(1, big(n) + small(n))]
            if n < 25
            else [(t, big(n, r=30)) for t in ((1, 8) if n % 2 else (8, 1))]
        ),
    )
    # C: 8 Duesen unten, einfarbig oben
    write(
        D + "/C_farbe_nur_unten.gcode",
        60,
        lambda n: (
            [(t, small(n)) for t in (0, 1, 2, 9)]
            if n < 8
            else [(9, big(n) + small(n))]
        ),
    )
    # D: einfarbig, grosse schnelle Flaechen unten, kleine Tuerme oben
    write(
        D + "/D_einfarbig.gcode",
        120,
        lambda n: [(6, big(n, r=60) if n < 30 else small(n) * 2)],
    )
    # E: hoch: Wechselzeit haengt von der Hoehe ab (3-mm-Schritte bis 120 mm)
    write(
        D + "/E_hoch.gcode",
        L,
        lambda n: [(t, small(n)) for t in ((2, 6) if n % 2 else (6, 2))],
        h=3.0,
    )
    q = random.Random(7)
    sizes = [q.uniform(12, 55) for _ in range(45)]
    sets = [
        q.sample([0, 1, 2, 3, 6, 7, 8, 9], q.choice([1, 1, 2, 3]))
        for _ in range(45)
    ]
    write(
        D + "/F_zufall.gcode",
        45,
        lambda n: [
            (
                t,
                [
                    ("r", 0, 0, sizes[n], 120),
                    ("f", 0, 0, sizes[n] - 1, 220, 1.3, n),
                ]
                + (small(n) if n % 3 == 0 else []),
            )
            for t in sets[n]
        ],
        h=1.0,
    )
