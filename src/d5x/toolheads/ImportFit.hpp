// D5XSlicer (DTC) - does an imported object fit on the round plate (Tom, Issue 43, 2026-12-21)?
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// A project made for another printer (for example a Bambu 3MF with a square plate) is arranged on our round plate at
// once when it is imported. Before that, every object is checked: an object whose footprint is wider than the plate
// (two points of it further apart than the plate diameter) cannot fit however it is turned; an object higher than the
// printable height neither. For those the slicer says so in plain words and proposes a fix (scale it down to the given
// factor, lay it down, cut it). Pure C++17, no wx or libslic3r types, checked by d5x_toolheads_tests.
#pragma once

#include <algorithm>
#include <array>
#include <cmath>
#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

// The plate edge keeps this free: the same 2 mm Orca keeps when it places new objects (bed_size - 2).
inline constexpr double IMPORT_FIT_MARGIN_MM = 2.;

struct ImportFit
{
    bool   fits{true};
    bool   too_wide{false};   // footprint wider than the plate: no turn helps
    bool   too_high{false};   // higher than the printable height
    double width{0.};         // largest distance of two footprint points, mm
    double scale{1.};         // scale factor (rounded down to 1 %) at which it fits; 1 if it fits
};

// footprint: convex hull of the object as it lies on the plate (mm), height in mm, plate radius and printable height in mm.
inline ImportFit import_fit(const std::vector<std::array<double, 2>> &footprint, double height, double plate_radius, double max_height)
{
    ImportFit r;
    for (size_t i = 0; i < footprint.size(); ++i)
        for (size_t j = i + 1; j < footprint.size(); ++j)
            r.width = std::max(r.width, std::hypot(footprint[i][0] - footprint[j][0], footprint[i][1] - footprint[j][1]));
    const double room = 2. * (plate_radius - IMPORT_FIT_MARGIN_MM);
    r.too_wide = plate_radius > 0. && r.width > room;
    r.too_high = max_height > 0. && height > max_height;
    r.fits     = !r.too_wide && !r.too_high;
    if (!r.fits) {
        double s = 1.;
        if (r.too_wide) s = std::min(s, room / r.width);
        if (r.too_high) s = std::min(s, max_height / height);
        r.scale = std::floor(s * 100. + 1e-9) / 100.;
    }
    return r;
}

}}} // namespace Slic3r::D5X::Toolheads
