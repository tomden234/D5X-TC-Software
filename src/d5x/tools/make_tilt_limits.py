#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - bed tilt limits over the payload from the digital twin (work package AP10).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
r"""Bed tilt rate limit over the payload (mass of the printed part), computed with the twin (DT2 dynamics).

For each payload (mass, centre of mass height above the print surface and radius from the bed centre) the
largest bed tilt rate omega is searched (bisection) for which the bed motors stay within their limit
(twin: utilisation = |torque| x safety factor / available torque <= 1, available torque 0.7 x holding torque
up to the corner speed and ~1/n above it) while the bed tilts 0 -> 30 deg -> 0 in 4 directions (towards a leg, between two legs and 90 deg to both) with the
twin's Klipper-like planner. The tilt acceleration scales with the rate like in I1 dynamics.planner
(tilt_accel_max / tilt_rate_max, 80 / 8 = 10 1/s). The slider speed limit of the planner is lifted for the
search, so only the motors limit; the slicer applies the slider limit separately.

The slicer (d5x_tilt_slice, TiltDynamics.hpp: PayloadTable) uses the table as an upper bound of the bed
tilt rate: min(I1 tilt_rate_max, table value for the next grid point at or above the part mass, height
and radius).

    C:\dev\venvs\d5x\Scripts\python.exe src/d5x/tools/make_tilt_limits.py --out resources/d5x/machine/d5x_tilt_limits.json
"""
import argparse
import datetime
import json
import math
import sys
import time

import numpy as np

import d5x_twin
from d5x_twin import Kinematics, load_machine
from d5x_twin.dynamics import Dynamics
from d5x_twin.planner import plan
from d5x_twin.transforms import EZ, normal_to_ab, rot_tilt


def tilts(azimuths=(0.0, 90.0, 180.0, 270.0), tilt=30.0):
    # legs at 90 / 210 / 330 deg (3-fold symmetric): 90 = towards a leg, 270 = between two legs
    out = []
    for az in azimuths:
        a, b = normal_to_ab(rot_tilt(az, tilt) @ EZ)
        out.append((float(a), float(b)))
    return out


def peak_utilisation(kin, dyn, payload, rate, accel, dirs, dt):
    opts = {"tilt_rate_max": rate, "tilt_accel_max": accel, "slider_speed_max": 1e5}
    u = 0.0
    for a, b in dirs:
        path = [{"p": [0, 0, 10], "bed": [0, 0]}, {"p": [0, 0, 10], "bed": [a, b]}, {"p": [0, 0, 10], "bed": [0, 0]}]
        pl = plan(path, kin, opts)
        for smp in pl.samples(dt, both_sides=True):
            r = dyn.at(lambda s, k=smp.move: pl.config(k, s), smp.s, smp.sd, smp.sdd, 3, payload=payload, parts=("bed",))
            u = max(u, float(np.max(r["bed"]["utilisation"])))
    return u


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default="d5x_tilt_limits.json")
    ap.add_argument("--quick", action="store_true", help="small grid (tests)")
    ap.add_argument("--dt", type=float, default=0.2, help="sampling of the tilt manoeuvre (s)")
    ap.add_argument("--steps", type=int, default=9, help="bisection steps (0..40 deg/s)")
    a = ap.parse_args()
    t0 = time.time()
    machine = load_machine()
    kin = Kinematics(machine)
    dyn = Dynamics(kin)
    plan_lim = (machine.dynamics or {}).get("planner") or {}
    rate_i1 = float(plan_lim.get("tilt_rate_max", 8.0))
    acc_i1 = float(plan_lim.get("tilt_accel_max", 80.0))
    k_acc = acc_i1 / rate_i1
    dirs = tilts()
    if a.quick:
        masses, heights, radii = [0.0, 2.0], [0.0, 100.0], [0.0, 150.0]
    else:
        masses = [0.0, 0.5, 1.0, 2.0, 5.0, 10.0, 20.0]
        heights = [0.0, 100.0, 250.0]
        radii = [0.0, 150.0]
    rows = []
    for m in masses:
        for h in heights:
            for r in radii:
                payload = {"mass": m, "com_bed": [r, 0.0, h]} if m > 0 else None
                u_i1 = peak_utilisation(kin, dyn, payload, rate_i1, acc_i1, dirs, a.dt)
                lo, hi = 0.0, 40.0
                if peak_utilisation(kin, dyn, payload, 0.25, 0.25 * k_acc, dirs, a.dt) > 1.0:
                    lo = hi = 0.0
                else:
                    lo = 0.25
                    for _ in range(a.steps):
                        mid = 0.5 * (lo + hi)
                        if peak_utilisation(kin, dyn, payload, mid, mid * k_acc, dirs, a.dt) <= 1.0:
                            lo = mid
                        else:
                            hi = mid
                rows.append({"mass_kg": m, "com_height_mm": h, "com_radius_mm": r, "tilt_rate_max": round(lo, 3),
                             "tilt_accel_max": round(lo * k_acc, 2), "utilisation_at_i1_limits": round(u_i1, 4)})
                print(f"m {m:5.2f} kg h {h:5.1f} r {r:5.1f}: max {lo:6.2f} deg/s ({lo * k_acc:6.1f} deg/s2), "
                      f"utilisation at {rate_i1:g} deg/s: {u_i1:.3f}  [{time.time() - t0:.0f} s]", flush=True)
    info = dyn.info()
    out = {
        "schema": "d5x.tilt_limits",
        "version": "0.1",
        "generated": datetime.datetime.now().isoformat(timespec="seconds"),
        "generated_by": "src/d5x/tools/make_tilt_limits.py (AP10)",
        "twin_version": getattr(d5x_twin, "__version__", "?"),
        "machine": {"schema_version": machine.schema_version if hasattr(machine, "schema_version") else None,
                    "planner": plan_lim},
        "method": ("bisection of the bed tilt rate; bed tilts 0 -> 30 deg -> 0 in 4 directions (0, 90 = towards leg C, 180, 270 = between legs A and B) with the twin planner "
                   "(slider speed limit lifted), inverse dynamics of the bed with the payload as a point mass, "
                   "motor utilisation <= 1 (safety factor of the twin)"),
        "accel_per_rate": k_acc,
        "safety_factor": info.get("safety_factor"),
        "bed_drive": {k: (round(v, 6) if isinstance(v, float) else v) for k, v in info.get("drive_bed", {}).items()},
        "mass_source": info.get("mass_source"),
        "assumed": True,
        "note": "bed motor data are placeholders (DT1-F2: 45 Ncm, 1.5 A, 2.8 mH, assumed)",
        "rows": rows,
        "seconds": round(time.time() - t0, 1),
    }
    with open(a.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    print(f"wrote {a.out}: {len(rows)} rows in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
