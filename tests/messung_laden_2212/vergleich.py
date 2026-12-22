"""Alter und neuer Weg mit derselben Datei, bitgenau: python vergleich.py <gcode> ablauf-alt|ablauf-neu|pruefung-alt|pruefung-neu"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import hashlib
import numpy as np
from d5x_soak import laden, timeline, checks
from d5x_twin import load_machine, Kinematics
kin = Kinematics(load_machine()); f, art = sys.argv[1:3]
def dig(o): 
    r = {}
    for k, v in sorted(o.__dict__.items()):
        r[k] = hashlib.sha256((v.astype(v.dtype.newbyteorder("<")).tobytes("C") + str((v.dtype, v.shape)).encode()) if isinstance(v, np.ndarray) else repr(v).encode()).hexdigest()[:16]
    return r
what, way = art.split("-")
g = laden.Gcode(laden.read_gcode(f)) if way == "neu" else open(f, encoding="utf-8", errors="replace").read()
o = (laden.build(g, kin) if way == "neu" else timeline.build(g, kin)) if what == "ablauf" else (laden.parse_i3(g) if way == "neu" else checks.parse_i3(g))
print(dig(o))
