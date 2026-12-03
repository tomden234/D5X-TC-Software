// D5XSlicer (D5X-TC) - AP12 CMYK-like colour printing with thin alternating layers.
// Colour model of the layer mixing.
//
// Side walls: a wall printed with alternating layers shows horizontal stripes. From a normal viewing
// distance the eye averages them, but light that enters one stripe partly leaves through its
// neighbours (filaments are translucent), so the average is not purely additive. This is the situation
// of halftone printing, described by the Yule-Nielsen model on the reflectance of each channel:
//     R = ( sum_i a_i * R_i^(1/n) )^n        a_i = stripe height fraction of filament i
// computed here on linear RGB (three-band approximation of the spectrum). n = 1 is plain averaging;
// n is fitted by the calibration print (Calibration.hpp).
//
// WallModel::PrusaFdm (default) adds the lightness, chroma and hue corrections of prusa-fdm-mixer,
// which were fitted to colorimeter measurements of printed PLA mixes (Prusa XL). See MixModel.cpp.
//
// Top surfaces: only the last few layers are seen from above. Each layer of thickness h is a
// translucent sheet with transmission T = 10^(-h / TD) (TD = thickness with 10 % transmission) on top
// of what is below (simple two-flux stack without inter-reflection):
//     R_new = c * (1 - T^2) + T^2 * R_below
// The stack starts on the side-wall mix colour (the bulk underneath).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "ColorSpace.hpp"
#include "FilamentSet.hpp"
#include "Recipe.hpp"

#include <string>
#include <utility>
#include <vector>

namespace Slic3r { namespace D5X { namespace Cmyk {

// (tool, area fraction) pairs; fractions are normalised internally. Unknown tools are ignored.
Rgb mix_wall_linear(const FilamentSet &set, const std::vector<std::pair<int, double>> &tool_fractions);
Rgb mix_wall_linear(const FilamentSet &set, const Recipe &recipe);

// Top view of a stack: tools from bottom to top, each layer layer_h thick, on top of background (linear).
Rgb mix_top_linear(const FilamentSet &set, const std::vector<int> &tools_bottom_to_top, double layer_h,
                   const Rgb &background_linear);

struct Prediction
{
    Rgb    wall_srgb;          // side wall colour (the colour the recipe stands for)
    Lab    wall_lab;
    Rgb    top_srgb_mean;      // top surface, averaged over the cycle phase the print ends on
    double top_de00_mean = 0.; // CIEDE2000 between top surface and side wall, mean / worst phase
    double top_de00_max = 0.;
};

Prediction predict(const FilamentSet &set, const Recipe &recipe);

// A recipe can only be printed as one Orca mixed slot when all components exist in the set, have
// the same material type and nozzle diameter, and the layer height is at least the minimum layer
// height. Returns an empty string when compatible, otherwise the reason (English, for logs).
std::string check_compatible(const FilamentSet &set, const Recipe &recipe);

// Orca "Mixed color sublayer" splits every layer into one sub-layer per component with the height
// ratio * layer height. Thinnest sub-layer of a recipe (mm); it must not be below the minimum layer
// height of the nozzle (0.08 mm for 0.4 mm, AP1), otherwise use whole-layer alternation.
double min_sublayer_height(const Recipe &recipe, double layer_height_mm);

}}} // namespace Slic3r::D5X::Cmyk
