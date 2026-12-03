// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Display colour of an Orca mixed filament slot, from the AP12 wall model (default: hybrid, MixModel.hpp).
// Called by Slic3r::blend_color_multi() (one marked hook, docs/d5x/UPSTREAM.md), so that the sidebar,
// the 3D view and Orca's own recipe search show and use the same prediction as the AP12 solver.
// Standard library only, like MixPlanner.hpp, because libslic3r includes it.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

// "#RRGGBB" of the side wall for the given filament colours and weights. Equal colours count as one
// filament. Empty string when a colour cannot be read or all weights are zero (the caller keeps Orca's way).
std::string display_color(const std::vector<std::string> &hex_colors, const std::vector<int> &weights);

}}} // namespace Slic3r::D5X::Cmyk
