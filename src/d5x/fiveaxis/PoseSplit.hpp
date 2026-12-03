// D5XSlicer (D5X-TC) - 5-axis module: split a build direction into bed angles (A, B) and head tilt (P, Q).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// Conventions (SCHNITTSTELLE_I3.md 0.1, I1 frame):
//  * build direction d: unit vector in bed coordinates; the tool axis (nozzle -> up) is aligned with d,
//    the layers of the segment are perpendicular to d.
//  * A = bed angle about world X, B = bed angle about world Y (a first, then b): n_bed = Ry(B) Rx(A) ez.
//  * P = head tilt (tool axis to world vertical, deg >= 0), Q = azimuth of that tilt (deg, 0 = +X, CCW).
//  * Split rule R1-F9: the bed takes the main angle (up to its limit), the head the rest.
// The parasitic yaw and centre shift of the 3-PRS bed are neglected here (nominal pose); the exact
// pose is computed by the digital twin (RTCP, AP8) and reported next to the nominal one.
#pragma once

#include "Geometry.hpp"

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

struct SplitSettings
{
    double bed_tilt_max = 30.0; // the bed takes min(theta, bed_tilt_max)
};

struct Pose
{
    Vec3d  build_dir       = Vec3d::UnitZ(); // bed coordinates
    double theta           = 0.0;            // tilt of the build direction to the bed normal, deg
    double phi             = 0.0;            // azimuth of the build direction in the bed frame, deg
    double a               = 0.0;            // I3 A, deg
    double b               = 0.0;            // I3 B, deg
    double bed_tilt        = 0.0;            // tilt of the bed normal, deg
    double bed_azimuth     = 0.0;            // azimuth the bed normal leans to, deg
    double p               = 0.0;            // I3 P, deg
    double q               = 0.0;            // I3 Q, deg
    Vec3d  tool_axis_world = Vec3d::UnitZ(); // nominal
};

Pose split_pose(const Vec3d &build_dir_bed, const SplitSettings &s = SplitSettings());

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
