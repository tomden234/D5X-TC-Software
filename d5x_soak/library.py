# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fixed fault injection set (must always be detected), good reference jobs, growing regression library."""
from __future__ import annotations

import json
import re
from pathlib import Path

from .checks import Checker, Finding, Program, parse_i3


def _sq(z=0.3, r=60, f=3000):
    return "G90\nM83\nM204 S5000\n" + f"G1 X{-r} Y{-r} Z{z} F9000\n" + "".join(f"G1 X{x} Y{y} Z{z} E2 F{f}\n" for x, y in ((r, -r), (r, r), (-r, r), (-r, -r)))


def _t(line):
    return "G90\nM83\nD5X_TILT ON\nG1 X0 Y0 Z60 A0 B0 P0 Q0 F3000\n" + line


# name -> (G-code, accepted findings "kind" or "kind/code", planner options)
BAD = {
    "ausserhalb_bauraum": ("G90\nM83\nG1 X0 Y0 Z5 F3000\nG1 X260 Y0 Z5 E5 F3000\n", {"reach"}, {}),
    "bett_zu_steil": (_t("G1 X0 Y0 Z120 A38 B0 P0 Q0 E1\n"), {"reach"}, {}),
    "kopf_zu_steil": (_t("G1 X150 Y0 Z100 A0 B0 P50 Q0 E1\n"), {"reach"}, {}),
    "kopf_streift_bett": (_t("G1 X0 Y0 Z0.3 A0 B0 P0 Q0 E1\nG1 X0 Y0 Z0.3 A0 B0 P30 Q0 E1\n"), {"collision", "reach"}, {}),
    "unter_dem_bett": ("G90\nM83\nG1 X0 Y0 Z5 F3000\nG1 X0 Y0 Z-8 E1\n", {"reach", "collision"}, {}),
    "zu_hoch": ("G90\nM83\nG1 X0 Y0 Z5 F3000\nG1 X0 Y0 Z900 E1\n", {"reach"}, {}),
    "winkelsprung": (_t("G1 X0 Y0 Z100 A0 B0 P0 Q0 E1\nG1 X0 Y0 Z100 A25 B0 P0 Q0 E1\n"), {"angle_jump"}, {}),
    "kein_zahlwert": ("G90\nM83\nG1 X0 Y0 Z5 F3000\nG1 Xnan Y0 Z5 E1\nG1 X5 Y0 Z5 E1\n", {"gcode_invalid"}, {}),
    "werkzeug_t9": ("T9\n" + _sq(), {"gcode_invalid"}, {}),
    "prime_fehlt": ("T1\nD5X_PRIME_STATION TOOL=1 MM3=10\n" + _sq() + "T2\n" + _sq(0.5), {"station_count"}, {}),
    "motor_ueberlast": ("G90\nM83\nG1 X-80 Y0 Z50 F30000\n" + "".join(f"G1 X{80 * (-1) ** i} Y0 Z50 E1 F60000\n" for i in range(4)),
                        {"dynamics"}, {"max_accel": 90000.0, "max_velocity": 1000.0}),
    # I1 1.2 (fixed bed, head held level): any tilt is refused
    "kippen_verboten": (_t("".join(f"G1 X0 Y0 Z100 A{a} B0 P0 Q0 E0.5 F600\n" for a in range(0, 16, 3))), {"reach"}, {}),
    # delta-speed profile travel_acceleration 20000: the delta motors are over their limit (utilisation about 1.26);
    # the planner maximum is 12000 since I1 D5X 01.00.04.00, so the old limit 20000 is set here to keep the case
    "leerfahrt_20000": ("G90\nM83\nM204 S20000\nG1 X-200 Y0 Z5 F60000\n" + "".join(f"G1 X{200 * (-1) ** i} Y0 Z5 F60000\n" for i in range(4)),
                        {"dynamics"}, {"max_accel": 20000.0}),
}
GOOD = {
    "quadrat_flach": (_sq(), {}),
    "zwei_werkzeuge": ("T1\nD5X_PRIME_STATION TOOL=1 MM3=10\n" + _sq() + "T2\nD5X_PRIME_STATION TOOL=2 MM3=10\n" + _sq(0.5), {}),
    # Tom 2026-12-03 "Ja, 10 000": travel acceleration in the profile 10000 mm/s^2 (I1 printing.travel_acceleration)
    "leerfahrt_10000": ("G90\nM83\nM204 S10000\nG1 X-200 Y0 Z5 F60000\n" + "".join(f"G1 X{200 * (-1) ** i} Y0 Z5 F60000\n" for i in range(4)), {}),
    # I1 1.2 speeds: walls 300 mm/s at 5000, travel 1000 mm/s at 10000 mm/s^2
    "schnell_flach": ("G90\nM83\nM204 S10000\nG1 X-140 Y-140 Z0.3 F60000\n"
                      + "".join(f"G1 X{x} Y{y} Z0.3 F60000\nG1 X{-x} Y{-y} Z0.3 E8 F18000\n" for x, y in ((140, 140), (-140, 140), (140, -140))), {}),
}


