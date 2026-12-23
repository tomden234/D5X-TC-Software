"""Testdruck für das Weiterdrucken: python testteil.py ZIEL.gcode [Schichten] [Startschicht-Höhe]
Klotz 60 x 40 mm mit Rand und Füllung, alle 3 Schichten Wechsel T1 <-> T3 (0,5 mm), Rückzug, Z-Hub, Lüfter,
Beschleunigung, G92 E0 und Objekt-Marken wie vom Slicer. Relative Extrusion (M83)."""

import math
import sys

W, H = 0.5, 0.2
HOP = 0.3  # liegt zwischen zwei Schichten: die Auswertung kann Hub und Druck trennen
AREA = math.pi * 1.75**2 / 4


def write(path, layers):
    out = []
    add = out.append
    add("; DTC Testteil Weiterdrucken")
    add(
        "EXCLUDE_OBJECT_DEFINE NAME=KLOTZ CENTER=10,10 POLYGON=[[-20,-10],[40,-10],[40,30],[-20,30]]"
    )
    add("SET_PRINT_STATS_INFO TOTAL_LAYER=%d" % layers)
    add(
        "PRINT_START BED_TEMP=60 EXTRUDER_TEMP=215 CHAMBER_TEMP=30 TOOL=1 TOOLS=1,3"
        " DATE=20261222 PRINT_MIN=-20,-10 PRINT_MAX=40,30"
    )
    add("G90")
    add("M83")
    pos = [None, None]
    tool = 1

    def travel(x, y, z):
        add("G1 E-0.8 F2400")
        add("G1 Z%.3f F6000" % (z + HOP))
        add("G1 X%.3f Y%.3f F18000" % (x, y))
        add("G1 Z%.3f F6000" % z)
        add("G1 E0.8 F2400")
        pos[:] = [x, y]

    def line(x, y, f):
        d = math.hypot(x - pos[0], y - pos[1])
        add("G1 X%.3f Y%.3f E%.5f F%d" % (x, y, d * W * H / AREA, f))
        pos[:] = [x, y]

    for n in range(1, layers + 1):
        z = n * H
        add(";LAYER_CHANGE")
        add(";Z:%.2f" % z)
        add(";HEIGHT:%.2f" % H)
        add("G92 E0")
        add("SET_PRINT_STATS_INFO CURRENT_LAYER=%d" % n)
        want = 1 if ((n - 1) // 3) % 2 == 0 else 3
        if want != tool:
            tool = want
            add("G1 E-2 F2400")
            add("T%d" % tool)
            add("D5X_PRIME_STATION TOOL=%d TEMP=215 MM3=10.5 TYPE=PLA" % tool)
            add("G1 X-20 Y-10 F18000")
            add("G1 Z%.3f F6000" % (z + HOP))
            add("G1 E2 F2400")
        if n == 2:
            add("M106 S255")
        add("SET_VELOCITY_LIMIT ACCEL=5000")
        add("EXCLUDE_OBJECT_START NAME=KLOTZ")
        for k in range(2):
            a = k * W
            add(";TYPE:Outer wall" if k == 0 else ";TYPE:Inner wall")
            travel(-20 + a, -10 + a, z)
            for x, y in (
                (40 - a, -10 + a),
                (40 - a, 30 - a),
                (-20 + a, 30 - a),
                (-20 + a, -10 + a),
            ):
                line(x, y, 4800)
        add("SET_VELOCITY_LIMIT ACCEL=10000")
        add(";TYPE:Sparse infill")
        lo, hi = (-19.0, 39.0), (-9.0, 29.0)
        travel(lo[0], hi[0], z)
        s = 2.0
        if n % 2:
            y, d = hi[0], 1
            while y <= hi[1] + 1e-6:
                line(lo[1] if d > 0 else lo[0], y, 12000)
                y += s
                if y <= hi[1] + 1e-6:
                    line(pos[0], y, 12000)
                d = -d
        else:
            x, d = lo[0], 1
            while x <= lo[1] + 1e-6:
                line(x, hi[1] if d > 0 else hi[0], 12000)
                x += s
                if x <= lo[1] + 1e-6:
                    line(x, pos[1], 12000)
                d = -d
        add("EXCLUDE_OBJECT_END NAME=KLOTZ")
    add("PRINT_END")
    with open(path, "w", newline="\n") as f:
        f.write("\n".join(out) + "\n")


if __name__ == "__main__":
    write(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 12)
