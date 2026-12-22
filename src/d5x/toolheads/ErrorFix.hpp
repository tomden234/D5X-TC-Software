// D5XSlicer (DTC) - the values the "apply fix" button of a slicing error sets (Tom, issue 17, 2026-12-21).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Pure C++17, no wx or libslic3r types: the error notification (gui/ErrorHelp.cpp) asks for the value and
// d5x_toolheads_tests checks it against the rules of Print::validate().
#pragma once

#include <algorithm>
#include <cmath>

namespace Slic3r { namespace D5X { namespace Toolheads {

// Print::validate(): a line must be wider than the layer is high and at most 5 x the nozzle.
inline constexpr double LINE_WIDTH_MAX_FACTOR = 5.;

inline double round_up_01(double v) { return std::ceil(v * 100. - 1e-6) / 100.; }
inline double round_down_01(double v) { return std::floor(v * 100. + 1e-6) / 100.; }

// The line width that fixes "Line width too small/large" for a feature printed with `nozzle` at `layer_height`:
// the nozzle diameter, or 25 % above the layer height where the layer is that thick, capped at 5 x nozzle.
inline double fixed_line_width(double nozzle, double layer_height)
{
    const double w = round_up_01(std::max(nozzle, 1.25 * layer_height));
    return std::min(w, round_down_01(LINE_WIDTH_MAX_FACTOR * nozzle));
}

// "Layer height cannot exceed nozzle diameter": half the smallest nozzle (the usual standard), at least 0.04 mm.
inline double fixed_layer_height(double smallest_nozzle) { return std::max(0.04, round_down_01(0.5 * smallest_nozzle)); }

// First layer: at most 76 % of the smallest nozzle in use (Tom 22.12., A11: 0.25 mm nozzle -> at most 0.19 mm; a first
// layer as high as the nozzle is not pressed onto the bed). A thick first layer sticks better, so the fix uses the limit.
constexpr double FIRST_LAYER_MAX_FACTOR = 0.76;
inline double first_layer_limit(double smallest_nozzle) { return round_down_01(FIRST_LAYER_MAX_FACTOR * smallest_nozzle + 1e-9); }
inline double fixed_first_layer_height(double smallest_nozzle) { return std::max(0.04, first_layer_limit(smallest_nozzle)); }

}}} // namespace Slic3r::D5X::Toolheads
