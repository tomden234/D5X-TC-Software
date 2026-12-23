# D5XSlicer (DTC) - values of every selectable D5X profile against the machine limits (no build needed).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Run from the repository root:  python -m pytest -p no:cacheprovider tests/d5x/profile

profilslicen.py in this folder does the same with real G-code. With D5X_ORCA=<orca-slicer> it runs here as well.
"""
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from profilwerte import (BED_MAX, FIRST_LAYER_MAX_025, MACHINE, NOZZLE_MAX, NOZZLES, Profile, first)  # noqa: E402

P = Profile()
L = P.limits
M = P.resolve(MACHINE, "machine")
PROCESSES = P.selectable("process")
FILAMENTS = P.selectable("filament")
FEATURES = ("outer_wall", "inner_wall", "top_surface", "sparse_infill", "internal_solid_infill", "initial_layer", "support")


def width(cfg, feature, nozzle):
    text = cfg[feature + "_line_width"]
    return float(text[:-1]) / 100 * nozzle if text.endswith("%") else float(text)


def tools(cfg, process):
    """(diameter, min, max layer) of the heads a process prints with: its own nozzle and the infill head, if it sets one."""
    used = {NOZZLES.index(P.nozzle_of(process))}
    layer = {i: float(cfg["layer_height"]) for i in used}
    slot = int(cfg.get("sparse_infill_filament_id", 0))
    if slot:     # combined infill: that head only prints the combined layer
        percent = float(cfg["infill_combination_max_layer_height"].rstrip("%")) / 100
        layer[slot - 1] = percent * NOZZLES[slot - 1]
    return [(NOZZLES[i], float(M["min_layer_height"][i]), float(M["max_layer_height"][i]), h) for i, h in layer.items()]


def test_nothing_forgotten():
    assert len(PROCESSES) == 11 and len(FILAMENTS) == 13
    assert {P.nozzle_of(p) for p in PROCESSES} == set(NOZZLES)
    assert [float(d) for d in M["nozzle_diameter"]] == NOZZLES


@pytest.mark.parametrize("name", PROCESSES)
def test_layer_heights(name):
    cfg = P.resolve(name, "process")
    for nozzle, low, high, layer in tools(cfg, name):
        assert low <= layer <= high, f"{nozzle} mm: Schicht {layer}"
    own = P.nozzle_of(name)
    i = NOZZLES.index(own)
    first_layer = float(cfg["initial_layer_print_height"])
    high = FIRST_LAYER_MAX_025 if own == 0.25 else float(M["max_layer_height"][i])
    assert float(M["min_layer_height"][i]) <= first_layer <= high, f"erste Schicht {first_layer}"


@pytest.mark.parametrize("name", PROCESSES)
def test_line_widths(name):
    cfg = P.resolve(name, "process")
    nozzle, _, _, layer = tools(cfg, name)[0]
    for feature in FEATURES:
        w = width(cfg, feature, nozzle)
        h = float(cfg["initial_layer_print_height"]) if feature == "initial_layer" else layer
        assert 0.9 * nozzle <= w <= 1.25 * nozzle, f"{feature}: {w:g} mm bei Düse {nozzle}"
        assert w > h, f"{feature}: Linie {w:g} mm schmaler als die Schicht {h:g} mm"


@pytest.mark.parametrize("name", PROCESSES)
def test_speeds_and_accelerations(name):
    cfg = P.resolve(name, "process")
    for key, value in cfg.items():
        if key.endswith("_speed") and not str(value).endswith("%"):
            assert 0 <= float(value) <= L["speed"], (key, value)
        if key.endswith("_acceleration") and not str(value).endswith("%"):
            assert 0 < float(value) <= L["accel"], (key, value)
    caps = {"outer_wall_speed": "outer_wall", "top_surface_speed": "top", "initial_layer_speed": "first",
            "initial_layer_infill_speed": "first_infill", "initial_layer_acceleration": "first_accel"}
    too_fast = {k: (float(cfg[k]), L[c]) for k, c in caps.items() if float(cfg[k]) > L[c]}
    assert not too_fast, "über d5x_machine.json /printing"


def test_machine_limits():
    for axis in "xy":
        assert {float(v) for v in M[f"machine_max_speed_{axis}"]} == {float(L["speed"])}
        assert {float(v) for v in M[f"machine_max_acceleration_{axis}"]} == {float(L["accel"])}


@pytest.mark.parametrize("name", FILAMENTS)
def test_temperatures(name):
    cfg = P.resolve(name, "filament")
    low, high = (float(first(cfg[f"nozzle_temperature_range_{k}"])) for k in ("low", "high"))
    assert low < high <= NOZZLE_MAX
    for key in ("nozzle_temperature", "nozzle_temperature_initial_layer"):
        assert low <= float(first(cfg[key])) <= high, f"{key} {first(cfg[key])} außerhalb {low:g} bis {high:g}"
    for key in ("hot_plate_temp", "hot_plate_temp_initial_layer"):      # the slicer always uses this plate for the DTC
        assert 0 < float(first(cfg[key])) <= BED_MAX, key
    assert 0 <= float(first(cfg["chamber_temperature"])) <= L["chamber"]


@pytest.mark.parametrize("name", FILAMENTS)
def test_flow(name):
    cfg = P.resolve(name, "filament")
    assert 0 < float(first(cfg["filament_max_volumetric_speed"])) <= L["flow"]
    assert 0 < float(first(cfg["filament_minimal_purge_on_wipe_tower"])) <= 60, "D5X_PRIME_STATION mm3_max"


@pytest.mark.parametrize("name", FILAMENTS)
def test_filament_gcode_is_klipper(name):
    """M900 (Marlin), M572 and M142 (Prusa firmware) do nothing in Klipper but an error line per tool change."""
    cfg = P.resolve(name, "filament")
    text = first(cfg.get("filament_start_gcode", "")) + "\n" + first(cfg.get("filament_end_gcode", ""))
    assert not re.findall(r"^\s*(M900|M572|M142)\b", text, re.MULTILINE)


@pytest.mark.skipif(not os.environ.get("D5X_ORCA"), reason="D5X_ORCA=<orca-slicer> not set")
def test_every_profile_slices(tmp_path):
    script = Path(__file__).with_name("profilslicen.py")
    r = subprocess.run([sys.executable, str(script), os.environ["D5X_ORCA"], str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
