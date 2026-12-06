// D5XSlicer (D5X-TC) - toolheads: finds rounded surfaces (fillets, domes, rounded edges) where the layer steps show.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <admesh/stl.h>

#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct CurveFeature
{
    double min_x = 0., min_y = 0., max_x = 0., max_y = 0.; // mm
    double z_min = 0., z_max = 0.;
    double area = 0.;           // mm2 of the curved surface
    double flattest_deg = 90.;  // the shallowest slope in the patch (0 = flat): the layer steps are widest there
    int    faces = 0;
};

struct CurveOptions
{
    double min_area_mm2   = 12.;
    double min_slope_deg  = 8.;   // flatter than this is a plain top face, not a curve
    double max_slope_deg  = 70.;  // steeper than this is a wall: the steps do not show
    double max_step_deg   = 25.;  // neighbouring faces further apart than this are an edge, not one curve
    double min_turn_deg   = 20.;  // the patch has to bend at least this much (a ramp is straight, not rounded)
    int    max_features   = 60;
};

std::vector<CurveFeature> find_curves(const indexed_triangle_set &mesh, const CurveOptions &options = {});

}}} // namespace Slic3r::D5X::Toolheads
