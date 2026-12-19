#!/usr/bin/env python3
# D5XSlicer (DTC) - one command that brings every file derived from the machine description I1 up to date.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Usage (from the repository root):
    python src/d5x/tools/update_machine.py            update all derived files, print a report
    python src/d5x/tools/update_machine.py --check    change nothing, exit 1 if a derived file is stale

When the final parts are known (dimensions, motors, hotend), only resources/d5x/machine/d5x_machine.json
(interface I1) is edited. This command then
  1. checks I1 against resources/d5x/machine/schema.json (needs the Python package jsonschema),
  2. writes bed shape, height, bed model, texture and cover image (make_profile_assets.py),
  3. writes the speed and acceleration limits of the printer profile from I1 dynamics.planner and printing:
       machine:  machine_max_speed_x/y, machine_max_acceleration_x/y/extruding/travel, machine_max_jerk_x/y
       process:  travel speed and accelerations, print speeds derived from the hotend flow (Orca then slows
                 every line down to the filament's max volumetric speed, so printing follows the material flow)
       filament: filament_max_volumetric_speed per material, capped by the hotend limit,
  4. reports which tilt functions I1 allows. The slicer reads that itself at start-up
     (src/d5x/MachineFeatures.hpp): "5 Axes" tab, rail button, start page card, angles in the printer hub.
A restart of D5XSlicer then picks everything up; the C++ code reads I1 at run time and needs no rebuild.
"""
import argparse
import importlib.util
import json
import math
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
MACHINE_DIR = REPO / "resources" / "d5x" / "machine"
I1_PATH = MACHINE_DIR / "d5x_machine.json"
SCHEMA_PATH = MACHINE_DIR / "schema.json"
VENDOR = REPO / "resources" / "profiles" / "D5X"
MACHINE_COMMON = VENDOR / "machine" / "fdm_machine_d5x_common.json"
MACHINE_NOZZLE = VENDOR / "machine" / "DTC (5X) 0.4 nozzle.json"   # Name seit der Umbenennung "DTC (5X)"; Bezugsduese 0,4 fuer die Prozessgeschwindigkeiten
PROCESS_COMMON = VENDOR / "process" / "fdm_process_d5x_common.json"
FILAMENT_DIR = VENDOR / "filament"

FILAMENT_VARIANTS = 6   # Orca's "Generic ... @System" filaments list six extruder variants
# Process features whose speed follows the flow: key -> line width key (percent of the nozzle).
FLOW_SPEEDS = {
    "inner_wall_speed": "inner_wall_line_width",
    "sparse_infill_speed": "sparse_infill_line_width",
    "internal_solid_infill_speed": "internal_solid_infill_line_width",
    "support_speed": "support_line_width",
}


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def dump_profile(data):
    """Orca profile format: tab indent, CRLF like the working copy (git stores LF)."""
    return (json.dumps(data, indent="\t", ensure_ascii=False) + "\n").replace("\n", "\r\n").encode("utf-8")


def features(i1):
    """Same rule as MachineFeatures::load() in src/d5x/MachineFeatures.hpp."""
    bed = i1.get("bed", {})
    return {
        "bed_tilt": bed.get("kinematics", "3-PRS") != "fixed" and float(bed.get("tilt_max", 0.0)) > 0.0,
        "head_tilt": bool(i1.get("hexapod", {}).get("head_tilt_enabled", True)),
    }


def validate(i1):
    try:
        import jsonschema
    except ImportError:
        return ["jsonschema not installed, schema check skipped"], []
    errors = sorted(jsonschema.Draft202012Validator(load_json(SCHEMA_PATH)).iter_errors(i1), key=lambda e: list(e.path))
    return [], [f"I1 /{'/'.join(map(str, e.path))}: {e.message}" for e in errors]


def num(value):
    """Number as Orca profiles write it."""
    value = float(value)
    return str(int(value)) if value == int(value) else f"{value:g}"


def percent_width(text, nozzle):
    text = str(text)
    return float(text[:-1]) / 100.0 * nozzle if text.endswith("%") else float(text)


def flow_speed(flow, layer, width, vmax):
    """mm/s at which a line of layer x width uses the given flow, rounded down to 10 mm/s."""
    return min(vmax, math.floor(flow / (layer * width) / 10.0) * 10.0)


def profile_targets(i1):
    """{path: {key: value}} of every profile value that comes from I1."""
    planner = i1["dynamics"]["planner"]
    vmax, amax, scv = float(planner["max_velocity"]), float(planner["max_accel"]), float(planner["square_corner_velocity"])
    printing = i1.get("printing")

    machine = load_json(MACHINE_COMMON)
    def same(key, value):
        return [num(value)] * len(machine[key])
    targets = {MACHINE_COMMON: {
        "machine_max_speed_x": same("machine_max_speed_x", vmax),
        "machine_max_speed_y": same("machine_max_speed_y", vmax),
        "machine_max_acceleration_x": same("machine_max_acceleration_x", amax),
        "machine_max_acceleration_y": same("machine_max_acceleration_y", amax),
        "machine_max_acceleration_extruding": same("machine_max_acceleration_extruding", amax),
        "machine_max_acceleration_travel": same("machine_max_acceleration_travel", amax),
        "machine_max_jerk_x": same("machine_max_jerk_x", scv),
        "machine_max_jerk_y": same("machine_max_jerk_y", scv),
    }}

    process = load_json(PROCESS_COMMON)
    p = {
        "travel_speed": num(vmax),
        "travel_acceleration": num(amax),
        "default_acceleration": num(amax / 2),
        "inner_wall_acceleration": num(amax / 2),
        "outer_wall_acceleration": num(amax / 4),
        "top_surface_acceleration": num(amax / 4),
    }
    if printing:
        nozzle = float(load_json(MACHINE_NOZZLE)["nozzle_diameter"][0])
        layer = float(process["layer_height"])
        flow = float(printing["max_volumetric_speed"])
        for key, width_key in FLOW_SPEEDS.items():
            p[key] = num(flow_speed(flow, layer, percent_width(process[width_key], nozzle), vmax))
        outer = flow_speed(flow, layer, percent_width(process["outer_wall_line_width"], nozzle), vmax)
        top = flow_speed(flow, layer, percent_width(process["top_surface_line_width"], nozzle), vmax)
        p["outer_wall_speed"] = num(min(outer, float(printing.get("outer_wall_speed_max", outer))))
        p["top_surface_speed"] = num(min(top, float(printing.get("top_surface_speed_max", top))))
        p["gap_infill_speed"] = p["top_surface_speed"]
        if "first_layer_speed" in printing:
            first = float(printing["first_layer_speed"])
            p["initial_layer_speed"] = num(first)
            p["initial_layer_infill_speed"] = num(min(vmax, 2 * first))
        if "first_layer_acceleration" in printing:
            p["initial_layer_acceleration"] = num(min(amax, float(printing["first_layer_acceleration"])))
        if "travel_acceleration" in printing:
            p["travel_acceleration"] = num(min(amax, float(printing["travel_acceleration"])))
    targets[PROCESS_COMMON] = p

    if printing:
        cap = float(printing["max_volumetric_speed"])
        for path in sorted(FILAMENT_DIR.glob("*.json")):
            material = load_json(path)["name"].split(" @")[0].removeprefix("Generic ").strip()
            flow = printing["material_volumetric_speed"].get(material)
            if flow is not None:
                targets[path] = {"filament_max_volumetric_speed": [num(min(cap, float(flow)))] * FILAMENT_VARIANTS}
    return targets


def sync_profiles(i1, check):
    """Returns [(file name, key, old, new)] of every value that differs."""
    changes = []
    for path, values in profile_targets(i1).items():
        data = load_json(path)
        diff = [(path.name, k, data.get(k), v) for k, v in values.items() if data.get(k) != v]
        if diff and not check:
            data.update(values)
            path.write_bytes(dump_profile(data))
        changes += diff
    return changes


def import_tool(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def short(value):
    if isinstance(value, list):
        return value[0] + (f" (x{len(value)})" if len(value) > 1 else "") if value else "[]"
    return str(value)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="change nothing, exit 1 if a derived file is stale")
    parser.add_argument("--no-cover", action="store_true", help="do not rewrite the cover PNG")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")

    i1 = load_json(I1_PATH)
    notes, errors = validate(i1)
    for n in notes:
        print("NOTE ", n)
    for e in errors:
        print("ERROR", e)
    if errors:
        print("update_machine: I1 is not valid, nothing changed")
        return 2

    print(f"I1 {i1['machine']} schema {i1['schema_version']}: {i1['cad_revision']}")
    planner = i1["dynamics"]["planner"]
    print(f"  planner: {num(planner['max_velocity'])} mm/s, {num(planner['max_accel'])} mm/s^2, "
          f"corner {num(planner['square_corner_velocity'])} mm/s" + ("  (assumed)" if planner.get("assumed") else ""))
    if "printing" in i1:
        pr = i1["printing"]
        print(f"  hotend {pr.get('hotend', '?')}: {num(pr['max_volumetric_speed'])} mm^3/s; materials " +
              ", ".join(f"{k} {num(v)}" for k, v in pr["material_volumetric_speed"].items()))
    f = features(i1)
    print(f"  tilting: bed {'on' if f['bed_tilt'] else 'off'}, head {'on' if f['head_tilt'] else 'off'} "
          f"-> '5 Axes' tab {'shown' if f['bed_tilt'] or f['head_tilt'] else 'hidden'}")

    assets = import_tool("make_profile_assets").main((["--check"] if args.check else []) + (["--no-cover"] if args.no_cover else []))

    changes = sync_profiles(i1, args.check)
    for name, key, old, new in changes:
        print(f"  {'STALE' if args.check else 'set  '} {name}: {key} {short(old)} -> {short(new)}")
    print(f"profile limits: {len(changes)} value(s) {'differ' if args.check else 'written'}" if changes else "profile limits: OK")

    if f["bed_tilt"]:
        print("NOTE  bed tilting is on: run make_tilt_limits.py and use the tilt code of branch archiv-kippen")

    stale = args.check and (assets != 0 or bool(changes))
    print("update_machine: " + ("stale, run python src/d5x/tools/update_machine.py" if stale else
                                "OK" if args.check else "done, restart D5XSlicer"))
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