def hit(findings: list[Finding], expected: set[str]) -> bool:
    return any(f.kind in expected or f"{f.kind}/{f.code}" in expected for f in findings)


def injection(chk: Checker) -> dict:
    missed, rejected, info = [], [], {}
    for name, (g, exp, opts) in BAD.items():
        f, _ = chk.run(parse_i3(g), full=True, opts=opts, dynamics="dynamics" in exp)
        info[name] = sorted({x.kind for x in f})
        if not hit(f, exp):
            missed.append(name)
    for name, (g, opts) in GOOD.items():
        f, _ = chk.run(parse_i3(g), full=True, opts=opts)
        info[name] = sorted({x.kind for x in f})
        if f:
            rejected.append(name)
    return {"bad": len(BAD), "detected": len(BAD) - len(missed), "rate": 1 - len(missed) / len(BAD), "missed": missed,
            "good": len(GOOD), "rejected": rejected, "found": info}


def snippet(text: str, prog: Program, f: Finding, span: int = 12) -> str:
    """Self-contained excerpt around a finding (absolute poses, relative E)."""
    i = f.index or 0
    lo, hi = max(0, i - span), min(len(prog.pose), i + max(span, 30 if f.kind == "dynamics" else span))
    L = ["; D5X soak regression excerpt", "G90", "M83", f"PRINT_START TOOL={int(prog.tool[lo])}"] + (["D5X_TILT ON"] if prog.tilt else [])
    t = int(prog.tool[lo])
    for k in range(lo, hi):
        if int(prog.tool[k]) != t:
            t = int(prog.tool[k])
            L.append(f"T{t}")
        p = prog.pose[k]
        w = "".join(f" {c}{v:.5f}" for c, v in zip("XYZ" + ("ABPQ" if prog.tilt else ""), p))
        L.append(f"G1{w}{' E0.1' if prog.ext[k] else ''} F{prog.f[k] * 60:.0f}")
    return "\n".join(L) + "\n"


class Regression:
    """Each case: what was found must still be found (the twin must not become more lenient)."""

    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def names(self):
        return sorted(p.parent.name for p in self.root.glob("*/case.json"))

    def add(self, sig: str, job: dict, f: Finding, gcode: str | None, opts: dict | None = None) -> bool:
        d = self.root / re.sub(r"[^a-z0-9-]", "", sig)[:90]
        if (d / "case.json").exists():
            return False
        d.mkdir(parents=True)
        if gcode:
            (d / "case.gcode").write_text(gcode, encoding="utf-8")
        (d / "case.json").write_text(json.dumps({"signature": sig, "job": job, "expect": f"{f.kind}/{f.code}", "detail": f.detail,
                                                 "opts": opts or {}, "replay": bool(gcode)}, indent=1), encoding="utf-8")
        return True

    def replay(self, chk: Checker, limit: int = 40) -> dict:
        lost, n = [], 0
        for name in self.names()[:limit]:
            c = json.loads((self.root / name / "case.json").read_text(encoding="utf-8"))
            if not c["replay"]:
                continue
            n += 1
            g = (self.root / name / "case.gcode").read_text(encoding="utf-8")
            f, _ = chk.run(parse_i3(g), full=True, opts=c["opts"], dynamics=c["expect"].startswith("dynamics"))
            if not hit(f, {c["expect"]}):
                lost.append(name)
        return {"cases": n, "lost": lost}
