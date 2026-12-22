# SPDX-License-Identifier: AGPL-3.0-or-later
"""Time for a big file: python -m d5x_check.tests.messung [MB]   (default 200, target below 60 s)"""
from __future__ import annotations

import gzip
import re
import sys
import tempfile
import time
from pathlib import Path


def grosse_datei(pfad: Path, mb: float) -> Path:
    """The two-tool file, its layers stacked and repeated until the size is reached."""
    s = gzip.decompress((Path(__file__).parent / "gut" / "zwei_duesen_T0_T2.gcode.gz").read_bytes()).decode()
    i, j = s.index(";LAYER_CHANGE"), s.rindex("PRINT_END\n")
    mitte, dz, n = s[i:j], 0.0, 0
    hoehe = max(float(z) for z in re.findall(r"(?m)^;Z:(\S+)", mitte))
    with open(pfad, "w", encoding="utf-8", newline="\n") as f:
        f.write(s[:i])
        while n < mb * 2 ** 20:
            if dz < 480:
                t = re.sub(r"(?<= Z)(\d*\.?\d+)", lambda q: f"{float(q[1]) + dz:.5g}", mitte)
                dz += hoehe
            else:
                t = re.sub(r"(?<= Z)(\d*\.?\d+)", "495", mitte)
            f.write(t)
            n += len(t)
        f.write(s[j:])
    return pfad


if __name__ == "__main__":
    from d5x_check import pruefe

    mb = float(sys.argv[1]) if len(sys.argv) > 1 else 200
    with tempfile.TemporaryDirectory() as d:
        p = grosse_datei(Path(d) / "gross.gcode", mb)
        t = time.perf_counter()
        f = pruefe(p)
        print(f"{p.stat().st_size / 2 ** 20:.0f} MB in {time.perf_counter() - t:.1f} s, {len(f)} Meldungen")
