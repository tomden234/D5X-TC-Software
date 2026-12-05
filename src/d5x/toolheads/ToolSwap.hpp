// D5XSlicer (D5X-TC) - toolheads tab: exchange two tools so that the print stays the same.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Everything that refers to a filament by number is renumbered: object, part and height range
// assignments, the per feature filaments, the colour painting, tool changes on the layer slider,
// mixed filament recipes and the purge volumes. Needs libslic3r, no GUI. Filament ids are 1-based.
#pragma once

#include <cstddef>
#include <string>
#include <vector>

namespace Slic3r {
class ConfigOption;
class DynamicPrintConfig;
class Model;
} // namespace Slic3r

namespace Slic3r { namespace D5X { namespace Toolheads {

inline int swapped(int id, int a, int b) { return id == a ? b : id == b ? a : id; }

// Config keys that name a filament (0 = "default").
const std::vector<std::string> &filament_keys();

// Renumbers the filaments a and b in the model. Returns the indices of the changed objects.
std::vector<size_t> swap_model_filaments(Model &model, int a, int b);

// Exchanges two entries of a vector option; does nothing (false) when it is no vector or too short.
bool swap_entries(ConfigOption *option, size_t i, size_t j);

// Project settings that are stored per filament slot (colours, purge volumes, mixed recipes).
void swap_project_filaments(DynamicPrintConfig &project, size_t filament_count, int a, int b);

// "1,3" -> with a=1, b=2: "2,3"
std::string swap_mixed_components(const std::string &components, int a, int b);

}}} // namespace Slic3r::D5X::Toolheads
