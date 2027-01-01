# SPDX-License-Identifier: AGPL-3.0-or-later
"""Writes a small multi-colour G-code in the dialect of the D5X slicer profile, to look at the tool changes in the
phantom printer: a round tower with 8 coloured sectors, every layer changes between a few tools.

  python tools/make_phantom_demo.py out.gcode [layers]
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

COLORS = ["#E8E8E8", "#1F6FD1", "#D63A32", "#2F9E57", "#F2B705", "#1D1D1F", "#8B4FC4", "#12A5B0"]


def demo(layers: int = 12, tools_per_layer: int = 2, r: float = 45.0, h: float = 0.4) -> str:
    L = ["; demo for the D5X phantom printer (tools/make_phantom_demo.py)", "G90", "M83",
         f"SET_PRINT_STATS_INFO TOTAL_LAYER={layers}",
         "PRINT_START BED_TEMP=60 CHAMBER_TEMP=0 TOOL=0 TOOL_TEMP=220 T0_TEMP=220", "T0", "D5X_PRIME_STATION TOOL=0 TEMP=220 MM3=12 TYPE=PLA", "M204 S5000"]
    nozzles = range(8)  # CAD v24: T0-T7
    tool = 0
    for k in range(layers):
        z = round(h * (k + 1), 3)
        L += [f"SET_PRINT_STATS_INFO CURRENT_LAYER={k + 1}", f"G1 Z{z} F600"]
        for n in range(tools_per_layer):
            want = nozzles[(k * tools_per_layer + n) % len(nozzles)]
            if want != tool:
                tool = want
                L += [f"T{tool}", f"D5X_PRIME_STATION TOOL={tool} TEMP=220 MM3=12 TYPE=PLA"]
            # a ring band per tool: concentric lines, 0.9 mm apart
            r0 = r - n * 12.0
            for ring in range(12):
                rr = r0 - ring * 0.9
                a0 = k * 0.4
                L.append(f"G1 X{rr * math.cos(a0):.3f} Y{rr * math.sin(a0):.3f} Z{z} F24000")
                for s in range(1, 73):
                    a = a0 + 2 * math.pi * s / 72
                    L.append(f"G1 X{rr * math.cos(a):.3f} Y{rr * math.sin(a):.3f} E{2 * math.pi * rr / 72 * 0.075:.4f} F6000")
    L += [f"G1 Z{h * layers + 5:.2f} F600", "PRINT_END", "", "; filament_colour = " + ";".join(COLORS),
          "; filament_type = PLA;PLA;PLA;PLA;PLA;PLA;PLA;PLA", ""]
    return "\n".join(L)


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.write_text(demo(int(sys.argv[2]) if len(sys.argv) > 2 else 12), encoding="utf-8")
    print(out, out.stat().st_size, "bytes")
