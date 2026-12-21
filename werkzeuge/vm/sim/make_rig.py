#!/usr/bin/env python3
# Simulation only: writes the rig of the virtual board with the carriages where the machine stood last
# (d5x_lastpos.json from d5x_instant), so a restart does not put them back to 40 mm below the switch.
#   make_rig.py <rig template> <lastpos json> <output>
import json
import sys

template, lastpos, out = sys.argv[1:4]
try:
    with open(lastpos) as f:
        steps = [int(v) for v in json.load(f)["sim_steps"]]
except (OSError, ValueError, KeyError, TypeError):
    steps = []
lines, k = [], 0
with open(template) as f:
    for line in f:
        parts = line.split()
        if parts and parts[0] == "axis" and len(parts) == 5 and k < len(steps):
            parts[4] = str(max(1, steps[k]))
            line = " ".join(parts) + "  # from %s\n" % lastpos
            k += 1
        lines.append(line)
with open(out, "w") as f:
    f.writelines(lines)
