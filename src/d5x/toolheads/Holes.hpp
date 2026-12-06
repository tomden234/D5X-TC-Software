// D5XSlicer (D5X-TC) - toolheads: finds round holes and round pins (vertical cylinders) with their measure.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <admesh/stl.h>

#include <vector>

namespace Slic3r { namespace D5X { namespace Toolheads {

struct HoleFeature
{
    bool   pin       = false; // true: a round pin, false: a round hole
    bool   through   = false; // the hole goes through the whole part
    double cx = 0., cy = 0.;  // axis position, mm
    double z_min = 0., z_max = 0.;
    double diameter = 0.;     // mm, as measured on the mesh
    double depth    = 0.;     // mm
    bool   thread   = false;  // two concentric loops of one depth: the crest and the root of a thread
    double minor_diameter = 0.; // thread: the root (core) diameter; diameter is the crest (nominal)
};

struct HoleOptions
{
    double min_diameter_mm = 0.8;
    double max_diameter_mm = 60.;
    double max_roundness   = 0.04; // deviation of the radius in share of the radius
    int    min_vertices    = 8;
    int    max_features    = 200;
};

std::vector<HoleFeature> find_holes(const indexed_triangle_set &mesh, const HoleOptions &options = {});

}}} // namespace Slic3r::D5X::Toolheads
