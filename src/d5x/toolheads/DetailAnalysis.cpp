// D5XSlicer (D5X-TC) - toolheads tab: geometry analysis, see DetailAnalysis.hpp.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "DetailAnalysis.hpp"

#include "libslic3r/AABBTreeIndirect.hpp"

#include <algorithm>
#include <cmath>
#include <limits>

namespace Slic3r { namespace D5X { namespace Toolheads {

namespace {

constexpr double PI_ = 3.14159265358979323846;

struct Face
{
    Vec3d  a, b, c, n; // n: unit normal (outward for a correctly oriented mesh)
    double area = 0.;
};

bool make_face(const indexed_triangle_set &mesh, size_t i, Face &f)
{
    const auto &t = mesh.indices[i];
    f.a = mesh.vertices[t[0]].cast<double>();
    f.b = mesh.vertices[t[1]].cast<double>();
    f.c = mesh.vertices[t[2]].cast<double>();
    const Vec3d  cr  = (f.b - f.a).cross(f.c - f.a);
    const double len = cr.norm();
    if (!(len > 1e-12))
        return false;
    f.n    = cr / len;
    f.area = 0.5 * len;
    return true;
}

} // namespace

double PartStats::percentile(double p) const
{
    if (thickness.empty())
        return 0.;
    p = std::min(1., std::max(0., p));
    return thickness[size_t(std::lround(p * double(thickness.size() - 1)))];
}

double PartStats::fraction_below(double mm) const
{
    if (thickness.empty())
        return 0.;
    const auto it = std::lower_bound(thickness.begin(), thickness.end(), float(mm));
    return double(it - thickness.begin()) / double(thickness.size());
}

PartStats analyse_part(const indexed_triangle_set &mesh, double bed_z, const AnalysisOptions &options)
{
    PartStats out;
    if (mesh.indices.empty() || mesh.vertices.empty())
        return out;

    Vec3d  lo = Vec3d::Constant(std::numeric_limits<double>::max());
    Vec3d  hi = -lo;
    double volume6 = 0.;
    for (const auto &v : mesh.vertices) {
        lo = lo.cwiseMin(v.cast<double>());
        hi = hi.cwiseMax(v.cast<double>());
    }
    out.size_x = hi.x() - lo.x();
    out.size_y = hi.y() - lo.y();
    out.size_z = hi.z() - lo.z();

    const double overhang_limit = -std::cos(options.overhang_angle_deg * PI_ / 180.);

    std::vector<size_t> walls;      // face indices
    std::vector<double> cumulative; // wall area up to and including this face
    for (size_t i = 0; i < mesh.indices.size(); ++i) {
        Face f;
        if (!make_face(mesh, i, f))
            continue;
        volume6 += (f.a - lo).dot((f.b - lo).cross(f.c - lo));
        if (f.n.z() < overhang_limit && std::max({f.a.z(), f.b.z(), f.c.z()}) > bed_z + options.bed_clearance_mm)
            out.overhang_area_mm2 += f.area;
        if (std::abs(f.n.z()) < options.max_normal_z) {
            out.wall_area_mm2 += f.area;
            walls.push_back(i);
            cumulative.push_back(out.wall_area_mm2);
        }
    }
    out.volume_mm3 = std::abs(volume6) / 6.;
    if (walls.empty() || options.samples <= 0)
        return out;

    const auto tree = AABBTreeIndirect::build_aabb_tree_over_indexed_triangle_set(mesh.vertices, mesh.indices);

    out.thickness.reserve(size_t(options.samples));
    // Stratified over the wall area; the barycentric coordinates come from the R2 low-discrepancy
    // sequence, so the result is the same on every run.
    const double r1 = 0.7548776662466927, r2 = 0.5698402909980532;
    size_t       k  = 0;
    for (int s = 0; s < options.samples; ++s) {
        const double target = (double(s) + 0.5) / double(options.samples) * out.wall_area_mm2;
        while (k + 1 < cumulative.size() && cumulative[k] < target)
            ++k;
        Face f;
        make_face(mesh, walls[k], f);
        double u = std::fmod(0.5 + r1 * double(s + 1), 1.);
        double v = std::fmod(0.5 + r2 * double(s + 1), 1.);
        if (u + v > 1.) {
            u = 1. - u;
            v = 1. - v;
        }
        const Vec3d  point = f.a + u * (f.b - f.a) + v * (f.c - f.a);
        const Vec3d  dir   = -Vec3d(f.n.x(), f.n.y(), 0.).normalized();
        const double start = 1e-3; // mm, past the face the ray starts on
        const Vec3d  origin = point + start * dir;
        igl::Hit<float> hit;
        if (!AABBTreeIndirect::intersect_ray_first_hit(mesh.vertices, mesh.indices, tree, origin, dir, hit))
            continue; // open mesh
        Face exit;
        if (!make_face(mesh, size_t(hit.id), exit) || exit.n.dot(dir) <= 0.02)
            continue; // entering another shell (overlapping geometry) or grazing: not a wall width
        out.thickness.push_back(float(double(hit.t) + start));
    }
    std::sort(out.thickness.begin(), out.thickness.end());
    return out;
}

}}} // namespace Slic3r::D5X::Toolheads
