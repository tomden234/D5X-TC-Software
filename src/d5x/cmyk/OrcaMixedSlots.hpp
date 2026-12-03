// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Recipes -> OrcaSlicer 2.5 "mixed filament" slots. Orca stores a mixed slot as an extra filament
// slot after the physical ones with these per-filament options (PrintConfig.cpp):
//   filament_is_mixed, filament_mixed_components (1-based physical ids, "1,3"),
//   filament_mixed_sublayer_ratios ("0.3333,0.6667"), filament_mixed_gradient(+_range, _curve,
//   _per_part) and the global enable_mixed_color_sublayer.
// On the D5X-TC filament n is printed by tool T(n-1) (AP0 analysis: filament index = extruder index).
// The values are written in the text form Orca's config parser reads (command line and 3MF project).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "Recipe.hpp"

#include <string>
#include <utility>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

struct OrcaMixedConfig
{
    std::vector<std::pair<std::string, std::string>> options;  // Orca option key -> serialized value
    int physical_count = 0;
    int slot_count = 0;
    std::string get(const std::string &key) const;
};

// physical_colours: one "#RRGGBB" per physical filament (size = physical_count);
// slot_colours: display colour per mixed slot (the predicted mix colour).
OrcaMixedConfig to_orca_mixed_config(const std::vector<Recipe> &slots, const std::vector<std::string> &physical_colours,
                                     const std::vector<std::string> &slot_colours, bool sublayers = false);

// Orca's ratio text for one recipe, 4 decimals, e.g. {1, 2} -> "0.3333,0.6667".
std::string orca_ratio_text(const Recipe &recipe);
// Orca's component text, 1-based filament ids, e.g. tools {0, 2} -> "1,3".
std::string orca_component_text(const Recipe &recipe);

}}} // namespace Slic3r::D5X::Cmyk
