# D5XSlicer (DTC) - AP11 checks of the mixed nozzle presets of the DTC profile (no build needed).
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
"""
Run from the repository root:  python -m pytest -p no:cacheprovider tests/d5x

Heads of "DTC (5X) Mixed nozzles" (Tom 2026-12-15): slicer extruder 1 = 0.25 mm, 2-7 = 0.5 mm,
8 (dock T9) = 1.0 mm for coarse sparse infill. The C++ side
(combined infill limit, layer height tools, warnings) is tested in tests/d5x/multinozzle (Catch2).
"""
import pytest

from test_profiles import (MACHINE, MACHINE_MIXED, PROCESS_MIXED, TOOLS, as_list, bundle, ofl,  # noqa: F401 (fixtures)
                           resolve)

NOZZLES = ["0.25"] + ["0.5"] * 6 + ["1.0"]
INFILL_TOOL = 7


@pytest.fixture(scope="module")
def mixed(bundle, ofl):
    return resolve(MACHINE_MIXED, "machine", bundle, ofl)


@pytest.fixture(scope="module")
def single(bundle, ofl):
    return resolve(MACHINE, "machine", bundle, ofl)


def nozzle(machine, tool):
    return (float(as_list(machine["nozzle_diameter"])[tool]), float(as_list(machine["min_layer_height"])[tool]),
            float(as_list(machine["max_layer_height"])[tool]))


def test_mixed_machine_tools(mixed, single):
    assert as_list(mixed["nozzle_diameter"]) == NOZZLES
    # min 20 %, max 75 % of the nozzle (rounded to 0.01 mm)
    for tool in range(TOOLS):
        d, lo, hi = nozzle(mixed, tool)
        assert lo == pytest.approx(0.2 * d) and hi == pytest.approx(0.75 * d, abs=0.005), tool
    # every per tool vector has 8 entries, the machine (bed, macros, limits) is the AP1 one
    for key, value in single.items():
        if key in ("name", "setting_id", "nozzle_diameter", "min_layer_height", "max_layer_height",
                   "default_print_profile", "printer_notes", "printer_variant", "description", "renamed_from",
                   "inherits", "instantiation"):
            continue
        assert mixed[key] == value, key
    assert mixed["printer_variant"] == "+".join(NOZZLES[:-1] + ["1"])
    assert "T9 1.0 mm" in mixed["printer_notes"]


def test_mixed_default_process(bundle, mixed):
    assert bundle["process"][mixed["default_print_profile"]]["instantiation"] == "true"
    assert bundle["process"][mixed["default_print_profile"]]["compatible_printers"] == [MACHINE_MIXED]


@pytest.mark.parametrize("name", sorted(PROCESS_MIXED))
def test_mixed_processes(name, bundle, ofl, mixed):
    cfg = resolve(name, "process", bundle, ofl)
    lh = float(cfg["layer_height"])
    assert lh == pytest.approx(PROCESS_MIXED[name])
    assert cfg["compatible_printers"] == [MACHINE_MIXED]
    assert cfg["enable_prime_tower"] == "0", "R1: no prime tower, fixed prime station"
    # coarse sparse infill with the 1.0 mm head (1-based filament id 8), combined over layers
    assert int(cfg["sparse_infill_filament_id"]) == INFILL_TOOL + 1
    assert cfg["infill_combination"] == "1"
    d6, lo6, hi6 = nozzle(mixed, INFILL_TOOL)
    combined = float(cfg["infill_combination_max_layer_height"].rstrip("%")) * 0.01 * d6
    assert combined == pytest.approx(0.6)
    assert lo6 <= combined <= hi6, "the combined layer must fit the infill nozzle"
    layers = combined / lh
    assert layers == pytest.approx(round(layers)) and round(layers) >= 2, "whole layers per combined layer"
    # The walls print every layer with the tool of the object. New objects go to the first 0.5 mm head (slot 2,
    # D5X::default_filament); an object on the 0.25 mm head is caught by the question before slicing
    # (src/d5x/toolheads/NozzleFit.hpp), so the layers only have to fit the 0.5 mm head.
    _, lo1, hi1 = nozzle(mixed, 1)
    assert lo1 <= lh <= hi1
    first_layer = float(cfg["initial_layer_print_height"])
    assert lo1 <= first_layer <= hi1
    # line widths in % of the nozzle, so that every feature scales with the nozzle of its tool
    for key, value in cfg.items():
        if key.endswith("line_width") and key != "bridge_line_width":
            assert str(value).endswith("%"), (key, value)


def test_filaments_on_both_machines(bundle):
    for name, data in bundle["filament"].items():
        if data.get("instantiation") == "true":
            assert data["compatible_printers"] == [MACHINE_MIXED], name     # Wahl 18.12. (Frage 6 A): nur Mixed nozzles
