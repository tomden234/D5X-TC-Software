# SPDX-License-Identifier: AGPL-3.0-or-later
"""d5x-check datei.gcode: exit code 0 = fine, 1 = findings, 2 = file or printer.cfg not readable."""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import asdict

from .grenzen import lies_klipper
from .pruefen import pruefe


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="d5x-check", description="Prüft G-Code vor dem Druck. Fährt und heizt nichts.")
    p.add_argument("datei", nargs="+", help=".gcode oder .gcode.3mf")
    p.add_argument("--klipper", metavar="PRINTER.CFG", help="zusätzlich gegen diese Klipper-Konfiguration prüfen")
    p.add_argument("--json", action="store_true", help="Ausgabe als JSON")
    a = p.parse_args(argv)
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    try:
        cfg = lies_klipper(a.klipper) if a.klipper else None
    except (OSError, ValueError) as e:
        print(f"printer.cfg nicht lesbar: {e}", file=sys.stderr)
        return 2
    code, alle = 0, []
    for d in a.datei:
        t = time.perf_counter()
        try:
            funde = pruefe(d, cfg)
        except (OSError, ValueError) as e:
            print(f"{d}: nicht lesbar: {e}", file=sys.stderr)
            code = 2
            continue
        t = time.perf_counter() - t
        alle.append({"datei": d, "ok": not funde, "sekunden": round(t, 2), "meldungen": [asdict(f) for f in funde]})
        if funde and code == 0:
            code = 1
        if not a.json:
            print(f"{d}: " + (f"NICHT drucken, {len(funde)} Fehler" if funde else "in Ordnung") + f" ({t:.1f} s)")
            for f in funde:
                print(f"  {f}")
    if a.json:
        print(json.dumps(alle, ensure_ascii=False, indent=1))
    return code


if __name__ == "__main__":
    sys.exit(main())
