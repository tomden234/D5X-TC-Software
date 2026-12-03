// D5XSlicer (D5X-TC) - 5-axis module: tilt proposal per height band / segment.
// License: GNU Affero General Public License v3 (AGPL-3.0), same as OrcaSlicer, see LICENSE.txt.
#include "TiltPlanner.hpp"

#include <algorithm>
#include <cmath>
#include <map>
#include <utility>

namespace Slic3r {
namespace D5X {
namespace FiveAxis {

void PlannerSettings::resolve()
{
    const double q    = std::clamp(quality, 0.0, 1.0);
    auto         lerp = [q](double fast, double fine) { return fast + (fine - fast) * q; };
    if (band_height <= 0.0)
        band_height = lerp(4.0, 1.0);
    if (angle_step <= 0.0)
        angle_step = lerp(5.0, 1.0);
    if (margin < 0.0)
        margin = lerp(0.0, 5.0);
    if (merge_tolerance < 0.0)
        merge_tolerance = lerp(15.0, 3.0);
    if (min_segment_height < 0.0)
        min_segment_height = lerp(8.0, 2.0);
    if (residual_fraction < 0.0)
        residual_fraction = lerp(0.05, 0.0);
}

double admissible_tilt(const MachineLimits &L, double r_bed_max, double z_from, double z_to)
{
    const double plate  = L.plate_relative_tilt_limit(z_from);
    const double r_w    = L.world_radius_estimate(r_bed_max, z_to, L.bed_tilt_max);
    const double head   = L.head_tilt_limit(r_w);
    return std::min(plate, L.bed_tilt_max + std::max(0.0, head));
}

namespace {

constexpr double kAbsTol = 0.5; // mm^2 residual overhang that is always ignored (mesh noise)

struct FaceData
{
    Vec3d  n;
    double area = 0, zmin = 0, zmax = 0, rmax = 0;
    bool   must = false, on_bed = false;
};

std::vector<FaceData> face_data(const Mesh &mesh, double threshold)
{
    OverhangSettings os;
    os.threshold_deg = threshold;
    OverhangResult        vr = analyse_overhangs(mesh, os); // vertical build direction
    std::vector<FaceData> fd(mesh.faces.size());
    for (size_t f = 0; f < mesh.faces.size(); ++f) {
        FaceData &d = fd[f];
        d.n         = face_normal(mesh, f);
        d.area      = face_area(mesh, f);
        face_z_range(mesh, f, d.zmin, d.zmax);
        for (int i : mesh.faces[f])
            d.rmax = std::max(d.rmax, std::hypot(mesh.vertices[i].x(), mesh.vertices[i].y()));
        d.must   = vr.critical[f] != 0;
        d.on_bed = vr.on_bed[f] != 0;
    }
    return fd;
}

// share of face f that is printed between z0 and z1
double weight(const FaceData &d, double z0, double z1, bool last)
{
    const double h = d.zmax - d.zmin;
    if (h < 1e-9) {
        bool in = (d.zmin >= z0 - 1e-9 && d.zmin < z1 - 1e-9) || (last && std::fabs(d.zmin - z1) <= 1e-9);
        return in ? 1.0 : 0.0;
    }
    const double o = std::min(d.zmax, z1) - std::max(d.zmin, z0);
    return o > 0.0 ? o / h : 0.0;
}

struct Group
{
    double           z0 = 0, z1 = 0;
    bool             last = false;
    std::vector<int> faces;
    DirectionChoice  dir;
    std::string      cause;
    double           r_max = 0.0;
};

std::vector<NormalSample> samples_of(const std::vector<FaceData> &fd, const Group &g, double *must_area = nullptr)
{
    std::vector<NormalSample> s;
    double                    ma = 0.0;
    for (int f : g.faces) {
        double w = weight(fd[f], g.z0, g.z1, g.last);
        if (w <= 0.0)
            continue;
        s.push_back({fd[f].n, fd[f].area * w, fd[f].must});
        if (fd[f].must)
            ma += fd[f].area * w;
    }
    if (must_area)
        *must_area = ma;
    return s;
}

void solve_group(const std::vector<FaceData> &fd, Group &g, const PlannerSettings &s, const MachineLimits &L,
                 const Vec3d *prefer)
{
    double must = 0.0;
    auto   raw  = samples_of(fd, g, &must);
    g.r_max     = 0.0;
    for (int f : g.faces)
        g.r_max = std::max(g.r_max, fd[f].rmax);
    g.cause.clear();
    if (must <= 0.0) {
        g.dir          = DirectionChoice();
        g.dir.feasible = true;
        return;
    }
    if (!s.tilt_enabled) {
        g.dir                = DirectionChoice();
        g.dir.violating_area = violating_area(raw, g.dir.d, s.threshold_deg, 0.0);
        g.dir.feasible       = g.dir.violating_area <= kAbsTol;
        g.cause              = g.dir.feasible ? "" : "tilt_disabled";
        return;
    }
    auto           samples = compress_normals(raw);
    const double   adm     = admissible_tilt(L, g.r_max, g.z0, g.z1);
    DirectionQuery q;
    q.limit_deg  = s.threshold_deg;
    q.margin_deg = s.margin;
    q.theta_max  = std::min(89.0, adm);
    q.step_deg   = s.angle_step;
    q.tol_area   = std::max(kAbsTol, s.residual_fraction * must);
    q.pose_ok    = [adm](double t) { return t <= adm + 1e-9; };
    if (prefer && prefer->z() < 1.0 - 1e-9) {
        q.has_prefer = true;
        q.prefer     = *prefer;
    }
    g.dir = find_build_direction(samples, q);
    if (!g.dir.feasible) {
        // limited here (head band at this radius, INDX plate rule at this height) or not solvable by the
        // machine at all (largest bed + head tilt anywhere)?
        double head_max = 0.0;
        for (const auto &b : L.head_tilt)
            head_max = std::max(head_max, b.tilt);
        DirectionQuery free = q;
        free.pose_ok        = nullptr;
        free.theta_max      = std::min(89.0, L.bed_tilt_max + head_max);
        free.margin_deg     = 0.0;
        g.cause             = find_build_direction(samples, free).feasible ? "tilt_limited" : "tilt_conflict";
    }
}

double angle_between(const Vec3d &a, const Vec3d &b) { return rad2deg(std::acos(std::clamp(a.normalized().dot(b.normalized()), -1.0, 1.0))); }

Group unite(const Group &a, const Group &b)
{
    Group u;
    u.z0   = std::min(a.z0, b.z0);
    u.z1   = std::max(a.z1, b.z1);
    u.last = a.last || b.last;
    u.faces.reserve(a.faces.size() + b.faces.size());
    std::merge(a.faces.begin(), a.faces.end(), b.faces.begin(), b.faces.end(), std::back_inserter(u.faces));
    u.faces.erase(std::unique(u.faces.begin(), u.faces.end()), u.faces.end());
    return u;
}

void finish_plan(const std::vector<FaceData> &fd, TiltPlan &plan, const MachineLimits &L)
{
    const auto &s              = plan.settings;
    plan.area_critical_vertical = 0.0;
    plan.area_residual          = 0.0;
    plan.tilt_changes           = 0;
    plan.max_bed_tilt           = 0.0;
    plan.max_head_tilt          = 0.0;
    SplitSettings ss;
    ss.bed_tilt_max = L.bed_tilt_max;
    for (size_t i = 0; i < plan.segments.size(); ++i) {
        Segment &g = plan.segments[i];
        g.id       = int(i);
        Group gr;
        gr.z0    = g.z_from;
        gr.z1    = g.z_to;
        gr.last  = (i + 1 == plan.segments.size());
        gr.faces = g.faces;
        double must                = 0.0;
        auto   raw                 = samples_of(fd, gr, &must);
        g.pose                     = split_pose(g.pose.build_dir, ss);
        g.critical_area_vertical   = must;
        g.residual_area            = violating_area(raw, g.pose.build_dir, s.threshold_deg, 0.0);
        g.supports_needed          = g.residual_area > kAbsTol;
        if (!g.supports_needed)
            g.residual_cause.clear();
        else if (g.residual_cause.empty())
            g.residual_cause = (g.source == "manual") ? "manual" : (s.tilt_enabled ? "tilt_limited" : "tilt_disabled");
        g.r_bed_max = 0.0;
        for (int f : g.faces)
            g.r_bed_max = std::max(g.r_bed_max, fd[f].rmax);
        g.transition_deg = i == 0 ? angle_between(Vec3d::UnitZ(), g.pose.build_dir)
                                  : angle_between(plan.segments[i - 1].pose.build_dir, g.pose.build_dir);
        if (i > 0 && g.transition_deg > 1e-6)
            ++plan.tilt_changes;
        plan.area_critical_vertical += must;
        plan.area_residual += g.residual_area;
        plan.max_bed_tilt  = std::max(plan.max_bed_tilt, g.pose.bed_tilt);
        plan.max_head_tilt = std::max(plan.max_head_tilt, g.pose.p);
    }
}

} // namespace

TiltPlan plan_tilts(const Mesh &mesh, const PlannerSettings &settings_in, const MachineLimits &L)
{
    TiltPlan plan;
    plan.settings = settings_in;
    plan.settings.resolve();
    const PlannerSettings &s = plan.settings;
    if (mesh.empty())
        return plan;

    const auto fd = face_data(mesh, s.threshold_deg);
    const BBox bb = bbox(mesh);
    const double z_top = std::max(bb.max.z(), 1e-6);
    const int    nb    = std::max(1, int(std::ceil(z_top / s.band_height - 1e-9)));

    // bands
    std::vector<Group> groups(nb);
    for (int k = 0; k < nb; ++k) {
        groups[k].z0   = k * s.band_height;
        groups[k].z1   = (k + 1 == nb) ? z_top : (k + 1) * s.band_height;
        groups[k].last = (k + 1 == nb);
    }
    for (size_t f = 0; f < fd.size(); ++f) {
        if (fd[f].on_bed)
            continue;
        int k0 = int(std::floor(fd[f].zmin / s.band_height + 1e-9));
        int k1 = int(std::floor(fd[f].zmax / s.band_height - 1e-9));
        k0     = std::clamp(k0, 0, nb - 1);
        k1     = std::clamp(std::max(k1, k0), 0, nb - 1);
        for (int k = k0; k <= k1; ++k)
            groups[k].faces.push_back(int(f));
    }
    // direction per band
    const Vec3d *prev = nullptr;
    for (auto &g : groups) {
        solve_group(fd, g, s, L, prev);
        prev = &g.dir.d;
    }

    // pass 1: neighbours with the same direction
    std::vector<Group> segs;
    for (auto &g : groups) {
        if (!segs.empty() && angle_between(segs.back().dir.d, g.dir.d) < 0.01) {
            Group u = unite(segs.back(), g);
            u.dir   = segs.back().dir;
            u.cause = segs.back().cause.empty() ? g.cause : segs.back().cause;
            u.dir.violating_area += g.dir.violating_area;
            u.dir.feasible = segs.back().dir.feasible && g.dir.feasible;
            u.r_max        = std::max(segs.back().r_max, g.r_max);
            segs.back()    = std::move(u);
        } else
            segs.push_back(g);
    }

    // pass 2: merge neighbours (quality/time slider): close directions or too short segments
    if (s.tilt_enabled) {
        std::map<std::pair<double, double>, std::pair<bool, Group>> cache;
        auto try_pair = [&](size_t i) -> std::pair<bool, Group> {
            const Group &a = segs[i], &b = segs[i + 1];
            const bool   close = angle_between(a.dir.d, b.dir.d) <= s.merge_tolerance;
            const bool   short_ = std::min(a.z1 - a.z0, b.z1 - b.z0) < s.min_segment_height - 1e-9;
            if (!close && !short_)
                return {false, Group()};
            auto key = std::make_pair(a.z0, b.z1);
            auto it  = cache.find(key);
            if (it != cache.end())
                return it->second;
            Group        u      = unite(a, b);
            const Vec3d &taller = (a.z1 - a.z0 >= b.z1 - b.z0) ? a.dir.d : b.dir.d;
            solve_group(fd, u, s, L, &taller);
            double ma = 0.0;
            samples_of(fd, u, &ma);
            const double tol = std::max(kAbsTol, s.residual_fraction * ma);
            bool ok = u.dir.feasible ||
                      ((!a.dir.feasible || !b.dir.feasible) && u.dir.violating_area <= a.dir.violating_area + b.dir.violating_area + tol);
            auto res   = std::make_pair(ok, u);
            cache[key] = res;
            return res;
        };
        for (int guard = 0; guard < 10000 && segs.size() > 1; ++guard) {
            int    best = -1;
            double best_cost = 1e300;
            Group  best_u;
            for (size_t i = 0; i + 1 < segs.size(); ++i) {
                auto r = try_pair(i);
                if (!r.first)
                    continue;
                double cost = r.second.dir.theta - std::max(segs[i].dir.theta, segs[i + 1].dir.theta) +
                              0.01 * angle_between(segs[i].dir.d, segs[i + 1].dir.d);
                if (cost < best_cost) {
                    best_cost = cost;
                    best      = int(i);
                    best_u    = r.second;
                }
            }
            if (best < 0)
                break;
            segs[best] = best_u;
            segs.erase(segs.begin() + best + 1);
        }

        // pass 3: start a tilted segment as late as possible - at the lowest face that needs the tilt -
        // if the previous direction is fine for everything below it (the band grid would start the tilt
        // up to one band too early: more tilt close to the plate, more risk of head/bed collision).
        auto faces_in = [&](double z0, double z1, bool last) {
            std::vector<int> out;
            for (size_t f = 0; f < fd.size(); ++f)
                if (!fd[f].on_bed && weight(fd[f], z0, z1, last) > 0.0)
                    out.push_back(int(f));
            return out;
        };
        for (size_t i = 1; i < segs.size(); ++i) {
            Group &a = segs[i - 1], &b = segs[i];
            if (angle_between(a.dir.d, b.dir.d) < 0.01)
                continue;
            double zc = 1e300;
            for (int f : b.faces)
                if (fd[f].must && weight(fd[f], b.z0, b.z1, b.last) > 0.0)
                    zc = std::min(zc, fd[f].zmin);
            if (zc >= 1e299 || zc <= b.z0 + 1e-6 || zc >= b.z1 - 1e-6)
                continue;
            Group mid;
            mid.z0    = b.z0;
            mid.z1    = zc;
            mid.faces = faces_in(mid.z0, mid.z1, false);
            if (violating_area(samples_of(fd, mid), a.dir.d, s.threshold_deg, 0.0) > kAbsTol)
                continue;
            a.z1    = zc;
            b.z0    = zc;
            a.faces = faces_in(a.z0, a.z1, a.last);
            b.faces = faces_in(b.z0, b.z1, b.last);
        }
    }

    for (auto &g : segs) {
        Segment seg;
        seg.z_from         = g.z0;
        seg.z_to           = g.z1;
        seg.pose.build_dir = g.dir.d;
        seg.faces          = g.faces;
        seg.residual_cause = g.cause;
        plan.segments.push_back(std::move(seg));
    }
    finish_plan(fd, plan, L);
    return plan;
}

void refresh_plan(const Mesh &mesh, TiltPlan &plan, const MachineLimits &L)
{
    const auto fd = face_data(mesh, plan.settings.threshold_deg);
    finish_plan(fd, plan, L);
}

void PlanEditor::reset(TiltPlan plan)
{
    m_plan = std::move(plan);
    m_undo.clear();
    m_redo.clear();
}

bool PlanEditor::set_direction(const Mesh &mesh, const MachineLimits &limits, int idx, double theta_deg, double phi_deg)
{
    if (idx < 0 || idx >= int(m_plan.segments.size()))
        return false;
    m_undo.push_back(m_plan);
    m_redo.clear();
    Segment &s       = m_plan.segments[idx];
    s.pose.build_dir = direction(std::clamp(theta_deg, 0.0, 89.0), phi_deg);
    s.source         = "manual";
    s.residual_cause.clear();
    refresh_plan(mesh, m_plan, limits);
    return true;
}

bool PlanEditor::undo()
{
    if (m_undo.empty())
        return false;
    m_redo.push_back(m_plan);
    m_plan = m_undo.back();
    m_undo.pop_back();
    return true;
}

bool PlanEditor::redo()
{
    if (m_redo.empty())
        return false;
    m_undo.push_back(m_plan);
    m_plan = m_redo.back();
    m_redo.pop_back();
    return true;
}

} // namespace FiveAxis
} // namespace D5X
} // namespace Slic3r
