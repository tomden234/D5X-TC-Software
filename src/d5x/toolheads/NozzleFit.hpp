// D5XSlicer (DTC) - does the layer height of the process fit the nozzle an object is printed with?
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The DTC (5X) carries 0.25, 0.5 and 1.0 mm nozzles at the same time, the process is one for the whole plate.
// A process made for the 0.5 mm heads (0.25 mm layers) cannot be printed with the 0.25 mm head: the line is not
// wider than the layer and the slicer stops with "Line width too small". This file holds the plain rules, the
// dialog is in gui/NozzleFitCheck.cpp. Nothing here changes a setting.
#pragma once

#include <cmath>
#include <cstddef>
#include <string>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct NozzleLimits
{
    double diameter  = 0.4; // mm
    double min_layer = 0.;  // mm, 0 = not given
    double max_layer = 0.;  // mm, 0 = not given
};

// Largest layer the nozzle prints: the profile value, else 75 % of the diameter (Orca's own rule of thumb).
inline double max_layer_of(const NozzleLimits &n) { return n.max_layer > 0. ? n.max_layer : 0.75 * n.diameter; }

// True if a layer of this height can be printed with the nozzle. The line (100 % = nozzle diameter) has to be
// wider than the layer, this is the test Print::validate() fails with "Line width too small".
inline bool layer_fits(const NozzleLimits &n, double layer_height)
{
    const double eps = 1e-6;
    if (layer_height <= 0.)
        return true;
    if (layer_height > max_layer_of(n) + eps)
        return false;
    if (n.min_layer > 0. && layer_height < n.min_layer - eps)
        return false;
    return layer_height < n.diameter - eps;
}

// Limits of every filament slot from the printer profile lists (slot i prints with nozzle i on the DTC).
inline std::vector<NozzleLimits> limits_of(const std::vector<double> &diameters, const std::vector<double> &min_layers,
                                           const std::vector<double> &max_layers)
{
    std::vector<NozzleLimits> out(diameters.size());
    for (std::size_t i = 0; i < diameters.size(); ++i) {
        out[i].diameter  = diameters[i];
        out[i].min_layer = i < min_layers.size() ? min_layers[i] : 0.;
        out[i].max_layer = i < max_layers.size() ? max_layers[i] : 0.;
    }
    return out;
}

// First filament (1-based) whose nozzle prints this layer height, preferring `preferred` (1-based). 0 = none.
inline int first_filament_for(const std::vector<NozzleLimits> &slots, double layer_height, int preferred = 0)
{
    if (preferred >= 1 && std::size_t(preferred) <= slots.size() && layer_fits(slots[std::size_t(preferred - 1)], layer_height))
        return preferred;
    for (std::size_t i = 0; i < slots.size(); ++i)
        if (layer_fits(slots[i], layer_height))
            return int(i) + 1;
    return 0;
}

// Key of the nozzle size in the application settings: "d5x_process_nozzle_0.25", "..._0.5", "..._1".
inline std::string nozzle_key(double diameter)
{
    // Built from integers: std::to_string(double) writes the decimal sign of the current locale, and the German
    // locale of the slicer turned the keys into "..._0,25" and "..._1,".
    const long  hundredths = std::lround(diameter * 100.);
    std::string s          = std::to_string(hundredths / 100);
    if (hundredths % 100 != 0) {
        s += '.';
        s += char('0' + (hundredths % 100) / 10);
        if (hundredths % 10 != 0)
            s += char('0' + hundredths % 10);
    }
    return "d5x_process_nozzle_" + s;
}

// Process a nozzle size gets when nothing is stored (names of the DTC (5X) system profiles).
inline std::string default_process_for(double diameter)
{
    if (diameter < 0.35)
        return "0.12mm Standard 0.25 nozzle @DTC (5X)";
    if (diameter < 0.75)
        return "0.25mm Standard 0.5 nozzle @DTC (5X)";
    return "0.50mm Standard 1.0 nozzle @DTC (5X)";
}

}}} // namespace Slic3r::D5X::Toolheads
