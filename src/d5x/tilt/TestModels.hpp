// D5XSlicer (D5X-TC) - procedural test models for the tilt slicer (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#pragma once

#include <algorithm>
#include <cmath>

#include "d5x/kinematics/D5XKinematics.hpp"
#include "libslic3r/TriangleMesh.hpp"

namespace Slic3r {
namespace D5X {

// "Knee": square column (width w) standing on the bed up to height h1, then bent by `angle_deg`
// towards `azimuth_deg` with a mitre joint and continued for `length` along the new direction.
// The outer face of the bent part is an overhang of `angle_deg` (45 deg = the E7 default limit).
// The bottom face is centred at (cx, cy, 0). Closed, outward-oriented mesh.
inline indexed_triangle_set make_knee(double w, double h1, double length, double angle_deg, double azimuth_deg, double cx = 0,
                                      double cy = 0)
{
    const double hw = 0.5 * w;
    const Vec3   d1 = rot_tilt(azimuth_deg, angle_deg) * Vec3::UnitZ();
    const Vec3   J(cx, cy, h1);
    const Vec3   m = (Vec3::UnitZ() + d1).normalized(); // mitre plane normal (bisector)
    const double cs[4][2] = {{-hw, -hw}, {hw, -hw}, {hw, hw}, {-hw, hw}}; // CCW seen from +z
    indexed_triangle_set its;
    Vec3 ring1[4];
    for (int i = 0; i < 4; ++i) {
        const Vec3 p(cx + cs[i][0], cy + cs[i][1], 0.0);
        its.vertices.emplace_back(float(p.x()), float(p.y()), float(p.z()));
    }
    for (int i = 0; i < 4; ++i) {
        const double x = cs[i][0], y = cs[i][1];
        ring1[i] = Vec3(cx + x, cy + y, h1 - (m.x() * x + m.y() * y) / m.z());
        its.vertices.emplace_back(float(ring1[i].x()), float(ring1[i].y()), float(ring1[i].z()));
    }
    for (int i = 0; i < 4; ++i) {
        const double t = length - (ring1[i] - J).dot(d1);
        const Vec3   p = ring1[i] + t * d1;
        its.vertices.emplace_back(float(p.x()), float(p.y()), float(p.z()));
    }
    its.indices.emplace_back(0, 2, 1);
    its.indices.emplace_back(0, 3, 2);
    for (int ring = 0; ring < 2; ++ring)
        for (int i = 0; i < 4; ++i) {
            const int a0 = ring * 4 + i, a1 = ring * 4 + (i + 1) % 4;
            const int b0 = a0 + 4, b1 = a1 + 4;
            its.indices.emplace_back(a0, a1, b1);
            its.indices.emplace_back(a0, b1, b0);
        }
    its.indices.emplace_back(8, 9, 10);
    its.indices.emplace_back(8, 10, 11);
    return its;
}

// Height (along z) of the lowest corner of the mitre ring of make_knee(): the bent part begins there.
inline double knee_mitre_min_z(double w, double h1, double angle_deg, double azimuth_deg)
{
    const double hw = 0.5 * w;
    const Vec3   d1 = rot_tilt(azimuth_deg, angle_deg) * Vec3::UnitZ();
    const Vec3   m  = (Vec3::UnitZ() + d1).normalized();
    double       z  = h1;
    for (double x : {-hw, hw})
        for (double y : {-hw, hw})
            z = std::min(z, h1 - (m.x() * x + m.y() * y) / m.z());
    return z;
}

} // namespace D5X
} // namespace Slic3r
