"""Künstlicher Werkzeugweg mit genau N Zeilen (wie /phantom/toolpath: x0 y0 z0 x1 y1 z1 seg tool, float32).
Je Schicht 6 Teile: 3 Außenwände als Kreise (0,8-mm-Stücke, Radius 12–40 mm) und Füllung als Zickzack aus 2-mm-Stücken.
Werkzeuge nach Toms Belegung (T4 leer, T5 Stift ausgelassen). seg = 0: alle Zeilen sind sofort „gedruckt“."""
import math, sys
import numpy as np

TOOLS = [0, 1, 2, 3, 6, 7, 8, 9]
LH = 0.25


def toolpath(n):
    out = np.empty((n, 8), np.float32); i = 0; layer = 0
    while i < n:
        z = LH * (layer + 1); tool = TOOLS[layer % len(TOOLS)]
        for part in range(6):
            cx, cy = 110 * math.cos(part * math.pi / 3), 110 * math.sin(part * math.pi / 3)
            for w in range(3):                                   # walls
                r = 40 - 0.5 * w - (part % 3) * 9; k = max(8, int(2 * math.pi * r / 0.8))
                a = np.linspace(0, 2 * math.pi, k + 1)
                x, y = cx + r * np.cos(a), cy + r * np.sin(a)
                m = min(k, n - i)
                if m <= 0: return out
                out[i:i + m] = np.stack([x[:m], y[:m], np.full(m, z), x[1:m + 1], y[1:m + 1], np.full(m, z), np.zeros(m), np.full(m, tool)], 1); i += m
            r = 38 - (part % 3) * 9                                # infill: lines 0,5 mm apart, 2-mm pieces
            for yy in np.arange(-r + 1, r - 1, 0.5 * 4):
                half = math.sqrt(max(0.0, r * r - yy * yy)) - 1; xs = np.arange(-half, half, 2.0)
                if len(xs) < 2: continue
                if int(yy) % 2: xs = xs[::-1]
                m = min(len(xs) - 1, n - i)
                if m <= 0: return out
                ang = layer * math.pi / 2; c, s = math.cos(ang), math.sin(ang)
                X0, Y0, X1, Y1 = xs[:m], np.full(m, yy), xs[1:m + 1], np.full(m, yy)
                out[i:i + m] = np.stack([cx + c * X0 - s * Y0, cy + s * X0 + c * Y0, np.full(m, z), cx + c * X1 - s * Y1, cy + s * X1 + c * Y1, np.full(m, z), np.zeros(m), np.full(m, tool)], 1); i += m
        layer += 1
    return out


if __name__ == "__main__":
    n = int(float(sys.argv[1])); a = toolpath(n); a.tofile(sys.argv[2]); print(n, "Zeilen", a[-1, 2], "mm hoch")
