// D5XSlicer (D5X-TC) - toolheads tab: geometry analysis for the detail detection.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// UI independent. The wall thickness is sampled by ray casting: from points spread evenly over the
// near-vertical surface of a part a horizontal ray is shot into the material; the distance to the
// opposite surface is the width that has to be filled with extrusion lines in that layer. Only the
// horizontal direction matters for the nozzle choice (thin horizontal plates are a question of the
// layer height, not of the nozzle).
#pragma once

#include <admesh/stl.h>

#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct AnalysisOptions
{
    int    samples            = 6000; // rays per part
    double max_normal_z       = 0.7;  // faces steeper than this (|n.z| below) count as wall
    double overhang_angle_deg = 45.;  // faces looking further down than this need support
    double bed_clearance_mm   = 0.3;  // down faces this close to the bed are the first layer
};

struct PartStats
{
    double             volume_mm3        = 0.;
    double             wall_area_mm2     = 0.;
    double             overhang_area_mm2 = 0.;
    double             size_x = 0., size_y = 0., size_z = 0.;
    std::vector<float> thickness; // sorted ascending, one entry per successful ray, equal area each

    bool   valid() const { return !thickness.empty(); }
    double percentile(double p) const;       // p in 0..1, 0 when there is no sample
    double fraction_below(double mm) const;  // share of the sampled wall area thinner than mm
};

// `mesh` in print coordinates (mm), z = bed_z is the build plate.
PartStats analyse_part(const indexed_triangle_set &mesh, double bed_z, const AnalysisOptions &options = {});

}}} // namespace Slic3r::D5X::Toolheads
