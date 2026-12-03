// D5XSlicer (D5X-TC) - 5-axis module: overhang analysis and build-direction search.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "Overhang.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <tuple>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

double overhang_angle_deg(const Vec3d &n, const Vec3d &d)
{
    double c = -n.dot(d);
    return c <= 0.0 ? 0.0 : rad2deg(std::asin(std::min(1.0, c)));
}

OverhangResult analyse_overhangs(const Mesh &mesh, const OverhangSettings &s, const Vec3d &build_dir_in)
{
    OverhangResult r;
    const Vec3d    d = build_dir_in.normalized();
    r.build_dir      = d;
    r.threshold_deg  = s.threshold_deg;
    const size_t nf  = mesh.faces.size();
    r.angle_deg.assign(nf, 0.f);
    r.critical.assign(nf, 0);
    r.on_bed.assign(nf, 0);
    if (nf == 0)
        return r;

    // lowest point along the build direction = plate contact
    double lo = 1e300;
    for (const auto &f : mesh.faces)
        for (int i : f)
            lo = std::min(lo, d.dot(mesh.vertices[i]));

    std::vector<double> area(nf);
    for (size_t f = 0; f < nf; ++f) {
        area[f]      = face_area(mesh, f);
        r.area_total += area[f];
        Vec3d n      = face_normal(mesh, f);
        double a     = overhang_angle_deg(n, d);
        r.angle_deg[f] = float(a);
        double hi    = -1e300;
        for (int i : mesh.faces[f])
            hi = std::max(hi, d.dot(mesh.vertices[i]));
        bool bed = (n.dot(d) < -0.99) && (hi <= lo + s.bed_contact_tol);
        r.on_bed[f] = bed ? 1 : 0;
        if (bed)
            continue;
        r.max_angle = std::max(r.max_angle, a);
        if (a > s.threshold_deg + 1e-6) {
            r.critical[f] = 1;
            r.area_critical += area[f];
        }
    }

    // connected regions of critical faces
    auto             nb = face_neighbours(mesh);
    std::vector<int> label(nf, -1);
    for (size_t f = 0; f < nf; ++f) {
        if (!r.critical[f] || label[f] >= 0)
            continue;
        OverhangRegion reg;
        reg.id    = int(r.regions.size());
        reg.z_min = 1e300;
        reg.z_max = -1e300;
        std::vector<int> stack{int(f)};
        label[f] = reg.id;
        while (!stack.empty()) {
            int g = stack.back();
            stack.pop_back();
            reg.faces.push_back(g);
            for (int h : nb[g])
                if (h >= 0 && r.critical[h] && label[h] < 0) {
                    label[h] = reg.id;
                    stack.push_back(h);
                }
        }
        for (int g : reg.faces) {
            reg.area += area[g];
            reg.mean_normal += area[g] * face_normal(mesh, g);
            reg.centroid += area[g] * face_centroid(mesh, g);
            reg.worst_angle = std::max(reg.worst_angle, double(r.angle_deg[g]));
            double z0, z1;
            face_z_range(mesh, g, z0, z1);
            reg.z_min = std::min(reg.z_min, z0);
            reg.z_max = std::max(reg.z_max, z1);
        }
        if (reg.area > 0.0) {
            reg.centroid /= reg.area;
            if (reg.mean_normal.norm() > 1e-12)
                reg.mean_normal.normalize();
        }
        // tilt needed by this region alone
        std::vector<NormalSample> ns;
        for (int g : reg.faces)
            ns.push_back({face_normal(mesh, g), area[g], true});
        DirectionQuery q;
        q.limit_deg = s.threshold_deg;
        q.theta_max = 90.0;
        q.step_deg  = 1.0;
        q.tol_area  = 1e-6 * reg.area;
        DirectionChoice c = find_build_direction(compress_normals(ns), q);
        reg.required_theta = c.feasible ? c.theta : -1.0;
        reg.required_phi   = c.phi;
        r.regions.push_back(std::move(reg));
    }
    std::sort(r.regions.begin(), r.regions.end(), [](const OverhangRegion &a, const OverhangRegion &b) { return a.area > b.area; });
    for (size_t i = 0; i < r.regions.size(); ++i)
        r.regions[i].id = int(i);
    return r;
}

