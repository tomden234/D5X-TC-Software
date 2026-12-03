// D5XSlicer (D5X-TC) - 5-axis module: overhang analysis and build-direction search.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include "Geometry.hpp"

#include <functional>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

// Overhang angle of a face with unit normal n for build direction d (unit), degrees:
// 0 = vertical wall or any upward face, 90 = horizontal downward face (ceiling).
// Same convention as Orca's support threshold angle (measured from the vertical).
double overhang_angle_deg(const Vec3d &n, const Vec3d &d);

struct OverhangSettings
{
    double threshold_deg   = 45.0; // E7: default 45 deg, adjustable
    double bed_contact_tol = 0.05; // mm; downward faces this close to the lowest point rest on the plate
};

struct OverhangRegion
{
    int              id = 0;
    std::vector<int> faces;
    double           area        = 0.0; // mm^2
    double           z_min       = 0.0;
    double           z_max       = 0.0;
    double           worst_angle = 0.0; // deg
    Vec3d            mean_normal = Vec3d::Zero();
    Vec3d            centroid    = Vec3d::Zero();
    // Smallest tilt of the build direction that makes this region printable on its own
    // (ignores the rest of the part); theta < 0 if none exists within 90 deg.
    double required_theta = 0.0;
    double required_phi   = 0.0;
};

struct OverhangResult
{
    Vec3d               build_dir = Vec3d::UnitZ();
    double              threshold_deg = 45.0;
    std::vector<float>  angle_deg; // per face
    std::vector<char>   critical;  // per face: overhang > threshold and not resting on the plate
    std::vector<char>   on_bed;    // per face: rests on the plate
    double              area_total    = 0.0;
    double              area_critical = 0.0;
    double              max_angle     = 0.0; // over the faces not on the plate
    std::vector<OverhangRegion> regions; // connected critical areas (edge neighbours), largest first
};

OverhangResult analyse_overhangs(const Mesh &mesh, const OverhangSettings &s, const Vec3d &build_dir = Vec3d::UnitZ());

// ---------------------------------------------------------------- build-direction search
struct NormalSample
{
    Vec3d  n;
    double area = 0.0;
    bool   must = false; // face was critical for the vertical build direction (the margin applies to it)
};

// Merges nearly identical normals (about 0.3 deg) to speed up the search.
std::vector<NormalSample> compress_normals(const std::vector<NormalSample> &in);

struct DirectionQuery
{
    double limit_deg  = 45.0; // overhang threshold
    double margin_deg = 0.0;  // extra distance below the threshold for the faces that were critical (quality)
    double theta_max  = 65.0; // largest tilt to try
    double step_deg   = 2.0;  // grid step of theta and phi
    double tol_area   = 0.5;  // mm^2 of violating area that is still accepted
    // Optional: false if a tilt theta (deg) cannot be realised by bed + head at this place.
    std::function<bool(double)> pose_ok;
    bool  has_prefer = false; // tie-break towards this direction (e.g. the previous segment)
    Vec3d prefer     = Vec3d::UnitZ();
};

struct DirectionChoice
{
    Vec3d  d              = Vec3d::UnitZ();
    double theta          = 0.0;
    double phi            = 0.0;
    double violating_area = 0.0; // mm^2 over the threshold (without margin) for this direction
    double margin_used    = 0.0;
    bool   feasible       = true; // violating area within tolerance
};

double violating_area(const std::vector<NormalSample> &samples, const Vec3d &d, double limit_deg, double margin_deg);

// Smallest tilt (grid search over theta rings, first feasible ring wins) that keeps all faces under
// the threshold. Tries with margin first, then without; if nothing is feasible returns the direction
// with the least violating area (feasible = false).
DirectionChoice find_build_direction(const std::vector<NormalSample> &samples, const DirectionQuery &q);

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
