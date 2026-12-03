#!/usr/bin/env python3
# D5XSlicer (D5X-TC) - AP12 tool change counter for G-code ("Wechselzaehler").
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""Counts the tool changes of a D5X-TC G-code per layer and estimates the extra time and the waste
(prime pellets at the prime station, which Orca does not see because the T<n> macro does it).

    python gcode_stats.py <file.gcode> [--set filamentsatz.json] [--plan plan_result.json] [--json out.json]

--plan compares the per-layer tool sets with a d5x_cmyk_cli plan result (same model, same settings).
"""
import argparse
import json
import sys
from pathlib import Path

from cmyk_common import cost, gcode_stats

DEFAULT_COSTS = {"tool_change_s": 14.0, "prime_wipe_s": 3.0, "purge_mg_per_change": 13.0, "filament_eur_per_kg": 25.0}


def compare_with_plan(stats, plan):
    """Per layer: tool set of the G-code vs. the simulated tool set. Returns the mismatching layers."""
    mismatches = []
    sim_layers = plan["layers"]
    for i, (tools, sim) in enumerate(zip(stats["per_layer_tools"], sim_layers)):
        g = sorted(set(tools))
        s = sorted(set(sim["tools"]))
        if g != s:
            mismatches.append({"layer": i, "gcode": g, "plan": s})
    if len(stats["per_layer_tools"]) != len(sim_layers):
        mismatches.append({"layer": -1, "gcode": len(stats["per_layer_tools"]), "plan": len(sim_layers)})
    return mismatches


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("gcode")
    ap.add_argument("--set")
    ap.add_argument("--plan")
    ap.add_argument("--json")
    args = ap.parse_args()

    st = gcode_stats(args.gcode)
    costs = DEFAULT_COSTS
    if args.set:
        costs = json.loads(Path(args.set).read_text(encoding="utf-8"))["costs"]
    st["cost"] = cost(st["total_changes"], costs)
    if args.plan:
        plan = json.loads(Path(args.plan).read_text(encoding="utf-8"))
        st["plan_total_changes"] = plan.get("orca_order_changes", plan.get("total_changes"))
        st["plan_mismatching_layers"] = compare_with_plan(st, plan)
    c = st["cost"]
    print(f"layers {st['layer_count']}, tools {st['tools_used']}, tool changes {st['total_changes']} "
          f"(+{c['total_time_s'] / 3600:.2f} h incl. priming, {c['waste_g']:.1f} g prime pellets); "
          f"Orca estimate {st['orca_time_estimate']}")
    if args.plan:
        print(f"plan: {st['plan_total_changes']} changes, {len(st['plan_mismatching_layers'])} layers differ")
    if args.json:
        Path(args.json).write_text(json.dumps(st, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