std::vector<NormalSample> compress_normals(const std::vector<NormalSample> &in)
{
    std::map<std::tuple<int, int, int, bool>, NormalSample> bins;
    for (const auto &s : in) {
        if (s.area <= 0.0 || s.n.squaredNorm() < 0.5)
            continue;
        auto key = std::make_tuple(int(std::lround(s.n.x() * 200.0)), int(std::lround(s.n.y() * 200.0)),
                                   int(std::lround(s.n.z() * 200.0)), s.must);
        auto it  = bins.find(key);
        if (it == bins.end())
            bins.emplace(key, s);
        else {
            Vec3d n         = it->second.n * it->second.area + s.n * s.area;
            it->second.area += s.area;
            it->second.n    = n.normalized();
        }
    }
    std::vector<NormalSample> out;
    out.reserve(bins.size());
    for (auto &kv : bins)
        out.push_back(kv.second);
    return out;
}

double violating_area(const std::vector<NormalSample> &samples, const Vec3d &d, double limit_deg, double margin_deg)
{
    const double s_free = std::sin(deg2rad(limit_deg));
    const double s_must = std::sin(deg2rad(std::max(0.0, limit_deg - margin_deg)));
    double       v      = 0.0;
    for (const auto &s : samples) {
        double c = -s.n.dot(d);
        if (c > (s.must ? s_must : s_free) + 1e-9)
            v += s.area;
    }
    return v;
}

namespace {
DirectionChoice search(const std::vector<NormalSample> &samples, const DirectionQuery &q, double margin, bool &found)
{
    // preferred azimuth for ties: horizontal part of the critical normals (tilting towards it helps them)
    Vec3d h = Vec3d::Zero();
    for (const auto &s : samples)
        if (s.must)
            h += s.area * Vec3d(s.n.x(), s.n.y(), 0.0);
    const bool   has_h = h.norm() > 1e-9;
    const double phi_h = has_h ? wrap360(rad2deg(std::atan2(h.y(), h.x()))) : 0.0;

    DirectionChoice best;
    best.violating_area = 1e300;
    found               = false;
    const double step   = std::max(0.25, q.step_deg);
    const int    rings  = int(std::floor(q.theta_max / step + 1e-9));
    for (int k = 0; k <= rings; ++k) {
        const double theta = k * step;
        if (q.pose_ok && !q.pose_ok(theta))
            continue;
        std::vector<double> phis;
        if (k == 0)
            phis.push_back(0.0);
        else {
            const double pstep = std::max(step, 2.0);
            for (double p = 0.0; p < 360.0 - 1e-9; p += pstep)
                phis.push_back(p);
            if (has_h)
                phis.push_back(phi_h);
            if (q.has_prefer) {
                double t, p;
                to_theta_phi(q.prefer, t, p);
                if (t > 1e-6)
                    phis.push_back(p);
            }
        }
        DirectionChoice ring_best;
        ring_best.violating_area = 1e300;
        double ring_tie          = 1e300;
        for (double phi : phis) {
            Vec3d  d = direction(theta, phi);
            double v = violating_area(samples, d, q.limit_deg, margin);
            double tie;
            if (q.has_prefer)
                tie = std::acos(std::clamp(d.dot(q.prefer.normalized()), -1.0, 1.0));
            else
                tie = has_h ? deg2rad(angle_diff_deg(phi, phi_h)) : deg2rad(phi);
            if (v < ring_best.violating_area - 1e-9 || (std::fabs(v - ring_best.violating_area) <= 1e-9 && tie < ring_tie)) {
                ring_best.violating_area = v;
                ring_best.d              = d;
                ring_best.theta          = theta;
                ring_best.phi            = theta > 0.0 ? wrap360(phi) : 0.0;
                ring_tie                 = tie;
            }
        }
        if (ring_best.violating_area <= q.tol_area) {
            ring_best.feasible    = true;
            ring_best.margin_used = margin;
            found                 = true;
            return ring_best;
        }
        if (ring_best.violating_area < best.violating_area - 1e-9) {
            best = ring_best;
        }
    }
    best.feasible    = false;
    best.margin_used = margin;
    return best;
}
} // namespace

DirectionChoice find_build_direction(const std::vector<NormalSample> &samples, const DirectionQuery &q)
{
    bool found = false;
    if (q.margin_deg > 0.0) {
        DirectionChoice c = search(samples, q, q.margin_deg, found);
        if (found) {
            c.violating_area = violating_area(samples, c.d, q.limit_deg, 0.0);
            return c;
        }
    }
    DirectionChoice c = search(samples, q, 0.0, found);
    if (c.violating_area > 1e299) { // no admissible tilt at all (pose_ok rejected every ring)
        c          = DirectionChoice();
        c.feasible = false;
    }
    c.violating_area = violating_area(samples, c.d, q.limit_deg, 0.0);
    c.feasible       = found;
    return c;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
