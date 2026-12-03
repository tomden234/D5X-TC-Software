// D5XSlicer (D5X-TC) - 5-axis module: automatic orientation (normal and 5-axis, E9).
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Orient.hpp"

#include <algorithm>
#include <cmath>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

const char *to_string(OrientMode m) { return m == OrientMode::FiveAxis ? "five_axis" : "normal"; }

Mesh apply_orientation(const Mesh &mesh, const Mat3d &R)
{
    BBox b = bbox(mesh);
    if (!b.valid())
        return mesh;
    Vec3d c   = 0.5 * (b.min + b.max);
    Mesh  out = transformed(mesh, R, c - R * c);
    place_on_bed(out, c.x(), c.y());
    return out;
}

namespace {

std::vector<Vec3d> candidate_dirs(int n)
{
    std::vector<Vec3d> d = {Vec3d::UnitZ(), -Vec3d::UnitZ(), Vec3d::UnitX(), -Vec3d::UnitX(), Vec3d::UnitY(), -Vec3d::UnitY()};
    const double       ga = kPi * (3.0 - std::sqrt(5.0));
    for (int i = 0; i < n; ++i) {
        double z = 1.0 - 2.0 * (i + 0.5) / n;
        double r = std::sqrt(std::max(0.0, 1.0 - z * z));
        d.emplace_back(r * std::cos(ga * i), r * std::sin(ga * i), z);
    }
    return d;
}

OrientCandidate evaluate_normal(const Mesh &mesh, const Vec3d &up, const OrientSettings &s, double a_tot, double diag)
{
    OrientCandidate c;
    c.up = up.normalized();
    c.R  = rotation_from_to(c.up, Vec3d::UnitZ());
    // Overhang analysis in the rotated frame = analysis of the original mesh with build direction `up`.
    OverhangSettings os;
    os.threshold_deg = s.threshold_deg;
    OverhangResult r = analyse_overhangs(mesh, os, c.up);
    c.overhang_area  = r.area_critical;
    c.residual_area  = r.area_critical;
    double lo = 1e300, hi = -1e300;
    for (const auto &v : mesh.vertices) {
        lo = std::min(lo, c.up.dot(v));
        hi = std::max(hi, c.up.dot(v));
    }
    c.height = hi - lo;
    for (size_t f = 0; f < mesh.faces.size(); ++f)
        if (r.on_bed[f])
            c.contact_area += face_area(mesh, f);
    const double contact_pen = std::max(0.0, 1.0 - c.contact_area / std::max(1e-9, 0.02 * a_tot));
    c.score = c.overhang_area / a_tot + s.w_height * c.height / diag + s.w_contact * contact_pen;
    return c;
}

void add_five_axis(const Mesh &mesh, OrientCandidate &c, const OrientSettings &s, const MachineLimits &L, double a_tot,
                   double diag)
{
    Mesh            m = apply_orientation(mesh, c.R);
    PlannerSettings ps;
    ps.threshold_deg    = s.threshold_deg;
    ps.tilt_enabled     = s.tilt_enabled;
    ps.quality          = s.quality;
    TiltPlan plan       = plan_tilts(m, ps, L);
    c.residual_area     = plan.area_residual;
    c.tilt_changes      = plan.tilt_changes;
    double h = 0.0, t = 0.0;
    for (const auto &g : plan.segments) {
        h += g.z_to - g.z_from;
        t += (g.z_to - g.z_from) * g.pose.theta;
    }
    c.mean_tilt = h > 0.0 ? t / h : 0.0;
    const double contact_pen = std::max(0.0, 1.0 - c.contact_area / std::max(1e-9, 0.02 * a_tot));
    c.score = c.residual_area / a_tot + s.w_height * c.height / diag + s.w_contact * contact_pen + s.w_tilt * c.mean_tilt / 90.0 +
              s.w_changes * c.tilt_changes;
}

} // namespace

OrientResult auto_orient(const Mesh &mesh, OrientMode mode, const OrientSettings &s, const MachineLimits &L)
{
    OrientResult res;
    res.mode = mode;
    if (mesh.empty())
        return res;
    const double a_tot = std::max(1e-9, total_area(mesh));
    const double diag  = std::max(1e-9, bbox(mesh).size().norm());

    std::vector<OrientCandidate> cands;
    for (const Vec3d &u : candidate_dirs(std::max(0, s.directions)))
        cands.push_back(evaluate_normal(mesh, u, s, a_tot, diag));
    res.current   = cands.front(); // +z = as it is
    res.evaluated = int(cands.size());

    if (mode == OrientMode::FiveAxis) {
        std::vector<size_t> idx(cands.size());
        for (size_t i = 0; i < idx.size(); ++i)
            idx[i] = i;
        std::sort(idx.begin() + 1, idx.end(), [&](size_t a, size_t b) { return cands[a].score < cands[b].score; });
        const size_t k = std::min(idx.size(), size_t(1 + std::max(1, s.five_axis_top_k)));
        std::vector<OrientCandidate> top;
        for (size_t i = 0; i < k; ++i) {
            OrientCandidate c = cands[idx[i]];
            add_five_axis(mesh, c, s, L, a_tot, diag);
            top.push_back(c);
        }
        res.current = top.front();
        cands       = top;
    }
    res.best = *std::min_element(cands.begin(), cands.end(), [](const OrientCandidate &a, const OrientCandidate &b) { return a.score < b.score; });
    res.improved = res.best.score < res.current.score - 1e-9;
    if (!res.improved)
        res.best = res.current;
    return res;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
