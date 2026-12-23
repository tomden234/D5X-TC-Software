# D5XSlicer (DTC) - resolved D5X profiles and the machine limits they have to keep.
# License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
PROFILES = REPO / "resources" / "profiles"
I1_PATH = REPO / "resources" / "d5x" / "machine" / "d5x_machine.json"
MACHINE = "DTC (5X) Mixed nozzles"
DOCKS = [0, 1, 2, 3, 6, 7, 8, 9]      # slicer extruder 1..8; T4 is empty, T5 is the pen
NOZZLES = [0.25, 0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.0]
FIRST_LAYER_MAX_025 = 0.19            # Tom, issue 85, package O
BED_MAX = 120                         # KONTEXT.md; PRINT_START clamps to it as well
NOZZLE_MAX = 300                      # branch klipper, config/d5x/printer.cfg, [extruder] max_temp


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def first(value):
    return value[0] if isinstance(value, list) else value


class Profile:
    """The D5X bundle (filaments may inherit from OrcaFilamentLibrary), composed like PresetBundle does."""

    def __init__(self):
        self.presets = {}
        for vendor in ("OrcaFilamentLibrary", "D5X"):
            index = load_json(PROFILES / f"{vendor}.json")
            for kind in ("machine", "process", "filament"):
                for entry in index.get(kind + "_list", []):
                    self.presets[(vendor, kind, entry["name"])] = load_json(PROFILES / vendor / entry["sub_path"])
        i1 = load_json(I1_PATH)
        planner, printing = i1["dynamics"]["planner"], i1["printing"]
        self.limits = {"speed": planner["max_velocity"], "accel": planner["max_accel"],
                       "flow": printing["max_volumetric_speed"], "outer_wall": printing["outer_wall_speed_max"],
                       "top": printing["top_surface_speed_max"], "first": printing["first_layer_speed"],
                       "first_infill": 2 * printing["first_layer_speed"],     # same rule as update_machine.py
                       "first_accel": printing["first_layer_acceleration"],
                       "chamber": i1["chamber"]["temperature_max"], "radius": i1["build_volume"]["diameter"] / 2}

    def selectable(self, kind):
        return sorted(n for (v, k, n), d in self.presets.items()
                      if v == "D5X" and k == kind and d.get("instantiation") == "true")

    def resolve(self, name, kind):
        data = self.presets.get(("D5X", kind, name)) or self.presets[("OrcaFilamentLibrary", kind, name)]
        out = self.resolve(data["inherits"], kind) if data.get("inherits") else {}
        out.update(data)
        return out

    def nozzle_of(self, process):
        """Nozzle a process is made for: from its name, the mixed ones print with the 0.5 mm heads."""
        m = re.search(r"([\d.]+) nozzle", process)
        return float(m.group(1)) if m else 0.5
