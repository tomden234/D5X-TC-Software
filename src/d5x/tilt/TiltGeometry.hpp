// D5XSlicer (D5X-TC) - geometry of tilted regions: plane cuts, rigid region frames, transition fans (AP8).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
//
// A part is printed as a chain of regions (see TiltPlan.hpp). Each region is sliced by the normal
// Orca pipeline in its own frame, in which its build direction is +z:
//  * rigid region k:  x' = R_k x + t_k  (R_k = minimal rotation d_k -> ez)
//  * transition fan between regions k-1 and k: the layer planes all contain one hinge line L that
//    lies in the last layer plane of region k-1, outside the part. Layer plane psi (0 .. delta) is
//    plane 0 rotated by psi about L; plane delta is perpendicular to d_k. The fan volume is mapped
//    to a slab by polar coordinates about L:  (r, s, psi) -> (X', Y', Z') = (r, -s, R_ref psi).
//    Inside one layer plane this map is an isometry, so straight toolpaths stay straight; the true
//    layer thickness at distance r from L is r sin(delta / N) (wedge), which scales the extrusion.
// Partition without gaps or double material: region k-1 = part below plane 0, fan = part between
// plane 0 and plane delta, region k = part above both planes (the hinge is outside the part, so
// these three pieces are disjoint and cover the part).
#pragma once

#include <functional>
#include <string>

#include "d5x/kinematics/D5XKinematics.hpp"
#include "libslic3r/TriangleMesh.hpp"

namespace Slic3r {
namespace D5X {

// x' = R x + t, applied to a mesh copy. Flips the triangle orientation if det(R) < 0.
indexed_triangle_set transformed(const indexed_triangle_set &its, const Mat3 &R, const Vec3 &t);
// Part of the mesh on the positive side of the plane (n . (x - p) >= 0) or the negative side.
// The cut face is closed (triangulated caps).
indexed_triangle_set cut_by_plane(const indexed_triangle_set &its, const Vec3 &p, const Vec3 &n, bool keep_positive);
// Splits edges longer than max_edge at their midpoint until none is left (conforming, no T-junctions).
indexed_triangle_set subdivided(const indexed_triangle_set &its, double max_edge, size_t max_triangles = 4000000);
// Signed volume (mm^3) and bounding box helpers.
double volume(const indexed_triangle_set &its);
// Points where the mesh edges cross the plane n . (x - p) = 0.
std::vector<Vec3> plane_section_points(const indexed_triangle_set &its, const Vec3 &p, const Vec3 &n);

// Rigid region frame: x' = R x + t with R d = ez.
struct RigidFrame
{
    Vec3 d = Vec3::UnitZ();
    Mat3 R = Mat3::Identity();
    Vec3 t = Vec3::Zero();
    Vec3 to_local(const Vec3 &x) const { return R * x + t; }
    Vec3 to_bed(const Vec3 &xl) const { return R.transpose() * (xl - t); }
};

struct FanFrame
{
    Vec3   h   = Vec3::Zero();  // point on the hinge line (bed frame)
    Vec3   e_n = Vec3::UnitZ(); // d(k-1), normal of plane 0
    Vec3   e_l = Vec3::UnitY(); // hinge direction = normalize(d(k-1) x d(k))
    Vec3   e_w = Vec3::UnitX(); // e_l x e_n; the part lies on the -e_w side of the hinge
    double delta = 0.0;         // fan angle (rad) = angle(d(k-1), d(k))
    double r_ref = 1.0;         // reference radius: Z' = r_ref * psi
    int    layers = 1;          // number of fan layers N
    double r_min = 0, r_max = 0;// radial extent of the fan volume (mm)
    Vec3   offset = Vec3::Zero(); // translation added in the slab frame (centering for Orca)

    // Layer plane normal (= tool axis) at fan angle psi (rad).
    Vec3 normal(double psi) const;
    // Direction from the hinge into the layer plane psi (radial unit vector).
    Vec3 radial(double psi) const;
    // bed -> slab (X', Y', Z') and back. psi is clamped to nothing: points outside the fan map too.
    Vec3 to_slab(const Vec3 &x) const;
    Vec3 to_bed(const Vec3 &slab) const;
    // fan angle of a slab point and the radius
    double psi_of(const Vec3 &slab) const { return (slab.z() - offset.z()) / r_ref; }
    double r_of(const Vec3 &slab) const { return slab.x() - offset.x(); }
    // layer thickness at radius r and the slab layer height
    double layer_height_slab() const { return r_ref * delta / layers; }
    double thickness(double r) const { return r * std::sin(delta / layers); }
};

// Builds the fan between d_prev and d_next starting at the plane x . d_prev = start_offset.
// section: points of the part on plane 0 (to place the hinge outside the part).
// margin < 0: automatic (smallest margin that keeps the layer thickness inside [h_min, h_max]).
// Returns false with a message when the fan cannot be built.
bool make_fan(const Vec3 &d_prev, const Vec3 &d_next, double start_offset, const std::vector<Vec3> &section,
              double margin, double h_nominal, double h_min, double h_max, FanFrame &fan, std::string &msg);
// Sets the radial extent and layer count from the fan volume (after cutting). Returns false with a
// message when the thickness range [h_min, h_max] cannot be met.
bool fit_fan_layers(FanFrame &fan, const indexed_triangle_set &fan_volume, double h_nominal, double h_min, double h_max,
                    std::string &msg);
// Complete transition between two regions: hinge placement (widening the margin until the wedge
// layer thickness fits [h_min, h_max]), cut of the part above the start plane into the fan volume
// (subdivided to max_edge for the polar map) and the rest above the fan. remaining = part above
// the regions already handled. Returns false with a message.
bool build_transition(const indexed_triangle_set &remaining, const Vec3 &d_prev, const Vec3 &d_next, double start_offset,
                      double margin, double h_nominal, double h_min, double h_max, double max_edge, FanFrame &fan,
                      indexed_triangle_set &fan_volume, indexed_triangle_set &rest, std::string &msg);
// Same, but with the END plane given (AP7 semantics: from z_from on the layers are perpendicular to
// d_next): the fan ends on the plane x . d_next = c_delta and starts on a layer plane of the previous
// region below it; snap_down(c) returns the largest allowed start offset <= c on the layer grid of
// the previous region (NaN when there is no room). Returns the start offset in c0.
bool build_transition_to(const indexed_triangle_set &remaining, const Vec3 &d_prev, const Vec3 &d_next, double c_delta,
                         double margin, double h_nominal, double h_min, double h_max, double max_edge,
                         const std::function<double(double)> &snap_down, FanFrame &fan, indexed_triangle_set &fan_volume,
                         indexed_triangle_set &rest, double &c0, std::string &msg);
// AP7 band start z_from: offset of the transition END plane along d_next. The plane passes through
// the lowest point (along d_next) of the overhang that starts at z_from, i.e. of the part section just
// above z_from that is not supported by the section just below it; every overhang face above is
// then printed completely with the band direction. Without such points (overhang growing
// gradually) the plane passes through the leading edge of the section (max along e_w).
// Returns NaN when the part does not reach z_from.
double band_end_offset(const indexed_triangle_set &part, double z_from, const Vec3 &d_prev, const Vec3 &d_next, std::string &rule);
// Maps a (subdivided) fan volume into the slab frame.
indexed_triangle_set fan_to_slab(const indexed_triangle_set &fan_volume, const FanFrame &fan);

} // namespace D5X
} // namespace Slic3r
