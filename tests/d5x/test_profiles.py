# D5XSlicer (DTC) - checks of the DTC printer profile (resources/profiles/D5X) without building Orca.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Run from the repository root (Python 3.9+, pytest):

    python -m pytest -p no:cacheprovider tests/d5x

Optional: set D5X_I1_SOURCE to the original d5x_machine.json of the Digital Twin (DT1) to check
that resources/d5x/machine/d5x_machine.json is an unchanged copy of interface I1.

What is checked (Orca itself cannot be built on the project laptop, see docs/d5x/BUILD.md):
  * JSON validity, index <-> files, inheritance (incl. OrcaFilamentLibrary), ids
  * Orca's own profile rules (scripts/orca_profile_tool.py, the CI "Check profiles" logic)
  * machine data against I1: round bed as a circle Orca detects, height 500, 8 printing tools
  * Klipper flavour, tool changer flags, macro-only custom G-code, no prime tower
  * temperature limits: bed <= 120 C, chamber <= I1 chamber.temperature_max (INDX ambient limit)
  * every key is a known Orca option of the right preset type, G-code templates are well formed
  * bed model / texture / cover image exist, plate diameter and texture match I1
"""
import importlib.util
import io
import json
import math
import os
import re
import struct
import contextlib
from collections import Counter
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
PROFILES = REPO / "resources" / "profiles"
VENDOR = "D5X"
VENDOR_DIR = PROFILES / VENDOR
OFL = "OrcaFilamentLibrary"
I1_PATH = REPO / "resources" / "d5x" / "machine" / "d5x_machine.json"
PRINT_CONFIG_CPP = REPO / "src" / "libslic3r" / "PrintConfig.cpp"
PRESET_CPP = REPO / "src" / "libslic3r" / "Preset.cpp"
GCODE_CPP = REPO / "src" / "libslic3r" / "GCode.cpp"
MATERIAL_CPP = REPO / "src" / "libslic3r" / "MaterialType.cpp"

MACHINE = "DTC (5X) 0.4 nozzle"
MACHINE_MIXED = "DTC (5X) Mixed nozzles"      # AP11: different nozzles per tool (tests/d5x/test_multinozzle_profiles.py)
MACHINE_MODEL = "DTC (5X)"
TOOLS = 8
# slicer extruder 1..8 = dock T0-T3, T6-T9 (T4 empty, T5 pen), written out in the G-code templates
DOCKS = [0, 1, 2, 3, 6, 7, 8, 9]
DOCK_EXPR = "{{if {0} < 4}}{{{0}}}{{else}}{{{0} + 2}}{{endif}}"
BED_MAX_TEMP = 120          # KONTEXT.md / AP1 prompt: heated bed up to 120 C (not part of I1)
PROCESS_LAYER_HEIGHTS = {"0.12mm Fine @DTC (5X)": 0.12, "0.20mm Standard @DTC (5X)": 0.20,
                         "0.28mm Extra Draft @DTC (5X)": 0.28}
PROCESS_MIXED = {"0.12mm Mixed Detail @DTC (5X)": 0.12, "0.20mm Mixed Infill @DTC (5X)": 0.20}   # AP11
FILAMENT_TYPES = {"PLA", "PETG", "ABS", "ASA", "PA-CF"}
CUSTOM_GCODE_KEYS = ("machine_start_gcode", "machine_end_gcode", "change_filament_gcode",
                     "before_layer_change_gcode", "layer_change_gcode", "machine_pause_gcode")
LEGACY_RENAMES = {"chamber_temperatures": "chamber_temperature"}   # PrintConfigDef::handle_legacy


# ------------------------------------------------------------------------------------------------
# helpers
# ------------------------------------------------------------------------------------------------
def load_json(path):
    """JSON with duplicate-key detection (the loader would silently keep one of them)."""
    def no_dupes(pairs):
        keys = [k for k, _ in pairs]
        dupes = [k for k, n in Counter(keys).items() if n > 1]
        assert not dupes, f"{path}: duplicate keys {dupes}"
        return dict(pairs)
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=no_dupes)


def load_bundle(vendor):
    """{type: {name: data}} for every preset the <vendor>.json index lists."""
    index = load_json(PROFILES / f"{vendor}.json")
    out = {"machine_model": {}, "machine": {}, "process": {}, "filament": {}}
    for section in out:
        for entry in index.get(section + "_list", []):
            data = load_json(PROFILES / vendor / entry["sub_path"])
            out[section][data["name"]] = data
    return out


@pytest.fixture(scope="session")
def bundle():
    return load_bundle(VENDOR)


@pytest.fixture(scope="session")
def ofl():
    return load_bundle(OFL)


@pytest.fixture(scope="session")
def i1():
    return load_json(I1_PATH)


def resolve(name, ptype, bundle, ofl, chain=None):
    """Composed config like PresetBundle: parent first, own keys win. Filaments fall back to OFL."""
    chain = [] if chain is None else chain
    assert name not in chain, f"inheritance cycle {chain + [name]}"
    chain.append(name)
    presets = bundle[ptype]
    if name not in presets and ptype == "filament":
        presets = ofl["filament"]
    assert name in presets, f"{ptype} preset '{name}' not found (chain {chain})"
    data = presets[name]
    config = {}
    if data.get("inherits"):
        parent_bundle = bundle if presets is bundle[ptype] else ofl
        config.update(resolve(data["inherits"], ptype, parent_bundle, ofl, chain))
    for key, value in data.items():
        config[LEGACY_RENAMES.get(key, key)] = value
    return config


def as_list(value):
    return value if isinstance(value, list) else [value]


def first(value):
    return as_list(value)[0]


def cpp_string_list(source, start_pattern):
    """Quoted strings of a C++ brace initializer that starts at start_pattern."""
    m = re.search(start_pattern, source)
    assert m, f"pattern {start_pattern!r} not found"
    depth, i = 0, source.index("{", m.start())
    for j in range(i, len(source)):
        if source[j] == "{":
            depth += 1
        elif source[j] == "}":
            depth -= 1
            if depth == 0:
                body = source[i:j]
                break
    body = re.sub(r"//[^\n]*|/\*.*?\*/", "", body, flags=re.DOTALL)
    return set(re.findall(r'"([^"\n]+)"', body))


def import_file(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def tool():
    return import_file("orca_profile_tool", REPO / "scripts" / "orca_profile_tool.py")


# ------------------------------------------------------------------------------------------------
# files, index, inheritance
# ------------------------------------------------------------------------------------------------
def test_all_json_files_valid():
    files = [PROFILES / f"{VENDOR}.json"] + sorted(VENDOR_DIR.rglob("*.json"))
    assert len(files) >= 12
    for path in files:
        assert isinstance(load_json(path), dict), path


def test_vendor_index(bundle):
    index = load_json(PROFILES / f"{VENDOR}.json")
    assert index["name"] == VENDOR
    assert re.fullmatch(r"\d+\.\d+\.\d+\.\d+", index["version"]), index["version"]
    listed = {entry["sub_path"] for s in ("machine_model", "machine", "process", "filament")
              for entry in index[s + "_list"]}
    on_disk = {p.relative_to(VENDOR_DIR).as_posix() for sub in ("machine", "process", "filament")
               for p in (VENDOR_DIR / sub).glob("*.json")}
    assert listed == on_disk
    for section in ("machine_model", "machine", "process", "filament"):
        for entry in index[section + "_list"]:
            data = load_json(VENDOR_DIR / entry["sub_path"])
            assert data["name"] == entry["name"]
            assert data["type"] == section


def test_inheritance_resolves(bundle, ofl):
    for ptype in ("machine", "process", "filament"):
        for name in bundle[ptype]:
            resolve(name, ptype, bundle, ofl)
    for name, data in bundle["filament"].items():
        if name.startswith("Generic "):   # the Prusament presets are self-contained
            assert data["inherits"].endswith(" @System"), f"{name} should inherit an Orca generic"
            assert data["inherits"] in ofl["filament"]


def test_expected_presets(bundle):
    assert set(bundle["machine_model"]) == {MACHINE_MODEL}
    # Wahl 18.12. (Frage 6 A): nur "Mixed nozzles" zur Auswahl; das 0.4-Profil und seine Prozesse bleiben als Basis-Presets
    assert {n for n, d in bundle["machine"].items() if d.get("instantiation") == "true"} == {MACHINE_MIXED}
    assert bundle["machine"][MACHINE]["instantiation"] == "false"
    inst = {n for n, d in bundle["process"].items() if d.get("instantiation") == "true"}
    assert not inst & set(PROCESS_LAYER_HEIGHTS) and set(PROCESS_MIXED) <= inst
    assert all(bundle["process"][n]["compatible_printers"] == [MACHINE_MIXED] for n in inst)
    assert {n for n, d in bundle["filament"].items() if d.get("instantiation") == "true"} == {
        *bundle["machine_model"][MACHINE_MODEL]["default_materials"].split(";")}
    assert {f"Generic {t} @DTC (5X)" for t in FILAMENT_TYPES} <= set(bundle["filament"])


# ------------------------------------------------------------------------------------------------
# machine against I1
# ------------------------------------------------------------------------------------------------
@pytest.fixture(scope="session")
def machine(bundle, ofl):
    return resolve(MACHINE, "machine", bundle, ofl)


def parse_points(points):
    out = []
    for p in points:
        x, y = p.split("x")
        out.append((float(x), float(y)))
    return out


def fit_circle(points):
    """Algebraic least-squares circle (Kasa); returns (cx, cy, r)."""
    n = len(points)
    sx = sum(p[0] for p in points); sy = sum(p[1] for p in points)
    sxx = sum(p[0] ** 2 for p in points); syy = sum(p[1] ** 2 for p in points)
    sxy = sum(p[0] * p[1] for p in points)
    sz = [p[0] ** 2 + p[1] ** 2 for p in points]
    szx = sum(z * p[0] for z, p in zip(sz, points)); szy = sum(z * p[1] for z, p in zip(sz, points))
    a = [[sxx, sxy, sx], [sxy, syy, sy], [sx, sy, n]]
    b = [szx, szy, sum(sz)]

    def det(m):
        return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
                - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
                + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))
    d = det(a)
    sol = []
    for col in range(3):
        m = [row[:] for row in a]
        for r in range(3):
            m[r][col] = b[r]
        sol.append(det(m) / d)
    cx, cy = sol[0] / 2, sol[1] / 2
    return cx, cy, math.sqrt(sol[2] + cx ** 2 + cy ** 2)


def test_printable_area_is_circle_d420(machine, i1):
    pts = parse_points(machine["printable_area"])
    diameter = i1["build_volume"]["diameter"]
    assert i1["build_volume"]["shape"] == "cylinder"
    assert len(pts) >= 72
    radii = [math.hypot(x, y) for x, y in pts]
    assert all(abs(2 * r - diameter) <= 0.5 for r in radii), (min(radii), max(radii))
    assert abs(sum(p[0] for p in pts) / len(pts)) < 0.01 and abs(sum(p[1] for p in pts) / len(pts)) < 0.01
    area2 = sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(len(pts)))
    assert area2 > 0, "Orca expects a counter-clockwise bed polygon (BuildVolume asserts it)"
    # Orca BuildVolume::BuildVolume(): circle if every vertex is within 0.005 mm of the fitted
    # circle and no edge midpoint undercuts it by more than 3 mm; otherwise "Convex" (not round).
    cx, cy, r = fit_circle(pts)
    assert abs(cx) < 1e-3 and abs(cy) < 1e-3 and abs(2 * r - diameter) < 1e-3
    prev = pts[-1]
    for p in pts:
        assert abs(math.hypot(p[0] - cx, p[1] - cy) - r) <= 0.005
        mid = ((prev[0] + p[0]) / 2, (prev[1] + p[1]) / 2)
        assert r - math.hypot(mid[0] - cx, mid[1] - cy) <= 3.0
        prev = p
    # angular spacing must be uniform (exactly what BedShapePanel writes)
    angles = sorted(math.atan2(y, x) % (2 * math.pi) for x, y in pts)
    steps = [b - a for a, b in zip(angles, angles[1:])]
    assert max(steps) - min(steps) < 1e-4


def test_printable_height_from_i1(machine, i1):
    assert float(machine["printable_height"]) == float(i1["build_volume"]["height"]) == 500.0


def test_eight_tools(machine, i1, bundle):
    printing = [t for t in i1["tools"] if t.get("kind") not in ("empty", "pen")]
    assert [t["name"] for t in printing] == [f"T{d}" for d in DOCKS]
    assert as_list(machine["nozzle_diameter"]) == ["0.4"] * TOOLS
    assert as_list(machine["extruder_offset"]) == ["0x0"] * TOOLS, "offsets are placeholders until AP2 calibration"
    for i, tool in enumerate(i1["tools"]):
        assert tool["offset"] == [0.0, 0.0, 0.0] and tool.get("assumed") is True
    per_tool = ("min_layer_height", "max_layer_height", "extruder_colour", "nozzle_type", "retraction_length",
                "retraction_speed", "deretraction_speed", "retraction_minimum_travel", "retract_before_wipe",
                "retract_when_changing_layer", "retract_length_toolchange", "retract_restart_extra",
                "retract_restart_extra_toolchange", "wipe", "z_hop", "z_hop_types")
    for key in per_tool:
        assert len(as_list(machine[key])) == TOOLS, key
    for key in [k for k in machine if k.startswith("machine_max_")]:
        assert len(as_list(machine[key])) == 2 * TOOLS, f"{key}: (normal, silent) pair per tool"
    assert len(as_list(machine["extruder_colour"])) == len(set(as_list(machine["extruder_colour"])))


def test_klipper_tool_changer_flags(machine):
    assert machine["gcode_flavor"] == "klipper"
    assert machine["printer_structure"] == "delta"
    assert machine["single_extruder_multi_material"] == "0", "INDX = real tool changer, not one extruder"
    assert machine["manual_filament_change"] == "0"
    assert machine["use_relative_e_distances"] == "1"
    assert machine["purge_in_prime_tower"] == "0"
    assert machine["printer_model"] == MACHINE_MODEL


def test_by_object_clearance_is_conservative(machine):
    # DT1: INDX body is about 3.2-3.8 mm above the nozzle tip -> by-object printing must reject
    # every object (except the last) that is taller than 3 mm.
    assert float(machine["extruder_clearance_height_to_rod"]) <= 3.0
    assert float(machine["extruder_clearance_height_to_lid"]) <= 3.0


# ------------------------------------------------------------------------------------------------
# custom G-code
# ------------------------------------------------------------------------------------------------
MOTION = re.compile(r"^\s*(G0|G1|G2|G3|G28|G29|G30|G43(\.\d)?|G49)\b", re.IGNORECASE)


def gcode_lines(text):
    return [ln for ln in text.split("\n") if ln.strip() and not ln.strip().startswith(";")]


def test_custom_gcode_only_macro_calls(machine):
    for key in CUSTOM_GCODE_KEYS:
        for line in gcode_lines(machine[key]):
            assert not MOTION.match(line), f"{key}: embedded move '{line}'"
    start = gcode_lines(machine["machine_start_gcode"])
    assert any(ln.startswith("PRINT_START ") for ln in start)
    assert gcode_lines(machine["machine_end_gcode"]) == ["PRINT_END"]
    change = gcode_lines(machine["change_filament_gcode"])
    dock = DOCK_EXPR.format("next_extruder")
    assert change[0] == "T" + dock and len(change) == 2
    assert change[1].startswith(f"D5X_PRIME_STATION TOOL={dock} ")  # AP13
    assert gcode_lines(machine["machine_pause_gcode"]) == ["PAUSE"]


def test_start_gcode_parameters_and_limits(machine, i1):
    start = machine["machine_start_gcode"]
    chamber_max = int(i1["chamber"]["temperature_max"])
    assert chamber_max <= 55
    assert f"CHAMBER={{min(overall_chamber_temperature, {chamber_max})}}" in start
    assert f"BED={{min(bed_temperature_initial_layer_single, {BED_MAX_TEMP})}}" in start
    # issue #147, 14: warm prints wait for the chamber and let the plate even out; PLA and PETG do not wait
    warm = "{{if overall_chamber_temperature >= 40}}{}{{else}}0{{endif}}"
    assert f" CHAMBER_WAIT={warm.format(1)} BED_SOAK={warm.format(3)} " in start
    assert f"TOOL={DOCK_EXPR.format('initial_tool')} " in start
    for i, dock in enumerate(DOCKS):
        assert f"{{if is_extruder_used[{i}] and initial_tool != {i}}},{dock}{{endif}}" in start


def orca_changes_tool(custom_gcode, next_extruder, prefix="T"):
    """Port of GCode.cpp custom_gcode_changes_tool(): True if the custom G-code itself selects
    the next tool, so Orca does not append its own T<n>."""
    ok, from_pos = False, 0
    while True:
        pos = custom_gcode.find(prefix, from_pos)
        if pos < 0 or pos + 1 == len(custom_gcode):
            break
        from_pos = pos + 1
        line_start = custom_gcode.rfind("\n", 0, pos) + 1
        if custom_gcode[line_start:pos].strip():
            continue
        m = re.match(r"\s*(\d+)", custom_gcode[from_pos:])
        if m:
            ok = int(m.group(1)) == next_extruder
    return ok


def test_tool_change_is_recognised_by_orca(machine):
    template = machine["change_filament_gcode"]
    for prev in range(-1, TOOLS):
        for nxt in range(TOOLS):
            if prev == nxt:
                continue
            text = render_template(template, change_values(prev, nxt))
            # GCode.cpp compares with the dock number; a mismatch gives the "double T"
            assert orca_changes_tool(text, DOCKS[nxt]), f"Orca would add a second T{DOCKS[nxt]}"
            assert not orca_changes_tool(text, DOCKS[(nxt + 1) % TOOLS])


@pytest.fixture(scope="session")
def known_identifiers():
    names = orca_option_names(PRINT_CONFIG_CPP.read_text(encoding="utf-8"))
    gcode = GCODE_CPP.read_text(encoding="utf-8")
    names |= set(re.findall(r'(?:placeholder_parser\(\)\.set|set_key_value)\(\s*"([A-Za-z0-9_]+)"', gcode))
    keywords = {"if", "elsif", "else", "endif", "and", "or", "not", "true", "false", "min", "max",
                "int", "round", "digits", "zdigits", "is_nil", "one_of", "interpolate_table", "local",
                "global", "size", "empty", "filament_extruder_id"}
    return names | keywords


def template_identifiers(text):
    idents = []
    for block in re.findall(r"\{([^{}]*)\}", text):
        block = re.sub(r'"[^"]*"', "", block)
        idents += re.findall(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", block)
    idents += re.findall(r"\[([A-Za-z_][A-Za-z0-9_]*)(?:_\d+)?\]", text)
    return idents


def test_gcode_templates_well_formed(machine, known_identifiers):
    for key in CUSTOM_GCODE_KEYS:
        text = machine[key]
        depth = 0
        for ch in text:
            depth += {"{": 1, "}": -1}.get(ch, 0)
            assert 0 <= depth <= 1, f"{key}: nested or unbalanced braces"
        assert depth == 0, key
        ifs = len(re.findall(r"\{if\b", text))
        assert ifs == len(re.findall(r"\{endif\}", text)), f"{key}: unbalanced if/endif"
        unknown = sorted(set(template_identifiers(text)) - known_identifiers)
        assert not unknown, f"{key}: unknown placeholders {unknown}"


def render_template(text, values):
    """Tiny stand-in for Orca's PlaceholderParser, enough for this profile's templates:
    (nested) {if cond}...{else}...{endif}, {expression} and [variable]. Expressions use the same
    syntax in Python for what the profile needs (indexing, min/max, +, and/or/not)."""
    env = dict(values, min=min, max=max)

    def evaluate(expr):
        return eval(expr, {"__builtins__": {}}, env)  # test-only, fixed templates from this repo

    out, active = [], [True]
    for i, part in enumerate(re.split(r"\{([^{}]*)\}", text)):
        if i % 2 == 0:
            out.append(part if active[-1] else "")
        elif part.startswith("if "):
            active.append(active[-1] and bool(evaluate(part[3:])))
        elif part == "else":
            active[-1] = active[-2] and not active[-1]
        elif part == "endif":
            active.pop()
        elif active[-1]:
            out.append(str(evaluate(part)))
    return re.sub(r"\[([A-Za-z_][A-Za-z0-9_]*)\]", lambda m: str(env[m.group(1)]), "".join(out))


def change_values(prev, nxt, layer=12):
    return {"previous_extruder": prev, "next_extruder": nxt, "layer_num": layer, "toolchange_z": 2.6,
            "first_layer_temperature": [220] * 8, "temperature": [215] * 8,
            "filament_minimal_purge_on_wipe_tower": [10.5] * 8, "filament_type": ["PETG"] * 8}


def start_values(**overrides):
    used = [False] * TOOLS
    used[0] = used[3] = True
    temps = [220, 200, 200, 255, 200, 200, 200, 200]
    values = {"total_layer_count": 250, "bed_temperature_initial_layer_single": 55,
              "overall_chamber_temperature": 0, "initial_tool": 0, "first_layer_temperature": temps,
              "is_extruder_used": used, "first_layer_print_min": [-40.5, -35.2],
              "first_layer_print_max": [40.5, 35.2], "year": 2026, "month": 12, "day": 3,
              "filament_minimal_purge_on_wipe_tower": [10.5] * 8, "filament_type": ["PLA"] * 8}
    values.update(overrides)
    return values


def print_start_line(machine, **overrides):
    rendered = render_template(machine["machine_start_gcode"], start_values(**overrides))
    assert "{" not in rendered and "}" not in rendered
    return [ln for ln in rendered.split("\n") if ln.startswith("PRINT_START ")][0]


def test_rendered_start_gcode(machine):
    # The example of docs/d5x/KLIPPER_MAKROS.md: PLA on T0, PETG on T3.
    assert print_start_line(machine) == ("PRINT_START BED=55 CHAMBER=0 CHAMBER_WAIT=0 BED_SOAK=0 "
                                         "EXTRUDER=220 TOOL=0 TOOLS=0,3 PRINT_MIN=-40.5,-35.2 "
                                         "PRINT_MAX=40.5,35.2 DATE=20261203")
    asa = print_start_line(machine, overall_chamber_temperature=50)
    assert " CHAMBER=50 CHAMBER_WAIT=1 BED_SOAK=3 " in asa
    last = print_start_line(machine, initial_tool=7, is_extruder_used=[False] * 7 + [True])
    assert " TOOL=9 TOOLS=9 " in last
    # AP13: one tool only = primed in the start G-code; with more tools the change G-code does it.
    assert "D5X_PRIME_STATION" not in render_template(machine["machine_start_gcode"], start_values())
    one = render_template(machine["machine_start_gcode"], start_values(is_extruder_used=[True] + [False] * 7))
    assert gcode_lines(one)[-1] == "D5X_PRIME_STATION TOOL=0 TEMP=220 MM3=10.5 TYPE=PLA"
    # The limits clamp too hot requests (user-edited filaments).
    line = print_start_line(machine, bed_temperature_initial_layer_single=130, overall_chamber_temperature=70)
    assert "BED=120 " in line and "CHAMBER=55 " in line
    rendered = render_template(machine["layer_change_gcode"], {"layer_num": 4, "layer_z": 1.0})
    assert "SET_PRINT_STATS_INFO CURRENT_LAYER=5" in rendered
    rendered = render_template(machine["change_filament_gcode"], change_values(0, 4))
    assert gcode_lines(rendered) == ["T6", "D5X_PRIME_STATION TOOL=6 TEMP=215 MM3=10.5 TYPE=PETG"]


# ------------------------------------------------------------------------------------------------
# processes and filaments
# ------------------------------------------------------------------------------------------------
def test_processes(bundle, ofl, machine):
    lo = max(float(v) for v in as_list(machine["min_layer_height"]))
    hi = min(float(v) for v in as_list(machine["max_layer_height"]))
    for name, height in PROCESS_LAYER_HEIGHTS.items():
        cfg = resolve(name, "process", bundle, ofl)
        assert float(cfg["layer_height"]) == pytest.approx(height)
        assert lo <= height <= hi
        assert lo <= float(cfg["initial_layer_print_height"]) <= hi
        assert cfg["enable_prime_tower"] == "0", "R1: no prime tower, fixed prime station"
        assert cfg["exclude_object"] == "1"
        assert cfg["print_sequence"] == "by layer"
        assert cfg["compatible_printers"] == [MACHINE]


@pytest.fixture(scope="session")
def material_chamber_ranges():
    rows = re.findall(r'\{"([^"]+)",\s*(\d+),\s*(\d+),\s*(\d+),\s*(\d+),',
                      MATERIAL_CPP.read_text(encoding="utf-8"))
    return {name: (int(cmin), int(cmax)) for name, _t0, _t1, cmin, cmax in rows}


def test_filaments(bundle, ofl, i1, material_chamber_ranges):
    chamber_max = int(i1["chamber"]["temperature_max"])
    seen_types = set()
    for name, data in bundle["filament"].items():
        if data.get("instantiation") != "true":
            continue
        cfg = resolve(name, "filament", bundle, ofl)
        ftype = first(cfg["filament_type"])
        seen_types.add(ftype)
        assert data["compatible_printers"] == [MACHINE_MIXED]
        # temperatures come from Orca's generic profiles, D5X does not override them
        for key in ("nozzle_temperature", "nozzle_temperature_initial_layer", "hot_plate_temp",
                    "hot_plate_temp_initial_layer"):
            assert key not in data or not name.startswith("Generic "), f"{name}: {key} should be inherited"
        for key in ("hot_plate_temp", "hot_plate_temp_initial_layer"):
            assert 0 < int(first(cfg[key])) <= BED_MAX_TEMP, (name, key)
        chamber = int(first(cfg["chamber_temperature"]))
        assert 0 <= chamber <= chamber_max, f"{name}: chamber {chamber} above INDX-safe limit {chamber_max}"
        if name.startswith("Generic "):
            cmin, cmax = material_chamber_ranges[ftype]
            assert chamber <= cmax and (chamber == 0 or chamber >= cmin), (name, chamber, cmin, cmax)
    assert FILAMENT_TYPES <= seen_types


def test_default_references(bundle, machine):
    model = bundle["machine_model"][MACHINE_MODEL]
    for material in model["default_materials"].split(";"):
        assert material in bundle["filament"], material
    assert machine["default_print_profile"] in bundle["process"]
    for f in as_list(machine["default_filament_profile"]):
        assert f in bundle["filament"]
    assert model["nozzle_diameter"] == bundle["machine"][MACHINE_MIXED]["printer_variant"]
    for key in ("bed_model", "bed_texture"):
        assert (VENDOR_DIR / model[key]).is_file(), model[key]
    assert (VENDOR_DIR / f"{MACHINE_MODEL}_cover.png").is_file()


# ------------------------------------------------------------------------------------------------
# keys are real Orca options of the right preset type
# ------------------------------------------------------------------------------------------------
META = {"type", "name", "inherits", "from", "setting_id", "filament_id", "instantiation", "renamed_from",
        "compatible_printers", "compatible_printers_condition", "compatible_prints",
        "compatible_prints_condition", "description",
        "filament_settings_id", "bed_type"}   # preset export leftovers Orca ignores
MODEL_KEYS = {"type", "name", "model_id", "nozzle_diameter", "machine_tech", "family", "bed_model",
              "bed_texture", "hotend_model", "default_materials"}


def orca_option_names(pcfg):
    """Every option PrintConfigDef adds, incl. the per-axis machine limits built in a loop."""
    names = set(re.findall(r'this->add\("([A-Za-z0-9_]+)"', pcfg))
    for prefix in re.findall(r'this->add\("([A-Za-z0-9_]+)"\s*\+\s*axis\.name', pcfg):
        names |= {prefix + axis for axis in "xyze"}
    # filament overrides of the extruder retraction options are generated in a loop, not by this->add
    names |= {"filament_" + n for n in names if "retract" in n or n in ("wipe", "z_hop", "z_hop_types", "wipe_distance")}
    return names


@pytest.fixture(scope="session")
def option_sets():
    preset = PRESET_CPP.read_text(encoding="utf-8")
    pcfg = PRINT_CONFIG_CPP.read_text(encoding="utf-8")
    printer = (cpp_string_list(preset, r"s_Preset_printer_options\s*\{")
               | cpp_string_list(preset, r"s_Preset_machine_limits_options\s*\{")
               | cpp_string_list(pcfg, r"m_extruder_option_keys\s*=\s*\{"))
    return {
        "machine": printer,
        "process": cpp_string_list(preset, r"s_Preset_print_options\s*\{"),
        "filament": cpp_string_list(preset, r"s_Preset_filament_options\s*\{"),
        "all": orca_option_names(pcfg),
    }


@pytest.fixture(scope="session")
def option_defs():
    """{option: (coType, allowed enum keys or None)} parsed from PrintConfig.cpp."""
    src = PRINT_CONFIG_CPP.read_text(encoding="utf-8")
    maps = {}
    for m in re.finditer(r"t_config_enum_values\s+s_keys_map_(\w+)\s*=?\s*\{(.*?)\};", src, re.DOTALL):
        body = re.sub(r"//[^\n]*", "", m.group(2))
        maps[m.group(1)] = set(re.findall(r'\{\s*"([^"]+)"', body))
    adds = list(re.finditer(r'this->add\("([A-Za-z0-9_]+)"(\s*\+\s*axis\.name)?\s*,\s*(co\w+)\s*\)', src))
    defs = {}
    for i, m in enumerate(adds):
        block = src[m.end(): adds[i + 1].start() if i + 1 < len(adds) else len(src)]
        em = re.search(r"ConfigOptionEnum<(\w+)>::get_enum_values", block)
        enum = maps.get(em.group(1)) if em else None
        for name in ([m.group(1) + a for a in "xyze"] if m.group(2) else [m.group(1)]):
            defs[name] = (m.group(3), enum)
    return defs


NUMBER = r"-?\d+(\.\d+)?([eE]-?\d+)?"


def value_problem(ctype, enum, value):
    """None if `value` deserialises as an Orca option of type `ctype`, else a reason."""
    scalar_types = {"coBool", "coInt", "coFloat", "coPercent", "coFloatOrPercent", "coEnum", "coString", "coPoint"}
    if ctype in scalar_types and isinstance(value, list):
        return "scalar option written as a list"
    for v in as_list(value):
        if v == "nil":
            continue
        base = ctype.rstrip("s") if ctype.endswith(("Bools", "Ints", "Floats", "Percents", "Enums", "Strings",
                                                    "Points")) else ctype
        base = "coFloatOrPercent" if ctype == "coFloatsOrPercents" else base
        if base == "coBool" and v not in ("0", "1"):
            return f"bool value {v!r}"
        if base == "coInt" and not re.fullmatch(r"-?\d+", v):
            return f"int value {v!r}"
        if base == "coFloat" and not re.fullmatch(NUMBER, v):
            return f"float value {v!r}"
        if base == "coPercent" and not re.fullmatch(NUMBER + "%?", v):   # Orca reads "20" as 20 %
            return f"percent value {v!r}"
        if base == "coFloatOrPercent" and not re.fullmatch(NUMBER + "%?", v):
            return f"float-or-percent value {v!r}"
        if base == "coEnum" and enum is not None and v not in enum:
            return f"enum value {v!r} not in {sorted(enum)}"
        if base == "coPoint" and not re.fullmatch(NUMBER + "x" + NUMBER, v):
            return f"point value {v!r}"
    return None


def test_values_match_option_types(bundle, option_defs):
    checked = 0
    for ptype in ("machine", "process", "filament"):
        for name, data in bundle[ptype].items():
            for key, value in data.items():
                if key in META or key.startswith("d5x_"):   # d5x_*: our own notes
                    continue
                ctype, enum = option_defs.get(key) or option_defs[key.removeprefix("filament_")]
                if key not in option_defs:   # override of a per-extruder option: same element type, a vector
                    ctype += "" if ctype.endswith("s") else "s"
                problem = value_problem(ctype, enum, value)
                assert problem is None, f"{name}: {key} ({ctype}): {problem}"
                checked += 1
    assert checked > 100


def test_keys_belong_to_preset_type(bundle, option_sets):
    for name, data in bundle["machine_model"].items():
        assert set(data) <= MODEL_KEYS, set(data) - MODEL_KEYS
    for ptype in ("machine", "process", "filament"):
        for name, data in bundle[ptype].items():
            for key in data:
                if key in META or key.startswith("d5x_"):   # d5x_*: our own notes
                    continue
                assert key in option_sets["all"], f"{name}: '{key}' is no Orca option"
                assert key in option_sets[ptype], f"{name}: '{key}' is not a {ptype} option"


# ------------------------------------------------------------------------------------------------
# Orca's own profile rules (scripts/orca_profile_tool.py = what the "Check profiles" CI runs)
# ------------------------------------------------------------------------------------------------
def run_quiet(fn, *args, **kwargs):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        result = fn(*args, **kwargs)
    return result, buf.getvalue()


def errors_of(result):
    return result[0] if isinstance(result, tuple) else result


@pytest.mark.parametrize("check", [
    "check_preset_name_uniqueness", "check_filament_compatible_printers", "check_machine_default_materials",
    "check_obsolete_keys", "check_name_consistency", "check_conflict_keys", "check_vector_type_keys",
    "check_variant_names", "check_variant_arrays", "check_filament_id_length", "check_index_coverage",
    "check_normalized"])
def test_orca_vendor_check(tool, check):
    result, log = run_quiet(getattr(tool, check), str(PROFILES), VENDOR)
    if isinstance(result, tuple):
        assert result == (0, 0) or (result[0] == 0 and not result[1]), log
    else:
        assert result == 0, log


@pytest.mark.parametrize("check", ["check_setting_id_uniqueness", "check_machine_model_name_uniqueness",
                                   "check_filament_ids"])
def test_orca_tree_check(tool, check):
    result, log = run_quiet(getattr(tool, check), str(PROFILES))
    assert errors_of(result) == 0, log


def test_ids_follow_orca_rules(tool, bundle):
    for ptype in ("machine", "process", "filament"):
        for name, data in bundle[ptype].items():
            if data.get("instantiation") == "true":
                assert data["setting_id"] == tool.generate_preset_setting_id(VENDOR, ptype, name), name
            else:
                assert "setting_id" not in data, f"base preset {name} must not carry a setting_id"
    filaments, errors = tool.load_vendor_filaments(str(PROFILES), VENDOR)
    ofl_filaments, ofl_errors = tool.load_vendor_filaments(str(PROFILES), OFL)
    assert not errors and not ofl_errors, errors + ofl_errors
    for name in bundle["filament"]:
        if bundle["filament"][name].get("instantiation") != "true":
            continue
        vendor, ftype, fname = tool.resolve_triple(name, filaments, ofl_filaments)
        effective = tool.resolve_filament_id(name, filaments, ofl_filaments)[0]
        assert effective == tool.generate_filament_id(vendor, ftype, fname), name


# ------------------------------------------------------------------------------------------------
# bed model, texture, cover, generator
# ------------------------------------------------------------------------------------------------
def test_assets_up_to_date():
    gen = import_file("make_profile_assets", REPO / "src" / "d5x" / "tools" / "make_profile_assets.py")
    result, log = run_quiet(gen.main, ["--check"])
    assert result == 0, log


def read_stl(path):
    data = path.read_bytes()
    n = struct.unpack("<I", data[80:84])[0]
    assert len(data) == 84 + 50 * n
    tris = []
    for i in range(n):
        vals = struct.unpack("<12f", data[84 + 50 * i: 84 + 50 * i + 48])
        tris.append([tuple(vals[3:6]), tuple(vals[6:9]), tuple(vals[9:12])])
    return tris


def test_bed_model(i1, bundle):
    # hand-built model (plate with docks and frame parts), not generated: only check file and plate size
    tris = read_stl(VENDOR_DIR / bundle["machine_model"][MACHINE_MODEL]["bed_model"])
    xs = [v[0] for t in tris for v in t]
    plate_r = i1["bed"]["plate_diameter"] / 2
    assert max(xs) == pytest.approx(plate_r, abs=0.05) and min(xs) == pytest.approx(-plate_r, abs=0.05)


def test_bed_texture(i1, bundle):
    svg = (VENDOR_DIR / bundle["machine_model"][MACHINE_MODEL]["bed_texture"]).read_text(encoding="utf-8")
    size = i1["build_volume"]["diameter"] * 10
    m = re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', svg)
    assert m and float(m.group(1)) == float(m.group(2)) == size, "texture spans the print-circle bounding square"
    assert "<text" not in svg, "Orca's SVG rasteriser (nanosvg) ignores <text>"
    outer = [float(r) for r in re.findall(r'<circle cx="([\d.]+)"', svg)]
    assert outer and all(c == size / 2 for c in outer), "circles are centred on the bed origin"
    radii = [float(r) for r in re.findall(r'<circle [^>]*r="([\d.]+)"', svg)]
    assert max(radii) <= size / 2 and max(radii) >= size / 2 - 30, "print area edge is marked"


def test_cover_image():
    data = (VENDOR_DIR / f"{MACHINE_MODEL}_cover.png").read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    width, height = struct.unpack(">II", data[16:24])
    assert (width, height) == (240, 240), "Orca cover images are 240 x 240"


# ------------------------------------------------------------------------------------------------
# I1 copy and AP0 OFF check
# ------------------------------------------------------------------------------------------------
def test_i1_copy_matches_source():
    source = os.environ.get("D5X_I1_SOURCE")
    if not source:
        pytest.skip("D5X_I1_SOURCE not set")
    assert load_json(Path(source)) == load_json(I1_PATH), "resources/d5x/machine/d5x_machine.json is stale"


def test_off_check_allows_profile_files():
    off = import_file("check_off_identical", REPO / "src" / "d5x" / "tests" / "check_off_identical.py")
    for ok in ("resources/profiles/D5X.json", "resources/profiles/D5X/machine/DTC.json",
               "resources/profiles/D5X/d5x_tc_buildplate_model.stl", "tests/d5x/test_profiles.py",
               ".github/workflows/d5x_build_windows.yml"):
        assert off.ALLOWED_NEW.match(ok), ok
    for bad in ("resources/profiles/BBL.json", "resources/profiles/D5XX.json", "resources/profiles/BBL/D5X/a.json",
                "tests/fff_print/test.cpp", "src/libslic3r/D5X.cpp"):
        assert not off.ALLOWED_NEW.match(bad), bad
