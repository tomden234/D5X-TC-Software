// D5XSlicer (D5X-TC) - 5-axis module: split a build direction into bed angles (A, B) and head tilt (P, Q).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "PoseSplit.hpp"

#include <algorithm>
#include <cmath>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

Pose split_pose(const Vec3d &d_in, const SplitSettings &s)
{
    Pose p;
    p.build_dir = d_in.normalized();
    to_theta_phi(p.build_dir, p.theta, p.phi);
    // R1-F9: the bed takes the main angle. Tilting the bed away from phi by theta_b turns the build
    // direction towards the vertical by the same angle (both rotations share the axis k(phi)).
    const double theta_b = std::min(p.theta, std::max(0.0, s.bed_tilt_max));
    if (theta_b > 1e-9) {
        p.bed_tilt    = theta_b;
        p.bed_azimuth = wrap360(p.phi + 180.0);
        Mat3d R       = rot_tilt(p.bed_azimuth, theta_b);
        normal_to_ab(R * Vec3d::UnitZ(), p.a, p.b);
        // Rebuild the bed rotation from (A, B) exactly like the twin does (yaw-free part).
        Vec3d  n = bed_normal(p.a, p.b);
        double t, az;
        to_theta_phi(n, t, az);
        p.tool_axis_world = (rot_tilt(az, t) * p.build_dir).normalized();
    } else {
        p.tool_axis_world = p.build_dir;
    }
    double pt, pq;
    to_theta_phi(p.tool_axis_world, pt, pq);
    p.p = pt < 1e-7 ? 0.0 : pt;
    // Q is undefined for P = 0; keep the azimuth of the build direction so that Q does not jump.
    p.q = p.p > 1e-7 ? pq : p.phi;
    return p;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
