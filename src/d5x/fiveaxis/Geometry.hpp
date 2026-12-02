// D5XSlicer (D5X-TC) - 5-axis module: small mesh and rotation helpers.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// The 5-axis algorithms are kept independent of libslic3r so that they can be unit tested in a
// standalone build within minutes (see README.md). The GUI converts Orca's indexed_triangle_set
// into this Mesh (same layout: float/double vertices + int triangles).
#pragma once

#include <Eigen/Core>
#include <Eigen/Geometry>

#include <array>
#include <string>
#include <vector>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

using Vec3d = Eigen::Vector3d;
using Mat3d = Eigen::Matrix3d;

constexpr double kPi = 3.14159265358979323846;
inline double deg2rad(double d) { return d * kPi / 180.0; }
inline double rad2deg(double r) { return r * 180.0 / kPi; }
// Angle in [0, 360).
double wrap360(double deg);
// Smallest absolute difference of two angles in degrees (0..180).
double angle_diff_deg(double a, double b);

struct Mesh
{
    std::vector<Vec3d>              vertices;
    std::vector<std::array<int, 3>> faces;

    size_t size() const { return faces.size(); }
    bool   empty() const { return faces.empty(); }
};

struct BBox
{
    Vec3d min = Vec3d::Constant(1e300);
    Vec3d max = Vec3d::Constant(-1e300);
    bool  valid() const { return min.x() <= max.x(); }
    Vec3d size() const { return valid() ? Vec3d(max - min) : Vec3d::Zero(); }
};

Vec3d  face_normal(const Mesh &m, size_t f);   // unit normal (zero for degenerate faces)
double face_area(const Mesh &m, size_t f);
Vec3d  face_centroid(const Mesh &m, size_t f);
void   face_z_range(const Mesh &m, size_t f, double &zmin, double &zmax);
BBox   bbox(const Mesh &m);
double total_area(const Mesh &m);

Mesh transformed(const Mesh &m, const Mat3d &R, const Vec3d &t = Vec3d::Zero());
void translate(Mesh &m, const Vec3d &t);
// Moves the mesh so that its lowest point lies on z = 0 (bed surface).
void drop_to_bed(Mesh &m);
// Moves the mesh so that the centre of its bounding box lies at (x, y) and it rests on z = 0.
void place_on_bed(Mesh &m, double x, double y);
Mesh merged(const Mesh &a, const Mesh &b);

// Part of the mesh with n.x <= offset (triangles are clipped at the plane; the cut is not capped).
// Used as the "already printed part" for the collision check in the digital twin.
Mesh clip_below(const Mesh &m, const Vec3d &n, double offset);
// Keeps only the triangles with at least one vertex closer than `radius` to `centre`.
Mesh near_faces(const Mesh &m, const Vec3d &centre, double radius);
// Intersection points of the triangle edges with the plane n.x = offset (a point cloud on the section contour).
std::vector<Vec3d> section_points(const Mesh &m, const Vec3d &n, double offset);

// For every face the indices of its (up to three) edge neighbours, -1 where there is none.
std::vector<std::array<int, 3>> face_neighbours(const Mesh &m);

// STL import/export (binary and ASCII import, binary export). Vertices are merged by exact position.
bool load_stl(const std::string &path, Mesh &out, std::string &error);
bool save_stl(const std::string &path, const Mesh &m, std::string &error);

// ---------------------------------------------------------------- rotations (twin conventions)
// "tilt towards azimuth": rotation that leans +z by `tilt_deg` towards the horizontal direction
// (cos az, sin az). Same as d5x_twin.transforms.rot_tilt and the CAD code kin5.rot_tilt.
Mat3d rot_tilt(double az_deg, double tilt_deg);
Mat3d rot_x(double deg);
Mat3d rot_y(double deg);
Mat3d rot_z(double deg);
// Unit vector with polar angle theta (from +z) and azimuth phi (CCW from +x), degrees.
Vec3d direction(double theta_deg, double phi_deg);
// Inverse of direction(); phi = 0 for (anti)parallel to z.
void  to_theta_phi(const Vec3d &d, double &theta_deg, double &phi_deg);
// Bed normal for bed angles a (about world X) then b (about world Y): n = Ry(b) Rx(a) ez (I1/I3).
Vec3d bed_normal(double a_deg, double b_deg);
// Inverse of bed_normal: n = (cos a sin b, -sin a, cos a cos b).
void  normal_to_ab(const Vec3d &n, double &a_deg, double &b_deg);
// Minimal rotation that maps unit vector `from` onto unit vector `to`.
Mat3d rotation_from_to(const Vec3d &from, const Vec3d &to);

// ---------------------------------------------------------------- sample parts (tests, examples)
Mesh make_box(const Vec3d &min, const Vec3d &max);
// Convex polygon in the x-z plane (counter-clockwise seen from -y... any order, will be oriented),
// extruded from y0 to y1.
Mesh make_prism_xz(const std::vector<Eigen::Vector2d> &poly_xz, double y0, double y1);
// Closed frustum (cylinder if r0 == r1) around the z axis.
Mesh make_frustum(double r0, double r1, double z0, double z1, int segments = 48);
// Named samples: box, wedge55, ledge, yfork, mushroom, ledge_edge. Empty mesh for unknown names.
Mesh make_sample(const std::string &name);
std::vector<std::string> sample_names();

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
